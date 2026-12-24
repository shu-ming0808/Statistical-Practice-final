"""Freeze the time-replay model and compare learners with exactly the same X."""
import json
import numpy as np
import pandas as pd
import duckdb
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from panel import Panel, OUT, TMP, LOCAL, KEY, NEW, sql_path
from fit import csv,estimate
from assess import summary,compare

def main():
    p=Panel()
    groups=p.spatial()
    names=LOCAL+groups['system']+groups['geo']
    f=p.f
    train=f.split.eq('train').to_numpy()
    valid=f.split.eq('validation').to_numpy()
    test=f.split.eq('autumn').to_numpy()
    spec=json.loads((OUT/'model.json').read_text())
    reg,pred=estimate(f,names,spec['chosen'],train,~train)
    hold=f.loc[~train,KEY+['target_count']].copy().reset_index(drop=True)
    hold.station=hold.station.astype(str)
    hold['system_geo']=pred
    prev=duckdb.sql(f"select service_date,target_hour,station,system_geo from read_parquet({sql_path(TMP/'forecast.parquet')})").df()
    check=hold.merge(prev,on=KEY,validate='1:1')
    assert len(check)==len(hold)
    np.testing.assert_allclose(check.system_geo_x,check.system_geo_y,rtol=0,atol=1e-6)
    reg.save_model(OUT/'system_geo.ubj')
    spec['features']=names
    spec['variant']='system_geo'
    (OUT/'replay_model.json').write_text(json.dumps(spec,indent=2)+'\n',encoding='utf8')
    print('XGBoost reproduced.',flush=True)
    target=f.target_count.to_numpy(dtype='float64')
    off=f.offset.to_numpy(dtype='float64')
    x=f[names].to_numpy(dtype='float32')
    hgb=HistGradientBoostingRegressor(loss='squared_error',max_iter=150,learning_rate=.1,
        max_leaf_nodes=63,min_samples_leaf=100,l2_regularization=1.,early_stopping=False,random_state=42)
    hgb.fit(x[train],(np.log1p(target)-off)[train])
    hold['hgb']=np.maximum(0,np.expm1(hgb.predict(x[~train])+off[~train]))
    rows=[]
    for lab,q in [('validation',hold.loc[valid[~train]]),('autumn',hold.loc[test[~train]]),
                  ('known',hold.loc[test[~train]&(hold.station!=NEW)]),('new',hold.loc[test[~train]&(hold.station==NEW)])]:
        rows.append(dict(sample=lab,mae_xgb=summary(q,'system_geo')['mae'],mae_hgb=summary(q,'hgb')['mae'],
                         **compare(q,'system_geo','hgb')))
    csv(pd.DataFrame(rows),'matched_learners.csv')
    print(rows[1],flush=True)

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'),threadpool_limits(limits=4,user_api='openmp'):
        main()
