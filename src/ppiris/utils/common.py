import os
import random
import gzip
import numpy as np
import torch
from typing import Sequence, Optional, Dict, Any, List, Iterable, Tuple, IO

def set_seed(seed: int):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

def get_device() -> str:
    return "cuda" if torch.cuda.is_available() else "cpu"

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def timestamp_dir(root: str, prefix: str) -> str:
    """Create (and return) a timestamped directory under root."""
    import time
    ensure_dir(root)
    d = os.path.join(root, time.strftime(f"{prefix}_%Y%m%d_%H%M%S"))
    ensure_dir(d)
    return d

def logits_to_prob_np(logits: Sequence[float]) -> np.ndarray:
    """Stable sigmoid for iterable of logits -> numpy probs."""
    x = np.asarray(logits, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-x))


def save_checkpoint(model: torch.nn.Module,
                    optimizer: Optional[torch.optim.Optimizer],
                    path: str,
                    epoch: int,
                    best_metric: str,
                    best_score: float,
                    extra: Optional[Dict[str, Any]] = None):
    """Unified checkpoint saver."""
    ckpt = {
        "epoch": epoch,
        "model_state_dict": model.state_dict(),
        "best_metric": best_metric,
        "best_score": best_score,
    }
    if optimizer is not None:
        ckpt["optimizer_state_dict"] = optimizer.state_dict()
    if extra:
        ckpt.update(extra)
    ensure_dir(os.path.dirname(path) or ".")
    torch.save(ckpt, path)

def load_checkpoint(path: str,
                    model: torch.nn.Module,
                    optimizer: Optional[torch.optim.Optimizer] = None,
                    map_location: str = "cpu") -> Dict[str, Any]:
    """Load checkpoint; returns the checkpoint dict."""
    ckpt = torch.load(path, map_location=map_location)
    state = ckpt.get("model_state_dict", ckpt)
    model.load_state_dict(state)
    if optimizer and "optimizer_state_dict" in ckpt:
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    return ckpt

def apply_grad_clip(model: torch.nn.Module, method: str, value: float):
    """Apply gradient clipping (norm or value)."""
    if method == "norm":
        torch.nn.utils.clip_grad_norm_(model.parameters(), value)
    elif method == "value":
        torch.nn.utils.clip_grad_value_(model.parameters(), value)
    else:
        raise ValueError(f"Unsupported grad clip method: {method}")


# fasta helpers
def open_text_maybe_gzip(path: str, mode: str = "rt") -> IO:
    """Open a plain or .gz text file transparently."""
    if path.endswith(".gz"):
        return gzip.open(path, mode)  # type: ignore[return-value]
    return open(path, mode)

def iterate_fasta(path: str) -> Iterable[Tuple[str, str]]:
    """Yield (id, raw_sequence) from a FASTA(.gz)."""
    from Bio import SeqIO
    with open_text_maybe_gzip(path, "rt") as fh:
        for rec in SeqIO.parse(fh, "fasta"):
            yield rec.id, str(rec.seq)

# embeddings
def create_id_emb_datasets(h5file, emb_dim: int, ids_key: str = "ids", emb_key: str = "embeddings"):
    import h5py
    vstr = h5py.special_dtype(vlen=str)
    ids_ds = h5file.create_dataset(ids_key, (0,), maxshape=(None,), dtype=vstr)
    emb_ds = h5file.create_dataset(emb_key, (0, emb_dim), maxshape=(None, emb_dim), dtype=np.float32)
    return ids_ds, emb_ds

def append_id_emb_batch(ids_ds, emb_ds, ids: List[str], emb: np.ndarray) -> int:
    """Append a batch of ids (len=B) and emb (B, D). Returns new total size."""
    b = len(ids)
    if b == 0:
        return ids_ds.shape[0]
    start = ids_ds.shape[0]
    ids_ds.resize(start + b, axis=0)
    emb_ds.resize(start + b, axis=0)
    ids_ds[start:start + b] = np.asarray(ids, dtype=object)
    emb_ds[start:start + b] = emb
    return start + b

__all__ = [
    "set_seed","get_device","ensure_dir","timestamp_dir","logits_to_prob_np",
    "save_checkpoint","load_checkpoint","apply_grad_clip","open_text_maybe_gzip","iterate_fasta",
    "create_id_emb_datasets","append_id_emb_batch"
]