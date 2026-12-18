import React, { useState, useEffect, useCallback } from 'react';
import {
  Flame,
  Droplets,
  AlertTriangle,
  ShieldAlert,
  RefreshCw,
  CheckCircle2,
  Info,
} from 'lucide-react';
import { getExtremeRiskEvents } from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';
import { DynamicVulnerabilityMatrix } from '../components/Risk/DynamicVulnerabilityMatrix';

export const ClimateRiskPage = () => {
  const [riskData, setRiskData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [showTechnical, setShowTechnical] = useState(false);

  const loadRisk = useCallback(async () => {
    setLoading(true);
    setError(null);
    const res = await getExtremeRiskEvents();
    if (res.success) setRiskData(res.data);
    else setError(res.error);
    setLoading(false);
  }, []);

  useEffect(() => {
    loadRisk();
  }, [loadRisk]);

  if (loading) return <LoadingState message="Checking heatwave, drought, and flood risk across 33 districts..." />;
  if (error) return <ErrorState message={error} onRetry={loadRisk} />;

  const districts = riskData?.district_risks || [];
  const verification = riskData?.historical_verification || [];

  const hwCount = districts.filter((d) => d.imd_heatwave_active).length;
  const metDroughtCount = districts.filter((d) => d.met_drought_active).length;
  const agDroughtCount = districts.filter((d) => d.ag_drought_active).length;
  const highCompoundCount = districts.filter((d) => d.compound_risk_score >= 45).length;

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      {/* Header */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-rose-950/60 via-slate-900 to-amber-950/50 border border-rose-500/30 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs font-semibold">
            <ShieldAlert className="w-3.5 h-3.5" />
            <span>DISTRICT CLIMATE RISK &amp; ALERTS</span>
          </div>
          <h1 className="text-2xl font-black text-white font-heading">
            Heatwave, Drought &amp; Flood Risk Assessment
          </h1>
          <p className="text-xs text-slate-300 max-w-3xl">
            See which Chhattisgarh districts face combined heat, dry soil, or heavy rainfall stress, and adjust risk priorities below.
          </p>
        </div>
        <button
          onClick={loadRisk}
          className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-bold flex items-center gap-2 cursor-pointer"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh</span>
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <FreshnessMetadataBar
          freshness={riskData?.historical_benchmark_snapshot || {
            source: 'Fused Historical Reference Archive',
            data_type: 'historical_reanalysis',
            observed_at: riskData?.data_freshness?.historical_snapshot_date || '2026-09-13',
            is_live: false,
          }}
          status="HISTORICAL"
          limitation="Reference snapshot below is from the historical archive end date (2026-09-13), shown for seasonal comparison."
          compact
        />
        <FreshnessMetadataBar
          freshness={riskData?.current_estimated_risk || {
            source: 'Live Weather + Soil Moisture Screening',
            data_type: 'periodic_data',
            observed_at: riskData?.data_freshness?.live_risk_observed_at,
            is_live: false,
          }}
          status="PERIODIC DATA"
          limitation={`Current weather risk screening across ${riskData?.current_estimated_risk?.live_districts ?? 0}/33 districts (highest today: ${riskData?.current_estimated_risk?.district_risks?.[0]?.district_name || '--'} — score ${riskData?.current_estimated_risk?.district_risks?.[0]?.estimated_compound_risk_score ?? '--'}/100).`}
          compact
        />
      </div>

      {/* KPI Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-rose-500/30">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Heatwave Active</span>
            <Flame className="w-4 h-4 text-rose-400" />
          </div>
          <div className="text-2xl font-black text-rose-400 mt-1">{hwCount} / {districts.length}</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-amber-500/30">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>30-Day Drought Condition</span>
            <Droplets className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-black text-amber-400 mt-1">{metDroughtCount} / {districts.length}</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-orange-500/30">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Crop &amp; Soil Dryness</span>
            <AlertTriangle className="w-4 h-4 text-orange-400" />
          </div>
          <div className="text-2xl font-black text-orange-400 mt-1">{agDroughtCount} / {districts.length}</div>
        </div>
        <div className="p-4 rounded-2xl bg-slate-900/80 border border-cyan-500/30">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>High Combined Risk</span>
            <Info className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-2xl font-black text-cyan-300 mt-1">{highCompoundCount} / {districts.length}</div>
        </div>
      </div>

      {/* District Risk Matrix */}
      <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
        <h2 className="text-sm font-bold text-white uppercase tracking-wider">
          33-District Weather Threat &amp; Drought Snapshot
        </h2>
        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-left text-xs">
            <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 pr-3">District</th>
                <th className="py-2 pr-3">Max Temp</th>
                <th className="py-2 pr-3">Above/Below Normal</th>
                <th className="py-2 pr-3">Tomorrow Heatwave Chance</th>
                <th className="py-2 pr-3">Drought Level</th>
                <th className="py-2 pr-3">Soil Dryness</th>
                <th className="py-2 pr-3">Crop Stress</th>
                <th className="py-2 pr-3">Risk Score</th>
                <th className="py-2 pr-3">Level</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {districts.map((d) => (
                <tr key={d.district_id} className="hover:bg-slate-800/40">
                  <td className="py-2 pr-3 font-semibold text-slate-200">{d.district_name}</td>
                  <td className="py-2 pr-3 font-mono text-white">{d.tmax_c}°C</td>
                  <td className="py-2 pr-3 font-mono text-amber-300">{d.tmax_anomaly_c >= 0 ? `+${d.tmax_anomaly_c}` : d.tmax_anomaly_c}°C</td>
                  <td className="py-2 pr-3 font-mono text-rose-300">{Math.round(d.heatwave_probability_24h * 100)}%</td>
                  <td className="py-2 pr-3 font-mono text-cyan-300">{d.spi_30}</td>
                  <td className="py-2 pr-3 font-mono text-slate-300">{d.soil_moisture_z}</td>
                  <td className="py-2 pr-3">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${d.ag_drought_active ? 'bg-orange-950 text-orange-300 border border-orange-500/30' : 'bg-slate-800 text-slate-400'}`}>
                      {d.ag_drought_active ? 'Stressed' : 'Normal'}
                    </span>
                  </td>
                  <td className="py-2 pr-3 font-mono font-bold text-white">{d.compound_risk_score} / 100</td>
                  <td className="py-2 pr-3">
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      d.compound_risk_tier === 'Severe' ? 'bg-rose-950 text-rose-300' :
                      d.compound_risk_tier === 'High' ? 'bg-amber-950 text-amber-300' :
                      d.compound_risk_tier === 'Moderate' ? 'bg-cyan-950 text-cyan-300' :
                      'bg-emerald-950 text-emerald-300'
                    }`}>
                      {d.compound_risk_tier}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <DynamicVulnerabilityMatrix />

      {/* Collapsible Technical Accuracy Metrics (Experiment 5) */}
      <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <h2 className="text-sm font-bold text-white uppercase tracking-wider">
              Technical Model Accuracy Metrics (Extreme Event Detection)
            </h2>
          </div>
          <button
            type="button"
            onClick={() => setShowTechnical((v) => !v)}
            className="px-3 py-1.5 rounded-xl bg-slate-950 hover:bg-slate-800 border border-slate-700 text-xs font-semibold text-cyan-300 cursor-pointer"
          >
            {showTechnical ? 'Hide Technical Metrics' : 'View Technical Metrics (CSI / POD / FAR)'}
          </button>
        </div>
        {showTechnical && (
          <div className="overflow-x-auto pt-2 border-t border-slate-800">
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Event Type</th>
                  <th className="py-2 pr-3">Horizon</th>
                  <th className="py-2 pr-3">Model</th>
                  <th className="py-2 pr-3">Precision</th>
                  <th className="py-2 pr-3">Recall (POD)</th>
                  <th className="py-2 pr-3">F1-Score</th>
                  <th className="py-2 pr-3">CSI</th>
                  <th className="py-2 pr-3">FAR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {verification.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-800/40">
                    <td className="py-2 pr-3 font-sans font-semibold text-slate-200">{row.event_type.replace(/_/g, ' ')}</td>
                    <td className="py-2 pr-3 text-cyan-300">{row.horizon_days}d</td>
                    <td className="py-2 pr-3 font-sans text-slate-300">{row.model}</td>
                    <td className="py-2 pr-3">{row.precision}</td>
                    <td className="py-2 pr-3">{row.pod}</td>
                    <td className="py-2 pr-3 font-bold text-emerald-300">{row.f1_score}</td>
                    <td className="py-2 pr-3 font-bold text-cyan-300">{row.csi}</td>
                    <td className="py-2 pr-3 text-rose-300">{row.far}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default ClimateRiskPage;
