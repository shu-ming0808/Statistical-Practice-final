"""Compare stronger local history, observed neighbor deviations and matched event order."""

from __future__ import annotations

import json
from itertools import combinations


import duckdb
import numpy as np
import pandas as pd

from networks import PROJECT, sql_path
BASE = [
    "station_id", "target_hour", "weekday", "month", "observed_count",
    "prev_count", "prev2_count", "target_baseline", "observed_baseline",
    "target_n_history",
]

DATA = PROJECT / "tmp"
RESULTS = PROJECT / "results"
PAIR_LIMIT = 6
MIN_SUPPORT_DAYS = 8


def earlier_hour(values, lag):
    shifted = np.full(values.shape, np.nan, dtype=np.float32)
    shifted[:, lag:] = values[:, :-lag]
    return shifted


def event_pair(first, second):
    """Extend a one-event prefix within the same three source hours."""
    first_now, first_prev, first_old = (arr == 1 for arr in first)
    second_now, second_prev, second_old = (arr == 1 for arr in second)
    forward = (first_prev & second_now) | (first_old & (second_prev | second_now))
    reverse = (second_prev & first_now) | (second_old & (first_prev | first_now))
    # Require both stations to be observed throughout the available window.
    # The 00–01 and 05–23 blocks have separate opening edges.
    hours = np.arange(first[0].shape[1])[None, :]
    usable = (hours == 1) | (hours >= 6)
    third_exists = hours >= 7
    complete = (usable & np.isfinite(first[0]) & np.isfinite(second[0])
                & np.isfinite(first[1]) & np.isfinite(second[1])
                & (~third_exists | (np.isfinite(first[2]) & np.isfinite(second[2]))))
    return forward, reverse, complete


def networks_and_pairs(count, background, events, stations, relations, train_day):
    station_index = {station: i for i, station in enumerate(stations)}
    centers = relations["station_centers"]
    deviation = np.clip(np.log1p(count) - np.log1p(background), -2, 2)
    deviations = [deviation, earlier_hour(deviation, 1), earlier_hour(deviation, 2)]
    batches = {name: {} for name in ("od", "geo", "unordered", "ordered")}
    for kind in ("od", "geo"):
        batches[kind] = {f"{kind}_mean_t{lag}": np.full_like(count, np.nan) for lag in range(3)}
        batches[kind][f"{kind}_positive_t0"] = np.full_like(count, np.nan)
        batches[kind][f"{kind}_negative_t0"] = np.full_like(count, np.nan)
        batches[kind][f"{kind}_available_t0"] = np.full_like(count, np.nan)
    for kind in ("unordered", "ordered"):
        batches[kind] = {f"{kind}_pair_{i+1}": np.full_like(count, np.nan)
                         for i in range(PAIR_LIMIT)}

    event_lags = (events, earlier_hour(events, 1), earlier_hour(events, 2))
    patterns = {}
    for target_id, target in enumerate(stations):
        candidates = {}
        for kind in ("od", "geo"):
            neighbors = relations[f"{kind}_neighbors"][target]
            indices, weights, seen = [], [], {centers[target]["physical_name"]}
            for neighbor in neighbors:
                name = neighbor["station"]
                physical = centers[name]["physical_name"]
                if physical in seen:
                    continue
                seen.add(physical)
                index = station_index[name]
                indices.append(index)
                weight = neighbor["weight"] if kind == "od" else 1 / (0.1 + neighbor["distance_km"])
                weights.append(weight)
                candidates.setdefault(physical, index)
            weights = np.asarray(weights, dtype=np.float32)

            for lag, values in enumerate(deviations):
                values = values[:, :, indices]
                known = np.isfinite(values)
                denominator = (known * weights).sum(axis=2)
                denominator[denominator <= 0] = np.nan
                values = np.where(known, values, 0)
                batches[kind][f"{kind}_mean_t{lag}"][:, :, target_id] = (
                    (values * weights).sum(axis=2) / denominator
                )
                if lag == 0:
                    for name, only_one_sign in (("positive", values.clip(min=0)),
                                                ("negative", values.clip(max=0))):
                        batches[kind][f"{kind}_{name}_t0"][:, :, target_id] = (
                            (only_one_sign * weights).sum(axis=2) / denominator
                        )
                    batches[kind][f"{kind}_available_t0"][:, :, target_id] = known.sum(axis=2)

        pair_support = []
        target_observed = np.isfinite(count[:, :, target_id])
        has_target = target_observed & np.roll(target_observed, -1, axis=1)
        has_target[:, -1] = False
        for i, j in combinations(sorted(candidates.values()), 2):
            forward, reverse, complete = event_pair([v[:, :, i] for v in event_lags],
                                                     [v[:, :, j] for v in event_lags])
            # Only forecast issue hours with a known adjacent target count contribute.
            counts = [int(np.any((hits & complete & has_target)[train_day], axis=1).sum())
                      for hits in (forward, reverse)]
            if max(counts) >= MIN_SUPPORT_DAYS:
                pair_support.append((max(counts), i, j, counts[0] >= counts[1]))
        selected = sorted(pair_support, key=lambda rec: (-rec[0], rec[1], rec[2]))[:PAIR_LIMIT]
        patterns[target] = []
        for k, (support, i, j, direct) in enumerate(selected, 1):
            forward, reverse, complete = event_pair([v[:, :, i] for v in event_lags],
                                                     [v[:, :, j] for v in event_lags])
            unordered = forward | reverse
            # Both versions share identical missingness and use the same named pair.
            batches["unordered"][f"unordered_pair_{k}"][:, :, target_id] = np.where(
                complete, unordered, np.nan
            )
            batches["ordered"][f"ordered_pair_{k}"][:, :, target_id] = np.where(
                complete, forward if direct else reverse, np.nan
            )
            left, right = (i, j) if direct else (j, i)
            patterns[target].append({"first": stations[left], "second": stations[right],
                                     "training_days": support})
    return batches, patterns


