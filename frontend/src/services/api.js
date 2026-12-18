import axios from 'axios';

// API Base URL from environment variable or default to localhost:8000
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

/**
 * Check backend health status
 * Endpoint: GET /health
 */
export const getHealth = async () => {
  try {
    const response = await apiClient.get('/health');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/health):', error.message);
    return { success: false, error: error.message || 'Server connection failed' };
  }
};

/**
 * Fetch baseline prediction (backward compatibility)
 * Endpoint: GET /predict
 */
export const getPredict = async () => {
  try {
    const response = await apiClient.get('/predict');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/predict):', error.message);
    return { success: false, error: error.message || 'Prediction failed' };
  }
};

/**
 * Fetch 7-day auto-regressive prediction (backward compatibility)
 * Endpoint: GET /predict/7days
 */
export const get7DaysPredict = async () => {
  try {
    const response = await apiClient.get('/predict/7days');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/predict/7days):', error.message);
    return { success: false, error: error.message || '7-day forecast failed' };
  }
};

/**
 * Fetch all 33 districts telemetry & live climate state
 * Endpoint: GET /api/districts
 */
export const getDistricts = async () => {
  try {
    const response = await apiClient.get('/api/districts');
    const data = response.data?.districts || response.data;
    return { success: true, data };
  } catch (error) {
    console.error('API Error (/api/districts):', error.message);
    return { success: false, error: error.message || 'Unable to fetch district climate data' };
  }
};

/**
 * Fetch 7-day auto-regressive PyTorch LSTM forecast for a specific district
 * Endpoint: GET /api/forecast?district={district_id}&days={days}
 */
export const getDistrictForecast = async (districtId = 'raipur', days = 7) => {
  try {
    const response = await apiClient.get('/api/forecast', {
      params: { district: districtId, days }
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/api/forecast?district=${districtId}):`, error.message);
    return { success: false, error: error.message || 'Unable to generate district forecast' };
  }
};

/**
 * Fetch statewide risk alerts across all 33 districts
 * Endpoint: GET /api/alerts
 */
export const getAlerts = async () => {
  try {
    const response = await apiClient.get('/api/alerts');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/api/alerts):', error.message);
    return { success: false, error: error.message || 'Unable to fetch risk alerts' };
  }
};

/**
 * Simulate what-if climate perturbation scenario on backend
 * Endpoint: POST /api/scenario
 */
export const runScenarioSimulation = async (districtId = 'raipur', tempDeltaC = 2.0, rainDeltaPct = -20.0) => {
  try {
    const response = await apiClient.post('/api/scenario', {
      district_id: districtId,
      temp_delta_c: tempDeltaC,
      rain_delta_pct: rainDeltaPct
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/api/scenario):', error.message);
    return { success: false, error: error.message || 'Scenario calculation failed' };
  }
};

/**
 * Compare up to 3 districts side-by-side
 * Endpoint: GET /api/compare?districts=d1,d2,d3
 */
export const compareDistrictsApi = async (districtIds = ['raipur', 'bastar', 'surguja']) => {
  try {
    const idsString = Array.isArray(districtIds) ? districtIds.join(',') : districtIds;
    const response = await apiClient.get('/api/compare', {
      params: { districts: idsString }
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/api/compare):', error.message);
    return { success: false, error: error.message || 'District comparison failed' };
  }
};

/**
 * Fetch formal executive climate decision brief
 * Endpoint: GET /api/report?district={district_id}
 */
export const getDistrictReport = async (districtId = 'raipur') => {
  try {
    const response = await apiClient.get('/api/report', {
      params: { district: districtId }
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/api/report?district=${districtId}):`, error.message);
    return { success: false, error: error.message || 'Report generation failed' };
  }
};

/**
 * Fetch live AI model specs, parameters & training loss history
 * Endpoint: GET /api/model-metrics
 */
export const getModelMetrics = async () => {
  try {
    const response = await apiClient.get('/api/model-metrics');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/api/model-metrics):', error.message);
    return { success: false, error: error.message || 'Model metrics unavailable' };
  }
};

/**
 * Fetch real-time pilot territory metadata & IMD dataset stats
 * Endpoint: GET /api/pilot-info
 */
export const getPilotInfo = async () => {
  try {
    const response = await apiClient.get('/api/pilot-info');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/api/pilot-info):', error.message);
    return { success: false, error: error.message || 'Pilot metadata unavailable' };
  }
};

/**
 * Fetch list of all 33 districts and coordinates from native backend
 * Endpoint: GET /weather/locations
 */
export const getWeatherLocations = async () => {
  try {
    const response = await apiClient.get('/weather/locations');
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/weather/locations):', error.message);
    return { success: false, error: error.message || 'Weather locations unavailable' };
  }
};

