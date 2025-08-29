
import os
import time
import h5py
import torch
import pandas as pd
from typing import Dict, Iterable, List
from .config import ESM_PROST_DIM

# ---------------------------------------------------------------
# Global tracking for reporting (train/val pairs & embedding coverage)
# ---------------------------------------------------------------
_SPLIT_PAIR_COUNTS: Dict[str, int] = {}
_SPLIT_PROTEIN_SETS: Dict[str, set] = {}
_PRINTED_TRAINVAL_SUMMARY = False

_TOTAL_UNIQUE_PROTEINS: int = 0
_LOADED_PROTEINS: set = set()
_EMBED_SUMMARY_PRINTED = False
_EMBED_CALL_COUNT = 0

# ------------------------------
# Dataset loading
# ------------------------------
def load_split_df(dataset_dir: str, split: str) -> pd.DataFrame:
    """Load a split as HDF5 (preferred) or CSV.
    Required columns: protein1, protein2, label
    """
    h5_path = os.path.join(dataset_dir, f"{split}.h5")
    if os.path.exists(h5_path):
        with h5py.File(h5_path, 'r') as f:
            p1 = f['protein1'][:]
            p2 = f['protein2'][:]
            lbl = f['label'][:]
        # decode potential bytes
        p1 = [s.decode('utf-8') if isinstance(s, (bytes, bytearray)) else str(s) for s in p1]
        p2 = [s.decode('utf-8') if isinstance(s, (bytes, bytearray)) else str(s) for s in p2]
        df = pd.DataFrame({'protein1': p1, 'protein2': p2, 'label': lbl})
        df["label"] = df["label"].astype(int)
    else:
        csv_path = os.path.join(dataset_dir, f"{split}.csv")
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"No split found at {h5_path} or {csv_path}")
        df = pd.read_csv(csv_path)
    # tracking & reporting
    try:
        global _PRINTED_TRAINVAL_SUMMARY, _SPLIT_PAIR_COUNTS, _SPLIT_PROTEIN_SETS, _TOTAL_UNIQUE_PROTEINS
        _SPLIT_PAIR_COUNTS[split] = len(df)
        _SPLIT_PROTEIN_SETS[split] = set(df['protein1']) | set(df['protein2'])
        if 'train' in _SPLIT_PAIR_COUNTS and 'val' in _SPLIT_PAIR_COUNTS and not _PRINTED_TRAINVAL_SUMMARY:
            train_cnt = _SPLIT_PAIR_COUNTS.get('train', 0)
            val_cnt = _SPLIT_PAIR_COUNTS.get('val', 0)
            total_unique = len(set().union(*_SPLIT_PROTEIN_SETS.values()))
            _TOTAL_UNIQUE_PROTEINS = total_unique
            print(f"Training pairs: {train_cnt}, Validation pairs: {val_cnt}")
            print(f"Total unique proteins across all datasets: {total_unique}")
            _PRINTED_TRAINVAL_SUMMARY = True
    except Exception:
        pass
    return df

# ------------------------------
# Embeddings loading
# ------------------------------
def _load_ids_embeddings_layout(f: h5py.File) -> List[str]:
    if 'ids' in f and 'embeddings' in f:
        ids = f['ids'][:]
        ids = [s.decode('utf-8') if isinstance(s, (bytes, bytearray)) else str(s) for s in ids]
        return ids
    return []

