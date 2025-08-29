
import numpy as np
from typing import Tuple, Dict, Any
from sklearn.metrics import roc_auc_score, average_precision_score, precision_recall_curve
import torch
from ppiris.utils.common import logits_to_prob_np

def compute_sample_weights(y_true: np.ndarray) -> np.ndarray:
    y_true = np.asarray(y_true).astype(int)
    pos = (y_true == 1).sum()
    neg = (y_true == 0).sum()
    if pos == 0 or neg == 0:
        return np.ones_like(y_true, dtype=float)
    w_pos = len(y_true) / (2 * pos)
    w_neg = len(y_true) / (2 * neg)
    return np.where(y_true == 1, w_pos, w_neg).astype(float)

def compute_confusion(y_true: np.ndarray, y_prob: np.ndarray, threshold: float) -> Tuple[int, int, int, int]:
    y_pred = (y_prob >= threshold).astype(int)
    TP = int(((y_pred == 1) & (y_true == 1)).sum())
    TN = int(((y_pred == 0) & (y_true == 0)).sum())
    FP = int(((y_pred == 1) & (y_true == 0)).sum())
    FN = int(((y_pred == 0) & (y_true == 1)).sum())
    return TP, TN, FP, FN

def compute_metrics(y_true, y_pred_logits, threshold: float = 0.5):
    """
    y_true: array-like of ground-truth labels (0/1)
    y_pred_logits: array-like of raw model logits
    threshold: probability decision threshold applied after sigmoid
    """
    y_true = np.asarray(y_true).astype(int)
    logits = np.asarray(y_pred_logits)
    y_prob = logits_to_prob_np(logits)

    TP, TN, FP, FN = compute_confusion(y_true, y_prob, threshold)
    total = TP + TN + FP + FN

    acc = (TP + TN) / total if total > 0 else 0.0
    prec = TP / (TP + FP) if (TP + FP) > 0 else 0.0
    rec = TP / (TP + FN) if (TP + FN) > 0 else 0.0
    spec = TN / (TN + FP) if (TN + FP) > 0 else 0.0
    bal_acc = (rec + spec) / 2.0 if (rec + spec) > 0 else 0.0
    f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0

    num = TP * TN - FP * FN
    denom = float(TP + FP) * float(TP + FN) * float(TN + FP) * float(TN + FN)
    mcc = num / np.sqrt(denom) if denom > 0 else 0.0

    return acc, spec, prec, rec, bal_acc, f1, mcc, TP, TN, FP, FN


def find_best_threshold_by_metric(metric: str, y_true, y_prob) -> Tuple[float, float]:
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob)
    thresholds = np.linspace(0.0, 1.0, 101)
    best_thr, best_val = 0.5, -1e9
    for thr in thresholds:
        TP, TN, FP, FN = compute_confusion(y_true, y_prob, thr)
        prec = TP / (TP + FP) if (TP + FP) > 0 else 0.0
        rec = TP / (TP + FN) if (TP + FN) > 0 else 0.0
        if metric == "F1":
            val = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        elif metric == "F0.5":
            beta2 = 0.25
            denom = beta2 * prec + rec
            val = (1 + beta2) * prec * rec / denom if denom > 0 else 0.0
        elif metric == "MCC":
            num = TP * TN - FP * FN
            denom = float(TP + FP) * float(TP + FN) * float(TN + FP) * float(TN + FN)
            val = num / np.sqrt(denom) if denom > 0 else 0.0
        elif metric == "val_loss":
            # Not threshold-based; keep default
            return 0.5, 0.0
        else:
            raise ValueError(f"Unsupported metric: {metric}")
        if val > best_val:
            best_val = val
            best_thr = thr
    return best_thr, best_val

