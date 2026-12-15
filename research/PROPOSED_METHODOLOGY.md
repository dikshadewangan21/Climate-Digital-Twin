# Proposed Methodology

## 1. 33-District Spatial Graph Formulation
Let $\mathcal{G} = (\mathcal{V}, \mathcal{E}, \mathbf{A})$ represent Chhattisgarh's $N = 33$ districts. Each node $v_i \in \mathcal{V}$ is positioned at its district centroid $(\phi_i, \lambda_i)$ with static physiographic vector $\mathbf{s}_i \in \mathbb{R}^6$: standardized latitude, standardized longitude, standardized elevation $z_i$, and one-hot physiographic zone (Northern Hills, Central Plains, Bastar Plateau). Undirected edges $(i, j) \in \mathcal{E}$ connect districts within geodesic Haversine distance $d_{ij} \le 115\,\text{km}$ augmented with each node's $k=4$ nearest neighbors, yielding $132$ undirected edges ($297$ directed edges with self-loops). Edge weights follow a Gaussian kernel $w_{ij} = \exp(-d_{ij}^2 / 2\sigma^2)$ with $\sigma = 83.63\,\text{km}$, normalized via $\hat{\mathbf{A}} = \tilde{\mathbf{D}}^{-1/2}(\mathbf{W} + \mathbf{I})\tilde{\mathbf{D}}^{-1/2}$.

## 2. ST-GNN + LSTM Forecasting Model
Given a 7-day multivariate dynamic sequence $\mathbf{X}_{t-6:t} \in \mathbb{R}^{B \times N \times 7 \times 16}$ across all $N=33$ districts:
1. **Temporal Encoder:** A shared 2-layer LSTM ($d_h = 96$, LayerNorm, dropout $0.2$) maps each district's 7-day history into temporal state $\mathbf{H}^{\text{temp}} \in \mathbb{R}^{B \times N \times 96}$.
2. **Static Conditioning:** A 2-layer MLP embeds $\mathbf{s}_i$ into $\mathbf{e}_i \in \mathbb{R}^{32}$.
3. **Spatial Graph Attention:** Two masked 4-head Graph Attention layers compute pairwise attention coefficients biased by $\hat{A}_{ij}$:
   $$\alpha_{ij}^{(k)} = \text{softmax}_j\!\left(\text{LeakyReLU}\!\left(\mathbf{a}_{\text{src}}^{(k)\top}\mathbf{W}\mathbf{h}_i + \mathbf{a}_{\text{dst}}^{(k)\top}\mathbf{W}\mathbf{h}_j\right) + \beta \hat{A}_{ij}\right)$$
   producing residual spatial representation $\mathbf{H}^{\text{spat}} = \text{LN}(\mathbf{H}^{\text{temp}} + \text{GAT}_2(\text{GELU}(\text{GAT}_1([\mathbf{H}^{\text{temp}}, \mathbf{e}]))))$.
4. **Non-Crossing Multi-Horizon Quantile Decoder:** Fused node states $[\mathbf{H}^{\text{temp}}, \mathbf{H}^{\text{spat}}, \mathbf{e}]$ project directly to horizons $h \in \{1, 3, 5, 7\}$ days and $D=7$ target variables (`Tmax`, `Tmin`, `Tmean`, `Precip`, `RH`, `Wind`, `SM_0_7cm`) for quantiles $q \in \{0.10, 0.50, 0.90\}$:
   $$\hat{y}_{0.50} = r_1, \qquad \hat{y}_{0.10} = \hat{y}_{0.50} - \text{softplus}(r_0) - \epsilon, \qquad \hat{y}_{0.90} = \hat{y}_{0.50} + \text{softplus}(r_2) + \epsilon$$
   guaranteeing strict quantile ordering $\hat{y}_{0.10} < \hat{y}_{0.50} < \hat{y}_{0.90}$. Training minimizes horizon-weighted Pinball Loss plus SmoothL1 stabilization.

## 3. Conformalized Quantile Regression (CQR)
Using the held-out chronological validation split $\mathcal{D}_{\text{cal}}$ (`2023-01-01` to `2024-06-30`), nonconformity scores $E_{i,h,d} = \max(\hat{y}_{0.10} - y, \; y - \hat{y}_{0.90})$ are computed per $(h, d)$. Setting $\Delta_{h,d} = Q_{1-\alpha}\!\left(\{E_{i,h,d}\}; 1 - \alpha\right)$ with $\alpha = 0.20$ produces calibrated intervals $[\hat{y}_{0.10} - \Delta_{h,d},\; \hat{y}_{0.90} + \Delta_{h,d}]$.

## 4. Localized Ensemble Kalman Filter (EnKF)
Define the regional climate state vector $\mathbf{x}_t \in \mathbb{R}^{33 \times 7}$. Given $M=32$ spatially correlated ensemble members $\mathbf{x}_b^{(m)}$ drawn from the ST-GNN+LSTM predictive mean and quantile spread ($\sigma \approx (P_{90}-P_{10})/2.563$), and incoming observation $\mathbf{y}_t$ with diagonal error covariance $\mathbf{R}$, the localized Kalman gain is:
$$\mathbf{B}_{\text{loc}} = \left(\frac{1}{M-1}\mathbf{A}_b\mathbf{A}_b^\top\right) \odot \mathbf{C}_{\text{GC}}(L=180\,\text{km}), \qquad \mathbf{K} = \mathbf{B}_{\text{loc}}\mathbf{H}^\top(\mathbf{H}\mathbf{B}_{\text{loc}}\mathbf{H}^\top + \mathbf{R})^{-1}$$
$$\mathbf{x}_a^{(m)} = \Pi_{\mathcal{C}}\!\left(\mathbf{x}_b^{(m)} + \mathbf{K}(\mathbf{y}_t + \boldsymbol{\epsilon}^{(m)} - \mathbf{H}\mathbf{x}_b^{(m)})\right)$$
where $\mathbf{C}_{\text{GC}}$ is the 5th-order Gaspari-Cohn compact correlation matrix and $\Pi_{\mathcal{C}}$ enforces physical bounds ($R \ge 0$, $RH \in [5, 100]$, $SM \in [0.02, 0.65]$, $T_{\min} \le T_{\text{mean}} \le T_{\max}$).

## 5. Extreme Climate Risk & Explainability
- **Heatwave:** IMD Plains ($T_{\max} \ge 40^\circ\text{C}$, $\Delta T_{\max} \ge 4.5^\circ\text{C}$, or $T_{\max} \ge 45^\circ\text{C}$) vs. Hills ($z \ge 500\,\text{m}$, $T_{\max} \ge 30^\circ\text{C}$, $\Delta T_{\max} \ge 4.5^\circ\text{C}$), supplemented by quantile-derived exceedance probability.
- **Drought & Compound Risk:** Empirical normal-score $\text{SPI}_{30}$ / $\text{SPI}_{90}$ (meteorological), weighted $0.65\,z_{SM} + 0.35\,z_{\text{veg}}$ (agricultural), and Compound Heat-Drought Risk Index $\text{CHDRI} \in [0, 100]$.
- **Explainability:** 16-step Integrated Gradients on `STGNNLSTM`, exact TreeSHAP on `XGBoostForecaster`, and feature-group masking ablation.
