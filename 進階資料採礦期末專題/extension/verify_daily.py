"""Cross-check released examples, delayed labels and predictions at three truncated cutoffs."""
import json
import duckdb
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from daily_model import OUT,HELD
from panel import Panel,TMP,ROOT,LOCAL,time_index,sql_path
from networks import physical_name
from threadpoolctl import threadpool_limits

def main():
    pred=pd.read_csv(TMP/'daily_predictions.csv.gz')
    assert len(pred)==119*1730 and not pred.duplicated(['service_date','target_hour','site']).any()
    assert pred.service_date.nunique()==91 and not set(pred.service_date)&set(HELD)
    for r in pd.read_csv(OUT/'scores.csv').query("part=='autumn'").itertuples():
        assert abs((pred[r.model]-pred.target_count).abs().mean()-r.mae)<.0001
    data=TMP/'daily_counts.parquet'
    patterns=pd.read_csv(OUT/'patterns.csv')
    assert len(patterns)==118*6 and patterns.support_days.min()>=8
    checks=[]
    for s in ('2026-09-01 06:00','2026-10-31 01:00','2026-11-30 17:00'):
        t=pd.Timestamp(s)
        panel=Panel(files=[data],asof=t)
        assert len(panel.f)==119 and panel.f.target_count.isna().all()
        groups=panel.spatial()
        f=panel.f.copy()
        f['site']=panel.place_names
        features=LOCAL+groups['system']+groups['geo']
        cc=duckdb.connect()
        z=time_index(cc,[data],asof=t)
        assert z.loc[z.origin_count.notna(),'service_date'].max()<=t.normalize()
        cc.close()
        z=z[(z.service_date==t.normalize())&z.source_hour.between(t.hour-2,t.hour)&(z.n>=3)].copy()
        z['site']=z.station.map(physical_name)
        flags={(x.site,x.source_hour):x.origin_count>=50 and x.origin_count>1.3*max(1,x.med) for x in z.itertuples()}
        inputs=['pair_'+str(j) for j in range(1,7)]+['order_'+str(j) for j in range(1,7)]
        for key in inputs:f[key]=np.nan
        for p in patterns.itertuples():
            times=list(range(t.hour-2,t.hour+1))
            if not all((v,h) in flags for v in [p.first,p.second] for h in times):continue
            def hit(i,j):
                return any(flags[i,a] and flags[j,b] for a in times for b in times if a<b)
            ab=hit(p.first,p.second)
            f.loc[f.site==p.site,'order_'+str(p.rank)]=float(ab)
            f.loc[f.site==p.site,'pair_'+str(p.rank)]=float(ab or hit(p.second,p.first))
        truth=pred[(pred.service_date==s[:10])&(pred.target_hour==t.hour+1)].set_index('site').loc[f.site]
        for name,cols in [('spatial',features),('ordered',features+inputs)]:
            model=XGBRegressor(n_jobs=3)
            model.load_model(TMP/('daily_'+name+'.ubj'))
            est=np.maximum(0,np.expm1(model.predict(f[cols].to_numpy(dtype='float32')).astype('float64')+f.offset.to_numpy()))
            delta=abs(est-truth[name].to_numpy()).max()
            print(s,name,len(est),delta,flush=True)
            assert delta<0.000001
            checks.append(dict(asof=s,model=name,stations=len(est),max_abs_delta=delta))
    pd.DataFrame(checks).to_csv(OUT/'cutoff_checks.csv',index=False,lineterminator='\n')
    # Find the daily worked example. Include times in the output so each flag can be checked.
    with duckdb.connect() as cc:
        z=time_index(cc,[data])
    z=z[(z.service_date=='2025-07-11')&z.station.isin(['大橋頭站','中山','北門'])&z.source_hour.between(20,23)].copy()
    z['high']=(z.n>=3)&(z.origin_count>=50)&(z.origin_count>1.3*z.med.clip(lower=1))
    z.to_csv(OUT/'sequence_example.csv',index=False,lineterminator='\n',encoding='utf-8-sig')
    gain=pd.read_csv(OUT/'station_mae.csv')
    x=(gain.system-gain.spatial).sort_values(ascending=False).to_numpy()
    pd.DataFrame(dict(station=range(1,120),gain=x.clip(min=0),loss=x.clip(max=0))).to_csv(
        ROOT/'beamer/picture/mrt-gains.dat',index=False,sep=' ',float_format='%.6f',lineterminator='\n')
    print('all checks passed')

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):main()
