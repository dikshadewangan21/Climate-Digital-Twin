# Related Work

## 1. Gridded Climate Reanalysis and Indian Meteorological Datasets
High-resolution land-surface reanalysis and station-interpolated grids form the empirical backbone of regional climate modeling over India:
- **Muñoz-Sabater, J., et al. (2021).** *ERA5-Land: a state-of-the-art global reanalysis dataset for land applications.* Earth System Science Data, 13(9), 4349–4383. DOI: `https://doi.org/10.5194/essd-13-4349-2021`
- **Pai, D. S., Sridhar, L., Rajeevan, M., Sreejith, O. P., Satbhai, N. S., & Mukhopadhyay, B. (2014).** *Development of a new high spatial resolution ($0.25^\circ \times 0.25^\circ$) long period (1901–2010) daily gridded rainfall data set over India and its comparison with existing data sets over the region.* MAUSAM, 65(1), 1–18. DOI: `https://doi.org/10.54302/mausam.v65i1.851`
- **Srivastava, A. K., Rajeevan, M., & Kshirsagar, S. R. (2009).** *Development of a high resolution daily gridded temperature data set (1969–2005) for the Indian region.* Atmospheric Science Letters, 10(4), 249–254. DOI: `https://doi.org/10.1002/asl.232`

While ERA5/ERA5-Land provide continuous multi-layer soil moisture and atmospheric variables, they remain model-reanalysis estimates; pairing them with independent station-gridded IMD rainfall and temperature prevents circular validation.

## 2. Spatio-Temporal Graph Neural Networks for Weather Forecasting
Graph neural architectures relax the spatial-independence assumption of point-wise recurrent models by propagating synoptic signals across neighboring nodes:
- **Veličković, P., Cucurull, G., Casanova, A., Romero, A., Liò, P., & Bengio, Y. (2018).** *Graph Attention Networks.* International Conference on Learning Representations (ICLR 2018). DOI: `https://doi.org/10.48550/arXiv.1710.10903`

In ClimateTwin AI, masked multi-head Graph Attention is coupled with a 2-layer LSTM temporal encoder (`ST-GNN + LSTM`) and static physiographic node conditioning across all 33 Chhattisgarh districts.

## 3. Uncertainty Quantification & Conformal Calibration
Deterministic forecasts obscure horizon-dependent error growth and extreme-event likelihoods:
- **Romano, Y., Patterson, E., & Candès, E. J. (2019).** *Conformalized Quantile Regression.* Advances in Neural Information Processing Systems (NeurIPS 2019), 32. DOI: `https://doi.org/10.48550/arXiv.1905.03222`

By calibrating non-crossing P10/P50/P90 quantile heads using split Conformalized Quantile Regression (CQR) on an isolated chronological calibration split (`2023-07-08` to `2024-06-30`) disjoint from early stopping (`val`), our system avoids calibration overfitting.

## 4. Sequential Data Assimilation for Climate Digital Twins
Data assimilation closes the loop between predictive models and incoming observations:
- **Evensen, G. (1994).** *Sequential data assimilation with a nonlinear quasi-geostrophic model using Monte Carlo methods to forecast error statistics.* Journal of Geophysical Research: Oceans, 99(C5), 10143–10162. DOI: `https://doi.org/10.1029/94JC00572`
- **Gaspari, G., & Cohn, S. E. (1999).** *Construction of correlation functions in two and three dimensions.* Quarterly Journal of the Royal Meteorological Society, 125(554), 723–757. DOI: `https://doi.org/10.1002/qj.49712555417`

We formulate a 231-dimensional ($33 \times 7$) state-space Localized Stochastic Ensemble Kalman Filter with 5th-order Gaspari-Cohn spatial localization ($L=180\,\text{km}$) benchmarked against causal EMA bias correction.

## 5. Explainable AI
- **Sundararajan, M., Taly, A., & Yan, Q. (2017).** *Axiomatic Attribution for Deep Networks.* International Conference on Learning Representations / ICML 2017. DOI: `https://doi.org/10.48550/arXiv.1703.01365`
- **Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N., & Lee, S.-I. (2020).** *From local explanations to global understanding with explainable AI for trees.* Nature Machine Intelligence, 2(1), 56–67. DOI: `https://doi.org/10.1038/s42256-019-0138-9`

Integrated Gradients combined with TreeSHAP and feature-group masking ablation provide predictive attribution rather than unverified causal proof.

## 6. Compound Climate Events & Sectoral Risk Framing
- **Zscheischler, J., Westra, S., van den Hurk, B. J. J. M., Seneviratne, S. I., Ward, P. J., Pitman, A., AghaKouchak, A., Bresch, D. N., Leonard, M., Wahl, T., & Zhang, X. (2018).** *Future climate risk from compound events.* Nature Climate Change, 8(6), 469–477. DOI: `https://doi.org/10.1038/s41558-018-0156-3`

Phase 2 extends meteorological forecasts into a coupled **Climate–Industry–Agriculture–Water Nexus** using IPCC Hazard–Exposure–Sensitivity–Adaptive Capacity decomposition, empirical joint heat-drought tail dependence, Kharif paddy crop-calendar vulnerability, and CGWRD/CWC/CGWB water-stress accounting across Chhattisgarh.
