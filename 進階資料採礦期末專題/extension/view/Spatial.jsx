import React,{useState} from 'react'
import data from './data.json'

const {diagnostics,scoresByModel,increment}=data
const names=data.stops.map(r=>r[0])
const f=(x,n=2)=>x.toFixed(n).replace('-','−')
const palette=['#174e91','#629bd0','#bed4e8','#f1cba9','#d98443','#aa441e']
const ink=z=>palette[z < -1.25?0:z < -.5?1:z<0?2:z<.5?3:z<1.25?4:5]

function MoranPlot({d,aim,select,hover}){
 const X=v=>208+v*45,Y=v=>102-v*43
 const [z,lag]=d.points[aim]
 return <svg className="scatter" viewBox="0 0 420 224" role="group" aria-label="Moran 散布圖，每一點為一站，直線斜率為全域 Moran’s I" onMouseLeave={()=>hover(null)}>
  <text x="12" y="13">鄰站平均 Wz</text>
  <text x="399" y="217" textAnchor="end">本站 z</text>
  {[-1,0,1].map(y=><g key={y}><line x1="29" x2="388" y1={Y(y)} y2={Y(y)} className={y===0?'axis':'tick'}/><text x="19" y={Y(y)+4} textAnchor="end">{y}</text></g>)}
  {[-3,-2,-1,0,1,2,3].map(x=><g key={x}><line x1={X(x)} x2={X(x)} y1="23" y2="180" className={x===0?'axis':'tick'}/><text x={X(x)} y="198" textAnchor="middle">{x}</text></g>)}
  <line x1={X(-3.6)} x2={X(3.6)} y1={Y(-3.6*d.globalI)} y2={Y(3.6*d.globalI)} stroke="#284339" strokeWidth="1.8"/>
  {d.points.map(([x,y],i)=><circle key={i} r={4} fill={ink(x)} stroke="#fff" strokeWidth=".65" cx={X(x)} cy={Y(y)}/>)}
  <circle cx={X(z)} cy={Y(lag)} r="7.3" fill={ink(z)} stroke="#172a25" strokeWidth="2.3"/>
  {d.points.map(([x,y],i)=><circle key={i} className="point" r={6} fill="transparent" cx={X(x)} cy={Y(y)} onMouseEnter={()=>hover(i)} onClick={()=>select(i)}><title>{names[i]}　{f(x)} / {f(y)}</title></circle>)}
 </svg>
}

