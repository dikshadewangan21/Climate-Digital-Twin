"""
Proposed ST-GNN + LSTM (Spatio-Temporal Graph Attention + LSTM) Model
with Multi-Horizon (1, 3, 5, 7-day) and Probabilistic Quantile (P10, P50, P90) Outputs.

Architecture:
  1. **Temporal Encoder (LSTM)**:
     Processes each district's 7-day multivariate climate sequence (B, N=33, T=7, F_dyn)
     into temporal latent embeddings H_temp in R^(B, N, D_h).
  2. **Static Geographic Conditioning**:
     Embeds static physiographic features (lat, lon, elevation, physiographic zone)
     into R^(N, D_s) and fuses with H_temp.
  3. **Spatial Graph Attention Block (GAT + Normalized Graph Propagation)**:
     Computes multi-head masked graph attention over the 33-district spatial graph
     plus residual symmetric graph propagation A_hat @ H, capturing cross-district
     synoptic advection, monsoon propagation, and orographic gradients.
  4. **Spatio-Temporal Fusion & Multi-Horizon Quantile Decoder**:
     Concatenates local temporal state, spatial neighborhood context, and static
     embedding with residual gating, then predicts (B, N, H=4, D_targets, Q=3)
     for quantiles q in [0.10, 0.50, 0.90] across horizons [1, 3, 5, 7] days.

Ablation compatibility:
  - `use_spatial_graph=False`: reduces to LSTM + static features (no neighbor aggregation).
  - `use_gat=False, use_spatial_graph=True`: uses fixed GCN (A_hat) propagation without attention.
  - `use_quantiles=False`: predicts deterministic point forecasts only (or P50 == point).
"""

from __future__ import annotations

import math
import torch
import torch.nn as nn
import torch.nn.functional as F


