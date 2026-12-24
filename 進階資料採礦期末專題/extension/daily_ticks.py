"""Expand observed hourly OD counts into simulated one-trip records. Local times in Taipei."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
import duckdb
import json
from panel import ROOT,sql_path
from networks import physical_name

OUT=ROOT/'results'/'daily'
STORE=ROOT/'tmp'/'tick_by_tick'
SEED=114225015
DAY='2026-11-30'
HOUR=3600000

def simulate(c,d,source,names,dests):
    # Pick a deterministic, independent stream for every day. Stable tie-breaks
    # use a random order independent of OD, never a purported observation.
    day=pd.Timestamp(d)
    rng=np.random.default_rng([SEED,int(day.strftime('%Y%m%d'))])
    n,k=len(names),len(dests)
    m=source.reshape(-1)
    key=np.repeat(np.arange(len(m),dtype='int32'),m)
    hr=key//(n*k)
    ms=hr*HOUR+rng.integers(HOUR,size=len(key),dtype='int32')
    order=np.argsort(ms,kind='stable')
    # In a tie randomize the records within that same millisecond only.
    sm=ms[order]
    ties=np.flatnonzero(sm[1:]==sm[:-1])
    if len(ties):
        slots=np.union1d(ties,ties+1)
        order[slots]=order[slots[np.lexsort((rng.random(len(slots)),sm[slots]))]]
    item=key[order]%(n*k)
    assert np.all(sm[:-1]<=sm[1:])
    assert np.array_equal(source,np.bincount((sm//HOUR)*n*k+item,minlength=len(m)).reshape(source.shape))
    assert np.all(ms[order]==sm)
    ids=np.arange(1,len(order)+1,dtype='int32')
    events=pd.DataFrame(dict(tick_id=ids,ms=sm,
        origin_station=pd.Categorical.from_codes(item//k,names),
        destination_station=pd.Categorical.from_codes(item%k,dests)))
    c.register('events',events)
    path=STORE/(d+'.parquet')
    c.execute(f"""copy (select date '{d}' as service_date,tick_id,
        (date '{d}' + ms * interval '1 millisecond')::timestamp_ms as synthetic_event_time,
        (ms // {HOUR})::tinyint as source_hour,origin_station::varchar as origin_station,
        destination_station::varchar as destination_station,true as is_synthetic
        from events) to {sql_path(path)} (format parquet,compression zstd)""")
    c.unregister('events')
    return dict(service_date=d,synthetic_ticks=len(sm),shared_timestamp_extra=len(ties),nonzero_bins=int(np.count_nonzero(source)),
                od_mismatches=0,bytes_written=path.stat().st_size)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--all',action='store_true',help='Use the three cleaned autumn files to generate all 91 days.')
    args=parser.parse_args()
    for p in [STORE,OUT]:p.mkdir(exist_ok=True,parents=True)
    c=duckdb.connect(config={'threads':2,'memory_limit':'1450MB'})
    c.execute('set preserve_insertion_order=true')
    example=ROOT/'inputs/daily_replay.parquet'
    if args.all:
        src=ROOT/'tmp/clean'
        month=src/'202611.parquet'
        if not example.exists():
            c.execute(f"""copy (select service_date,source_hour,origin_station,destination_station,passengers
            from {sql_path(month)} where service_date='{DAY}' order by 1,2,3,4)
            to {sql_path(example)} (format parquet,compression zstd)""")
        sources=[src/f'2026{i:02d}.parquet' for i in (11,10,9)]
    else:
        sources=[example]
    names=c.sql(f"select distinct origin_station from {sql_path(example)} order by 1").df().origin_station.to_list()
    assert len(names)==120 and len(set(map(physical_name,names)))==119
    c.register('names_map',pd.DataFrame({'name':names,'pos':np.arange(len(names),dtype='int32')}))
    dests=c.sql(f"select distinct destination_station from {sql_path(example)} order by 1").df().destination_station.to_list()
    c.register('dest_map',pd.DataFrame({'name':dests,'pos':np.arange(len(dests),dtype='int32')}))
    n,k=len(names),len(dests)
    assert k==109
    stats=[]
    for path in sources:
        v=c.sql(f"""select service_date,source_hour,a.pos as oi,b.pos as di,passengers
        from {sql_path(path)} left join names_map a on origin_station=a.name
        left join dest_map b on destination_station=b.name""").df()
        assert v.notna().all(axis=None) and v.passengers.min()>=0
        for date,part in v.groupby('service_date',sort=True):
            d=str(date.date())
            if not args.all and d!=DAY:continue
            idx=(part.source_hour.to_numpy('int32')*n+part.oi.to_numpy())*k+part.di.to_numpy()
            assert len(np.unique(idx))==len(idx)==part.source_hour.nunique()*n*k
            cube=np.zeros((24,n,k),'int32')
            cube.reshape(-1)[idx]=part.passengers.to_numpy()
            report=simulate(c,d,cube,names,dests)
            assert report['synthetic_ticks']==int(part.passengers.sum())
            stats.append({**report,'source_od_bins':len(part),'source_hours':int(part.source_hour.nunique())})
            if len(stats)%5==0 or d==DAY: print(len(stats),d,report['synthetic_ticks'],flush=True)
        del v
    if args.all:
        byday=pd.DataFrame(stats).sort_values('service_date')
        assert len(byday)==91 and byday.source_od_bins.sum()==25008960 and byday.synthetic_ticks.sum()==197539933
        byday.to_csv(OUT/'ticks_by_day.csv',index=False,lineterminator='\n')
    print('Finished',len(stats),sum(s['synthetic_ticks'] for s in stats),flush=True)
if __name__=='__main__':main()
