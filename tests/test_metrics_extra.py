import numpy as np
from ppiris.training_and_inference.metrics import (
    compute_metrics_full, find_best_threshold_by_metric,
    recall_at_top_k
)

def test_best_f1_beats_default_threshold():
    y_true = np.array([0,0,0,1,1,1])
    y_prob = np.array([0.1,0.2,0.3,0.55,0.8,0.9])
    acc, spec, prec, rec, bal_acc, f1, mcc, *_ = compute_metrics_full(y_true, y_prob, 0.5)
    thr, f1_best = find_best_threshold_by_metric("F1", y_true, y_prob)
    assert f1_best + 1e-12 >= f1

def test_precision_recall_at_topk_monotonic():
    y_true = np.array([0,1,0,1,0,1,0,1,0,1])
    y_prob = np.array([0.05,0.9,0.2,0.8,0.1,0.85,0.4,0.7,0.3,0.6])
    # larger k should not decrease recall; precision may go down or up depending on distribution, so we check recall monotonicity
    recalls = [recall_at_top_k(y_true, y_prob, k) for k in (0.1, 0.2, 0.3, 0.5, 1.0)]
    assert all(x2 + 1e-12 >= x1 for x1, x2 in zip(recalls, recalls[1:]))
