import React,{useState} from 'react'
import {createRoot} from 'react-dom/client'
import data from './data.json'
import Spatial from './Spatial.jsx'

const {stops,links,hours,real,daily}=data
const names=stops.map(x=>x[0]), dates=[...new Set(hours.map(x=>x[0]))]
const nf=new Intl.NumberFormat('zh-TW'), fmt=x=>nf.format(x)
const hh=x=>String(x).padStart(2,'0')+' 時'
const palette={R:'#df7267',BL:'#628cca',G:'#429881',O:'#dfa042',BR:'#aa866f',Y:'#cdb73d'}
const modes=['預測人次','實際人次','預測誤差']
const xx=stops.map(d=>d[2]*Math.cos(25*Math.PI/180)), yy=stops.map(d=>d[1])
const xmin=Math.min(...xx),ymax=Math.max(...yy)
const scale=Math.min(500/(Math.max(...xx)-xmin),482/(ymax-Math.min(...yy)))
const coords=stops.map((s,i)=>[300+(xx[i]-(Math.max(...xx)+xmin)/2)*scale,273-(yy[i]-(ymax+Math.min(...yy))/2)*scale])
const labels={'淡水':[13,1],'新北投':[10,-10],'南港展覽館':[1,21],'動物園':[10,15],'新店':[10,12],'頂埔':[12,16],'迴龍':[-11,-8],'蘆洲':[-12,-13],'新北產業園區':[-14,-8],'廣慈/奉天宮':[12,7],'內湖':[5,-16],'板橋':[-13,-6]}
const color=(v,mode)=>mode===2?(v<0?'#bf562a':v>0?'#336ba8':'#a3adad'):mode===1?'#346798':'#006754'
const radius=(v,mode)=>2.6+Math.min(7,Math.sqrt(Math.abs(v))*(mode===2 ? .24 : .066))
function MapPanel({pred,time,site,select,mode,change}){
 const [hover,setHover]=useState(null)
 const [zoom,setZoom]=useState(false)
 const aim=hover??site
 const val=i=>[pred[time][i],real[time][i],pred[time][i]-real[time][i]][mode]
 const [x,y]=coords[aim]
 const [sx,sy]=coords[site]
 const cx=zoom?Math.min(450,Math.max(150,sx)):300, cy=zoom?Math.min(410,Math.max(137,sy)):273
 const z=zoom?2:1
 const tagX=zoom?cx:476
 const tagY=zoom?cy-235/z:84
 return <section className="map">
  <div className="mapTop"><div className="tabs">{modes.map((m,i)=><button aria-pressed={mode===i} onClick={()=>change(i)} key={m}>{m}</button>)}</div>
    <button className="zoom" aria-label="切換站點縮放" onClick={()=>setZoom(!zoom)}>{zoom?'全圖':'放大選站'}</button></div>
  <svg className="network" viewBox={[cx-300/z,cy-273/z,600/z,546/z].join(' ')} role="group" aria-label="119 個站點的人流分布，點選車站查看數值" onMouseLeave={()=>setHover(null)}>
   {links.map(([l,a,b])=><line key={l+a+'-'+b} x1={coords[a][0]} y1={coords[a][1]} x2={coords[b][0]} y2={coords[b][1]} stroke={palette[l]} strokeWidth={2.9/z} opacity=".78" strokeLinecap="round"/>)}
   {Object.entries(labels).map(([name,[dx,dy]])=>{
     const id=names.indexOf(name),[ax,ay]=coords[id]
     return id!==aim&&Math.hypot(ax-x,ay-y)>52/z?<text key={name} x={ax+dx/z} y={ay+dy/z} fontSize={13.6/z} textAnchor={name==='南港展覽館'?'middle':dx<0?'end':'start'} dominantBaseline="central" fill="#4a615e" stroke="#f5f7f7" strokeWidth={4/z} paintOrder="stroke">{name}</text>:null
   })}
   {coords.map(([a,b],i)=><circle key={i} cx={a} cy={b} r={radius(val(i),mode)/z} fill={color(val(i),mode)} stroke="white" strokeWidth={1.35/z}/>)}
   {!zoom&&<path d={'M'+tagX+','+(tagY+12)+' L'+x+','+y} stroke="#20433d" strokeWidth="1.2" strokeDasharray="3 4" pointerEvents="none"/>}
   <circle cx={x} cy={y} r={radius(val(aim),mode)/z} fill="#f5ae28" stroke="#fff" strokeWidth={1.5/z}/>
   <circle cx={x} cy={y} r={(radius(val(aim),mode)+3.5)/z} fill="none" stroke="#172d2b" strokeWidth={1.8/z}/>
   {coords.map(([a,b],i)=><circle key={i} cx={a} cy={b} r={Math.max(6,radius(val(i),mode))/z} fill="transparent" className="point" data-station={names[i]} aria-label={names[i]}
     onMouseEnter={()=>setHover(i)} onMouseLeave={()=>setHover(null)} onClick={()=>{setHover(null);select(i)}}/>)}
   <g className="tag" transform={'translate('+tagX+','+tagY+') scale('+(1/z)+')'}>
     <rect x="-91" y="-18" width="182" height="36" rx="5" fill="#172f2e"/>
     <text fontSize="16" fontWeight="600" textAnchor="middle" fill="white" y="5">{names[aim]}　{mode===2&&val(aim)>0?'+':''}{fmt(val(aim))}</text>
   </g>
  </svg>
  <div className="legend">{mode===2?<><span><i style={{background:color(-1,mode)}}/>低估</span><span><i style={{background:color(1,mode)}}/>高估</span><span>圓越大，誤差越大</span></>:<><span>起站旅次</span>{[500,3000,10000].map(v=><span key={v}><i style={{width:1.55*radius(v,mode),height:1.55*radius(v,mode),background:color(v,mode)}}/>{fmt(v)}</span>)}</>}</div>
 </section>
}

