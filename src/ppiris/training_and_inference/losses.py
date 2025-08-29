
import torch
import torch.nn as nn
import torch.nn.functional as F

class WeightedBCELoss(nn.Module):
    """Binary cross-entropy with a fixed positive-class weight.
    Pass pos_weight = (neg/pos) (optionally clipped) computed from the TRAIN SET.
    """
    def __init__(self, pos_weight: float = 1.0, reduction: str = 'mean') -> None:
        super(WeightedBCELoss, self).__init__()
        self.register_buffer('pos_weight_tensor', torch.tensor(float(pos_weight)))
        self.reduction = reduction

    def forward(self, inputs: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        # Per-sample weights: positives get pos_weight, negatives weight=1
        weights = torch.ones_like(targets, device=inputs.device)
        weights[targets > 0] = self.pos_weight_tensor.to(inputs.device)
        return F.binary_cross_entropy_with_logits(inputs, targets, weight=weights, reduction=self.reduction)