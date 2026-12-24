"""Prepare the five ablations for the classroom replay."""
from pathlib import Path
import pandas as pd
import json

folder=Path(__file__).resolve().parent
root=folder.parents[1]
p=root/'results/daily'
centers=pd.read_csv(root/'results/xgb/centers.csv').set_index('place').sort_index()
links=pd.read_csv(folder.parent/'links.csv')
q=pd.read_csv(root/'tmp/xgb/daily_predictions.csv.gz').set_index(['service_date','target_hour','site']).sort_index()
s=q.unstack('site')
assert len(s)==1730 and len(q)==205870
scores=pd.read_csv(p/'station_mae.csv').set_index('site').loc[centers.index]
avg=pd.read_csv(p/'scores.csv').query("part=='autumn'").set_index('model')
def counts(key):
    values=s[key][centers.index]
    assert not values.isna().any().any()
    return values.round().astype(int).values.tolist()
payload={
  'daily':True,
  'stops':[[name,row.lat,row.lon] for name,row in centers.iterrows()],
  'links':[[r.line,centers.index.get_loc(r.a),centers.index.get_loc(r.b)] for r in links.itertuples()],
  'hours':[[d,h] for d,h in s.index],
  'real':counts('target_count'),
  'variants':{k:dict(label=label,mae=round(avg.loc[k,'mae'],2),pred=counts(k),scores=scores[k].round(2).tolist())
    for k,label in [('local','只看本站'),('system','本站與全網'),('spatial','再加地理鄰站'),('pairs','再加無序站對'),('ordered','再加先後方向')]}
}
(folder/'daily.json').write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf8')
