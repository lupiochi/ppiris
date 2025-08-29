#!/usr/bin/env python3
"""Split logic, negatives, verification, and writers."""
from typing import Dict, List, Set, Tuple
from collections import defaultdict
import random
import numpy as np
import h5py

RANDOM_SEED = 123
random.seed(RANDOM_SEED)
np.random.seed(RANDOM_SEED)

def _superclusters_from_unionfind(uf) -> Dict[str, Set[str]]:
    groups = defaultdict(set)
    for node in list(uf.parent.keys()):
        root = uf.find(node)
        groups[root].add(node)
    return groups

def two_way_split_by_source(uf, train_ratio: float, protein_sources: Dict[str, str]) -> Tuple[Set[str], Set[str]]:
    from collections import defaultdict
    def superclusters():
        groups = defaultdict(set)
        for node in list(uf.parent.keys()):
            groups[uf.find(node)].add(node)
        return list(groups.values())

    clusters = superclusters()
    human_clusters, bact_clusters, mixed = [], [], []
    for clus in clusters:
        srcs = set(protein_sources.get(p, "unknown") for p in clus)
        if srcs == {"human"}:
            human_clusters.append(clus)
        elif srcs == {"bacterial"}:
            bact_clusters.append(clus)
        else:
            mixed.append(clus)

    def assign(clusters, ratio):
        clusters = sorted(clusters, key=len, reverse=True)
        target = int(ratio * sum(len(c) for c in clusters))
        tr, va = set(), set()
        nt, nv = 0, 0
        for c in clusters:
            # place c where it keeps nt closest to target
            if abs((nt + len(c)) - target) <= abs(nt - target):
                tr |= c; nt += len(c)
            else:
                va |= c; nv += len(c)
        return tr, va

    tr_h, va_h = assign(human_clusters, train_ratio)
    tr_b, va_b = assign(bact_clusters, train_ratio)

    # Distribute mixed proportional to ratio
    tr_m, va_m = assign(mixed, train_ratio)

    train = tr_h | tr_b | tr_m
    val = va_h | va_b | va_m
    tot = len(train) + len(val)
    print(f"[Split] Train={len(train)} ({len(train)/tot:.2%}) | Val={len(val)} ({len(val)/tot:.2%})")
    return train, val


def parse_pairs_by_split(pairs_tsv: str, train_ids: Set[str], val_ids: Set[str]) -> Tuple[Set[Tuple[str,str]], Set[Tuple[str,str]]]:
    train_pos, val_pos = set(), set()
    with open(pairs_tsv, "r") as f:
        header = f.readline()
        for line in f:
            a, b, *_ = line.strip().split("\t")
            pair = (a, b) if a <= b else (b, a)
            if a in train_ids and b in train_ids:
                train_pos.add(pair)
            elif a in val_ids and b in val_ids:
                val_pos.add(pair)
    print(f"[Pairs] Train+={len(train_pos)} | Val+={len(val_pos)}")
    return train_pos, val_pos

def generate_negatives_by_source(
    proteins: Set[str], pos_pairs: Set[Tuple[str,str]], total_negatives: int, protein_sources: Dict[str,str]
) -> Set[Tuple[str,str]]:
    """Sample negatives within-source (human-human, bacterial-bacterial)."""
    negs: Set[Tuple[str,str]] = set()
    proteins = list(proteins)
    
    humans = [p for p in proteins if protein_sources.get(p) == "human"]
    bacts  = [p for p in proteins if protein_sources.get(p) == "bacterial"]
    
    total_p = len(humans) + len(bacts)
    need_h = int(total_negatives * (len(humans) / total_p)) if total_p else 0
    need_b = total_negatives - need_h
    
    def sample(pool: List[str], need: int, already: Set[Tuple[str,str]]):
        tries = 0
        max_tries = max(need * 100, 1000)
        while len(already) < need and tries < max_tries:
            if len(pool) < 2:
                break
            a, b = random.sample(pool, 2)
            if a > b: a, b = b, a
            if (a,b) not in pos_pairs and (a,b) not in negs:
                already.add((a,b))
            tries += 1
    
    human_negs: Set[Tuple[str,str]] = set()
    bact_negs: Set[Tuple[str,str]] = set()
    sample(humans, need_h, human_negs)
    sample(bacts, need_b, bact_negs)
    negs = human_negs | bact_negs
    return negs

def write_hdf5(path: str, rows: List[Tuple[str,str,int]]) -> None:
    import numpy as np
    p1 = np.array([r[0] for r in rows], dtype=h5py.string_dtype("utf-8"))
    p2 = np.array([r[1] for r in rows], dtype=h5py.string_dtype("utf-8"))
    y  = np.array([r[2] for r in rows], dtype="i")
    with h5py.File(path, "w") as f:
        f.create_dataset("protein1", data=p1)
        f.create_dataset("protein2", data=p2)
        f.create_dataset("label", data=y)
    print(f"[Write] {len(rows)} rows → {path}")

def verify_no_leakage(train_ids: Set[str], val_ids: Set[str], uf) -> None:
    inter = train_ids & val_ids
    if inter:
        print(f"[Leakage] ERROR: {len(inter)} proteins are in both splits!")
    else:
        print("[Leakage] PASS: Disjoint protein sets.")

