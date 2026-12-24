"""Paired time-block inference and descriptive slices. Never select models with these results."""
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
from networks import PROJECT,sql_path

TMP=PROJECT/'tmp'
RES=PROJECT/'results'
MODELS='persistence baseline poisson local od geo both unordered ordered placebo system system_both'.split()
COMPARE=[('both','local'),('ordered','unordered'),('both','system'),('system_both','system'),
         ('ordered','placebo'),('unordered','both'),('od','local'),('geo','local')]

def interval(delta,dates):
    dates=pd.DatetimeIndex(dates)
    week=dates-pd.to_timedelta(dates.dayofweek,unit='D')
    groups=pd.Series(np.asarray(delta)).groupby(week).agg(['sum','count'])
    draw=np.random.default_rng(42).integers(0,len(groups),(4000,len(groups)))
    q=groups['sum'].to_numpy()[draw].sum(axis=1)/groups['count'].to_numpy()[draw].sum(axis=1)
    lo2,lo,hi,hi2=np.quantile(q,[.0125,.025,.975,.9875])
    return dict(weeks=len(groups),low95=lo,high95=hi,low975=lo2,high975=hi2)

def write(rows,name):
    pd.DataFrame(rows).to_csv(RES/(name+'.csv'),encoding='utf-8-sig',index=False,
                              float_format='%.6f',lineterminator='\n')

def score(p,model):
    e=p[model]-p.target_count
    return dict(n=len(p),mae=e.abs().mean(),rmse=np.sqrt((e**2).mean()),bias=e.mean(),
                peak_n=p.peak.sum(),peak_mae=e[p.peak].abs().mean(),
                peak_bias=e[p.peak].mean(),wape=e.abs().sum()/p.target_count.sum())

def contrast(p,new,old):
    d=(p[new]-p.target_count).abs()-(p[old]-p.target_count).abs()
    station=d.groupby(p.station).mean()
    return dict(new=new,old=old,n=len(p),difference=d.mean(),better=(station<0).sum(),
                stations=len(station),**interval(d,p.service_date))

def evaluate():
    con=duckdb.connect(config={'threads':3,'memory_limit':'800MB'})
    f=con.execute(f"select * from read_parquet({sql_path(TMP/'predictions.parquet')})").fetchdf()
    assert f[MODELS].notna().all().all() and (f[MODELS]>=0).all().all()
    assert not f.duplicated(['service_date','target_hour','station']).any()
    # Check observed adjacency against the actual source, including exceptional overnight bins.
    con.register("check_rows",f[['service_date','target_hour','station','target_count']])
    missing=con.sql(f"""with h as (select * from read_parquet({sql_path(TMP/'labels.parquet')}))
        select count(*) from check_rows p
        left join h a on a.service_date=p.service_date and a.station=p.station and a.source_hour=p.target_hour-1
        left join h b on b.service_date=p.service_date and b.station=p.station and b.source_hour=p.target_hour
        where a.origin_count is null or b.origin_count is distinct from p.target_count""").fetchone()[0]
    assert missing==0
    assert (f.ordered_seen==f.unordered_seen).all() and (f.ordered_hit<=f.unordered_hit).all()
    f['month']=f.service_date.dt.strftime('%Y-%m')
    obs=PROJECT.parent/'統計實務/app/frontend/public/data/observations.json'
    held=[r['event_date'] for r in json.loads(obs.read_text(encoding='utf8'))['events'] if r['event_status']=='held']
    f['fireworks']=f.service_date.dt.strftime('%Y-%m-%d').isin(held)
    periods=dict(list(f.groupby('split')))
    periods.update(dict(list(f.groupby('month'))))
    if 'autumn' in periods:
        autumn=periods['autumn']
        periods['regular_hours']=autumn.loc[autumn.target_hour!=2]
        periods['without_oct31']=autumn.loc[autumn.service_date!='2026-10-31']
    write([dict(period=k,model=m,**score(p,m)) for k,p in periods.items() for m in MODELS],'scores')
    write([dict(period=k,**contrast(p,a,b)) for k,p in periods.items() for a,b in COMPARE],'contrasts')
    station=[]
    sliced=[]
    rules=[]
    for split,p in f.groupby('split'):
        for name,g in p.groupby('station'):
            station.append(dict(period=split,station=name,n=len(g),mean=g.target_count.mean(),
                      **{m:(g[m]-g.target_count).abs().mean() for m in MODELS}))
        for name,subset in [('peak',p.peak),('off_peak',~p.peak),('pair',p.unordered_hit),
                          ('direction',p.ordered_hit),('other_direction',p.unordered_hit & ~p.ordered_hit),
                          ('no_pair',p.unordered_seen & ~p.unordered_hit),('missing',~p.unordered_seen),
                          ('beimen',p.station=='北門'),
                          ('fireworks_18_23',(p.station=='北門')&p.fireworks&(p.target_hour>=18)),
                          ('other_18_23',(p.station=='北門')&~p.fireworks&(p.target_hour>=18))]:
            q=p.loc[subset]
            if not len(q):continue
            for model in ['baseline','local','both','unordered','ordered','placebo','system']:
                sliced.append(dict(period=split,group=name,model=model,**score(q,model)))
        # Cases with at least one observable station pair and a defined future high label.
        q=p.loc[p.ordered_seen & p.target_high.notna()]
        for name,g in [('eligible',q),('direction',q[q.ordered_hit]),('other_direction',q[q.unordered_hit & ~q.ordered_hit]),
                       ('no_pair',q[~q.unordered_hit])]:
            pos=int(g.target_high.sum())
            rules.append(dict(period=split,group=name,n=len(g),high=pos,normal=len(g)-pos,
                             support=pos/len(q),confidence=pos/len(g),lift=(pos/len(g))/q.target_high.mean()))
    write(station,'stations')
    write(sliced,'slices')
    write(rules,'association')
    selected=f[(f.station=='北門') & (f.target_hour>=18) & (f.fireworks | (f.service_date=='2025-07-15'))]
    write(selected,'beimen')
    data=con.execute(f"""select strftime(service_date,'%Y-%m') as period,
        count(distinct service_date) as days,count(distinct station) as stations,
        count(*) as bins,sum(origin_count)::bigint as total from read_parquet({sql_path(TMP/'labels.parquet')})
        group by 1 order by 1""").fetchdf()
    write(data,'coverage')
    con.execute(f"create temp view feats as select * from read_parquet({sql_path(TMP/'features.parquet')})")
    checks=con.sql("""select split,count(*) as n, count(distinct service_date) as days,
        count(distinct station) as stations,countif(target_baseline is not null) as recent,
        countif(target_baseline is null and recent_observations_fallback is not null) as backup,
        countif(recent_observations_fallback is null) as current_only,
        countif(target_high=1) as high,count(target_high) as eligible
        from feats group by 1 order by 1""").fetchdf()
    write(checks,'counts')
    print(checks.to_string(index=False))
    # One illustrative named sequence and the timing of its first held-out activation.
    patterns=json.loads((RES/'patterns.json').read_text(encoding='utf8'))
    cases=con.sql("""select service_date,target_hour,split,station,ordered_pair_1,
        unordered_pair_1,target_high,target_count from feats where station='北門'
        and unordered_pair_1=1 and split<>'train' order by service_date,target_hour""").fetchdf()
    cases['first']=patterns['北門'][0]['first']
    cases['second']=patterns['北門'][0]['second']
    write(cases,'beimen_pair')
    print('First Beimen pair',patterns['北門'][0],len(cases))

if __name__=='__main__':evaluate()
