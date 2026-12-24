"""Causal, per-event replay, followed by fixed-boundary window queries and OD heavy hitters."""
import json
import duckdb
import numpy as np
import pandas as pd
from daily_ticks import DAY, HOUR, STORE, OUT, ROOT, SEED, sql_path
from networks import physical_name
from stream import window,lossy

def main():
    c=duckdb.connect(config={'threads':2})
    src=sql_path(STORE/(DAY+'.parquet'))
    records=c.sql(f"""select tick_id,epoch_ms(synthetic_event_time)-epoch_ms(service_date) as ms,
        dense_rank() over(order by origin_station)-1 oi,
        dense_rank() over(order by destination_station)-1 di
        from {src} order by tick_id""").df()
    origins=[s for s, in c.sql(f"select distinct origin_station from {src} order by 1").fetchall()]
    dests=[s for s, in c.sql(f"select distinct destination_station from {src} order by 1").fetchall()]
    place=sorted(set(map(physical_name,origins)))
    n=len(place)
    ids=np.array([place.index(physical_name(v)) for v in origins],dtype=np.uint16)
    tm=records.ms.to_numpy('int32')
    oi=records.oi.to_numpy('int32')
    di=records.di.to_numpy('int32')
    locations=ids[oi]
    od=oi*len(dests)+di
    N=len(tm)
    assert (n,len(origins),len(dests),N)==(119,120,109,2300162)
    assert np.all(records.tick_id.to_numpy()==np.arange(1,N+1))
    assert np.all(tm[1:]>=tm[:-1])
    # At every tick, evict events through t-60min, insert exactly one,
    # then report the running count for the station that just changed.
    left=0
    count=[0]*n
    trace=np.empty(N,dtype='int32')
    for i,(t,s) in enumerate(zip(tm.tolist(),locations.tolist())):
        while left<i and int(tm[left])<=t-HOUR:
            count[int(locations[left])]-=1
            left+=1
        count[s]+=1
        trace[i]=count[s]
    for k in range(n):
        sel=np.flatnonzero(locations==k)
        ts=tm[sel]
        check=np.arange(1,len(sel)+1)-np.searchsorted(ts,ts-HOUR,side='right')
        np.testing.assert_array_equal(trace[sel],check)
    idsamp=np.flatnonzero((tm//HOUR==17)&(oi==origins.index('北門'))&(di==dests.index('西門')))
    assert len(idsamp)==92
    print('Event trace verified',N,flush=True)
    example=c.sql(f"""select * from {src} where source_hour=17 and origin_station='北門'
            and destination_station='西門' order by tick_id""").df()
    example['origin_60min_after_tick']=trace[idsamp]
    example.to_csv(OUT/'example_92.csv',index=False,encoding='utf-8-sig',lineterminator='\n')
    print(example.head(3).to_string(index=False),flush=True)
    minutes=[]
    hours=c.sql(f"select distinct source_hour from {sql_path(ROOT/'inputs/daily_replay.parquet')} order by 1").fetchall()
    for h, in hours:
        for m in range(h*60,h*60+60):
            lo,hi=np.searchsorted(tm,[60000*m,60000*(m+1)])
            minutes.append((m,tm[lo:hi].astype('uint32'),locations[lo:hi],od[lo:hi]))
    report=dict(date=DAY,seed=SEED,events=N,origins=len(origins),places=n,destinations=len(dests),
        after_tick_checks=N,after_tick_mismatch=0,windows={},frequency=[])
    for variant in ['raw','minute','tiered']:
        values,size,_=window(minutes,n,variant)
        if variant=='raw':truth=values
        if variant=='minute':np.testing.assert_array_equal(truth,values)
        delta=np.abs(values-truth)
        report['windows'][variant]=dict(queries=values.size,windows=len(values),numeric_bytes=size,
            mae=float(delta.mean()),max=float(delta.max()))
    stream=od.tolist()
    for width in [0,10000,5000,2000]:
        table,peak,_=lossy(stream,width)
        if not width:
            exact=table
            hot={key for key,value in exact.items() if value>=N*.001}
        eps=(1/width if width else 0)
        candidates={key for key,value in table.items() if value>=N*(.001-eps)}
        error=max(v-table.get(key,0) for key,v in exact.items())
        assert hot<=candidates and error<=(N//width if width else 0)
        report['frequency'].append(dict(bucket=width,peak_keys=peak,final_keys=len(table),
             true_hot=len(hot),reported=len(candidates),extra=len(candidates-hot),
             recall=len(hot&candidates)/len(hot),precision=len(hot)/len(candidates),max_undercount=error))
    (OUT/'stream.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(report,flush=True)
if __name__=='__main__':main()
