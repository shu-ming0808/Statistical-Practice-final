"""Forecast with a frozen C and common ground truth; vary only the incoming stream."""
import argparse
import duckdb
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor

from benchmark import B, SEED, holm
from count_replay import CACHE, MAIN, OUT, DAY, WIDTHS
from panel import CUTOFF, TMP, Panel, LOCAL, sql_path

INDEX = ['service_date', 'target_hour', 'site']
METHODS = [f'daily{width}' for width in WIDTHS] + ['hour5000']
CONTROL = 'counter119'
EXACT = 'exact'


def save(table, name):
    table.to_csv(OUT / f'{name}.csv', index=False, float_format='%.12g', lineterminator='\n')


def make_history(method, cutoff=CUTOFF):
    """Switch every observed station-hour from cutoff onward, including lag history."""
    if method not in METHODS + [CONTROL]:
        raise ValueError(method)
    path = CACHE / f'{method}_{cutoff:%Y%m%d}.parquet'
    with duckdb.connect(config={'threads': 3}) as db:
        db.execute(f"""copy (
            select service_date, source_hour, station, origin_count
            from {sql_path(TMP/'daily_counts.parquet')} where service_date < date '{cutoff.date()}'
            union all
            select service_date, source_hour, station, {method} as origin_count
            from {sql_path(CACHE/'hourly.parquet')} where service_date >= date '{cutoff.date()}'
        ) to {sql_path(path)} (format parquet, compression zstd)""")
    return path


def predict(reg, path, asof=None):
    panel = Panel(files=[path], asof=asof)
    groups = panel.spatial()
    columns = LOCAL + groups['system'] + groups['geo']
    assert 'target_count' not in columns and len(columns) == reg.n_features_in_
    f = panel.f
    f['site'] = panel.place_names
    rows = f.loc[f.split.eq('autumn')]
    if asof is not None:
        assert rows.target_count.isna().all()
    x = rows[columns].to_numpy('float32')
    p = reg.predict(x).astype('float64')
    pred = np.maximum(0, np.expm1(p + rows.offset.to_numpy('float64')))
    keys = rows[INDEX].astype({'service_date':'datetime64[ns]', 'target_hour':'int64'})
    return keys.assign(pred=pred).set_index(INDEX, verify_integrity=True).pred.sort_index()


def forecast():
    # Ground truth always comes from the archived exact replay, never a substitute input.
    base = pd.read_csv(TMP/'daily_predictions.csv.gz', parse_dates=['service_date'],
                       usecols=INDEX + ['target_count','spatial']).set_index(INDEX, verify_integrity=True).sort_index()
    assert len(base) == 205870 and len(base.groupby(level=[0,1])) == 1730
    assert base.groupby(level=[0,1]).size().eq(119).all()
    reg = XGBRegressor(n_jobs=4)
    reg.load_model(TMP / 'daily_spatial.ubj')
    labels = base.target_count
    predictions = pd.DataFrame(index=base.index)
    for method in [EXACT, CONTROL, MAIN] + [s for s in METHODS if s != MAIN]:
        path = TMP/'daily_counts.parquet' if method == EXACT else make_history(method)
        p = predict(reg, path)
        pd.testing.assert_index_equal(p.index, base.index)
        assert np.isfinite(p).all()
        predictions[method] = p
        if method == EXACT:
            np.testing.assert_allclose(p, base.spatial, atol=1e-6, rtol=0)
        if method == CONTROL:
            np.testing.assert_array_equal(p, predictions[EXACT])
        print(method, 'MAE', (p-labels).abs().mean(), flush=True)
    # Change just the demonstration date, for a switch with exact earlier history.
    switched = predict(reg, make_history(MAIN, pd.Timestamp(DAY)))
    pd.testing.assert_index_equal(switched.index, labels.index)
    demo = predictions.loc[DAY].copy()
    demo['main_one_day'] = switched.loc[DAY]
    demo['actual'] = labels.loc[DAY]
    np.testing.assert_array_equal(switched.loc[:'2026-11-29'], predictions[EXACT].loc[:'2026-11-29'])
    city = demo.xs('市政府', level='site')[['actual', EXACT, 'main_one_day', MAIN, CONTROL]]
    assert len(city) == 19 and city.at[18, 'actual'] == 10272
    save(city.reset_index(), 'city_hourly')
    save(demo.loc[(18,'市政府'), :].rename('count').rename_axis('method').reset_index(), 'city_hall')
    save(pd.DataFrame({'method':demo.columns[:-1], 'n':len(demo),
                       'mae':demo.drop(columns='actual').sub(demo.actual,axis=0).abs().mean().to_numpy()}), 'nov30')
    # Withhold all later hours and recreate the forecast at only the specified cutoff.
    checks = []
    for ts in ['2026-09-01 07:00','2026-10-31 12:00','2026-11-30 17:00']:
        t = pd.Timestamp(ts)
        partial = predict(reg, CACHE/f'{MAIN}_{CUTOFF:%Y%m%d}.parquet', t)
        full = predictions.loc[partial.index, MAIN]
        assert len(partial) == 119
        np.testing.assert_allclose(partial, full, atol=1e-6, rtol=0)
        checks.append(dict(last_observed_hour=ts, n=len(partial), max_abs_change=(partial-full).abs().max()))
    save(pd.DataFrame(checks), 'cutoffs')
    losses = predictions.sub(labels, axis=0).abs()
    loss_days = losses.groupby(level='service_date').sum()
    loss_days.insert(0,'n', losses.groupby(level='service_date').size())
    save(loss_days.reset_index(), 'daily_loss')
    save(losses.groupby(level='site').mean().reset_index(), 'station_mae')
    save(losses.groupby(level='target_hour').mean().reset_index(), 'hour_mae')
    save(losses.groupby(losses.index.get_level_values(0).month.rename('month')).mean().reset_index(), 'monthly_mae')
    predictions.assign(actual=labels).to_csv(CACHE/'predictions.csv.gz', compression='gzip')


