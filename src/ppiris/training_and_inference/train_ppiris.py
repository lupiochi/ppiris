import argparse
import json
import os
import time

import numpy as np
import torch
from torch.optim import Adam
from torch.optim.lr_scheduler import ReduceLROnPlateau
from torch.utils.data import DataLoader

from ppiris.models import ppIRIS
from .config import TrainConfig
from .data_io import (
    load_split_df,
    load_per_sequence_embeddings,
    CombinedEmbeddingDict,
    PPIDataset,
)
from .losses import WeightedBCELoss
from .metrics import (
    compute_sample_weights,
    find_best_threshold_by_metric,
    compute_metrics_full,
    precision_at_top_k,
    recall_at_top_k,
    analyze_pr_curve,
    calculate_balanced_f1,
    calculate_step_metrics,
    sigmoid_np,
)
from .plots import (
    plot_confusion_matrix,
    plot_pr_curve_local,
    plot_step_losses,
    plot_step_metrics,
)
from ppiris.utils.common import (
    set_seed,
    ensure_dir,
    get_device,
    apply_grad_clip,
    timestamp_dir,
    save_checkpoint,
    load_checkpoint,
)
from ppiris.utils.logging import setup_logging

def main():
    parser = argparse.ArgumentParser(description="Train ppIRIS using concatenated ESM+Prost embeddings.")
    parser.add_argument("--dataset_dir", required=True, help="Directory with train/val splits (HDF5 or CSV)." )
    parser.add_argument("--embeddings", help="Single HDF5 with concatenated ESM+Prost embeddings for ALL proteins.")
    parser.add_argument("--bacterial_embeddings", help="HDF5 with concatenated embeddings for bacterial proteins.")
    parser.add_argument("--human_embeddings", help="HDF5 with concatenated embeddings for human proteins.")
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--batch_size", type=int, default=None)
    parser.add_argument("--lr", type=float, default=None)
    parser.add_argument("--weight_decay", type=float, default=None)
    parser.add_argument("--early_stopping_patience", type=int, default=None)
    parser.add_argument("--save_dir", default=None)
    parser.add_argument("--key_metric", choices=["F1","F0.5","MCC","val_loss"], default="val_loss")
    parser.add_argument("--resume", help="Path to a .pt checkpoint to resume from.")
    parser.add_argument("--clip_method", choices=["norm","value"], default="norm", help="Gradient clipping method.")
    parser.add_argument("--clip_value", type=float, default=1.0, help="Clip threshold (norm or absolute value).")
    parser.add_argument("--max_steps_per_epoch", type=int, default=10000, help="Cap on number of training batches per epoch.")
    parser.add_argument("--step_eval_frequency", type=int, default=100, help="Evaluate (subset) every N steps.")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    def vprint(*a, **k):
        if args.verbose:
            print(*a, **k)

    t_global_start = time.perf_counter()
    if args.embeddings is None and not (args.bacterial_embeddings and args.human_embeddings):
        parser.error("Provide either --embeddings OR both --bacterial_embeddings and --human_embeddings.")
    if args.embeddings and (args.bacterial_embeddings or args.human_embeddings):
        parser.error("Use either --embeddings OR the bacterial/human pair, not both.")

    cfg = TrainConfig()
    for k in ["epochs","batch_size","lr","weight_decay","early_stopping_patience"]:
        v = getattr(args, k)
        if v is not None:
            setattr(cfg, k, v)
            vprint(f"Override config: {k}={v}")

    set_seed(cfg.seed)
    device = get_device()
    vprint(f"Using device: {device}")
    vprint(f"Gradient clipping: method={args.clip_method} value={args.clip_value}")

    # data
    t0 = time.perf_counter()
    vprint("Loading train split...")
    train_df = load_split_df(args.dataset_dir, "train")
    vprint(f"Train split loaded: {len(train_df)} rows in {time.perf_counter()-t0:.2f}s")
    t0 = time.perf_counter()
    vprint("Loading val split...")
    val_df = load_split_df(args.dataset_dir, "val")
    vprint(f"Val split loaded: {len(val_df)} rows in {time.perf_counter()-t0:.2f}s")
    all_proteins = list(set(train_df.protein1) | set(train_df.protein2) | set(val_df.protein1) | set(val_df.protein2))
    vprint(f"Unique proteins: {len(all_proteins)}")

    # embeddings
    if args.embeddings:
        emb_all = load_per_sequence_embeddings(args.embeddings, all_proteins)
        emb_resolver = CombinedEmbeddingDict(emb_all)
    else:
        emb_bac = load_per_sequence_embeddings(args.bacterial_embeddings, all_proteins)
        emb_hum = load_per_sequence_embeddings(args.human_embeddings, all_proteins)
        emb_resolver = CombinedEmbeddingDict(emb_bac, emb_hum)

    # datasets & loaders
    pin_memory = torch.cuda.is_available()

    train_ds = PPIDataset(train_df, emb_resolver)
    val_ds = PPIDataset(val_df, emb_resolver)
    train_loader = DataLoader(train_ds, batch_size=cfg.batch_size, shuffle=True, num_workers=2,
                              pin_memory=pin_memory)
    val_loader = DataLoader(val_ds, batch_size=cfg.batch_size, shuffle=False, num_workers=2,
                            pin_memory=pin_memory)

    # model
    model = ppIRIS(
        input_dim=cfg.input_dim,
        encoder_hidden_dim=cfg.encoder_hidden_dim,
        encoder_out_dim=cfg.encoder_out_dim,
        combiner_hidden_dim=cfg.combiner_hidden_dim,
        dropout_prob=cfg.dropout_prob,
        nheads=cfg.nheads,
        encoder_n_fc=cfg.encoder_n_fc,
    ).to(device)
    vprint(f"Model params: {sum(p.numel() for p in model.parameters()):,}")

    # loss
    vprint("Using WeightedBCELoss with pos_weight=1.0")
    loss_fn = WeightedBCELoss(pos_weight=1.0)

    # optimizer
    optimizer = Adam(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    scheduler = ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=2, min_lr=1e-7)


    # resume / dirs
    save_dir = args.save_dir or timestamp_dir("saved_models", "ppiris")
    ensure_dir(save_dir)
    setup_logging(save_dir)  # redirect stdout to log file too

    print(f"Command line arguments: {args}")

    start_epoch = 0

    best_metric_val = float("inf") if args.key_metric == "val_loss" else -float("inf")
    patience_left = cfg.early_stopping_patience
    if args.resume and os.path.exists(args.resume):
        ckpt = load_checkpoint(args.resume, model, optimizer, map_location=device)
        start_epoch = ckpt.get("epoch", 0) + 1
        best_metric_val = ckpt.get("best_score", best_metric_val)
        print(f"Resumed from {args.resume} epoch={start_epoch} best_metric={best_metric_val:.4f}")

    with open(os.path.join(save_dir, "config.json"), "w") as f:
        json.dump(cfg.__dict__, f, indent=2)
    print(f"Startup complete in {time.perf_counter()-t_global_start:.2f}s")

    # tracking
    train_losses, val_losses, roc_aucs = [], [], []
    step_numbers, step_train_losses, step_val_losses = [], [], []
    step_metrics = {"ROC-AUC": [], "Precision": [], "Recall": [], "MCC": [], "F1": []}
    global_step = 0

    for epoch in range(start_epoch, cfg.epochs):
        epoch_start_time = time.perf_counter()
        model.train()
        running_loss, seen = 0.0, 0

        for batch_idx, (X, y) in enumerate(train_loader):
            if args.max_steps_per_epoch is not None and batch_idx >= args.max_steps_per_epoch:
                print(f"[Epoch {epoch+1}] Reached max_steps_per_epoch={args.max_steps_per_epoch}.")
                break
            X = X.to(device); y = y.to(device).unsqueeze(1)
            optimizer.zero_grad(set_to_none=True)
            logits = model(X)
            loss = loss_fn(logits, y)
            loss.backward()
            apply_grad_clip(model, args.clip_method, args.clip_value)
            optimizer.step()

            batch_loss = float(loss.item())
            running_loss += batch_loss * X.size(0)
            seen += X.size(0)
            global_step += 1

            # per-step evaluation
            if global_step % args.step_eval_frequency == 0:
                step_val_loss, s_roc, s_prec, s_rec, s_mcc, s_f1 = calculate_step_metrics(
                    model, val_loader, device, loss_fn, max_batches=10)
                step_numbers.append(global_step)
                step_train_losses.append(batch_loss)
                step_val_losses.append(step_val_loss)
                step_metrics["ROC-AUC"].append(s_roc)
                step_metrics["Precision"].append(s_prec)
                step_metrics["Recall"].append(s_rec)
                step_metrics["MCC"].append(s_mcc)
                step_metrics["F1"].append(s_f1)
                plot_step_losses(step_numbers, step_train_losses, step_val_losses, save_dir)
                plot_step_metrics(step_numbers, step_metrics, save_dir)
                print(f"[Step {global_step}] train_loss={batch_loss:.4f} step_val_loss={step_val_loss:.4f} ROC_AUC={s_roc:.4f} Prec={s_prec:.4f} Rec={s_rec:.4f} MCC={s_mcc:.4f} F1={s_f1:.4f}")

        epoch_train_loss = running_loss / max(seen, 1)
        train_losses.append(epoch_train_loss)

        # full validation pass (detailed metrics)
        model.eval()
        val_total_loss, total_count = 0.0, 0
        val_logits, val_labels = [], []
        with torch.no_grad():
            for X, y in val_loader:
                X = X.to(device); y = y.to(device)
                logits = model(X).squeeze(1)
                loss = loss_fn(logits.unsqueeze(1), y.unsqueeze(1))
                val_total_loss += float(loss.item()) * X.size(0)
                total_count += X.size(0)
                val_logits.extend(logits.cpu().tolist())
                val_labels.extend(y.cpu().tolist())
        epoch_val_loss = val_total_loss / total_count if total_count > 0 else float("nan")
        val_losses.append(epoch_val_loss)

        scheduler.step(epoch_val_loss)

        y_true = np.asarray(val_labels).astype(int)
        y_prob = sigmoid_np(val_logits)
        weights = compute_sample_weights(y_true)
        from sklearn.metrics import roc_auc_score, average_precision_score
        try:
            roc_auc = roc_auc_score(y_true, y_prob, sample_weight=weights)
            ap = average_precision_score(y_true, y_prob, sample_weight=weights)
        except Exception:
            roc_auc, ap = 0.0, 0.0
        roc_aucs.append(roc_auc)

        # thresholds for metrics
        thr_f1, f1_best = find_best_threshold_by_metric("F1", y_true, y_prob)
        thr_f05, f05_best = find_best_threshold_by_metric("F0.5", y_true, y_prob)
        thr_mcc, mcc_best = find_best_threshold_by_metric("MCC", y_true, y_prob)

        # metrics at default (0.5) and optimal (for key metric's own thr if different)
        acc_def, spec_def, prec_def, rec_def, bal_acc_def, f1_def, mcc_def, TPd, TNd, FPd, FNd = compute_metrics_full(y_true, val_logits, 0.5)
        # choose optimal threshold based on F1 (like legacy for confusion plots)
        acc_opt, spec_opt, prec_opt, rec_opt, bal_acc_opt, f1_opt, mcc_opt, TPo, TNo, FPo, FNo = compute_metrics_full(y_true, val_logits, thr_f1)
        beta = 0.5
        f05_def = (1 + beta**2) * prec_def * rec_def / (beta**2 * prec_def + rec_def) if (beta**2 * prec_def + rec_def) > 0 else 0.0
        f05_opt = (1 + beta**2) * prec_opt * rec_opt / (beta**2 * prec_opt + rec_opt) if (beta**2 * prec_opt + rec_opt) > 0 else 0.0

        prec_top1 = precision_at_top_k(y_true, y_prob, 0.01)
        recall_top1 = recall_at_top_k(y_true, y_prob, 0.01)
        pr_analysis = analyze_pr_curve(y_true, y_prob, weights)
        balanced_f1 = calculate_balanced_f1(y_true, val_logits, thr_f1)

        # select key metric value (legacy: use default-threshold metric for F1/F0.5/MCC; val_loss is loss)
        if args.key_metric == "val_loss":
            current_metric = epoch_val_loss
            is_better = current_metric < best_metric_val
        else:
            if args.key_metric == "F1":
                current_metric = f1_def
            elif args.key_metric == "F0.5":
                current_metric = f05_def
            elif args.key_metric == "MCC":
                current_metric = mcc_def
            is_better = current_metric > best_metric_val

        # logging
        print(f"\nEpoch {epoch+1}/{cfg.epochs} | time={time.perf_counter()-epoch_start_time:.1f}s")
        print(f"Train Loss: {epoch_train_loss:.4f} | Val Loss: {epoch_val_loss:.4f}")
        print(f"ROC_AUC: {roc_auc:.4f} | AP: {ap:.4f}")
        print("Default Thr (0.5): "
              f"Acc={acc_def:.4f} Spec={spec_def:.4f} Prec={prec_def:.4f} Rec={rec_def:.4f} "
              f"BalAcc={bal_acc_def:.4f} F1={f1_def:.4f} F0.5={f05_def:.4f} MCC={mcc_def:.4f}")
        print(f"Optimal F1 Thr ({thr_f1:.2f}): Acc={acc_opt:.4f} Spec={spec_opt:.4f} Prec={prec_opt:.4f} Rec={rec_opt:.4f} "
              f"BalAcc={bal_acc_opt:.4f} F1={f1_opt:.4f} F0.5={f05_opt:.4f} MCC={mcc_opt:.4f}")
        print(f"Best thresholds -> F1:{thr_f1:.2f} F0.5:{thr_f05:.2f} MCC:{thr_mcc:.2f}")
        print(f"Top1%: Precision={prec_top1:.4f} Recall={recall_top1:.4f}")
        print(f"Balanced F1: {balanced_f1:.4f}")
        print("PR Analysis:")
        print(f"  Max F1: {pr_analysis['max_f1']['f1']:.4f} (P={pr_analysis['max_f1']['precision']:.4f}, "
              f"R={pr_analysis['max_f1']['recall']:.4f}, Thr={pr_analysis['max_f1']['threshold']:.4f})")
        print(f"  Max F0.5: {pr_analysis['max_f05']['f05']:.4f} (P={pr_analysis['max_f05']['precision']:.4f}, "
              f"R={pr_analysis['max_f05']['recall']:.4f}, Thr={pr_analysis['max_f05']['threshold']:.4f})")
        print(f"  AUPRC: {pr_analysis['average_precision']:.4f}")

        # update best & patience
        if is_better:
            best_metric_val = current_metric
            patience_left = cfg.early_stopping_patience
            save_checkpoint(
                model,
                optimizer,
                os.path.join(save_dir, "best.ppiris.pt"),
                epoch,
                args.key_metric,
                best_metric_val,
                extra={"save_dir": save_dir, "config": cfg.__dict__},
            )
            print(f"*** New best model saved (metric {args.key_metric} = {best_metric_val:.4f})")
        else:
            patience_left -= 1
            print(f"No improvement. Patience left: {patience_left}")
            if patience_left <= 0:
                print("Early stopping triggered.")
                break

        # epoch plots & confusion matrices
        from training_and_inference.plots import plot_loss_curve, plot_roc_auc
        plot_loss_curve(train_losses, val_losses, save_dir)
        plot_roc_auc(roc_aucs, save_dir)
        plot_pr_curve_local(y_true, y_prob, weights, save_dir)
        cm_opt = np.array([[TNo, FPo], [FNo, TPo]])
        cm_def = np.array([[TNd, FPd], [FNd, TPd]])
        plot_confusion_matrix(cm_opt, save_dir, f"epoch{epoch+1}_optimal")
        plot_confusion_matrix(cm_def, save_dir, f"epoch{epoch+1}_default")

    # final checkpoint
    final_epoch = epoch
    save_checkpoint(
        model,
        None,
        os.path.join(save_dir, "last.ppiris.pt"),
        final_epoch,
        args.key_metric,
        best_metric_val,
    )
    print(f"\nTraining complete. Best {args.key_metric}: {best_metric_val:.4f}. Artifacts in: {save_dir}")

if __name__ == "__main__":
    pass  # needed for logging redirection