class SpatialGraphAttentionLayer(nn.Module):
    """Multi-head masked graph attention over dense adjacency matrix (N, N)."""

    def __init__(self, in_dim: int, out_dim: int, num_heads: int = 4, dropout: float = 0.15):
        super().__init__()
        assert out_dim % num_heads == 0, "out_dim must be divisible by num_heads"
        self.num_heads = num_heads
        self.head_dim = out_dim // num_heads
        self.W = nn.Linear(in_dim, out_dim, bias=False)
        self.a_src = nn.Parameter(torch.empty(num_heads, self.head_dim))
        self.a_dst = nn.Parameter(torch.empty(num_heads, self.head_dim))
        self.edge_bias = nn.Parameter(torch.tensor(0.5))
        self.dropout = nn.Dropout(dropout)
        self.reset_parameters()

    def reset_parameters(self) -> None:
        nn.init.xavier_uniform_(self.W.weight)
        nn.init.xavier_uniform_(self.a_src)
        nn.init.xavier_uniform_(self.a_dst)

    def forward(
        self,
        h: torch.Tensor,
        adj_mask: torch.Tensor,
        adj_norm: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """
        h: (B, N, in_dim)
        adj_mask: (N, N) boolean or 0/1 mask including self-loops
        adj_norm: (N, N) normalized symmetric edge weights
        Returns: (out (B, N, out_dim), attention_weights (B, heads, N, N))
        """
        B, N, _ = h.shape
        z = self.W(h).view(B, N, self.num_heads, self.head_dim)  # (B, N, K, d)
        e_src = (z * self.a_src.unsqueeze(0).unsqueeze(0)).sum(dim=-1)  # (B, N, K)
        e_dst = (z * self.a_dst.unsqueeze(0).unsqueeze(0)).sum(dim=-1)  # (B, N, K)

        # Pairwise additive attention logits: (B, K, N, N)
        logits = e_src.permute(0, 2, 1).unsqueeze(-1) + e_dst.permute(0, 2, 1).unsqueeze(-2)
        logits = F.leaky_relu(logits, negative_slope=0.2)
        logits = logits + self.edge_bias * adj_norm.unsqueeze(0).unsqueeze(0)

        mask = (adj_mask > 0).unsqueeze(0).unsqueeze(0)  # (1, 1, N, N)
        logits = logits.masked_fill(~mask, -1e9)
        attn = F.softmax(logits, dim=-1)
        attn_drop = self.dropout(attn)

        # Aggregate neighbor representations
        z_perm = z.permute(0, 2, 1, 3)  # (B, K, N, d)
        agg = torch.matmul(attn_drop, z_perm)  # (B, K, N, d)
        out = agg.permute(0, 2, 1, 3).contiguous().view(B, N, -1)
        return out, attn


class STGNNLSTM(nn.Module):
    """
    Spatio-Temporal Graph Neural Network + LSTM for 33-district multi-horizon
    and quantile climate forecasting.
    """

    def __init__(
        self,
        input_size: int = 16,
        static_size: int = 6,
        hidden_size: int = 96,
        lstm_layers: int = 2,
        num_heads: int = 4,
        num_horizons: int = 4,
        output_size: int = 7,
        quantiles: tuple[float, ...] = (0.1, 0.5, 0.9),
        dropout: float = 0.2,
        use_spatial_graph: bool = True,
        use_gat: bool = True,
    ):
        super().__init__()
        self.input_size = input_size
        self.static_size = static_size
        self.hidden_size = hidden_size
        self.num_horizons = num_horizons
        self.output_size = output_size
        self.quantiles = quantiles
        self.num_quantiles = len(quantiles)
        self.use_spatial_graph = use_spatial_graph
        self.use_gat = use_gat

        # 1. Temporal LSTM Encoder
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=lstm_layers,
            batch_first=True,
            dropout=dropout if lstm_layers > 1 else 0.0,
        )
        self.temp_norm = nn.LayerNorm(hidden_size)

        # 2. Static Geographic Embedding
        self.static_mlp = nn.Sequential(
            nn.Linear(static_size, 32),
            nn.GELU(),
            nn.Linear(32, 32),
        )

        # 3. Spatial Graph Block
        if use_spatial_graph:
            if use_gat:
                self.gat1 = SpatialGraphAttentionLayer(hidden_size + 32, hidden_size, num_heads=num_heads, dropout=dropout)
                self.gat2 = SpatialGraphAttentionLayer(hidden_size, hidden_size, num_heads=num_heads, dropout=dropout)
            else:
                self.gcn1 = nn.Linear(hidden_size + 32, hidden_size)
                self.gcn2 = nn.Linear(hidden_size, hidden_size)
            self.spatial_norm = nn.LayerNorm(hidden_size)
            fusion_dim = hidden_size * 2 + 32
        else:
            fusion_dim = hidden_size + 32

        # 4. Spatio-Temporal Fusion + Multi-Horizon Quantile Decoder
        self.fusion = nn.Sequential(
            nn.Linear(fusion_dim, hidden_size),
            nn.LayerNorm(hidden_size),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        # Predict (H * D * Q) with explicit non-crossing ordering via P50 + softplus spread
        self.head = nn.Linear(hidden_size, num_horizons * output_size * self.num_quantiles)

    def forward(
        self,
        x_seq: torch.Tensor,
        static_feats: torch.Tensor,
        adj_norm: torch.Tensor,
        adj_mask: torch.Tensor | None = None,
        return_attention: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, torch.Tensor | None]:
        """
        x_seq: (B, N, T, F_dyn)
        static_feats: (N, F_stat) or (B, N, F_stat)
        adj_norm: (N, N)
        adj_mask: (N, N) optional binary mask with self-loops
        Returns:
          preds: (B, N, H, D, Q) when Q=3 (P10, P50, P90), guaranteed monotonic P10 <= P50 <= P90
        """
        B, N, T, F_dyn = x_seq.shape
        x_flat = x_seq.view(B * N, T, F_dyn)
        lstm_out, _ = self.lstm(x_flat)
        h_temp = self.temp_norm(lstm_out[:, -1, :]).view(B, N, self.hidden_size)

        if static_feats.dim() == 2:
            s_emb = self.static_mlp(static_feats).unsqueeze(0).expand(B, -1, -1)
        else:
            s_emb = self.static_mlp(static_feats)

        attn_weights = None
        if self.use_spatial_graph:
            if adj_mask is None:
                adj_mask = (adj_norm > 0).float()
            node_in = torch.cat([h_temp, s_emb], dim=-1)
            if self.use_gat:
                h_sp1, attn1 = self.gat1(node_in, adj_mask, adj_norm)
                h_sp1 = F.gelu(h_sp1)
                h_sp2, attn2 = self.gat2(h_sp1, adj_mask, adj_norm)
                attn_weights = 0.5 * (attn1 + attn2)
                h_spatial = self.spatial_norm(h_temp + h_sp2)
            else:
                h_sp1 = F.gelu(self.gcn1(torch.matmul(adj_norm, node_in)))
                h_sp2 = self.gcn2(torch.matmul(adj_norm, h_sp1))
                h_spatial = self.spatial_norm(h_temp + h_sp2)
            fused = self.fusion(torch.cat([h_temp, h_spatial, s_emb], dim=-1))
        else:
            fused = self.fusion(torch.cat([h_temp, s_emb], dim=-1))

        raw = self.head(fused).view(B, N, self.num_horizons, self.output_size, self.num_quantiles)
        if self.num_quantiles == 3:
            # Enforce non-crossing quantiles: P50 = raw[..., 1], P10 = P50 - softplus(raw[...,0]), P90 = P50 + softplus(raw[...,2])
            p50 = raw[..., 1]
            lo_gap = F.softplus(raw[..., 0]) + 1e-4
            hi_gap = F.softplus(raw[..., 2]) + 1e-4
            p10 = p50 - lo_gap
            p90 = p50 + hi_gap
            out = torch.stack([p10, p50, p90], dim=-1)
        else:
            out = raw

        if return_attention:
            return out, attn_weights
        return out


def pinball_loss(
    preds: torch.Tensor,
    targets: torch.Tensor,
    quantiles: tuple[float, ...] = (0.1, 0.5, 0.9),
    horizon_weights: torch.Tensor | None = None,
) -> torch.Tensor:
    """
    Multi-quantile pinball loss + auxiliary P50 Huber stabilization.
    preds: (..., Q)
    targets: (...) matching preds shape without last dim
    """
    losses = []
    for q_idx, q in enumerate(quantiles):
        err = targets - preds[..., q_idx]
        loss_q = torch.maximum(q * err, (q - 1.0) * err)
        if horizon_weights is not None:
            # Broadcast over horizon dimension (-2 in (..., H, D))
            loss_q = loss_q * horizon_weights
        losses.append(loss_q.mean())
    q_loss = sum(losses) / len(losses)
    # Small smooth L1 anchor on median for stability on precipitation spikes
    p50_idx = len(quantiles) // 2
    med_loss = F.smooth_l1_loss(preds[..., p50_idx], targets, beta=0.5)
    return q_loss + 0.15 * med_loss
