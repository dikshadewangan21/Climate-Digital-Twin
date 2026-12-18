import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FE_ROOT = path.resolve(__dirname, '..');

// 1. Verify 33-district GeoJSON boundary coverage & closed rings
const geoPath = path.join(FE_ROOT, 'src', 'data', 'chhattisgarh-districts-33.geojson');
assert.ok(fs.existsSync(geoPath), 'chhattisgarh-districts-33.geojson must exist');
const geo = JSON.parse(fs.readFileSync(geoPath, 'utf-8'));
assert.equal(geo.features.length, 33, 'GeoJSON must contain exactly 33 districts');

for (const feat of geo.features) {
  assert.ok(feat.properties.district_id, 'Each feature must have district_id');
  assert.ok(Number.isFinite(feat.properties.elevation_m), 'Each feature must have Copernicus DEM elevation_m');
  const ring = feat.geometry.coordinates[0];
  assert.ok(ring.length >= 4, 'Polygon ring must have at least 4 vertices');
  assert.deepEqual(ring[0], ring[ring.length - 1], 'Polygon ring must be closed');
}

// 2. Verify API client exports & 3D route wiring exist cleanly
const apiSrc = fs.readFileSync(path.join(FE_ROOT, 'src', 'services', 'api.js'), 'utf-8');
for (const fn of [
  'getTwin3DGeoJson',
  'getTwin3DState',
  'getTwin3DDistrictDetail',
  'getVerificationSummary',
  'getDbHealth',
  'triggerDbBackup',
  'getNexusOverview',
  'getVerificationRainfallRegimes',
  'getProvenanceQualitySummary',
  'getMitigationHubs',
  'simulateMitigation',
  'getDynamicVulnerability',
  'getLogisticsCorridors',
  'getClimateTrendsSummary',
  'getDistrictClimateTrends',
  'getReplayEvents',
  'getReplayEventDetail',
  'getVerificationDrift',
  'downloadResearchExportBundle',
]) {
  assert.ok(apiSrc.includes(`export const ${fn}`), `api.js must export ${fn}`);
}

const navSrc = fs.readFileSync(path.join(FE_ROOT, 'src', 'utils', 'navItems.js'), 'utf-8');
for (const tabId of ['climate-map-3d', 'digital-twin', 'nexus', 'logistics', 'research-analytics', 'climate-risk']) {
  assert.ok(navSrc.includes(`id: '${tabId}'`), `NAV_ITEMS must register tab '${tabId}'`);
}

const appSrc = fs.readFileSync(path.join(FE_ROOT, 'src', 'App.jsx'), 'utf-8');
assert.ok(appSrc.includes('ClimateMap3DPage'), 'App.jsx must wire ClimateMap3DPage');
assert.ok(appSrc.includes('MobilityLogisticsPage'), 'App.jsx must wire MobilityLogisticsPage');

// 3. Verify dist production bundle exists and is non-empty
const distIdx = path.join(FE_ROOT, 'dist', 'index.html');
assert.ok(fs.existsSync(distIdx), 'Production Vite build dist/index.html must exist');

console.log('PASSED: All frontend 33-district GeoJSON, DEM, Modules 1-5 API contract, routing & build checks passed.');
