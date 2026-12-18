import React, { useState, useEffect, useCallback } from 'react';
import { runScenarioSimulation, runAdvancedScenario } from '../services/api';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';
import { DigitalTwinSandbox } from '../components/Simulation/DigitalTwinSandbox';
import {
  Sliders,
  Thermometer,
  CloudRain,
  Droplets,
  RotateCcw,
  Sprout,
  HeartPulse,
  ChevronDown,
  AlertTriangle,
  Info,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

const RESEARCH_PRESETS = [
  { id: 'heat_1c', label: 'Heat +1°C', temp: 1.0, rain: 0, sm: -5 },
  { id: 'heat_2c', label: 'Heat +2°C', temp: 2.0, rain: 0, sm: -10 },
  { id: 'drought_10', label: 'Drought -10% Rain', temp: 0.5, rain: -10, sm: -12 },
  { id: 'drought_20', label: 'Drought -20% + Soil', temp: 0.8, rain: -20, sm: -22 },
  { id: 'compound_severe', label: 'Compound (+2°C, -20%, -25% SM)', temp: 2.0, rain: -20, sm: -25 },
];

export const ScenarioAnalysisPage = ({ districts = [], activeDistrict, setActiveDistrict }) => {
  const currentDistrict = activeDistrict || districts[0] || { id: 'raipur', name: 'Raipur' };

  const [tempDelta, setTempDelta] = useState(2.0);
  const [rainDelta, setRainDelta] = useState(-20);
  const [soilDelta, setSoilDelta] = useState(-15);
  const [activePreset, setActivePreset] = useState(null);

  const [simulationData, setSimulationData] = useState(null);
  const [advData, setAdvData] = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchSimulation = useCallback(async (tVal, rVal, smVal, distId, presetId) => {
    if (!distId) return;
    setLoading(true);
    try {
      const [res, advRes] = await Promise.all([
        runScenarioSimulation(distId, tVal, rVal),
        runAdvancedScenario({
          presetId,
          districtId: distId,
          tempDeltaC: tVal,
          rainDeltaPct: rVal,
          soilMoistureDeltaPct: smVal,
        }),
      ]);
      if (res.success && res.data) setSimulationData(res.data);
      if (advRes.success && advRes.data) setAdvData(advRes.data);
    } catch (err) {
      console.error('Simulation error:', err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      fetchSimulation(tempDelta, rainDelta, soilDelta, currentDistrict.id, activePreset);
    }, 150);
    return () => clearTimeout(timer);
  }, [tempDelta, rainDelta, soilDelta, currentDistrict.id, activePreset, fetchSimulation]);

  const handleReset = () => {
    setActivePreset(null);
    setTempDelta(0);
    setRainDelta(0);
    setSoilDelta(0);
  };

  const baseT = Number(simulationData?.baseline?.temperature_c ?? currentDistrict.temperature_c ?? 31.5);
  const baseR = Number(simulationData?.baseline?.rainfall_mm ?? currentDistrict.rainfall_mm ?? 3.2);
  const rawSim = simulationData?.simulated || simulationData?.scenario;
  const simT = rawSim?.temperature_c !== undefined ? Number(rawSim.temperature_c) : Math.round((baseT + tempDelta) * 10) / 10;
  const simR = rawSim?.rainfall_mm !== undefined ? Number(rawSim.rainfall_mm) : Math.round(Math.max(0, baseR * (1 + rainDelta / 100)) * 100) / 100;

  const selAdv = advData?.selected_district || {};
  const affectedList = advData?.affected_districts || [];
  const plausibility = advData?.plausibility || {};
  const statewide = advData?.statewide_summary || {};

  const chartData = [
    {
      metric: 'Tmax (°C)',
      Baseline: selAdv.baseline_tmax_c ?? baseT,
      Simulated: selAdv.simulated_tmax_c ?? simT,
    },
    {
      metric: 'Heat Risk (%)',
      Baseline: selAdv.baseline_heat_risk ?? 30,
      Simulated: selAdv.simulated_heat_risk ?? 45,
    },
    {
      metric: 'Drought Risk (%)',
      Baseline: selAdv.baseline_drought_risk ?? 25,
      Simulated: selAdv.simulated_drought_risk ?? 40,
    },
  ];

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      <FreshnessMetadataBar
        freshness={advData?.data_freshness || simulationData || {
          source: 'Counterfactual ST-GNN+LSTM & ClimateLSTM Sensitivity Model',
          data_type: 'simulated',
          observed_at: '2026-09-13 (Baseline)',
          is_live: false,
        }}
        status="SIMULATED"
        limitation="What-If perturbation outputs represent hypothetical model sensitivity responses, not guaranteed physical projections."
        compact
      />
      {/* Header */}
      <div className="p-6 rounded-3xl bg-slate-900/80 border border-slate-800 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-950/80 border border-amber-500/30 text-amber-400 text-xs font-semibold mb-1">
            <Sliders className="w-3.5 h-3.5" />
            <span>WHAT-IF CLIMATE &amp; MITIGATION SIMULATOR</span>
          </div>
          <h1 className="text-2xl font-black text-white font-heading tracking-tight">
            What-If Climate Scenario Simulator — {currentDistrict.name}
          </h1>
          <p className="text-xs text-slate-400">
            Test how hotter temperatures, lower rainfall, or drier soil could affect heat, drought, and crop stress, or scroll below to simulate factory pollution controls.
          </p>
        </div>

        {districts.length > 0 && (
          <div className="relative min-w-[220px]">
            <label className="block text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1">
              Focus District
            </label>
            <div className="relative">
              <select
                value={currentDistrict.id}
                onChange={(e) => {
                  const found = districts.find((d) => d.id === e.target.value);
                  if (found && setActiveDistrict) setActiveDistrict(found);
                }}
                className="w-full appearance-none bg-slate-950/90 border border-slate-700/80 rounded-xl px-3 py-2 text-xs font-semibold text-slate-200 focus:outline-none cursor-pointer pr-8"
              >
                {districts.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
              <ChevronDown className="w-4 h-4 text-slate-400 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            </div>
          </div>
        )}
      </div>

      {/* Quick Simulator Switcher (Prominent Interactive Access to Both Tools) */}
      <div className="p-4 rounded-2xl bg-white border border-[#cbd5e1] shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-[#334155]">
          <strong className="text-[#0f2942]">Two Interactive What-If Tools:</strong> Test district-wide weather shifts (Part 1) or factory emission &amp; green-belt cooling for Korba, Raigarh, Bhilai–Durg, and Raipur (Part 2).
        </div>
        <div className="inline-flex flex-wrap gap-1.5 text-xs font-semibold">
          <a
            href="#weather-whatif"
            className="px-3 py-1.5 rounded-lg bg-[#0f2942] text-white hover:bg-[#1e3a5f] transition-colors"
          >
            1. Rainfall &amp; Heat What-If
          </a>
          <a
            href="#industrial-mitigation"
            className="px-3 py-1.5 rounded-lg bg-emerald-700 text-white hover:bg-emerald-600 transition-colors"
          >
            2. Industrial &amp; City Mitigation
          </a>
        </div>
      </div>

      {/* Presets & Sliders */}
      <div id="weather-whatif" className="p-6 rounded-3xl bg-slate-900/90 border border-slate-800 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-2">
            {RESEARCH_PRESETS.map((p) => (
              <button
                key={p.id}
                onClick={() => {
                  setActivePreset(p.id);
                  setTempDelta(p.temp);
                  setRainDelta(p.rain);
                  setSoilDelta(p.sm);
                }}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold border cursor-pointer transition-colors ${
                  activePreset === p.id
                    ? 'bg-cyan-500 text-slate-950 border-cyan-400'
                    : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-cyan-500/40'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <button
            onClick={handleReset}
            className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {/* Temperature */}
          <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
            <div className="flex justify-between text-xs font-bold text-slate-300">
              <span className="flex items-center gap-1.5"><Thermometer className="w-4 h-4 text-rose-400" /> If Temperature Changes By</span>
              <span className="text-rose-400 font-mono">{tempDelta >= 0 ? `+${tempDelta}` : tempDelta}°C</span>
            </div>
            <input
              type="range" min="-5" max="6" step="0.5" value={tempDelta}
              onChange={(e) => { setActivePreset(null); setTempDelta(parseFloat(e.target.value)); }}
              className="w-full h-2 bg-slate-800 rounded-lg cursor-pointer accent-rose-500"
            />
          </div>

          {/* Rainfall */}
          <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
            <div className="flex justify-between text-xs font-bold text-slate-300">
              <span className="flex items-center gap-1.5"><CloudRain className="w-4 h-4 text-cyan-400" /> If Rainfall Changes By</span>
              <span className="text-cyan-400 font-mono">{rainDelta >= 0 ? `+${rainDelta}` : rainDelta}%</span>
            </div>
            <input
              type="range" min="-60" max="60" step="5" value={rainDelta}
              onChange={(e) => { setActivePreset(null); setRainDelta(parseFloat(e.target.value)); }}
              className="w-full h-2 bg-slate-800 rounded-lg cursor-pointer accent-cyan-500"
            />
          </div>

          {/* Soil Moisture */}
          <div className="p-4 rounded-2xl bg-slate-950/70 border border-slate-800 space-y-2">
            <div className="flex justify-between text-xs font-bold text-slate-300">
              <span className="flex items-center gap-1.5"><Droplets className="w-4 h-4 text-amber-400" /> If Soil Moisture Changes By</span>
              <span className="text-amber-400 font-mono">{soilDelta >= 0 ? `+${soilDelta}` : soilDelta}%</span>
            </div>
            <input
              type="range" min="-50" max="50" step="5" value={soilDelta}
              onChange={(e) => { setActivePreset(null); setSoilDelta(parseFloat(e.target.value)); }}
              className="w-full h-2 bg-slate-800 rounded-lg cursor-pointer accent-amber-500"
            />
          </div>
        </div>

        {/* Physical Plausibility & Disclaimer Banner */}
        <div className={`p-3.5 rounded-xl border text-xs flex items-start gap-2.5 ${
          plausibility.is_plausible === false
            ? 'bg-amber-950/40 border-amber-500/40 text-amber-200'
            : 'bg-slate-950/80 border-slate-800 text-slate-300'
        }`}>
          {plausibility.is_plausible === false ? <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" /> : <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />}
          <div className="space-y-1">
            <div className="font-bold text-white">
              Scenario Simulation (Not an Official Forecast) {loading ? '• Updating...' : ''}
            </div>
            {plausibility.warnings?.length > 0 && (
              <div className="text-amber-300">{plausibility.warnings.join(' ')}</div>
            )}
            <div className="text-[11px] text-slate-400">
              Statewide Average Temp Shift: <strong className="text-white">{statewide.mean_delta_tmax_c ?? '--'}°C</strong> • Heat Risk Change: <strong className="text-rose-300">{statewide.mean_heat_risk_change ?? '--'} pts</strong> • Drought Risk Change: <strong className="text-amber-300">{statewide.mean_drought_risk_change ?? '--'} pts</strong> • High-Stress Districts: <strong className="text-white">{statewide.high_stress_districts_count ?? '--'}/33</strong>
            </div>
          </div>
        </div>
      </div>

      {/* Selected District Impact + Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 grid grid-cols-1 gap-3">
          <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-xs text-slate-400 flex items-center gap-1.5"><HeartPulse className="w-4 h-4 text-rose-400" /> Projected Max Temp ({currentDistrict.name})</span>
              <div className="text-2xl font-black text-white mt-1">{selAdv.simulated_tmax_c ?? simT}°C</div>
              <span className="text-[11px] text-slate-400">Normal Baseline: {selAdv.baseline_tmax_c ?? baseT}°C</span>
            </div>
            <span className="font-mono text-sm font-bold text-rose-300">
              {selAdv.delta_tmax_c >= 0 ? `+${selAdv.delta_tmax_c}` : selAdv.delta_tmax_c}°C
            </span>
          </div>

          <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-xs text-slate-400 flex items-center gap-1.5"><Droplets className="w-4 h-4 text-amber-400" /> Projected Drought Risk</span>
              <div className="text-2xl font-black text-white mt-1">{selAdv.simulated_drought_risk ?? '--'}%</div>
              <span className="text-[11px] text-slate-400">Normal Baseline: {selAdv.baseline_drought_risk ?? '--'}%</span>
            </div>
            <span className="font-mono text-sm font-bold text-amber-300">Soil Moisture: {selAdv.simulated_sm ?? '--'}</span>
          </div>

          <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-xs text-slate-400 flex items-center gap-1.5"><Sprout className="w-4 h-4 text-emerald-400" /> Crop Stress Change</span>
              <div className="text-2xl font-black text-white mt-1">
                {selAdv.ag_stress_delta >= 0 ? `+${selAdv.ag_stress_delta}` : selAdv.ag_stress_delta} pts
              </div>
              <span className="text-[11px] text-slate-400">Rain: {selAdv.baseline_rain_mm ?? baseR} → {selAdv.simulated_rain_mm ?? simR} mm</span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-7 p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">Before vs. After Scenario Outcome</h3>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="metric" stroke="#64748b" tick={{ fontSize: 11 }} />
                <YAxis stroke="#64748b" tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar dataKey="Baseline" fill="#64748b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Simulated" fill="#38bdf8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Affected Districts Table */}
      {affectedList.length > 0 && (
        <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">
            Impact Across All 33 Districts (Before → After)
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="text-[10px] uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">District</th>
                  <th className="py-2 pr-3">Normal Max Temp</th>
                  <th className="py-2 pr-3">Simulated Temp</th>
                  <th className="py-2 pr-3">Heat Risk</th>
                  <th className="py-2 pr-3">Drought Risk</th>
                  <th className="py-2 pr-3">Crop Stress Change</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {affectedList.map((r) => (
                  <tr key={r.district_id} className="hover:bg-slate-800/40">
                    <td className="py-2 pr-3 font-sans font-semibold text-slate-200">{r.district_name}</td>
                    <td className="py-2 pr-3">{r.baseline_tmax_c}°C</td>
                    <td className="py-2 pr-3 text-rose-300">{r.simulated_tmax_c}°C</td>
                    <td className="py-2 pr-3">{r.baseline_heat_risk} → <strong className="text-rose-300">{r.simulated_heat_risk}</strong></td>
                    <td className="py-2 pr-3">{r.baseline_drought_risk} → <strong className="text-amber-300">{r.simulated_drought_risk}</strong></td>
                    <td className="py-2 pr-3 text-cyan-300">{r.ag_stress_delta >= 0 ? `+${r.ag_stress_delta}` : r.ag_stress_delta}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <DigitalTwinSandbox activeDistrict={currentDistrict} />
    </div>
  );
};

export default ScenarioAnalysisPage;
