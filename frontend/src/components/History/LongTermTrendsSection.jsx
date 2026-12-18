import React, { useEffect, useState } from 'react';
import {
  TrendingUp,
  TrendingDown,
  Minus,
  AlertCircle,
  Droplets,
  Flame,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  ReferenceLine,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { getDistrictClimateTrends } from '../../services/api';
import { FreshnessMetadataBar } from '../Common/DataFreshnessBadge';

function trendBadge(dir, sig) {
  if (dir === 'increasing' && sig) {
    return {
      cls: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
      Icon: TrendingUp,
      text: 'Rising Trend',
    };
  }
  if (dir === 'decreasing' && sig) {
    return {
      cls: 'bg-sky-500/15 text-sky-300 border-sky-500/40',
      Icon: TrendingDown,
      text: 'Falling Trend',
    };
  }
  return {
    cls: 'bg-slate-800/80 text-slate-300 border-slate-700',
    Icon: Minus,
    text: 'Stable (No Clear Shift)',
  };
}

export const LongTermTrendsSection = ({ district }) => {
  const districtId = district?.id || 'raipur';
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showTechnical, setShowTechnical] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getDistrictClimateTrends(districtId).then((res) => {
      if (!cancelled) {
        if (res.success) setData(res.data);
        setLoading(false);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [districtId]);

  if (loading && !data) {
    return (
      <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 text-xs text-slate-400">
        Loading 10-year temperature, drought, and heavy rainfall trends...
      </div>
    );
  }

  if (!data) return null;

  const ann = data.annual_trends || {};
  const etc = data.etccdi_summary || {};
  const tmaxMeta = trendBadge(ann.tmax_mean?.trend_direction, ann.tmax_mean?.significant_0_05);
  const rainMeta = trendBadge(ann.rainfall_total?.trend_direction, ann.rainfall_total?.significant_0_05);
  const cddMeta = trendBadge(ann.cdd?.trend_direction, ann.cdd?.significant_0_05);

  const TmaxIcon = tmaxMeta.Icon;
  const RainIcon = rainMeta.Icon;
  const CddIcon = cddMeta.Icon;

  return (
    <section className="p-5 sm:p-6 rounded-2xl bg-slate-900/90 border border-slate-800 shadow-lg space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-slate-800/80">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-[10px] font-bold uppercase tracking-wider">
            <TrendingUp className="w-3.5 h-3.5" />
            <span>10-Year Weather Trends &amp; Extremes · {data.district_name}</span>
          </div>
          <h2 className="text-lg sm:text-xl font-extrabold text-white tracking-tight">
            10-Year Temperature, Drought &amp; Heavy Rain History
          </h2>
          <p className="text-xs text-slate-400">
            Covers full years {(data.complete_calendar_years || []).join(', ')} ({data.archive_span?.start_date} to {data.archive_span?.end_date}). Shows whether heat, dry spells, and heavy rain are rising or staying steady.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowTechnical((v) => !v)}
          className="px-3 py-1.5 rounded-xl bg-slate-950 hover:bg-slate-800 border border-slate-700 text-xs font-semibold text-cyan-300 cursor-pointer"
        >
          {showTechnical ? 'Hide Technical Stats' : 'View Technical Trend Stats (Mann–Kendall τ)'}
        </button>
      </div>

      {/* Explicit Baseline Disclosure Banner */}
      <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 border-l-4 border-l-amber-400 text-amber-100 text-xs">
        <AlertCircle className="w-4 h-4 text-amber-400 shrink-0" />
        <span>
          <strong className="text-amber-300">Baseline Note:</strong> {data.baseline_note}
        </span>
      </div>

      {/* Trend & Extremes Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3.5">
        <div className="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
          <div className="text-xs text-slate-400 font-semibold">10-Year Temperature Change</div>
          <div className="text-2xl font-black font-mono text-rose-300">
            {ann.tmax_mean?.sens_slope_per_decade >= 0 ? '+' : ''}
            {ann.tmax_mean?.sens_slope_per_decade ?? 0} <span className="text-xs font-normal text-slate-400">°C / decade</span>
          </div>
          {showTechnical && (
            <div className="text-[11px] font-mono text-slate-400">
              Mann–Kendall τ = {ann.tmax_mean?.tau ?? 0} • p = {ann.tmax_mean?.p_value ?? 1}
            </div>
          )}
          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold ${tmaxMeta.cls}`}>
            <TmaxIcon className="w-3 h-3" />
            {tmaxMeta.text}
          </span>
        </div>

        <div className="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
          <div className="text-xs text-slate-400 font-semibold">10-Year Rainfall Change</div>
          <div className="text-2xl font-black font-mono text-cyan-300">
            {ann.rainfall_total?.sens_slope_per_decade >= 0 ? '+' : ''}
            {ann.rainfall_total?.sens_slope_per_decade ?? 0} <span className="text-xs font-normal text-slate-400">mm / decade</span>
          </div>
          {showTechnical && (
            <div className="text-[11px] font-mono text-slate-400">
              Mann–Kendall τ = {ann.rainfall_total?.tau ?? 0} • p = {ann.rainfall_total?.p_value ?? 1}
            </div>
          )}
          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold ${rainMeta.cls}`}>
            <RainIcon className="w-3 h-3" />
            {rainMeta.text}
          </span>
        </div>

        <div className="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
          <div className="text-xs text-slate-400 font-semibold flex items-center gap-1.5">
            <Flame className="w-3.5 h-3.5 text-amber-400" />
            Longest Dry Spell (Avg/yr)
          </div>
          <div className="text-2xl font-black font-mono text-amber-300">
            {etc.mean_cdd_days ?? 0} <span className="text-xs font-normal text-slate-400">days/yr</span>
          </div>
          <div className="text-[11px] font-mono text-slate-400">
            Longest Recorded: {etc.max_cdd_days ?? 0}d • Wet Spell Avg: {etc.mean_cwd_days ?? 0}d
          </div>
          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[10px] font-bold ${cddMeta.cls}`}>
            <CddIcon className="w-3 h-3" />
            {cddMeta.text}
          </span>
        </div>

        <div className="p-4 rounded-2xl bg-slate-950/80 border border-slate-800 space-y-2">
          <div className="text-xs text-slate-400 font-semibold flex items-center gap-1.5">
            <Droplets className="w-3.5 h-3.5 text-sky-400" />
            Heavy Rain Days
          </div>
          <div className="text-2xl font-black font-mono text-sky-300">
            {etc.mean_r20mm_days ?? 0} <span className="text-xs font-normal text-slate-400">days/yr (&ge;20mm)</span>
          </div>
          <div className="text-[11px] font-mono text-slate-400">
            Very Heavy (&ge;64.5mm): {etc.mean_r64_5mm_days ?? 0} days/yr
          </div>
          <div className="text-[10px] font-mono text-rose-300">
            Dry Drought Months: {etc.moderate_drought_months_spi30_le_m1 ?? 0}/{etc.total_months_evaluated ?? 0}
          </div>
        </div>
      </div>

      {/* Charts: Annual Dry/Wet Spells & Heavy Rain Days + Monthly Drought Level */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            Annual Longest Dry Spell, Wet Spell &amp; Heavy Rain Days (2017–2025)
          </h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.annual_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="year" stroke="#64748b" tick={{ fontSize: 10 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="cdd_days" name="Longest Dry Spell (Days)" fill="#f59e0b" radius={[3, 3, 0, 0]} />
                <Bar dataKey="cwd_days" name="Longest Wet Spell (Days)" fill="#10b981" radius={[3, 3, 0, 0]} />
                <Bar dataKey="r20mm_days" name="Heavy Rain Days (>=20mm)" fill="#38bdf8" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            Monthly Drought Level (1-Month &amp; 3-Month Index — Below -1 = Dry)
          </h3>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_spi_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="month" stroke="#64748b" tick={{ fontSize: 9 }} />
                <YAxis domain={[-2.5, 2.5]} stroke="#64748b" tick={{ fontSize: 10 }} />
                <ReferenceLine y={0} stroke="#475569" />
                <ReferenceLine y={-1.0} stroke="#f59e0b" strokeDasharray="3 3" />
                <ReferenceLine y={-1.5} stroke="#ef4444" strokeDasharray="3 3" />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="spi_30" name="1-Month Drought Level" stroke="#38bdf8" strokeWidth={1.8} dot={false} />
                <Line type="monotone" dataKey="spi_90" name="3-Month Drought Level" stroke="#a855f7" strokeWidth={1.8} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Seasonal Mann-Kendall Summary Row */}
      {data.seasonal_trends && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {['DJF', 'MAM', 'JJAS', 'ON'].map((s) => {
            const st = data.seasonal_trends[s];
            if (!st) return null;
            return (
              <div key={s} className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 text-xs space-y-1">
                <div className="font-bold text-emerald-300">{s} Season Mean</div>
                <div className="font-mono text-slate-200">
                  Tmax {st.mean_tmax_c}°C ({st.tmax_mean?.sens_slope_per_decade >= 0 ? '+' : ''}{st.tmax_mean?.sens_slope_per_decade}°C/dec)
                </div>
                <div className="font-mono text-slate-400">
                  Rain {st.mean_rain_mm}mm (τ={st.rainfall_total?.tau})
                </div>
              </div>
            );
          })}
        </div>
      )}

      <FreshnessMetadataBar freshness={data} compact />
    </section>
  );
};

export default LongTermTrendsSection;
