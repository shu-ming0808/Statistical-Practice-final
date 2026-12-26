"""Data figures for the daily report. Uses only aggregate files in the repository."""
from pathlib import Path
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager, FontProperties
from matplotlib.colors import ListedColormap
from matplotlib.ticker import StrMethodFormatter

root = Path(__file__).resolve().parents[1]
p = root / "results/daily"
b = root / "results/benchmark"
out = root / "report/daily/picture"
out.mkdir(parents=True, exist_ok=True)
font = Path(os.environ.get('KAIU_FILE','C:/Windows/Fonts/kaiu.ttf'))
fontManager.addfont(font)
kai = FontProperties(fname=font).get_name()
plt.rcParams.update({'font.family':['DejaVu Serif',kai], 'font.size':12,
 'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,
 'axes.spines.left':False,'axes.spines.bottom':False,'axes.axisbelow':True,
 'xtick.major.size':0,'ytick.major.size':0,'pdf.fonttype':42,'axes.labelpad':6,
 'axes.titlepad':10,'text.color':'#141414','axes.labelcolor':'#191919'})
ink='#1c1c1c'
grid='#d6d6d6'
grey='#656565'


def save(fig,name):
    fig.savefig(out/('mrt-'+name+'.pdf'),bbox_inches='tight',pad_inches=.1,
                metadata={'CreationDate':None,'ModDate':None})
    plt.close(fig)


def ticks():
    s=pd.to_datetime(pd.read_csv(p/'example_92.csv').synthetic_event_time)
    x=((s-s.dt.floor('h')).dt.total_seconds()/60).values
    assert len(x)==92 and (np.diff(x)>=0).all()
    fig,(a,c)=plt.subplots(2,1,figsize=(8.6,2.5),sharex=True,
         gridspec_kw={'height_ratios':[1,2.1],'hspace':.12})
    a.vlines(x,0,1,lw=1.05,color=ink)
    a.set(ylim=(-.1,1.1),yticks=[.5],yticklabels=['逐筆進站'])
    hist=np.histogram(x,bins=np.arange(0,61,5))[0]
    c.bar(np.arange(2.5,60,5),hist,color='#bdbdbd',width=4.6)
    c.bar_label(c.containers[0],padding=2,fontsize=11)
    c.set(ylim=(0,hist.max()+3.3),yticks=[hist.max()/2],yticklabels=['每 5 分鐘'],
          xlim=(0,60),xticks=np.arange(0,61,10),
          xticklabels=[f'17:{j:02d}' for j in range(0,60,10)]+['18:00'])
    c.axhline(0,lw=1,color=ink)
    save(fig,'ticks')


def sequence():
    z=pd.read_csv(p/'sequence_example.csv')
    order=['大橋頭站','中山','北門']
    fig,a=plt.subplots(figsize=(8.55,2.56))
    a.set(xlim=(-.45,3.48),ylim=(2.55,-.69),xticks=range(4),yticks=range(3),
          xticklabels=['20 時','21 時','22 時','23 時（目標）'],yticklabels=['大橋頭','中山','北門'])
    a.xaxis.tick_top()
    a.tick_params(pad=6)
    for j,s in enumerate(order):
        for i,h in enumerate(range(20,24)):
            r=z[(z.station==s)&(z.source_hour==h)]
            if r.empty or (i==3 and j<2):continue
            v=r.iloc[0]
            high=bool(v.high)
            a.add_patch(plt.Rectangle((i-.405,j-.345),.81,.69,facecolor=ink if high else '#ededed'))
            a.text(i,j,f'{v.origin_count/v.med:.3f} 倍',color='white' if high else ink,ha='center',va='center',fontsize=13)
    a.axvline(2.5,ls='--',color=grey,lw=1)
    a.annotate('',(1.76,.64),(1.26,.37),arrowprops=dict(arrowstyle='-|>',lw=1.45,color='black',
          shrinkA=0,shrinkB=0,mutation_scale=12))
    save(fig,'sequence')


