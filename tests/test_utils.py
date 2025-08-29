import torch
from ppiris.utils.common import set_seed

def test_set_seed_determinism():
    set_seed(123)
    a = torch.randn(3,3)
    set_seed(123)
    b = torch.randn(3,3)
    assert torch.allclose(a, b)