/**
 * Fetch detailed live & 14-day timeline weather for a district
 * Endpoint: GET /weather/district/{district_id}
 */
export const getDistrictWeatherDetail = async (districtId = 'raipur') => {
  try {
    const response = await apiClient.get(`/weather/district/${districtId.toLowerCase()}`);
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/weather/district/${districtId}):`, error.message);
    return { success: false, error: error.message || 'Detailed district weather unavailable' };
  }
};

/**
 * Fetch multi-year historical ERA5-Land reanalysis daily rows
 * Endpoint: GET /climate/history/{district_id}?years={years}
 */
export const getClimateHistory = async (districtId = 'raipur', years = 5) => {
  try {
    const response = await apiClient.get(`/climate/history/${districtId.toLowerCase()}`, {
      params: { years }
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/climate/history/${districtId}):`, error.message);
    return { success: false, error: error.message || 'Climate history unavailable' };
  }
};

/**
 * Fetch multi-year climate summary & averages
 * Endpoint: GET /climate/summary/{district_id}?years={years}
 */
export const getClimateSummary = async (districtId = 'raipur', years = 5) => {
  try {
    const response = await apiClient.get(`/climate/summary/${districtId.toLowerCase()}`, {
      params: { years }
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/climate/summary/${districtId}):`, error.message);
    return { success: false, error: error.message || 'Climate summary unavailable' };
  }
};

/**
 * Fetch AI LSTM next-day prediction from native AI route
 * Endpoint: GET /ai/next-day/{district_id}
 */
export const getNextDayAIPrediction = async (districtId = 'raipur') => {
  try {
    const response = await apiClient.get(`/ai/next-day/${districtId.toLowerCase()}`);
    return { success: true, data: response.data };
  } catch (error) {
    console.error(`API Error (/ai/next-day/${districtId}):`, error.message);
    return { success: false, error: error.message || 'AI next-day prediction unavailable' };
  }
};

/**
 * Raw digital twin simulation endpoint
 * Endpoint: POST /simulate
 */
export const simulateClimateRaw = async (districtId = 'raipur', rainChangeMm = 0, tempChangeC = 0) => {
  try {
    const response = await apiClient.post('/simulate', {
      district_id: districtId.toLowerCase(),
      rainfall_change_mm: rainChangeMm,
      temperature_change_c: tempChangeC,
    });
    return { success: true, data: response.data };
  } catch (error) {
    console.error('API Error (/simulate):', error.message);
    return { success: false, error: error.message || 'Simulation calculation failed' };
  }
};

export const getResearchOverview = async () => {
  try {
    const response = await apiClient.get('/api/research/overview');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Research overview unavailable' };
  }
};

export const getResearchBenchmarks = async () => {
  try {
    const response = await apiClient.get('/api/research/benchmarks');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Research benchmarks unavailable' };
  }
};

export const getResearchUncertainty = async () => {
  try {
    const response = await apiClient.get('/api/research/uncertainty');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Uncertainty validation unavailable' };
  }
};

export const getResearchExplainability = async () => {
  try {
    const response = await apiClient.get('/api/research/explainability');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Explainability metrics unavailable' };
  }
};

export const getDistrictExplainability = async (districtId = 'raipur', target = 'temperature_2m_max', horizonDays = 1) => {
  try {
    const response = await apiClient.get(`/api/research/explainability/${districtId.toLowerCase()}`, {
      params: { target, horizon_days: horizonDays },
    });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Local district explanation unavailable' };
  }
};

export const getResearchGraph = async () => {
  try {
    const response = await apiClient.get('/api/research/graph');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Spatial graph unavailable' };
  }
};

export const getProbabilisticForecast = async (districtId = 'raipur', model = 'st_gnn_lstm') => {
  try {
    const response = await apiClient.get('/api/forecast/research', {
      params: { district: districtId.toLowerCase(), model },
      timeout: 30000,
    });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Probabilistic forecast unavailable' };
  }
};

export const getDigitalTwinState = async () => {
  try {
    const response = await apiClient.get('/api/digital-twin/state', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Digital twin state unavailable' };
  }
};

export const runDigitalTwinAssimilation = async () => {
  try {
    const response = await apiClient.post('/api/digital-twin/assimilate', {}, { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'EnKF assimilation failed' };
  }
};

export const getAssimilationEvaluation = async () => {
  try {
    const response = await apiClient.get('/api/digital-twin/assimilation-eval');
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Assimilation evaluation unavailable' };
  }
};

export const getExtremeRiskEvents = async () => {
  try {
    const response = await apiClient.get('/api/risk/extreme-events', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Extreme risk assessment unavailable' };
  }
};

export const runAdvancedScenario = async ({
  presetId = null,
  districtId = 'raipur',
  tempDeltaC = 2.0,
  rainDeltaPct = -20.0,
  soilMoistureDeltaPct = -15.0,
}) => {
  try {
    const response = await apiClient.post('/api/simulation/advanced', {
      preset_id: presetId,
      district_id: districtId,
      temp_delta_c: tempDeltaC,
      rain_delta_pct: rainDeltaPct,
      soil_moisture_delta_pct: soilMoistureDeltaPct,
    });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Advanced scenario simulation failed' };
  }
};

// Climate-Industry-Agriculture Nexus (Phase 2)
export const getNexusOverview = async () => {
  try {
    const response = await apiClient.get('/api/nexus/overview', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Nexus overview unavailable' };
  }
};

export const getNexusIndustrial = async () => {
  try {
    const response = await apiClient.get('/api/nexus/industrial', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Industrial vulnerability data unavailable' };
  }
};

export const getNexusAgricultural = async () => {
  try {
    const response = await apiClient.get('/api/nexus/agricultural', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Agricultural stress data unavailable' };
  }
};

export const getNexusWaterStress = async () => {
  try {
    const response = await apiClient.get('/api/nexus/water-stress', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Shared water stress data unavailable' };
  }
};

export const getNexusCompoundRisk = async () => {
  try {
    const response = await apiClient.get('/api/nexus/compound-risk', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Compound nexus risk data unavailable' };
  }
};

export const simulateNexusAdaptation = async ({
  tempDeltaC = 1.5,
  rainDeltaPct = -15.0,
  soilMoistureStressPct = -10.0,
  irrigationEfficiencyGainPct = 20.0,
  industrialRecyclingGainPct = 25.0,
  reservoirStorageFactor = 1.0,
}) => {
  try {
    const response = await apiClient.post('/api/nexus/adaptation/simulate', {
      temp_delta_c: tempDeltaC,
      rain_delta_pct: rainDeltaPct,
      soil_moisture_stress_pct: soilMoistureStressPct,
      irrigation_efficiency_gain_pct: irrigationEfficiencyGainPct,
      industrial_recycling_gain_pct: industrialRecyclingGainPct,
      reservoir_storage_factor: reservoirStorageFactor,
    }, { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Adaptation simulation failed' };
  }
};

export const getNexusExperiments = async () => {
  try {
    const response = await apiClient.get('/api/nexus/experiments', { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Nexus experiment outputs unavailable' };
  }
};

export const getDigitalTwinHistory = async (limit = 30) => {
  try {
    const response = await apiClient.get('/api/digital-twin/history', { params: { limit }, timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Digital Twin sync history unavailable' };
  }
};

export const getSyncStatus = async () => {
  try {
    const response = await apiClient.get('/api/sync/status', { timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Sync status unavailable' };
  }
};

export const triggerManualSync = async () => {
  try {
    const response = await apiClient.post('/api/sync/trigger', {}, { timeout: 60000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Manual sync failed' };
  }
};

export const getProviderHealth = async (limit = 20) => {
  try {
    const response = await apiClient.get('/api/health/providers', { params: { limit }, timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Provider health unavailable' };
  }
};

export const getVerificationSummary = async () => {
  try {
    const response = await apiClient.get('/api/verification/summary', { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Forecast verification summary unavailable' };
  }
};

export const getVerificationHistory = async (limit = 100, districtId = null) => {
  try {
    const response = await apiClient.get('/api/verification/history', {
      params: { limit, ...(districtId ? { district_id: districtId } : {}) },
      timeout: 20000,
    });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Forecast verification history unavailable' };
  }
};

export const getTwin3DGeoJson = async () => {
  try {
    const response = await apiClient.get('/api/twin3d/geojson', { timeout: 25000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || '3D GeoJSON & DEM geometry unavailable' };
  }
};

export const getTwin3DState = async ({ mode = 'live', historyDate = null, horizon = 1 } = {}) => {
  try {
    const params = { mode, horizon };
    if (historyDate) params.history_date = historyDate;
    const response = await apiClient.get('/api/twin3d/state', { params, timeout: 45000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || '3D Digital Twin state unavailable' };
  }
};

export const getTwin3DDistrictDetail = async (districtId = 'raipur') => {
  try {
    const response = await apiClient.get(`/api/twin3d/district/${districtId}`, { timeout: 25000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'District 3D inspection unavailable' };
  }
};

export const getDbHealth = async () => {
  try {
    const response = await apiClient.get('/api/admin/db-health', { timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Database health check failed' };
  }
};

export const getVerificationRainfallRegimes = async () => {
  try {
    const response = await apiClient.get('/api/verification/rainfall-regimes', { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Rainfall regime reliability unavailable' };
  }
};

export const triggerDbBackup = async (keepLast = 5) => {
  try {
    const response = await apiClient.post('/api/admin/db-backup', null, { params: { keep_last: keepLast }, timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Database backup failed' };
  }
};

export const getProvenanceQualitySummary = async () => {
  try {
    const response = await apiClient.get('/api/provenance/quality-summary', { timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Provenance quality summary unavailable' };
  }
};

export const getMitigationHubs = async () => {
  try {
    const response = await apiClient.get('/api/simulate/mitigation/hubs', { timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Industrial hubs unavailable' };
  }
};

export const simulateMitigation = async (payload) => {
  try {
    const response = await apiClient.post('/api/simulate/mitigation', payload, { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Mitigation simulation failed' };
  }
};

export const getDynamicVulnerability = async (weights = null) => {
  try {
    const response = weights
      ? await apiClient.post('/api/risk/dynamic-vulnerability', weights, { timeout: 20000 })
      : await apiClient.get('/api/risk/dynamic-vulnerability', { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Dynamic vulnerability analysis unavailable' };
  }
};

export const getLogisticsCorridors = async () => {
  try {
    const response = await apiClient.get('/api/logistics/corridors', { timeout: 20000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Corridor logistics risk unavailable' };
  }
};

export const getClimateTrendsSummary = async () => {
  try {
    const response = await apiClient.get('/api/analytics/trends/summary', { timeout: 25000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Climate trends summary unavailable' };
  }
};

export const getDistrictClimateTrends = async (districtId) => {
  try {
    const response = await apiClient.get(`/api/analytics/trends/${districtId}`, { timeout: 25000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'District climate trends unavailable' };
  }
};

export const getReplayEvents = async () => {
  try {
    const response = await apiClient.get('/api/replay/events', { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Extreme event replay catalog unavailable' };
  }
};

export const getReplayEventDetail = async (eventId) => {
  try {
    const response = await apiClient.get(`/api/replay/event/${eventId}`, { timeout: 30000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Event replay trace unavailable' };
  }
};

export const getVerificationDrift = async (params = {}) => {
  try {
    const response = await apiClient.get('/api/verification/drift', { params, timeout: 15000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Seasonal drift monitor unavailable' };
  }
};

export const downloadResearchExportBundle = async (format = 'markdown') => {
  try {
    const response = await apiClient.get('/api/research/export-bundle', {
      params: { format },
      responseType: 'blob',
      timeout: 45000,
    });
    const ext = format === 'markdown' ? 'md' : format;
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `climatetwin_research_bundle.${ext}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message || 'Research bundle download failed' };
  }
};

