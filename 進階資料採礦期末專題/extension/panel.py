"""Hourly origin forecasting. Only past hours enter spatial predictors."""
from pathlib import Path
import csv
import json
import sys
import duckdb
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TMP = ROOT / "tmp/xgb"
OUT = ROOT / "results/xgb"
sys.path.insert(0, str(ROOT / "src"))
from networks import physical_name, entrance_station, sql_path
from spatial import haversine_matrix

NEW = "廣慈/奉天宮"
CUTOFF = pd.Timestamp("2026-09-01")
LOCAL = [k for k in json.loads((ROOT/"results/groups.json").read_text())["local"] if k != "station_id"]
CONFIG = json.loads((ROOT.parent/"統計實務/configs/forecast.json").read_text(encoding="utf8"))
KEY = ["service_date","target_hour","station"]
EPS = 0.1

def time_index(con, files, asof=None):
    """Build histories even for a future bin. Its count remains NULL at inference."""
    paths = ",".join(sql_path(x) for x in files)
    con.execute(f"""create view source as select service_date::date service_date,
        source_hour::int source_hour, station, origin_count::bigint origin_count
        from read_parquet([{paths}])
        where station <> '{NEW}' or service_date + source_hour * interval '1 hour' >= timestamp '2026-08-30 14:00:00' """)
    if asof is not None:
        if asof.hour not in [0,1,*range(5,23)] or asof.minute or asof.second:
            raise ValueError("Select an observed hour with an adjacent target within the same date.")
        con.execute("""create temp table h as with prior as (
            select * from source where service_date + source_hour * interval '1 hour' <= ?)
            select * from prior union all
            select service_date,source_hour+1,station,NULL from prior
            where service_date=? and source_hour=?""",[asof,asof.date(),asof.hour])
    else:
        con.execute("create view h as select * from source")
    dup = con.sql("select count(*) from (select service_date,source_hour,station from h group by all having count(*)>1)").fetchone()[0]
    if dup:
        raise ValueError("Duplicate time/station keys")
    return con.sql("""select service_date,source_hour,station,origin_count,
          median(origin_count) over recent as med, count(origin_count) over recent as n,
          median(origin_count) over last6 as fallback,
          date_diff('day',lag(service_date) over hist,service_date) as days
        from h window hist as (partition by station,source_hour,dayofweek(service_date) in (0,6)
            order by service_date),
        recent as (hist range between interval '14 days' preceding and interval '1 day' preceding),
        last6 as (hist rows between 6 preceding and 1 preceding)
        order by 1,2,3""").df()

def locations(stations):
    with (ROOT/"inputs/entrances.csv").open(encoding="cp950") as stream:
        c = pd.DataFrame([(entrance_station(r['出入口名稱']),float(r['緯度']),float(r['經度']))
                            for r in csv.DictReader(stream)], columns=['place','lat','lon'])
    centers = c.groupby('place').mean()
    rail = pd.read_csv(HERE/"rail_km.csv",index_col=0)
    assert not rail.isna().any().any() and (rail.values == rail.values.T).all()
    alias = [physical_name(x) for x in stations]
    place = sorted(set(alias))
    assert set(place) == set(rail.index) == set(centers.index)
    centers = centers.loc[place].copy()
    centers['zone'] = pd.qcut(centers.lon.rank(method='first'),5,labels=False)+1
    centers['labels'] = ['|'.join(x for x,p in zip(stations,alias) if p==v) for v in place]
    idx = np.array([place.index(x) for x in alias])
    geo = haversine_matrix(centers[['lat','lon']].values)
    return centers, idx, dict(geo=geo,rail=rail.loc[place,place].values)

def weights(dist, donors=None, k=8):
    d = dist.copy()
    np.fill_diagonal(d,np.inf)
    if donors is not None:
        d[:,~donors]=np.inf
    J = np.argsort(d,axis=1,kind='stable')[:,:k]
    W = np.zeros_like(d)
    np.put_along_axis(W,J,1/(EPS+np.take_along_axis(d,J,axis=1)),axis=1)
    assert not W.diagonal().any()
    return W/W.sum(axis=1,keepdims=True)

def average(x,W):
    valid=np.isfinite(x)
    denom=valid.astype('f') @ W.T
    num=np.where(valid,x,0) @ W.T
    return np.divide(num,denom,out=np.full_like(num,np.nan),where=denom>1e-8)

