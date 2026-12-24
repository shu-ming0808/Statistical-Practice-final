"""Spatial diagnostic for the displayed forecast. Uses only out-of-sample errors.
No evaluation labels or diagnostic statistics are passed back into the model.
"""
import numpy as np
import pandas as pd
from panel import OUT
from spatial import haversine_matrix, moran
from evaluate import interval

DRAWS=99999
def save(rows,name):
    pd.DataFrame(rows).to_csv(OUT/name,index=False,encoding='utf-8-sig',lineterminator='\n',float_format='%.8f')

def conditional_draws(n,k):
    # For each focal location these indices refer to the n-1 other locations.
    # Discard repeated indices within a draw, keep the first DRAWS ordered samples.
    rng=np.random.default_rng(20261224)
    accepted=[]
    while sum(map(len,accepted))<DRAWS:
        a=rng.integers(0,n-1,(25000,k))
        accepted.append(a[(np.diff(np.sort(a,axis=1))>0).all(axis=1)])
    return np.vstack(accepted)[:DRAWS]

def main():
    centers=pd.read_csv(OUT/'centers.csv').set_index('place').sort_index()
    dist=haversine_matrix(centers[['lat','lon']].to_numpy())
    np.fill_diagonal(dist,np.inf)
    n=len(centers)
    assert n==119
    k=5
    W=dist.argsort(axis=1)[:,:k]
    idx=conditional_draws(n,k)
    source=pd.read_csv(OUT/'all_predictions.csv.gz',parse_dates=['service_date'])
    models=['local','system','system_geo']
    panel=source.groupby(['service_date','target_hour','place'],as_index=False)[['target_count']+models].sum()
    assert panel.shape[0]==n*1730
    comp=[]
    for a,b in [('system','local'),('system_geo','system'),('system_geo','local')]:
        da=(panel[a]-panel.target_count).abs()
        db=(panel[b]-panel.target_count).abs()
        delta=da-db
        comp.append(dict(a=a,b=b,mae_a=da.mean(),mae_b=db.mean(),difference=delta.mean(),
            improved=(delta.groupby(panel.place).mean()<0).sum(),sites=n,**interval(delta,panel.service_date)))
    save(comp,'site_contrasts.csv')
    global_stats=pd.read_csv(OUT/'residual_moran.csv').query("model=='system_geo'").set_index('month')
    rows=[]
    for m,p in panel.groupby(panel.service_date.dt.month):
        x=(np.log1p(p.target_count)-np.log1p(p.system_geo)).groupby(p.place).mean().loc[centers.index].to_numpy()
        z=(x-x.mean())/x.std(ddof=0)
        lag=z[W].mean(axis=1)
        local=z*lag
        assert np.isclose(local.mean(),moran(x,W))
        # Public forecasts have three decimals, upstream global test has full precision.
        assert abs(local.mean()-global_stats.loc[m,'moran_i'])<.0001
        for i,site in enumerate(centers.index):
            others=np.delete(z,i)
            sims=z[i]*others[idx].mean(axis=1)
            mu=-(z[i]**2)/(n-1)
            pval=(1+(abs(sims-mu)>=abs(local[i]-mu)-1.e-12).sum())/(DRAWS+1)
            quadrant=('H' if z[i]>0 else 'L')+('H' if lag[i]>0 else 'L')
            rows.append(dict(month=m,site=site,mean_log_error=x[i],network_mean=x.mean(),z=z[i],lag=lag[i],
                local_i=local[i],quadrant=quadrant,conditional_p=pval,
                neighbors='|'.join(centers.index[W[i]])))
    r=pd.DataFrame(rows)
    # Bonferroni over all 119 sites and all three months, including spatial outliers.
    assert len(r)==357
    r['adjusted_p']=(r.conditional_p*len(r)).clip(upper=1)
    r['significant']=r.adjusted_p<=.05
    save(r,'local_moran.csv')
    print(pd.DataFrame(comp).round(4).to_string(index=False))
    print(r[r.significant][['month','site','quadrant','mean_log_error','network_mean','adjusted_p']].to_string(index=False))
    print(r.groupby('month').local_i.mean())

if __name__=='__main__':main()
