# **ppIRIS**

<p>

**Motivation**: Protein-protein interactions (PPIs) are central to cellular processes and host-pathogen dynamics, yet bacterial interactomes remain poorly mapped, especially for extracellular effectors and cross-species interactions. Experimental approaches provide only partial coverage, while existing computational methods often lack generalizability or are too resource-intensive for proteome-scale application. Here, we introduce ppIRIS (protein-protein Interaction Regression via Iterative Siamese networks), a lightweight deep learning model that integrates evolutionary and structural embeddings to predict PPIs directly from sequence. Trained on curated bacterial datasets, ppIRIS achieves state-of-the-art accuracy across benchmarks while enabling proteome-wide screening in minutes. Applied to Group A Streptococcus (GAS), ppIRIS revealed functional clusters linked to virulence pathways, including nutrient transport, stress response, and metal scavenging. For host-pathogen predictions, ppIRIS recovered 56.2% of known GAS-human plasma interactions with enrichment in complement, coagulation, and protease inhibition pathways. Experimental validation confirmed novel predictions, demonstrating the applicability of ppIRIS for systematic discovery of bacterial and cross-species PPIs.

**What this repo provides**: a compact, end‑to‑end pipeline to (i) prepare datasets, (ii) compute/fuse embeddings, (iii) train the ppIRIS model, and (iv) predict scores across proteomes. 

It is designed to be simple to run and easy to adapt to your data.
</p>

</br>

<p align="center">
  <img src="docs/assets/ppiris_overview.gif" width="88%"
       alt="ppIRIS scores every possible pair in a proteome and returns a shortlist of candidate interactions for experimental validation">
</p>

<p align="center">
  <b><a href="https://luizpiochi.com/ppiris/">Project page</a></b> |
  <a href="https://doi.org/10.1002/advs.202521310">Paper</a> |
  <a href="https://github.com/lupiochi/grampositive-human-ppIRIS">Screen data</a>
</p>

</br>

