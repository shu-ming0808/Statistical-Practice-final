"""Compare fixed daily forecasts on common rows. See 逐時預測配對比較.md."""
import argparse
from pathlib import Path
from math import erfc, sqrt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results' / 'benchmark'
OUT.mkdir(exist_ok=True, parents=True)
PAIRS = [('baseline','C'), ('week','C'), ('ridge','C'), ('A','C'),
         ('B','C'), ('D','E'), ('C','E')]
B = 49999
SEED = 114225015


def save(frame, name):
    frame.to_csv(OUT / (name + '.csv'), index=False, lineterminator='\n', float_format='%.12g')


def fit():
    from sklearn.preprocessing import StandardScaler, OneHotEncoder
    from sklearn.impute import SimpleImputer
    from panel import Panel, TMP, LOCAL
    from threadpoolctl import threadpool_limits
    panel = Panel(files=[TMP / 'daily_counts.parquet'])
    groups = panel.spatial()
    cols = LOCAL + groups['system'] + groups['geo']
    cal = ['target_hour', 'weekday', 'month']
    ncols = [k for k in cols if k not in cal]
    logcols = [k for k in ncols if k.startswith('target_count_days_ago_')] + [
        'observed_count','prev_count','prev2_count','target_baseline','observed_baseline',
        'recent_observations_fallback']
    f = panel.f.copy()
    f['site'] = panel.place_names
    tr, va, te = [f.split.eq(s) for s in ('train','validation','autumn')]
    assert [tr.sum(),va.sum(),te.sum()] == [706388,132278,205870]
    assert f.loc[tr,'service_date'].max() < f.loc[va,'service_date'].min()
    assert f.loc[va,'service_date'].max() < f.loc[te,'service_date'].min()
    imp = SimpleImputer(strategy='median', add_indicator=True)
    enc = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
    scaler = StandardScaler()

    def design(mask, training=False):
        numeric = f.loc[mask,ncols].astype('float64')
        numeric[logcols] = np.log1p(numeric[logcols])
        cat = f.loc[mask,cal]
        if training:
            imp.fit(numeric)
            enc.fit(cat)
        features = np.column_stack([imp.transform(numeric),enc.transform(cat)])
        if training:
            scaler.fit(features)
        return scaler.transform(features)

    with threadpool_limits(limits=3, user_api='blas'):
        train = design(tr, True)
        valid = design(va)
        y = np.log1p(f.loc[tr,'target_count'].to_numpy('float64')) - f.loc[tr,'offset'].to_numpy('float64')
        # Center the design for an unpenalized intercept.
        center = train.mean(axis=0)
        train -= center
        gram = train.T @ train
        rhs = train.T @ (y-y.mean())
        del train

        def forecast(x, mask, coef):
            return np.maximum(0, np.expm1(f.loc[mask,'offset'].to_numpy() + y.mean() + (x-center)@coef))

        tuning = []
        coefficients = {}
        for alpha in (0.1,10,1000,10000,100000,1000000):
            beta = np.linalg.solve(gram + alpha*np.eye(len(rhs)),rhs)
            coefficients[alpha] = beta
            v = forecast(valid,va,beta)
            tuning.append(dict(alpha=alpha,validation_mae=np.mean(np.abs(v-f.loc[va,'target_count'].values))))
        chosen = min(tuning,key=lambda row:row['validation_mae'])['alpha']
        save(pd.DataFrame(tuning).assign(selected=lambda d:d.alpha==chosen),'ridge_validation')
        pred = forecast(design(te),te,coefficients[chosen])
    idx = ['service_date','target_hour','site']
    obs = f.loc[te,idx+['target_count','target_count_days_ago_7']].copy()
    obs['ridge'] = pred
    p = pd.read_csv(TMP/'daily_predictions.csv.gz',parse_dates=['service_date'])
    p = p.merge(obs,on=idx,suffixes=('','_check'),how='inner',validate='one_to_one')
    assert len(p)==205870 and (p.target_count==p.target_count_check).all()
    assert p.groupby(['service_date','target_hour']).size().eq(119).all()
    p = p.rename(columns=dict(local='A',system='B',spatial='C',pairs='D',ordered='E'))
    p['week'] = p.target_count_days_ago_7.fillna(p.baseline)
    demo = p.loc[(p.site=='市政府') & p.service_date.eq('2026-11-30'),
                 ['service_date','target_hour','target_count','A','C']].sort_values('target_hour')
    save(demo.rename(columns={'target_count':'actual'}),'city_hall')
    ok = p.target_count_days_ago_7.notna()
    scores = []
    col = ['week','baseline','ridge','A','B','C','D','E']
    assert np.isfinite(p[col].to_numpy()).all()
    for tag, mask in [('full',np.ones(len(p),bool)), ('observed_week',ok)]:
        z = p.loc[mask]
        for k in col:
            err = z[k]-z.target_count
            scores.append(dict(sample=tag,model=k,n=len(z),mae=err.abs().mean(),rmse=np.sqrt((err**2).mean())))
    save(pd.DataFrame(scores),'scores')
    p[idx+['ridge','week']].to_csv(TMP/'benchmark_predictions.csv.gz',index=False,compression='gzip')
    loss = p[col].sub(p.target_count,axis=0).abs()
    daily = loss.groupby(p.service_date).sum()
    daily.insert(0,'n',p.groupby('service_date').size())
    save(daily.reset_index(),'daily_loss')
    print('Ridge choice',chosen,'weekly fallback',(~ok).sum(),flush=True)