def load_per_sequence_embeddings(embeddings_file: str, proteins: Iterable[str]) -> Dict[str, torch.Tensor]:
    if not os.path.exists(embeddings_file):
        raise FileNotFoundError(f"Embeddings file not found: {embeddings_file}")

    # Infer source name (heuristic)

    source_name = os.path.splitext(os.path.basename(embeddings_file))[0]

    global _LOADED_PROTEINS, _TOTAL_UNIQUE_PROTEINS, _EMBED_SUMMARY_PRINTED, _EMBED_CALL_COUNT
    _EMBED_CALL_COUNT += 1

    # Ensure proteins list is unique but keep original count reference for reporting
    proteins_unique = list(dict.fromkeys(proteins))
    total_needed = len(proteins_unique)

    print(f"\nLoading {source_name} embeddings from: {embeddings_file}")

    # Pre-scan to count availability before loading for timing clarity
    with h5py.File(embeddings_file, 'r') as f:
        ids = _load_ids_embeddings_layout(f)
        if ids:
            ids_set = set(ids)
        else:
            ids_set = set(f.keys())
        in_file = [p for p in proteins_unique if p in ids_set]
        print(f"  Found {len(in_file)} out of {total_needed} proteins in file")

    t0 = time.perf_counter()
    embs: Dict[str, torch.Tensor] = {}
    with h5py.File(embeddings_file, 'r') as f:
        if ids:
            id2idx = {pid: i for i, pid in enumerate(ids)}
            for p in in_file:
                embs[p] = torch.tensor(f['embeddings'][id2idx[p]], dtype=torch.float32)
        else:
            for p in in_file:
                embs[p] = torch.tensor(f[p][()], dtype=torch.float32)
    elapsed = time.perf_counter() - t0
    print(f"Successfully loaded per-sequence embeddings for {len(embs)} proteins")
    print(f"Loading time: {elapsed:.2f} seconds")

    # Coverage accounting
    newly_added = 0
    for pid in embs.keys():
        if pid not in _LOADED_PROTEINS:
            _LOADED_PROTEINS.add(pid)
            newly_added += 1
    remaining = max(_TOTAL_UNIQUE_PROTEINS - len(_LOADED_PROTEINS), 0) if _TOTAL_UNIQUE_PROTEINS else 0
    if newly_added:
        print(f"Added {newly_added} proteins from {source_name} embeddings")
    print(f"Proteins remaining to find: {remaining}")

    if remaining == 0 and not _EMBED_SUMMARY_PRINTED and _TOTAL_UNIQUE_PROTEINS:
        print("All proteins found! No need to check remaining embedding sources.")
        coverage = (len(_LOADED_PROTEINS) / _TOTAL_UNIQUE_PROTEINS) if _TOTAL_UNIQUE_PROTEINS else 0.0
        print(f"\nTotal protein coverage: {coverage:.2%} ({len(_LOADED_PROTEINS)}/{_TOTAL_UNIQUE_PROTEINS})")
        print(f"Final embedding dictionary contains {len(_LOADED_PROTEINS)} proteins")
        print(f"Loaded embeddings for {len(_LOADED_PROTEINS)} proteins.")
        _EMBED_SUMMARY_PRINTED = True

    return embs

class CombinedEmbeddingDict:
    """Resolve embeddings from one or two sources transparently."""
    def __init__(self, primary: Dict[str, torch.Tensor], secondary: Dict[str, torch.Tensor] = None):
        self.primary = primary or {}
        self.secondary = secondary or {}
    def __contains__(self, key: str) -> bool:
        return key in self.primary or key in self.secondary
    def __getitem__(self, key: str) -> torch.Tensor:
        if key in self.primary:
            return self.primary[key]
        if key in self.secondary:
            return self.secondary[key]
        raise KeyError(key)
    def keys(self):
        return set(self.primary.keys()) | set(self.secondary.keys())

# ------------------------------
# Torch dataset
# ------------------------------
import torch.utils.data as data

class PPIDataset(data.Dataset):
    def __init__(self, df: pd.DataFrame, emb_resolver: CombinedEmbeddingDict):
        # Filter pairs missing either embedding
        mask = df['protein1'].isin(emb_resolver.keys()) & df['protein2'].isin(emb_resolver.keys())
        dropped = (~mask).sum()
        if dropped > 0:
            print(f"[PPIDataset] Dropped {int(dropped)} pairs due to missing embeddings.")
        self.df = df[mask].reset_index(drop=True)
        self.emb = emb_resolver

        sample_key = next(iter(self.emb.keys()))
        if self.emb[sample_key].numel() != ESM_PROST_DIM:
            raise ValueError(f"Expected embedding dim={ESM_PROST_DIM}, got {self.emb[sample_key].numel()}")

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        p1, p2, lbl = row['protein1'], row['protein2'], float(row['label'])
        emb1 = self.emb[p1]
        emb2 = self.emb[p2]
        pair = torch.stack([emb1, emb2], dim=0)
        return pair, torch.tensor(lbl, dtype=torch.float32)

# ------------------------------
# FASTA parsing (for prediction utility)
# ------------------------------
from Bio import SeqIO

def parse_fasta_ids(fasta_path: str):
    ids = []
    for rec in SeqIO.parse(fasta_path, "fasta"):
        ids.append(rec.id)
    return ids
