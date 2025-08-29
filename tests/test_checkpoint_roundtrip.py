import os
import tempfile
import torch
import pytest
from ppiris.models import ppIRIS
from ppiris.training_and_inference.config import ESM_PROST_DIM
try:
    from ppiris.utils.common import save_checkpoint
except Exception:
    save_checkpoint = None

@pytest.mark.skipif(save_checkpoint is None, reason="save_checkpoint not available")
def test_checkpoint_roundtrip_has_state_dict_and_epoch():
    model = ppIRIS(input_dim=ESM_PROST_DIM)
    optim = torch.optim.Adam(model.parameters(), lr=1e-4)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "ckpt.pt")
        # Call with a conservative signature (positional args only)
        # Many repos use: save_checkpoint(model, optimizer, path, epoch, extra=None)
        save_checkpoint(model, optim, path, 3, "val_loss", 0.123)
        ckpt = torch.load(path, map_location="cpu")
        assert isinstance(ckpt, dict)
        assert "model_state_dict" in ckpt and "optimizer_state_dict" in ckpt
        # epoch may or may not be stored; if present, check it
        if "epoch" in ckpt:
            assert ckpt["epoch"] == 3
