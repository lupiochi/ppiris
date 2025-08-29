import torch
import torch.nn as nn

class ppIRIS(nn.Module):
    """Siamese cross-attention model operating on paired sequence embeddings.

    Checkpoint compatibility (June 17 baseline):
    - Attribute name ``attention`` retained.
    - Final combiner linear layer wrapped with ``spectral_norm`` to preserve
      prior parameter key structure (``weight_orig``, ``weight_u``, ``weight_v``).
    - Unused legacy attributes ``residue_encoder`` and ``attn_query`` kept so
      older state dictionaries load without key errors.
    """

    def __init__(
        self,
        input_dim: int = 1984,
        encoder_hidden_dim: int = 512,
        encoder_out_dim: int = 256,
        combiner_hidden_dim: int = 512,
        dropout_prob: float = 0.5,
        nheads: int = 2,
        encoder_n_fc: int = 2,
    ) -> None:
        super().__init__()

        # Shared per-sequence MLP encoder applied independently to each element of the pair.
        layers: list[nn.Module] = []
        dims = [input_dim] + [encoder_hidden_dim] * (encoder_n_fc - 1) + [encoder_out_dim]
        for i in range(encoder_n_fc):
            layers.append(nn.Linear(dims[i], dims[i + 1]))
            layers.append(nn.BatchNorm1d(dims[i + 1]))
            layers.append(nn.ReLU(inplace=True))
            if i < encoder_n_fc - 1:
                layers.append(nn.Dropout(p=dropout_prob))
        self.encoder = nn.Sequential(*layers)

        self.attention = nn.MultiheadAttention(
            embed_dim=encoder_out_dim, num_heads=nheads, dropout=dropout_prob
        )

        # Legacy modules retained for backward checkpoint compatibility (unused in forward).
        self.residue_encoder = nn.ModuleList(
            [
                nn.Sequential(
                    nn.utils.spectral_norm(nn.Linear(dims[i], dims[i + 1])),
                    nn.LayerNorm(dims[i + 1]),
                    nn.ReLU(inplace=True),
                    nn.Dropout(p=dropout_prob) if i < encoder_n_fc - 1 else nn.Identity(),
                )
                for i in range(encoder_n_fc)
            ]
        )
        self.attn_query = nn.Linear(encoder_out_dim, 1)

        # Combiner aggregates: rep1, rep2, cross1, cross2, |rep1-rep2|, rep1*rep2
        comb_in = encoder_out_dim * 6
        self.combiner = nn.Sequential(
            nn.Linear(comb_in, combiner_hidden_dim),
            nn.BatchNorm1d(combiner_hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout_prob),
            nn.utils.spectral_norm(nn.Linear(combiner_hidden_dim, 1)),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Compute a scalar score for each pair in the batch.

        Parameters
        ----------
        x : torch.Tensor
            Tensor of shape ``[batch_size, 2, input_dim]`` containing two sequence
            representations per batch element.

        Returns
        -------
        torch.Tensor
            Tensor of shape ``[batch_size, 1]`` with per-pair scores.
        """
        # Encode each element of the pair.
        rep1 = self.encoder(x[:, 0, :])
        rep2 = self.encoder(x[:, 1, :])

        # Symmetric cross-attention: each representation attends to the other.
        q1 = rep1.unsqueeze(0)
        k1 = rep2.unsqueeze(0)
        v1 = rep2.unsqueeze(0)
        attn_out1, _ = self.attention(q1, k1, v1)
        cross1 = attn_out1.squeeze(0)

        q2 = rep2.unsqueeze(0)
        k2 = rep1.unsqueeze(0)
        v2 = rep1.unsqueeze(0)
        attn_out2, _ = self.attention(q2, k2, v2)
        cross2 = attn_out2.squeeze(0)

        # Pairwise interaction features.
        abs_diff = torch.abs(rep1 - rep2)
        prod = rep1 * rep2
        combined = torch.cat([rep1, rep2, cross1, cross2, abs_diff, prod], dim=1)
        return self.combiner(combined)