def holm(p):
    rank = np.argsort(p)
    a = np.empty_like(p)
    a[rank] = np.minimum(1,np.maximum.accumulate(p[rank]*np.arange(len(p),0,-1)))
    return a


def infer():
    frame = pd.read_csv(OUT/'daily_loss.csv',parse_dates=['service_date'])
    assert frame.service_date.tolist()==list(pd.date_range('2026-09-01','2026-11-30'))
    n = frame.n.to_numpy()
    assert n.sum()==205870 and n.max()==119*20 and n.min()==119*19
    diffs = np.column_stack([frame[x]-frame[y] for x,y in PAIRS])
    delta = diffs.sum(axis=0)/n.sum()
    days = len(n)
    z = (diffs-n[:,None]*delta)/n.mean()
    np.testing.assert_allclose(z.mean(axis=0),0,atol=1e-10)
    # Bartlett HAC applied to linearized daily loss differences, not station-hours.
    long_run = (z*z).sum(axis=0)/days
    for h in range(1,8):
        long_run += 2*(1-h/8)*(z[:-h]*z[h:]).sum(axis=0)/days
    se = np.sqrt(long_run/days)
    p_normal = np.array([erfc(abs(v)/sqrt(2)) for v in delta/se])
    result = pd.DataFrame(PAIRS,columns=['reference','candidate'])
    result['delta'] = delta
    result['days_better'] = (diffs>0).sum(axis=0)
    # Delete each consecutive Tuesday-to-Monday week, without refitting.
    weekly = diffs.reshape(13,7,-1).sum(axis=1)
    loo = (diffs.sum(axis=0)-weekly) / (n.sum()-n.reshape(13,7).sum(axis=1)[:,None])
    result['weeks_better'] = (weekly>0).sum(axis=0)
    result['loo_min'] = loo.min(axis=0)
    result['loo_max'] = loo.max(axis=0)
    result['hac_se'] = se
    result['hac_p_holm'] = holm(p_normal)
    for length in (7,14):
        rng = np.random.default_rng([SEED,length])
        replicas = []
        for start in range(0,B,1000):
            first = rng.integers(0,days,size=(min(1000,B-start),-(-days//length)))
            blocks = (first[:,:,None] + np.arange(length)) % days
            rows = blocks.reshape(len(first),-1)[:,:days]
            replicas.append(diffs[rows].sum(axis=1) / n[rows].sum(axis=1)[:,None])
        draws = np.vstack(replicas)
        qlo,qhi = np.quantile(draws,[.025,.975],axis=0)
        p = (1+(np.abs(draws-delta)>=np.abs(delta)).sum(axis=0))/(B+1)
        result[f'lo{length}'] = qlo
        result[f'hi{length}'] = qhi
        result[f'p{length}'] = p
        result[f'holm{length}'] = holm(p)
    save(result,'tests')
    print(result.round(6).to_string(index=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inference-only', action='store_true')
    args = parser.parse_args()
    if not args.inference_only:
        fit()
    infer()
