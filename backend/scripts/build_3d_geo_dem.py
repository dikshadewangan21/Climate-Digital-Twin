"""
Build authentic 3D Geospatial Boundaries & Real Copernicus DEM GLO-90 Elevation Grid for Chhattisgarh.

1. Downloads the high-resolution Chhattisgarh state administrative boundary polygon from
   OpenStreetMap Nominatim (20,443 vertices) and simplifies it via Douglas-Peucker (~900–1,400 pts).
2. Partitions the authentic state outline across all 33 districts from `data_locations.DISTRICTS`
   using half-plane Voronoi bisector clipping + Sutherland-Hodgman polygon clipping so all 33
   districts (including recent 2020-2022 bifurcations missing from legacy 16-district GeoJSONs)
   tile the true Chhattisgarh boundary seamlessly without overlaps or gaps.
3. Queries Open-Meteo Elevation API (Copernicus DEM GLO-90, ~90 m) for:
   - All 33 district centroids
   - All 16 industrial facilities from `VERIFIED_FACILITIES`
   - An interior 0.18 deg x 0.18 deg terrain elevation mesh clipped inside Chhattisgarh
4. Saves artifacts:
   - `backend/data/chhattisgarh_districts_33.geojson`
   - `frontend/src/data/chhattisgarh-districts-33.geojson`
   - `backend/data/chhattisgarh_terrain_dem.json`
"""

from __future__ import annotations

import json
import math
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from matplotlib.path import Path as MplPath

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from data.district_graph import PHYSIOGRAPHIC_ZONE
from data_locations import DISTRICTS
from nexus.industrial_vulnerability import VERIFIED_FACILITIES


ZONE_NAMES = {
    1: "Northern Hills",
    2: "Central Mahanadi Plains",
    3: "Bastar Plateau",
}


def _douglas_peucker(pts: list[list[float]], eps: float) -> list[list[float]]:
    if len(pts) < 3:
        return pts
    x1, y1 = pts[0]
    x2, y2 = pts[-1]
    dx, dy = x2 - x1, y2 - y1
    denom = math.hypot(dx, dy)
    max_d = -1.0
    idx = 0
    for i in range(1, len(pts) - 1):
        px, py = pts[i]
        if denom == 0.0:
            d = math.hypot(px - x1, py - y1)
        else:
            d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / denom
        if d > max_d:
            max_d = d
            idx = i
    if max_d > eps:
        left = _douglas_peucker(pts[: idx + 1], eps)
        right = _douglas_peucker(pts[idx:], eps)
        return left[:-1] + right
    return [pts[0], pts[-1]]


def _clip_poly_halfplane(
    poly: list[tuple[float, float]],
    ax: float,
    ay: float,
    bx: float,
    by: float,
    cos_lat: float,
) -> list[tuple[float, float]]:
    """
    Clip closed/open polygon to points closer (under scaled metric) to seed A=(ax,ay) than B=(bx,by).
    Scale x by cos_lat so Voronoi bisectors match planar geodesic distances at ~21 N.
    """
    if len(poly) < 3:
        return []
    sx_a, sy_a = ax * cos_lat, ay
    sx_b, sy_b = bx * cos_lat, by

    def val(px: float, py: float) -> float:
        qx, qy = px * cos_lat, py
        # <= 0 means closer or equidistant to A
        return ((qx - sx_a) ** 2 + (qy - sy_a) ** 2) - ((qx - sx_b) ** 2 + (qy - sy_b) ** 2)

    out: list[tuple[float, float]] = []
    n = len(poly)
    for i in range(n):
        p1 = poly[i]
        p2 = poly[(i + 1) % n]
        v1 = val(p1[0], p1[1])
        v2 = val(p2[0], p2[1])
        in1 = v1 <= 1e-12
        in2 = v2 <= 1e-12
        if in1 and in2:
            out.append(p2)
        elif in1 and not in2:
            t = v1 / (v1 - v2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
        elif not in1 and in2:
            t = v1 / (v1 - v2)
            out.append((p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1])))
            out.append(p2)
    return out


