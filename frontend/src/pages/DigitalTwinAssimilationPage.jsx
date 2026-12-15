import React, { useState, useEffect, useCallback } from 'react';
import {
  Activity,
  RefreshCw,
  Clock,
  CheckCircle2,
  Layers,
  TrendingDown,
  MapPin,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  getDigitalTwinState,
  runDigitalTwinAssimilation,
  getAssimilationEvaluation,
} from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';

export const DigitalTwinAssimilationPage = ({ activeDistrict, setActiveDistrict, districts = [] }) => {
  const [twinState, setTwinState] = useState(null);
  const [evalData, setEvalData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [stRes, evRes] = await Promise.all([
      getDigitalTwinState(),
      getAssimilationEvaluation(),
    ]);
    if (stRes.success) setTwinState(stRes.data);
    else setError(stRes.error);
    if (evRes.success) setEvalData(evRes.data);
    setLoading(false);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleAssimilate = async () => {
    setSyncing(true);
    const res = await runDigitalTwinAssimilation();
    if (res.success) setTwinState(res.data);
    setSyncing(false);
  };

  if (loading) return <LoadingState message="Synchronizing 33-district Digital Twin EnKF state..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  const diag = twinState?.diagnostics || {};
  const distRows = twinState?.districts || [];
  const selectedId = activeDistrict?.id || 'raipur';
  const selectedRow = distRows.find((d) => d.district_id === selectedId) || distRows[0];
  const horizonChart = evalData?.horizons || [];
  const distEval = evalData?.districts || [];

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      {/* Header */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-emerald-950/60 via-slate-900 to-cyan-950/60 border border-emerald-500/30 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-semibold">
            <Activity className="w-3.5 h-3.5" />
            <span>LOCALIZED ENSEMBLE KALMAN FILTER (EnKF)</span>
          </div>
          <h1 className="text-2xl font-black text-white font-heading">
            Digital Twin State Assimilation
          </h1>
          <p className="text-xs text-slate-300">
            {twinState?.assimilation_method} • Fuses live observations with ST-GNN+LSTM prior ensemble across 33 districts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="px-3.5 py-2 rounded-xl bg-slate-950/80 border border-slate-800 text-xs flex items-center gap-2">
            <Clock className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-slate-400">Last Sync:</span>
            <span className="font-mono text-emerald-300">
              {twinState?.sync_timestamp_utc ? new Date(twinState.sync_timestamp_utc).toLocaleTimeString() : '--'}
            </span>
          </div>
          <button
            onClick={handleAssimilate}
            disabled={syncing}
            className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs flex items-center gap-2 cursor-pointer disabled:opacity-60"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            <span>{syncing ? 'Assimilating...' : 'Run EnKF Assimilation'}</span>
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800">
          <span className="text-[11px] text-slate-400">Prior Background Temp RMSE</span>
          <div className="text-2xl font-black text-amber-400 mt-1">{diag.background_temp_rmse_c ?? '--'}°C</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-emerald-500/30">
          <span className="text-[11px] text-slate-400">Post-EnKF Analysis Temp RMSE</span>
          <div className="text-2xl font-black text-emerald-400 mt-1">{diag.analysis_temp_rmse_c ?? '--'}°C</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800">
          <span className="text-[11px] text-slate-400">Prior Rain RMSE</span>
          <div className="text-2xl font-black text-slate-200 mt-1">{diag.background_rain_rmse_mm ?? '--'} mm</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-cyan-500/30">
          <span className="text-[11px] text-slate-400">Post-EnKF Rain RMSE</span>
          <div className="text-2xl font-black text-cyan-400 mt-1">{diag.analysis_rain_rmse_mm ?? '--'} mm</div>
        </div>
      </div>

      {/* Selected District Tri-State Card */}
      {selectedRow && (
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <MapPin className="w-4 h-4 text-cyan-400" />
              <span>District Twin State Comparison — {selectedRow.district_name}</span>
            </h2>
            {districts.length > 0 && setActiveDistrict && (
              <select
                value={selectedRow.district_id}
                onChange={(e) => {
                  const found = districts.find((d) => d.id === e.target.value);
                  if (found) setActiveDistrict(found);
                }}
                className="bg-slate-950 border border-slate-700 rounded-xl px-3 py-1.5 text-xs text-cyan-300 font-semibold"
              >
                {districts.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            {[
              { title: '1. Model Predicted (Prior)', data: selectedRow.predicted_state, border: 'border-amber-500/30', color: 'text-amber-300' },
              { title: '2. Live Observation', data: selectedRow.observed_state, border: 'border-cyan-500/30', color: 'text-cyan-300' },
              { title: '3. EnKF Updated State (Analysis)', data: selectedRow.updated_state, border: 'border-emerald-500/40', color: 'text-emerald-300' },
            ].map((col) => (
              <div key={col.title} className={`p-4 rounded-xl bg-slate-950/80 border ${col.border} space-y-2`}>
                <div className={`font-bold ${col.color}`}>{col.title}</div>
                <div className="grid grid-cols-2 gap-y-1.5 text-[11px]">
                  <span className="text-slate-400">Tmax:</span>
                  <span className="text-white font-mono text-right">{col.data?.temperature_2m_max ?? '--'} °C</span>
                  <span className="text-slate-400">Tmean:</span>
                  <span className="text-white font-mono text-right">{col.data?.temperature_2m_mean ?? '--'} °C</span>
                  <span className="text-slate-400">Rainfall:</span>
                  <span className="text-blue-300 font-mono text-right">{col.data?.precipitation_sum ?? '--'} mm</span>
                  <span className="text-slate-400">Humidity:</span>
                  <span className="text-cyan-300 font-mono text-right">{col.data?.relative_humidity_2m_mean ?? '--'} %</span>
                  <span className="text-slate-400">Soil Moisture:</span>
                  <span className="text-emerald-300 font-mono text-right">{col.data?.soil_moisture_0_to_7cm_mean ?? '--'} m³/m³</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Experiment 4 Causal Backtest Assimilation Impact */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <TrendingDown className="w-4 h-4 text-emerald-400" />
            <span>Causal Backtest: Before vs After EnKF (1–7 Day Horizons)</span>
          </h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={horizonChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="horizon_days" tickFormatter={(v) => `${v}d`} stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} unit="°C" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="tmax_mae_before" name="Without Assimilation (Tmax MAE)" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="tmax_mae_after_enkf" name="After EnKF Update (Tmax MAE)" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Layers className="w-4 h-4 text-cyan-400" />
            <span>Top District Improvements Under Causal EnKF</span>
          </h3>
          <div className="max-h-64 overflow-y-auto divide-y divide-slate-800/80 text-xs">
            {[...distEval]
              .sort((a, b) => b.improvement_pct - a.improvement_pct)
              .slice(0, 15)
              .map((row) => (
                <div key={row.district_id} className="py-2 flex items-center justify-between">
                  <span className="font-semibold text-slate-200 capitalize">{row.district_id}</span>
                  <div className="flex items-center gap-4 font-mono">
                    <span className="text-slate-400">{row.tmax_mae_before}°C → {row.tmax_mae_after_enkf}°C</span>
                    <span className={`font-bold ${row.improvement_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                      {row.improvement_pct >= 0 ? `+${row.improvement_pct}%` : `${row.improvement_pct}%`}
                    </span>
                  </div>
                </div>
              ))}
          </div>
        </div>
      </div>

      {/* 33-District State Table */}
      <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
        <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-cyan-400" />
          <span>All 33 Districts — Prior vs Observed vs Updated State</span>
        </h3>
        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-left text-xs">
            <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">District</th>
                <th className="py-2 pr-3">Prior Tmax</th>
                <th className="py-2 pr-3">Obs Tmax</th>
                <th className="py-2 pr-3">EnKF Tmax</th>
                <th className="py-2 pr-3">Correction</th>
                <th className="py-2 pr-3">Updated SM</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {distRows.map((d) => (
                <tr key={d.district_id} className="hover:bg-slate-800/40">
                  <td className="py-2 pr-3 font-semibold text-slate-200">{d.district_name}</td>
                  <td className="py-2 pr-3 font-mono text-amber-300">{d.predicted_state?.temperature_2m_max}°C</td>
                  <td className="py-2 pr-3 font-mono text-cyan-300">{d.observed_state?.temperature_2m_max ?? '--'}°C</td>
                  <td className="py-2 pr-3 font-mono text-emerald-300 font-bold">{d.updated_state?.temperature_2m_max}°C</td>
                  <td className="py-2 pr-3 font-mono text-slate-300">{d.state_correction?.temperature_2m_max >= 0 ? `+${d.state_correction?.temperature_2m_max}` : d.state_correction?.temperature_2m_max}°C</td>
                  <td className="py-2 pr-3 font-mono text-blue-300">{d.updated_state?.soil_moisture_0_to_7cm_mean}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default DigitalTwinAssimilationPage;
