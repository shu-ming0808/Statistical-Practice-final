"""Build redistributable summaries; never commit the monthly source files."""
from pathlib import Path
import sys, json, hashlib, argparse
import duckdb
ROOT=Path(__file__).resolve().parents[1]
STATS=ROOT.parent/'統計實務'
sys.path.insert(0,str(STATS/'src'))
from data_preprocessing import clean_month, validated_clean_cache, literal

INPUT=ROOT/'inputs'
TMP=ROOT/'tmp'
MONTHS='201701 201708 201808 201907 201908 202008 202110 202207 202306 202307 202308 202407 202408 202507 202508 202607 202608 202609 202610 202611'.split()
SIZES={'202609':302444881,'202610':312969079,'202611':302537741}

def export(con,sql,name):
    con.execute(f"COPY ({sql}) TO {literal((INPUT/name).as_posix())} (FORMAT PARQUET,COMPRESSION ZSTD)")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stats',type=Path,default=STATS)
    parser.add_argument('--new',type=Path,default=TMP/'raw')
    parser.add_argument('--stage',choices=['old','new','both'],default='both')
    args=parser.parse_args()
    TMP.mkdir(exist_ok=True)
    con=duckdb.connect(config={'threads':3,'memory_limit':'1100MB','temp_directory':str(TMP/'spill')})
    for stage in ['old','new']:
        if args.stage not in [stage,'both']: continue
        old=stage=='old'
        folder=args.stats/'data/interim/clean_od' if old else TMP/'clean'
        reports=args.stats/'results/preprocessing/monthly' if old else TMP/'audit'
        months=MONTHS[:-3] if old else MONTHS[-3:]
        records=[]
        for month in months:
            file=folder/(month+'.parquet')
            if old: rec=validated_clean_cache(file,reports)
            else:
                raw=args.new/(month+'.csv')
                if raw.stat().st_size!=SIZES[month]: raise ValueError(f'check release size {month}')
                rec=clean_month(con,raw,folder,reports)
            print(month,rec['clean_rows'],flush=True)
            records.append({k:rec[k] for k in ['source_file','source_sha256','source_rows','clean_rows',
                        'exact_duplicate_rows_removed','invalid_rows','conflicting_keys','passengers']})
        paths=','.join(literal((folder/(m+'.parquet')).as_posix()) for m in months)
        con.execute(f"create or replace view od as select * from read_parquet([{paths}])")
        con.execute("""create or replace temp table hourly as
             with n as (select service_date,source_hour,count(distinct destination_station) as size
                        from od group by 1,2),
             origins as (select service_date,source_hour,origin_station as station,count(*) as k,
                        sum(passengers)::bigint as origin_count from od group by 1,2,3)
             select service_date,source_hour,station,origin_count from origins join n using(service_date,source_hour)
             where k=size""")
        total=con.execute('select sum(origin_count) from hourly').fetchone()[0]
        assert total==sum(rec['passengers'] for rec in records), 'Some OD mass missing'
        export(con,"select * from hourly order by 1,2,3",stage+'.parquet')
        if old:
            export(con,"""select origin_station,destination_station,sum(passengers)::bigint passengers
               from od where service_date < '2024-01-01' and origin_station<>destination_station
               group by 1,2 order by 1,2""",'train_od.parquet')
            export(con,"""select source_hour,origin_station,destination_station,passengers from od
               where service_date='2025-08-30' and passengers>0 order by 1,2,3""",'replay.parquet')
        (INPUT/(stage+'.json')).write_text(json.dumps(records,indent=2)+'\n',encoding='utf8')
        print(stage,con.execute('select count(*), count(distinct service_date),count(distinct station) from hourly').fetchone(),flush=True)
if __name__=='__main__':main()