def evaluate_model(model, loader, device, loss_fn=None, split_name: str = "Val") -> Dict:
    import torch
    model.eval()
    all_logits, all_labels = [], []
    total_loss, total = 0.0, 0
    with torch.no_grad():
        for X, y in loader:
            X = X.to(device)
            y = y.to(device)
            logits = model(X)  # [B,1]
            if loss_fn is not None:
                loss = loss_fn(logits, y.unsqueeze(1))
                total_loss += float(loss.item()) * X.size(0)
                total += X.size(0)
            all_logits.extend(logits.squeeze(1).cpu().numpy().tolist())
            all_labels.extend(y.cpu().numpy().tolist())

    y_prob = logits_to_prob_np(all_logits)
    y_true = np.asarray(all_labels).astype(int)
    weights = compute_sample_weights(y_true)

    try:
        roc_auc = roc_auc_score(y_true, y_prob, sample_weight=weights)
        ap = average_precision_score(y_true, y_prob, sample_weight=weights)
    except Exception:
        roc_auc, ap = 0.0, 0.0

    thr_f1, best_f1 = find_best_threshold_by_metric("F1", y_true, y_prob)
    acc, spec, prec, rec, bal_acc, f1, mcc, TP, TN, FP, FN = compute_metrics(y_true, all_logits, thr_f1)

    result = {
        "loss": (total_loss / total) if total > 0 and loss_fn is not None else float("nan"),
        "roc_auc": roc_auc,
        "average_precision": ap,
        "optimal_threshold": thr_f1,
        "metrics": {
            "accuracy": acc,
            "specificity": spec,
            "precision": prec,
            "recall": rec,
            "balanced_accuracy": bal_acc,
            "f1": f1,
            "mcc": mcc,
            "TP": TP,
            "TN": TN,
            "FP": FP,
            "FN": FN,
        },
        "raw_logits": all_logits,
        "labels": all_labels,
    }
    return result

def sigmoid_np(x):
    x = np.asarray(x)
    return 1.0 / (1.0 + np.exp(-x))

def compute_metrics_full(y_true_logits, y_pred_logits, threshold: float):
    """Comprehensive metrics returning confusion components and derived stats.

    Parameters
    ----------
    y_true_logits : array-like
        Ground truth labels (0/1).
    y_pred_logits : array-like
        Raw logits.
    threshold : float
        Decision threshold applied after sigmoid.
    """
    y_true = np.asarray(y_true_logits).astype(int)
    logits = np.asarray(y_pred_logits)
    probs = sigmoid_np(logits)
    y_hat = (probs >= threshold).astype(int)

    TP = int(((y_hat == 1) & (y_true == 1)).sum())
    TN = int(((y_hat == 0) & (y_true == 0)).sum())
    FP = int(((y_hat == 1) & (y_true == 0)).sum())
    FN = int(((y_hat == 0) & (y_true == 1)).sum())
    total = TP + TN + FP + FN

    acc = (TP + TN) / total if total else 0.0
    precision = TP / (TP + FP) if (TP + FP) else 0.0
    recall = TP / (TP + FN) if (TP + FN) else 0.0
    specificity = TN / (TN + FP) if (TN + FP) else 0.0
    bal_acc = (recall + specificity) / 2.0 if (recall + specificity) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    num = TP * TN - FP * FN
    denom = float(TP + FP) * float(TP + FN) * float(TN + FP) * float(TN + FN)
    mcc = num / np.sqrt(denom) if denom > 0 else 0.0
    return acc, specificity, precision, recall, bal_acc, f1, mcc, TP, TN, FP, FN

def precision_at_top_k(y_true, y_prob, k_percent: float = 0.01) -> float:
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob)
    k = max(1, int(np.ceil(len(y_true) * k_percent)))
    idx = np.argsort(-y_prob)[:k]
    return float(y_true[idx].mean()) if k > 0 else 0.0

def recall_at_top_k(y_true, y_prob, k_percent: float = 0.01) -> float:
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob)
    total_pos = (y_true == 1).sum()
    if total_pos == 0:
        return 0.0
    k = max(1, int(np.ceil(len(y_true) * k_percent)))
    idx = np.argsort(-y_prob)[:k]
    return float((y_true[idx] == 1).sum() / total_pos)

