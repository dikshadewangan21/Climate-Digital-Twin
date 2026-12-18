import React, { useEffect, useState } from 'react';
import {
  Factory,
  Sliders,
  Trees,
  Zap,
  AlertTriangle,
  ThermometerSnowflake,
  Wind,
  Activity,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import { getMitigationHubs, simulateMitigation } from '../../services/api';
import { FreshnessMetadataBar } from '../Common/DataFreshnessBadge';

const PRIORITY_IDS = ['korba', 'raigarh', 'durg', 'raipur'];

export const DigitalTwinSandbox = ({ activeDistrict }) => {
  const [hubs, setHubs] = useState([]);
  const [selectedHubId, setSelectedHubId] = useState(
    PRIORITY_IDS.includes(activeDistrict?.id) ? activeDistrict.id : 'korba'
  );
  const [emissionReduction, setEmissionReduction] = useState(25);
  const [greenBeltIncrease, setGreenBeltIncrease] = useState(15);
  const [peakLoadShift, setPeakLoadShift] = useState(true);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [showFormulas, setShowFormulas] = useState(false);

  useEffect(() => {
    getMitigationHubs().then((res) => {
      if (res.success && Array.isArray(res.data?.hubs)) {
        setHubs(res.data.hubs);
      }
    });
  }, []);

  useEffect(() => {
    if (activeDistrict?.id && PRIORITY_IDS.includes(activeDistrict.id)) {
      setSelectedHubId(activeDistrict.id);
    }
  }, [activeDistrict]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    const timer = setTimeout(async () => {
      const res = await simulateMitigation({
        district_id: selectedHubId,
        emission_reduction_pct: emissionReduction,
        green_belt_increase_pct: greenBeltIncrease,
        peak_hour_load_shift: peakLoadShift,
      });
      if (!cancelled) {
        if (res.success) setResult(res.data);
        setLoading(false);
      }
    }, 120);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [selectedHubId, emissionReduction, greenBeltIncrease, peakLoadShift]);

  const activeHubMeta = hubs.find((h) => h.hub_id === selectedHubId);
  const before = result?.before || {};
  const after = result?.after || {};
  const impacts = result?.impacts || {};
  const aqiRange = impacts?.aqi_improvement_pct_range || [0, 0];

  return (
    <section id="industrial-mitigation" className="p-5 sm:p-6 rounded-2xl bg-slate-900/90 border border-slate-800 shadow-lg space-y-5">
      {/* Mandatory Scientific Simulation Callout */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 rounded-xl bg-slate-950/80 border border-slate-800 border-l-4 border-l-purple-400 text-slate-200 text-xs">
        <div className="flex items-center gap-2 font-bold">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
          <span>{result?.disclaimer || 'Scenario Simulation — Not an Official Forecast'}</span>
        </div>
        <span className="text-[11px] font-mono text-purple-300">
          {result?.methodology?.aqi_baseline_origin || 'Live CPCB Telemetry Unavailable — Empirical Activity Proxy Used'}
        </span>
      </div>

      {/* Title Row */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 pb-3 border-b border-slate-800/80">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-purple-500/10 border border-purple-400/30 text-purple-300 text-[10px] font-bold uppercase tracking-wider">
            <Factory className="w-3.5 h-3.5" />
            <span>Industrial &amp; City Mitigation Simulator</span>
          </div>
          <h2 className="text-lg sm:text-xl font-extrabold text-white tracking-tight">
            Clean Air &amp; Cooling Simulator — {result?.hub_name || 'Korba Industrial Belt'}
          </h2>
          <p className="text-xs text-slate-400">
            Move the sliders below to test how cutting industrial emissions, planting green cover, and shifting daytime peak heat loads help cool Chhattisgarh&apos;s major industrial hubs.
          </p>
        </div>

        {/* 4 Priority Hub Pills */}
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: 'korba', label: 'Korba' },
            { id: 'raigarh', label: 'Raigarh' },
            { id: 'durg', label: 'Bhilai–Durg' },
            { id: 'raipur', label: 'Raipur (Siltara/Urla)' },
          ].map((hub) => (
            <button
              key={hub.id}
              type="button"
              onClick={() => setSelectedHubId(hub.id)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors cursor-pointer ${
                selectedHubId === hub.id
                  ? 'bg-purple-500 text-white border-purple-400 shadow-sm shadow-purple-500/20'
                  : 'bg-slate-950/75 text-slate-300 border-slate-800 hover:border-slate-600'
              }`}
            >
              {hub.label}
            </button>
          ))}
        </div>
      </div>

      {activeHubMeta?.summary && (
        <div className="text-xs text-slate-300 bg-slate-950/60 border border-slate-800/80 rounded-xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-2">
          <span>{activeHubMeta.summary}</span>
          <span className="font-mono metric-num text-[11px] px-2 py-0.5 rounded-md bg-slate-900 border border-slate-800 text-cyan-300">
            Verified Sites: {(result?.verified_facilities || activeHubMeta.verified_facilities || []).length}
          </span>
        </div>
      )}

      {/* Sliders & Load-Shift Console */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-slate-950/75 border border-slate-800/90 space-y-2.5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
            <span className="flex items-center gap-1.5">
              <Sliders className="w-3.5 h-3.5 text-purple-400" />
              Emission Reduction
            </span>
            <span className="font-mono metric-num text-purple-300 font-bold">{emissionReduction}%</span>
          </div>
          <input
            type="range"
            min="0"
            max="50"
            step="1"
            value={emissionReduction}
            onChange={(e) => setEmissionReduction(Number(e.target.value))}
            className="w-full accent-purple-400 cursor-pointer"
          />
          <div className="flex justify-between text-[10px] text-slate-500 font-mono metric-num">
            <span>0% (BAU)</span>
            <span>25%</span>
            <span>50% Cap</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-950/75 border border-slate-800/90 space-y-2.5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
            <span className="flex items-center gap-1.5">
              <Trees className="w-3.5 h-3.5 text-emerald-400" />
              Urban/Industrial Green-Belt
            </span>
            <span className="font-mono metric-num text-emerald-300 font-bold">+{greenBeltIncrease}%</span>
          </div>
          <input
            type="range"
            min="0"
            max="30"
            step="1"
            value={greenBeltIncrease}
            onChange={(e) => setGreenBeltIncrease(Number(e.target.value))}
            className="w-full accent-emerald-400 cursor-pointer"
          />
          <div className="flex justify-between text-[10px] text-slate-500 font-mono metric-num">
            <span>+0%</span>
            <span>+15%</span>
            <span>+30% Canopy</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-950/75 border border-slate-800/90 flex flex-col justify-between gap-2">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
            <span className="flex items-center gap-1.5">
              <Zap className="w-3.5 h-3.5 text-amber-400" />
              Peak-Hour Heat/Load Shift
            </span>
            <button
              type="button"
              onClick={() => setPeakLoadShift((v) => !v)}
              className={`px-3 py-1 rounded-full text-[11px] font-bold border cursor-pointer transition-colors ${
                peakLoadShift
                  ? 'bg-amber-500/20 border-amber-400 text-amber-200'
                  : 'bg-slate-800 border-slate-700 text-slate-400'
              }`}
            >
              {peakLoadShift ? 'ENABLED' : 'OFF'}
            </button>
          </div>
          <p className="text-[11px] text-slate-400">
            Shifts slag-quenching &amp; peaking furnace/boiler loads outside 12:00–16:00 IST solar peak.
          </p>
        </div>
      </div>

      {/* Before-vs-After Comparison Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="p-4 rounded-xl bg-slate-950/85 border border-slate-800 hover:border-cyan-500/35 transition-colors space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
            <ThermometerSnowflake className="w-4 h-4" />
            <span>Localized UHI Cooling Delta</span>
          </div>
          <div className="flex items-baseline justify-between font-mono metric-num">
            <span className="text-xs text-slate-400">
              {before.temperature_c ?? '--'}°C → <strong className="text-white">{after.temperature_c ?? '--'}°C</strong>
            </span>
            <span className="text-xl font-extrabold text-cyan-300">
              {impacts.uhi_temperature_delta_c !== undefined ? `${impacts.uhi_temperature_delta_c}°C` : '--'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500">
            Canopy: {impacts.component_cooling_c?.green_belt_evapotranspiration ?? 0}°C • Load Shift: {impacts.component_cooling_c?.peak_hour_load_shift ?? 0}°C
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-950/85 border border-slate-800 hover:border-emerald-500/35 transition-colors space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
            <Wind className="w-4 h-4" />
            <span>AQI Proxy Improvement Range</span>
          </div>
          <div className="flex items-baseline justify-between font-mono metric-num">
            <span className="text-xs text-slate-400">
              Proxy {before.aqi_proxy ?? '--'} → <strong className="text-white">{after.aqi_proxy_mid ?? '--'}</strong>
            </span>
            <span className="text-xl font-extrabold text-emerald-300">
              -{aqiRange[0]}% to -{aqiRange[1]}%
            </span>
          </div>
          <div className="text-[10px] text-slate-500">
            ±15% wind-dispersion uncertainty band (Wind {result?.inputs?.baseline_wind_kmh ?? '--'} km/h)
          </div>
        </div>

        <div className="p-4 rounded-xl bg-slate-950/85 border border-slate-800 hover:border-purple-500/35 transition-colors space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-purple-300">
            <Activity className="w-4 h-4" />
            <span>Heat-Pollution Stress Index</span>
          </div>
          <div className="flex items-baseline justify-between font-mono metric-num">
            <span className="text-xs text-slate-400">
              {before.heat_pollution_stress_index ?? '--'} → <strong className="text-white">{after.heat_pollution_stress_index ?? '--'}</strong> /100
            </span>
            <span className="text-xl font-extrabold text-purple-300">
              {impacts.stress_index_delta !== undefined ? `${impacts.stress_index_delta} pts` : '--'}
            </span>
          </div>
          <div className="text-[10px] text-slate-500">
            {loading ? 'Updating scenario...' : `${impacts.stress_reduction_pct ?? 0}% relative composite stress drop`}
          </div>
        </div>
      </div>

      {/* Transparent Formula Disclosure */}
      <div>
        <button
          type="button"
          onClick={() => setShowFormulas((v) => !v)}
          className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-purple-300 hover:text-purple-200 cursor-pointer"
        >
          <span>Empirical Sandbox Equations & Input Assumptions</span>
          {showFormulas ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
        {showFormulas && result?.methodology && (
          <div className="mt-2 p-3 rounded-xl bg-slate-950/90 border border-slate-800 text-[11px] font-mono text-slate-400 space-y-1">
            <div>UHI Formula: <span className="text-slate-200">{result.methodology.uhi_equation}</span></div>
            <div>AQI Proxy Formula: <span className="text-slate-200">{result.methodology.aqi_equation}</span></div>
            <div>Stress Index: <span className="text-slate-200">{result.methodology.stress_equation}</span></div>
            <div>Weather Origin: <span className="text-cyan-300">{result.methodology.weather_baseline_origin}</span></div>
          </div>
        )}
      </div>

      {result?.data_freshness && (
        <FreshnessMetadataBar
          freshness={result.data_freshness}
          status="SIMULATED"
          compact
        />
      )}
    </section>
  );
};

export default DigitalTwinSandbox;
