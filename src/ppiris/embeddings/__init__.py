"""Embeddings extraction and fusion utilities.

Modules:
  - fetch_esmc: Extract ESM-C embeddings from FASTA to HDF5.
  - fetch_prostt5: Extract ProstT5 embeddings with configurable pooling.
  - concat: Concatenate (fuse) ESM-C and ProstT5 embeddings.
  - fetch_embeddings: Orchestrator CLI for the full pipeline.
"""
from .fetch_esmc import run_esmc_extraction
from .fetch_prostt5 import run_prost_extraction
from .concat import run_fusion
__all__ = ["run_esmc_extraction", "run_prost_extraction", "run_fusion"]
