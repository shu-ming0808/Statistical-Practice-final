"""Fixed comparisons. No model selection on summer or autumn."""
import json
import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from threadpoolctl import threadpool_limits
from networks import PROJECT, sql_path

RESULTS=PROJECT/'results'
TMP=PROJECT/'tmp'

def poisson(df, y, train):
    # E[Y|X] = exposure * exp(X beta). Weighting the rate by exposure gives
    # the same unpenalized score as a log-exposure offset for the count.
    exposure=np.exp(df.offset.to_numpy(dtype='float64'))
    x=pd.DataFrame(index=df.index)
    for name in ['own_deviation_now','od_mean_t0','geo_mean_t0']:
        x[name]=df[name].fillna(0).clip(-2,2)
        x[name+'_NA']=df[name].isna().astype(float)
    x['weekend']=df.weekday.isin([0,6]).astype(float)
    indicators=pd.get_dummies(df.target_hour,prefix='hour',dtype=float)
    known=[f'hour_{h}' for h in sorted(df.loc[train,'target_hour'].unique())]
    x=pd.concat([x,indicators[known]],axis=1)
    model=PoissonRegressor(alpha=0.001, solver='lbfgs',max_iter=250,tol=1e-7)
    model.fit(x[train],y[train]/exposure[train],sample_weight=exposure[train])
    mu=model.predict(x)*exposure
    # Descriptive only: correlation, penalization and a restricted mean can inflate this.
    ratio=np.mean((y[train]-mu[train])**2/np.maximum(mu[train],1e-10))
    (RESULTS/'poisson.json').write_text(json.dumps(dict(
        train_mean_squared_pearson=float(ratio),intercept=model.intercept_,
        coefficients=dict(zip(x.columns,model.coef_))),indent=2)+'\n',encoding='utf8')
    return mu[~train]

def main():
    con=duckdb.connect(config={'threads':3,'memory_limit':'800MB'})
    f=con.execute(f"""SELECT * FROM read_parquet({sql_path(TMP/'features.parquet')})
         ORDER BY service_date,observed_hour,station""").fetchdf()
    g=json.loads((RESULTS/'groups.json').read_text())
    train=(f.split=='train').to_numpy()
    y=f.target_count.to_numpy(dtype='float64')
    offset=f.offset.to_numpy()
    hold=f.loc[~train,['service_date','station','target_hour','target_count','split','target_high']].copy()
    hold['peak']=hold.target_count>=hold.station.map(f.loc[train].groupby('station').target_count.quantile(.90))
    hold['persistence']=f.observed_count[~train]
    hold['baseline']=np.expm1(offset[~train].astype('float64')).round(1)
    for kind in ('ordered','unordered'):
        hits=f.loc[~train,g[kind]]
        hold[kind+'_seen']=hits.notna().any(axis=1)
        hold[kind+'_hit']=hits.eq(1).any(axis=1)
    plans={'local':[], 'od':['od'], 'geo':['geo'], 'both':['od','geo'],
           'unordered':['od','geo','unordered'], 'ordered':['od','geo','unordered','ordered'],
           'placebo':['od','geo','unordered','placebo'],'system':['system'],
           'system_both':['system','od','geo']}
    with threadpool_limits(limits=3):
        hold['poisson']=poisson(f,y,train)
        for name, extra in plans.items():
            keys=g['local']+sum([g[k] for k in extra],[])
            assert 'target_count' not in keys and 'target_high' not in keys
            X=f[keys].to_numpy(dtype=np.float32)
            model=HistGradientBoostingRegressor(loss='squared_error', max_iter=150,
                learning_rate=.1, max_leaf_nodes=63, min_samples_leaf=100,
                l2_regularization=1.,categorical_features=[0],early_stopping=False, random_state=42)
            model.fit(X[train],(np.log1p(y)-offset)[train])
            hold[name]=np.maximum(0,np.expm1(model.predict(X[~train])+offset[~train]))
            del model,X
            print(name,(hold[name]-hold.target_count).abs().groupby(hold.split).mean().round(4).to_dict(),flush=True)
    con.register('pred',hold)
    con.execute(f"COPY pred TO {sql_path(TMP/'predictions.parquet')} (FORMAT PARQUET,COMPRESSION ZSTD)")

if __name__=='__main__': main()
