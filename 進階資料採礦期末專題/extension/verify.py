"""Cut off input histories before forecasting. Match the independent batch backtest."""
import pandas as pd
import numpy as np
from panel import TMP,OUT,NEW,KEY,ROOT,HERE
from predict import predict
from threadpoolctl import threadpool_limits

def check():
    data=pd.read_csv(OUT/'all_predictions.csv.gz',parse_dates=['service_date'])
    assert len(data)==207600 and not data.duplicated(KEY).any()
    assert data.groupby(KEY[:2]).station.nunique().eq(120).all()
    assert data.groupby(KEY[:2]).place.nunique().eq(119).all()
    assert data[data.station==NEW].shape[0]==1730
    assert '%s'%data.service_date.dt.date.min()=='2026-09-01'
    centers=pd.read_csv(OUT/'centers.csv')
    links=pd.read_csv(HERE/'links.csv')
    assert set(data.place)==set(centers.place)==(set(links.a)|set(links.b))
    assert len(pd.read_csv(OUT/'residual_moran.csv'))==12
    assert not data[data.target_hour==2].service_date.ne('2026-10-31').any()
    assert data.target_hour.isin([1,2,*range(6,24)]).all()
    reference=pd.read_csv(OUT/'performance.csv').query("sample=='all' and model=='system_geo'").mae.iloc[0]
    assert abs((data.target_count-data.system_geo).abs().mean()-reference)<.0001
    for day in ['2026-09-01 06:00','2026-10-31 01:00','2026-11-30 17:00']:
        snap=predict(pd.Timestamp(day))
        cmp=snap.merge(data[KEY+['system_geo','target_count']],on=KEY,validate='1:1')
        assert len(cmp)==120
        error=(cmp.prediction-cmp.system_geo).abs().max()
        print(day,len(cmp),error,flush=True)
        assert error<0.00051
    cmp.to_csv(OUT/'illustration.csv',index=False,encoding='utf-8-sig',float_format='%.3f',lineterminator='\n')
    print('Verified all keys, coverage, station coordinates, MAE and three truncated panels.')
if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):check()
