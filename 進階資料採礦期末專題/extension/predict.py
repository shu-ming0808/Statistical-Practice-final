"""Predict one next source hour, using only origin counts through --asof."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from threadpoolctl import threadpool_limits
from panel import Panel,OUT,TMP,KEY,ROOT
from fit import csv

def predict(asof,files=None):
    asof=pd.Timestamp(asof)
    if asof<pd.Timestamp('2026-09-01'):
        raise ValueError('This all-station model is for the September 2026 network onward.')
    if asof.hour==1 and asof.date().isoformat()!='2026-10-31':
        raise ValueError('The regular next bin after 01:00 is missing.')
    panel=Panel(asof=asof,files=files)
    panel.spatial()
    f=panel.f
    if len(f)!=120 or f.station.nunique()!=120:
        raise ValueError('This snapshot requires 120 origin labels at the issue hour.')
    assert f.target_count.isna().all()
    reg=XGBRegressor(n_jobs=4)
    reg.load_model(OUT/'system_geo.ubj')
    names=json.loads((OUT/'replay_model.json').read_text())['features']
    assert not {'target_count','station','service_date'} & set(names)
    yhat=np.maximum(0,np.expm1(reg.predict(f[names].to_numpy(dtype='float32')).astype(float)
                               +f.offset.to_numpy(dtype=float)))
    frame=f[KEY+['observed_hour','observed_count','baseline']].copy()
    frame['place']=panel.place_names
    frame['prediction']=yhat
    frame['station']=frame.station.astype(str)
    return frame

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--asof',default='2026-11-30 17:00')
    ap.add_argument('--input',type=Path,nargs='+',help='Complete hourly history through cutoff, same schema as inputs/new.parquet')
    ap.add_argument('--save',type=Path,default=TMP/'next_hour.csv')
    args=ap.parse_args()
    with threadpool_limits(limits=1,user_api='blas'):
        out=predict(args.asof,args.input)
    args.save.parent.mkdir(exist_ok=True,parents=True)
    out.to_csv(args.save,index=False,encoding='utf-8-sig',float_format='%.5f')
    print('Predicted',len(out),'labels;',out.place.nunique(),'sites:',args.save)
