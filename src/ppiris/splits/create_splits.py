#!/usr/bin/env python3
"""Orchestrator: build train/val splits from one or two protein sources (e.g. bacterial + human) and FASTAs.

Examples:
  # Single source (bacterial only)
  python create_splits.py \
    --bacterial_fasta sequences.fa \
    --bacterial_positives true_positives.txt \
    --train_ratio 0.7 \
    --output_dir ds_single \
    --negatives 5

  # Two sources (bacterial + human)
  python create_splits.py \
    --bacterial_fasta sequences.fa \
    --bacterial_positives true_positives.txt \
    --human_fasta human_swissprot_oneliner.fasta \
    --human_positives human_true_positives.txt \
    --train_ratio 0.7 \
    --output_dir datasets_combined \
    --negatives 5
"""
import argparse
import os
import tempfile
import shutil
import random
from ppiris.utils.common import ensure_dir, set_seed

# call as "ppiris-create-splits" or "python create_splits.py"

from .io_and_filter import (
    load_fasta_ids, combine_fastas, read_positives_csv, filter_interactions_by_fasta
)
from .clustering import run_mmseqs_cluster, parse_clusters_tsv, union_by_similarity, filter_by_similarity
from .split_and_sample import (
    two_way_split_by_source, parse_pairs_by_split, generate_negatives_by_source, write_hdf5, verify_no_leakage
)

RANDOM_SEED = 123
set_seed(RANDOM_SEED)

def _write_pairs(pairs, out_path):
    with open(out_path, "w") as fh:
        for a, b in pairs:
            if a == b:
                continue
            fh.write(f"{a}\t{b}\n")
    return out_path

def main():
    ap = argparse.ArgumentParser(description="Create PPI train/val splits (1 or 2 sources) with cluster separation and source-aware negatives.")
    # Make all inputs optional; validate combinations manually
    ap.add_argument("--bacterial_fasta", help="Bacterial FASTA file")
    ap.add_argument("--bacterial_positives", help="Bacterial positives (no header, 'acc,acc' per line)")
    ap.add_argument("--human_fasta", help="Human FASTA file")
    ap.add_argument("--human_positives", help="Human positives (no header, 'acc,acc' per line)")
    ap.add_argument("--train_ratio", type=float, default=0.7, help="Training fraction (default 0.7)")
    ap.add_argument("--output_dir", default="datasets_combined", help="Output directory")
    ap.add_argument("--negatives", type=int, default=5, help="Negatives per positive in each split (default 5)")
    ap.add_argument("--similarity_filter", action="store_true", help="Apply >40% identity filter train→val with mmseqs2")
    args = ap.parse_args()

    # Validation: at least one (fasta, positives) pair
    provided = []
    if args.bacterial_fasta or args.bacterial_positives:
        if not (args.bacterial_fasta and args.bacterial_positives):
            raise ValueError("If using bacterial dataset, provide both --bacterial_fasta and --bacterial_positives.")
        provided.append("bacteria")
    if args.human_fasta or args.human_positives:
        if not (args.human_fasta and args.human_positives):
            raise ValueError("If using human dataset, provide both --human_fasta and --human_positives.")
        provided.append("human")
    if not provided:
        raise ValueError("Provide at least one dataset (bacterial and/or human).")

    ensure_dir(args.output_dir)
    tmp = tempfile.mkdtemp(prefix="splits_tmp_")
    print(f"[Main] tmp={tmp} sources={provided}")
    try:
        # Load FASTA IDs and positives for whichever sources were provided
        sources = {}
        all_fastas = []
        all_pos_lists = []

        if "bacteria" in provided:
            bact_ids = load_fasta_ids(args.bacterial_fasta)
            bact_pos = read_positives_csv(args.bacterial_positives)
            for pid in bact_ids:
                sources[pid] = "bacteria"
            all_fastas.append(args.bacterial_fasta)
        else:
            bact_ids, bact_pos = set(), []

        if "human" in provided:
            human_ids = load_fasta_ids(args.human_fasta)
            human_pos = read_positives_csv(args.human_positives)
            for pid in human_ids:
                sources[pid] = "human"
            all_fastas.append(args.human_fasta)
        else:
            human_ids, human_pos = set(), []

        # Build unified pairs file
        pairs_path = os.path.join(tmp, "pairs.tsv")
        if len(provided) == 2:
            # Reuse existing helper for dual-source case
            pairs_path, sources = filter_interactions_by_fasta(
                bact_pos, human_pos, bact_ids, human_ids, pairs_path
            )
        else:
            # Single-source: keep only pairs whose proteins exist in that FASTA
            if "bacteria" in provided:
                single_ids = bact_ids
                raw_pos = bact_pos
                label = "bacteria"
            else:
                single_ids = human_ids
                raw_pos = human_pos
                label = "human"
            filtered = []
            for a, b in raw_pos:
                if a in single_ids and b in single_ids and a != b:
                    filtered.append(tuple(sorted((a, b))))
            # Deduplicate
            filtered = list({p for p in filtered})
            _write_pairs(filtered, pairs_path)
            # Ensure sources mapping only includes actually referenced proteins (already set above)
            sources = {pid: label for pid in single_ids}

        # Combine FASTAs (works with 1 or 2 entries)
        combined_fa = combine_fastas(all_fastas, os.path.join(tmp, "combined.fasta"))

        # Clustering at 40% and merge by interaction graph
        clusters_tsv = run_mmseqs_cluster(combined_fa, tmp)
        uf = parse_clusters_tsv(clusters_tsv)
        union_by_similarity(combined_fa, uf, min_seq_id=0.40, tmp_dir=tmp)

        # Split clusters into train/val preserving source ratios
        train_ids, val_ids = two_way_split_by_source(uf, args.train_ratio, sources)

        # Optional similarity filter (only meaningful if sequences exist in both splits)
        if args.similarity_filter and val_ids:
            val_ids = filter_by_similarity(combined_fa, train_ids, val_ids, similarity_threshold=0.41, label="val")

        # Parse positives by split
        train_pos, val_pos = parse_pairs_by_split(pairs_path, train_ids, val_ids)

        # Negatives
        train_negs = generate_negatives_by_source(train_ids, train_pos, args.negatives * len(train_pos), sources)
        val_negs   = generate_negatives_by_source(val_ids,   val_pos,   args.negatives * len(val_pos),   sources)

        train_rows = [(a,b,1) for (a,b) in train_pos] + [(a,b,0) for (a,b) in train_negs]
        val_rows   = [(a,b,1) for (a,b) in val_pos]   + [(a,b,0) for (a,b) in val_negs]
        random.shuffle(train_rows); random.shuffle(val_rows)

        train_h5 = os.path.join(args.output_dir, "train.h5")
        val_h5   = os.path.join(args.output_dir, "val.h5")
        write_hdf5(train_h5, train_rows)
        write_hdf5(val_h5, val_rows)

        verify_no_leakage(train_ids, val_ids, uf)
        print(f"[Done] Wrote {train_h5} and {val_h5} (train positives={len(train_pos)} val positives={len(val_pos)})")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"[Main] cleaned tmp {tmp}")

if __name__ == "__main__":
    main()