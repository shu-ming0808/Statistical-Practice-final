"""Derive unique stop links from the statistical-practice transport snapshot."""
import pandas as pd
from pathlib import Path
import sys
base=Path(__file__).resolve().parent
source=Path(sys.argv[1])
d=pd.read_csv(source,encoding='cp950')
routes={'淡水-廣慈/奉天宮':'R','北投-新北投':'R','動物園-南港展覽館':'BR','南港展覽館-頂埔':'BL',
        '南勢角-迴龍':'O','南勢角-蘆洲':'O','松山-新店':'G','七張-小碧潭':'G','新北產業園區-大坪林':'Y'}
def name(x):
    return '台北車站' if x=='捷運台北車站' else x.removeprefix('捷運').removesuffix('站')
pairs=pd.DataFrame([(routes[r.stationbus],name(r.stationA),name(r.stationB)) for r in d.itertuples()
                    if r.stationbus in routes],columns=['line','a','b']).drop_duplicates()
print(pairs.groupby('line').size())
nodes=lambda df:set(df.a)|set(df.b)
print('All',len(nodes(pairs)), 'five lines',len(nodes(pairs[pairs.line!='Y'])))
assert nodes(pairs)==set(pd.read_csv(base/'rail_km.csv',index_col=0).index)
pairs.to_csv(base/'links.csv',index=False,lineterminator='\n',encoding='utf8')
