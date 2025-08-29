import os
import tempfile
import h5py
import numpy as np
import torch
import pytest
from ppiris.training_and_inference.config import ESM_PROST_DIM
from ppiris.training_and_inference.data_io import load_per_sequence_embeddings
from ppiris.models import ppIRIS

def test_embeddings_wrong_dim_passes_loader_current_behavior():
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "bad.h5")
        with h5py.File(p, "w") as f:
            f.create_dataset("BAD", data=np.random.randn(ESM_PROST_DIM - 1).astype(np.float32))
        out = load_per_sequence_embeddings(p, {"BAD"})
        assert "BAD" in out
        assert out["BAD"].shape[0] == (ESM_PROST_DIM - 1)

def test_model_rejects_wrong_dim_tensor():
    model = ppIRIS(input_dim=ESM_PROST_DIM)
    wrong = torch.randn(1, 2, ESM_PROST_DIM - 1)
    with pytest.raises(Exception):
        model(wrong)
