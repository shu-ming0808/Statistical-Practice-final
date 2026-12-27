"""Isolate one day's streaming kernel. Performance runs never enable tracemalloc."""
from array import array
from pathlib import Path
import gc
import json
import os
import subprocess
import sys
import time
import tracemalloc
import numpy as np

from stream_ledger import Ledger

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT/'results/stream_forecast'
CACHE = ROOT/'tmp/xgb/stream_forecast'
FILE = CACHE/'budget_input.npz'
METHODS = ['od_dict', 'lc_raw', 'lc_exact', 'lc_12', 'od_dense', 'station_only']
N, D, SIZE, WIDTH = 119, 109, 120*109, 5000
DAY = '2026-11-30'
REPS = 5


def kernel(keys, ends, origins, method, seed, output):
    # One true sparse dictionary, rebuilt at each pruning boundary as in src/stream.py.
    lc = method.startswith('lc_')
    dense = method == 'od_dense'
    stations = method == 'station_only'
    table = array('I', [0])*SIZE if dense else {}
    prev = np.zeros(N, dtype='int64')
    pos, bound = 0, WIDTH
    rng = np.random.default_rng([seed, 20261130, 12]) if method == 'lc_12' else None
    for hour, end in enumerate(ends):
        hourly = array('I', [0])*N
        if method == 'lc_12':
            ledger = Ledger(N, 12, rng)
        if method == 'lc_exact':
            exact = array('H',[0])*N
        while pos < end:
            stop = min(bound, end) if lc else end
            block = keys[pos:stop]
            if stations:
                for k in block:
                    hourly[origins[k//D]] += 1
            elif dense:
                for k in block:
                    table[k] += 1
            else:
                for k in block:
                    table[k] = table.get(k, 0) + 1
            pos = stop
            if lc and pos == bound:
                if method == 'lc_exact':
                    for k in table:
                        exact[origins[k//D]] += 1
                elif method == 'lc_12':
                    drop = [0]*N
                    for k in table:
                        drop[origins[k//D]] += 1
                    ledger.add(np.asarray(drop, dtype='int64'))
                table = {k:v-1 for k,v in table.items() if v>1}
                bound += WIDTH
        if stations:
            output[hour] = hourly
            continue
        entries = enumerate(table) if dense else table.items()
        for k, v in entries:
            hourly[origins[k//D]] += v
        now = np.asarray(hourly, dtype='int64')
        delta = now - prev
        if method == 'lc_exact':
            delta += np.asarray(exact, dtype='int64')
        if method == 'lc_12':
            delta += ledger.read()
        output[hour] = np.maximum(delta, 0)
        prev = now
    if stations:
        return None
    threshold = len(keys) * (.001 - 1/WIDTH if lc else .001)
    entries = enumerate(table) if dense else table.items()
    return sorted(k for k,v in entries if v>=threshold)


def prepare():
    from count_replay import tick_days
    from daily_ticks import SEED
    import duckdb
    from panel import sql_path
    gen = tick_days(only=DAY)
    day, obs, od, hours, origins, nd, names = next(gen)
    gen.close()
    assert (day, len(od), nd, len(names)) == (DAY, 2300162, D, N)
    ref = duckdb.sql(f"""select a.source_hour, a.station, a.origin_count, a.daily5000, b.bits12
        from {sql_path(CACHE/'hourly.parquet')} a join {sql_path(CACHE/'repaired.parquet')} b
        using(service_date, source_hour, station) where a.service_date='{DAY}'""").df()
    assert len(ref)==len(obs)
    data = {}
    for col in ('origin_count','daily5000','bits12'):
        data[col] = ref.pivot(index='source_hour', columns='station', values=col).reindex(
            index=range(24), columns=names, fill_value=0).to_numpy('int64')
    hot = np.flatnonzero(np.bincount(od,minlength=SIZE)>=.001*len(od))
    assert len(hot)==72
    np.savez(FILE, keys=od.astype('uint16'), ends=np.searchsorted(hours,np.arange(1,25)),
             origins=origins, seed=SEED, hot=hot, **data)


def worker(method, mode):
    import psutil
    with np.load(FILE) as f:
        data = {key:f[key] for key in f.files}
    proc = psutil.Process()
    args = [memoryview(data['keys']), data['ends'].tolist(), data['origins'].tolist(),
            method, int(data['seed']), np.zeros((24,N),dtype='int64')]
    expected = data[{'lc_raw':'daily5000','lc_12':'bits12'}.get(method,'origin_count')]
    if mode.startswith('warm'):
        # Refresh the same day with dependencies already initialized.
        kernel(*args)
        args[-1].fill(-1)
    gc.collect()
    if mode.endswith('trace'):
        tracemalloc.start()
    t, cpu = time.perf_counter(), time.process_time()
    hot = kernel(*args)
    elapsed, used = time.perf_counter()-t, time.process_time()-cpu
    peak = tracemalloc.get_traced_memory()[1] if mode.endswith('trace') else None
    if mode.endswith('trace'):
        tracemalloc.stop()
    rss = getattr(proc.memory_info(), 'peak_wset', None) if mode=='time' else None
    np.testing.assert_array_equal(args[-1], expected)
    if method!='station_only':
        assert hot == data['hot'].tolist()
    print(json.dumps(dict(method=method, mode=mode, seconds=elapsed, cpu_s=used, peak_bytes=peak,
                          process_peak_bytes=rss, ticks=len(args[0]), hot=len(hot) if hot else None)))


def main():
    import pandas as pd
    prepare()
    rows = []
    for i, mode in enumerate(['time']*REPS + ['trace'] + ['warm_time']*REPS + ['warm_trace']):
        i = i % (REPS+1)
        for method in METHODS[i:]+METHODS[:i]:
            cmd = [sys.executable, str(Path(__file__).resolve()), method, mode]
            r = json.loads(subprocess.check_output(cmd, text=True))
            if mode.endswith('trace'):
                r['cpu_s']=r['seconds']=r['process_peak_bytes']=None
            rows.append(dict(repetition=i+1, **r))
        print('Validated', i+1, mode, flush=True)
    data = pd.DataFrame(rows)
    data.to_csv(OUT/'budget_runs.csv', index=False, lineterminator='\n')
    cold = data.loc[~data['mode'].str.startswith('warm')]
    warm = data.loc[data['mode'].str.startswith('warm')]
    stats = cold.groupby('method', sort=False)[['seconds','cpu_s','peak_bytes','process_peak_bytes']].median()
    stats = stats.join(warm.groupby('method')[['seconds','cpu_s','peak_bytes']].median().add_prefix('warm_'))
    for col in stats.columns:
        stats[col+'_reduction'] = 1-stats[col]/stats.at['od_dict',col]
    stats.to_csv(OUT/'budget_summary.csv',float_format='%.10g',lineterminator='\n')
    print(stats.round(5).to_string())


if __name__ == '__main__':
    if len(sys.argv)==3:
        worker(*sys.argv[1:])
    else:
        main()