def neighbors():
    c=pd.read_csv(root/'results/xgb/centers.csv').set_index('place')
    lat,lon=np.radians(c[['lat','lon']].T.to_numpy())
    m=c.index.get_loc('市政府')
    dx=6371.0088*np.cos(lat[m])*(lon-lon[m])
    dy=6371.0088*(lat-lat[m])
    d=2*6371.0088*np.arcsin(np.sqrt(np.sin((lat-lat[m])/2)**2+
                np.cos(lat)*np.cos(lat[m])*np.sin((lon-lon[m])/2)**2))
    ix=d.argsort()[1:9]
    w=1/(d[ix]+.1)
    w/=w.sum()
    fig,(a,g)=plt.subplots(1,2,figsize=(9.15,3.65),gridspec_kw={'width_ratios':[1.48,1],'wspace':.38})
    a.axis('off')
    a.set_aspect('equal')
    a.set(xlim=(-2.04,1.55),ylim=(-1.28,1.53))
    for k in ix:
        a.plot([0,dx[k]],[0,dy[k]],lw=1.1,c='#9b9b9b',zorder=0)
    for k in [m,*ix]:
        a.scatter(dx[k],dy[k],s=110 if k==m else 40,color=ink if k==m else 'white',
                  edgecolor=ink,linewidth=1.3,zorder=2)
        a.annotate(c.index[k],(dx[k],dy[k]),xytext=(0,(-18 if dy[k]<-.5 or c.index[k]=='忠孝敦化' else 9)),
                   ha='center',fontsize=10.5,textcoords='offset points')
    g.barh(range(8),100*w,color='#565656',height=.56)
    g.set(yticks=range(8),yticklabels=c.index[ix],xlim=(0,21),ylim=(7.7,-.7),xticks=[])
    g.tick_params(labelsize=10.5)
    g.bar_label(g.containers[0],labels=[f'{v:.1%}' for v in w],padding=4,fontsize=10)
    g.set_title('八站都有資料時的權重',fontsize=12)
    save(fig,'neighbors')


def city():
    z=pd.read_csv(b/'city_hall.csv').sort_values('target_hour')
    z=z[z.target_hour>=6].set_index('target_hour')
    assert len(z)==18 and z.at[18,'actual']==10272
    fig,(a,e)=plt.subplots(2,1,figsize=(8.7,3.86),sharex=True,gridspec_kw={'height_ratios':[3,1],'hspace':.15})
    a.grid(axis='y',color=grid,lw=.65)
    a.set(xlim=(5.7,23.35),ylim=(0,11800),xticks=[6,8,10,12,14,16,18,20,22,23],
          yticks=[0,2500,5000,7500,10000],ylabel='進站人次')
    a.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    a.plot(z.index,z.actual,'o-',lw=1.8,ms=5.8,color=ink,label='實際人次')
    a.plot(z.index,z.C,'s--',lw=1.4,ms=4,mfc='white',color=grey,label='模型 C')
    a.legend(loc='upper left',frameon=False,ncol=2)
    a.annotate('18 時　實際 10,272\\n　　　 預測 10,241'.replace('\\n','\n'),
               (18,10272),(13.4,7750),ha='center',
               arrowprops=dict(arrowstyle='->',lw=1.05,color=ink))
    err=z.C-z.actual
    e.axhline(0,color=ink,lw=.7)
    e.bar(z.index,err,width=.57,color=['#181818' if i==18 else '#858585' for i in err.index])
    e.set(ylabel='預測減實際',xlabel='時段起始小時',yticks=[-200,0,200],ylim=(-220,320))
    save(fig,'city')

