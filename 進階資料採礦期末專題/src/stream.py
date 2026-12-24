"""Replay pre-sorted synthetic ticks. Window throughput excludes generation, sorting and I/O."""
import json, time
from collections import deque
import numpy as np
import duckdb
from networks import PROJECT, sql_path
SEED=114225015
REPS=3

def events():
    data=duckdb.sql(f"""select source_hour,origin_station,destination_station,passengers
        from read_parquet({sql_path(PROJECT/'inputs/replay.parquet')}) order by 1,2,3""").fetchall()
    labels=sorted({row[1] for row in data})
    dest={x:i for i,x in enumerate(sorted({r[2] for r in data}))}
    pos={s:i for i,s in enumerate(labels)}
    n=len(labels)
    rng=np.random.default_rng(SEED)
    minutes=[]
    hours=sorted({r[0] for r in data})
    for h in hours:
        rows=[row for row in data if row[0]==h]
        od=np.repeat(np.array([pos[i]*len(dest)+dest[j] for _,i,j,_ in rows],dtype=np.int32),
                     [c for *_,c in rows])
        tm=rng.integers(0,3600000,len(od),dtype=np.uint32)
        order=np.argsort(tm,kind='stable')
        tm=tm[order]+3600000*h
        od=od[order]
        parts=np.searchsorted(tm,(60*h+np.arange(61))*60000)
        for i in range(60):
            seg=slice(parts[i],parts[i+1])
            minutes.append((60*h+i,tm[seg],(od[seg]//len(dest)).astype(np.uint16),od[seg]))
    return minutes,n

def merge_tiers(buf,end):
    # Coalesce completed, aligned bins. Each record belongs to just one bin.
    for scale,age in [(5,10),(15,25)]:
        edge=((end-age)//scale)*scale
        if edge!=end-age: continue
        first=edge-scale
        take=[i for i,(a,b,x) in enumerate(buf) if a>=first and b<=edge]
        if take and buf[take[0]][0]==first and buf[take[-1]][1]==edge:
            v=sum(buf[i][2] for i in take)
            buf[take[0]:take[-1]+1]=[(first,edge,v)]

def window(minutes,n,kind):
    outputs=[]
    previous=-10
    maxbytes=0
    start=time.perf_counter()
    for m,t,x,_ in minutes:
        if previous!=m-1:
            raw=deque()
            bins=[]
            total=np.zeros(n,dtype=np.int32)
            first=m
        previous=m
        end=m+1
        cutoff=end-60
        if kind=='raw':
            # Retain the timestamp and station id of every live tick. Maintain an exact count.
            if len(raw)==60:
                _,old=raw.popleft()
                total-=np.bincount(old,minlength=n).astype(np.int32)
            raw.append((t.copy(),x.copy()))
            total+=np.bincount(x,minlength=n).astype(np.int32)
            result=total
            size=sum(a.nbytes+b.nbytes for a,b in raw)+total.nbytes
        else:
            while bins and bins[0][1]<=cutoff:
                a,b,v=bins.pop(0)
                total-=v
            v=np.bincount(x,minlength=n).astype(np.int32)
            bins.append((m,end,v))
            total+=v
            if kind=='tiered': merge_tiers(bins,end)
            left,right,v=bins[0]
            result=total if left>=cutoff else total-v*((cutoff-left)/(right-left))
            size=(len(bins)+1)*total.nbytes
        maxbytes=max(size,maxbytes)
        if end-first>=60: outputs.append(result.copy())
    seconds=time.perf_counter()-start
    return np.stack(outputs),maxbytes,seconds

def lossy(stream,width):
    # Simplified decrement-all version in lecture 081, slides 32-33.
    table={}
    peak=0
    start=time.perf_counter()
    for i,item in enumerate(stream,1):
        table[item]=table.get(item,0)+1
        if width and i%width==0:
            peak=max(peak,len(table))
            table={key:v-1 for key,v in table.items() if v>1}
    return table,max(peak,len(table)),time.perf_counter()-start

def main():
    minutes,n=events()
    stream=np.concatenate([v[3] for v in minutes]).tolist()
    N=len(stream)
    truth=None
    report=dict(date='2025-08-30',seed=SEED,ticks=N,stations=n,repetitions=REPS,
                timing='median wall seconds, sorted inputs resident, Python + NumPy',
                bytes='peak retained numeric payload only, excludes Python metadata, temporary buffers and shared input',
                windows={},support=.001,frequency=[])
    for method in ('raw','minute','tiered'):
        times=[]
        for rep in range(REPS):
            values,size,seconds=window(minutes,n,method)
            times.append(seconds)
        if truth is None:truth=values
        diff=np.abs(truth-values)
        if method=='minute':np.testing.assert_array_equal(truth,values)
        report['windows'][method]=dict(windows=len(truth),station_queries=truth.size,
            peak_payload_bytes=size,seconds=round(float(np.median(times)),5),
            mae=round(float(diff.mean()),5),max_error=round(float(diff.max()),3),
            p95_abs=round(float(np.quantile(diff,.95)),3))
    for width in (0,10000,5000,2000):
        times=[]
        for rep in range(REPS):
            table,peak,seconds=lossy(stream,width)
            times.append(seconds)
        if not width:
            exact=table
            hot={k for k,v in exact.items() if v>=.001*N}
        eps=1/width if width else 0
        output={k for k,v in table.items() if v>=(.001-eps)*N}
        errors=[v-table.get(k,0) for k,v in exact.items()]
        assert min(errors)>=0 and max(errors)<=(N//width if width else 0)
        assert hot.issubset(output)
        report['frequency'].append(dict(width=width,epsilon=eps,peak_keys=peak,final_keys=len(table),
            seconds=round(float(np.median(times)),5),true_hot=len(hot),reported=len(output),
            recall=len(hot&output)/len(hot),precision=round(len(hot&output)/len(output),5),
            bound=N//width if width else 0,max_undercount=max(errors),
            mean_undercount=round(float(np.mean(errors)),5)))
    result=json.dumps(report,indent=2)
    print(result)
    (PROJECT/'results/stream.json').write_text(result+'\n',encoding='utf8')

if __name__=='__main__':main()