def inference():
    """Recompute paired errors, matching the existing benchmark's block resampling."""
    frame = pd.read_csv(OUT/'daily_loss.csv', parse_dates=['service_date'])
    assert frame.service_date.tolist() == list(pd.date_range(CUTOFF, DAY))
    n = frame.n.to_numpy()
    assert n.sum() == 205870 and frame[CONTROL].equals(frame[EXACT])
    diff = frame[METHODS].sub(frame[EXACT],axis=0).to_numpy()
    delta = diff.sum(axis=0)/n.sum()
    result = pd.DataFrame({'method': METHODS,'mae':frame[METHODS].sum().to_numpy()/n.sum(),
                           'exact_mae':frame[EXACT].sum()/n.sum(), 'excess_mae':delta,
                           'worse_days':(diff>0).sum(axis=0)})
    for length in (7,14):
        rng = np.random.default_rng([SEED,length])
        draws = []
        for start in range(0,B,1000):
            first = rng.integers(0,len(n),size=(min(1000,B-start),-(-len(n)//length)))
            ids = ((first[:,:,None]+np.arange(length))%len(n)).reshape(len(first),-1)[:,:len(n)]
            draws.append(diff[ids].sum(axis=1)/n[ids].sum(axis=1)[:,None])
        sample = np.vstack(draws)
        lo,hi = np.quantile(sample, [.025,.975],axis=0)
        p = (1+(np.abs(sample-delta)>=np.abs(delta)).sum(axis=0))/(B+1)
        result[f'lo{length}'], result[f'hi{length}'] = lo,hi
        result[f'p{length}'], result[f'holm{length}'] = p,holm(p)
    audit = pd.read_csv(OUT/'counter_audit.csv')
    sites = pd.read_csv(OUT/'station_mae.csv')
    result['worse_stations'] = sites[METHODS].gt(sites[EXACT],axis=0).sum().to_numpy()
    for m in METHODS:
        a = audit[audit.method.eq(m)]
        assert len(a)==len(n) and a.ticks.sum()==197539933
        row = result.method.eq(m)
        result.loc[row,'trip_fraction'] = a.retained.sum()/a.ticks.sum()
        result.loc[row,'mean_daily_peak'] = a.peak_keys.mean()
        if m.startswith('daily'):
            result.loc[row,'peak_reduction'] = 1 - a.peak_keys.sum()/a.days_peak_exact.sum()
    save(result,'summary')
    # Distinguish a one-day substitution from the last day of a sustained change.
    demo = pd.read_csv(OUT/'nov30.csv').set_index('method')
    pairs = audit.loc[(audit.service_date == DAY) & (audit.method == MAIN)].iloc[0]
    demo_summary = demo.loc[['exact','main_one_day',MAIN,CONTROL]].copy()
    demo_summary['excess_mae'] = demo_summary.mae - demo.loc['exact','mae']
    demo_summary['od_peak'] = [pairs.days_peak_exact] + [pairs.peak_keys]*3
    demo_summary['peak_reduction'] = 1 - demo_summary.od_peak / pairs.days_peak_exact
    demo_summary['trip_fraction'] = [1, pairs.retained/pairs.ticks, pairs.retained/pairs.ticks, 1]
    save(demo_summary.reset_index(), 'nov30_comparison')
    print(result.round(5).to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inference-only', action='store_true')
    args = parser.parse_args()
    if not args.inference_only:
        with threadpool_limits(limits=1, user_api='blas'):
            forecast()
    inference()
