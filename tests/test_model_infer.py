import torch
from ppiris.models import ppIRIS
from ppiris.training_and_inference.config import ESM_PROST_DIM

def test_model_forward_batch_and_prob_range():
    model = ppIRIS(input_dim=ESM_PROST_DIM).eval()
    X = torch.randn(5, 2, ESM_PROST_DIM)
    with torch.no_grad():
        logits = model(X)
        assert logits.shape == (5,1)
        probs = torch.sigmoid(logits)
        assert torch.all((probs >= 0.0) & (probs <= 1.0))
