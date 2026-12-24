"""Select on 2024, freeze the specification for ablations and spatial blocks."""
import json
import numpy as np
import pandas as pd
import duckdb
from xgboost import XGBRegressor
from threadpoolctl import threadpool_limits
from panel import Panel, OUT, TMP, LOCAL, KEY, CONFIG, NEW, weights, average, sql_path

ORIGINAL = CONFIG['settings']['2026']['xgboost']
SPECS = {'direct':ORIGINAL,'log':ORIGINAL,
         'deep_log':dict(ORIGINAL,n_estimators=400,max_depth=7,min_child_weight=50)}
VARIANTS={'local':[], 'system':['system'],'geo':['geo'],'rail':['rail'],
          'system_geo':['system','geo'],'full':['system','geo','rail']}

def estimate(f,features,spec,train,test):
    reg=XGBRegressor(**SPECS[spec],objective='reg:squarederror',tree_method='hist',
                     random_state=CONFIG['seed'],n_jobs=4)
    offset=f.offset.to_numpy(dtype='float64')
    y=f.target_count.to_numpy(dtype='float64')
    y0=y if spec=='direct' else np.log1p(y)-offset
    mat=f[features].to_numpy(dtype='float32')
    reg.fit(mat[train],y0[train])
    pred=reg.predict(mat[test]).astype('float64')
    if spec!='direct':pred=np.expm1(pred+offset[test])
    return reg,np.maximum(pred,0.)

def save(frame,name):
    con=duckdb.connect(config={'threads':2})
    con.register('frame',frame)
    con.execute(f"copy frame to {sql_path(TMP/name)} (format parquet, compression zstd)")
    con.close()

def csv(f,name):
    f.to_csv(OUT/name,index=False,encoding='utf-8-sig',lineterminator='\n',float_format='%.7f')

def execute():
    panel=Panel()
    f=panel.f
    groups=panel.spatial()
    keys={v:LOCAL+sum((groups[k] for k in names),[]) for v,names in VARIANTS.items()}
    train,valid,test=[f.split.eq(s).to_numpy() for s in ['train','validation','autumn']]
    assert (train.sum(),valid.sum(),test.sum())==(736237,140182,207600)
    assert not train[f.station.eq(NEW).to_numpy()].any()
    y=f.target_count.to_numpy(dtype='float64')
    hold=f.loc[~train,KEY+['target_count','observed_count','baseline','split','zone','target_n_history']].copy()
    hold['place']=panel.place_names[~train]
    hold['station']=hold.station.astype(str)
    scores=[]
    for name in SPECS:
        reg, pred=estimate(f,keys['full'],name,train,valid)
        mae=np.abs(pred-y[valid]).mean()
        scores.append(dict(variant=name,mae=mae,**SPECS[name]))
        print(name,'validation',mae,flush=True)
    chosen=min(scores,key=lambda r:r['mae'])['variant']
    csv(pd.DataFrame(scores),'selection.csv')
    (OUT/'model.json').write_text(json.dumps(dict(chosen=chosen,params=SPECS[chosen],
        random_state=CONFIG['seed'],features=keys['full'],objective='reg:squarederror',tree_method='hist'),
        indent=2)+'\n',encoding='utf8')
    csv(panel.centers.reset_index(),'centers.csv')
    for var,feat in keys.items():
        reg,pred=estimate(f,feat,chosen,train,~train)
        hold[var]=pred
        if var=='full':reg.save_model(TMP/'full.ubj')
        print(var,'MAE on autumn',abs(pred[test[~train]]-y[test]).mean(),flush=True)
    save(hold,'forecast.parquet')
    a=hold.loc[hold.split=='autumn',KEY+['target_count','place','zone','local','full']].copy()
    s=panel.pid[test]
    times=pd.MultiIndex.from_frame(a[KEY[:2]]).factorize(sort=True)[0]
    shape=(int(times.max())+1,len(panel.centers))
    assert shape==(1730,119)
    a['zone_hold']=np.nan
    a['no_own_data']=np.nan
    for zone in range(1,6):
        panel.spatial(omitted=zone)
        _,pred=estimate(f,keys['full'],chosen,train & (panel.zone!=zone),test)
        excluded=(panel.centers.zone.to_numpy()==zone)
        mask=excluded[s]
        a.loc[mask,'zone_hold']=pred[mask]
        # No local information at all: interpolate other districts' forecasts, not their future actuals.
        buf=np.zeros(shape)
        np.add.at(buf,(times[~mask],s[~mask]),pred[~mask])
        buf[:,excluded]=np.nan
        blind=average(buf,weights(panel.dist['geo'],~excluded))
        a.loc[mask,'no_own_data']=blind[times[mask],s[mask]]
        print('zone',zone,'held stations',excluded.sum(),flush=True)
    assert np.isfinite(a[['zone_hold','no_own_data']]).all().all()
    save(a,'blocks.parquet')

if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):
        execute()