function ModelRows({items}){
 return <div className="scoreTable">
 {items.map(([model,label])=><div key={model} className={'scoreLine '+model}>
  <span>{label}</span><div><i style={{width:scoresByModel[model]/75*100+'%'}}/></div><b>{f(scoresByModel[model])}</b>
 </div>)}
 </div>
}
function Findings(){
 const [delta,better,low,high]=increment
 return <section className="findings">
  <h2>加上鄰站資訊，預測準多少？</h2>
  <p>2026 年 9 至 11 月，119 站共 205,870 筆。橫條是平均絕對誤差，越短越準，單位為人次。</p>
  <div className="twins">
   <article><h3>用周邊人流預測</h3>
   <ModelRows items={[[ 'local','只看本站'],['system','本站＋全網'],['system_geo','再加地理鄰站']]}/>
   <p>在已有全網資訊的情況下，再加入最近 8 站的人流，{better} 站改善，平均每站每小時少錯 <b>{f(-delta)} 人次</b>。以週為單位重抽，改善量的 95% 區間為 {f(-high)} 至 {f(-low)} 人次。</p></article>
   <article><h3>再用前一小時的誤差修正</h3>
   <ModelRows items={[[ 'system_geo','原模型'],['temporal','本站與全網修正'],['spatial_lag','修正時再加鄰站']]}/>
   <p>在修正式加入最近 5 站的誤差，比只用本站與全網修正少錯 <b>{f(scoresByModel.temporal-scoresByModel.spatial_lag)} 人次</b>。兩種修正都比原模型差，因此逐時地圖保留原預測。</p></article>
  </div>
 </section>
}
export default function Spatial({coords,labels}){
 const [month,setMonth]=useState(10),[site,setSite]=useState(names.indexOf('木柵'))
 const [temp,hover]=useState(null),[zoom,setZoom]=useState(false)
 const d=diagnostics[month],aim=temp??site, [z,lag,p,local,raw,near]=d.points[aim]
 const select=i=>{hover(null);setSite(i)}
 const [x,y]=coords[aim],[u,v]=coords[site]
 const cx=zoom?Math.min(450,Math.max(150,u)):300,cy=zoom?Math.min(410,Math.max(137,v)):273
 const k=zoom?2:1
 const sign=(z>0)===(lag>0)?z>0?'本站與鄰站殘差都高於全網平均':'本站與鄰站殘差都低於全網平均':'本站與鄰站殘差分居全網平均兩側'
 return <section className="diagnosis">
  <div className="topic">
    <h2>鄰近車站的預測誤差會一起偏高或偏低嗎？</h2>
    <div className="monthPick" aria-label="檢定月份">{[9,10,11].map(m=><button key={m} aria-pressed={month===m} onClick={()=>setMonth(m)}>{m} 月</button>)}</div>
  </div>
  <div className="grid">
   <section className="map">
   <div className="mapTop"><b>{month} 月各站的標準化殘差</b><button className="zoom" onClick={()=>setZoom(!zoom)} aria-label="空間地圖縮放">{zoom?'全圖':'放大選站'}</button></div>
   <svg className="network" viewBox={[cx-300/k,cy-273/k,600/k,546/k].join(' ')} role="group" aria-label="各站相對全網平均的殘差和所選車站的五個最近鄰站" onMouseLeave={()=>hover(null)}>
   {data.links.map(([l,a,b])=><line key={l+a+'-'+b} x1={coords[a][0]} y1={coords[a][1]} x2={coords[b][0]} y2={coords[b][1]} stroke="#bccbc8" strokeWidth={2.4/k}/>)}
   {near.map(i=><line key={i} x1={x} y1={y} x2={coords[i][0]} y2={coords[i][1]} stroke="#233837" strokeWidth={1.9/k}/>)}
   {Object.entries(labels).map(([name,[a,b]])=>{
      const id=names.indexOf(name),[ax,ay]=coords[id]
      return Math.hypot(ax-x,ay-y)>53/k?<text key={name} x={ax+a/k} y={ay+b/k} fontSize={13.5/k} textAnchor={name==='南港展覽館'?'middle':a<0?'end':'start'} dominantBaseline="central" fill="#52625f" stroke="#f5f7f7" strokeWidth={4/k} paintOrder="stroke">{name}</text>:null
   })}
   {coords.map(([a,b],i)=><circle key={i} cx={a} cy={b} r={(near.includes(i)?6.8:5.9)/k} fill={ink(d.points[i][0])} stroke={near.includes(i)?'#233837':'white'} strokeWidth={(near.includes(i)?1.9:1.3)/k}/>)}
   <circle cx={x} cy={y} r={10/k} fill="#fff" stroke="#172a25" strokeWidth={2/k}/><circle cx={x} cy={y} r={6/k} fill={ink(z)}/>
   <g className="tag" transform={'translate('+(cx+155/k)+','+(cy-201/k)+') scale('+(1/k)+')'}>
    <rect x="-96" y="-27" width="192" height="54" rx="10" fill="#fff" stroke="#dbe4e3"/>
    <text fontWeight="600" fontSize="17" textAnchor="middle" y="-4">{names[aim]}</text>
    <text fill="#475d61" fontSize="14" textAnchor="middle" y="16">z = {f(z)}</text>
   </g>
   {coords.map(([a,b],i)=><circle key={i} className="point" data-region={names[i]} cx={a} cy={b} r={7/k} fill="transparent" onMouseEnter={()=>hover(i)} onMouseLeave={()=>hover(null)} onClick={()=>select(i)}/>)}
   </svg>
   <div className="spectrum"><span>相對高估</span><div>{palette.map(c=><i key={c} style={{background:c}}/>)}</div><span>相對低估</span></div>
   <p className="legendNote">以全網平均為準，黑框為本站和最近 5 站。</p>
   </section>
   <aside>
    <div className="globalLabel">全域 Moran’s I <span>校正後 p = {d.p.toFixed(3)}</span></div>
    <div className="global"><strong>{d.globalI.toFixed(3)}</strong><span>全網有空間群聚</span></div>
    <p className="desc">只看本站時為 {d.baselineI.toFixed(3)}。加入全網與地理鄰站後，附近車站的殘差仍傾向相似。圖中每點代表一站，直線斜率就是 Moran’s I。</p>
    <MoranPlot d={d} aim={aim} select={select} hover={hover}/>
    <div className="site"><select aria-label="檢視車站" value={aim} onChange={e=>select(+e.target.value)}>{names.map((n,i)=><option key={n} value={i}>{n}</option>)}</select>
     <span className="localStatus">{p<=.05?'局部達顯著':'局部未達顯著'}</span></div>
    <div className="statline"><span>本站 z <b>{f(z)}</b></span><span>鄰站 Wz <b>{f(lag)}</b></span><span>局部 I <b>{f(local)}</b></span></div>
    <p className="desc">{sign}。局部檢定的 p 值為 {raw.toFixed(5)}，校正後為 {p.toFixed(3)}。本月有 {d.significant} 站通過校正。</p>
    <div className="nearby">最近 5 站　{near.map(i=><button key={i} onClick={()=>select(i)}>{names[i]}</button>)}</div>
   </aside>
  </div>
  <details><summary>怎麼讀這張圖？</summary>
  <p>逐時殘差為 log(1＋實際) 減去 log(1＋預測)。各站先算當月平均，再減去全網站點平均並除以站間標準差得到 z。橘色代表相對低估，藍色代表相對高估。這是相對位置，不能用來判斷每小時預測的正負。色階界線為 −1.25、−0.5、0、0.5、1.25。</p>
  <p>Wz 是最近 5 站的 z 平均。各站的局部 I 等於 z × Wz，取 119 站平均即為全域 I。全域檢定打亂站點 999 次，校正 4 個模型 × 3 個月。局部檢定固定本站，隨機重抽鄰站 99,999 次，校正 119 站 × 3 個月。兩者都採雙尾檢定與 Bonferroni 校正，顯著水準為 0.05。</p>
  <p>全域檢定看整體空間分布，局部檢定才檢查特定車站。全網有群聚，仍可能沒有單站通過嚴格校正。地理鄰近無法單獨證明旅客移動的方向。</p>
  </details>
  <Findings/>
 </section>
}
