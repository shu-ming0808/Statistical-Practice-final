"""One set of daily station targets for the streaming and sequence mining talk."""
from itertools import combinations
import json
import duckdb
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from panel import ROOT, TMP, LOCAL, NEW, Panel, time_index, sql_path
from fit import estimate
from spatial import moran
from networks import physical_name
from evaluate import interval

OUT=ROOT/'results/daily'
OBS=ROOT.parent/'統計實務/app/frontend/public/data/observations.json'
HELD=sorted(r['event_date'] for r in json.loads(OBS.read_text(encoding='utf8'))['events'] if r['event_status']=='held')
assert len(HELD)==21
def write(frame,name):
    pd.DataFrame(frame).to_csv(OUT/(name+'.csv'),encoding='utf-8-sig',index=False,float_format='%.7f',lineterminator='\n')
def prepare():
    for folder in (TMP,OUT):folder.mkdir(exist_ok=True,parents=True)
    cc=duckdb.connect(config={'threads':3})
    days=pd.DataFrame({'d':pd.to_datetime(HELD)})
    cc.register('event_days',days)
    p=TMP/'daily_counts.parquet'
    cc.sql(f"""copy (select service_date,source_hour,
          case when station in ('BL板橋','Y板橋') then '板橋' else station end as station,
          sum(origin_count)::bigint as origin_count
          from read_parquet([{sql_path(ROOT/'inputs/old.parquet')},{sql_path(ROOT/'inputs/new.parquet')}])
          where service_date not in (select d::date from event_days)
          group by 1,2,3 order by 1,2,3) to {sql_path(p)} (format parquet,compression zstd)""")
    z=time_index(cc,[p])
    cc.close()
    assert not z.service_date.isin(days.d).any()
    panel=Panel(files=[p])
    assert len(panel.stations)==119 and len(np.unique(panel.ph))==119
    return z,panel

def extend(z,panel):
    # A prefix A may be extended only at a strictly later hour in the same window.
    dates=pd.DatetimeIndex(z.service_date.unique()).sort_values()
    stations=panel.centers.index
    d=dates.get_indexer(z.service_date)
    h=z.source_hour.to_numpy()
    site=stations.get_indexer(z.station.map(physical_name))
    assert min(site)==0
    pos=(d,h,site)
    shape=(len(dates),24,len(stations))
    event=np.full(shape,-1,dtype='int8')
    ok=z.n.to_numpy()>=3
    hit=(z.origin_count>=50)&(z.origin_count>1.3*z.med.clip(lower=1))
    event[pos]=np.where(ok,hit, -1)
    train=(dates.year<2024)
    f=panel.f
    target=panel.pid
    day=panel.flat//24
    hour=panel.flat%24
    first=event[:,:-2,:]
    middle=event[:,1:-1,:]
    last=event[:,2:,:]
    known=(first>=0)&(middle>=0)&(last>=0)
    observed=np.zeros(shape,bool)
    observed[pos]=True
    has_next=observed[:,2:,:].copy()
    has_next[:,-1]=False
    has_next[:,:-1]&=observed[:,3:,:]
    geo=panel.dist['geo'].copy()
    np.fill_diagonal(geo,np.inf)
    nn=geo.argsort(axis=1,kind='stable')[:,:8]
    assert all(i not in nbr for i,nbr in enumerate(nn))
    pair=np.full((len(f),6),np.nan,dtype='float32')
    direct=np.full_like(pair,np.nan)
    counts=[]
    patterns=[]
    for k,nbr in enumerate(nn):
        entries=[]
        for i,j in combinations(sorted(nbr),2):
            complete=known[:,:,i]&known[:,:,j]&has_next[:,:,k]
            def project(a,b):
                return (((first[:,:,a]==1)&((middle[:,:,b]==1)|(last[:,:,b]==1)))|
                        ((middle[:,:,a]==1)&(last[:,:,b]==1)))&complete
            ab=project(i,j)
            ba=project(j,i)
            na,nb=[np.any(mask[train],axis=1).sum() for mask in (ab,ba)]
            if nb>na:
                i,j,ab,ba,na,nb=j,i,ba,ab,nb,na
            if na>=8:entries.append((int(na),i,j,int(nb),ab,ba,complete))
        entries.sort(key=lambda r:(-r[0],r[1],r[2]))
        counts.append(dict(site=stations[k],candidates=len(entries)))
        # The new site was not observed in training. No fitted pairs for that site.
        take=np.flatnonzero((target==k)&(hour>=2))
        idx=(day[take],hour[take]-2)
        for num,(support,i,j,reverse,ab,ba,complete) in enumerate(entries[:6]):
            patterns.append(dict(site=stations[k],rank=num+1,first=stations[i],second=stations[j],
                support_days=support,reverse_days=reverse))
            direct[take,num]=np.where(complete[idx],ab[idx],np.nan)
            pair[take,num]=np.where(complete[idx],(ab|ba)[idx],np.nan)
    assert np.all(~(direct==1)|(pair==1))
    assert np.array_equal(np.isnan(direct),np.isnan(pair))
    write(patterns,'patterns')
    write(counts,'candidates')
    order_cols=[f'order_{i+1}' for i in range(6)]
    pair_cols=[f'pair_{i+1}' for i in range(6)]
    f[order_cols]=direct
    f[pair_cols]=pair
    f['seen']=np.isfinite(direct).any(axis=1)
    f['pair_hit']=(pair==1).any(axis=1)
    f['forward_hit']=(direct==1).any(axis=1)
    f['future_high']=event[day,hour+1,target]
    assert np.all((f.future_high>=0)==(f.target_n_history>=3))
    print('Days, selected pairs, physical targets:',train.sum(),len(patterns),len(counts),flush=True)
    return pair_cols,order_cols,nn

