#!/usr/bin/env python3
"""IO and filtering helpers for split creation.

Expected positives format (no header):
    accessionA,accessionB
    accessionC,accessionD
    ...
"""
from typing import Dict, Iterable, List, Set, Tuple
from Bio import SeqIO

def load_fasta_ids(fasta_path: str) -> Set[str]:
    return set(rec.id for rec in SeqIO.parse(fasta_path, "fasta"))

def combine_fastas(fasta_paths: List[str], output_path: str) -> str:
    from Bio import SeqIO as _SeqIO
    count = 0
    with open(output_path, "w") as out_f:
        for fp in fasta_paths:
            for rec in _SeqIO.parse(fp, "fasta"):
                _SeqIO.write(rec, out_f, "fasta")
                count += 1
    print(f"[Combine FASTA] Wrote {count} sequences to {output_path}")
    return output_path

def read_positives_csv(path: str) -> List[Tuple[str, str]]:
    pairs = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if "," not in line:
                parts = line.split()
                if len(parts) >= 2:
                    a, b = parts[0], parts[1]
                else:
                    continue
            else:
                a, b = [t.strip() for t in line.split(",", 1)]
            if a and b:
                # order-insensitive pair representation
                if a <= b:
                    pairs.append((a, b))
                else:
                    pairs.append((b, a))
    return pairs

def filter_interactions_by_fasta(
    bacterial_pos: List[Tuple[str, str]],
    human_pos: List[Tuple[str, str]],
    bacterial_ids: Set[str],
    human_ids: Set[str],
    out_tsv: str
) -> Tuple[str, Dict[str, str]]:
    """Keep only pairs where both IDs exist in their respective FASTA pools.
    
    Returns path to a unified TSV (protein1\tprotein2\tsource) and a protein->source dict.
    """
    protein_sources: Dict[str, str] = {}
    for pid in bacterial_ids:
        protein_sources[pid] = "bacterial"
    for pid in human_ids:
        protein_sources[pid] = "human"
    
    kept = []
    for a, b in bacterial_pos:
        if a in bacterial_ids and b in bacterial_ids:
            kept.append((a, b, "bacterial"))
    for a, b in human_pos:
        if a in human_ids and b in human_ids:
            kept.append((a, b, "human"))
    
    with open(out_tsv, "w") as f:
        f.write("protein1\tprotein2\tsource\n")
        for a, b, s in kept:
            f.write(f"{a}\t{b}\t{s}\n")
    print(f"[Filter] Kept {len(kept)} interactions → {out_tsv}")
    return out_tsv, protein_sources

def write_pairs_tsv(pairs: Iterable[Tuple[str, str]], out_tsv: str) -> str:
    with open(out_tsv, "w") as f:
        f.write("protein1\tprotein2\n")
        for a, b in pairs:
            f.write(f"{a}\t{b}\n")
    return out_tsv