## **Using ppIRIS**
### **Colab notebooks**
[![Google Colab](https://img.shields.io/badge/Google%20Colab-%23F9A825.svg?style=for-the-badge&logo=googlecolab&logoColor=white)](https://colab.research.google.com/github/lupiochi/ppiris/blob/main/run_ppIRIS.ipynb)

We recommend that you use one of our Colab notebooks by clicking **the button above** to leverage our pretrained model for predictions between all proteins in a fasta file or between proteins in two fasta files.
Given Google Colab's limitations on runtime and memory, we suggest using it for smaller datasets. For larger datasets or more extensive training, we recommend running ppIRIS locally using Docker or Conda as described below.

</br>

### **Installing locally**

#### **Docker**
You can use the provided Dockerfile to build a Docker image for ppIRIS. This is a convenient way to ensure all dependencies are correctly installed without affecting your local environment. 

##### **1) Build**

From the repository root (where `pyproject.toml` is located), run the command with the appropriate CUDA wheels (you can check by running `nvidia-smi`):

###### GPU (CUDA 12.1 wheels)
```bash
docker build -t ppiris:cu121 \
  --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu121 .
```

###### GPU (CUDA 12.4 wheels)
```bash
docker build -t ppiris:cu124 \
  --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu124 .
```

###### CPU (not recommended)
```bash
docker build -t ppiris:cpu .
```

##### **2) Run**

###### with GPU (e.g., with CUDA 12.1)

```bash
docker run --rm -it --gpus all -v $PWD:/work -w /work ppiris:cu121 bash
```

###### with CPU only

```bash
docker run --rm -it -v $PWD:/work -w /work ppiris:cpu bash
```


Inside the container, you’ll have access to the ppIRIS CLIs:
```bash
ppiris-create-splits
ppiris-fetch-embeddings
ppiris-train
ppiris-predict-cross
```


#### **Conda**
Alternatively, you might want to install ppIRIS with Conda. 
We recommend an isolated environment and installing the dependencies listed in `pyproject.toml`. For that, you can run:

```bash
# clone repository
git clone https://github.com/lpiochi/ppiris.git

# (recommended) create environment
conda create -n ppiris -c conda-forge -c bioconda python=3.12 mmseqs2 -y
conda activate ppiris

# install package and requirements
pip install -e ppiris
```

<details><summary>Python requirements include:</summary>

```
dependencies = [
  "biopython==1.85",
  "h5py==3.14.0",
  "matplotlib==3.10.5",
  "seaborn==0.13.2",
  "numpy==2.3.2",
  "pandas==2.3.2",
  "scikit-learn==1.7.1",
  "torch==2.8.0",
  "tqdm==4.67.1",
  "transformers==4.48.1",
  "tokenizers==0.21.4",
  "esm==3.2.1.post1",
  "httpx==0.27.2",
  "sentencepiece==0.2.0"
]
```

</details>


</br>

## **Data & formats**

**FASTA**: standard FASTA; record ids must match the ids used during embedding extraction.

**Positives file**: CSV/TXT with **two columns** (no header):

```
accessionA,accessionB
accessionC,accessionD
...
```

**Embeddings HDF5** (per‑sequence):
- **arrays layout**: datasets `ids` and `embeddings` (float32), shape `(N, D)`.
- **flat layout**: one dataset per protein id (1D float32).

**Fused embeddings HDF5**: datasets `ids` and `embeddings` with `embedding_dim`, `num_proteins`, and `fusion_method` attributes when produced by the provided fuser.

Default concatenated dimension **D = 1984** (`ESM_PROST_DIM` in `training_and_inference/config.py`).

</br>

## **Directory**

A minimal layout after cloning and installing would look like:

```
ppiris/
├── pretrained/
│   └── ppIRIS_pretrained.pt
├── notebooks/
│   └── ppIRIS_pipeline.ipynb
├── src/
│   └── ppiris/
│       ├── __init__.py
│       ├── embeddings/
│       │   ├── __init__.py
│       │   ├── concat.py
│       │   ├── fetch_embeddings.py
│       │   ├── fetch_esmc.py
│       │   └── fetch_prostt5.py
│       ├── models/
│       │   ├── __init__.py
│       │   └── ppiris.py
│       ├── splits/
│       │   ├── __init__.py
│       │   ├── clustering.py
│       │   ├── create_splits.py
│       │   ├── io_and_filter.py
│       │   └── split_and_sample.py
│       ├── training_and_inference/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   ├── data_io.py
│       │   ├── losses.py
│       │   ├── metrics.py
│       │   ├── plots.py
│       │   ├── predict_cross.py
│       │   └── train_ppiris.py
│       └── utils/
│           ├── __init__.py
│           ├── common.py
│           └── logging.py
├── tests/
│   ├── test_ced_precedence.py
│   ├── test_checkpoint_roundtrip.py
│   ├── test_common.py
│   ├── test_embeddings_format.py
│   ├── test_embeddings_wrong_dim_behavior.py
│   ├── test_fasta_format.py
│   ├── test_metrics.py
│   ├── test_metrics_extra.py
│   ├── test_model_infer.py
│   └── test_utils.py
├── .gitignore
├── Dockerfile
├── dockerignore
├── ESM-C-LICENSE.txt
├── LICENSE
├── NOTICE
├── pyproject.toml
└── README.md
```

</br>

## **Scripts and files**

After installing the dependencies, the following entry points are available:

- `ppiris-fetch-embeddings` — Compute ESM‑C and ProstT5 embeddings and write fused embeddings (`fused.h5`).  
- `ppiris-create-splits` — Build train/validation splits from FASTA + positive lists with negative sampling.  
- `ppiris-train` — Train the ppIRIS model on precomputed embeddings (choose key metric, batch size, LR, etc.).  
- `ppiris-predict-cross` — Score pairs within a single proteome or across two proteomes using a trained checkpoint and write a CSV with probabilities.

Core sources live under `src/ppiris/`, including the model (`src/ppiris/models/ppiris.py`) and training/inference scripts.

</br>

## **Quickstart when installing locally**

### 1) Get embeddings (ESM‑C + ProstT5) and fuse them

You can reuse existing HDF5 files **or** extract from FASTA(s). The helper CLI can do both and optionally write a **fused** HDF5.

```bash
ppiris-fetch-embeddings   --esm_fasta path/to/proteins.fa   --esm_out   esm_embeddings.h5   --esm_model esmc_300m   --prost_fasta path/to/proteins.fa   --prost_out  prost_embeddings.h5   --prost_pooling aa2fold   --fused_out  fused_embeddings.h5
```

- Supported input layouts for per‑sequence HDF5s:
  - **flat** (one dataset per protein id, 1D vector each), or
  - **arrays** with datasets: `ids` (variable‑len UTF‑8) and `embeddings` (N × D).
- The fused file will contain datasets `ids` and `embeddings` (D = 1984 by default).

> If you already have separate ESM‑C/ProstT5 files, you can concatenate them by id using the included fuser; just make sure the ids are consistent across files.

### 2) Create train/val splits

From one or two FASTA sources plus *positives* (pairs).

```bash
ppiris-create-splits   --bacterial_fasta path/to/bacteria.fa   --bacterial_positives path/to/bacteria_positive_pairs.csv   --human_fasta path/to/human.fa   --human_positives path/to/human_positive_pairs.csv   --train_ratio 0.8   --negatives 5   --output_dir dataset_splits
```

This writes `dataset_splits/train.csv` and `dataset_splits/val.csv` (and/or HDF5).

### 3) Train

Provide either a **single fused** embeddings file for all proteins **or** separate files for the two sources.

<span style="color:red"><strong>Note:</strong> If training ppIRIS for cross-species interactions (e.g., bacteria ↔ human), use the fused ESM-C + ProstT5 (AA2Fold) embeddings file for bacterial sequences and the fused ESM-C + ProstT5 (MeanProst) embeddings file for human sequences.</span>

```bash
# Option A: single fused embeddings file
ppiris-train   --dataset_dir dataset_splits   --embeddings fused_embeddings.h5   --epochs 50 --batch_size 256 --lr 3e-6 --weight_decay 1e-3

# Option B: separate embeddings files
ppiris-train   --dataset_dir dataset_splits   --bacterial_embeddings bacteria_fused.h5   --human_embeddings     human_fused.h5
```

Trained checkpoints and logs are saved under `saved_models/ppiris-YYYYmmdd_HHMMSS/` unless `--save_dir` is provided.

### 4) Predict (A vs A or A vs B)

<span style="color:red"><strong>Note:</strong> To predict cross-species interactions between bacteria and humans, use fused embeddings ESM-C + ProstT5 (AA2Fold) for both sources.</span>

```bash
# All-vs-all within A (self pairs excluded) using the pretrained ppIRIS model (pretrained/ppiris_pretrained.pt)
ppiris-predict-cross   --fasta_a proteins_a.fa   --embeddings_a fused_a.h5   --model pretrained/ppiris_pretrained.pt   --out_csv predictions_a_vs_a.csv

# Cross set: A vs B using the pretrained ppIRIS model (pretrained/ppiris_pretrained.pt)
ppiris-predict-cross   --fasta_a proteins_a.fa --embeddings_a fused_a.h5   --fasta_b proteins_b.fa --embeddings_b fused_b.h5   --model pretrained/ppiris_pretrained.pt   --out_csv predictions_a_vs_b.csv
```

</br>

## **Results & checkpoints**

- During training, metrics (F1, F0.5, MCC, ROC‑AUC, PR curves) are computed on the validation split.  
- The **best** checkpoint (based on `--key_metric`) and training logs are saved under `saved_models/...`.
- Add your own dataset‑specific results here (tables/plots) to mirror your other project’s README.

</br>

## **FAQ**

**Q: Can I run on CPU?**  
A: The speed will be significantly slower on CPU when extracting ESM and ProstT5 embeddings. To train the model or make predictions, it should be ok. A modern GPU is nonetheless recommended.

**Q: Which id space must match?**  
A: FASTA record ids used for extraction must match ids in the HDF5 embedding files.

**Q: Can I resume training?**  
A: Use `--resume path/to/checkpoint.pt` with `ppiris-train`.

</br>

## **License**

This project is distributed under the license specified in the license file.
The ESM-C embeddings are licensed under the terms described in `ESM-C-LICENSE.txt`.

</br>

## **Acknowledgements & citation**

ppIRIS was built with ESM. If you use this repository, please cite it and the embedding backbones for ESM and ProstT5.  <br>