def intervals():
    t=pd.read_csv(b/'tests.csv')
    fig,(a,g)=plt.subplots(1,2,figsize=(9.4,2.6),gridspec_kw={'width_ratios':[1,1.1],'wspace':.55})
    for ax,r,labels,xlim in [
        (a,t.iloc[[2,3]],['Ridge − C','A − C'],(-1.3,20)),
        (g,t.iloc[[4,5,6]],['B − C','D − E','C − E'],(-.34,.57))]:
        ax.grid(axis='x',color=grid,lw=.55)
        ax.axvline(0,ls='--',color=ink,lw=1)
        ax.set(yticks=range(len(r)),yticklabels=labels,xlim=xlim,ylim=(len(r)-.5,-.65))
        for i,x in enumerate(r.itertuples()):
            ax.errorbar(x.delta,i,xerr=[[x.delta-x.lo7],[x.hi7-x.delta]],capsize=4,
                        elinewidth=1.5,fmt='o',ms=6,mfc=ink if x.holm7<.05 else 'white',color=ink)
            ax.text(x.delta,i-.20,f'{x.delta:+.2f}',ha='center',va='bottom',fontsize=11)
        ax.set_xlabel('平均少錯的人次')
        ax.tick_params(labelsize=11)
    a.set_xticks([0,5,10,15,20])
    g.set_xticks([-.2,0,.2,.4])
    a.set_title('模型 C 與兩個基準',fontsize=13)
    g.set_title('鄰站與序列的額外效果',fontsize=13)
    save(fig,'contrasts')


def spatial():
    z=pd.read_csv(p/'october.csv').set_index('site').join(pd.read_csv(root/'results/xgb/centers.csv').set_index('place'))
    slope=(z.z*z.lag).mean()
    assert len(z)==119 and abs(slope-.472198)<.00001
    fig,(a,g)=plt.subplots(1,2,figsize=(8.5,3.7),gridspec_kw={'wspace':.35})
    for r in pd.read_csv(root/'extension/links.csv').itertuples():
        coords=z.loc[[r.a,r.b]]
        a.plot(coords.lon,coords.lat,color='#b0b0b0',lw=.85,zorder=0)
    a.set_aspect(1/np.cos(np.radians(25)))
    a.axis('off')
    for ax in a,g:
        for side,mark,fill,lab in [(False,'o','white','低於全網平均'),(True,'^',ink,'高於全網平均')]:
            pts=z[(z.z>=0)==side]
            x,y=(pts.lon,pts.lat) if ax==a else (pts.z,pts.lag)
            ax.scatter(x,y,s=25,marker=mark,facecolor=fill,edgecolor=ink,lw=.7,label=lab,zorder=2)
    a.set_title('十月各站的相對偏差',fontsize=13)
    g.axhline(0,lw=.75,c='#aaa')
    g.axvline(0,lw=.75,c='#aaa')
    xx=np.array([-3,2.2])
    g.plot(xx,xx*slope,ls='--',lw=1.2,color=grey)
    g.set(xlabel='本站標準化殘差',ylabel='最近五站的平均值')
    g.set_title(f'Moran’s I = {slope:.3f}',fontsize=13)
    a.legend(loc='upper left',bbox_to_anchor=(-.25,-.025),ncol=2,fontsize=10,frameon=False,handletextpad=.12,columnspacing=.9)
    save(fig,'residuals')


def fireworks():
    m=pd.read_csv(p/'fireworks_counts.csv').pivot(index='station',columns='source_hour',
            values='high_days').loc[['北門','大橋頭站','雙連','民權西路']]
    fig,a=plt.subplots(figsize=(8.4,2.34))
    a.imshow(m,aspect='auto',vmin=0,vmax=6,cmap=ListedColormap(['#f4f4f4','#dedede','#ccc','#aaa','#888','#555','#202020']))
    a.set(xticks=np.arange(6),yticks=np.arange(4),xticklabels=[f'{k} 時' for k in m.columns],
          yticklabels=['北門','大橋頭','雙連','民權西路'])
    a.xaxis.tick_top()
    a.tick_params(pad=6)
    for (i,j),v in np.ndenumerate(m.to_numpy()):
        a.text(j,i,str(v),ha='center',va='center',fontsize=13,color='white' if v>=4 else ink)
    for i in range(5):a.axvline(i+.5,color='white',lw=2)
    for i in range(3):a.axhline(i+.5,color='white',lw=2)
    save(fig,'fireworks')


if __name__=='__main__':
    ticks()
    sequence()
    neighbors()
    city()
    intervals()
    spatial()
    fireworks()
