"""Paired comparison of restored and finite-precision ledger forecasts."""
import argparse
import duckdb
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from xgboost import XGBRegressor
from benchmark import SEED, B, holm
from count_replay import CACHE, DAY, OUT
from panel import TMP, sql_path, CUTOFF
from repair_counts import VERSIONS
from stream_forecast import INDEX, predict, save

MARGIN = 1.0


def run():
    reg = XGBRegressor(n_jobs=4)
    reg.load_model(TMP/'daily_spatial.ubj')
    ref = pd.read_csv(CACHE/'predictions.csv.gz', parse_dates=['service_date']).set_index(INDEX).sort_index()
    p = ref[['exact']].copy()
    for m in VERSIONS:
        path = CACHE/(m + '.parquet')
        with duckdb.connect(config={'threads': 3}) as db:
            db.execute(f"""copy (
                select service_date, source_hour, station, origin_count
                from {sql_path(TMP/'daily_counts.parquet')} where service_date < date '{CUTOFF.date()}'
                union all
                select service_date, source_hour, station, {m} as origin_count
                from {sql_path(CACHE/'repaired.parquet')} where service_date >= date '{CUTOFF.date()}'
            ) to {sql_path(path)} (format parquet, compression zstd)""")
        pred = predict(reg, path)
        pd.testing.assert_index_equal(pred.index, ref.index)
        assert np.isfinite(pred).all()
        p[m] = pred
        print(m, (p[m]-ref.actual).abs().mean(), flush=True)
    np.testing.assert_allclose(p.restored, p.exact, rtol=0, atol=1e-8)
    # Re-run the exact model in memory, avoiding CSV round-trip differences.
    exact = predict(reg, TMP/'daily_counts.parquet')
    pd.testing.assert_series_equal(exact, p.restored, check_names=False, check_exact=True)
    p['exact'] = exact
    errors = p.sub(ref.actual, axis=0).abs()
    g = errors.groupby(level='service_date')
    daily = g.sum()
    daily.insert(0, 'n', g.size())
    save(daily.reset_index(), 'repair_daily_loss')
    save(errors.groupby(level='site').mean().reset_index(), 'repair_station_mae')
    save(p.loc[DAY].assign(actual=ref.actual.loc[DAY]).reset_index(), 'repair_nov30')
    p.assign(actual=ref.actual).to_csv(CACHE/'repair_predictions.csv.gz', compression='gzip')


def report():
    f = pd.read_csv(OUT/'repair_daily_loss.csv', parse_dates=['service_date'])
    assert f.service_date.tolist() == list(pd.date_range(CUTOFF, DAY))
    assert f.restored.equals(f.exact) and f.n.sum() == 205870
    audit = pd.read_csv(OUT/'repair_audit.csv')
    assert audit.restored.sum() == 0 and audit.n.sum() == 227528
    cols = VERSIONS[1:]
    d = f[cols].sub(f.exact, axis=0).to_numpy()
    n = f.n.to_numpy()
    delta = d.sum(axis=0)/n.sum()
    rows = []
    for length in [7, 14]:
        rng = np.random.default_rng([SEED, length])
        samples = []
        for k in range(0, B, 1000):
            start = rng.integers(0, len(n), size=(min(1000, B-k), -(-len(n)//length)))
            ids = ((start[:,:,None]+np.arange(length))%len(n)).reshape(len(start), -1)[:,:len(n)]
            samples.append(d[ids].sum(axis=1)/n[ids].sum(axis=1)[:, None])
        centered = np.vstack(samples) - delta
        def prob(test):
            return (1+test.sum(axis=0))/(B+1)
        p = prob(np.abs(centered) >= np.abs(delta))
        lo95,lo90,hi90,hi95 = np.quantile(delta-centered, [.025,.05,.95,.975], axis=0)
        p_low = prob(centered >= delta+MARGIN)
        p_high = prob(centered <= delta-MARGIN)
        equiv = np.maximum(p_low,p_high)
        for i, name in enumerate(cols):
            rows.append(dict(block=length, method=name, input_mae=audit[name].sum()/audit.n.sum(),
                exact_mae=f.exact.sum()/n.sum(), mae=f[name].sum()/n.sum(), delta=delta[i],
                lo95=lo95[i], hi95=hi95[i], p=p[i], holm_diff=holm(p)[i],
                margin=MARGIN, lo90=lo90[i], hi90=hi90[i], p_low=p_low[i], p_high=p_high[i],
                tost=equiv[i], holm_tost=holm(equiv)[i]))
    result = pd.DataFrame(rows)
    save(result, 'repair_inference')
    print(result.round(6).to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inference-only', action='store_true')
    if not parser.parse_args().inference_only:
        with threadpool_limits(limits=1, user_api='blas'):
            run()
    report()
