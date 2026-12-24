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
(folder/'data.json').write_text(json.dumps(package,ensure_ascii=False,separators=(',',':')),encoding='utf8')
print(len(series),len(labels),len(links))
