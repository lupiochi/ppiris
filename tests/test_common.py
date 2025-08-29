import os
import tempfile
import h5py
import numpy as np
import torch
from ppiris.training_and_inference.config import ESM_PROST_DIM
from ppiris.utils.common import set_seed
from ppiris.training_and_inference.data_io import load_per_sequence_embeddings, CombinedEmbeddingDict
from ppiris.models import ppIRIS

def make_h5_per_id(tmp):
    path = os.path.join(tmp, "embeds.h5")
    with h5py.File(path, "w") as f:
        for pid in ["A","B","C","D"]:
            f.create_dataset(pid, data=np.random.randn(ESM_PROST_DIM).astype(np.float32))
    return path

def test_embeddings_loader_per_id():
    with tempfile.TemporaryDirectory() as tmp:
        path = make_h5_per_id(tmp)
        emb = load_per_sequence_embeddings(path, {"A","B"})
        assert set(emb.keys()) == {"A","B"}
        assert emb["A"].shape[0] == ESM_PROST_DIM

def test_combined_embedding_dict_fallback():
    with tempfile.TemporaryDirectory() as tmp:
        path1 = os.path.join(tmp, "p1.h5")
        path2 = os.path.join(tmp, "p2.h5")
        with h5py.File(path1, "w") as f:
            f.create_dataset("A", data=np.ones(ESM_PROST_DIM, dtype=np.float32))
        with h5py.File(path2, "w") as f:
            f.create_dataset("B", data=np.zeros(ESM_PROST_DIM, dtype=np.float32))
        from ppiris.training_and_inference.data_io import load_per_sequence_embeddings
        emb1 = load_per_sequence_embeddings(path1, {"A","B"})
        emb2 = load_per_sequence_embeddings(path2, {"A","B"})
        ced = CombinedEmbeddingDict(emb1, emb2)
        assert "A" in ced and "B" in ced
        assert np.allclose(ced["A"].numpy(), 1.0)
        assert np.allclose(ced["B"].numpy(), 0.0)

def test_model_forward_shape_cpu():
    set_seed(0)
    device = "cpu"
    model = ppIRIS(input_dim=ESM_PROST_DIM).to(device)
    X = torch.randn(4, 2, ESM_PROST_DIM, device=device)
    out = model(X)
    assert out.shape == (4,1)
