"""
Spatial graph construction for the 33 districts of Chhattisgarh.

Nodes represent the 33 district centroids from `data_locations.DISTRICTS`.
Edges combine a Haversine geodesic distance threshold (R = 115 km, matching
typical Chhattisgarh inter-district centroid spacing) with symmetric k-nearest
neighbor connectivity (k = 4) so peripheral border districts (e.g., Sukma,
Bijapur, Balrampur, Jashpur) remain well-connected in a single component.

Edge weights use an inverse-distance Gaussian kernel:
    w_ij = exp(-d_ij^2 / (2 * sigma^2)),   sigma = median(d_connected)
and symmetric Kipf-Welling normalization:
    A_hat = D_tilde^(-1/2) (A + I) D_tilde^(-1/2).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from data_locations import DISTRICTS

# Approximate elevation (m) for each district centroid (populated from Open-Meteo
# DEM / SRTM responses; can be refreshed via `fetch_district_elevations`).
DEFAULT_ELEVATIONS_M: dict[str, float] = {
    "balod": 324.0,
    "baloda-bazar": 262.0,
    "balrampur": 417.0,
    "bastar": 556.0,
    "bemetara": 278.0,
    "bijapur": 411.0,
    "bilaspur": 268.0,
    "dantewada": 353.0,
    "dhamtari": 313.0,
    "durg": 297.0,
    "gariaband": 343.0,
    "gaurela-pendra-marwahi": 546.0,
    "janjgir-champa": 247.0,
    "jashpur": 782.0,
    "kanker": 401.0,
    "khairagarh-chhuikhadan-gandai": 322.0,
    "kondagaon": 592.0,
    "korba": 304.0,
    "korea": 527.0,
    "kabirdham": 351.0,
    "mahasamund": 315.0,
    "manendragarh-chirmiri-bharatpur": 502.0,
    "mohla-manpur-ambagarh-chowki": 388.0,
    "mungeli": 287.0,
    "narayanpur": 519.0,
    "raigarh": 225.0,
    "raipur": 297.0,
    "rajnandgaon": 313.0,
    "sakti": 243.0,
    "sarangarh-bilaigarh": 236.0,
    "sukma": 225.0,
    "surajpur": 532.0,
    "surguja": 612.0,
}

# Chhattisgarh physiographic zones (1=Northern Hills, 2=Central Plains, 3=Bastar Plateau)
PHYSIOGRAPHIC_ZONE: dict[str, int] = {
    "balrampur": 1, "gaurela-pendra-marwahi": 1, "jashpur": 1, "korea": 1,
    "manendragarh-chirmiri-bharatpur": 1, "surajpur": 1, "surguja": 1,
    "balod": 2, "baloda-bazar": 2, "bemetara": 2, "bilaspur": 2, "dhamtari": 2,
    "durg": 2, "gariaband": 2, "janjgir-champa": 2, "kabirdham": 2,
    "khairagarh-chhuikhadan-gandai": 2, "korba": 2, "mahasamund": 2,
    "mohla-manpur-ambagarh-chowki": 2, "mungeli": 2, "raigarh": 2,
    "raipur": 2, "rajnandgaon": 2, "sakti": 2, "sarangarh-bilaigarh": 2,
    "bastar": 3, "bijapur": 3, "dantewada": 3, "kanker": 3,
    "kondagaon": 3, "narayanpur": 3, "sukma": 3,
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two (lat, lon) coordinates in kilometers."""
    r_earth = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r_earth * math.asin(min(1.0, math.sqrt(a)))


