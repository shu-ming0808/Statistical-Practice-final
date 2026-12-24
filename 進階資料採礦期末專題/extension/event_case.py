"""Firework evenings are a separate, four-origin case. Use no other stations."""
from daily_model import OUT,HELD,ROOT,OBS,write
from panel import sql_path
import duckdb
import pandas as pd
import json

def main():
    conf=json.loads((ROOT.parent/'統計實務/configs/forecast.json').read_text(encoding='utf8'))
    names=conf['stations']
    assert names==['北門','大橋頭站','雙連','民權西路'] and conf['hours']==list(range(18,24))
    event_days=[s for s in HELD if s[:4] in ('2025','2026') and s[5:7] in ('07','08')]
    assert len(event_days)==6
    source=ROOT/'inputs/old.parquet'
    q=duckdb.sql(f"""select service_date,source_hour,station,origin_count from {sql_path(source)}
        where year(service_date) in (2025,2026) and month(service_date) in (7,8)
        and station in ('北門','大橋頭站','雙連','民權西路') and source_hour between 18 and 23""").df()
    q['held']=q.service_date.dt.strftime('%Y-%m-%d').isin(event_days)
    q['weekend']=q.service_date.dt.weekday>=5
    # Earlier non-fireworks observations only, avoiding contamination of the reference.
    r=duckdb.sql("""select a.service_date,a.source_hour,a.station,a.origin_count,a.held,
                median(b.origin_count) bg,count(b.service_date) histories
                from q a left join q b on a.source_hour=b.source_hour and a.station=b.station
                and a.weekend=b.weekend and not b.held
                and b.service_date between a.service_date-interval 14 day and a.service_date-interval 1 day
                group by all order by 1,2,3""").df()
    r['high']=((r.origin_count>=50)&(r.origin_count>1.3*r.bg.clip(lower=1))).where(r.histories>=3)
    case=r[r.held].copy()
    assert len(case)==6*6*4
    orig=pd.DataFrame(json.loads(OBS.read_text(encoding='utf8'))['rows'])
    orig['source_hour']=pd.to_datetime(orig.hour_start).dt.hour
    orig['service_date']=pd.to_datetime(orig.event_date)
    m=case.merge(orig,on=['source_hour','service_date','station'],validate='1:1')
    assert len(m)==144 and (m.origin_count_x==m.origin_count_y).all()
    write(case,'fireworks_four_stations')
    tab=case.groupby(['station','source_hour']).agg(days=('high','count'),high_days=('high','sum'),mean=('origin_count','mean')).reset_index()
    write(tab,'fireworks_counts')
    print(tab.pivot(index='station',columns='source_hour',values='high_days'))
    print(tab.pivot(index='station',columns='source_hour',values='days'))
    print(tab.pivot(index='station',columns='source_hour',values='mean').round())
    print(case[case.service_date=='2025-08-30'].pivot(index='source_hour',columns='station',values='origin_count'))

if __name__=='__main__':main()
