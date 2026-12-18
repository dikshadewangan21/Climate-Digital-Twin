import React, { useEffect, useState } from 'react';
import {
  History,
  Flame,
  CloudRain,
  SunMedium,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  XCircle,
} from 'lucide-react';
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { getReplayEvents, getReplayEventDetail } from '../../services/api';
import { FreshnessMetadataBar } from '../Common/DataFreshnessBadge';

const CATEGORY_META = {
  heatwave: { label: 'Heatwave', Icon: Flame, cls: 'bg-rose-500/15 text-rose-300 border-rose-500/40' },
  heavy_rain: { label: 'Heavy Rain', Icon: CloudRain, cls: 'bg-sky-500/15 text-sky-300 border-sky-500/40' },
  dry_spell: { label: 'Dry Spell', Icon: SunMedium, cls: 'bg-amber-500/15 text-amber-300 border-amber-500/40' },
};

export const HistoricalEventReplay = () => {
  const [events, setEvents] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [dayIdx, setDayIdx] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getReplayEvents().then((res) => {
      if (res.success && Array.isArray(res.data?.events) && res.data.events.length > 0) {
        setEvents(res.data.events);
        setSelectedId(res.data.events[0].event_id);
      } else {
        setLoading(false);
      }
    });
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    setLoading(true);
    getReplayEventDetail(selectedId).then((res) => {
      if (!cancelled) {
        if (res.success) {
          setDetail(res.data);
          const peakIdx = (res.data?.daily_replay || []).findIndex((r) => r.is_peak_day);
          setDayIdx(peakIdx >= 0 ? peakIdx : 0);
        }
        setLoading(false);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const daily = detail?.daily_replay || [];
  const activeDay = daily[dayIdx] || daily[0];
  const metrics = detail?.episode_metrics || {};

  return (
    <div className="p-5 sm:p-6 rounded-2xl bg-slate-900/90 border border-slate-800 shadow-lg space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-[10px] font-bold uppercase tracking-wider">
            <History className="w-3.5 h-3.5" />
            <span>Historical Extreme Event Replay (Test Split 2024–2026)</span>
          </div>
          <h2 className="text-lg sm:text-xl font-extrabold text-white tracking-tight">
            Out-of-Sample Causal Replay: Observed vs. ST-GNN+LSTM P10–P50–P90
          </h2>
          <p className="text-xs text-slate-400">
            Select a detected Chhattisgarh extreme heatwave, heavy-rain, or dry-spell episode to step through daily causal +1d forecasts without lookahead leakage.
          </p>
        </div>

        <select
          value={selectedId || ''}
          onChange={(e) => setSelectedId(e.target.value)}
          className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-xs font-semibold text-white max-w-sm"
        >
          {events.map((ev) => (
            <option key={ev.event_id} value={ev.event_id}>
              [{CATEGORY_META[ev.category]?.label || ev.category}] {ev.title}
            </option>
          ))}
        </select>
      </div>

      {/* Category Quick Pills */}
      <div className="flex flex-wrap gap-2">
        {events.map((ev) => {
          const meta = CATEGORY_META[ev.category] || CATEGORY_META.heatwave;
          const Icon = meta.Icon;
          const active = ev.event_id === selectedId;
          return (
            <button
              key={ev.event_id}
              type="button"
              onClick={() => setSelectedId(ev.event_id)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl text-[11px] font-semibold border cursor-pointer transition-all ${
                active ? meta.cls + ' ring-1 ring-white/30' : 'bg-slate-950/60 text-slate-400 border-slate-800 hover:text-white'
              }`}
            >
              <Icon className="w-3 h-3" />
              <span>{ev.district_name} ({ev.peak_date.slice(0, 7)})</span>
            </button>
          );
        })}
      </div>

      {loading && <div className="text-xs text-slate-400">Running causal ST-GNN+LSTM + CQR replay trace...</div>}

      {!loading && detail && (
        <>
          {/* Episode KPI Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-2xl bg-slate-950/80 border border-slate-800">
              <div className="text-slate-400">Tmax Replay MAE</div>
              <div className="text-xl font-black font-mono text-cyan-300">{metrics.tmax_mae_c ?? '--'} °C</div>
            </div>
            <div className="p-3 rounded-2xl bg-slate-950/80 border border-slate-800">
              <div className="text-slate-400">Tmax P10–P90 Coverage</div>
              <div className="text-xl font-black font-mono text-emerald-300">{metrics.tmax_p10_p90_coverage_pct ?? '--'}%</div>
            </div>
            <div className="p-3 rounded-2xl bg-slate-950/80 border border-slate-800">
              <div className="text-slate-400">Rainfall Replay MAE</div>
              <div className="text-xl font-black font-mono text-sky-300">{metrics.rain_mae_mm ?? '--'} mm</div>
            </div>
            <div className="p-3 rounded-2xl bg-slate-950/80 border border-slate-800">
              <div className="text-slate-400">Rain P10–P90 Coverage</div>
              <div className="text-xl font-black font-mono text-indigo-300">{metrics.rain_p10_p90_coverage_pct ?? '--'}%</div>
            </div>
          </div>

          {/* Day-by-Day Stepper */}
          {activeDay && (
            <div className="p-4 rounded-2xl bg-slate-950/90 border border-slate-800 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={dayIdx <= 0}
                    onClick={() => setDayIdx((i) => Math.max(0, i - 1))}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-white cursor-pointer"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="font-mono text-sm font-bold text-white">
                    {activeDay.date} {activeDay.is_peak_day ? '★ PEAK DAY' : ''}
                  </span>
                  <button
                    type="button"
                    disabled={dayIdx >= daily.length - 1}
                    onClick={() => setDayIdx((i) => Math.min(daily.length - 1, i + 1))}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-white cursor-pointer"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                  <span className="text-[11px] font-mono text-slate-400">
                    Day {dayIdx + 1} / {daily.length}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {(activeDay.risk_flags?.length ? activeDay.risk_flags : ['Baseline Regime']).map((fl) => (
                    <span key={fl} className="px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/40 text-amber-200 text-[10px] font-semibold">
                      {fl}
                    </span>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
                  <div className="text-slate-400">Temperature (Tmax)</div>
                  <div className="font-mono text-white">
                    Observed: <strong className="text-amber-300">{activeDay.obs_tmax_c}°C</strong> vs P50: <strong className="text-cyan-300">{activeDay.pred_tmax_p50}°C</strong>
                  </div>
                  <div className="text-[11px] font-mono text-slate-400 flex items-center gap-1">
                    Interval [{activeDay.pred_tmax_p10}, {activeDay.pred_tmax_p90}°C]
                    {activeDay.tmax_covered_p10_p90
                      ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      : <XCircle className="w-3.5 h-3.5 text-rose-400" />}
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
                  <div className="text-slate-400">Rainfall Accumulation</div>
                  <div className="font-mono text-white">
                    Observed: <strong className="text-sky-300">{activeDay.obs_rain_mm}mm</strong> vs P50: <strong className="text-indigo-300">{activeDay.pred_rain_p50}mm</strong>
                  </div>
                  <div className="text-[11px] font-mono text-slate-400 flex items-center gap-1">
                    Interval [{activeDay.pred_rain_p10}, {activeDay.pred_rain_p90}mm]
                    {activeDay.rain_covered_p10_p90
                      ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      : <XCircle className="w-3.5 h-3.5 text-rose-400" />}
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
                  <div className="text-slate-400">Hydrological &amp; Compound Context</div>
                  <div className="font-mono text-white">
                    SPI-30: <strong>{activeDay.spi_30}</strong> • Compound: <strong className="text-rose-300">{activeDay.compound_risk_score}/100</strong>
                  </div>
                  <div className="text-[11px] font-mono text-slate-400">
                    Topsoil (0–7cm): {activeDay.obs_soil_moisture} m³/m³
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Dual Replay Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
              <div className="text-xs font-bold uppercase text-slate-300">Observed Tmax vs. CQR P10–P50–P90 Envelope (°C)</div>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={daily}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis domain={['auto', 'auto']} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Area type="monotone" dataKey="pred_tmax_p90" name="P90 Upper" stroke="#6366f1" fill="#6366f1" fillOpacity={0.14} />
                    <Line type="monotone" dataKey="pred_tmax_p10" name="P10 Lower" stroke="#818cf8" strokeDasharray="3 3" dot={false} />
                    <Line type="monotone" dataKey="pred_tmax_p50" name="Pred P50" stroke="#22d3ee" strokeWidth={2} />
                    <Line type="monotone" dataKey="obs_tmax_c" name="Observed Tmax" stroke="#f59e0b" strokeWidth={2.2} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
              <div className="text-xs font-bold uppercase text-slate-300">Observed Rain vs. Predicted P50 &amp; P90 Bound (mm)</div>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={daily}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                    <Bar dataKey="obs_rain_mm" name="Observed Rain" fill="#0ea5e9" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="pred_rain_p50" name="Pred P50" fill="#a855f7" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="pred_rain_p90" name="Pred P90" fill="#6366f1" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <FreshnessMetadataBar freshness={detail} compact />
        </>
      )}
    </div>
  );
};

export default HistoricalEventReplay;
