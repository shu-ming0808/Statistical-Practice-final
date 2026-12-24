"""Repeat the direction placebo using ten independent sets of Bernoulli draws."""
import json
import numpy as np
import duckdb
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from evaluate import TMP,RES,write,sql_path

def main():
    groups=json.loads((RES/'groups.json').read_text())
    con=duckdb.connect(config={'threads':2,'memory_limit':'500MB'})
    df=con.sql(f"""select * from read_parquet({sql_path(TMP/'features.parquet')})
                   order by service_date,observed_hour,station""").fetchdf()
    masks={k:df.split.eq(k).to_numpy() for k in ['validation','summer','autumn']}
    train=df.split.eq('train').to_numpy()
    st=df.station_id.to_numpy()
    y=df.target_count.to_numpy(dtype='float64')
    off=df.offset.to_numpy()
    target=(np.log1p(y)-off)[train]
    names=sum((groups[k] for k in ['local','od','geo','unordered','placebo']),[])
    X=df[names].to_numpy(dtype='float32',copy=True)
    rows=[]
    for seed in range(42,52):
        for i,(a,b,key) in enumerate(zip(groups['unordered'],groups['ordered'],groups['placebo'])):
            hit=df[a].to_numpy()==1
            ok=train & hit
            n=np.bincount(st[ok],minlength=119)
            freq=np.bincount(st[ok],weights=df[b].to_numpy()[ok],minlength=119)/np.maximum(n,1)
            X[hit,names.index(key)]=np.random.default_rng([seed,i]).random(hit.sum())<freq[st[hit]]
        if seed==42:
            np.testing.assert_array_equal(X[:,-6:],df[groups['placebo']].to_numpy())
        reg=HistGradientBoostingRegressor(loss='squared_error',max_iter=150,learning_rate=.1,
            max_leaf_nodes=63,min_samples_leaf=100,l2_regularization=1.,categorical_features=[0],
            early_stopping=False,random_state=42)
        with threadpool_limits(limits=3):
            reg.fit(X[train],target)
            yhat=np.maximum(0,np.expm1(reg.predict(X[~train])+off[~train]))
        row=dict(seed=seed,**{k:np.abs(y[mask]-yhat[mask[~train]]).mean() for k,mask in masks.items()})
        rows.append(row)
        print(row,flush=True)
    write(rows,'placebo_seeds')

if __name__=='__main__':main()
