"""Replay the same 91 synthetic tick files as the daily stream study.

Vectorization batches only ticks between consecutive pruning/hour boundaries.
The dense scratch arrays make this an emulator of active keys, not a RAM profiler.
"""
import json
import duckdb
import numpy as np
import pandas as pd

from daily_ticks import ROOT, STORE, DAY, sql_path
from networks import physical_name
from panel import TMP, CUTOFF

CACHE = TMP / 'stream_forecast'
OUT = ROOT / 'results' / 'stream_forecast'
WIDTHS = (2000, 5000, 10000)
MAIN = 'daily5000'
KEYS = ['service_date', 'source_hour', 'station']


def summarize(keys, ends, width, size, reset=False, on_prune=None):
    """Return each hour-end counter snapshot, peak nonzero keys, and pruning count."""
    counter = np.zeros(size, dtype=np.int32)
    snapshots = np.empty((len(ends), size), dtype=counter.dtype)
    start = peak = prunes = 0
    boundary = width
    for h, end in enumerate(ends):
        if reset:
            counter.fill(0)
            boundary = start + width
        while start < end:
            stop = min(boundary, end)
            counter += np.bincount(keys[start:stop], minlength=size).astype('int32')
            peak = max(peak, np.count_nonzero(counter))
            if stop == boundary:
                if on_prune is not None:
                    on_prune(h, counter)
                np.maximum(counter - 1, 0, out=counter)
                boundary += width
                prunes += 1
            start = stop
        snapshots[h] = counter
    return snapshots, peak, prunes


def station_counts(snapshots, origin_id, destinations, stations, reset):
    """Sum surviving counts by physical origin before differencing. Floor negatives at 0."""
    raw = snapshots.reshape(len(snapshots), len(origin_id), destinations).sum(axis=2)
    totals = np.zeros((len(raw), stations), dtype=np.int64)
    np.add.at(totals.T, origin_id, raw.T)
    change = totals if reset else np.diff(totals, axis=0, prepend=0)
    return np.maximum(change, 0), int((change < 0).sum())