def _clean_ring(ring: list[tuple[float, float]]) -> list[list[float]]:
    cleaned: list[list[float]] = []
    for x, y in ring:
        pt = [round(float(x), 5), round(float(y), 5)]
        if not cleaned or abs(pt[0] - cleaned[-1][0]) > 1e-5 or abs(pt[1] - cleaned[-1][1]) > 1e-5:
            cleaned.append(pt)
    if cleaned and cleaned[0] != cleaned[-1]:
        cleaned.append(list(cleaned[0]))
    return cleaned


def _fetch_elevations(coords: list[tuple[float, float]], chunk_size: int = 90) -> list[float]:
    results: list[float] = []
    for start in range(0, len(coords), chunk_size):
        chunk = coords[start : start + chunk_size]
        lats = ",".join(f"{c[0]:.4f}" for c in chunk)
        lons = ",".join(f"{c[1]:.4f}" for c in chunk)
        url = f"https://api.open-meteo.com/v1/elevation?latitude={lats}&longitude={lons}"
        req = urllib.request.Request(url, headers={"User-Agent": "ClimateTwinAI-Research/2.2"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.load(resp)
        elevs = payload.get("elevation") or []
        if len(elevs) != len(chunk):
            raise RuntimeError(f"Expected {len(chunk)} elevations, got {len(elevs)}")
        results.extend(float(v) for v in elevs)
    return results


def main() -> None:
    print("1. Fetching Chhattisgarh outer boundary from OSM Nominatim...")
    nom_url = "https://nominatim.openstreetmap.org/search?q=Chhattisgarh,India&format=geojson&polygon_geojson=1&limit=1"
    req = urllib.request.Request(nom_url, headers={"User-Agent": "ClimateTwinAI-Research/2.2"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        nom = json.load(resp)
    state_geom = nom["features"][0]["geometry"]
    if state_geom["type"] == "Polygon":
        outer = state_geom["coordinates"][0]
    elif state_geom["type"] == "MultiPolygon":
        outer = max((p[0] for p in state_geom["coordinates"]), key=len)
    else:
        raise ValueError(f"Unexpected state geometry: {state_geom['type']}")

    simplified = _douglas_peucker(outer, eps=0.008)
    print(f"   State polygon simplified: {len(outer)} -> {len(simplified)} vertices")
    state_ring = [(float(x), float(y)) for x, y in simplified[:-1]]

    # 2. Fetch true Copernicus DEM GLO-90 elevation for 33 districts + 16 facilities
    print("2. Fetching Copernicus GLO-90 elevations via Open-Meteo Elevation API...")
    dist_coords = [(float(d["lat"]), float(d["lon"])) for d in DISTRICTS]
    dist_elevs = _fetch_elevations(dist_coords)

    fac_coords = [(float(f["lat"]), float(f["lon"])) for f in VERIFIED_FACILITIES]
    fac_elevs = _fetch_elevations(fac_coords)

    # 3. Interior 0.20 deg terrain mesh inside Chhattisgarh polygon
    mpl_state = MplPath([(x, y) for x, y in state_ring])
    step = 0.18
    half = step / 2.0
    grid_pts: list[tuple[float, float]] = []
    lat = 17.82
    while lat <= 24.08:
        lon = 80.28
        while lon <= 84.38:
            if mpl_state.contains_point((lon, lat)):
                grid_pts.append((round(lat, 4), round(lon, 4)))
            lon += step
        lat += step

    print(f"   Fetching DEM elevation for {len(grid_pts)} interior terrain cells ({step} deg grid)...")
    grid_elevs = _fetch_elevations(grid_pts)

    terrain_features = []
    for (glat, glon), gelev in zip(grid_pts, grid_elevs):
        elev_val = round(float(gelev), 1)
        poly = [
            [round(glon - half, 4), round(glat - half, 4)],
            [round(glon + half, 4), round(glat - half, 4)],
            [round(glon + half, 4), round(glat + half, 4)],
            [round(glon - half, 4), round(glat + half, 4)],
            [round(glon - half, 4), round(glat - half, 4)],
        ]
        terrain_features.append({
            "type": "Feature",
            "properties": {"elevation_m": elev_val, "lat": glat, "lon": glon},
            "geometry": {"type": "Polygon", "coordinates": [poly]},
        })

    # 4. Clip 33 Voronoi district cells cleanly to simplified OSM state boundary
    print("3. Generating 33-district clipped Voronoi polygons...")
    cos_lat = math.cos(math.radians(21.25))
    dist_features = []
    for idx, d in enumerate(DISTRICTS):
        poly = list(state_ring)
        ax, ay = float(d["lon"]), float(d["lat"])
        for jdx, other in enumerate(DISTRICTS):
            if idx == jdx:
                continue
            bx, by = float(other["lon"]), float(other["lat"])
            poly = _clip_poly_halfplane(poly, ax, ay, bx, by, cos_lat)
            if len(poly) < 3:
                break
        ring = _clean_ring(poly)
        if len(ring) < 4:
            raise RuntimeError(f"Empty clipped polygon for district {d['id']}")
        zone_id = int(PHYSIOGRAPHIC_ZONE.get(d["id"], 2))
        dist_features.append({
            "type": "Feature",
            "id": idx + 1,
            "properties": {
                "district_id": d["id"],
                "name": d["name"],
                "lat": float(d["lat"]),
                "lon": float(d["lon"]),
                "elevation_m": round(float(dist_elevs[idx]), 1),
                "zone_id": zone_id,
                "zone_name": ZONE_NAMES.get(zone_id, "Central Plains"),
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [ring],
            },
        })

    dist_geojson = {
        "type": "FeatureCollection",
        "metadata": {
            "district_count": len(dist_features),
            "boundary_source": "OpenStreetMap Nominatim Chhattisgarh State Polygon + 33-District Clipped Geodesic Voronoi Partition",
            "elevation_source": "Open-Meteo Elevation API (Copernicus DEM GLO-90, ~90m)",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Partitions authentic state border across all 33 modern district seats including 2020-2022 administrative formations.",
        },
        "features": dist_features,
    }

    dem_payload = {
        "metadata": {
            "source": "Open-Meteo Elevation API (Copernicus DEM GLO-90)",
            "api_url": "https://api.open-meteo.com/v1/elevation",
            "spatial_resolution_native": "90 m (sampled at district centroids + 0.18 deg interior terrain mesh)",
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "district_count": len(DISTRICTS),
            "facility_count": len(VERIFIED_FACILITIES),
            "terrain_cell_count": len(terrain_features),
        },
        "state_outline": _clean_ring(state_ring),
        "district_elevations_m": {
            d["id"]: round(float(dist_elevs[i]), 1) for i, d in enumerate(DISTRICTS)
        },
        "facility_elevations_m": {
            f["facility_id"]: round(float(fac_elevs[i]), 1) for i, f in enumerate(VERIFIED_FACILITIES)
        },
        "terrain_mesh_geojson": {
            "type": "FeatureCollection",
            "features": terrain_features,
        },
    }

    be_geo_path = BACKEND_DIR / "data" / "chhattisgarh_districts_33.geojson"
    fe_geo_path = ROOT_DIR / "frontend" / "src" / "data" / "chhattisgarh-districts-33.geojson"
    dem_path = BACKEND_DIR / "data" / "chhattisgarh_terrain_dem.json"

    be_geo_path.write_text(json.dumps(dist_geojson, separators=(",", ":")), encoding="utf-8")
    fe_geo_path.write_text(json.dumps(dist_geojson, separators=(",", ":")), encoding="utf-8")
    dem_path.write_text(json.dumps(dem_payload, separators=(",", ":")), encoding="utf-8")

    print(
        f"Saved {len(dist_features)} district polygons -> {be_geo_path.name} ({be_geo_path.stat().st_size // 1024} KB), "
        f"{len(terrain_features)} DEM terrain cells -> {dem_path.name} ({dem_path.stat().st_size // 1024} KB)"
    )


if __name__ == "__main__":
    main()
