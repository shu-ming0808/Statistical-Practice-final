"""Draw the 06–23 h continuous segment of the 30 November City Hall example."""
from pathlib import Path
import os
import pandas as pd
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import StrMethodFormatter

ROOT = Path(__file__).resolve().parents[1]
font = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts/kaiu.ttf'
if font.is_file():
    font_manager.fontManager.addfont(str(font))
    family = font_manager.FontProperties(fname=str(font)).get_name()
else:
    family = 'Noto Sans CJK TC'
mpl.rcParams.update({'font.family': ['DejaVu Sans', family], 'pdf.fonttype': 42, 'font.size': 12})
df = pd.read_csv(ROOT/'results/stream_forecast/city_hourly.csv').set_index('target_hour')
df = df.loc[6:23]
assert df.index.tolist() == list(range(6, 24))
assert df.exact.equals(df.counter119)
assert df.loc[18, ['actual','counter119','daily5000']].round().tolist() == [10272,10241,5919]

fig, ax = plt.subplots(figsize=(8.6,3.88))
fig.subplots_adjust(left=.114,right=.984,top=.81,bottom=.185)
ax.set_axisbelow(True)
ax.yaxis.grid(color='#dddddf',linewidth=.72)
ax.vlines(18, 5919,10272, color='#88889a', lw=.8, linestyle=':')
ax.plot(df.index, df.actual, color='#15151a', lw=2, marker='o', ms=5.7, label='實際人次')
ax.plot(df.index, df.counter119, color='#3131a6', lw=1.6, marker='o', ms=4.4,
        mfc='white', mew=1.25, label='精確補回的預測')
ax.plot(df.index, df.daily5000, color='#55555d', ls='--', lw=1.8, marker='s',
        mfc='white', mew=1.1, ms=4.2, label='未補回的預測')
ax.set_xlim(5.75,23.25)
ax.set_ylim(0,11200)
ax.set_yticks(range(0,10001,2500))
ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
ax.set_xticks([6,8,10,12,14,16,18,20,22,23])
ax.get_xticklabels()[6].set_weight('bold')
ax.set_xlabel('預測時段起點（時）')
ax.set_ylabel('進站人次')
ax.tick_params(length=0,pad=5,labelsize=10.5)
ax.spines[['left','top','right']].set_visible(False)
ax.spines['bottom'].set_color('#77777a')
ax.legend(loc='lower center', bbox_to_anchor=(.49,1.015), frameon=False,
          ncol=3, handlelength=2.25, columnspacing=1.4, handletextpad=.52, fontsize=12.8)
ax.annotate('實際 10,272', xy=(18,10272), xytext=(14.85,9880),ha='right',va='center',
            arrowprops={'arrowstyle':'-', 'color':'#444', 'lw':.84, 'shrinkB':6})
ax.text(14.85,8440,'精確補回 10,241', ha='right', va='center',color='#3131a6')
ax.annotate('未補回 5,919', xy=(18,df.at[18,'daily5000']),xytext=(17.9,2050),ha='center',bbox={'fc':'white','ec':'none','pad':1},
            arrowprops={'arrowstyle':'-', 'color':'#444', 'lw':.9, 'shrinkB':5})
fig.savefig(ROOT/'report/daily/picture/mrt-stream-city.pdf',metadata={'Creator':'MRT forecast comparison'})