def analyze_pr_curve(y_true, y_prob, weights=None) -> Dict[str, Any]:
    y_true = np.asarray(y_true).astype(int)
    precision, recall, thresholds = precision_recall_curve(y_true, y_prob, sample_weight=weights)
    f1_scores = np.zeros_like(precision[:-1])
    for i in range(len(precision) - 1):
        if precision[i] + recall[i] > 0:
            f1_scores[i] = 2 * precision[i] * recall[i] / (precision[i] + recall[i])
    max_f1_idx = int(np.argmax(f1_scores)) if len(f1_scores) else 0
    beta = 0.5
    f05_scores = np.zeros_like(precision[:-1])
    for i in range(len(precision) - 1):
        denom = beta**2 * precision[i] + recall[i]
        if denom > 0:
            f05_scores[i] = (1 + beta**2) * precision[i] * recall[i] / denom
    max_f05_idx = int(np.argmax(f05_scores)) if len(f05_scores) else 0
    ap = average_precision_score(y_true, y_prob, sample_weight=weights)
    return {
        "max_f1": {
            "f1": f1_scores[max_f1_idx] if len(f1_scores) else 0.0,
            "precision": precision[max_f1_idx] if len(precision) > max_f1_idx else 0.0,
            "recall": recall[max_f1_idx] if len(recall) > max_f1_idx else 0.0,
            "threshold": thresholds[max_f1_idx] if len(thresholds) > max_f1_idx else 1.0,
        },
        "max_f05": {
            "f05": f05_scores[max_f05_idx] if len(f05_scores) else 0.0,
            "precision": precision[max_f05_idx] if len(precision) > max_f05_idx else 0.0,
            "recall": recall[max_f05_idx] if len(recall) > max_f05_idx else 0.0,
            "threshold": thresholds[max_f05_idx] if len(thresholds) > max_f05_idx else 1.0,
        },
        "average_precision": ap,
    }

def calculate_balanced_f1(y_true, y_pred_logits, threshold: float) -> float:
    y_true = np.asarray(y_true).astype(int)
    probs = sigmoid_np(y_pred_logits)
    y_hat = (probs >= threshold).astype(int)
    pos_count = (y_true == 1).sum()
    neg_count = (y_true == 0).sum()
    pos_w = len(y_true) / (2 * pos_count) if pos_count > 0 else 1.0
    neg_w = len(y_true) / (2 * neg_count) if neg_count > 0 else 1.0
    tp = (((y_hat == 1) & (y_true == 1)) * pos_w).sum()
    fp = (((y_hat == 1) & (y_true == 0)) * neg_w).sum()
    fn = (((y_hat == 0) & (y_true == 1)) * pos_w).sum()
    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    return (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

def calculate_step_metrics(model, val_loader, device, loss_fn, max_batches: int = 10):
    model.eval()
    logits_all, labels_all = [], []
    total_loss, total = 0.0, 0
    with torch.no_grad():
        for i, (X, y) in enumerate(val_loader):
            if i >= max_batches:
                break
            X = X.to(device)
            y = y.to(device)
            logits = model(X).squeeze(1)
            loss = loss_fn(logits.unsqueeze(1), y.unsqueeze(1)) if loss_fn is not None else None
            if loss is not None:
                total_loss += float(loss.item()) * X.size(0)
            total += X.size(0)
            logits_all.extend(logits.cpu().tolist())
            labels_all.extend(y.cpu().tolist())
    if total == 0:
        model.train()
        return float("nan"), 0, 0, 0, 0, 0
    y_true = np.asarray(labels_all).astype(int)
    y_prob = sigmoid_np(logits_all)
    weights = compute_sample_weights(y_true)
    try:
        roc_auc = roc_auc_score(y_true, y_prob, sample_weight=weights)
    except Exception:
        roc_auc = 0.0
    _acc, _spec, prec, rec, _bal, f1, mcc, *_ = compute_metrics_full(y_true, logits_all, 0.5)
    avg_loss = (total_loss / total) if total > 0 and loss_fn is not None else float("nan")
    model.train()
    return avg_loss, roc_auc, prec, rec, mcc, f1

