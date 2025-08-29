
import os
import matplotlib.pyplot as plt
import seaborn as sns

def plot_loss_curve(train_losses, val_losses, save_dir):
    os.makedirs(save_dir, exist_ok=True)
    plt.figure()
    plt.plot(train_losses, label='Train')
    plt.plot(val_losses, label='Val')
    plt.xlabel('Epoch')
    plt.ylabel('Loss')
    plt.title('Loss')
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, 'loss_curve.png'))
    plt.close()

def plot_roc_auc(roc_auc_values, save_dir):
    os.makedirs(save_dir, exist_ok=True)
    plt.figure()
    plt.plot(roc_auc_values, marker='o')
    plt.xlabel('Epoch')
    plt.ylabel('ROC AUC')
    plt.title('ROC AUC over epochs')
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, 'roc_auc_curve.png'))
    plt.close()

def plot_confusion_matrix(cm, save_dir, name: str):
    os.makedirs(save_dir, exist_ok=True)
    plt.figure()
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=["Pred 0", "Pred 1"], yticklabels=["True 0", "True 1"])
    plt.title(f"Confusion Matrix ({name})")
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, f"confusion_matrix_{name}.png"))
    plt.close()

def plot_pr_curve_local(y_true, y_prob, weights, save_dir):
    from sklearn.metrics import precision_recall_curve
    os.makedirs(save_dir, exist_ok=True)
    precision, recall, _ = precision_recall_curve(y_true, y_prob, sample_weight=weights)
    plt.figure()
    plt.plot(recall, precision)
    plt.xlabel("Recall"); plt.ylabel("Precision"); plt.title("PR Curve")
    plt.tight_layout()
    plt.savefig(os.path.join(save_dir, "pr_curve.png"))
    plt.close()

def plot_step_losses(step_numbers, train_losses, val_losses, save_dir):
    if not step_numbers:
        return
    os.makedirs(save_dir, exist_ok=True)
    plt.figure()
    plt.plot(step_numbers, train_losses, label="Train Loss", alpha=0.7)
    plt.plot(step_numbers, val_losses, label="Val Loss", alpha=0.7)
    plt.xlabel("Step"); plt.ylabel("Loss"); plt.title("Per-Step Loss")
    plt.legend(); plt.tight_layout()
    plt.savefig(os.path.join(save_dir, "losses_per_step.png"))
    plt.close()

def plot_step_metrics(step_numbers, metrics_dict, save_dir):
    if not step_numbers:
        return
    os.makedirs(save_dir, exist_ok=True)
    for k, vals in metrics_dict.items():
        plt.figure()
        plt.plot(step_numbers, vals, alpha=0.7)
        plt.xlabel("Step"); plt.ylabel(k); plt.title(f"{k} per Step")
        plt.tight_layout()
        plt.savefig(os.path.join(save_dir, f"{k.lower().replace(' ', '_')}_per_step.png"))
        plt.close()

