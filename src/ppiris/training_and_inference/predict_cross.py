import argparse
import csv
import torch
from ppiris.models import ppIRIS
from .config import ESM_PROST_DIM
from .data_io import load_per_sequence_embeddings, parse_fasta_ids
from ppiris.utils.common import get_device
from tqdm import tqdm  # added

def main():
    parser = argparse.ArgumentParser(
        description="Bipartite (A vs B) or intra-proteome (A vs A) PPI prediction using ppIRIS."
    )
    parser.add_argument("--fasta_a", required=True, help="FASTA for proteome A.")
    parser.add_argument("--embeddings_a", required=True,
                        help=".h5 embeddings for proteome A (concatenated ESM+Prost).")
    parser.add_argument("--fasta_b", default=None,
                        help="FASTA for proteome B. If omitted (together with --embeddings_b), run A vs A.")
    parser.add_argument("--embeddings_b", default=None,
                        help=".h5 embeddings for proteome B (concatenated ESM+Prost). "
                             "If omitted (together with --fasta_b), run A vs A.")
    parser.add_argument("--model", required=True, help="Path to trained model (.pt).")
    parser.add_argument("--batch_size", type=int, default=256)
    parser.add_argument("--out_csv", default="predictions.csv")
    args = parser.parse_args()

    if (args.fasta_b is None) ^ (args.embeddings_b is None):
        parser.error("You must provide BOTH --fasta_b and --embeddings_b, or NEITHER to run A vs A.")

    device = get_device()
    print(f"Using device: {device}")

    intra_mode = (args.fasta_b is None and args.embeddings_b is None)
    if intra_mode:
        print("No --fasta_b / --embeddings_b provided: running ALL-vs-ALL within proteome A (excluding self pairs).")
        ids_a = parse_fasta_ids(args.fasta_a)
        emb_a = load_per_sequence_embeddings(args.embeddings_a, ids_a)
        ids_a = [pid for pid in ids_a if pid in emb_a]
        ids_b = ids_a[:]  # mirror
        emb_b = emb_a
    else:
        ids_a = parse_fasta_ids(args.fasta_a)
        ids_b = parse_fasta_ids(args.fasta_b)
        print(f"Proteins A: {len(ids_a)} | Proteins B: {len(ids_b)}")
        emb_a = load_per_sequence_embeddings(args.embeddings_a, ids_a)
        emb_b = load_per_sequence_embeddings(args.embeddings_b, ids_b)
        ids_a = [pid for pid in ids_a if pid in emb_a]
        ids_b = [pid for pid in ids_b if pid in emb_b]

    print(f"Embeddings available -> A: {len(ids_a)} | B: {len(ids_b)}")

    # total pairs (exclude self-pairs in intra-mode)
    total_pairs = len(ids_a) * len(ids_b)
    if intra_mode:
        total_pairs -= len(ids_a)  # remove (p,p) self predictions
    print(f"Total pairs (after excluding self pairs if intra): {total_pairs}")

    model = ppIRIS(input_dim=ESM_PROST_DIM)
    ckpt = torch.load(args.model, map_location=device, weights_only=False)
    state = ckpt.get("model_state_dict", ckpt)
    model.load_state_dict(state)
    model.to(device)
    model.eval()

    written = 0
    with open(args.out_csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["protein_A", "protein_B", "score"])
        batch_pairs, batch_tensors = [], []
        with torch.no_grad(), tqdm(total=total_pairs, desc="Scoring pairs") as pbar:
            for pa in ids_a:
                ea = emb_a[pa]
                for pb in ids_b:
                    if intra_mode and pa == pb:
                        continue  # skip self pair
                    eb = emb_b[pb]
                    batch_tensors.append(torch.stack([ea, eb], dim=0))
                    batch_pairs.append((pa, pb))

                    if len(batch_tensors) == args.batch_size:
                        X = torch.stack(batch_tensors, dim=0).to(device)
                        probs = torch.sigmoid(model(X).squeeze(1)).cpu().numpy().tolist()
                        for (a, b), s in zip(batch_pairs, probs):
                            w.writerow([a, b, float(s)])
                            written += 1
                        f.flush()
                        pbar.update(len(probs))
                        batch_pairs, batch_tensors = [], []

            if batch_tensors:
                X = torch.stack(batch_tensors, dim=0).to(device)
                probs = torch.sigmoid(model(X).squeeze(1)).cpu().numpy().tolist()
                for (a, b), s in zip(batch_pairs, probs):
                    w.writerow([a, b, float(s)])
                    written += 1
                f.flush()
                pbar.update(len(probs))
                batch_pairs, batch_tensors = [], []

    print(f"Wrote {written} predictions.")
    print(f"Saved: {args.out_csv}")

if __name__ == "__main__":
    main()