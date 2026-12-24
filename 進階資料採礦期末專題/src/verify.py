"""Reconcile input releases, predictions, ordered episodes and result tables."""
import json
import duckdb
import pandas as pd
import numpy as np
from evaluate import RES, TMP, PROJECT, sql_path, MODELS

def main():
    data=PROJECT/'inputs'
    con=duckdb.connect(config={'threads':2,'memory_limit':'512MB'})
    for label in ['old','new']:
        manifest=json.loads((data/(label+'.json')).read_text())
        totals=dict(con.sql(f"""select strftime(service_date,'%Y%m'),sum(origin_count)
                           from read_parquet({sql_path(data/(label+'.parquet'))}) group by 1""").fetchall())
        assert totals=={rec['source_file'][:6]:rec['passengers'] for rec in manifest}
        if label=='new':
            for rec in manifest:
                receipt=json.loads((data/(rec['source_file'][:6]+'.json')).read_text())
                assert rec['source_sha256']==receipt['sha256']
    stat=pd.read_csv(RES/'counts.csv').set_index('split')
    assert stat.n.to_dict()==dict(train=736237, validation=140182,summer=280364,autumn=205870)
    con.execute(f"create view preds as select * from read_parquet({sql_path(TMP/'predictions.parquet')})")
    s=pd.read_csv(RES/'scores.csv')
    for split in ['validation','summer','autumn']:
        ref=s[s.period==split].set_index('model').loc[MODELS]
        pred=con.sql("select "+','.join(f'avg(abs("{m}"-target_count))' for m in MODELS)+
                 f" from preds where split='{split}'").fetchone()
        np.testing.assert_allclose(pred,ref.mae,atol=.000001)
    c=pd.read_csv(RES/'contrasts.csv')
    weeks=pd.read_csv(RES/'weekly.csv')
    for split,g in weeks.groupby('period'):
        for m,b in [('both','local'),('ordered','unordered')]:
            row=c[(c.period==split)&(c.new==m)&(c.old==b)].iloc[0]
            assert abs((g[m]-g[b]).sum()/g.n.sum()-row.difference)<1e-6
    stream=json.loads((RES/'stream.json').read_text())
    assert stream['windows']['minute']['max_error']==0
    assert stream['ticks']==con.sql(f"""select sum(origin_count) from read_parquet({sql_path(data/'old.parquet')})
                         where service_date='2025-08-30'""").fetchone()[0]
    test=pd.read_csv(RES/'beimen_windows.csv')
    for _,g in test.groupby(['service_date','target_hour']):
        a=g[(g.station=='大橋頭站')&g.high_flag].source_hour
        b=g[(g.station=='中山')&g.high_flag].source_hour
        assert any(i<j<=i+2 for i in a for j in b)
    assert len(json.loads((RES/'moran_all_stations.json').read_text())['results'])==7
    print('Verified monthly totals, source digests, all MAEs, paired weekly differences, stream counts and Beimen patterns.')

if __name__=='__main__':main()
