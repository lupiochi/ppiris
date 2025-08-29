import numpy as np
from ppiris.training_and_inference.metrics import compute_confusion, compute_metrics_full, find_best_threshold_by_metric, precision_at_top_k, recall_at_top_k

def test_confusion_and_metrics():
    y_true = np.array([0,0,1,1])
    y_prob = np.array([0.1, 0.8, 0.6, 0.4])
    TP, TN, FP, FN = compute_confusion(y_true, y_prob, 0.5)
    assert (TP, TN, FP, FN) == (1,1,1,1)
    acc, spec, prec, rec, bal_acc, f1, mcc, *_ = compute_metrics_full(y_true, y_prob, 0.5)
    if (prec + rec) > 0:
        assert abs(f1 - (2 * prec * rec / (prec + rec))) < 1e-6
    else:
        assert f1 == 0.0

def test_best_thresholds_and_at_k():
    y_true = np.array([0,0,0,1,1,1])
    y_prob = np.array([0.1,0.2,0.3,0.55,0.8,0.9])
    thr_f1, f1 = find_best_threshold_by_metric("F1", y_true, y_prob)
    assert 0.3 <= thr_f1 <= 0.9
    p_at1 = precision_at_top_k(y_true, y_prob, 0.5)  # top 50%
    r_at1 = recall_at_top_k(y_true, y_prob, 0.5)
    assert 0 <= p_at1 <= 1 and 0 <= r_at1 <= 1
