"""Dataset splitting and sampling utilities.

Modules:
  - io_and_filter: FASTA IO, positives parsing, filtering & combined FASTA.
  - clustering: mmseqs2 clustering & similarity filter utilities.
  - split_and_sample: cluster-based split, negatives, leakage checks, writers.
  - create_splits: Orchestrator CLI combining all pieces.
"""
from .io_and_filter import (
    load_fasta_ids, combine_fastas, read_positives_csv, filter_interactions_by_fasta, 
    write_pairs_tsv
)
from .clustering import run_mmseqs_cluster, parse_clusters_tsv, union_by_similarity, filter_by_similarity
from .split_and_sample import (
    two_way_split_by_source, parse_pairs_by_split, generate_negatives_by_source,
    verify_no_leakage, write_hdf5
)

__all__ = [
    "load_fasta_ids", "combine_fastas", "read_positives_csv", "filter_interactions_by_fasta", "write_pairs_tsv",
    "run_mmseqs_cluster", "parse_clusters_tsv", "union_by_similarity", "filter_by_similarity",
    "two_way_split_by_source", "parse_pairs_by_split", "generate_negatives_by_source",
    "verify_no_leakage", "write_hdf5"
]
