import React, { useState } from 'react';
import { CloudRain, ShieldCheck, Info, Gauge } from 'lucide-react';

export const ForecastConfidencePanel = ({ probForecast, rainRegimesData }) => {
  const [showMethod, setShowMethod] = useState(false);

  const horizons = probForecast?.horizons || [];
  const h1 = horizons[0];
  if (!h1) return null;

  const exMethod = probForecast?.exceedance_methodology || rainRegimesData?.exceedance_methodology;
  const stdBench = rainRegimesData?.locked_test_regime_benchmark?.standard_additive_cqr;
  const condBench = rainRegimesData?.locked_test_regime_benchmark?.ex_ante_wet_conditional_cqr;
  const regimes = stdBench?.regimes || {};
  const brier = stdBench?.brier_scores || {};

  const h1Exceed = h1.rainfall_exceedance_probs || {};
  const rainIv = h1.rainfall_mm || {};
  const tmaxIv = h1.temperature_max_c || {};

  const regimeRows = [
    { key: 'light_lt_2_5mm', label: 'Light Rain (< 2.5 mm)', std: regimes.light_lt_2_5mm, cond: condBench?.regimes?.light_lt_2_5mm },
    { key: 'moderate_2_5_to_15mm', label: 'Moderate (2.5–15 mm)', std: regimes.moderate_2_5_to_15mm, cond: condBench?.regimes?.moderate_2_5_to_15mm },
    { key: 'heavy_ge_15mm', label: 'Heavy Rain (≥ 15 mm)', std: regimes.heavy_ge_15mm, cond: condBench?.regimes?.heavy_ge_15mm },
    { key: 'very_heavy_ge_35mm', label: 'Very Heavy (≥ 35 mm)', std: regimes.very_heavy_ge_35mm, cond: condBench?.regimes?.very_heavy_ge_35mm },
  ].filter((r) => r.std?.n_samples > 0);

  return (
    <div className="p-5 rounded-3xl bg-slate-900/90 border border-indigo-500/30 space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 text-indigo-300 text-[11px] font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>FORECAST CONFIDENCE &amp; RAINFALL RELIABILITY</span>
          </div>
          <h3 className="text-base font-extrabold text-white">
            Probabilistic P10–P50–P90 Bands &amp; Heavy-Rain Threshold Exceedance
          </h3>
        </div>
        <button
          onClick={() => setShowMethod((v) => !v)}
          className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-cyan-300 font-medium flex items-center gap-1.5 cursor-pointer"
        >
          <Info className="w-3.5 h-3.5" />
          {showMethod ? 'Hide Derivation' : 'Exceedance Math'}
        </button>
      </div>

      {/* Plain-Language Interpretation Box */}
      <div className="p-3.5 rounded-2xl bg-slate-950/80 border border-slate-800 text-xs text-slate-300 space-y-1.5">
        <div className="font-semibold text-white">What does P10–P50–P90 mean?</div>
        <p className="leading-relaxed">
          Instead of a single deterministic number, <strong>P50</strong> is the median forecast, while the <strong>P10–P90 band</strong> spans an empirically calibrated
          <strong> ~80% confidence interval</strong> (expect 8 out of 10 outcomes within <span className="font-mono text-cyan-300">{tmaxIv.p10}–{tmaxIv.p90}°C</span> and{' '}
          <span className="font-mono text-blue-300">{rainIv.p10}–{rainIv.p90} mm</span> tomorrow).{' '}
          {h1Exceed.plain_language_summary || ''}
        </p>
      </div>

      {showMethod && exMethod && (
        <div className="p-3.5 rounded-2xl bg-indigo-950/30 border border-indigo-500/30 text-[11px] text-indigo-200 space-y-1 font-mono">
          <div><strong>Derivation:</strong> {exMethod.method}</div>
          <div><strong>Upper Tail (&gt; P90):</strong> {exMethod.upper_tail_equation}</div>
          <div className="font-sans text-slate-300">{exMethod.note}</div>
        </div>
      )}

      {/* Horizon Threshold Exceedance Grid */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
        {horizons.map((h) => {
          const ex = h.rainfall_exceedance_probs || {};
          return (
            <div key={h.horizon_days} className="p-3.5 rounded-2xl bg-slate-950/75 border border-slate-800 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-white">+{h.horizon_days}d ({String(h.target_date).slice(5)})</span>
                <span className="font-mono text-blue-300">{h.rainfall_mm?.p10}–{h.rainfall_mm?.p90} mm</span>
              </div>
              <div className="space-y-1.5 text-[11px]">
                <div>
                  <div className="flex justify-between text-slate-300">
                    <span>P(Rain &gt; 15 mm)</span>
                    <span className="font-mono font-bold text-sky-300">{ex.gt_15mm_pct ?? 0}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden mt-0.5">
                    <div className="h-full bg-sky-400" style={{ width: `${Math.min(100, ex.gt_15mm_pct || 0)}%` }} />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between text-slate-300">
                    <span>P(Rain &gt; 35 mm)</span>
                    <span className="font-mono font-bold text-amber-300">{ex.gt_35mm_pct ?? 0}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden mt-0.5">
                    <div className="h-full bg-amber-400" style={{ width: `${Math.min(100, ex.gt_35mm_pct || 0)}%` }} />
                  </div>
                </div>
                <div>
                  <div className="flex justify-between text-slate-300">
                    <span>P(Rain &gt; 64.5 mm)</span>
                    <span className="font-mono font-bold text-rose-300">{ex.gt_64_5mm_pct ?? 0}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden mt-0.5">
                    <div className="h-full bg-rose-500" style={{ width: `${Math.min(100, ex.gt_64_5mm_pct || 0)}%` }} />
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Verification Breakdown: Light vs Moderate vs Heavy Rain & Brier Scores */}
      {regimeRows.length > 0 && (
        <div className="space-y-2.5 pt-2 border-t border-slate-800">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-bold text-slate-200 flex items-center gap-1.5">
              <CloudRain className="w-4 h-4 text-sky-400" />
              <span>Historical Calibration Reliability by Rainfall Regime (Locked Test n=104,544)</span>
            </span>
            <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
              <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 flex items-center gap-1">
                <Gauge className="w-3 h-3" /> Brier (&gt;15mm): {brier.brier_gt_15mm}
              </span>
              <span className="px-2 py-0.5 rounded bg-slate-800 text-amber-300">Brier (&gt;35mm): {brier.brier_gt_35mm}</span>
              <span className="px-2 py-0.5 rounded bg-slate-800 text-emerald-300">
                Live DB Verified: {rainRegimesData?.live_verified_count ?? 0} ({rainRegimesData?.live_pending_count ?? 0} awaiting window)
              </span>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-1.5 pr-3">Regime</th>
                  <th className="py-1.5 pr-2">Samples (n)</th>
                  <th className="py-1.5 pr-2">Rain MAE</th>
                  <th className="py-1.5 pr-2">Global CQR PICP</th>
                  <th className="py-1.5 pr-2">Mean Width</th>
                  <th className="py-1.5">Wet-Stratum CQR PICP*</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {regimeRows.map((row) => (
                  <tr key={row.key}>
                    <td className="py-1.5 pr-3 font-sans font-medium text-slate-200">{row.label}</td>
                    <td className="py-1.5 pr-2">{row.std.n_samples.toLocaleString()} ({row.std.pct_of_samples}%)</td>
                    <td className="py-1.5 pr-2 text-cyan-300">{row.std.mae_mm} mm</td>
                    <td className={`py-1.5 pr-2 font-bold ${row.std.picp_80_pct >= 75 ? 'text-emerald-300' : 'text-amber-300'}`}>
                      {row.std.picp_80_pct}%
                    </td>
                    <td className="py-1.5 pr-2">{row.std.mpiw_mm} mm</td>
                    <td className="py-1.5 text-slate-400">{row.cond?.picp_80_pct ?? '--'}% ({row.cond?.mpiw_mm ?? '--'} mm)</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-slate-400">
            *Empirical ablation note: Global additive CQR achieves <strong>85.02%</strong> overall rain coverage and strong Light/Moderate reliability (88.5%),
            but drops to <strong>56.11%</strong> on Heavy Rain (&ge;15 mm) because extreme downpours lie in the skewed upper tail. Fitting negative calibration residuals on
            JJAS wet strata reduces Heavy Rain coverage further (39.92%), so global additive CQR is retained transparently with explicit tail uncertainty disclosed.
          </p>
        </div>
      )}
    </div>
  );
};