def replay_day(keys, hours, origin_id, destinations, nsites):
    size = len(origin_id) * destinations
    ends = np.searchsorted(hours, np.arange(1, 25))
    # Side channel: count only origins, reset at each hour. One station counter per site.
    station_stream = origin_id[keys // destinations]
    exact = np.array([np.bincount(chunk, minlength=nsites)
                      for chunk in np.split(station_stream, ends[:-1])])
    table = np.bincount(keys, minlength=size)
    hot = table >= len(keys) * .001
    baseline = np.count_nonzero(table)
    scenarios = {'counter119': exact}
    stats = []
    for width, reset in [*((width, False) for width in WIDTHS), (5000, True)]:
        name = 'hour5000' if reset else f'daily{width}'
        snapshots, peak, prunes = summarize(keys, ends, width, size, reset)
        reconstructed, clipped = station_counts(snapshots, origin_id, destinations, nsites, reset)
        assert np.all(reconstructed <= exact)
        scenarios[name] = reconstructed
        summary = dict(method=name, ticks=len(keys), days_peak_exact=baseline,
                       peak_keys=peak, prunes=prunes, negative_station_hours=clipped,
                       retained=int(reconstructed.sum()))
        if not reset:
            residual = snapshots[-1]
            assert prunes == len(keys) // width
            assert np.all((residual <= table) & (residual >= table - prunes))
            selected = residual >= len(keys) * (.001 - 1 / width)
            assert np.all(selected[hot])
            summary.update(true_hot=int(hot.sum()), extra=int(selected.sum()-hot.sum()),
                           final_keys=np.count_nonzero(residual))
        stats.append(summary)
    return scenarios, stats


def tick_days(only=None):
    with duckdb.connect(config={'threads': 3, 'memory_limit': '1250MB'}) as db:
        reference = db.sql(f"""select service_date, source_hour, station, origin_count
            from {sql_path(TMP/'daily_counts.parquet')} where service_date >= '2026-09-01'
            order by 1,2,3""").df()
        stations = sorted(reference.station.unique())
        assert len(stations) == 119 and reference.service_date.min() == CUTOFF
        maps = {}
        for field in ['origin_station', 'destination_station']:
            labels = db.sql(f"select distinct {field} from {sql_path(ROOT/'inputs/daily_replay.parquet')} order by 1").df()[field].tolist()
            maps[field] = labels
            db.register('map_' + field, pd.DataFrame({field: labels, 'idx': np.arange(len(labels), dtype='int32')}))
        physical = list(map(physical_name, stations))
        assert len(set(physical)) == len(stations)
        origin_id = np.array([physical.index(physical_name(k)) for k in maps['origin_station']])
        destinations = len(maps['destination_station'])
        assert (len(origin_id), destinations) == (120, 109)
        manifest = pd.read_csv(ROOT/'results/daily/ticks_by_day.csv').set_index('service_date')
        for day, group in reference.groupby('service_date', sort=True):
            date = day.strftime('%Y-%m-%d')
            if only is not None and date != only:
                continue
            path = STORE / (date + '.parquet')
            if not path.exists():
                raise FileNotFoundError(f'{path} missing. Run daily_ticks.py --all first.')
            # Explicit tick_id order keeps the original seeded tie breaks.
            records = db.sql(f"""select tick_id, source_hour, o.idx*{destinations}+d.idx as od
                from {sql_path(path)}
                join map_origin_station o using(origin_station)
                join map_destination_station d using(destination_station)
                where service_date='{date}' and is_synthetic
                order by tick_id""").fetchnumpy()
            ids = records['tick_id']
            hours = records['source_hour']
            assert len(ids) == manifest.at[date, 'synthetic_ticks']
            assert np.array_equal(ids, np.arange(1, len(ids)+1, dtype='int32'))
            assert (hours[:-1] <= hours[1:]).all() and 0 <= hours[0] <= hours[-1] < 24
            assert len(group) == len(stations) * manifest.at[date, 'source_hours']
            yield date, group.copy(), records['od'], hours, origin_id, destinations, stations


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    frames, summaries = [], []
    for date, obs, od, hours, origin_id, destinations, stations in tick_days():
        streams, counts = replay_day(od, hours, origin_id, destinations, len(stations))
        s = pd.Index(stations).get_indexer(obs.station)
        h = obs.source_hour.to_numpy()
        for method, cube in streams.items():
            obs[method] = cube[h, s]
        np.testing.assert_array_equal(obs.counter119, obs.origin_count)
        assert obs.origin_count.sum() == len(od)
        frames.append(obs)
        summaries.extend(dict(service_date=date, **m) for m in counts)
        if len(frames) % 10 == 0 or date == DAY:
            print('Verified', len(frames), date, 'daily5000 keys', counts[1]['peak_keys'], flush=True)
    daily = pd.DataFrame(summaries)
    all_counts = pd.concat(frames, ignore_index=True)
    assert len(frames) == 91 and all_counts.origin_count.sum() == 197539933
    assert not all_counts.duplicated(KEYS).any()
    demo = daily[daily.service_date.eq(DAY)].set_index('method')
    original = json.loads((ROOT/'results/daily/stream.json').read_text())['frequency']
    for entry in original:
        width = entry['bucket']
        if width:
            for k in ['peak_keys','final_keys','true_hot','extra']:
                assert demo.at[f'daily{width}',k] == entry[k], (width, k)
        else:
            assert demo.at[MAIN,'days_peak_exact'] == entry['peak_keys']
    with duckdb.connect() as db:
        db.register('hourly', all_counts)
        db.execute(f"copy hourly to {sql_path(CACHE/'hourly.parquet')} (format parquet, compression zstd)")
    daily.to_csv(OUT/'counter_audit.csv', index=False, lineterminator='\n', float_format='%.0f')
    print(daily.groupby('method').agg({'peak_keys':'mean', 'days_peak_exact':'mean',
            'negative_station_hours':'sum','retained':'sum'}).to_string(), flush=True)


if __name__ == '__main__':
    main()
