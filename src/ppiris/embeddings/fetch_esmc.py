#!/usr/bin/env python3
"""
ESM-C embedding extraction

Output format: HDF5 with datasets:
  - 'ids': vlen-string array of protein IDs
  - 'embeddings': float32 array of shape (N, D)
"""
import argparse
import multiprocessing
from typing import Iterable, List

import h5py
import torch
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm
from Bio import SeqIO

# ESMC SDK imports
from esm.models.esmc import ESMC
from esm.sdk.api import ESMProtein, LogitsConfig

from ppiris.utils.common import (
    get_device,
    open_text_maybe_gzip,
    create_id_emb_datasets,
    append_id_emb_batch,
)

DEVICE = get_device()

class ProteinDatasetESM(Dataset):
    def __init__(self, fasta_file: str):
        self.ids: List[str] = []
        self.sequences: List[str] = []
        with open_text_maybe_gzip(fasta_file, "rt") as fh:
            for rec in SeqIO.parse(fh, "fasta"):
                self.ids.append(rec.id)
                self.sequences.append(str(rec.seq))

    def __len__(self): return len(self.ids)
    def __getitem__(self, idx): return self.sequences[idx], self.ids[idx]

def load_esmc(model_name: str = "esmc_300m") -> ESMC:
    model = ESMC.from_pretrained(model_name).to(DEVICE)
    model.eval()
    return model

def attention_pool(token_embeddings: torch.Tensor) -> torch.Tensor:
    """Dot-product attention pooling over length dimension.
    token_embeddings: (L, D) -> returns (D,)"""
    context = token_embeddings.mean(dim=0, keepdim=True)      # (1, D)
    scores = torch.matmul(token_embeddings, context.t()).squeeze(1)  # (L,)
    weights = torch.softmax(scores, dim=0).unsqueeze(1)       # (L, 1)
    return (token_embeddings * weights).sum(dim=0)            # (D,)

@torch.no_grad()
def extract_batch(model: ESMC, sequences: Iterable[str]) -> torch.Tensor:
    """Extract attention-pooled ESM-C embeddings for a batch of sequences.
    Returns tensor of shape (B, D).
    """
    out = []
    for seq in sequences:
        prot = ESMProtein(sequence=seq)
        prot_tensor = model.encode(prot)
        logits = model.logits(prot_tensor, LogitsConfig(sequence=True, return_embeddings=True))
        tok = logits.embeddings.squeeze(0)  # (L, D)
        pooled = attention_pool(tok)
        out.append(pooled.unsqueeze(0))
    return torch.cat(out, dim=0)

def run_esmc_extraction(fasta: str, output_h5: str, model_name: str = "esmc_300m",
                        batch_size: int = 32, num_workers: int = None) -> None:
    """Stream ESM-C embeddings to HDF5 (ids + embeddings)."""
    print(f"[ESMC] Device: {DEVICE}")
    model = load_esmc(model_name)
    ds = ProteinDatasetESM(fasta)
    if num_workers is None:
        num_workers = min(16, multiprocessing.cpu_count())
    dl = DataLoader(ds, batch_size=batch_size, shuffle=False,
                    num_workers=num_workers, pin_memory=True)

    # Prime first batch to get embedding dim
    it = iter(dl)
    try:
        first_seqs, first_ids = next(it)
    except StopIteration:
        raise ValueError("No sequences found in FASTA.")
    first_emb = extract_batch(model, first_seqs)
    D = int(first_emb.size(1))

    with h5py.File(output_h5, "w") as h5:
        ids_ds, emb_ds = create_id_emb_datasets(h5, D)
        n = append_id_emb_batch(ids_ds, emb_ds, list(first_ids), first_emb.cpu().numpy())
        for seqs, ids in tqdm(it, total=(len(dl)-1), desc="ESMC batches"):
            emb = extract_batch(model, seqs).cpu().numpy()
            n = append_id_emb_batch(ids_ds, emb_ds, list(ids), emb)

    print(f"[ESMC] Saved {n} embeddings to {output_h5} (dim={D}).")

def main():
    ap = argparse.ArgumentParser(description="Extract ESM-C embeddings to HDF5 (ids + embeddings)")
    ap.add_argument("--fasta", required=True, help="Input FASTA (.fa|.fasta[.gz])")
    ap.add_argument("--output", required=True, help="Output HDF5 path")
    ap.add_argument("--model", default="esmc_300m", help="ESM-C model name (default: esmc_300m)")
    ap.add_argument("--batch_size", type=int, default=32)
    ap.add_argument("--workers", type=int, default=None, help="DataLoader workers (default: auto)")
    args = ap.parse_args()
    run_esmc_extraction(args.fasta, args.output, model_name=args.model,
                        batch_size=args.batch_size, num_workers=args.workers)

if __name__ == "__main__":
    main()
