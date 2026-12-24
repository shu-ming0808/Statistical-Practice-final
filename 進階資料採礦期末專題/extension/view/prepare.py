"""Pack observations and predictions, aggregated by station name, for an offline replay."""
import json
import pandas as pd
from pathlib import Path

folder=Path(__file__).resolve().parent
out=folder.parents[1]/'results/xgb'
labels=pd.read_csv(out/'centers.csv').sort_values('place').set_index('place')
links=pd.read_csv(folder.parent/'links.csv')
data=pd.read_csv(out/'all_predictions.csv.gz')
df=data.groupby(['service_date','target_hour','place'],sort=True)[['target_count','system_geo']].sum()
series=df.unstack('place').sort_index()
assert len(series)==1730 and not series.isna().any().any()
package={
    'stops': [[s,round(v.lat,6),round(v.lon,6)] for s,v in labels.iterrows()],
    'links': [[r.line,labels.index.get_loc(r.a),labels.index.get_loc(r.b)] for r in links.itertuples()],
    'hours': [[d,h] for d,h in series.index],
    'real':series.target_count[labels.index].astype('int32').values.tolist(),
    'pred':series.system_geo[labels.index].round().astype('int32').values.tolist(),
    'scores':pd.read_csv(out/'sites.csv').set_index('site').loc[labels.index,'system_geo'].round(1).tolist()
}

local=pd.read_csv(out/'local_moran.csv')
global_i=pd.read_csv(out/'residual_moran.csv')
contrast=pd.read_csv(out/'site_contrasts.csv').iloc[1]
corr=pd.read_csv(out/'correction_scores.csv').set_index('model')
mae=pd.read_csv(out/'zone_tests.csv').query("zone=='all'").set_index('model').mae
package['scoresByModel']={key:round(mae[key],4) for key in ['local','system','system_geo']}
package['scoresByModel'].update({key:round(corr.mae[key],4) for key in ['temporal','spatial_lag']})
package['increment']=[round(contrast.difference,4),int(contrast.improved),round(contrast.low95,4),round(contrast.high95,4)]
package['diagnostics']={}
for m,x in local.groupby('month'):
    x=x.set_index('site').loc[labels.index]
    g=global_i[global_i.month.eq(m)].set_index('model')
    assert len(x)==119 and abs(x.local_i.mean()-g.loc['system_geo','moran_i'])<.0001
    package['diagnostics'][int(m)]={
        'points':[[row.z,row.lag,row.adjusted_p,row.local_i,row.conditional_p,
            [labels.index.get_loc(v) for v in row.neighbors.split('|')]] for row in x.itertuples()],
        'globalI':float(g.loc['system_geo','moran_i']),
        'p':float(g.loc['system_geo','p_bonferroni']),
        'baselineI':float(g.loc['local','moran_i']),
        'significant':int(x.significant.sum())
    }

(folder/'data.json').write_text(json.dumps(package,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print(len(series),len(labels),len(links))