def history(con):
    return con.execute(f"""
        SELECT service_date, source_hour, station, origin_count, high_flag,
            CASE WHEN n_history >= 3 THEN baseline_median END AS recent_baseline,
            median(origin_count) OVER past AS last_six_median,
            date_diff('day', lag(service_date) OVER seq, service_date) AS days_since_similar
        FROM read_parquet({sql_path(DATA / "labels.parquet")})
        WINDOW seq AS (PARTITION BY station, source_hour, is_weekend ORDER BY service_date),
            past AS (seq ROWS BETWEEN 6 PRECEDING AND 1 PRECEDING)
    """).fetchdf()


def make_features(con):
    frame = con.execute("""
        SELECT a.service_date, a.source_hour AS observed_hour, a.station, b.origin_count AS target_count,
            b.source_hour AS target_hour, dayofweek(a.service_date) AS weekday, month(a.service_date) AS month,
            a.origin_count AS observed_count, p.origin_count AS prev_count, q.origin_count AS prev2_count,
            CASE WHEN b.n_history>=3 THEN b.baseline_median END AS target_baseline,
            CASE WHEN a.n_history>=3 THEN a.baseline_median END AS observed_baseline,
            b.n_history AS target_n_history,
            CASE WHEN year(a.service_date)<2024 THEN 'train'
                 WHEN year(a.service_date)=2024 THEN 'validation'
                 WHEN a.service_date<'2026-09-01' THEN 'summer' ELSE 'autumn' END AS split
        FROM labels a JOIN labels b ON a.service_date=b.service_date AND a.station=b.station
           AND b.source_hour=a.source_hour+1
        LEFT JOIN labels p ON a.service_date=p.service_date AND a.station=p.station AND p.source_hour=a.source_hour-1
        LEFT JOIN labels q ON a.service_date=q.service_date AND a.station=q.station AND q.source_hour=a.source_hour-2
        WHERE a.station IN (SELECT DISTINCT station FROM labels WHERE year(service_date)<2024)
        ORDER BY a.service_date, observed_hour, a.station
    """).fetchdf()
    stations = sorted(frame.station.unique())
    frame["station_id"] = pd.Categorical(frame.station, categories=stations).codes
    history_frame = history(con)
    dates = pd.DatetimeIndex(history_frame.service_date.unique()).sort_values()
    dates_index = dates.get_indexer(history_frame.service_date)
    stations_index = pd.Index(stations).get_indexer(history_frame.station)
    keep = stations_index >= 0
    hour_index = history_frame.source_hour.to_numpy(dtype=int)
    cube_shape = (len(dates), 24, len(stations))

    def cube(column):
        values = np.full(cube_shape, np.nan, dtype=np.float32)
        values[dates_index[keep], hour_index[keep], stations_index[keep]] = history_frame[
            column
        ].to_numpy(dtype=np.float32, na_value=np.nan)[keep]
        return values

    count = cube("origin_count")
    recent = cube("recent_baseline")
    fallback = cube("last_six_median")
    recency = cube("days_since_similar")
    events = cube("high_flag")
    background = np.where(np.isfinite(recent), recent, fallback)
    del history_frame
    d = dates.get_indexer(frame.service_date)
    h = frame.observed_hour.to_numpy(dtype=int)
    s = frame.station_id.to_numpy(dtype=int)
    target_h = h + 1
    y = frame.target_count.to_numpy(dtype=np.float64)
    assert np.array_equal(count[d, target_h, s], y)

    frame["recent_observations_fallback"] = fallback[d, target_h, s]
    frame["days_since_similar"] = recency[d, target_h, s]
    frame["own_deviation_now"] = np.log1p(count[d, h, s]) - np.log1p(background[d, h, s])
    for lag_days in (1, 7, 14):
        prior = dates.get_indexer(dates - pd.Timedelta(days=lag_days))[d]
        frame[f"target_count_days_ago_{lag_days}"] = np.where(
            prior >= 0, count[np.maximum(prior, 0), target_h, s], np.nan
        )
    new_local = ["recent_observations_fallback", "days_since_similar", "own_deviation_now",
                 "target_count_days_ago_1", "target_count_days_ago_7", "target_count_days_ago_14"]
    offset = np.log1p(np.where(np.isfinite(background[d, target_h, s]),
                               background[d, target_h, s], count[d, h, s]))
    relations = json.loads((RESULTS / "station_relations.json").read_text(encoding="utf-8"))
    batches, patterns = networks_and_pairs(count, background, events, stations,
                                           relations, dates.year < 2024)