function Series({pred,items,site,time,pick}){
 const peak=Math.max(...items.flatMap(i=>[real[i][site],pred[i][site]]),10)
 const ceiling=Math.ceil(peak/(peak>4000?2000:peak>500?500:100))*(peak>4000?2000:peak>500?500:100)
 const xx=i=>47+(hours[i][1]-1)*15.3, yy=v=>144-122*v/ceiling
 const path=arr=>items.map((i,j)=>(j===0||hours[i][1]!==hours[items[j-1]][1]+1?'M':'L')+xx(i)+' '+yy(arr[i][site])).join(' ')
 return <svg className="series" viewBox="0 0 400 171" aria-label="全日逐時人次，實線是預測，虛線是實際">
 {[0,.5,1].map(i=><g key={i}><line x1="46" y1={yy(ceiling*i)} x2="388" y2={yy(ceiling*i)} stroke="#e9eeeb"/><text x="40" textAnchor="end" y={yy(ceiling*i)+4}>{fmt(ceiling*i)}</text></g>)}
 <line x1={xx(time)} x2={xx(time)} y1="11" y2="144" stroke="#588580" strokeDasharray="2 3"/>
 {[pred,real].map((v,k)=><g key={k}><path d={path(v)} stroke={k?'#4075ad':'#006754'} strokeWidth={k?1.9:2.6} strokeDasharray={k?'4 4':''} fill="none"/>{items.map(i=><circle key={i} cx={xx(i)} cy={yy(v[i][site])} r={i===time?4:2} fill={k?'#4075ad':'#006754'}/>)}</g>)}
 {items.map(i=><g key={i}><rect x={xx(i)-7.6} y="0" width="15.2" height="169" fill="transparent" className="point" onClick={()=>pick(i)}><title>{hh(hours[i][1])+' · 預測 '+fmt(pred[i][site])+'，實際 '+fmt(real[i][site])}</title></rect>{[1,6,9,12,15,18,21,23].includes(hours[i][1])&&<text x={xx(i)} textAnchor="middle" y="165">{hours[i][1]}</text>}</g>)}
 </svg>
}