def main():
    z,panel=prepare()
    groups=panel.spatial()
    pair,order,nn=extend(z,panel)
    f=panel.f
    f['site']=panel.place_names
    train,valid,aut=[f.split.eq(s).to_numpy() for s in ('train','validation','autumn')]
    assert not (train&(f.station==NEW)).any() and aut.sum()==205870
    assert f.loc[aut].groupby(['service_date','target_hour']).site.nunique().eq(119).all()
    assert not f.loc[aut].duplicated(['service_date','target_hour','site']).any()
    sub=valid|aut
    y=f.loc[sub,['service_date','target_hour','site','split','observed_count','target_count','baseline','future_high',
                'seen','pair_hit','forward_hit']].copy()
    write(f.groupby('split',observed=True).agg(rows=('site','size'),sites=('site','nunique'),days=('service_date','nunique')).reset_index(),'sample')
    features=LOCAL.copy()
    models=[]
    for name,keys in [('local',[]),('system',groups['system']),('spatial',groups['geo']),('pairs',pair),('ordered',order)]:
        features=features+keys
        reg,y[name]=estimate(f,features,'deep_log',train,sub)
        models.append(name)
        if name in ('ordered','spatial'):reg.save_model(TMP/('daily_'+name+'.ubj'))
        print(name,len(features),np.abs(y.loc[y.split=='autumn',name]-y.loc[y.split=='autumn','target_count']).mean(),flush=True)
    summary=[]
    for split,g in y.groupby('split',observed=True):
        for name in ['observed_count','baseline',*models]:
            err=g[name]-g.target_count
            summary.append(dict(part=split,model=name,n=len(err),mae=err.abs().mean(),rmse=(err.pow(2).mean())**.5))
    write(summary,'scores')
    a=y[y.split=='autumn'].copy()
    a.to_csv(TMP/'daily_predictions.csv.gz',index=False,encoding='utf-8-sig',float_format='%.6f',compression='gzip')
    write(a.loc[a.service_date.eq(pd.Timestamp('2026-11-30')) & a.target_hour.eq(18)],'example_18')
    gaps=a[models].sub(a.target_count,axis=0).abs()
    write(gaps.groupby(a.site).mean().reset_index(),'station_mae')
    diff=[]
    for new,old in [*zip(models[1:],models[:-1]),('ordered','local')]:
        v=gaps[new]-gaps[old]
        diff.append(dict(a=new,b=old,delta=v.mean(),better=(v.groupby(a.site).mean()<0).sum(),**interval(v,a.service_date)))
    write(diff,'comparison')
    q=a[a.seen & a.future_high.ge(0)]
    rate=[]
    for name,r in [('eligible',q),('forward',q[q.forward_hit]),('reverse_only',q[q.pair_hit&~q.forward_hit]),('no_pair',q[~q.pair_hit])]:
        rate.append(dict(group=name,n=len(r),high=r.future_high.sum(),rate=r.future_high.mean(),
            lift=r.future_high.mean()/q.future_high.mean(),support=r.future_high.sum()/len(q)))
    write(rate,'association')
    assert sum(r['n'] for r in rate[1:])==len(q)
    rng=np.random.default_rng(42)
    result=[]
    for m,g in a.groupby(a.service_date.dt.month):
        e=(np.log1p(g.target_count)-np.log1p(g.spatial)).groupby(g.site).mean().loc[panel.centers.index].values
        I=moran(e,nn[:,:5])
        null=np.array([moran(rng.permutation(e),nn[:,:5]) for _ in range(999)])
        mu=-1/(len(e)-1)
        pv=(1+np.sum(np.abs(null-mu)>=abs(I-mu)))/1000
        result.append(dict(month=m,moran=I,p=pv,p_adj=min(1,pv*3)))
        if m==10:
            v=(e-e.mean())/e.std(ddof=0)
            write(dict(site=panel.centers.index,z=v,lag=v[nn[:,:5]].mean(axis=1)),'october')
    write(result,'moran')
    print('Completed daily models',flush=True)

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'): main()
