import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import FALLBACK_GEOJSON_33_RAW from '../../data/chhattisgarh-districts-33.geojson?raw';

const FALLBACK_GEOJSON_33 = JSON.parse(FALLBACK_GEOJSON_33_RAW);

const CG_CENTER = [82.05, 21.25];

function interpolateColor(hexStops, tRaw) {
  const t = Math.max(0, Math.min(1, Number.isFinite(tRaw) ? tRaw : 0));
  if (!hexStops || hexStops.length === 0) return '#334155';
  if (hexStops.length === 1) return hexStops[0];
  const scaled = t * (hexStops.length - 1);
  const idx = Math.min(hexStops.length - 2, Math.floor(scaled));
  const localT = scaled - idx;

  const parseHex = (h) => {
    const clean = h.replace('#', '');
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  };
  const c1 = parseHex(hexStops[idx]);
  const c2 = parseHex(hexStops[idx + 1]);
  const r = Math.round(c1[0] + (c2[0] - c1[0]) * localT);
  const g = Math.round(c1[1] + (c2[1] - c1[1]) * localT);
  const b = Math.round(c1[2] + (c2[2] - c1[2]) * localT);
  return `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
}

export const ClimateMap3D = ({
  geojson33,
  terrainMeshGeoJson,
  facilitiesGeoJson,
  districtsState = [],
  activeLayerMeta,
  activeLayerKey = 'temperature',
  selectedDistrictId = 'raipur',
  compareDistrictId = null,
  showTerrain = true,
  showFacilities = true,
  qualityOverlay = false,
  qualityByDistrict = {},
  heightExaggeration = 1.0,
  cameraPreset = null,
  onSelectDistrict,
}) => {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const mapReadyRef = useRef(false);
  const [hoverInfo, setHoverInfo] = useState(null);
  const [webglError, setWebglError] = useState(null);
  const [basemapMode, setBasemapMode] = useState('standard');

  const onSelectRef = useRef(onSelectDistrict);
  onSelectRef.current = onSelectDistrict;

  // Build lookup map district_id -> state payload
  const stateById = useMemo(() => {
    const m = {};
    (districtsState || []).forEach((d) => {
      if (d?.district_id) m[d.district_id] = d;
    });
    return m;
  }, [districtsState]);

  // Enrich GeoJSON features with dynamic extrusion heights and colors for the active layer
  const enrichedDistrictGeoJson = useMemo(() => {
    const baseGeo = (geojson33 && geojson33.features?.length) ? geojson33 : FALLBACK_GEOJSON_33;
    const domain = activeLayerMeta?.domain || [0, 50];
    const [dMin, dMax] = domain;
    const span = Math.max(1e-6, dMax - dMin);
    const colors = activeLayerMeta?.colors || ['#1e3a8a', '#0284c7', '#10b981', '#f59e0b', '#dc2626'];
    const gradeColors = { A: '#10b981', B: '#0ea5e9', C: '#f59e0b', D: '#ef4444' };

    return {
      type: 'FeatureCollection',
      features: (baseGeo.features || []).map((feat) => {
        const props = feat.properties || {};
        const did = props.district_id;
        const st = stateById[did];
        const qRow = qualityByDistrict?.[did];
        const val = st?.layers?.[activeLayerKey] ?? null;
        const elev = Number(st?.elevation_m ?? props.elevation_m ?? 280);
        const norm = val !== null && val !== undefined && Number.isFinite(Number(val))
          ? Math.max(0.03, Math.min(1.0, (Number(val) - dMin) / span))
          : null;

        const baseMeters = showTerrain ? Math.max(0, elev * 22 * heightExaggeration) : 0;
        const metricHeight = norm !== null
          ? baseMeters + (8000 + norm * 42000) * heightExaggeration
          : baseMeters + 3500 * heightExaggeration;

        const grade = qRow?.reliability_grade || st?.provenance?.reliability_grade || 'B';
        const fillColor = qualityOverlay
          ? (gradeColors[grade] || '#64748b')
          : (norm !== null ? interpolateColor(colors, norm) : '#475569');
        const isPrimary = did === selectedDistrictId;
        const isCompare = did === compareDistrictId;

        return {
          ...feat,
          id: feat.id || did,
          properties: {
            ...props,
            metric_value: val !== null && val !== undefined ? Number(val) : -9999,
            metric_label: qualityOverlay
              ? `Grade ${grade} (${qRow?.quality_score ?? '--'}/100)`
              : (val !== null && val !== undefined ? `${val}` : 'Unavailable'),
            metric_unit: qualityOverlay ? `Missing ${qRow?.missing_pct ?? st?.provenance?.missing_pct ?? 0}%` : (activeLayerMeta?.unit || ''),
            elevation_m: elev,
            fill_color: fillColor,
            extrusion_base: baseMeters,
            extrusion_height: metricHeight,
            is_selected: isPrimary ? 1 : 0,
            is_compare: isCompare ? 1 : 0,
            is_live: st?.provenance?.is_live ? 1 : 0,
            data_type: st?.provenance?.data_type || 'unknown',
            observed_at: st?.provenance?.observed_at || '',
            reliability_grade: grade,
          },
        };
      }),
    };
  }, [
    geojson33,
    stateById,
    activeLayerMeta,
    activeLayerKey,
    selectedDistrictId,
    compareDistrictId,
    showTerrain,
    qualityOverlay,
    qualityByDistrict,
    heightExaggeration,
  ]);

  const enrichedTerrainGeoJson = useMemo(() => {
    const src = terrainMeshGeoJson || { type: 'FeatureCollection', features: [] };
    return {
      type: 'FeatureCollection',
      features: (src.features || []).map((f, i) => {
        const elev = Number(f.properties?.elevation_m ?? 250);
        const h = showTerrain ? Math.max(500, elev * 21 * heightExaggeration) : 0;
        const t = Math.max(0, Math.min(1, (elev - 150) / 700));
        const terrainColor = interpolateColor(['#f1f5f9', '#e2e8f0', '#cbd5e1', '#94a3b8', '#64748b'], t);
        return {
          ...f,
          id: i + 1,
          properties: {
            ...f.properties,
            terrain_height: h,
            terrain_color: terrainColor,
          },
        };
      }),
    };
  }, [terrainMeshGeoJson, showTerrain, heightExaggeration]);

  const labelPointsGeoJson = useMemo(() => ({
    type: 'FeatureCollection',
    features: (enrichedDistrictGeoJson.features || []).map((f) => ({
      type: 'Feature',
      properties: {
        district_id: f.properties.district_id,
        name: f.properties.name,
        metric_text: f.properties.metric_label === 'Unavailable'
          ? `${f.properties.name}`
          : `${f.properties.name}\n${f.properties.metric_label}${f.properties.metric_unit ? ` ${f.properties.metric_unit.split(' ')[0]}` : ''}`,
      },
      geometry: {
        type: 'Point',
        coordinates: [Number(f.properties.lon), Number(f.properties.lat)],
      },
    })),
  }), [enrichedDistrictGeoJson]);

  const latestInitRef = useRef(null);
  latestInitRef.current = {
    enrichedTerrainGeoJson,
    enrichedDistrictGeoJson,
    labelPointsGeoJson,
    facilitiesGeoJson,
    showFacilities,
  };

  // Initialize MapLibre GL once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    let map;
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: {
          version: 8,
          name: 'ClimateTwin 3D Light Cartographic',
          sources: {
            esriStreet: {
              type: 'raster',
              tiles: [
                'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
              ],
              tileSize: 256,
              attribution: '&copy; Esri &mdash; OpenStreetMap contributors',
            },
            esriSat: {
              type: 'raster',
              tiles: [
                'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
              ],
              tileSize: 256,
              attribution: '&copy; Esri &mdash; Earthstar Geographics',
            },
          },
          layers: [
            {
              id: 'bg',
              type: 'background',
              paint: { 'background-color': '#e8eef5' },
            },
            {
              id: 'esri-street-base',
              type: 'raster',
              source: 'esriStreet',
              layout: { visibility: 'visible' },
              paint: { 'raster-opacity': 0.94 },
            },
            {
              id: 'esri-sat-base',
              type: 'raster',
              source: 'esriSat',
              layout: { visibility: 'none' },
              paint: { 'raster-opacity': 0.92 },
            },
          ],
        },
        center: CG_CENTER,
        zoom: 6.45,
        minZoom: 5.0,
        maxZoom: 11.5,
        pitch: 52,
        bearing: -14,
        antialias: true,
      });

      map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-left');
      map.addControl(new maplibregl.FullscreenControl(), 'top-left');
      map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: 'metric' }), 'bottom-left');

      map.on('load', () => {
        mapReadyRef.current = true;
        const init = latestInitRef.current;

        map.addSource('dem-terrain', {
          type: 'geojson',
          data: init.enrichedTerrainGeoJson,
        });
        map.addSource('cg-districts', {
          type: 'geojson',
          data: init.enrichedDistrictGeoJson,
        });
        map.addSource('cg-labels', {
          type: 'geojson',
          data: init.labelPointsGeoJson,
        });
        map.addSource('cg-facilities', {
          type: 'geojson',
          data: init.facilitiesGeoJson || { type: 'FeatureCollection', features: [] },
        });

        // 1. Copernicus DEM 3D terrain relief grid underneath districts
        map.addLayer({
          id: 'dem-terrain-3d',
          type: 'fill-extrusion',
          source: 'dem-terrain',
          paint: {
            'fill-extrusion-color': ['get', 'terrain_color'],
            'fill-extrusion-height': ['get', 'terrain_height'],
            'fill-extrusion-base': 0,
            'fill-extrusion-opacity': 0.28,
          },
        });

        // 2. Extruded 33 district columns colored & raised by active metric + elevation
        map.addLayer({
          id: 'districts-3d',
          type: 'fill-extrusion',
          source: 'cg-districts',
          paint: {
            'fill-extrusion-color': ['get', 'fill_color'],
            'fill-extrusion-base': ['get', 'extrusion_base'],
            'fill-extrusion-height': ['get', 'extrusion_height'],
            'fill-extrusion-opacity': 0.62,
            'fill-extrusion-vertical-gradient': true,
          },
        });

        // 3. District boundary border lines (crisp dark navy on bright Google Maps-style basemap)
        map.addLayer({
          id: 'districts-outline',
          type: 'line',
          source: 'cg-districts',
          paint: {
            'line-color': [
              'case',
              ['==', ['get', 'is_selected'], 1], '#0f2942',
              ['==', ['get', 'is_compare'], 1], '#b45309',
              '#1e293b',
            ],
            'line-width': [
              'case',
              ['==', ['get', 'is_selected'], 1], 3.0,
              ['==', ['get', 'is_compare'], 1], 2.6,
              1.35,
            ],
          },
        });

        // 4. Industrial facilities points
        map.addLayer({
          id: 'facilities-circle',
          type: 'circle',
          source: 'cg-facilities',
          paint: {
            'circle-radius': 5.5,
            'circle-color': '#f97316',
            'circle-stroke-width': 1.8,
            'circle-stroke-color': '#ffffff',
            'circle-opacity': init.showFacilities ? 0.95 : 0.0,
          },
        });

        // 5. District centroid labels
        map.addLayer({
          id: 'districts-label-layer',
          type: 'symbol',
          source: 'cg-labels',
          layout: {
            'text-field': ['get', 'metric_text'],
            'text-font': ['Open Sans Semibold', 'Arial Unicode MS Regular'],
            'text-size': 10.5,
            'text-anchor': 'center',
            'text-allow-overlap': false,
          },
          paint: {
            'text-color': '#0f2942',
            'text-halo-color': '#ffffff',
            'text-halo-width': 1.8,
          },
        });

        map.on('mousemove', 'districts-3d', (e) => {
          map.getCanvas().style.cursor = 'pointer';
          const feat = e.features?.[0];
          if (feat) {
            setHoverInfo({
              x: e.point.x,
              y: e.point.y,
              props: feat.properties,
            });
          }
        });

        map.on('mouseleave', 'districts-3d', () => {
          map.getCanvas().style.cursor = '';
          setHoverInfo(null);
        });

        map.on('click', 'districts-3d', (e) => {
          const did = e.features?.[0]?.properties?.district_id;
          if (did && onSelectRef.current) {
            onSelectRef.current(did);
          }
        });

        map.on('mousemove', 'facilities-circle', (e) => {
          const f = e.features?.[0];
          if (f) {
            map.getCanvas().style.cursor = 'pointer';
            setHoverInfo({
              x: e.point.x,
              y: e.point.y,
              facility: f.properties,
            });
          }
        });
      });

      map.on('error', () => {
        // Ignore transient tile failures while offline
      });

      mapRef.current = map;
    } catch (err) {
      setWebglError(err?.message || 'WebGL initialization unavailable in this browser.');
    }

    return () => {
      mapReadyRef.current = false;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
  }, []);

  // Push live source updates without tearing down MapLibre instance
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReadyRef.current) return;
    const dSrc = map.getSource('cg-districts');
    if (dSrc) dSrc.setData(enrichedDistrictGeoJson);
    const tSrc = map.getSource('dem-terrain');
    if (tSrc) tSrc.setData(enrichedTerrainGeoJson);
    const lSrc = map.getSource('cg-labels');
    if (lSrc) lSrc.setData(labelPointsGeoJson);
    const fSrc = map.getSource('cg-facilities');
    if (fSrc && facilitiesGeoJson) fSrc.setData(facilitiesGeoJson);
    if (map.getLayer('facilities-circle')) {
      map.setPaintProperty('facilities-circle', 'circle-opacity', showFacilities ? 0.95 : 0.0);
      map.setPaintProperty('facilities-circle', 'circle-stroke-opacity', showFacilities ? 1.0 : 0.0);
    }
  }, [enrichedDistrictGeoJson, enrichedTerrainGeoJson, labelPointsGeoJson, facilitiesGeoJson, showFacilities]);

  // Apply camera presets smoothly
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReadyRef.current || !cameraPreset) return;
    if (cameraPreset.id === 'iso') {
      map.easeTo({ center: CG_CENTER, zoom: 6.45, pitch: 52, bearing: -14, duration: 900 });
    } else if (cameraPreset.id === 'top') {
      map.easeTo({ center: CG_CENTER, zoom: 6.35, pitch: 0, bearing: 0, duration: 900 });
    } else if (cameraPreset.id === 'north') {
      map.easeTo({ center: [82.95, 22.85], zoom: 7.4, pitch: 58, bearing: 22, duration: 1000 });
    } else if (cameraPreset.id === 'south') {
      map.easeTo({ center: [81.65, 19.35], zoom: 7.3, pitch: 56, bearing: -26, duration: 1000 });
    }
  }, [cameraPreset]);

  // Toggle between Standard Map (Esri World Street) and Satellite (Esri World Imagery)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReadyRef.current) return;
    if (map.getLayer('esri-street-base')) {
      map.setLayoutProperty('esri-street-base', 'visibility', basemapMode === 'standard' ? 'visible' : 'none');
    }
    if (map.getLayer('esri-sat-base')) {
      map.setLayoutProperty('esri-sat-base', 'visibility', basemapMode === 'satellite' ? 'visible' : 'none');
    }
  }, [basemapMode]);

  if (webglError) {
    return (
      <div className="h-[580px] w-full rounded-2xl bg-[#f8fafc] border border-rose-300 flex items-center justify-center p-6 text-center text-sm text-rose-700">
        3D WebGL viewport could not initialize ({webglError}).
      </div>
    );
  }

  return (
    <div className="relative h-[580px] w-full rounded-2xl overflow-hidden border border-[#cbd5e1] bg-[#e8eef5]">
      <div ref={containerRef} className="w-full h-full" />

      {/* Basemap Mode Toggle (Standard Street vs Satellite) */}
      <div className="absolute top-3 right-3 z-20 inline-flex items-center bg-white/95 backdrop-blur-md p-1 rounded-xl border border-[#cbd5e1] shadow-md text-[11px] font-semibold">
        <button
          type="button"
          onClick={() => setBasemapMode('standard')}
          className={`px-2.5 py-1 rounded-lg transition-colors cursor-pointer ${
            basemapMode === 'standard'
              ? 'bg-[#0f2942] text-white shadow-sm'
              : 'text-[#334155] hover:bg-slate-100'
          }`}
        >
          Standard Map
        </button>
        <button
          type="button"
          onClick={() => setBasemapMode('satellite')}
          className={`px-2.5 py-1 rounded-lg transition-colors cursor-pointer ${
            basemapMode === 'satellite'
              ? 'bg-[#0f2942] text-white shadow-sm'
              : 'text-[#334155] hover:bg-slate-100'
          }`}
        >
          Satellite
        </button>
      </div>

      {/* Interactive Floating Hover Tooltip */}
      {hoverInfo?.props && (
        <div
          className="pointer-events-none absolute z-20 px-3.5 py-2.5 rounded-xl bg-white/95 backdrop-blur-md border border-[#cbd5e1] shadow-xl text-xs space-y-1 max-w-[240px]"
          style={{
            left: Math.min(hoverInfo.x + 14, 520),
            top: Math.max(12, hoverInfo.y - 12),
          }}
        >
          <div className="font-bold text-[#0f2942] flex items-center justify-between gap-2">
            <span>{hoverInfo.props.name}</span>
            <span className="text-[10px] font-mono text-[#0369a1] font-semibold">{hoverInfo.props.elevation_m}m ASL</span>
          </div>
          <div className="text-[#475569] flex items-center justify-between">
            <span>{activeLayerMeta?.label}:</span>
            <span className="font-mono font-bold text-[#0f2942]">
              {hoverInfo.props.metric_label === 'Unavailable'
                ? 'Unavailable'
                : `${hoverInfo.props.metric_label} ${hoverInfo.props.metric_unit}`}
            </span>
          </div>
          <div className="text-[10px] text-[#64748b] flex items-center justify-between gap-2">
            <span>{hoverInfo.props.zone_name}</span>
            <span className="uppercase font-mono">{String(hoverInfo.props.data_type || '').replace(/_/g, ' ')}</span>
          </div>
          {hoverInfo.props.observed_at && (
            <div className="text-[10px] text-[#64748b]">Observed/Valid: {hoverInfo.props.observed_at}</div>
          )}
        </div>
      )}

      {hoverInfo?.facility && (
        <div
          className="pointer-events-none absolute z-20 px-3.5 py-2.5 rounded-xl bg-white/95 backdrop-blur-md border border-amber-400 shadow-xl text-xs space-y-1 max-w-[260px]"
          style={{
            left: Math.min(hoverInfo.x + 14, 520),
            top: Math.max(12, hoverInfo.y - 12),
          }}
        >
          <div className="font-bold text-[#b45309]">{hoverInfo.facility.name}</div>
          <div className="text-[#334155]">{hoverInfo.facility.category_label} • {hoverInfo.facility.district_name}</div>
          <div className="text-[11px] font-mono text-[#475569]">
            Capacity: {hoverInfo.facility.installed_capacity} {hoverInfo.facility.capacity_unit} • Elev: {hoverInfo.facility.elevation_m}m
          </div>
          <div className="text-[10px] text-[#64748b]">Source: {hoverInfo.facility.provenance_source}</div>
        </div>
      )}

      {/* Map Navigation Hint */}
      <div className="pointer-events-none absolute bottom-3 right-3 px-2.5 py-1 rounded-lg bg-white/90 backdrop-blur-sm border border-[#cbd5e1] text-[10px] text-[#334155] font-mono shadow-sm">
        Right-drag or Ctrl+drag to tilt/rotate 3D • Click any district to inspect
      </div>
    </div>
  );
};
