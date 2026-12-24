"""Secondary comparisons: matching on information available at forecast time."""
import json
import numpy as np
import pandas as pd
import duckdb
from evaluate import TMP, RES, write, interval
from networks import sql_path

def compare(q, group):
    # Restrict to common support, weight both rates by the positive-direction stratum counts.
    cell=q.groupby(group+['ordered_hit'],observed=True).target_high.agg(['size','mean']).unstack()
    cell=cell.dropna()
    w=cell['size'][True].to_numpy()
    pos=np.average(cell['mean'][True],weights=w)
    neg=np.average(cell['mean'][False],weights=w)
    return dict(strata=len(w),hits=int(w.sum()),eligible_hits=int(q.ordered_hit.sum()),
                kept=w.sum()/q.ordered_hit.sum(),rate_direction=pos,rate_control=neg,rd=pos-neg)

def main():
    con=duckdb.connect(config={'threads':2,'memory_limit':'600MB'})
    data=con.sql(f"""select a.*,b.own_deviation_now,b.observed_count,b.ordered_pair_1,b.unordered_pair_1
        from read_parquet({sql_path(TMP/'predictions.parquet')}) a
        join read_parquet({sql_path(TMP/'features.parquet')}) b using(service_date,station,target_hour)
        where a.ordered_seen and a.target_high is not null""").fetchdf()
    data['weekend']=data.service_date.dt.dayofweek>=5
    data['level']=np.digitize(data.own_deviation_now,[-.3,-.1,.1,.26,.5,1.])
    matches=[]
    hourly=[]
    for split,p in data.groupby('split'):
        for label,q in [('all',p),('unordered_hit',p.loc[p.unordered_hit])]:
            for g in [['station','target_hour','weekend'],['station','target_hour','weekend','level']]:
                matches.append(dict(period=split,scope=label,keys='+'.join(g),**compare(q,g)))
        for hour,q in p.groupby('target_hour'):
            hourly.append(dict(period=split,hour=hour,n=len(q),high=int(q.target_high.sum()),
                direction=int(q.ordered_hit.sum()),rate=q.target_high.mean(),
                ordered_rate=q.loc[q.ordered_hit,'target_high'].mean()))
    write(matches,'matched_rates')
    write(hourly,'hourly')
    # Dates of each week's score difference for reproducibility of cluster resampling.
    f=con.sql(f"select * from read_parquet({sql_path(TMP/'predictions.parquet')})").fetchdf()
    f['week']=f.service_date-pd.to_timedelta(f.service_date.dt.dayofweek,unit='D')
    rows=[]
    for (split,week),q in f.groupby(['split','week']):
        rows.append(dict(period=split,week=week,n=len(q),days=q.service_date.nunique(),
               **{key:float((q[key]-q.target_count).abs().sum()) for key in ['both','local','ordered','unordered']}))
    write(rows,'weekly')
    # A named real example. Match the three hours before each target in the same day.
    cases=con.sql(f"""with c as (select service_date, target_hour, split, target_count, target_high
         from read_parquet({sql_path(TMP/'features.parquet')}) where station='北門' and ordered_pair_1=1
         and split in ('summer','autumn'))
         select c.*,h.station,h.source_hour,h.origin_count,h.baseline_median,h.high_flag
         from c join read_parquet({sql_path(TMP/'labels.parquet')}) h using(service_date)
         where h.station in ('大橋頭站','中山') and source_hour between target_hour-3 and target_hour-1
         order by 1,2,7,6""").fetchdf()
    write(cases,'beimen_windows')
if __name__=='__main__':main()
