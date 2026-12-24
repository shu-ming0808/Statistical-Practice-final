"""Print-ready figures from the published, aggregated result tables."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import StrMethodFormatter
import numpy as np
import pandas as pd
from evaluate import RES, PROJECT

OUT=PROJECT/'report'
def style():
    known={f.name for f in font_manager.fontManager.ttflist}
    face=next((name for name in ['Microsoft JhengHei','Noto Sans CJK TC','Noto Sans CJK JP','PingFang TC','Microsoft YaHei'] if name in known),None)
    if not face: raise RuntimeError('Install a Traditional Chinese sans-serif font')
    plt.rcParams.update({'font.family':face,'font.size':10,'axes.spines.right':False,
                         'axes.spines.top':False,'axes.linewidth':.7,'pdf.fonttype':42,
                         'axes.unicode_minus':False,'xtick.major.size':3,'ytick.major.size':3})

def export(fig,name):
    fig.savefig(OUT/(name+'.pdf'),bbox_inches='tight',pad_inches=.05)
    plt.close(fig)

def fireworks():
    q=pd.read_csv(RES/'beimen.csv')
    q=q[q.service_date=='2025-08-30']
    fig,ax=plt.subplots(figsize=(6.4,2.46))
    for key,lab,col,marker,ls in [('target_count','實際旅次','black','o','-'),
                  ('both','雙鄰站預測','.28','s','--'),('baseline','歷史背景','.55','^',':')]:
        ax.plot(q.target_hour,q[key],marker=marker,markersize=4,linewidth=1.55,
                label=lab,color=col,ls=ls)
    ax.set(xticks=q.target_hour,xticklabels=[f'{h} 時' for h in q.target_hour],
           ylim=(0,12100),yticks=np.arange(0,11000,2500),ylabel='起站旅次數')
    ax.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    ax.grid(axis='y',alpha=.22)
    ax.annotate('10,251',xy=(21,10251),xytext=(0,5),textcoords='offset points',ha='center')
    ax.annotate('3,253',xy=(21,3253),xytext=(12,6),textcoords='offset points')
    ax.legend(loc='upper left',frameon=False)
    export(fig,'beimen')

def spatial():
    df=pd.read_csv(RES/'monthly_spatial_deviations.csv')
    loc=json.loads((RES/'station_relations.json').read_text(encoding='utf8'))['station_centers']
    coords={v['physical_name']:(v['longitude'],v['latitude']) for v in loc.values()}
    fig,axes=plt.subplots(1,2,figsize=(6.45,2.93))
    for ax,m in zip(axes,['2026-07','2026-10']):
        sub=df[df.month.str[:7]==m]
        x,y=np.array([coords[s] for s in sub.physical_station]).T
        z=sub.mean_log_deviation.to_numpy()
        centered=z-z.mean()
        for sign,label,fill in [(1,'高於當月站均值','black'),(-1,'低於當月站均值','white')]:
            keep=np.sign(centered)==sign
            ax.scatter(x[keep],y[keep],s=np.clip(10+np.abs(centered[keep])*950,10,100),
                       linewidths=.7,edgecolors='black',facecolors=fill,label=label)
        ax.set_aspect(1/np.cos(np.deg2rad(25)))
        ax.set_title(m,fontsize=11)
        ax.tick_params(labelsize=8)
        ax.set(xticks=[121.45,121.55,121.65],yticks=[24.95,25.05,25.15])
        ax.ticklabel_format(useOffset=False)
        ax.grid(alpha=.16)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,-.09))
    export(fig,'spatial')

def weekly():
    d=pd.read_csv(RES/'weekly.csv')
    d=d[d.period=='autumn']
    x=np.arange(len(d))
    fig,ax=plt.subplots(figsize=(6.52,2.26))
    y=(d.both-d.local)/d.n
    ax.bar(x,y,color=['.25' if a<0 else '.73' for a in y],width=.63)
    ax.axhline(0,color='k',linewidth=.7)
    ax.grid(axis='y',alpha=.15)
    ax.set_ylabel('MAE 差值（人次）')
    ax.set_xticks(x,[s[5:].replace('-','/') for s in d.week],rotation=38,ha='right',fontsize=8)
    ax.set_xlim(-.7,len(x)-.3)
    export(fig,'weekly')

if __name__=='__main__':
    style()
    fireworks()
    spatial()
    weekly()