export const getCdssStateOverview = async () => {
  try {
    const response = await apiClient.get('/api/cdss/state-overview', { timeout: 60000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'Decision support overview unavailable' };
  }
};

export const getCdssDistrictBrief = async (districtId = 'raipur') => {
  try {
    const response = await apiClient.get(`/api/cdss/district/${districtId.toLowerCase()}`, { timeout: 60000 });
    return { success: true, data: response.data };
  } catch (error) {
    return { success: false, error: error.message || 'District decision brief unavailable' };
  }
};

export default {
  getCdssStateOverview,
  getCdssDistrictBrief,
  getHealth,
  getPredict,
  get7DaysPredict,
  getDistricts,
  getDistrictForecast,
  getAlerts,
  runScenarioSimulation,
  compareDistrictsApi,
  getDistrictReport,
  getModelMetrics,
  getPilotInfo,
  getWeatherLocations,
  getDistrictWeatherDetail,
  getClimateHistory,
  getClimateSummary,
  getNextDayAIPrediction,
  simulateClimateRaw,
  getResearchOverview,
  getResearchBenchmarks,
  getResearchUncertainty,
  getResearchExplainability,
  getDistrictExplainability,
  getResearchGraph,
  getProbabilisticForecast,
  getDigitalTwinState,
  runDigitalTwinAssimilation,
  getAssimilationEvaluation,
  getDigitalTwinHistory,
  getSyncStatus,
  triggerManualSync,
  getProviderHealth,
  getVerificationSummary,
  getVerificationHistory,
  getVerificationRainfallRegimes,
  getVerificationDrift,
  downloadResearchExportBundle,
  getProvenanceQualitySummary,
  getMitigationHubs,
  simulateMitigation,
  getDynamicVulnerability,
  getLogisticsCorridors,
  getClimateTrendsSummary,
  getDistrictClimateTrends,
  getReplayEvents,
  getReplayEventDetail,
  getTwin3DGeoJson,
  getTwin3DState,
  getTwin3DDistrictDetail,
  getDbHealth,
  triggerDbBackup,
  getExtremeRiskEvents,
  runAdvancedScenario,
  getNexusOverview,
  getNexusIndustrial,
  getNexusAgricultural,
  getNexusWaterStress,
  getNexusCompoundRisk,
  simulateNexusAdaptation,
  getNexusExperiments,
  API_BASE_URL,
};