# Equal-weight common movement among all other physical locations, with no target leakage.
    common = np.clip(np.log1p(count) - np.log1p(background), -2, 2)
    numer = np.nansum(common, axis=2, dtype=np.float64)
    denom = np.isfinite(common).sum(axis=2)
    other = np.full_like(common, np.nan)
    names = np.array([relations['station_centers'][x]['physical_name'] for x in stations])
    for j, name in enumerate(names):
        own = common[:, :, names == name]
        total = numer - np.nansum(own, axis=2)
        n = denom - np.isfinite(own).sum(axis=2)
        np.divide(total, n, out=other[:, :, j], where=n > 0)
    batches['system'] = {f'system_{i}': earlier_hour(other, i) if i else other for i in range(3)}
    groups = {'local': BASE + new_local}
    for key, arrays in batches.items():
        groups[key] = list(arrays)
        for name, values in arrays.items():
            frame[name] = values[d,h,s]
    frame['offset'] = offset
    frame['target_high'] = events[d,target_h,s]  # evaluation only
    train = (frame.split == 'train').to_numpy()
    # Placebo directions: Bernoulli rate among unordered hits per station/rank, learned on train only.
    groups['placebo'] = []
    for i, (a,b) in enumerate(zip(groups['unordered'],groups['ordered'])):
        # Separate RNGs by rank so that appending future dates cannot change training draws.
        rng = np.random.default_rng([42, i])
        active = frame[a].to_numpy()==1
        valid = train & active
        hits = np.bincount(s[valid], minlength=len(stations))
        directed = np.bincount(s[valid], weights=frame[b].to_numpy()[valid], minlength=len(stations))
        p = directed / np.maximum(hits,1)
        random_direction = frame[a].to_numpy().copy()
        random_direction[active] = (rng.random(active.sum()) < p[s[active]]).astype(float)
        key = f'placebo_{i+1}'
        frame[key] = random_direction
        groups['placebo'].append(key)
    (RESULTS/'patterns.json').write_text(json.dumps(patterns,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    (RESULTS/'groups.json').write_text(json.dumps(groups,indent=2)+'\n',encoding='utf8')
    assert not set(sum(groups.values(),[])) & {'target_high','target_count'}
    assert not frame.duplicated(['service_date','station','observed_hour']).any()
    assert np.all(frame.target_hour == frame.observed_hour+1)
    print(frame.groupby('split').size(), flush=True)
    con.register('derived',frame)
    con.execute(f"COPY derived TO {sql_path(DATA/'features.parquet')} (FORMAT PARQUET,COMPRESSION ZSTD)")


def prepare(con, paths):
    files = ','.join(map(sql_path,paths))
    con.execute(f"""
        COPY (WITH recent AS (
            SELECT *, dayofweek(service_date) IN (0,6) AS is_weekend,
              median(origin_count) OVER win AS baseline_median,
              count(*) OVER win AS n_history
            FROM read_parquet([{files}])
            WINDOW win AS (PARTITION BY station,source_hour,dayofweek(service_date) IN (0,6)
              ORDER BY service_date RANGE BETWEEN INTERVAL '14' DAY PRECEDING AND INTERVAL '1' DAY PRECEDING))
        SELECT *, CASE WHEN n_history>=3 THEN origin_count>=50 AND
          origin_count>1.3*greatest(baseline_median,1) END AS high_flag FROM recent
        ORDER BY 1,2,3) TO {sql_path(DATA/'labels.parquet')} (FORMAT PARQUET,COMPRESSION ZSTD)
    """)
    con.execute(f"CREATE VIEW labels AS SELECT * FROM read_parquet({sql_path(DATA/'labels.parquet')})")


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--development-only',action='store_true')
    args=parser.parse_args()
    DATA.mkdir(exist_ok=True)
    con=duckdb.connect(config={'threads':3,'memory_limit':'800MB'})
    files=[PROJECT/'inputs/old.parquet']
    if not args.development_only:
        files.append(PROJECT/'inputs/new.parquet')
    prepare(con,files)
    make_features(con)
