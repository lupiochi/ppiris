#!/usr/bin/env python3
"""Clustering and similarity utilities (mmseqs2-backed)."""
from typing import Set
import os
import subprocess
import tempfile
import shutil
from Bio import SeqIO

class UnionFind:
    def __init__(self):
        self.parent = {}
    def find(self, x):
        if x not in self.parent:
            self.parent[x] = x
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra

def run_mmseqs_cluster(fasta_path: str, tmp_dir: str) -> str:
    db = os.path.join(tmp_dir, "db")
    clusters = os.path.join(tmp_dir, "clusters")
    clusters_tsv = os.path.join(tmp_dir, "clusters.tsv")
    subprocess.run(["mmseqs", "createdb", fasta_path, db], check=True)
    subprocess.run(["mmseqs", "cluster", db, clusters, tmp_dir, "--min-seq-id", "0.4"], check=True)
    subprocess.run(["mmseqs", "createtsv", db, db, clusters, clusters_tsv], check=True)
    return clusters_tsv

def parse_clusters_tsv(clusters_tsv: str) -> UnionFind:
    uf = UnionFind()
    with open(clusters_tsv, "r") as f:
        for line in f:
            rep, member = line.strip().split("\t")
            uf.union(rep, member)
    return uf

def merge_clusters_with_pairs(uf: UnionFind, pairs_tsv: str) -> None:
    with open(pairs_tsv, "r") as f:
        header = f.readline()
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) < 2:
                continue
            a, b = parts[0], parts[1]
            uf.union(a, b)

def filter_by_similarity(
    fasta_path: str, ref_ids: Set[str], target_ids: Set[str], 
    similarity_threshold: float = 0.41, label: str = ""
) -> Set[str]:
    """Remove target proteins with >= threshold identity to any ref protein (mmseqs search)."""
    seqs = {rec.id: rec for rec in SeqIO.parse(fasta_path, "fasta")}
    tmp = tempfile.mkdtemp(prefix="mmseqs_sim_")
    try:
        ref_fa = os.path.join(tmp, "ref.fa")
        tgt_fa = os.path.join(tmp, "tgt.fa")
        with open(ref_fa, "w") as rf:
            for pid in ref_ids:
                if pid in seqs:
                    SeqIO.write(seqs[pid], rf, "fasta")
        with open(tgt_fa, "w") as tf:
            for pid in target_ids:
                if pid in seqs:
                    SeqIO.write(seqs[pid], tf, "fasta")
        ref_db = os.path.join(tmp, "refDB")
        tgt_db = os.path.join(tmp, "tgtDB")
        subprocess.run(["mmseqs", "createdb", ref_fa, ref_db], check=True)
        subprocess.run(["mmseqs", "createdb", tgt_fa, tgt_db], check=True)
        print(f"[Similarity] Searching {label} against ref (>{int(similarity_threshold*100)}% id)...")
        alis = os.path.join(tmp, "alis")
        subprocess.run(["mmseqs", "search", tgt_db, ref_db, alis, tmp, "--min-seq-id", str(similarity_threshold)], check=True)
        out_tsv = os.path.join(tmp, "out.tsv")
        subprocess.run(["mmseqs", "convertalis", tgt_db, ref_db, alis, out_tsv, "--format-output", "query,target,pident"], check=True)
        drop = set()
        with open(out_tsv, "r") as f:
            for line in f:
                parts = line.strip().split("\t")
                if len(parts) >= 3:
                    try:
                        pident = float(parts[2])
                    except ValueError:
                        continue
                    if pident >= similarity_threshold * 100.0:
                        drop.add(parts[0])
        kept = set(pid for pid in target_ids if pid not in drop)
        if drop:
            print(f"[Similarity] Removed {len(drop)} {label} proteins (>= {int(similarity_threshold*100)}% id).")
        return kept
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def union_by_similarity(fasta_path: str, uf, min_seq_id: float, tmp_dir: str) -> None:
    import os
    import subprocess
    db = os.path.join(tmp_dir, "db_all")
    alis = os.path.join(tmp_dir, "alis_all")
    out_tsv = os.path.join(tmp_dir, "sim.tsv")
    subprocess.run(["mmseqs", "createdb", fasta_path, db], check=True)
    # self-search: union anything ≥ min_seq_id
    subprocess.run(["mmseqs", "search", db, db, alis, tmp_dir, "--min-seq-id", str(min_seq_id)], check=True)
    subprocess.run(["mmseqs", "convertalis", db, db, alis, out_tsv, "--format-output", "query,target,pident"], check=True)
    with open(out_tsv, "r") as f:
        for line in f:
            q, t, pid = line.rstrip("\n").split("\t")
            if q != t and float(pid) >= min_seq_id * 100.0:
                uf.union(q, t)
