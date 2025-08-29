# Configuration for ppIRIS

from dataclasses import dataclass

ESM_PROST_DIM: int = 1984  # Only dimension we keep / support

@dataclass
class TrainConfig:
    # model
    input_dim: int = ESM_PROST_DIM
    encoder_hidden_dim: int = 512
    encoder_out_dim: int = 256
    combiner_hidden_dim: int = 512
    dropout_prob: float = 0.5
    nheads: int = 2
    encoder_n_fc: int = 2

    # training
    epochs: int = 50
    batch_size: int = 256
    lr: float = 3e-6
    weight_decay: float = 1e-3
    early_stopping_patience: int = 5

    # misc
    seed: int = 0
