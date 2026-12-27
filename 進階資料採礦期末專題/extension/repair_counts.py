"""Recover station totals from the remaining OD counts and each prune's removed mass."""
import duckdb
import numpy as np
import pandas as pd
from count_replay import CACHE, OUT, MAIN, tick_days, summarize, KEYS
from daily_ticks import SEED, sql_path
from stream_ledger import Ledger

BITS = (8, 12)
VERSIONS = ['restored', 'bits8', 'bits12']


def repair(od, hours, origin_id, destinations, n, day, width=5000, seed=SEED, precisions=BITS):
    rng = {k: np.random.default_rng([seed, int(day.replace('-', '')), k]) for k in precisions}
    removed = np.zeros((24, n), dtype=np.int64)
    saved = {k: np.zeros_like(removed) for k in precisions}
    ledgers = {}
    last = -1

    def on_prune(h, counter):
        nonlocal last
        if last != h:
            ledgers.update({k: Ledger(n, k, rng[k]) for k in precisions})
            last = h
        by_origin = np.count_nonzero(counter.reshape(-1, destinations), axis=1)
        dropped = np.zeros(n, dtype=np.int64)
        np.add.at(dropped, origin_id, by_origin)
        removed[h] += dropped
        for k, ledger in ledgers.items():
            ledger.add(dropped)
            saved[k][h] = ledger.read()

    ends = np.searchsorted(hours, np.arange(1, 25))
    snapshots, peak, prunes = summarize(od, ends, width, len(origin_id)*destinations, on_prune=on_prune)
    sums = np.zeros_like(removed)
    np.add.at(sums.T, origin_id, snapshots.reshape(24, -1, destinations).sum(axis=2).T)
    delta = np.diff(sums, axis=0, prepend=0)
    counts = {'restored': delta + removed}
    for k in precisions:
        counts[f'bits{k}'] = np.maximum(0, delta + saved[k])
    assert counts['restored'].min() >= 0
    return counts, peak, prunes, removed


def main():
    CACHE.mkdir(exist_ok=True, parents=True)
    frames = []
    logs = []
    ref = pd.read_csv(OUT/'counter_audit.csv').query('method == @MAIN').set_index('service_date')
    for day, obs, od, hours, origin_id, destinations, stations in tick_days():
        estimates, peak, prunes, removed = repair(od, hours, origin_id, destinations, len(stations), day)
        assert peak == ref.at[day, 'peak_keys'] and prunes == ref.at[day, 'prunes']
        h = obs.source_hour.to_numpy()
        s = pd.Index(stations).get_indexer(obs.station)
        for name in VERSIONS:
            obs[name] = estimates[name][h, s]
        np.testing.assert_array_equal(obs.restored, obs.origin_count)
        assert obs.restored.sum() == len(od)
        frames.append(obs)
        logs.append(dict(service_date=day, peak_keys=peak, removed=removed.sum(),
                         max_removed_in_hour=removed.max(), n=len(obs),
                         **{m: (obs[m]-obs.origin_count).abs().sum() for m in VERSIONS}))
        if len(frames)%15 == 0:
            print('Verified', len(frames), flush=True)
    f = pd.concat(frames, ignore_index=True)
    assert len(f) == 227528 and not f.duplicated(KEYS).any()
    with duckdb.connect() as db:
        db.register('all_repaired', f)
        db.execute(f"copy all_repaired to {sql_path(CACHE/'repaired.parquet')} (format parquet, compression zstd)")
    pd.DataFrame(logs).to_csv(OUT/'repair_audit.csv', index=False, lineterminator='\n')
    print('Mean absolute count error', f[VERSIONS].sub(f.origin_count, axis=0).abs().mean())


if __name__ == '__main__':
    main()
