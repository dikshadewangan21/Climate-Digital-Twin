import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Globe2,
  Layers,
  Play,
  Pause,
  Mountain,
  Factory,
  Columns2,
  Compass,
  Clock,
  Activity,
  ShieldCheck,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from 'recharts';
import {
  getTwin3DGeoJson,
  getTwin3DState,
  getTwin3DDistrictDetail,
  getProvenanceQualitySummary,
} from '../services/api';
import { ClimateMap3D } from '../components/DigitalTwin/ClimateMap3D';
import { DataFreshnessBadge, FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';

const LAYER_ORDER = [
  'temperature',
  'rainfall',
  'humidity',
  'soil_moisture',
  'heat_stress',
  'compound_risk',
  'ai_predicted_temp',
  'ai_predicted_rain',
  'uncertainty',
];

export const ClimateMap3DPage = ({ activeDistrict }) => {
  const [geoBundle, setGeoBundle] = useState(null);
  const [twinState, setTwinState] = useState(null);
  const [qualitySummary, setQualitySummary] = useState(null);
  const [qualityOverlay, setQualityOverlay] = useState(false);
  const [selectedId, setSelectedId] = useState(activeDistrict?.id || 'raipur');
  const [compareMode, setCompareMode] = useState(false);
  const [compareId, setCompareId] = useState('korba');

  const [activeLayer, setActiveLayer] = useState('temperature');
  const [timelineIdx, setTimelineIdx] = useState(-1); // resolved to 'live_now' once state loads
  const [isPlaying, setIsPlaying] = useState(false);

  const [showTerrain, setShowTerrain] = useState(true);
  const [showFacilities, setShowFacilities] = useState(true);
  const [heightExaggeration, setHeightExaggeration] = useState(1.0);
  const [cameraPreset, setCameraPreset] = useState({ id: 'iso', seq: 0 });

  const [detailPrimary, setDetailPrimary] = useState(null);
  const [detailCompare, setDetailCompare] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const qualityByDistrict = useMemo(() => {
    const out = {};
    (qualitySummary?.districts || []).forEach((r) => {
      if (r?.district_id) out[r.district_id] = r;
    });
    return out;
  }, [qualitySummary]);

  // Initial load: static 33-district GeoJSON + Copernicus DEM + Live 3D State
  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError(null);
    const [geoRes, stateRes, qualRes] = await Promise.all([
      getTwin3DGeoJson(),
      getTwin3DState({ mode: 'live', horizon: 1 }),
      getProvenanceQualitySummary(),
    ]);
    if (!geoRes.success && !stateRes.success) {
      setError(stateRes.error || 'Unable to load 3D Digital Twin backend data.');
      setLoading(false);
      return;
    }
    if (geoRes.success) setGeoBundle(geoRes.data);
    if (qualRes.success) setQualitySummary(qualRes.data);
    if (stateRes.success) {
      setTwinState(stateRes.data);
      const tl = stateRes.data?.timeline || [];
      const livePos = tl.findIndex((t) => t.id === 'live_now');
      setTimelineIdx(livePos >= 0 ? livePos : Math.max(0, tl.length - 5));
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  // Fetch deep district inspector details when selected/compare district changes
  useEffect(() => {
    let active = true;
    getTwin3DDistrictDetail(selectedId).then((res) => {
      if (active && res.success) setDetailPrimary(res.data);
    });
    return () => { active = false; };
  }, [selectedId]);

  useEffect(() => {
    if (!compareMode || !compareId) return undefined;
    let active = true;
    getTwin3DDistrictDetail(compareId).then((res) => {
      if (active && res.success) setDetailCompare(res.data);
    });
    return () => { active = false; };
  }, [compareMode, compareId]);

  const timeline = useMemo(() => twinState?.timeline || [], [twinState]);
  const activeStep = useMemo(() => (
    timeline[timelineIdx] || { id: 'live_now', mode: 'live', label: 'Live Now', kind: 'Live Observation' }
  ), [timeline, timelineIdx]);

  // Fetch backend state for selected timeline step when scrubbed
  const handleSelectTimelineStep = useCallback(async (idx) => {
    setTimelineIdx(idx);
    const step = timeline[idx];
    if (!step) return;
    const res = await getTwin3DState({
      mode: step.mode,
      historyDate: step.history_date || null,
      horizon: step.horizon || 1,
    });
    if (res.success) setTwinState(res.data);
  }, [timeline]);

  // Timeline playback animation
  useEffect(() => {
    if (!isPlaying || timeline.length === 0) return undefined;
    const timer = setInterval(() => {
      setTimelineIdx((prev) => {
        const next = (prev + 1) % timeline.length;
        const step = timeline[next];
        if (step) {
          getTwin3DState({
            mode: step.mode,
            historyDate: step.history_date || null,
            horizon: step.horizon || 1,
          }).then((res) => {
            if (res.success) setTwinState(res.data);
          });
        }
        return next;
      });
    }, 2400);
    return () => clearInterval(timer);
  }, [isPlaying, timeline]);

  const handleMapDistrictClick = useCallback((did) => {
    if (compareMode && did !== selectedId) {
      setCompareId(did);
    } else {
      setSelectedId(did);
    }
  }, [compareMode, selectedId]);

  const layersCatalog = twinState?.layers_catalog || {};
  const activeLayerMeta = layersCatalog[activeLayer] || {
    id: activeLayer,
    label: activeLayer,
    unit: '',
    domain: [0, 50],
    colors: ['#1e3a8a', '#0284c7', '#10b981', '#f59e0b', '#dc2626'],
    description: '',
  };
  const activeLayerFreshness = twinState?.layer_freshness?.[activeLayer] || {
    source: 'ClimateTwin 3D Backend',
    data_type: activeStep.mode === 'forecast' ? 'forecast' : activeStep.mode === 'history' ? 'historical' : 'live_observation',
    observed_at: activeStep.label,
    is_live: activeStep.mode === 'live' && twinState?.live_districts === 33,
    is_stale: (twinState?.fallback_districts || 0) > 0,
    fallback_used: (twinState?.fallback_districts || 0) > 0,
  };

  if (loading) return <LoadingState message="Initializing WebGL 3D Chhattisgarh Digital Twin & Copernicus DEM terrain..." />;
  if (error) return <ErrorState message={error} onRetry={loadInitial} />;

  const districtsList = twinState?.districts || [];
  const primaryRow = districtsList.find((d) => d.district_id === selectedId) || districtsList[0];
  const compareRow = districtsList.find((d) => d.district_id === compareId);

  return (
    <div className="space-y-5 pb-12 animate-in fade-in duration-300">
      {/* Page Header */}
      <div className="p-5 rounded-3xl bg-gradient-to-r from-slate-900 via-cyan-950/50 to-indigo-950/50 border border-cyan-500/30 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-semibold">
            <Globe2 className="w-3.5 h-3.5" />
            <span>3D CHHATTISGARH CLIMATE DIGITAL TWIN (MAPLIBRE GL WEBGL2 + COPERNICUS DEM GLO-90)</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold text-white tracking-tight">
            Interactive 33-District 3D Terrain & Spatio-Temporal Climate Explorer
          </h1>
          <p className="text-xs text-slate-300 max-w-3xl">
            Boundaries clip the OpenStreetMap state silhouette cleanly across all 33 modern districts with real 90m Copernicus DEM relief.
            Toggle 9 live, satellite/reanalysis, compound-risk, and AI forecast layers across time.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <button
            onClick={() => setCompareMode((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border transition-colors flex items-center gap-1.5 cursor-pointer ${
              compareMode
                ? 'bg-amber-500/20 border-amber-400/50 text-amber-200'
                : 'bg-slate-800/80 border-slate-700 text-slate-300 hover:text-white'
            }`}
          >
            <Columns2 className="w-3.5 h-3.5" />
            {compareMode ? '2-District Compare: ON' : 'Compare 2 Districts'}
          </button>
          <button
            onClick={() => setShowTerrain((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border transition-colors flex items-center gap-1.5 cursor-pointer ${
              showTerrain
                ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                : 'bg-slate-800/80 border-slate-700 text-slate-400'
            }`}
          >
            <Mountain className="w-3.5 h-3.5" />
            Terrain Relief
          </button>
          <button
            onClick={() => setShowFacilities((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border transition-colors flex items-center gap-1.5 cursor-pointer ${
              showFacilities
                ? 'bg-orange-500/15 border-orange-500/40 text-orange-200'
                : 'bg-slate-800/80 border-slate-700 text-slate-400'
            }`}
          >
            <Factory className="w-3.5 h-3.5" />
            16 Industrial Sites
          </button>
          <button
            onClick={() => setQualityOverlay((v) => !v)}
            className={`px-3 py-2 rounded-xl text-xs font-semibold border transition-colors flex items-center gap-1.5 cursor-pointer ${
              qualityOverlay
                ? 'bg-emerald-500/20 border-emerald-400/60 text-emerald-200 shadow-lg shadow-emerald-500/10'
                : 'bg-slate-800/80 border-slate-700 text-slate-300 hover:text-white'
            }`}
          >
            <ShieldCheck className="w-3.5 h-3.5" />
            {qualityOverlay ? 'Quality Overlay: ON' : 'Data-Quality Overlay'}
          </button>
        </div>
      </div>

      {/* Layer Selector Bar */}
      <div className="p-4 sm:p-5 rounded-2xl bg-slate-900/90 border border-slate-800/90 shadow-lg space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-200">
            <Layers className="w-4 h-4 text-cyan-400" />
            <span>3D Climate &amp; Risk Layers (9 Fields)</span>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-400 bg-slate-950/70 px-3 py-1.5 rounded-xl border border-slate-800">
            <span>Extrusion Scale: <strong className="text-white font-mono metric-num">{heightExaggeration.toFixed(1)}x</strong></span>
            <input
              type="range"
              min="0.4"
              max="2.0"
              step="0.2"
              value={heightExaggeration}
              onChange={(e) => setHeightExaggeration(Number(e.target.value))}
              className="w-24 accent-cyan-400 cursor-pointer"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {LAYER_ORDER.map((key) => {
            const meta = layersCatalog[key];
            if (!meta) return null;
            const active = activeLayer === key;
            return (
              <button
                key={key}
                onClick={() => setActiveLayer(key)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
                  active
                    ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200 shadow-sm shadow-cyan-500/20'
                    : 'bg-slate-950/70 border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
                }`}
              >
                {meta.label} <span className="opacity-65 font-mono">({meta.unit.split(' ')[0]})</span>
              </button>
            );
          })}
        </div>

        <FreshnessMetadataBar
          freshness={activeLayerFreshness}
          extraNote={`${activeLayerMeta.description} • Coverage: ${twinState?.live_districts ?? 0}/33 live districts (${twinState?.fallback_districts ?? 0} fallback)`}
        />
      </div>

      {/* Main 3D Map + Scientific Inspector Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5">
        {/* Left 8 cols: 3D WebGL Map + Camera Bar + Timeline */}
        <div className="xl:col-span-8 space-y-4">
          <div className="p-2.5 rounded-2xl bg-slate-900/95 border border-slate-800/90 shadow-xl space-y-2.5">
            {/* Floating Glass Camera Presets & Legend Row */}
            <div className="flex flex-wrap items-center justify-between gap-3 px-3 py-2 rounded-xl bg-slate-950/75 backdrop-blur-md border border-slate-800/80">
              <div className="flex flex-wrap items-center gap-1.5">
                <Compass className="w-3.5 h-3.5 text-cyan-400 mr-1" />
                {[
                  { id: 'iso', label: '3D Isometric' },
                  { id: 'top', label: '2D Top-Down' },
                  { id: 'north', label: 'Northern Hills' },
                  { id: 'south', label: 'Bastar Plateau' },
                ].map((cam) => (
                  <button
                    key={cam.id}
                    onClick={() => setCameraPreset((p) => ({ id: cam.id, seq: (p?.seq || 0) + 1 }))}
                    className="px-2.5 py-1 rounded-lg bg-slate-800/90 hover:bg-slate-700 text-[11px] font-medium text-slate-200 border border-slate-700/60 transition-colors cursor-pointer"
                  >
                    {cam.label}
                  </button>
                ))}
              </div>

              {/* Color Scale Legend */}
              {qualityOverlay ? (
                <div className="flex flex-wrap items-center gap-2.5 text-[11px] text-slate-300">
                  <span className="font-semibold text-emerald-300">Quality Grade:</span>
                  <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-emerald-500 inline-block" /> A</span>
                  <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-sky-500 inline-block" /> B</span>
                  <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-amber-500 inline-block" /> C (Lower/Sparse)</span>
                  <span className="inline-flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-rose-500 inline-block" /> D</span>
                </div>
              ) : (
                <div className="flex items-center gap-2 text-[11px] text-slate-300">
                  <span className="font-mono metric-num text-slate-400">{activeLayerMeta.domain?.[0]}</span>
                  <div
                    className="w-28 h-2.5 rounded-full border border-slate-700"
                    style={{
                      background: `linear-gradient(to right, ${(activeLayerMeta.colors || []).join(', ')})`,
                    }}
                  />
                  <span className="font-mono metric-num text-slate-400">
                    {activeLayerMeta.domain?.[1]} {activeLayerMeta.unit}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[10px] text-slate-400 ml-1">
                    <span className="w-2.5 h-2.5 rounded-sm bg-slate-600 inline-block" /> Unavailable
                  </span>
                </div>
              )}
            </div>

            <ClimateMap3D
              geojson33={geoBundle?.districts_geojson}
              terrainMeshGeoJson={geoBundle?.terrain_mesh_geojson}
              facilitiesGeoJson={geoBundle?.facilities_geojson}
              districtsState={districtsList}
              activeLayerMeta={activeLayerMeta}
              activeLayerKey={activeLayer}
              selectedDistrictId={selectedId}
              compareDistrictId={compareMode ? compareId : null}
              showTerrain={showTerrain}
              showFacilities={showFacilities}
              qualityOverlay={qualityOverlay}
              qualityByDistrict={qualityByDistrict}
              heightExaggeration={heightExaggeration}
              cameraPreset={cameraPreset}
              onSelectDistrict={handleMapDistrictClick}
            />
          </div>

          {/* Interactive Timeline Scrubber */}
          <div className="p-4 rounded-2xl bg-slate-900/90 border border-slate-800 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-white">
                <Clock className="w-4 h-4 text-cyan-400" />
                <span>Historical Observations & AI Forecast Timeline</span>
                <DataFreshnessBadge
                  freshness={activeLayerFreshness}
                  customLabel={`${activeStep.kind}: ${activeStep.label}`}
                />
              </div>
              <button
                onClick={() => setIsPlaying((p) => !p)}
                className="px-3 py-1 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-cyan-200 text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
              >
                {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                {isPlaying ? 'Pause Sweep' : 'Animate Timeline'}
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {timeline.map((step, idx) => {
                const active = idx === timelineIdx;
                const badgeStyle = step.mode === 'live'
                  ? 'border-emerald-500/40 text-emerald-300'
                  : step.mode === 'forecast'
                    ? 'border-indigo-500/40 text-indigo-300'
                    : 'border-slate-700 text-slate-300';
                return (
                  <button
                    key={step.id}
                    onClick={() => handleSelectTimelineStep(idx)}
                    className={`px-2.5 py-1.5 rounded-lg text-[11px] font-mono border transition-all cursor-pointer ${
                      active
                        ? 'bg-cyan-500 text-slate-950 font-bold border-cyan-300'
                        : `bg-slate-950/70 hover:bg-slate-800 ${badgeStyle}`
                    }`}
                  >
                    {step.label}
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right 4 cols: Clicked District Scientific Inspector OR 2-District Comparison */}
        <div className="xl:col-span-4 space-y-4">
          <div className="p-5 rounded-2xl bg-slate-900/90 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-cyan-400 font-semibold">
                  Selected District Telemetry
                </div>
                <h2 className="text-lg font-extrabold text-white">
                  {primaryRow?.name || 'Raipur'}
                </h2>
                <div className="text-xs text-slate-400">
                  {primaryRow?.zone_name} • <span className="font-mono text-slate-200">{primaryRow?.elevation_m ?? '--'} m ASL</span>
                </div>
              </div>
              <select
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-white"
              >
                {districtsList.map((d) => (
                  <option key={d.district_id} value={d.district_id}>{d.name}</option>
                ))}
              </select>
            </div>

            {primaryRow && (
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                  <div className="text-slate-400">Active Metric</div>
                  <div className="text-base font-bold font-mono text-cyan-300">
                    {primaryRow.layers?.[activeLayer] ?? 'Unavailable'}{' '}
                    <span className="text-[11px] font-normal text-slate-400">{activeLayerMeta.unit}</span>
                  </div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                  <div className="text-slate-400">Soil Moisture (0–7cm)</div>
                  <div className="text-base font-bold font-mono text-emerald-300">
                    {primaryRow.layers?.soil_moisture ?? 'N/A'} <span className="text-[11px]">m³/m³</span>
                  </div>
                  <div className="text-[10px] text-slate-500">Obs: {primaryRow.provenance?.soil_moisture_date || 'N/A'}</div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                  <div className="text-slate-400">Compound Risk</div>
                  <div className="text-base font-bold font-mono text-amber-300">
                    {primaryRow.layers?.compound_risk ?? 'N/A'} <span className="text-[11px]">/100</span>
                  </div>
                </div>
                <div className="p-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
                  <div className="text-slate-400">EnKF Updated Tmax</div>
                  <div className="text-base font-bold font-mono text-indigo-300">
                    {primaryRow.enkf_updated_tmax ?? 'Sync Pending'}{' '}
                    {primaryRow.enkf_correction_tmax !== null && primaryRow.enkf_correction_tmax !== undefined && (
                      <span className="text-[10px] text-slate-400">
                        ({primaryRow.enkf_correction_tmax >= 0 ? '+' : ''}{primaryRow.enkf_correction_tmax}°C)
                      </span>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* 7-Day Historical Trend */}
            {detailPrimary?.history_7d?.length > 0 && (
              <div className="space-y-1.5">
                <div className="text-xs font-semibold text-slate-300 flex items-center justify-between">
                  <span>Recent 7-Day Observed Tmax (°C)</span>
                  <span className="text-[10px] text-slate-500 font-mono">Open-Meteo Daily</span>
                </div>
                <div className="h-32 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={detailPrimary.history_7d}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="date" tickFormatter={(v) => String(v).slice(5)} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                      <YAxis domain={['auto', 'auto']} tick={{ fill: '#94a3b8', fontSize: 10 }} width={32} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                      <Area type="monotone" dataKey="tmax_c" name="Tmax (°C)" stroke="#38bdf8" fill="#0284c7" fillOpacity={0.25} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {/* ST-GNN+LSTM Multi-Horizon Probabilistic Forecast */}
            {detailPrimary?.forecast_horizons?.length > 0 && (
              <div className="space-y-1.5">
                <div className="text-xs font-semibold text-slate-300 flex items-center justify-between">
                  <span>ST-GNN+LSTM Forecast & CQR P10/P50/P90</span>
                  <span className="text-[10px] text-indigo-300 font-mono">1d–7d</span>
                </div>
                <div className="h-36 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={detailPrimary.forecast_horizons}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="horizon_days" tickFormatter={(v) => `+${v}d`} tick={{ fill: '#94a3b8', fontSize: 10 }} />
                      <YAxis domain={['auto', 'auto']} tick={{ fill: '#94a3b8', fontSize: 10 }} width={32} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 11 }} />
                      <Line type="monotone" dataKey="tmax_p90" name="P90 (°C)" stroke="#f59e0b" strokeDasharray="4 4" dot={{ r: 2 }} />
                      <Line type="monotone" dataKey="tmax_p50" name="P50 (°C)" stroke="#22d3ee" strokeWidth={2} dot={{ r: 3 }} />
                      <Line type="monotone" dataKey="tmax_p10" name="P10 (°C)" stroke="#60a5fa" strokeDasharray="4 4" dot={{ r: 2 }} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>

          {/* 2-District Side-by-Side Comparison Card */}
          {compareMode && compareRow && primaryRow && (
            <div className="p-4 rounded-2xl bg-slate-900/95 border border-amber-500/40 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-xs font-bold text-amber-300">
                  <Activity className="w-4 h-4" />
                  <span>2-District Comparison</span>
                </div>
                <select
                  value={compareId}
                  onChange={(e) => setCompareId(e.target.value)}
                  className="px-2 py-1 rounded-lg bg-slate-950 border border-slate-700 text-xs text-white"
                >
                  {districtsList.map((d) => (
                    <option key={d.district_id} value={d.district_id}>{d.name}</option>
                  ))}
                </select>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="text-slate-400 border-b border-slate-800">
                    <tr>
                      <th className="py-1.5">Metric</th>
                      <th className="py-1.5 text-cyan-300">{primaryRow.name}</th>
                      <th className="py-1.5 text-amber-300">{compareRow.name}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70 font-mono">
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">Elevation (DEM)</td>
                      <td>{primaryRow.elevation_m} m</td>
                      <td>{compareRow.elevation_m} m</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">Temperature</td>
                      <td>{primaryRow.layers.temperature ?? 'N/A'} °C</td>
                      <td>{compareRow.layers.temperature ?? 'N/A'} °C</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">Humidity</td>
                      <td>{primaryRow.layers.humidity ?? 'N/A'} %</td>
                      <td>{compareRow.layers.humidity ?? 'N/A'} %</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">Soil Moisture</td>
                      <td>{primaryRow.layers.soil_moisture ?? 'N/A'}</td>
                      <td>{compareRow.layers.soil_moisture ?? 'N/A'}</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">Compound Risk</td>
                      <td>{primaryRow.layers.compound_risk ?? 'N/A'}</td>
                      <td>{compareRow.layers.compound_risk ?? 'N/A'}</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">AI Tmax (P50)</td>
                      <td>{primaryRow.layers.ai_predicted_temp} °C</td>
                      <td>{compareRow.layers.ai_predicted_temp} °C</td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-400">CQR Width (P90-10)</td>
                      <td>±{(primaryRow.layers.uncertainty / 2).toFixed(2)} °C</td>
                      <td>±{(compareRow.layers.uncertainty / 2).toFixed(2)} °C</td>
                    </tr>
                    {detailCompare?.forecast_horizons?.[3] && detailPrimary?.forecast_horizons?.[3] && (
                      <tr>
                        <td className="py-1.5 font-sans text-slate-400">+7d Tmax Range</td>
                        <td>{detailPrimary.forecast_horizons[3].tmax_p10}–{detailPrimary.forecast_horizons[3].tmax_p90}°C</td>
                        <td>{detailCompare.forecast_horizons[3].tmax_p10}–{detailCompare.forecast_horizons[3].tmax_p90}°C</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ClimateMap3DPage;
