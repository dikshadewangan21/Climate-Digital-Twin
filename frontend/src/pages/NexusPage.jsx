import React, { useState, useEffect, useCallback } from 'react';
import {
  Factory,
  Sprout,
  Droplets,
  Flame,
  SlidersHorizontal,
  MapPin,
  Info,
  AlertTriangle,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react';
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';
import {
  getNexusIndustrial,
  getNexusAgricultural,
  getNexusWaterStress,
  getNexusCompoundRisk,
  simulateNexusAdaptation,
  getNexusExperiments,
} from '../services/api';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';

const TABS = [
  { id: 'industrial', label: 'Industrial Explorer', icon: Factory },
  { id: 'agricultural', label: 'Agricultural Explorer', icon: Sprout },
  { id: 'water', label: 'Water Stress Explorer', icon: Droplets },
  { id: 'compound', label: 'Compound Risk Explorer', icon: Flame },
  { id: 'adaptation', label: 'Adaptation Simulator', icon: SlidersHorizontal },
];

const CATEGORY_COLORS = {
  thermal_power: '#f97316',
  coal_mine: '#ef4444',
  integrated_steel: '#38bdf8',
  aluminium_smelter_cpp: '#a855f7',
  sponge_iron_dri: '#eab308',
};

export const NexusPage = () => {
  const [subTab, setSubTab] = useState('industrial');
  const [industrial, setIndustrial] = useState(null);
  const [agricultural, setAgricultural] = useState(null);
  const [waterStress, setWaterStress] = useState(null);
  const [compoundRisk, setCompoundRisk] = useState(null);
  const [nexusExp, setNexusExp] = useState(null);
  const [selectedFacility, setSelectedFacility] = useState(null);

  // Adaptation simulator controls
  const [tempDeltaC, setTempDeltaC] = useState(2.0);
  const [rainDeltaPct, setRainDeltaPct] = useState(-20.0);
  const [soilStressPct, setSoilStressPct] = useState(-15.0);
  const [irrEffPct, setIrrEffPct] = useState(25.0);
  const [indRecPct, setIndRecPct] = useState(30.0);
  const [resFactor, setResFactor] = useState(1.0);
  const [simResult, setSimResult] = useState(null);
  const [simLoading, setSimLoading] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const runAdaptation = useCallback(async (params) => {
    setSimLoading(true);
    const res = await simulateNexusAdaptation(params);
    if (res.success) setSimResult(res.data);
    setSimLoading(false);
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [indR, agR, watR, cmpR, expR] = await Promise.all([
      getNexusIndustrial(),
      getNexusAgricultural(),
      getNexusWaterStress(),
      getNexusCompoundRisk(),
      getNexusExperiments(),
    ]);
    if (!indR.success) {
      setError(indR.error || 'Nexus API modules unavailable.');
    } else {
      setIndustrial(indR.data);
      setSelectedFacility(indR.data.facilities?.[0] || null);
      if (agR.success) setAgricultural(agR.data);
      if (watR.success) setWaterStress(watR.data);
      if (cmpR.success) setCompoundRisk(cmpR.data);
      if (expR.success) setNexusExp(expR.data);
      await runAdaptation({
        tempDeltaC: 2.0,
        rainDeltaPct: -20.0,
        soilMoistureStressPct: -15.0,
        irrigationEfficiencyGainPct: 25.0,
        industrialRecyclingGainPct: 30.0,
        reservoirStorageFactor: 1.0,
      });
    }
    setLoading(false);
  }, [runAdaptation]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (loading) return <LoadingState message="Loading Chhattisgarh Climate–Industry–Agriculture Nexus..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      {/* Banner */}
      <div className="p-6 rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900 to-cyan-950/30 border border-slate-800 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-semibold">
              <ShieldCheck className="w-3.5 h-3.5" /> Phase 2 Research Contribution
            </div>
            <h1 className="text-2xl font-extrabold text-white tracking-tight">
              Chhattisgarh Climate–Industry–Agriculture Nexus
            </h1>
            <p className="text-xs text-slate-400 max-w-3xl leading-relaxed">
              Multi-sector vulnerability &amp; shared water-stress digital twin connecting {industrial?.total_verified_facilities || 16} verified
              coal mines, thermal power plants, steel &amp; DRI hubs with 33-district Kharif paddy phenology, CWC reservoirs, and CGWB 2024 groundwater assessments.
            </p>
          </div>
        </div>

        <FreshnessMetadataBar
          freshness={
            subTab === 'industrial' ? industrial?.data_freshness :
            subTab === 'agricultural' ? agricultural?.data_freshness :
            subTab === 'water' ? waterStress?.data_freshness :
            subTab === 'compound' ? compoundRisk?.data_freshness :
            simResult?.data_freshness
          }
          status={
            subTab === 'adaptation' ? 'SIMULATED' :
            subTab === 'water' ? 'PERIODIC DATA' :
            subTab === 'agricultural' ? 'PERIODIC DATA' : 'HISTORICAL'
          }
          compact
        />

        {/* Sub-navigation pills */}
        <div className="flex flex-wrap gap-2 pt-2">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = subTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setSubTab(t.id)}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                  active
                    ? 'bg-cyan-500/20 border-cyan-500/50 text-cyan-200 shadow-sm'
                    : 'bg-slate-800/60 border-slate-700/60 text-slate-400 hover:text-white hover:border-slate-600'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* 1. INDUSTRIAL EXPLORER */}
      {subTab === 'industrial' && industrial && (
        <div className="space-y-6">
          <div className="p-4 rounded-2xl bg-amber-500/5 border border-amber-500/20 text-xs text-amber-200 flex items-start gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-amber-400" />
            <span>
              <strong>Data Integrity Note:</strong> {industrial.data_integrity_disclosure?.telemetry_availability} Capacities &amp; water sources derive from MoEFCC EC, CEA, NTPC, SAIL, SECL, and GEM public registries; climate hazards compute directly from <code>fused_chhattisgarh_research.csv</code>.
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Leaflet Industrial Map */}
            <div className="lg:col-span-2 p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h2 className="text-sm font-bold text-white flex items-center gap-2">
                  <MapPin className="w-4 h-4 text-cyan-400" /> Verified Chhattisgarh Industrial Corridor Map
                </h2>
                <div className="flex flex-wrap gap-2 text-[10px]">
                  <span className="px-2 py-0.5 rounded-full bg-orange-500/20 text-orange-300">Thermal Power</span>
                  <span className="px-2 py-0.5 rounded-full bg-red-500/20 text-red-300">Coal Mine</span>
                  <span className="px-2 py-0.5 rounded-full bg-sky-500/20 text-sky-300">Integrated Steel</span>
                  <span className="px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300">Smelter+CPP</span>
                  <span className="px-2 py-0.5 rounded-full bg-yellow-500/20 text-yellow-300">DRI Cluster</span>
                </div>
              </div>
              <div className="h-[380px] rounded-2xl overflow-hidden border border-[#cbd5e1]">
                <MapContainer center={[21.55, 82.55]} zoom={7} style={{ height: '100%', width: '100%', background: '#e8eef5' }}>
                  <TileLayer
                    attribution='&copy; Esri &mdash; OpenStreetMap contributors'
                    url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}"
                  />
                  {(industrial.facilities || []).map((f) => {
                    const color = CATEGORY_COLORS[f.category] || '#38bdf8';
                    return (
                      <CircleMarker
                        key={f.facility_id}
                        center={[f.lat, f.lon]}
                        radius={Math.max(7, Math.min(13, f.vulnerability_index / 6.5))}
                        pathOptions={{ color, fillColor: color, fillOpacity: 0.78, weight: 2 }}
                        eventHandlers={{ click: () => setSelectedFacility(f) }}
                      >
                        <Popup>
                          <div className="text-slate-900 text-xs space-y-1 min-w-[200px]">
                            <div className="font-bold">{f.name}</div>
                            <div>{f.district_name} • {f.category_label}</div>
                            <div>Capacity: <strong>{f.installed_capacity} {f.capacity_unit}</strong></div>
                            <div>Vulnerability Index: <strong>{f.vulnerability_index} / 100</strong> ({f.vulnerability_tier})</div>
                            <div>Water Source: {f.water_source}</div>
                          </div>
                        </Popup>
                      </CircleMarker>
                    );
                  })}
                </MapContainer>
              </div>
            </div>

            {/* Selected Facility Inspector */}
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-4">
              <h2 className="text-sm font-bold text-white">Facility Vulnerability Profile</h2>
              {selectedFacility ? (
                <div className="space-y-3 text-xs">
                  <div>
                    <div className="text-base font-bold text-cyan-300">{selectedFacility.name}</div>
                    <div className="text-slate-400">{selectedFacility.district_name} • {selectedFacility.category_label}</div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div className="p-2.5 rounded-xl bg-slate-800/70">
                      <div className="text-[10px] text-slate-400">Vulnerability Index</div>
                      <div className="text-lg font-extrabold text-orange-400">{selectedFacility.vulnerability_index}</div>
                      <div className="text-[10px] text-slate-300">{selectedFacility.vulnerability_tier}</div>
                    </div>
                    <div className="p-2.5 rounded-xl bg-slate-800/70">
                      <div className="text-[10px] text-slate-400">Verified Capacity</div>
                      <div className="text-sm font-bold text-white">{selectedFacility.installed_capacity}</div>
                      <div className="text-[10px] text-slate-300 truncate">{selectedFacility.capacity_unit}</div>
                    </div>
                  </div>
                  <div className="space-y-1.5 bg-slate-950/60 p-3 rounded-xl border border-slate-800">
                    <div className="font-semibold text-slate-300">IPCC H-E-S-AC Decomposition</div>
                    <div className="flex justify-between"><span>Hazard (Climate Extremes):</span><span className="font-mono text-white">{selectedFacility.ipcc_components.hazard_score}</span></div>
                    <div className="flex justify-between"><span>Scale Exposure:</span><span className="font-mono text-white">{selectedFacility.ipcc_components.exposure_score}</span></div>
                    <div className="flex justify-between"><span>Process Water Sensitivity:</span><span className="font-mono text-white">{selectedFacility.ipcc_components.sensitivity_score}</span></div>
                    <div className="flex justify-between"><span>Adaptive Capacity:</span><span className="font-mono text-emerald-400">{selectedFacility.ipcc_components.adaptive_capacity_score}</span></div>
                  </div>
                  <div className="space-y-1 text-[11px] text-slate-400">
                    <div><strong className="text-slate-300">Water Source:</strong> {selectedFacility.water_source}</div>
                    <div><strong className="text-slate-300">Basin:</strong> {selectedFacility.basin}</div>
                    <div><strong className="text-slate-300">Tmax P95:</strong> {selectedFacility.climate_hazard.tmax_p95_c}°C ({selectedFacility.climate_hazard.hot_days_ge_40c_per_yr} days ≥40°C/yr)</div>
                    <div><strong className="text-slate-300">Provenance:</strong> {selectedFacility.provenance_source}</div>
                  </div>
                </div>
              ) : null}
            </div>
          </div>

          {/* All Facilities Table */}
          <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 overflow-x-auto">
            <h2 className="text-sm font-bold text-white mb-3">All {industrial.total_verified_facilities} Verified Facilities</h2>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Facility</th>
                  <th className="py-2 pr-3">District</th>
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Capacity</th>
                  <th className="py-2 pr-3">Hazard</th>
                  <th className="py-2 pr-3">Vulnerability</th>
                  <th className="py-2">Water Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(industrial.facilities || []).map((f) => (
                  <tr
                    key={f.facility_id}
                    onClick={() => setSelectedFacility(f)}
                    className="hover:bg-slate-800/40 cursor-pointer"
                  >
                    <td className="py-2 pr-3 font-medium text-white">{f.name}</td>
                    <td className="py-2 pr-3 text-slate-300">{f.district_name}</td>
                    <td className="py-2 pr-3 text-slate-400">{f.category_label}</td>
                    <td className="py-2 pr-3 font-mono text-cyan-300">{f.installed_capacity} {f.capacity_unit.split(' ')[0]}</td>
                    <td className="py-2 pr-3 font-mono">{f.ipcc_components.hazard_score}</td>
                    <td className="py-2 pr-3 font-bold text-orange-300">{f.vulnerability_index} ({f.vulnerability_tier})</td>
                    <td className="py-2 text-slate-400 max-w-xs truncate">{f.water_source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 2. AGRICULTURAL EXPLORER */}
      {subTab === 'agricultural' && agricultural && (
        <div className="space-y-6">
          <div className="p-4 rounded-2xl bg-emerald-500/5 border border-emerald-500/20 text-xs text-emerald-200 flex items-start gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-emerald-400" />
            <span>
              <strong>DES APY Completeness Disclosure:</strong> {agricultural.incomplete_data_disclosure?.des_apy_status} {agricultural.incomplete_data_disclosure?.synthetic_yield_guardrail}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Crop-stage Stress Chart */}
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
              <h2 className="text-sm font-bold text-white">Statewide Kharif Paddy Stress Across Growth Stages (33 Districts Mean vs Peak)</h2>
              <div className="h-[280px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={agricultural.state_stage_summary || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Bar dataKey="state_mean_stress" name="State Mean Stress" fill="#10b981" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="state_max_stress" name="Max District Stress" fill="#f59e0b" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Crop Calendar Stages */}
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-2">
              <h2 className="text-sm font-bold text-white">Chhattisgarh Kharif Paddy Crop Calendar &amp; Stage Weights</h2>
              <div className="space-y-2 text-xs">
                {(agricultural.state_stage_summary || []).map((st) => (
                  <div key={st.stage} className="p-2.5 rounded-xl bg-slate-800/50 border border-slate-800 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-white">{st.label} <span className="text-cyan-400 font-mono text-[10px]">({st.window})</span></div>
                      <div className="text-[11px] text-slate-400">
                        Weights: Rain {Math.round(st.weights.rain * 100)}% • Soil {Math.round(st.weights.soil * 100)}% • Heat {Math.round(st.weights.heat * 100)}% • NDVI {Math.round(st.weights.veg * 100)}%
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="font-mono font-bold text-emerald-300">{st.state_mean_stress}</div>
                      <div className="text-[10px] text-slate-400">mean index</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* 2025 MODIS MOD13Q1 Seasonal Curve & Phenology Trends */}
          {(agricultural.modis_seasonal_curve || []).length > 0 && (
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-white">NASA MODIS MOD13Q1 (2025) — 16-Day Statewide NDVI Envelope (Min / Mean / Max)</h2>
                <span className="text-[11px] font-mono text-emerald-300">759 verified composites across 33 districts</span>
              </div>
              <div className="h-[220px]">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={agricultural.modis_seasonal_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <YAxis domain={[0.15, 0.85]} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                    <Legend />
                    <Area type="monotone" dataKey="max_ndvi" name="State Max NDVI" stroke="#34d399" fill="#10b981" fillOpacity={0.12} />
                    <Area type="monotone" dataKey="mean_ndvi" name="State Mean NDVI" stroke="#10b981" strokeWidth={2.5} fill="#059669" fillOpacity={0.25} />
                    <Area type="monotone" dataKey="min_ndvi" name="State Min NDVI" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.08} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* 33 Districts Agricultural Table */}
          <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 overflow-x-auto">
            <h2 className="text-sm font-bold text-white mb-3">All 33 Districts — Crop-Stage Stress, MODIS 2025 VCI, Multi-Year Climate Trend &amp; DES References</h2>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">District</th>
                  <th className="py-2 pr-2">Kharif Index</th>
                  <th className="py-2 pr-2">Nursery</th>
                  <th className="py-2 pr-2">Vegetative</th>
                  <th className="py-2 pr-2">Reprod.</th>
                  <th className="py-2 pr-2">Flowering</th>
                  <th className="py-2 pr-2">MODIS VCI%</th>
                  <th className="py-2 pr-2">SPI-30</th>
                  <th className="py-2 pr-2">2017–25 Tmax / Rain Trend</th>
                  <th className="py-2">DES Ref Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(agricultural.districts || []).map((d) => (
                  <tr key={d.district_id} className="hover:bg-slate-800/40">
                    <td className="py-1.5 pr-3 font-medium text-white">{d.district_name}</td>
                    <td className="py-1.5 pr-2 font-mono font-bold text-amber-300">{d.kharif_stress_index}</td>
                    <td className="py-1.5 pr-2 font-mono">{d.stage_scores.nursery_transplanting}</td>
                    <td className="py-1.5 pr-2 font-mono">{d.stage_scores.vegetative}</td>
                    <td className="py-1.5 pr-2 font-mono">{d.stage_scores.reproductive}</td>
                    <td className="py-1.5 pr-2 font-mono text-rose-300">{d.stage_scores.flowering}</td>
                    <td className="py-1.5 pr-2 font-mono text-emerald-300">{d.modis_2025 ? `${d.modis_2025.vci_mean_2025_pct}%` : 'N/A'}</td>
                    <td className="py-1.5 pr-2 font-mono">{d.kharif_mean_spi30}</td>
                    <td className="py-1.5 pr-2 font-mono text-[11px] text-cyan-300">
                      {d.climate_trend
                        ? `${d.climate_trend.tmax_trend_c_per_decade >= 0 ? '+' : ''}${d.climate_trend.tmax_trend_c_per_decade}°C/dec • ${d.climate_trend.annual_rain_trend_mm_per_yr >= 0 ? '+' : ''}${d.climate_trend.annual_rain_trend_mm_per_yr} mm/yr`
                        : 'N/A'}
                    </td>
                    <td className="py-1.5 text-[11px] text-slate-400">
                      {d.published_paddy_reference?.reference_area_lakh_ha
                        ? `${d.published_paddy_reference.reference_area_lakh_ha} L ha (${d.published_paddy_reference.status})`
                        : 'Incomplete (DES portal req.)'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 3. WATER STRESS EXPLORER */}
      {subTab === 'water' && waterStress && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
              <div className="text-xs text-slate-400">CGWB Groundwater (March 2024)</div>
              <div className="text-xl font-extrabold text-cyan-300">{waterStress.cgwb_2024_groundwater.stage_of_extraction_pct}% Stage</div>
              <div className="text-[11px] text-slate-400">
                Recharge: {waterStress.cgwb_2024_groundwater.total_annual_recharge_bcm} BCM • Extraction: {waterStress.cgwb_2024_groundwater.total_extraction_bcm} BCM ({waterStress.cgwb_2024_groundwater.blocks_safe} Safe / {waterStress.cgwb_2024_groundwater.blocks_critical} Critical blocks)
              </div>
            </div>
            <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
              <div className="text-xs text-slate-400">Mahanadi Basin Surface Potential</div>
              <div className="text-xl font-extrabold text-blue-300">66.80 BCM Runoff</div>
              <div className="text-[11px] text-slate-400">50.0 BCM Utilizable • 56.15% State Drainage • 1.13 BCM Documented Industrial Allocation</div>
            </div>
            <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
              <div className="text-xs text-slate-400">CWC Key Reservoirs (FRL Live Storage)</div>
              <div className="text-xl font-extrabold text-teal-300">4.125 BCM Combined</div>
              <div className="text-[11px] text-slate-400">Hasdeo Bango (3.046) • Gangrel (0.767) • Tandula (0.312 BCM)</div>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-cyan-500/5 border border-cyan-500/20 text-xs text-cyan-200 flex items-start gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-cyan-400" />
            <span>
              <strong>Verified vs Proxy Distinction:</strong> {waterStress.methodological_distinction?.estimated_pressure_proxies}
            </span>
          </div>

          {/* 6 Regimes Comparison Chart */}
          <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
            <h2 className="text-sm font-bold text-white">6 Hydro-Climatic &amp; Sectoral Demand Regimes (State vs Industrial Corridor Mean Stress)</h2>
            <div className="h-[300px]">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={waterStress.regime_comparison || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Legend />
                  <Line type="monotone" dataKey="state_mean_stress" name="33-District Mean Stress" stroke="#38bdf8" strokeWidth={2.5} />
                  <Line type="monotone" dataKey="industrial_corridor_mean_stress" name="Industrial Corridor Stress" stroke="#f97316" strokeWidth={2.5} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* District Shared Water Table */}
          <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 overflow-x-auto">
            <h2 className="text-sm font-bold text-white mb-3">District-Level Shared Industry–Agriculture Water Stress Hotspots</h2>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">District</th>
                  <th className="py-2 pr-3">Basin / Sub-basin</th>
                  <th className="py-2 pr-2">Normal</th>
                  <th className="py-2 pr-2">-20% Rain</th>
                  <th className="py-2 pr-2">Combined</th>
                  <th className="py-2 pr-2">W/ Efficiency</th>
                  <th className="py-2">Hotspot Classification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(waterStress.districts || []).slice(0, 18).map((d) => (
                  <tr key={d.district_id} className="hover:bg-slate-800/40">
                    <td className="py-1.5 pr-3 font-medium text-white">{d.district_name}</td>
                    <td className="py-1.5 pr-3 text-slate-400">{d.basin} ({d.sub_basin})</td>
                    <td className="py-1.5 pr-2 font-mono">{d.regimes.normal_rainfall.water_stress_score}</td>
                    <td className="py-1.5 pr-2 font-mono text-amber-300">{d.regimes.reduced_monsoon_20pct.water_stress_score}</td>
                    <td className="py-1.5 pr-2 font-mono font-bold text-rose-400">{d.regimes.combined_pressure.water_stress_score}</td>
                    <td className="py-1.5 pr-2 font-mono text-emerald-400">{d.regimes.improved_water_efficiency.water_stress_score} (-{d.efficiency_mitigation_delta})</td>
                    <td className="py-1.5 text-[11px] text-cyan-300">{d.nexus_hotspot_type}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 4. COMPOUND RISK EXPLORER */}
      {subTab === 'compound' && compoundRisk && (
        <div className="space-y-6">
          <div className="p-4 rounded-2xl bg-rose-500/5 border border-rose-500/20 text-xs text-rose-200 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
            <span>
              <strong>Methodology &amp; Hydrological Scope:</strong> {compoundRisk.methodology}. {compoundRisk.hydrological_guardrail}
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
              <h2 className="text-sm font-bold text-white">Top 12 Multi-Sector Compound Nexus Hotspots (Noisy-OR Probability × 100)</h2>
              <div className="h-[300px]">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(compoundRisk.districts || []).slice(0, 12)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="district_name" tick={{ fill: '#94a3b8', fontSize: 10 }} angle={-20} textAnchor="end" height={55} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Legend />
                    <Bar dataKey="compound_nexus_index" name="Compound Nexus Index" fill="#f43f5e" radius={[6, 6, 0, 0]} />
                    <Bar dataKey="shared_water_stress_combined" name="Shared Water Stress" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            {nexusExp?.exp_n4_compound_risk?.sector_ablation && (
              <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-3">
                <h2 className="text-sm font-bold text-white">Phase 2 Experiment N4 — Multi-Sector Ablation Comparison</h2>
                <div className="space-y-2.5 text-xs">
                  {nexusExp.exp_n4_compound_risk.sector_ablation.map((row) => (
                    <div key={row.configuration} className="p-3 rounded-xl bg-slate-800/60 border border-slate-800">
                      <div className="flex justify-between font-bold text-white">
                        <span>{row.configuration}</span>
                        <span className="font-mono text-cyan-300">Corridors: {row.corridor_mean_score}</span>
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1">
                        33-District Mean: <span className="font-mono text-slate-200">{row.state_mean_score}</span> — {row.note}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 overflow-x-auto">
            <h2 className="text-sm font-bold text-white mb-3">District Joint Heat–Drought Tail Dependence &amp; Sector Risk Matrix</h2>
            <table className="w-full text-xs text-left">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">District</th>
                  <th className="py-2 pr-2">Nexus Index</th>
                  <th className="py-2 pr-2">Tail Mult. (LM)</th>
                  <th className="py-2 pr-2">P(Heat∩Dry)</th>
                  <th className="py-2 pr-2">Ag Stress</th>
                  <th className="py-2 pr-2">Ind Vuln</th>
                  <th className="py-2 pr-2">Water Stress</th>
                  <th className="py-2">Classification</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(compoundRisk.districts || []).slice(0, 18).map((d) => (
                  <tr key={d.district_id} className="hover:bg-slate-800/40">
                    <td className="py-1.5 pr-3 font-medium text-white">{d.district_name}</td>
                    <td className="py-1.5 pr-2 font-mono font-bold text-rose-400">{d.compound_nexus_index}</td>
                    <td className="py-1.5 pr-2 font-mono text-amber-300">{d.tail_dependence_lm}x</td>
                    <td className="py-1.5 pr-2 font-mono">{(d.p_joint_heat_dry_hist * 100).toFixed(2)}%</td>
                    <td className="py-1.5 pr-2 font-mono text-emerald-300">{d.agricultural_stress_index}</td>
                    <td className="py-1.5 pr-2 font-mono text-orange-300">{d.industrial_vuln_index ?? '—'}</td>
                    <td className="py-1.5 pr-2 font-mono text-cyan-300">{d.shared_water_stress_combined}</td>
                    <td className="py-1.5 text-[11px] text-slate-300">{d.risk_tier}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 5. ADAPTATION SIMULATOR */}
      {subTab === 'adaptation' && (
        <div className="space-y-6">
          <div className="p-4 rounded-2xl bg-indigo-500/5 border border-indigo-500/20 text-xs text-indigo-200 flex items-start gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5 text-indigo-400" />
            <span>
              <strong>Counterfactual Sensitivity Scope:</strong> {simResult?.scenario_type || 'Hypothetical Sensitivity & Adaptation Scenario (Not a Guaranteed Real-World Prediction)'}.
            </span>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Parameter Sliders */}
            <div className="p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-4 text-xs">
              <h2 className="text-sm font-bold text-white">Scenario &amp; Policy Controls</h2>
              <div>
                <div className="flex justify-between mb-1"><span>Warming Stress (+ΔT)</span><span className="font-mono text-rose-300">+{tempDeltaC}°C</span></div>
                <input type="range" min="0" max="3.5" step="0.5" value={tempDeltaC} onChange={(e) => setTempDeltaC(parseFloat(e.target.value))} className="w-full accent-rose-500" />
              </div>
              <div>
                <div className="flex justify-between mb-1"><span>Monsoon Rainfall Change</span><span className="font-mono text-amber-300">{rainDeltaPct}%</span></div>
                <input type="range" min="-35" max="15" step="5" value={rainDeltaPct} onChange={(e) => setRainDeltaPct(parseFloat(e.target.value))} className="w-full accent-amber-500" />
              </div>
              <div>
                <div className="flex justify-between mb-1"><span>Soil Moisture Deficit</span><span className="font-mono text-amber-300">{soilStressPct}%</span></div>
                <input type="range" min="-30" max="10" step="5" value={soilStressPct} onChange={(e) => setSoilStressPct(parseFloat(e.target.value))} className="w-full accent-amber-500" />
              </div>
              <div>
                <div className="flex justify-between mb-1"><span>Irrigation Efficiency Gain (SRI/AWD)</span><span className="font-mono text-emerald-300">+{irrEffPct}%</span></div>
                <input type="range" min="0" max="40" step="5" value={irrEffPct} onChange={(e) => setIrrEffPct(parseFloat(e.target.value))} className="w-full accent-emerald-500" />
              </div>
              <div>
                <div className="flex justify-between mb-1"><span>Industrial Water Recycling (ZLD)</span><span className="font-mono text-cyan-300">+{indRecPct}%</span></div>
                <input type="range" min="0" max="45" step="5" value={indRecPct} onChange={(e) => setIndRecPct(parseFloat(e.target.value))} className="w-full accent-cyan-500" />
              </div>
              <div>
                <div className="flex justify-between mb-1"><span>Reservoir Carryover Factor</span><span className="font-mono text-blue-300">{resFactor}x</span></div>
                <input type="range" min="0.75" max="1.15" step="0.05" value={resFactor} onChange={(e) => setResFactor(parseFloat(e.target.value))} className="w-full accent-blue-500" />
              </div>
              <button
                onClick={() => runAdaptation({
                  tempDeltaC,
                  rainDeltaPct,
                  soilMoistureStressPct: soilStressPct,
                  irrigationEfficiencyGainPct: irrEffPct,
                  industrialRecyclingGainPct: indRecPct,
                  reservoirStorageFactor: resFactor,
                })}
                disabled={simLoading}
                className="w-full py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold flex items-center justify-center gap-2 transition-colors cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${simLoading ? 'animate-spin' : ''}`} />
                {simLoading ? 'Simulating...' : 'Run Adaptation Scenario'}
              </button>
            </div>

            {/* Simulation Output Chart & Corridor Comparison */}
            <div className="lg:col-span-2 p-5 rounded-3xl bg-slate-900/80 border border-slate-800 space-y-4">
              {simResult && (
                <>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                    <div className="p-3 rounded-xl bg-slate-800/70">
                      <div className="text-slate-400">Baseline Compound</div>
                      <div className="text-lg font-bold text-slate-200">{simResult.statewide_summary.baseline_compound_risk}</div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-800/70">
                      <div className="text-slate-400">Unmitigated Shock</div>
                      <div className="text-lg font-bold text-rose-400">{simResult.statewide_summary.unmitigated_compound_risk}</div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-800/70">
                      <div className="text-slate-400">Adapted Outcome</div>
                      <div className="text-lg font-bold text-emerald-400">{simResult.statewide_summary.adapted_compound_risk}</div>
                    </div>
                    <div className="p-3 rounded-xl bg-slate-800/70">
                      <div className="text-slate-400">Net Risk Mitigation</div>
                      <div className="text-lg font-bold text-cyan-300">-{simResult.statewide_summary.compound_risk_mitigation_pts} pts</div>
                    </div>
                  </div>

                  <div className="h-[260px]">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={simResult.priority_corridors_comparison || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="district_name" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                        <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                        <Legend />
                        <Bar dataKey="baseline_compound_risk" name="Baseline" fill="#64748b" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="unmitigated_compound_risk" name="Unmitigated Shock" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="adapted_compound_risk" name="With Agri+Ind Adaptation" fill="#10b981" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default NexusPage;
