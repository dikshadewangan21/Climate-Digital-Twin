import React, { useCallback, useEffect, useState } from 'react';
import {
  Truck,
  CloudRain,
  Flame,
  EyeOff,
  Clock,
  RefreshCw,
  MapPin,
  ShieldCheck,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import { getLogisticsCorridors } from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';

const TIER_STYLES = {
  Low: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
  Moderate: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
  High: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
};

export const MobilityLogisticsPage = () => {
  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadCorridors = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await getLogisticsCorridors();
    if (res.success) {
      setData(res.data);
      setSelectedId((prev) => prev || res.data?.corridors?.[0]?.corridor_id || 'raipur-bilaspur-korba');
    } else {
      setError(res.error);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    loadCorridors();
  }, [loadCorridors]);

  if (loading) return <LoadingState message="Evaluating Chhattisgarh transit & freight corridors..." />;
  if (error) return <ErrorState message={error} onRetry={loadCorridors} />;

  const corridors = data?.corridors || [];
  const activeCorridor = corridors.find((c) => c.corridor_id === selectedId) || corridors[0];

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      {/* Header */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-slate-900 via-cyan-950/40 to-amber-950/30 border border-cyan-500/30 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-semibold">
            <Truck className="w-3.5 h-3.5" />
            <span>CHHATTISGARH MOBILITY & FREIGHT LOGISTICS LAYER</span>
          </div>
          <h1 className="text-2xl font-black text-white font-heading">
            Transit Corridor Climate Disruption & Safe Travel Windows
          </h1>
          <p className="text-xs text-slate-300 max-w-3xl">
            Live & 24-hour corridor screening across major industrial and intercity highway trunks for heavy rain, extreme heat stress, and meteorological low-visibility smog/fog proxies.
          </p>
        </div>
        <button
          type="button"
          onClick={loadCorridors}
          className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-bold flex items-center gap-2 cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Corridors
        </button>
      </div>

      <FreshnessMetadataBar
        freshness={data}
        limitation={data?.visibility_proxy_note}
        compact
      />

      {/* Corridor Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {corridors.map((c) => {
          const isSelected = c.corridor_id === activeCorridor?.corridor_id;
          const badgeCls = TIER_STYLES[c.risk_tier] || TIER_STYLES.Low;
          const peaks = c.component_peaks || {};
          return (
            <div
              key={c.corridor_id}
              onClick={() => setSelectedId(c.corridor_id)}
              className={`p-5 rounded-3xl border transition-all cursor-pointer space-y-4 ${
                isSelected
                  ? 'bg-slate-900/95 border-cyan-400/70 shadow-xl shadow-cyan-950/20'
                  : 'bg-slate-900/75 border-slate-800 hover:border-slate-700'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-extrabold text-white">{c.name}</h2>
                  <div className="text-xs text-slate-400">{c.highway} • {c.distance_km} km</div>
                </div>
                <span className={`px-3 py-1 rounded-full border text-xs font-bold uppercase ${badgeCls}`}>
                  {c.risk_tier} Risk ({c.peak_24h_risk_score}/100)
                </span>
              </div>

              <div className="text-[11px] text-slate-300">{c.freight_profile}</div>

              {/* Hazard Breakdown Mini Cards */}
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded-xl bg-slate-950/80 border border-slate-800">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <CloudRain className="w-3 h-3 text-sky-400" />
                    Heavy Rain
                  </div>
                  <div className="font-mono font-bold text-sky-300 mt-0.5">{peaks.heavy_rain_risk ?? 0}/100</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-950/80 border border-slate-800">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <Flame className="w-3 h-3 text-rose-400" />
                    Extreme Heat
                  </div>
                  <div className="font-mono font-bold text-rose-300 mt-0.5">{peaks.extreme_heat_risk ?? 0}/100</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-950/80 border border-slate-800">
                  <div className="flex items-center gap-1 text-[10px] text-slate-400">
                    <EyeOff className="w-3 h-3 text-amber-400" />
                    Smog/Fog Proxy
                  </div>
                  <div className="font-mono font-bold text-amber-300 mt-0.5">{peaks.low_visibility_smog_proxy ?? 0}/100</div>
                </div>
              </div>

              {/* Safe Travel Windows Alert */}
              <div className="p-3 rounded-2xl bg-emerald-950/30 border border-emerald-500/30 space-y-1.5">
                <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-300">
                  <Clock className="w-3.5 h-3.5" />
                  <span>Recommended Safe Travel Windows (Next 24h IST)</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {(c.safe_travel_windows || []).map((w, idx) => (
                    <span
                      key={idx}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950/80 border border-emerald-500/30 text-[11px] font-mono text-emerald-200"
                    >
                      <ShieldCheck className="w-3 h-3 text-emerald-400" />
                      {w.start_ist}–{w.end_ist} IST ({w.duration_hours}h • Risk {w.mean_risk})
                    </span>
                  ))}
                </div>
              </div>

              <div className="text-[11px] text-slate-400 flex items-center justify-between gap-2">
                <span>{c.advisory_summary}</span>
                {c.bottleneck_district && (
                  <span className="font-mono text-cyan-300 shrink-0">
                    Bottleneck: {c.bottleneck_district.district_name}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Selected Corridor 24h Timeline + Waypoint Telemetry */}
      {activeCorridor && (
        <div className="p-6 rounded-3xl bg-slate-900/90 border border-slate-800 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-extrabold text-white">
                24-Hour Corridor Disruption Trajectory — {activeCorridor.name}
              </h3>
              <p className="text-xs text-slate-400">
                Hourly worst-waypoint envelope across {activeCorridor.waypoints?.length || 0} corridor districts
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              {(activeCorridor.waypoints || []).map((wp) => (
                <span
                  key={wp.district_id}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-[11px] text-slate-200"
                >
                  <MapPin className="w-3 h-3 text-cyan-400" />
                  <strong>{wp.district_name}:</strong>
                  <span className="font-mono text-cyan-300">{wp.temp_c}°C</span>
                  <span className="font-mono text-sky-300">{wp.precip_mm}mm</span>
                </span>
              ))}
            </div>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={activeCorridor.hourly_timeline || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="time_label" stroke="#64748b" tick={{ fontSize: 10 }} />
                <YAxis domain={[0, 100]} stroke="#64748b" tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Area type="monotone" dataKey="risk_score" name="Route Disruption Risk" stroke="#22d3ee" fill="#06b6d4" fillOpacity={0.22} strokeWidth={2} />
                <Area type="monotone" dataKey="rain_risk" name="Heavy Rain Risk" stroke="#38bdf8" fill="#0284c7" fillOpacity={0.12} />
                <Area type="monotone" dataKey="heat_risk" name="Heat Stress Risk" stroke="#f43f5e" fill="#e11d48" fillOpacity={0.1} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};

export default MobilityLogisticsPage;