class Panel:
    def __init__(self,asof=None,files=None):
        for folder in [TMP,OUT]:folder.mkdir(parents=True,exist_ok=True)
        if files is None: files=[ROOT/"inputs/old.parquet",ROOT/"inputs/new.parquet"]
        with duckdb.connect(config={'threads':3,'memory_limit':'650MB'}) as con:
            z=time_index(con,files,asof)
        self.stations=sorted(z.station.unique())
        self.centers,self.ph,self.dist=locations(self.stations)
        dates=pd.DatetimeIndex(z.service_date.unique()).sort_values()
        shape=(len(dates),24,len(self.stations))
        ijk=(dates.get_indexer(z.service_date),z.source_hour.to_numpy(),pd.Index(self.stations).get_indexer(z.station))
        def cube(col):
            a=np.full(shape,np.nan,'f')
            a[ijk]=z[col].to_numpy(dtype='float32',na_value=np.nan)
            return a
        count,n,median,last,days=map(cube,['origin_count','n','med','fallback','days'])
        del z
        B=np.where(n>=3,median,last)
        # Forecast candidates arise from the observation at t. y is never a predictor.
        eligible=np.isfinite(count[:,:-1,:])
        if asof is None:
            eligible &= np.isfinite(count[:,1:,:])
        else:
            eligible &= (dates==asof.normalize())[:,None,None] & (np.arange(23)==asof.hour)[None,:,None]
        d,h,s=np.nonzero(eligible)
        if not len(s):raise ValueError("No observations at cutoff")
        t=h+1
        prior=np.where(np.isfinite(B[d,t,s]),B[d,t,s],count[d,h,s])
        frame=dict(service_date=dates.values[d],station=pd.Categorical.from_codes(s,self.stations),
              observed_hour=h.astype('int8'),target_hour=t.astype('int8'),
              target_count=count[d,t,s],weekday=((dates.dayofweek.to_numpy()[d]+1)%7).astype('int8'),
              month=dates.month.to_numpy()[d].astype('int8'),observed_count=count[d,h,s],
              prev_count=np.where(h>=1,count[d,h-1,s],np.nan),
              prev2_count=np.where(h>=2,count[d,h-2,s],np.nan),
              target_baseline=np.where(n[d,t,s]>=3,median[d,t,s],np.nan),
              observed_baseline=np.where(n[d,h,s]>=3,median[d,h,s],np.nan),
              target_n_history=n[d,t,s],recent_observations_fallback=last[d,t,s],
              days_since_similar=days[d,t,s],offset=np.log1p(prior),baseline=prior,
              own_deviation_now=np.log1p(count[d,h,s])-np.log1p(B[d,h,s]))
        for daysback in (1,7,14):
            ix=dates.get_indexer(dates-pd.Timedelta(days=daysback))[d]
            frame[f'target_count_days_ago_{daysback}']=np.where(ix>=0,count[np.maximum(0,ix),t,s],np.nan)
        self.f=pd.DataFrame(frame)
        self.flat=d*24+h
        self.pid=self.ph[s]
        self.zone=self.centers.zone.values[self.pid]
        self.f['zone']=self.zone
        self.f['split']=pd.Categorical(np.select(
            [dates.year.to_numpy()[d]<2024,dates.year.to_numpy()[d]==2024,dates.values[d]<CUTOFF.to_datetime64()],
            ['train','validation','summer'],default='autumn'))
        if asof is not None:
            assert self.f.target_count.isna().all()
        # Aggregate the two Banqiao counters only for constructing spatial predictors.
        A=np.eye(len(self.centers),dtype='f')[self.ph]
        def collapse(a):
            a=a.reshape(-1,len(self.stations))
            out=np.nan_to_num(a) @ A
            out[(np.isfinite(a).astype('f') @ A)==0]=np.nan
            return out
        qty,ref=collapse(count),collapse(B)
        self.deviation=np.clip(np.log1p(qty)-np.log1p(ref),-2.,2.)
        # The two line labels are kept apart as prediction targets.
        self.place_names=self.centers.index.to_numpy()[self.pid]

    def spatial(self, omitted=0):
        donors=self.centers.zone.to_numpy()!=omitted
        W=np.ones((len(donors),len(donors)),dtype='f')
        np.fill_diagonal(W,0)
        W[:,~donors]=0
        groups={}
        for group,w in [('system',W),*((key,weights(d,donors).astype('f')) for key,d in self.dist.items())]:
            x=self.deviation
            avg=average(x,w)
            keys=[]
            for i in range(3):
                key=group+str(i)
                self.f[key]=np.where(self.f.observed_hour.to_numpy()>=i,avg[self.flat-i,self.pid],np.nan)
                keys.append(key)
            if group!='system':
                for lab,mat in [('positive',average(np.maximum(x,0),w)),('negative',average(np.minimum(x,0),w)),
                           ('seen',np.isfinite(x).astype('f') @ (w>0).astype('f').T)]:
                    key=group+'_'+lab
                    self.f[key]=mat[self.flat,self.pid]
                    keys.append(key)
            groups[group]=keys
        return groups

if __name__=='__main__':
    p=Panel()
    print(p.f.groupby('split',observed=True).size())
    print(p.spatial())
    print(p.f.loc[p.f.station.eq(NEW)].head(3))
