# 3D Climate Digital Twin Map Implementation

**Date:** 2026-12-18  
**Component:** [`ClimateMap3D.jsx`](../frontend/src/components/DigitalTwin/ClimateMap3D.jsx) & [`ClimateMap3DPage.jsx`](../frontend/src/pages/ClimateMap3DPage.jsx)  
**Backend Router:** [`backend/api/twin3d.py`](../backend/api/twin3d.py)

---

## 1. WebGL Library Evaluation (MapLibre GL JS vs deck.gl vs Three.js)

| Criterion | **MapLibre GL JS v5 (Selected)** | **deck.gl (`@deck.gl/react`)** | **Raw Three.js** |
|---|---|---|---|
| **React 19 Compatibility** | **Native** (imperative container ref; zero React peer-dep conflicts with React `19.2.8`) | Peer-dependency friction with React 19 + heavy `@luma.gl` bundle | Clean, but lacks geospatial tiles/projections |
| **Built-in Cartography** | Pitch `0–85°`, Bearing `360°`, zoom/pan, `ScaleControl`, `FullscreenControl`, Carto DarkMatter basemap | Needs external MapLibre base anyway | Requires manual tile fetcher, mercator math & controls |
| **3D Extrusion Performance** | Native WebGL2 `fill-extrusion` (`base`, `height`, `vertical-gradient`) for all 33 districts + 365 DEM terrain cells | Excellent, but redundant overhead for ~400 polygons | High custom shader setup cost |
| **License & API Key** | BSD-3 open source; **zero API keys required** | MIT | MIT |

**Decision:** **MapLibre GL JS (`maplibre-gl`)** delivers smooth hardware-accelerated 3D terrain relief and district column extrusions directly over cartographic coordinates with zero React 19 conflicts and zero external API keys.

---

## 2. Boundary & Copernicus DEM GLO-90 Construction (`scripts/build_3d_geo_dem.py`)

Legacy public GeoJSON files in the repository only contained `15–16` pre-2012 districts. To cover all **33 current districts** of Chhattisgarh cleanly:
1. Downloaded the official high-resolution Chhattisgarh state border polygon from **OpenStreetMap Nominatim** (`20,443` vertices) and simplified it via Douglas-Peucker ($\varepsilon = 0.008^\circ$) to `657` crisp coastal/border vertices.
2. Applied geodesic-scaled Voronoi half-plane clipping (`cos(21.25°)`) and Sutherland-Hodgman polygon clipping against the simplified state boundary to generate **33 watertight, non-overlapping polygons** (`chhattisgarh_districts_33.geojson`, `24 KB`). *(Disclosed clearly as centroid-partitioned administrative approximations rather than Survey of India cadastral vector files.)*
3. Queried **Open-Meteo Elevation API** (**Copernicus DEM GLO-90, ~90 m native resolution**) for:
   - All **33 district centroids** (e.g., Raipur `297 m`, Korba `282 m`, Jashpur `782 m`, Bastar Plateau `556 m`)
   - All **16 verified industrial facilities**
   - A **365-cell (`0.18° × 0.18°`)** interior terrain mesh (`chhattisgarh_terrain_dem.json`, `83 KB`).

---

## 3. Selectable 3D Layers & Provenance Classification

| Layer ID | Unit | Source & Calculation | Provenance Status |
|---|---|---|---|
| `temperature` | `°C` | Open-Meteo Forecast API live / past daily / forecast | `LIVE` / `HISTORICAL` / `FORECAST` |
| `rainfall` | `mm` | Open-Meteo daily / current precipitation | `LIVE` / `HISTORICAL` / `FORECAST` |
| `humidity` | `%` | Open-Meteo 2m relative humidity | `LIVE` / `HISTORICAL` |
| `soil_moisture` | `m³/m³` | Persistent SQLite `soil_moisture_observations` (`ECMWF ERA5-Land`, `2026-12-12`) | `PERIODIC DATA` |
| `heat_stress` | `°C HI` | Steadman-Rothfusz apparent Heat Index over live/timeline temp & RH | `ESTIMATED` / `FORECAST` |
| `compound_risk` | `score /100` | Noisy-OR heat-drought + sector exposure (`compound_nexus_index`) | `HISTORICAL STATISTICAL` |
| `ai_predicted_temp` | `°C` | ST-GNN + LSTM P50 forecast across `+1/+3/+5/+7d` horizons | `FORECAST` |
| `ai_predicted_rain` | `mm` | ST-GNN + LSTM P50 daily rainfall prediction | `FORECAST` |
| `uncertainty` | `°C width` | Disjoint CQR 80% interval width (`P90 - P10`) on $T_{\max}$ | `FORECAST` |

**Interactive Controls Verified:** 12-step timeline scrubber (`-7d .. -1d`, `Live Now`, `+1d/+3d/+5d/+7d`) with Play/Pause sweep, 4 camera presets (`3D Isometric`, `2D Top-Down`, `Northern Hills`, `Bastar Plateau`), terrain relief exaggeration slider (`0.4x–2.0x`), 16 industrial markers toggle, clicked-district 7d + 1–7d Recharts inspector, and side-by-side 2-district comparison table.
