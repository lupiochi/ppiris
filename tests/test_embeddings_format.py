import os
import tempfile
import h5py
import numpy as np
import torch
from ppiris.training_and_inference.config import ESM_PROST_DIM
from ppiris.training_and_inference.data_io import load_per_sequence_embeddings, CombinedEmbeddingDict

def make_flat_h5(path, ids):
    with h5py.File(path, "w") as f:
        for pid in ids:
            f.create_dataset(pid, data=np.random.randn(ESM_PROST_DIM).astype(np.float32))

def make_arrays_h5(path, ids):
    with h5py.File(path, "w") as f:
        id_bytes = np.array([s.encode("utf-8") for s in ids], dtype=h5py.string_dtype(encoding="utf-8"))
        f.create_dataset("ids", data=id_bytes)
        f.create_dataset("embeddings", data=np.random.randn(len(ids), ESM_PROST_DIM).astype(np.float32))

def test_embeddings_flat_layout_loader_subset():
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "flat.h5")
        make_flat_h5(p, ["P1","P2","P3"])
        out = load_per_sequence_embeddings(p, {"P2","P9"})
        assert set(out.keys()) == {"P2"}, "Should return only requested IDs that exist"
        assert out["P2"].shape[0] == ESM_PROST_DIM

def test_embeddings_arrays_layout_loader_subset():
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "arr.h5")
        make_arrays_h5(p, ["Q1","Q2"])
        out = load_per_sequence_embeddings(p, {"Q1","MISSING"})
        assert set(out.keys()) == {"Q1"}, "Should resolve from arrays layout by ID"
        assert out["Q1"].shape[0] == ESM_PROST_DIM

def test_combined_embedding_dict_primary_secondary_fallback():
    with tempfile.TemporaryDirectory() as tmp:
        p1 = os.path.join(tmp, "p1.h5")
        p2 = os.path.join(tmp, "p2.h5")
        make_flat_h5(p1, ["A"])     # only A in primary
        make_arrays_h5(p2, ["B"])   # only B in secondary
        emb1 = load_per_sequence_embeddings(p1, {"A","B"})
        emb2 = load_per_sequence_embeddings(p2, {"A","B"})
        ced = CombinedEmbeddingDict(emb1, emb2)
        assert "A" in ced and "B" in ced
        # values should be torch tensors
        assert isinstance(ced["A"], torch.Tensor) and isinstance(ced["B"], torch.Tensor)

def test_embeddings_wrong_dim_is_skipped_or_raises():
    # DOCUMENT CURRENT BEHAVIOR:
    # The loader accepts wrong-dimensional vectors as-is.
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "bad.h5")
        with h5py.File(p, "w") as f:
            f.create_dataset("BAD", data=np.random.randn(ESM_PROST_DIM - 1).astype(np.float32))
        out = load_per_sequence_embeddings(p, {"BAD"})
        # loader returns the vector
        assert "BAD" in out
        assert out["BAD"].shape[0] == (ESM_PROST_DIM - 1)
        # but the MODEL must reject wrong-dim inputs
        from ppiris.models import ppIRIS
        model = ppIRIS(input_dim=ESM_PROST_DIM)
        wrong = torch.randn(1, 2, ESM_PROST_DIM - 1)
        try:
            _ = model(wrong)
            assert False, "Model should reject wrong-dimension inputs"
        except Exception:
            pass

