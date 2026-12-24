"""A held-out, one-step spatiotemporal residual correction for the station panel."""
import duckdb
import numpy as np
import pandas as pd
from panel import OUT, TMP, sql_path
from spatial import haversine_matrix
from evaluate import interval
from lisa import save

def make_frame(p,centers):
    p=p.groupby(['service_date','target_hour','place'],as_index=False)[['target_count','system_geo']].sum()
    p=p.sort_values(['service_date','target_hour','place']).reset_index(drop=True)
    e=np.log1p(p.target_count)-np.log1p(p.system_geo)
    q=p.assign(err=e).pivot(index=['service_date','target_hour'],columns='place',values='err')
    loc=centers.loc[q.columns]
    dist=haversine_matrix(loc[['lat','lon']].to_numpy())
    np.fill_diagonal(dist,np.inf)
    near=dist.argsort(axis=1)[:,:5]
    assert np.isfinite(q.to_numpy()).all()
    x=q.to_numpy()
    world=(x.sum(axis=1,keepdims=True)-x)/(len(loc)-1)
    lag=x[:,near].mean(axis=2)
    # Exact join on clock time. No cross-date or missing-bin substitution.
    key=['service_date','target_hour','place']
    f=p[key].copy()
    f['target_hour']+=1
    f['own']=x.ravel()
    f['other']=world.ravel()
    f['nearby']=lag.ravel()
    f['previous']=f.target_hour-1
    out=p.assign(err=e).merge(f,on=key,how='left',validate='1:1')
    ok=out.previous.notna()
    assert (out.loc[ok,'previous']==out.loc[ok,'target_hour']-1).all()
    assert np.array_equal(out.loc[ok,'own'],out.err.shift(len(loc)).loc[ok])
    return out

def main():
    table=duckdb.sql(f"""select service_date,target_hour,place,system_geo,target_count,split
        from read_parquet({sql_path(TMP/'forecast.parquet')}) where split in ('validation','autumn')""").df()
    centers=pd.read_csv(OUT/'centers.csv').set_index('place')
    train,hold=[make_frame(table[table.split==s],centers) for s in ['validation','autumn']]
    assert train.service_date.max()<hold.service_date.min() and len(hold)==205870
    assert train.place.nunique()==118 and hold.place.nunique()==119
    fit=train.dropna()
    have=hold.previous.notna()
    hold['intercept']=1.
    fit=fit.assign(intercept=1.)
    coef=[]
    scores=[]
    variants={'system_geo':[], 'temporal':['intercept','own','other'],
              'spatial_lag':['intercept','own','other','nearby']}
    for name,cols in variants.items():
        if cols:
            beta=np.linalg.lstsq(fit[cols].to_numpy(),fit.err.to_numpy(),rcond=None)[0]
            coef.append(dict(model=name,n=len(fit),**dict(zip(cols,beta))))
            hold[name]=hold.system_geo
            yhat=np.log1p(hold.loc[have,'system_geo'])+hold.loc[have,cols].to_numpy()@beta
            hold.loc[have,name]=np.maximum(np.expm1(yhat),0)
            assert np.array_equal(hold.loc[~have,name],hold.loc[~have,'system_geo'])
        d=hold[name]-hold.target_count
        assert np.isfinite(d).all()
        scores.append(dict(model=name,n=len(d),usable_previous=have.sum(),
                          mae=d.abs().mean(),rmse=np.sqrt(np.mean(d**2)),bias=d.mean()))
    results=[]
    for a,b in [('temporal','system_geo'),('spatial_lag','temporal'),('spatial_lag','system_geo')]:
        u=(hold[a]-hold.target_count).abs()-(hold[b]-hold.target_count).abs()
        results.append(dict(a=a,b=b,difference=u.mean(),sites_better=(u.groupby(hold.place).mean()<0).sum(),
                            **interval(u,hold.service_date)))
    for obj,file in [(coef,'correction_weights'),(scores,'correction_scores'),(results,'correction_contrasts')]:
        save(obj,file+'.csv')
        print(pd.DataFrame(obj).round(5).to_string(index=False))
    for model in variants:
        hold[model]=(hold[model]-hold.target_count).abs()
    save(hold.groupby('place')[list(variants)].mean().reset_index(),'correction_sites.csv')

if __name__=='__main__':main()
