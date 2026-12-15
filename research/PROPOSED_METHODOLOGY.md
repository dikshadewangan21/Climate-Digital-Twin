# Proposed Methodology (Phase 1 & Phase 2 Architecture)

## 1. 33-District Spatial Graph Formulation
Let $\mathcal{G} = (\mathcal{V}, \mathcal{E}, \mathbf{A})$ represent Chhattisgarh's $N = 33$ districts. Each node $v_i \in \mathcal{V}$ is positioned at its district centroid $(\phi_i, \lambda_i)$ with static physiographic vector $\mathbf{s}_i \in \mathbb{R}^6$: standardized latitude, standardized longitude, standardized elevation $z_i$, and one-hot physiographic zone (Northern Hills, Central Plains, Bastar Plateau). Undirected edges $(i, j) \in \mathcal{E}$ connect districts within geodesic Haversine distance $d_{ij} \le 115\,\text{km}$ augmented with each node's $k=4$ nearest neighbors, yielding $132$ undirected edges ($297$ directed edges with self-loops). Edge weights follow $w_{ij} = \exp(-d_{ij}^2 / 2\sigma^2)$ ($\sigma = 83.63\,\text{km}$), symmetrically normalized as $\hat{\mathbf{A}} = \tilde{\mathbf{D}}^{-1/2}(\mathbf{W} + \mathbf{I})\tilde{\mathbf{D}}^{-1/2}$.

## 2. ST-GNN + LSTM Forecasting Model
Given a 7-day multivariate sequence $\mathbf{X}_{t-6:t} \in \mathbb{R}^{B \times N \times 7 \times 16}$:
1. **Temporal Encoder:** Shared 2-layer LSTM ($d_h = 96$, LayerNorm, dropout $0.2$) encodes 7-day lag histories into $\mathbf{H}^{\text{temp}} \in \mathbb{R}^{B \times N \times 96}$.
2. **Spatial Graph Attention:** Two masked 4-head Graph Attention layers bias attention logits with $\beta \hat{A}_{ij}$ to aggregate cross-district synoptic signals into $\mathbf{H}^{\text{spat}}$.
3. **Non-Crossing Quantile Head:** Projects $[\mathbf{H}^{\text{temp}}, \mathbf{H}^{\text{spat}}, \mathbf{e}]$ to horizons $h \in \{1, 3, 5, 7\}$ and $D=7$ targets (`Tmax`, `Tmin`, `Tmean`, `Precip`, `RH`, `Wind`, `SM_0_7cm`) for $q \in \{0.10, 0.50, 0.90\}$:
   $$\hat{y}_{0.50} = r_1, \quad \hat{y}_{0.10} = \hat{y}_{0.50} - \text{softplus}(r_0) - \epsilon, \quad \hat{y}_{0.90} = \hat{y}_{0.50} + \text{softplus}(r_2) + \epsilon$$

## 3. Disjoint Conformalized Quantile Regression (CQR)
Using the strictly isolated calibration split $\mathcal{D}_{\text{cal}}$ (`2023-07-08` to `2024-06-30`, never touched during gradient training or validation early stopping), nonconformity scores $E_{i,h,d} = \max(\hat{y}_{0.10} - y,\; y - \hat{y}_{0.90})$ yield conformal offsets $\Delta_{h,d}$ calibrated for nominal $80\%$ prediction intervals ($\alpha = 0.20$).

## 4. Causal Localized EnKF State Assimilation
Given $M=32$ spatially correlated ensemble members $\mathbf{x}_b^{(m)}$ around predictive P50 and quantile spread $\sigma \approx (P_{90}-P_{10})/2.563$, incoming origin observations $\mathbf{y}_t$ update the 231-dimensional ($33 \times 7$) digital twin state via Gaspari-Cohn covariance localization ($L=180\,\text{km}$) and physical constraint projection $\Pi_{\mathcal{C}}$. Assimilation skill is compared against both open-loop forecasts and a strictly causal 14-day Exponential Moving Average (EMA) bias-correction baseline.

## 5. Multi-Sector Climate–Industry–Agriculture–Water Nexus (Phase 2)
1. **Industrial Climate Vulnerability:** Across $K=16$ verified facilities (`backend/nexus/industrial_vulnerability.py`), $V_k = 100 \cdot (0.35 H_i + 0.25 E_k + 0.25 S_k + 0.15(1 - AC_k))$, isolating regional climate hazard $H_i$ from engineering water sensitivity $S_k$ and institutional/reservoir capacity $AC_k$.
2. **Crop-Stage Kharif Paddy Stress:** Maps day-of-year into five phenological phases (`Nursery/Transplanting`, `Vegetative`, `Reproductive`, `Flowering`, `Grain-Filling`) with stage-specific weights over rainfall (`SPI-30`), soil moisture (`sm_z`), critical heat exceedance ($T_{\max} \ge 35\text{–}38^\circ\text{C}$), and MODIS MOD13Q1 2025 VCI.
3. **Shared Water-Resource Pressure:** Anchors 33 districts to Chhattisgarh's 5 CGWRD basins (`Mahanadi 56.15%`, `Godavari 28.64%`, `Ganga 13.62%`, `Brahmani 1.03%`, `Narmada 0.55%`), CWC FRL reservoirs, and CGWB March 2024 groundwater (`47.32%` extraction), computing normalized Demand-to-Supply ($D/S$) stress proxies across six policy/hydro-climatic regimes.
4. **Probabilistic Noisy-OR Compound Nexus:** Computes joint heat-drought tail dependence $\text{LM}_i = P(H_i \cap D_i)/(P(H_i)P(D_i))$ and aggregates coupled sectoral risks via noisy-OR probability:
   $$P_{\text{nexus},i} = 1 - (1 - P_{\text{ag},i})(1 - P_{\text{ind},i})(1 - P_{\text{water},i})$$
5. **Counterfactual Adaptation Sensitivity:** Evaluates coupled warming ($+\Delta T$), rainfall deficit ($-\Delta R$), irrigation efficiency ($+E_{\text{irr}}$), and industrial water recycling/ZLD ($+E_{\text{ind}}$) as explicitly labeled sensitivity scenarios.
