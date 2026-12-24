"""Check saved tick records against the hourly OD source, including zero cells."""
import duckdb
import pandas as pd
from daily_ticks import ROOT, OUT, STORE, DAY, sql_path

def main():
    c=duckdb.connect(config={'threads':3,'memory_limit':'1650MB'})
    stats=pd.read_csv(OUT/'ticks_by_day.csv').set_index('service_date')
    reports=[]
    for date,r in stats.iterrows():
        actual=STORE/f'{date}.parquet'
        raw=ROOT/'tmp/clean'/(date[:7].replace('-','')+'.parquet')
        # The physical file is ordered by tick_id. Read as one stream in that order.
        c.execute(f"""create or replace temp table q as
               select *,epoch_ms(synthetic_event_time) as ms from {sql_path(actual)}""")
        size,bad=c.sql(f"""select count(*),countif(
             service_date <> date '{date}' or synthetic_event_time::date<>service_date
             or hour(synthetic_event_time)<>source_hour or not is_synthetic
             or tick_id<>rowid+1 or ms<prev)
             from (select *,rowid,lag(ms) over () prev from q)""").fetchone()
        diff=c.sql(f"""with agg as
            (select source_hour,origin_station,destination_station,count(*) n from q group by all),
            raw as (select source_hour,origin_station,destination_station,passengers from {sql_path(raw)}
            where service_date=date '{date}')
            select count(*),countif(passengers is null or passengers<>coalesce(n,0))
            from raw full join agg using(source_hour,origin_station,destination_station)""").fetchone()
        assert size==r.synthetic_ticks and bad==0 and diff==(int(r.source_od_bins),0),(date,size,bad,diff)
        reports.append(dict(date=date,read_back_ticks=size,bad_event_rows=bad,
            od_bins_checked=diff[0],bad_od_bins=diff[1]))
        if len(reports)%10==0:print(date,'verified',len(reports),flush=True)
    result=pd.DataFrame(reports)
    result.to_csv(OUT/'roundtrip.csv',index=False,lineterminator='\n')
    print(result.sum(numeric_only=True))

if __name__=='__main__':main()