function App(){
 const [space,toggle]=useState(!daily&&location.hash==='#spatial')
 React.useEffect(()=>{
  const change=()=>toggle(!daily&&location.hash==='#spatial')
  window.addEventListener('hashchange',change)
  return ()=>window.removeEventListener('hashchange',change)
 },[])
 const [variant,setVariant]=useState('spatial')
 const {pred,scores}=daily?data.variants[variant]:data
 const [time,setTime]=useState(hours.findIndex(([d,h])=>d==='2026-11-30'&&h===18))
 const [site,setSite]=useState(names.indexOf(daily?'市政府':'北門'))
 const [mode,setMode]=useState(0)
 const [day,hour]=hours[time],items=hours.map((_,i)=>i).filter(i=>hours[i][0]===day)
 const actual=real[time][site], v=pred[time][site],delta=v-actual
 const order=names.map((_,i)=>i).sort((a,b)=>pred[time][b]-pred[time][a])
 function pickDay(v){
  if(!dates.includes(v))return
  setTime(hours.findIndex(([d,h])=>d===v&&h===(hour===2?1:hour)))
 }
 return <main>
 <header><div><h1>{daily?'北捷日常進站人次預測':'臺北捷運人流預測'}</h1><p>2026 年秋季　·　119 個站點　·　XGBoost</p></div>
 {daily?<div className="toolbar modelSelect">
 <label>模型輸入<select aria-label="模型輸入" value={variant} onChange={e=>setVariant(e.target.value)}>
 {Object.entries(data.variants).map(([key,v],i)=><option key={key} value={key}>{'ABCDE'[i]}　{v.label}</option>)}</select></label>
 <small>全站 MAE <b>{data.variants[variant].mae.toFixed(2)}</b> 人次</small></div>:<nav aria-label="分析頁面"><a href="#forecast" aria-current={!space?'page':undefined}>逐時預測</a><a href="#spatial" aria-current={space?'page':undefined}>空間統計</a></nav>}
 </header>
 {space?<Spatial coords={coords} labels={labels}/>:<>
 <div className="topic"><h2>下一小時，各站會有多少人進站？</h2>
 <div className="toolbar">
 <label>日期<select aria-label="日期" value={day} onChange={e=>pickDay(e.target.value)}>{dates.map(d=><option key={d}>{d}</option>)}</select></label>
 <label>預測時段<select aria-label="預測時段" value={time} onChange={e=>setTime(+e.target.value)}>{items.map(i=><option key={i} value={i}>{hh(hours[i][1])}</option>)}</select></label>
 <div className="steps"><button aria-label="前一筆" onClick={()=>setTime(time-1)} disabled={!time}>‹</button><button aria-label="下一筆" disabled={time===hours.length-1} onClick={()=>setTime(time+1)}>›</button></div>
 </div></div>
 <div className="grid">
  <MapPanel pred={pred} time={time} site={site} mode={mode} change={setMode} select={setSite}/>
  <aside>
    <div className="site"><select aria-label="選擇車站" value={site} onChange={e=>setSite(+e.target.value)}>{names.map((n,i)=><option key={n} value={i}>{n}</option>)}</select><span>截至 {hh(hour-1)} 的資料</span></div>
    <div className="values" aria-live="polite"><div>{hh(hour)}預測<strong>{fmt(v)}</strong></div><div>實際人次<strong>{fmt(actual)}</strong></div><div>{delta===0?'相符':delta<0?'低估':'高估'}<strong>{fmt(Math.abs(delta))}</strong></div></div>
    <div className="plotHead"><b>當天各時段</b><div><span className="pred">預測</span><span className="real">實際</span></div></div>
    <Series pred={pred} time={time} pick={setTime} site={site} items={items}/>
    <p className="note">{names[site]}秋季每小時平均絕對誤差 <b>{scores[site].toFixed(1)}</b> 人次</p>
    <div className="rankTitle"><b>{hh(hour)}預測人次最多的車站</b><span>人次</span></div>
    {order.slice(0,5).map((i,j)=><button className="row" key={i} onClick={()=>setSite(i)}><span>{names[i]}</span><span className="bar"><span style={{width:(100*pred[time][i]/(pred[time][order[0]]||1))+'%'}}/></span><b>{fmt(pred[time][i])}</b></button>)}
   </aside>
 </div>
 </>}
 <footer>{daily&&'A 至 E 依序累加特徵。已排除大稻埕煙火舉行日，不排除其他活動。'}{!space&&'黃點是選取的車站，預測與實際人次均四捨五入。'}地圖合併板橋兩個起站標籤，路線依出入口中心連線示意。逐時資料按月公布，此處為歷史回測。 <a href={'https://github.com/shu-ming0808/Statistical-Practice-final/tree/main/進階資料採礦期末專題/'+(daily?'results/daily':'extension')}>資料與方法</a></footer>
 </main>
}
createRoot(document.getElementById('root')).render(<App/>)
