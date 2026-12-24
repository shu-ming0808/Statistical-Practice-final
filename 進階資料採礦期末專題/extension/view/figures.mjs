// Render two 16:9 research figures from the offline site and the station-level MAE table.
import {chromium} from 'playwright-core'
import {readFile,mkdir} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
const out='../../output/stations/figures'
const rows=(await readFile('../../results/xgb/sites.csv','utf8')).trim().split(/\r?\n/).map(s=>s.split(','))
const keys=rows.shift()
const gain=rows.map(r=>({site:r[0],x:Number(r[keys.indexOf('system')])-Number(r[keys.indexOf('system_geo')])})).sort((a,b)=>b.x-a.x)
const pkg=JSON.parse(await readFile('data.json','utf8'))
assert.equal(gain.length,119)
assert.equal(gain.filter(d=>d.x>0).length,pkg.increment[1])
const [delta,improved,lo,hi]=pkg.increment
const {globalI,p}=pkg.diagnostics[10]
const f=n=>Number(n).toFixed(2)
const style=`
*{box-sizing:border-box}
body{margin:0;width:1440px;height:810px;color:#162d30;background:white;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang TC","Microsoft JhengHei",sans-serif;font-variant-numeric:tabular-nums}
main{padding:48px 68px}
small{color:#426366;font-weight:560;font-size:21px}
h1{font-size:46px;line-height:1.25;margin:11px 0 0;letter-spacing:-1.7px}
footer{position:absolute;bottom:34px;left:68px;right:68px;color:#4f6769;font-size:18px;padding-top:17px;border-top:1px solid #d3dfdd}
section{display:grid;grid-template-columns:1.05fr 1fr;gap:54px;margin-top:30px;align-items:center}
article{font-size:23px;line-height:1.62}
figure{margin:0;background:#f3f7f6;border-radius:20px;padding:3px 0 18px}
.network{display:block;margin:0 auto;width:546px;height:495px}
.network text{font-size:17px}
.spectrum,.spectrum div,.metric,.bar{display:flex;align-items:center}
.spectrum{justify-content:center;gap:16px;font-size:18px;color:#41545a}
.spectrum div{gap:2px}
.spectrum i{width:31px;height:13px}
.metric{gap:26px;line-height:1.28}
strong{font-size:64px;letter-spacing:-2px;font-weight:660;color:#006e5a}
.metric span{font-size:21px;line-height:1.48}
.scatter{width:566px;display:block;margin:5px 0}
.scatter text{font-size:13px;fill:#4b6566}
.axis{stroke:#a5b7b9;stroke-width:1.3}
.tick{stroke:#e7eeee}
p{margin:11px 0}
h2{font-size:25px;margin:16px 0}
.gains{padding:24px 26px 28px}
.gains svg{width:100%}
.gains h2{margin:0 0 4px}
.gains p{font-size:20px}
.bar{display:grid;grid-template-columns:172px 1fr 76px;gap:19px;font-size:22px;margin:20px 0}
.bar i{height:18px;background:#afc1c5;border-radius:0 4px 4px 0}
.best i{background:#00755f}
.best{color:#006e5a;font-weight:620}
.bar b{text-align:right}
.comparison p{font-size:22px;margin:26px 0}
.comparison .metric{margin-bottom:36px}
`
const layout=(tag,title,body,foot)=>'<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><style>'+style+'</style><body><main><small>'+tag+'</small><h1>'+title+'</h1><section>'+body+'</section><footer>'+foot+'</footer></main></body></html>'
await mkdir(out,{recursive:true})
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
try{
 const tab=await browser.newPage({viewport:{width:1440,height:810},deviceScaleFactor:2})
 await tab.goto(pathToFileURL(resolve('../../output/stations/index.html')).href+'#spatial')
 await tab.locator('.diagnosis').waitFor()
 const [map,legend,scatter]=await Promise.all(['.network','.spectrum','.scatter'].map(q=>tab.locator(q).evaluate(el=>el.outerHTML)))
 const draw=async (name,html)=>{
  await tab.setContent(html)
  await tab.evaluate(()=>document.fonts.ready)
  assert.ok(await tab.evaluate(()=>document.querySelector('section').getBoundingClientRect().bottom<document.querySelector('footer').getBoundingClientRect().top))
  await tab.screenshot({path:out+'/'+name+'.png'})
  await tab.screenshot({path:'shots/'+name+'.png',scale:'css'})
 }
 await mkdir('shots',{recursive:true})
 await draw('moran',layout('臺北捷運　／　2026 年 10 月　／　119 站','預測誤差在鄰近車站仍有群聚',
 '<figure>'+map+legend+'</figure><article><div class="metric"><strong>'+globalI.toFixed(3)+'</strong><span>全域 Moran’s I<br>校正後 p = '+p.toFixed(3)+'</span></div>'+scatter+
 '<p>每一點代表一站。橫軸是本站的標準化殘差，縱軸是最近 5 站的平均。黑框標出木柵及其鄰站。</p><p><b>全網有群聚，沒有單站通過多重檢定。</b></p></article>',
 '各站以月平均對數殘差標準化。全域檢定置換 999 次，局部檢定置換 99,999 次，分別對 12 與 357 次檢定做 Bonferroni 校正。'))
 const bars=gain.map(({x},i)=>'<rect x="'+(46+i*4.55)+'" y="'+(166-Math.max(0,x*32))+'" width="3.6" height="'+Math.abs(x*32)+'" fill="'+(x>0?'#00755f':'#c05d2c')+'"/>').join('')
 const ticks=[4,2,0,-2,-4].map(n=>'<line x1="44" x2="590" y1="'+(166-n*32)+'" y2="'+(166-n*32)+'" stroke="'+(n?'#d7e4e2':'#718b8a')+'"/><text x="33" y="'+(172-n*32)+'" fill="#426366" text-anchor="end" font-size="18">'+n+'</text>').join('')
 const series=[['local','只看本站'],['system','本站＋全網'],['system_geo','再加地理鄰站']].map(([k,n])=>'<div class="bar '+(k==='system_geo'?'best':'')+'"><span>'+n+'</span><i style="width:'+pkg.scoresByModel[k]/70*100+'%"></i><b>'+f(pkg.scoresByModel[k])+'</b></div>').join('')
 await draw('improvement',layout('臺北捷運　／　2026 年 9 至 11 月　／　205,870 筆逐站預測','加入地理鄰站後，'+improved+' 站改善，'+(119-improved)+' 站誤差增加',
 '<figure class="gains"><h2>每站的平均絕對誤差減少多少人次？</h2><p>一條代表一站，由改善最多排到最少。</p><svg viewBox="0 0 604 326">'+ticks+bars+'</svg><p style="display:flex;justify-content:space-between"><b style="color:#006e5a">'+gain[0].site+'　少錯 '+f(gain[0].x)+'</b><b style="color:#b04b21">'+gain.at(-1).site+'　多錯 '+f(-gain.at(-1).x)+'</b></p></figure>'+
 '<article class="comparison"><div class="metric"><strong>'+f(-delta)+'</strong><span>加入地理鄰站後<br>每站每小時平均少錯的人次</span></div><h2>平均絕對誤差（人次）</h2>'+series+'<p>固定本站與全網資訊，再加入最近 8 站的加權人流。平均改善量的 95% 區間為 <b>'+f(-hi)+' 至 '+f(-lo)+' 人次</b>。</p></article>',
 '同一批車站與時段，採用相同的 XGBoost 設定。先合併板橋兩個起站標籤，依週配對重抽 4,000 次。資料為歷史回測。'))
}finally{await browser.close()}
