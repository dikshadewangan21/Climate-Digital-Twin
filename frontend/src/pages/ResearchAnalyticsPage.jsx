import React, { useState, useEffect, useCallback } from 'react';
import {
  BarChart3,
  BrainCircuit,
  ShieldCheck,
  Layers,
  Sparkles,
  Database,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  getResearchOverview,
  getResearchBenchmarks,
  getResearchUncertainty,
  getResearchExplainability,
  getVerificationSummary,
} from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { HistoricalEventReplay } from '../components/Research/HistoricalEventReplay';
import { SeasonalDriftCard } from '../components/Research/SeasonalDriftCard';
import { ResearchEvidenceExportButton } from '../components/Research/ResearchEvidenceExportButton';

export const ResearchAnalyticsPage = () => {
  const [overview, setOverview] = useState(null);
  const [benchmarks, setBenchmarks] = useState(null);
  const [uncertainty, setUncertainty] = useState(null);
  const [xai, setXai] = useState(null);
  const [verification, setVerification] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [ov, bm, un, ex, vf] = await Promise.all([
      getResearchOverview(),
      getResearchBenchmarks(),
      getResearchUncertainty(),
      getResearchExplainability(),
      getVerificationSummary(),
    ]);
    if (!bm.success) {
      setError(bm.error || 'Research outputs not yet available.');
    } else {
      setOverview(ov.data);
      setBenchmarks(bm.data);
      setUncertainty(un.data);
      setXai(ex.data);
      if (vf.success) setVerification(vf.data);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (loading) return <LoadingState message="Loading reproducible benchmark results, uncertainty calibration & XAI..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  const exp1 = benchmarks?.exp1_model_comparison || [];
  const exp2 = benchmarks?.exp2_horizon_comparison || [];
  const exp3 = benchmarks?.exp3_spatial_generalization || [];
  const exp6 = benchmarks?.exp6_ablation_study || [];
  const r2Mape = benchmarks?.extended_r2_mape || [];
  const featAbl = xai?.feature_ablation || [];
  const permImp = xai?.permutation_importance?.groups || [];
  const igTmax = (xai?.integrated_gradients?.targets?.temperature_2m_max?.global_feature_ranking || []).slice(0, 10);
  const xgbShap = (xai?.xgboost_treeshap?.ranking || []).slice(0, 10);

  // Horizon chart data pivoted by horizon_days
  const horizonChart = [1, 3, 5, 7].map((h) => {
    const row = { horizon: `${h}d` };
    exp2.filter((r) => r.horizon_days === h).forEach((r) => {
      row[r.model] = r.tmax_mae;
    });
    return row;
  });

  // Uncertainty per horizon chart
  const uncRaw = uncertainty?.uncalibrated?.per_horizon || {};
  const uncCal = uncertainty?.conformal_calibrated?.per_horizon || {};
  const uncChart = ['1d', '3d', '5d', '7d'].map((h) => ({
    horizon: h,
    uncalibrated_picp: Math.round((uncRaw[h]?.picp || 0) * 1000) / 10,
    calibrated_picp: Math.round((uncCal[h]?.picp || 0) * 1000) / 10,
    crps: uncCal[h]?.crps || 0,
  }));

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      {/* Header */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-slate-900 via-blue-950/60 to-cyan-950/60 border border-cyan-500/30 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-semibold">
            <BarChart3 className="w-3.5 h-3.5" />
            <span>REPRODUCIBLE EXPERIMENTAL BENCHMARKS (CHRONOLOGICAL TEST: 2024–2026)</span>
          </div>
          <h1 className="text-2xl font-black text-white font-heading">
            Research Analytics, Ablations & Explainable AI
          </h1>
          <p className="text-xs text-slate-300">
            {overview?.split_metadata?.protocol_note}
          </p>
        </div>
        <ResearchEvidenceExportButton />
      </div>

      {/* Experiment 1 Table */}
      <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
        <h2 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
          <BrainCircuit className="w-4 h-4 text-cyan-400" />
          <span>Experiment 1: 7-Model Benchmark Comparison (Test Split)</span>
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">Model</th>
                <th className="py-2 pr-3">Tmax MAE</th>
                <th className="py-2 pr-3">Tmax RMSE</th>
                <th className="py-2 pr-3">Tmax Bias</th>
                <th className="py-2 pr-3">Tmax Skill</th>
                <th className="py-2 pr-3">Rain MAE</th>
                <th className="py-2 pr-3">Rain RMSE</th>
                <th className="py-2 pr-3">Rain CSI</th>
                <th className="py-2 pr-3">Soil M MAE</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono">
              {exp1.map((r) => (
                <tr key={r.model} className={r.model === 'ST-GNN+LSTM' ? 'bg-cyan-950/30 font-bold text-cyan-200' : 'hover:bg-slate-800/40'}>
                  <td className="py-2 pr-3 font-sans text-white">{r.model}</td>
                  <td className="py-2 pr-3">{r.tmax_mae}°C</td>
                  <td className="py-2 pr-3">{r.tmax_rmse}°C</td>
                  <td className="py-2 pr-3">{r.tmax_bias}°C</td>
                  <td className="py-2 pr-3 text-emerald-300">{r.tmax_skill_score}</td>
                  <td className="py-2 pr-3">{r.rain_mae} mm</td>
                  <td className="py-2 pr-3">{r.rain_rmse} mm</td>
                  <td className="py-2 pr-3 text-cyan-300">{r.rain_csi_2_5mm}</td>
                  <td className="py-2 pr-3">{r.soil_moisture_mae}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Exp 2 Horizon Chart & Uncertainty Calibration Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">
            Experiment 2: Forecast Horizon Decay (Tmax MAE °C)
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={horizonChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="horizon" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} unit="°C" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '10px' }} />
                <Line type="monotone" dataKey="ST-GNN+LSTM" stroke="#22d3ee" strokeWidth={2.5} />
                <Line type="monotone" dataKey="XGBoost" stroke="#10b981" strokeWidth={1.8} />
                <Line type="monotone" dataKey="ClimateLSTM" stroke="#f97316" strokeWidth={1.8} />
                <Line type="monotone" dataKey="GRU" stroke="#a855f7" strokeWidth={1.5} />
                <Line type="monotone" dataKey="Persistence" stroke="#64748b" strokeDasharray="4 4" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Conformal Uncertainty Calibration (Target PICP = 80%)</span>
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={uncChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="horizon" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} unit="%" domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="uncalibrated_picp" name="Uncalibrated PICP (%)" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="calibrated_picp" name="CQR Calibrated PICP (%)" fill="#06b6d4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Explainable AI: Integrated Gradients & TreeSHAP */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-cyan-400" />
            <span>Integrated Gradients — Global Drivers (ST-GNN+LSTM Tmax)</span>
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={igTmax} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" stroke="#64748b" tick={{ fontSize: 10 }} unit="%" />
                <YAxis type="category" dataKey="label" width={140} stroke="#94a3b8" tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Bar dataKey="importance_pct" name="Importance (%)" fill="#22d3ee" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Layers className="w-4 h-4 text-emerald-400" />
            <span>TreeSHAP — Feature Importance (XGBoost 1d Tmax)</span>
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={xgbShap} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis type="number" stroke="#64748b" tick={{ fontSize: 10 }} unit="%" />
                <YAxis type="category" dataKey="label" width={140} stroke="#94a3b8" tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Bar dataKey="importance_pct" name="SHAP Share (%)" fill="#10b981" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Experiment 6 Ablation + Feature Ablation + Spatial Gen + IMD 2025 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">
            Experiment 6: Architecture Ablation & Feature-Group Ablation
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-1.5 pr-2">Variant</th>
                  <th className="py-1.5 pr-2">Tmax MAE</th>
                  <th className="py-1.5 pr-2">Rain MAE</th>
                  <th className="py-1.5 pr-2">PICP (80%)</th>
                  <th className="py-1.5 pr-2">CRPS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {exp6.map((r, i) => (
                  <tr key={i}>
                    <td className="py-1.5 pr-2 font-sans text-slate-200">{r.model}</td>
                    <td className="py-1.5 pr-2">{r.tmax_mae}°C</td>
                    <td className="py-1.5 pr-2">{r.rain_mae} mm</td>
                    <td className="py-1.5 pr-2 text-cyan-300">{r.picp_80 ?? '--'}</td>
                    <td className="py-1.5 pr-2 text-emerald-300">{r.crps ?? '--'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="pt-3 border-t border-slate-800 space-y-3">
            <div>
              <div className="text-xs font-bold text-slate-300 mb-2">Feature-Group Masking Impact (Δ Tmax MAE)</div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                {featAbl.filter((f) => f.ablated_group !== 'none (full_features)').map((f) => (
                  <div key={f.ablated_group} className="p-2 rounded-lg bg-slate-950 border border-slate-800 flex justify-between">
                    <span className="text-slate-400">{f.ablated_group}</span>
                    <span className="font-mono text-amber-300">+{f.delta_tmax_mae_c}°C</span>
                  </div>
                ))}
              </div>
            </div>

            {permImp.length > 0 && (
              <div>
                <div className="text-xs font-bold text-slate-300 mb-2">
                  Permutation Importance on Test Split (ST-GNN vs XGBoost Δ Tmax MAE)
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                  {permImp.map((p) => (
                    <div key={p.feature_group} className="p-2 rounded-lg bg-slate-950 border border-slate-800 flex justify-between gap-2">
                      <span className="text-slate-400 capitalize">{p.feature_group.replace(/_/g, ' ')}</span>
                      <span className="font-mono text-cyan-300">
                        +{p.stgnn_delta_tmax_mae_c}°C / +{p.xgboost_delta_tmax_mae_c ?? '--'}°C
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {r2Mape.length > 0 && (
              <div>
                <div className="text-xs font-bold text-slate-300 mb-2">Explained Variance (R²) — Test Split</div>
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  {r2Mape.map((row) => (
                    <div key={row.model} className="p-2 rounded-lg bg-slate-950 border border-slate-800 flex justify-between">
                      <span className="text-slate-300">{row.model}</span>
                      <span className="font-mono text-emerald-300">
                        Tmax R²={row.tmax_r2} · Rain R²={row.rain_r2}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Database className="w-4 h-4 text-blue-400" />
            <span>Experiment 3 (Held-Out Districts) & IMD 2025 Validation</span>
          </h3>
          <div className="overflow-x-auto max-h-48">
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-1.5 pr-2">Held-Out District</th>
                  <th className="py-1.5 pr-2">Model</th>
                  <th className="py-1.5 pr-2">Tmax MAE</th>
                  <th className="py-1.5 pr-2">Rain MAE</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {exp3.map((r, i) => (
                  <tr key={i}>
                    <td className="py-1.5 pr-2 font-sans capitalize text-slate-200">{r.district_id}</td>
                    <td className="py-1.5 pr-2 font-sans text-slate-300">{r.model}</td>
                    <td className="py-1.5 pr-2 text-cyan-300">{r.tmax_mae}°C</td>
                    <td className="py-1.5 pr-2">{r.rain_mae} mm</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {overview?.imd_2025_validation && (
            <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 text-xs space-y-1.5">
              <div className="font-bold text-cyan-300">Independent IMD 2025 Gridded Validation (n=12,045)</div>
              <div className="flex justify-between">
                <span className="text-slate-400">IMD 1.0° Tmax vs ERA5 Tmax:</span>
                <span className="font-mono text-white">
                  MAE {overview.imd_2025_validation.temperature_metrics?.mae_c}°C • r = {overview.imd_2025_validation.temperature_metrics?.pearson_r}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">IMD 0.25° Rain (08:30 IST shift +1d):</span>
                <span className="font-mono text-emerald-300">
                  CSI = {overview.imd_2025_validation.rainfall_alignment_comparison?.['shift_+1d']?.rainy_day_csi_2_5mm} • r = {overview.imd_2025_validation.rainfall_alignment_comparison?.['shift_+1d']?.pearson_r}
                </span>
              </div>
              {overview?.nwp_2025_comparison && (
                <div className="space-y-1">
                  <div className="flex justify-between">
                    <span className="text-slate-400">2025 Fair 1d NWP vs ST-GNN+LSTM (Tmax MAE):</span>
                    <span className="font-mono text-amber-300">
                      NWP {overview.nwp_2025_comparison.lead_1d?.nwp_prev1d_tmax_mae ?? overview.nwp_2025_comparison.nwp_tmax_mae}°C vs ST-GNN {overview.nwp_2025_comparison.lead_1d?.stgnn_1d_tmax_mae ?? overview.nwp_2025_comparison.stgnn_tmax_mae}°C
                    </span>
                  </div>
                  {overview.nwp_2025_comparison.lead_3d && (
                    <div className="flex justify-between">
                      <span className="text-slate-400">2025 Fair 3d NWP vs ST-GNN+LSTM (Tmax MAE):</span>
                      <span className="font-mono text-amber-300">
                        NWP {overview.nwp_2025_comparison.lead_3d.nwp_prev3d_tmax_mae}°C vs ST-GNN {overview.nwp_2025_comparison.lead_3d.stgnn_3d_tmax_mae}°C
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Live & Locked Forecast Accuracy Verification Dashboard */}
      {verification && (
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              <span>Realized 24h Verification Ledger &amp; Horizon Baseline Benchmarks (ST-GNN+LSTM vs Persistence &amp; Climatology)</span>
            </h3>
            <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-mono border ${
              verification.total_verified > 0
                ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
            }`}>
              {verification.total_verified > 0
                ? `${verification.total_verified} Verified Records`
                : `Awaiting Target Window (${verification.pending_verification || 0} Pending)`}
            </span>
          </div>

          <p className="text-xs text-slate-300">
            {verification.note} Real-time issued forecasts remain strictly pending until their target calendar date completes in IST.
          </p>

          {(verification.locked_test_benchmark?.horizons || []).length > 0 && (
            <div className="overflow-x-auto max-h-64">
              <table className="w-full text-left text-xs">
                <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-1.5 pr-3">Model</th>
                    <th className="py-1.5 pr-2">Horizon</th>
                    <th className="py-1.5 pr-2">Tmax MAE</th>
                    <th className="py-1.5 pr-2">Tmax RMSE</th>
                    <th className="py-1.5 pr-2">Tmax Skill</th>
                    <th className="py-1.5 pr-2">Rain MAE</th>
                    <th className="py-1.5">Rain CSI (2.5mm)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono">
                  {verification.locked_test_benchmark.horizons
                    .filter((r) => ['Persistence', 'SeasonalClimatology', 'XGBoost', 'GRU', 'ST-GNN+LSTM'].includes(r.model) && [1, 3, 7].includes(Number(r.horizon_days)))
                    .map((r, i) => (
                      <tr key={i} className={r.model === 'ST-GNN+LSTM' ? 'bg-cyan-500/10' : ''}>
                        <td className="py-1.5 pr-3 font-sans font-semibold text-slate-200">{r.model}</td>
                        <td className="py-1.5 pr-2">{r.horizon_days}d</td>
                        <td className="py-1.5 pr-2 text-cyan-300">{r.tmax_mae}°C</td>
                        <td className="py-1.5 pr-2">{r.tmax_rmse}°C</td>
                        <td className="py-1.5 pr-2 text-emerald-300">{r.tmax_skill_score}</td>
                        <td className="py-1.5 pr-2">{r.rain_mae} mm</td>
                        <td className="py-1.5 text-indigo-300">{r.rain_csi_2_5mm}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      <SeasonalDriftCard />

      <HistoricalEventReplay />
    </div>
  );
};

export default ResearchAnalyticsPage;
