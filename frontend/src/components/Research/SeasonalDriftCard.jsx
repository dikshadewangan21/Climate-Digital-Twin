import React, { useEffect, useState } from 'react';
import { Activity, AlertTriangle, CheckCircle2, Sliders } from 'lucide-react';
import { getVerificationDrift } from '../../services/api';
import { FreshnessMetadataBar } from '../Common/DataFreshnessBadge';

export const SeasonalDriftCard = () => {
  const [picpMin, setPicpMin] = useState(70);
  const [maeMax, setMaeMax] = useState(2.5);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const t = setTimeout(async () => {
      const res = await getVerificationDrift({ mae_threshold_c: maeMax, picp_min_pct: picpMin });
      if (!cancelled) {
        if (res.success) setData(res.data);
        setLoading(false);
      }
    }, 150);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [picpMin, maeMax]);

  const seasons = data?.seasons || [];
  const driftAlert = Boolean(data?.drift_detected);

  return (
    <div className={`p-5 sm:p-6 rounded-2xl bg-slate-900/90 border shadow-lg space-y-4 ${driftAlert ? 'border-rose-500/50' : 'border-slate-800'}`}>
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-[10px] font-bold uppercase tracking-wider">
            <Activity className="w-3.5 h-3.5" />
            <span>Seasonal Model Drift &amp; Calibration Stability</span>
          </div>
          <h3 className="text-base sm:text-lg font-extrabold text-white tracking-tight">
            4-Season Error &amp; Coverage Stability (DJF, MAM, JJAS, ON)
          </h3>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <label className="flex items-center gap-1.5 text-slate-300 font-mono">
            <Sliders className="w-3.5 h-3.5 text-slate-400" />
            Max MAE:
            <input
              type="number"
              step="0.2"
              min="1.0"
              max="6.0"
              value={maeMax}
              onChange={(e) => setMaeMax(Number(e.target.value) || 2.5)}
              className="w-16 px-2 py-1 rounded-lg bg-slate-950 border border-slate-700 text-white"
            />
          </label>
          <label className="flex items-center gap-1.5 text-slate-300 font-mono">
            Min PICP%:
            <input
              type="number"
              step="5"
              min="40"
              max="95"
              value={picpMin}
              onChange={(e) => setPicpMin(Number(e.target.value) || 70)}
              className="w-16 px-2 py-1 rounded-lg bg-slate-950 border border-slate-700 text-white"
            />
          </label>
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-bold ${
              driftAlert
                ? 'bg-rose-500/20 border-rose-500/50 text-rose-300'
                : 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
            }`}
          >
            {driftAlert ? <AlertTriangle className="w-3.5 h-3.5" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
            {data?.status || (loading ? 'Checking...' : 'Nominal')}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {seasons.map((s) => (
          <div
            key={s.season_code}
            className={`p-3.5 rounded-2xl border space-y-1.5 text-xs ${
              s.drift_flag ? 'bg-rose-950/30 border-rose-500/40' : 'bg-slate-950/80 border-slate-800'
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="font-bold text-white">{s.season_name}</span>
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold font-mono ${s.drift_flag ? 'bg-rose-500/20 text-rose-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
                {s.drift_flag ? 'DRIFT' : 'STABLE'}
              </span>
            </div>

            {s.realized_count > 0 ? (
              <div className="font-mono text-slate-300 space-y-0.5">
                <div>MAE: <strong>{s.realized_tmax_mae_c}°C</strong> • RMSE: <strong>{s.realized_tmax_rmse_c}°C</strong></div>
                <div>PICP: <strong className="text-cyan-300">{s.realized_picp_pct}%</strong> (n={s.realized_count})</div>
              </div>
            ) : (
              <div className="font-mono text-slate-300 space-y-0.5">
                <div>Test PICP: <strong className="text-cyan-300">{s.locked_test_picp_pct ?? '--'}%</strong> (n={s.locked_test_days ?? '--'}d)</div>
                <div className="text-[11px] text-slate-400">CRPS: {s.locked_test_crps ?? '--'} • MPIW: {s.locked_test_mpiw ?? '--'}</div>
              </div>
            )}

            <div className="text-[10px] text-slate-500 truncate" title={s.monitoring_source}>
              {s.drift_reasons?.length ? s.drift_reasons[0] : s.monitoring_source}
            </div>
          </div>
        ))}
      </div>

      {data && <FreshnessMetadataBar freshness={data} compact />}
    </div>
  );
};

export default SeasonalDriftCard;
