"""Formal monthly Moran's I test on station-level deviations from past-only baselines."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd


PROJECT = Path(__file__).resolve().parents[1]


def sql_path(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


def haversine_matrix(coords: np.ndarray) -> np.ndarray:
    lat = np.radians(coords[:, 0])
    lon = np.radians(coords[:, 1])
    dlat = lat[:, None] - lat[None, :]
    dlon = lon[:, None] - lon[None, :]
    h = np.sin(dlat / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def moran(x: np.ndarray, neighbors: np.ndarray) -> float:
    centered = x - x.mean()
    denominator = float(centered @ centered)
    if denominator == 0:
        return float("nan")
    # Each of k nearest neighbours gets 1/k; S0 = n.
    return float(np.sum(centered[:, None] * centered[neighbors])
                 / neighbors.shape[1] / denominator)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, default=PROJECT / "tmp/labels.parquet")
    parser.add_argument("--relations", type=Path, default=PROJECT / "results/station_relations.json")
    parser.add_argument("--neighbors", type=int, default=5)
    parser.add_argument("--permutations", type=int, default=999)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    relations = json.loads(args.relations.read_text(encoding="utf-8"))
    centers = relations["station_centers"]
    station_map = pd.DataFrame([
        (label, value["physical_name"], value["latitude"], value["longitude"])
        for label, value in centers.items()
    ], columns=["station", "physical_station", "latitude", "longitude"])
    con = duckdb.connect()
    con.register("station_map", station_map)
    monthly = con.execute(
        f"""WITH physical_hour AS (
          SELECT date_trunc('month', h.service_date)::DATE AS month,
            h.service_date, h.source_hour, m.physical_station,
            sum(h.origin_count) AS observed,
            sum(h.baseline_median) AS baseline
          FROM read_parquet({sql_path(args.labels)}) h
          JOIN station_map m USING (station)
          WHERE h.service_date >= DATE '2025-01-01' AND h.n_history >= 3
          GROUP BY 1,2,3,4
        )
        SELECT month, physical_station,
          avg(ln(1 + observed) - ln(1 + baseline)) AS mean_log_deviation,
          count(*) AS hourly_bins
        FROM physical_hour GROUP BY 1,2 ORDER BY 1,2"""
    ).fetchdf()
    unique_centers = station_map.drop_duplicates("physical_station").set_index("physical_station")
    results = []
    rng = np.random.default_rng(args.seed)
    for month, part in monthly.groupby("month"):
        part = part.set_index("physical_station").sort_index()
        names = list(part.index)
        coords = unique_centers.loc[names, ["latitude", "longitude"]].to_numpy(dtype="float64")
        n = len(names)
        if n <= args.neighbors:
            raise RuntimeError("Too few mapped stations for requested neighbour count")
        distance = haversine_matrix(coords)
        np.fill_diagonal(distance, np.inf)
        neighbors = np.argsort(distance, axis=1)[:, :args.neighbors]
        values = part.mean_log_deviation.to_numpy(dtype="float64")
        observed = moran(values, neighbors)
        null = np.array([moran(rng.permutation(values), neighbors)
                         for _ in range(args.permutations)])
        result = {
            "month": str(month)[:7], "physical_stations": n,
            "hourly_bins_per_station_min": int(part.hourly_bins.min()),
            "hourly_bins_per_station_max": int(part.hourly_bins.max()),
            "moran_i": round(observed, 6),
            "expected_null": -1/(n-1),
            "null_mean": round(float(null.mean()), 6),
            "null_sd": round(float(null.std(ddof=1)), 6),
            "p_positive": round(float((1 + np.sum(null >= observed)) / (args.permutations + 1)), 6),
            "p_two_sided": round(float((1 + np.sum(np.abs(null + 1/(n-1)) >= abs(observed + 1/(n-1))))
                                        / (args.permutations + 1)), 6),
        }
        results.append(result)
    output_dir = PROJECT / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(output_dir / "monthly_spatial_deviations.csv", index=False, encoding="utf-8-sig")
    report = {
        "measure": "monthly mean across observed hours of log1p(actual physical-station origin count) minus log1p(prior-date median baseline)",
        "spatial_unit": "physical station; line-specific 板橋 labels aggregated",
        "weights": f"directed {args.neighbors}-nearest physical station centers, row-standardized",
        "coordinate_source": relations["coordinate_dataset_url"],
        "permutations": args.permutations,
        "seed": args.seed,
        "null_hypothesis": "monthly station deviations are exchangeable over fixed geographic locations",
        "results": results,
        "notes": [
            "This is a monthly spatial autocorrelation test, not proof of causes or a prediction score.",
            "Only stations matched to official entrance coordinates and present in training are included.",
            "Entrance-coordinate centroids approximate stations; the network is geographic distance, not rail or OD connectivity.",
        ],
    }
    path = output_dir / "moran_all_stations.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
