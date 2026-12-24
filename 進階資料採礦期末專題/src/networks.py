"""Build train-only OD neighbors and official-coordinate geographic neighbors."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path

import duckdb


PROJECT = Path(__file__).resolve().parents[1]
INPUT = PROJECT / "inputs"


def sql_path(path: Path) -> str:
    return "'" + path.as_posix().replace("'", "''") + "'"


def physical_name(label: str) -> str:
    if label in {"BL板橋", "Y板橋"}:
        return "板橋"
    if label == "台北車站":
        return label
    return label.removesuffix("站")


def entrance_station(value: str) -> str:
    if value.startswith("台北車站M"):
        return "台北車站"
    if "站出" not in value:
        raise ValueError(f"無法解析出入口名稱：{value}")
    return value.split("站出", 1)[0]


def km_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(h))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hourly", type=Path, default=INPUT / "old.parquet")
    parser.add_argument("--od", type=Path, default=INPUT / "train_od.parquet")
    parser.add_argument("--entrances", type=Path, default=INPUT / "entrances.csv")
    parser.add_argument("--k", type=int, default=8)
    parser.add_argument("--output", type=Path, default=PROJECT / "results/station_relations.json")
    args = parser.parse_args()
    if args.k < 1:
        parser.error("--k must be positive")
    con = duckdb.connect()
    stations = [r[0] for r in con.execute(
        f"""SELECT DISTINCT station FROM read_parquet({sql_path(args.hourly)})
          WHERE origin_count IS NOT NULL
            AND service_date < DATE '2024-01-01' ORDER BY station"""
    ).fetchall()]
    station_set = set(stations)
    glob = args.od
    od_rows = con.execute(
        f"""SELECT origin_station, destination_station, sum(passengers)::BIGINT
          FROM read_parquet({sql_path(glob)})
          WHERE origin_station <> destination_station
          GROUP BY 1,2"""
    ).fetchall()
    weights: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for origin, destination, weight in od_rows:
        if origin in station_set and destination in station_set:
            weights[origin][destination] += weight
            weights[destination][origin] += weight
    od_neighbors = {
        station: [
            {"station": other, "weight": weight}
            for other, weight in sorted(weights[station].items(), key=lambda x: (-x[1], x[0]))[:args.k]
        ]
        for station in stations
    }
    coords: dict[str, list[tuple[float, float]]] = defaultdict(list)
    with args.entrances.open(encoding="cp950", newline="") as source:
        for row in csv.DictReader(source):
            name = entrance_station(row["出入口名稱"])
            coords[name].append((float(row["緯度"]), float(row["經度"])))
    centers = {
        name: (sum(p[0] for p in points) / len(points),
               sum(p[1] for p in points) / len(points))
        for name, points in coords.items()
    }
    unmatched = [station for station in stations if physical_name(station) not in centers]
    geo_neighbors = {}
    for station in stations:
        this_name = physical_name(station)
        if this_name not in centers:
            geo_neighbors[station] = []
            continue
        nearby = [
            (other, km_distance(centers[this_name], centers[physical_name(other)]))
            for other in stations
            if physical_name(other) != this_name and physical_name(other) in centers
        ]
        geo_neighbors[station] = [
            {"station": other, "distance_km": round(dist, 5)}
            for other, dist in sorted(nearby, key=lambda x: (x[1], x[0]))[:args.k]
        ]
    report = {
        "training_cutoff_exclusive": "2024-01-01",
        "od_source": glob.name,
        "coordinate_source": args.entrances.name,
        "coordinate_sha256": hashlib.sha256(args.entrances.read_bytes()).hexdigest(),
        "coordinate_dataset_url": "https://data.taipei/dataset/detail?id=cfa4778c-62c1-497b-b704-756231de348b",
        "k": args.k,
        "training_station_labels": len(stations),
        "coordinate_physical_stations": len(centers),
        "unmatched_station_labels": unmatched,
        "od_neighbors": od_neighbors,
        "geo_neighbors": geo_neighbors,
        "station_centers": {
            station: {"latitude": centers[physical_name(station)][0],
                      "longitude": centers[physical_name(station)][1],
                      "physical_name": physical_name(station)}
            for station in stations if physical_name(station) in centers
        },
        "notes": [
            "OD weights are bidirectional historical journey totals, not adjacent rail links.",
            "Only training-period OD data determine OD neighbors.",
            "Geographic centers are means of official entrance coordinates, not station platforms.",
            "Distinct source labels for the same physical station are excluded from each other's geographic neighbor list.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: report[key] for key in (
        "training_station_labels", "coordinate_physical_stations", "unmatched_station_labels", "k"
    )}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