def build_district_graph(
    radius_km: float = 115.0,
    min_k: int = 4,
    elevations: dict[str, float] | None = None,
) -> dict[str, Any]:
    """
    Build the 33-district Chhattisgarh spatial graph.

    Returns a dictionary containing:
      - district_ids: ordered list[str] of length 33
      - id_to_idx: dict[str, int]
      - dist_km: (33, 33) pairwise Haversine distance matrix
      - adj_binary: (33, 33) symmetric 0/1 adjacency (without self-loops)
      - adj_weighted: (33, 33) Gaussian-weighted symmetric adjacency (without self-loops)
      - adj_norm: (33, 33) symmetrically normalized adjacency with self-loops
      - edge_index: (2, E) directed edge index array (including self-loops for GAT/GCN)
      - edge_weight: (E,) normalized edge weights corresponding to edge_index
      - edge_dist_km: (E,) distance in km for each edge
      - static_features: (33, 6) static geographic features:
          [lat_norm, lon_norm, elev_norm, zone_north, zone_central, zone_south]
      - summary: graph topology statistics
    """
    n = len(DISTRICTS)
    district_ids = [d["id"] for d in DISTRICTS]
    id_to_idx = {did: idx for idx, did in enumerate(district_ids)}
    elev_map = elevations or DEFAULT_ELEVATIONS_M

    dist_km = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        for j in range(i + 1, n):
            d_ij = haversine_km(
                DISTRICTS[i]["lat"], DISTRICTS[i]["lon"],
                DISTRICTS[j]["lat"], DISTRICTS[j]["lon"],
            )
            dist_km[i, j] = d_ij
            dist_km[j, i] = d_ij

    adj_binary = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        # Connect all districts within radius_km
        within = np.where((dist_km[i] > 0) & (dist_km[i] <= radius_km))[0]
        for j in within:
            adj_binary[i, j] = 1.0
            adj_binary[j, i] = 1.0
        # Ensure at least min_k nearest neighbors for boundary districts
        order = np.argsort(dist_km[i])
        nn_indices = [idx for idx in order if idx != i][:min_k]
        for j in nn_indices:
            adj_binary[i, j] = 1.0
            adj_binary[j, i] = 1.0

    # Gaussian kernel weights over connected edges
    connected_dists = dist_km[adj_binary > 0]
    sigma = float(np.median(connected_dists)) if len(connected_dists) > 0 else 80.0
    adj_weighted = np.zeros((n, n), dtype=np.float32)
    mask = adj_binary > 0
    adj_weighted[mask] = np.exp(-(dist_km[mask] ** 2) / (2.0 * sigma ** 2))

    # Symmetric normalization with self-loops: D^(-1/2) (A + I) D^(-1/2)
    a_tilde = adj_weighted + np.eye(n, dtype=np.float32)
    deg = a_tilde.sum(axis=1)
    deg_inv_sqrt = np.where(deg > 0, np.power(deg, -0.5), 0.0).astype(np.float32)
    adj_norm = (deg_inv_sqrt[:, None] * a_tilde) * deg_inv_sqrt[None, :]

    # COO edge_index (with self-loops)
    rows, cols = np.where(a_tilde > 0)
    edge_index = np.vstack([rows, cols]).astype(np.int64)
    edge_weight = adj_norm[rows, cols].astype(np.float32)
    edge_dist = dist_km[rows, cols].astype(np.float32)

    # Static geographic node features (raw and standardized)
    lats = np.array([d["lat"] for d in DISTRICTS], dtype=np.float32)
    lons = np.array([d["lon"] for d in DISTRICTS], dtype=np.float32)
    elevs = np.array([elev_map.get(d["id"], 320.0) for d in DISTRICTS], dtype=np.float32)

    lat_norm = (lats - lats.mean()) / (lats.std() + 1e-6)
    lon_norm = (lons - lons.mean()) / (lons.std() + 1e-6)
    elev_norm = (elevs - elevs.mean()) / (elevs.std() + 1e-6)

    zones = np.zeros((n, 3), dtype=np.float32)
    for idx, d in enumerate(DISTRICTS):
        z = PHYSIOGRAPHIC_ZONE.get(d["id"], 2) - 1
        zones[idx, z] = 1.0

    static_features = np.column_stack([lat_norm, lon_norm, elev_norm, zones]).astype(np.float32)

    degrees = adj_binary.sum(axis=1)
    summary = {
        "num_nodes": n,
        "num_undirected_edges": int(adj_binary.sum() // 2),
        "num_directed_edges_with_self_loops": int(edge_index.shape[1]),
        "radius_km": radius_km,
        "min_k": min_k,
        "gaussian_sigma_km": round(sigma, 2),
        "mean_degree": round(float(degrees.mean()), 2),
        "min_degree": int(degrees.min()),
        "max_degree": int(degrees.max()),
        "mean_edge_distance_km": round(float(connected_dists.mean()), 2),
        "static_feature_names": [
            "latitude_z", "longitude_z", "elevation_m_z",
            "zone_northern_hills", "zone_central_plains", "zone_bastar_plateau",
        ],
    }

    return {
        "district_ids": district_ids,
        "id_to_idx": id_to_idx,
        "districts": DISTRICTS,
        "elevations_m": elev_map,
        "dist_km": dist_km,
        "adj_binary": adj_binary,
        "adj_weighted": adj_weighted,
        "adj_norm": adj_norm,
        "edge_index": edge_index,
        "edge_weight": edge_weight,
        "edge_dist_km": edge_dist,
        "static_features": static_features,
        "summary": summary,
    }


def export_graph_artifacts(output_dir: Path | str) -> dict[str, Any]:
    """Persist graph adjacency, edge list, and metadata to JSON/NPZ for reproducibility."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    graph = build_district_graph()

    np.savez(
        out / "chhattisgarh_33_graph.npz",
        dist_km=graph["dist_km"],
        adj_binary=graph["adj_binary"],
        adj_weighted=graph["adj_weighted"],
        adj_norm=graph["adj_norm"],
        edge_index=graph["edge_index"],
        edge_weight=graph["edge_weight"],
        static_features=graph["static_features"],
    )

    edges_json = []
    n = len(graph["district_ids"])
    for i in range(n):
        for j in range(i + 1, n):
            if graph["adj_binary"][i, j] > 0:
                edges_json.append({
                    "source": graph["district_ids"][i],
                    "target": graph["district_ids"][j],
                    "distance_km": round(float(graph["dist_km"][i, j]), 2),
                    "weight": round(float(graph["adj_weighted"][i, j]), 4),
                })

    meta = {
        "summary": graph["summary"],
        "nodes": [
            {
                "index": i,
                "id": d["id"],
                "name": d["name"],
                "lat": d["lat"],
                "lon": d["lon"],
                "elevation_m": graph["elevations_m"].get(d["id"], 320.0),
                "physiographic_zone": PHYSIOGRAPHIC_ZONE.get(d["id"], 2),
                "degree": int(graph["adj_binary"][i].sum()),
            }
            for i, d in enumerate(DISTRICTS)
        ],
        "edges": edges_json,
    }
    (out / "chhattisgarh_33_graph.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
