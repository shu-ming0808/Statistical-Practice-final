"""Score the XGBoost extension and spatial error patterns."""
import json
import duckdb
import numpy as np
import pandas as pd
from panel import ROOT,TMP,OUT,KEY,NEW,HERE,sql_path
from spatial import moran,haversine_matrix
from evaluate import interval
from fit import csv,VARIANTS

MODELS=['observed_count','baseline',*VARIANTS]
def summary(q,m):
    diff=q[m]-q.target_count
    return dict(model=m,n=len(q),mae=diff.abs().mean(),rmse=np.sqrt((diff**2).mean()),
                bias=diff.mean(),wape=diff.abs().sum()/q.target_count.sum())

def compare(q,a,b):
    diff=(q[a]-q.target_count).abs()-(q[b]-q.target_count).abs()
    return dict(a=a,b=b,n=len(q),delta=diff.mean(),better=(diff.groupby(q.station).mean()<0).sum(),
        stations=q.station.nunique(),**interval(diff,q.service_date))

def bysite(q,col,models):
    return pd.DataFrame([dict(site=k,n=len(part),actual_mean=part.target_count.mean(),
        **{m:(part[m]-part.target_count).abs().mean() for m in models})
            for k,part in q.groupby(col,observed=True)])

def spatial(p):
    centers=pd.read_csv(OUT/'centers.csv').set_index('place').sort_index()
    dist=haversine_matrix(centers[['lat','lon']].to_numpy())
    np.fill_diagonal(dist,np.inf)
    neighbors=dist.argsort(axis=1)[:,:5]
    rng=np.random.default_rng(42)
    results=[]
    for month,q in p.groupby(p.service_date.dt.month):
        order=np.stack([rng.permutation(len(centers)) for _ in range(999)])
        for model in ['local','system','system_geo','full']:
            residual=np.log1p(q.target_count)-np.log1p(q[model])
            means=residual.groupby(q.place).mean().reindex(centers.index)
            assert means.notna().all()
            x=means.values
            I=moran(x,neighbors)
            null=np.array([moran(x[idx],neighbors) for idx in order])
            mu=-1/(len(x)-1)
            pval=(1+np.sum(abs(null-mu)>=abs(I-mu)))/1000
            results.append(dict(month=month,model=model,n=len(x),moran_i=I,p_two_sided=pval,
                                p_bonferroni=min(1,pval*12)))
    csv(pd.DataFrame(results),'residual_moran.csv')

def read(name):
    return duckdb.sql(f"from read_parquet({sql_path(TMP/name)})").df()

def main():
    x=read('forecast.parquet')
    x.station=x.station.astype(str)
    a=x.loc[x.split=='autumn'].copy()
    assert len(a)==207600 and not a.duplicated(KEY).any()
    assert np.isfinite(a[MODELS]).all().all() and (a[MODELS]>=0).all().all()
    assert a.groupby(KEY[:2]).station.nunique().eq(120).all()
    new=a.loc[a.station==NEW]
    orig=duckdb.sql(f"""select service_date,station,target_hour,target_count,local as hgb_local,
            "both" as hgb_both,system_both as hgb_best,peak from read_parquet({sql_path(ROOT/'tmp/predictions.parquet')})
            where split='autumn'""").df()
    old=a.merge(orig,on=KEY+['target_count'],validate='1:1')
    assert len(old)==205870 and len(new)==1730
    group={'all':a,'established':old,'new':new,'validation':x[x.split=='validation'],
           'summer_established':x[(x.split=='summer')&(x.station!=NEW)],
           'new_first_week':new[new.service_date<'2026-09-08'],
           'new_after_week':new[new.service_date>='2026-09-08'],'old_peak':old[old.peak]}
    for month,q in a.groupby(a.service_date.dt.month):
        group[f'all_{month}']=q
        group[f'new_{month}']=q[q.station==NEW]
    links=pd.read_csv(HERE/'links.csv')
    five=links[links.line!='Y']
    five=set(five.a)|set(five.b)
    assert len(five)==109
    group['five_line_names']=a[a.place.isin(five)&(a.station!='Y板橋')]
    assert group['five_line_names'].station.nunique()==109
    comparisons=[('geo','local'),('rail','local'),('system','local'),('system_geo','system'),
                 ('full','local'),('full','system'),('full','system_geo'),('system_geo','local')]
    old_compare=[('local','hgb_local'),('full','hgb_both'),('full','hgb_best'),('system_geo','hgb_best')]
    models=MODELS+['hgb_local','hgb_both','hgb_best']
    csv(pd.DataFrame([dict(sample=k,**summary(q,m)) for k,q in group.items()
                      for m in models if m in q]),'performance.csv')
    csv(pd.DataFrame([dict(sample=k,**compare(q,u,v)) for k,q in group.items()
        if k in ('all','established','new','five_line_names') for u,v in comparisons+old_compare if v in q]),'paired.csv')
    csv(bysite(a,'station',MODELS),'labels.csv')
    b=read('blocks.parquet')
    assert len(b.merge(a,on=KEY+['target_count'],validate='1:1'))==len(a)
    q=a.merge(b[KEY+['zone_hold','no_own_data']],on=KEY,validate='1:1')
    # Evaluate physical locations after adding Banqiao's two component forecasts.
    pm=MODELS+['zone_hold','no_own_data']
    p=q.groupby(KEY[:2]+['place','zone'],as_index=False,observed=True)[['target_count']+pm].sum()
    assert p.shape[0]==119*1730 and p.groupby(KEY[:2]).place.nunique().eq(119).all()
    assert p.target_count.sum()==a.target_count.sum()
    csv(bysite(p,'place',pm),'sites.csv')
    csv(pd.DataFrame([dict(zone=k,sites=h.place.nunique(),**summary(h,m))
        for k,h in [('all',p),*p.groupby('zone')] for m in pm]),'zone_tests.csv')
    spatial(p)
    csv(a[a.target_hour.eq(18)&a.service_date.eq('2026-11-30')][KEY+['place','observed_count','full','target_count']],
         'snapshot.csv')
    csv(new[KEY+['observed_count','baseline','local','system_geo','full','target_count']],'new_station.csv')
    a[KEY+['place','observed_count','baseline','local','system','geo','rail','system_geo','full','target_count']].to_csv(
        OUT/'all_predictions.csv.gz',index=False,encoding='utf-8-sig',float_format='%.3f',
        lineterminator='\n',compression={'method':'gzip','mtime':0})
    print('All time x station keys verified:',len(a),len(p),flush=True)

if __name__=='__main__':main()
