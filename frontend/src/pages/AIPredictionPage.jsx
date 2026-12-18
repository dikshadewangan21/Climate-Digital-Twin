import React, { useState, useEffect, useCallback } from 'react';
import { LoadingState } from '../components/Common/LoadingState';
import { ErrorState } from '../components/Common/ErrorState';
import { FreshnessMetadataBar } from '../components/Common/DataFreshnessBadge';
import { ForecastConfidencePanel } from '../components/Forecast/ForecastConfidencePanel';
import {
  getNextDayAIPrediction,
  getModelMetrics,
  getDistrictForecast,
  getProbabilisticForecast,
  getDistrictExplainability,
  getVerificationRainfallRegimes,
} from '../services/api';
import {
  BrainCircuit,
  Sparkles,
  CheckCircle2,
  TrendingUp,
  Flame,
  ShieldCheck,
} from 'lucide-react';
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';

const MODEL_OPTIONS = [
  { id: 'st_gnn_lstm', label: 'ST-GNN + LSTM (Proposed + CQR)' },
  { id: 'climate_lstm', label: 'ClimateLSTM (Chronological)' },
  { id: 'gru', label: 'GRU Benchmark' },
  { id: 'xgboost', label: 'XGBoost Benchmark' },
];

export const AIPredictionPage = ({
  districts = [],
  activeDistrict,
  setActiveDistrict,
}) => {
  const currentDistrict = activeDistrict || districts[0] || { id: 'raipur', name: 'Raipur' };

  const [selectedModel, setSelectedModel] = useState('st_gnn_lstm');
  const [aiData, setAiData] = useState(null);
  const [modelMetrics, setModelMetrics] = useState(null);
  const [forecastData, setForecastData] = useState(null);
  const [probForecast, setProbForecast] = useState(null);
  const [localXai, setLocalXai] = useState(null);
  const [rainRegimes, setRainRegimes] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchAIData = useCallback(async () => {
    if (!currentDistrict?.id) return;
    setLoading(true);
    setError(null);

    try {
      const [aiRes, metricsRes, fRes, pRes, xaiRes, rrRes] = await Promise.all([
        getNextDayAIPrediction(currentDistrict.id),
        getModelMetrics(),
        getDistrictForecast(currentDistrict.id, 7),
        getProbabilisticForecast(currentDistrict.id, selectedModel),
        getDistrictExplainability(currentDistrict.id, 'temperature_2m_max', 1),
        getVerificationRainfallRegimes(),
      ]);

      if (aiRes.success && aiRes.data) {
        setAiData(aiRes.data);
      } else {
        setError(aiRes.error || 'Weather forecast currently unavailable.');
      }

      if (metricsRes.success && metricsRes.data) setModelMetrics(metricsRes.data);
      if (fRes.success && fRes.data) setForecastData(fRes.data);
      if (pRes.success && pRes.data) setProbForecast(pRes.data);
      if (xaiRes.success && xaiRes.data) setLocalXai(xaiRes.data);
      if (rrRes.success && rrRes.data) setRainRegimes(rrRes.data);
    } catch (err) {
      console.error('AI Page error:', err);
      setError('Failed to compute neural network inference.');
    } finally {
      setLoading(false);
    }
  }, [currentDistrict?.id, selectedModel]);

  useEffect(() => {
    fetchAIData();
  }, [fetchAIData]);

  const pred = aiData?.prediction || {};
  const horizons = probForecast?.horizons || [];
  const h1 = horizons[0] || null;

  const compChartData = [];
  if (forecastData?.forecast) {
    forecastData.forecast.forEach((f, idx) => {
      compChartData.push({
        day: f.day_label || `Day ${idx + 1}`,
        predictedTemp: f.temperature_c,
        predictedRain: f.rainfall_mm,
        humidity: f.humidity,
      });
    });
  }

  const horizonChartData = horizons.map((h) => ({
    horizon: `${h.horizon_days}d (${h.target_date?.slice(5)})`,
    p10: h.temperature_max_c?.p10,
    p50: h.temperature_max_c?.p50,
    p90: h.temperature_max_c?.p90,
    rainP50: h.rainfall_mm?.p50,
    rainP90: h.rainfall_mm?.p90,
  }));

  return (
    <div className="space-y-6 animate-in fade-in duration-300 pb-12">
      <FreshnessMetadataBar
        freshness={probForecast?.data_freshness || {
          source: probForecast?.data_source || aiData?.source || 'ST-GNN + LSTM Quantile Forecaster',
          data_type: 'forecast',
          observed_at: probForecast?.observed_at,
          retrieved_at_utc: probForecast?.retrieved_at_utc,
          soil_moisture_date: probForecast?.soil_moisture_observed_date,
          fallback_used: probForecast?.fallback_used,
        }}
        status="FORECAST"
        updateFrequency="On-demand + 30 min sync"
        compact
      />
      {/* AI Header Banner */}
      <div className="p-6 rounded-3xl bg-gradient-to-r from-cyan-950/80 via-slate-900 to-blue-950/70 border border-cyan-500/30 space-y-4 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-semibold">
              <BrainCircuit className="w-3.5 h-3.5 text-cyan-400" />
              <span>UNCERTAINTY-AWARE SPATIO-TEMPORAL FORECAST</span>
            </div>
            <h1 className="text-2xl font-black text-white font-heading tracking-tight">
              AI Weather Forecast — {currentDistrict.name}
            </h1>
            <p className="text-xs text-slate-300">
              Multi-horizon (1, 3, 5, 7-day) forecast with Conformalized Quantile Regression (P10 / P50 / P90) and model explainability.
            </p>
          </div>

          {/* Model & District Selectors */}
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Select Forecasting Model"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-950 border border-cyan-500/40 text-xs font-semibold text-cyan-300 focus:outline-none"
            >
              {MODEL_OPTIONS.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>

            {districts.length > 0 && setActiveDistrict && (
              <select
                aria-label="Select District"
                value={currentDistrict.id}
                onChange={(e) => {
                  const found = districts.find((d) => d.id === e.target.value);
                  if (found) setActiveDistrict(found);
                }}
                className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-xs font-semibold text-slate-200 focus:outline-none"
              >
                {districts.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            )}
          </div>
        </div>

        {/* Real Measured Specs */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-cyan-500/20 text-xs">
          <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">ACTIVE MODEL</span>
            <span className="text-slate-200 font-bold">{MODEL_OPTIONS.find((m) => m.id === selectedModel)?.label}</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">MEASURED TEST Tmax MAE</span>
            <span className="text-cyan-300 font-bold font-mono">
              {modelMetrics?.mae ? `${modelMetrics.mae}°C` : 'Calibrated'}
            </span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">HISTORICAL ARCHIVE</span>
            <span className="text-blue-300 font-bold">
              {(modelMetrics?.total_samples || 120549).toLocaleString()} Records
            </span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">UNCERTAINTY METHOD</span>
            <span className="text-emerald-400 font-bold">CQR P10–P90 (80%)</span>
          </div>
        </div>
      </div>

      {loading ? (
        <LoadingState message="Computing ST-GNN+LSTM probabilistic forecast & explanations..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchAIData} />
      ) : (
        <div className="space-y-6">
          {/* Probabilistic 1, 3, 5, 7-Day Quantile Horizon Cards */}
          {horizons.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-white uppercase tracking-wider font-heading flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <span>Probabilistic 1, 3, 5 & 7-Day Forecast (P10 / P50 / P90)</span>
                </h3>
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-emerald-950 border border-emerald-500/30 text-emerald-300 font-mono">
                  Conformal Calibrated
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {horizons.map((h) => (
                  <div key={h.horizon_days} className="p-4 sm:p-5 rounded-2xl bg-slate-900/90 border border-slate-800 hover:border-cyan-500/35 transition-colors space-y-3 shadow-md">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-cyan-300">+{h.horizon_days} Day · <span className="text-slate-400 font-normal">{h.target_date}</span></span>
                      <span className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-full bg-rose-950/70 border border-rose-500/30 text-rose-300 font-mono metric-num">
                        <Flame className="w-3 h-3" />
                        HW {Math.round((h.heatwave_probability || 0) * 100)}%
                      </span>
                    </div>

                    <div className="space-y-1.5">
                      <span className="text-[11px] uppercase tracking-wider text-slate-400">Predicted Max Temp (P50)</span>
                      <div className="text-2xl sm:text-3xl font-black text-white font-heading metric-num">
                        {h.temperature_max_c?.p50}°C
                      </div>
                      <div className="flex items-center justify-between text-[11px] font-mono metric-num text-slate-300">
                        <span className="text-cyan-300">P10: {h.temperature_max_c?.p10}°</span>
                        <span className="text-slate-500">80% Band</span>
                        <span className="text-amber-300">P90: {h.temperature_max_c?.p90}°</span>
                      </div>
                      <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden flex items-center">
                        <div className="h-full w-full bg-gradient-to-r from-cyan-400 via-emerald-400 to-amber-400 opacity-85" />
                      </div>
                    </div>

                    <div className="pt-2.5 border-t border-slate-800/80 grid grid-cols-2 gap-2 text-[11px]">
                      <div>
                        <span className="text-slate-400 block">Rain (P50 / P90)</span>
                        <span className="font-mono metric-num text-sky-300 font-bold">
                          {h.rainfall_mm?.p50} / {h.rainfall_mm?.p90} mm
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400 block">Soil Moisture</span>
                        <span className="font-mono metric-num text-emerald-300 font-bold">
                          {h.soil_moisture_m3m3?.p50} m³/m³
                        </span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Quantile Interval Chart + Local Explainability */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-cyan-400" />
                  <span>P10–P90 Tmax Uncertainty Band (1–7 Days)</span>
                </h3>
              </div>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={horizonChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="horizon" stroke="#64748b" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" stroke="#64748b" tick={{ fontSize: 11 }} unit="°C" domain={['auto', 'auto']} />
                    <YAxis yAxisId="right" orientation="right" stroke="#64748b" tick={{ fontSize: 11 }} unit="mm" />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px', fontSize: '11px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Area yAxisId="left" type="monotone" dataKey="p90" name="Tmax P90 (°C)" stroke="#38bdf8" fill="#0284c7" fillOpacity={0.18} />
                    <Line yAxisId="left" type="monotone" dataKey="p50" name="Tmax P50 (°C)" stroke="#22d3ee" strokeWidth={2.5} dot={{ r: 4 }} />
                    <Line yAxisId="left" type="monotone" dataKey="p10" name="Tmax P10 (°C)" stroke="#7dd3fc" strokeDasharray="4 4" />
                    <Bar yAxisId="right" dataKey="rainP50" name="Rain P50 (mm)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-5 p-5 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-amber-400" />
                <span>Local Forecast Drivers ({currentDistrict.name})</span>
              </h3>
              <p className="text-[11px] text-slate-400">
                Integrated Gradients attributions explaining tomorrow&apos;s Tmax prediction relative to training climatology:
              </p>
              <div className="space-y-2">
                {(localXai?.top_drivers || []).map((drv) => (
                  <div key={drv.feature} className="p-2.5 rounded-xl bg-slate-950 border border-slate-800 flex items-center justify-between text-xs">
                    <span className="text-slate-200 font-medium">{drv.label}</span>
                    <span className={`font-mono font-bold ${drv.contribution >= 0 ? 'text-rose-300' : 'text-cyan-300'}`}>
                      {drv.contribution >= 0 ? `+${drv.contribution}` : drv.contribution}°C
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <ForecastConfidencePanel probForecast={probForecast} rainRegimesData={rainRegimes} />

          {/* Preserved Legacy 24h & 7-Day ClimateLSTM Details */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider font-heading flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-cyan-400" />
                <span>ClimateLSTM v2 24-Hour Detail & 7-Day Rollout</span>
              </h3>
              <span className="text-xs text-slate-400 font-mono">
                {h1 ? `ST-GNN+LSTM Next-Day Tmax: ${h1.temperature_max_c?.p50}°C` : ''}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400 font-medium">Mean Temperature</span>
                <div className="text-2xl font-black text-white font-heading">{pred.temperature_2m_mean ?? '--'}°C</div>
              </div>
              <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400 font-medium">Precipitation Sum</span>
                <div className="text-2xl font-black text-blue-400 font-heading">{pred.precipitation_sum ?? '--'} mm</div>
              </div>
              <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400 font-medium">Temperature Bounds</span>
                <div className="text-lg font-bold text-slate-200 font-heading">{pred.temperature_2m_min}° / {pred.temperature_2m_max}°C</div>
              </div>
              <div className="p-4 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-1">
                <span className="text-xs text-slate-400 font-medium">Relative Humidity</span>
                <div className="text-2xl font-black text-cyan-300 font-heading">{pred.relative_humidity_2m_mean ?? '--'}%</div>
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-slate-900/80 border border-slate-800">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={compChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="day" stroke="#64748b" tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="left" stroke="#64748b" tick={{ fontSize: 11 }} unit="°C" />
                    <YAxis yAxisId="right" orientation="right" stroke="#64748b" tick={{ fontSize: 11 }} unit="mm" />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px', fontSize: '11px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px', paddingTop: '8px' }} />
                    <Line yAxisId="left" type="monotone" dataKey="predictedTemp" name="ClimateLSTM Mean Temp (°C)" stroke="#38bdf8" strokeWidth={2} dot={{ r: 4 }} />
                    <Bar yAxisId="right" dataKey="predictedRain" name="ClimateLSTM Rain (mm)" fill="#0284c7" radius={[4, 4, 0, 0]} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default AIPredictionPage;
