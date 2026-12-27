"""Change only the rounding seed. Keep tick order, model and scoring rows fixed."""
import duckdb
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from threadpoolctl import threadpool_limits
from repair_counts import repair, tick_days, CACHE, sql_path, SEED
from stream_forecast import INDEX, TMP, CUTOFF, predict, save, OUT


def main():
    seeds = [SEED+1, SEED+2]
    frames = []
    for day, obs, od, hours, origin_id, destinations, stations in tick_days():
        for seed in seeds:
            counts, _, _, _ = repair(od, hours, origin_id, destinations, len(stations), day,
                                     seed=seed, precisions=(12,))
            s = pd.Index(stations).get_indexer(obs.station)
            h = obs.source_hour.to_numpy()
            np.testing.assert_array_equal(counts['restored'][h,s], obs.origin_count)
            obs[f'v{seed}'] = counts['bits12'][h,s]
        frames.append(obs)
        if len(frames)%30==0:
            print('Checked', len(frames), flush=True)
    counts = pd.concat(frames, ignore_index=True)
    base = pd.read_csv(CACHE/'repair_predictions.csv.gz', parse_dates=['service_date']).set_index(INDEX).sort_index()
    reg = XGBRegressor(n_jobs=4)
    reg.load_model(TMP/'daily_spatial.ubj')
    out = []
    daily = pd.DataFrame()
    for seed in [SEED] + seeds:
        if seed == SEED:
            pred = base.bits12
        else:
            path = CACHE/f'rounding_{seed}.parquet'
            with duckdb.connect() as db:
                db.register('estimates', counts)
                db.execute(f"""copy (
                    select service_date, source_hour, station, origin_count
                    from {sql_path(TMP/'daily_counts.parquet')} where service_date < date '{CUTOFF.date()}'
                    union all select service_date, source_hour, station, v{seed} as origin_count
                    from estimates
                ) to {sql_path(path)} (format parquet, compression zstd)""")
            pred = predict(reg, path)
        pd.testing.assert_index_equal(pred.index, base.index)
        d = (pred-base.actual).abs() - (base.exact-base.actual).abs()
        assert len(d) == 205870 and np.isfinite(d).all()
        daily[f'v{seed}'] = d.groupby(level='service_date').sum()
        out.append(dict(seed=seed, n=len(d), mae=(pred-base.actual).abs().mean(), delta=d.mean(),
                        max_pred_change=(pred-base.exact).abs().max(),
                        changed=int(((pred-base.exact).abs()>1e-7).sum())))
    save(daily.reset_index(), 'rounding_by_day')
    save(pd.DataFrame(out), 'rounding_check')
    print(pd.DataFrame(out).to_string(index=False))


if __name__ == '__main__':
    with threadpool_limits(limits=1, user_api='blas'):
        main()
