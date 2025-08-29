import os
import tempfile
import h5py
import numpy as np
import torch
from ppiris.training_and_inference.config import ESM_PROST_DIM
from ppiris.training_and_inference.data_io import load_per_sequence_embeddings, CombinedEmbeddingDict

def test_combined_embedding_primary_wins_over_secondary():
    with tempfile.TemporaryDirectory() as tmp:
        p1 = os.path.join(tmp, "primary.h5")
        p2 = os.path.join(tmp, "secondary.h5")
        with h5py.File(p1, "w") as f:
            f.create_dataset("ID", data=np.ones(ESM_PROST_DIM, dtype=np.float32))
        with h5py.File(p2, "w") as f:
            f.create_dataset("ID", data=np.zeros(ESM_PROST_DIM, dtype=np.float32))
        emb1 = load_per_sequence_embeddings(p1, {"ID"})
        emb2 = load_per_sequence_embeddings(p2, {"ID"})
        ced = CombinedEmbeddingDict(emb1, emb2)
        assert "ID" in ced
        assert torch.allclose(ced["ID"], torch.ones(ESM_PROST_DIM))
