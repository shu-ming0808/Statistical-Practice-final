// Optional rebuild of workflow and diagnostic graphics. PDFs ship with main.tex.
import {chromium} from 'playwright-core'
import {readFile} from 'node:fs/promises'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
const opts={executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true}
const browser=await chromium.launch(opts)
try{
 const page=await browser.newPage({viewport:{width:1400,height:960},deviceScaleFactor:2})
 const out=async(name)=>{
  const svg=page.locator('svg').first()
  const {width,height}=await svg.boundingBox()
  await page.addStyleTag({content:'@page{margin:0}body{margin:0}svg{display:block}'})
  await page.pdf({path:'picture/mrt-'+name+'.pdf',width:Math.ceil(width)+1+'px',height:Math.ceil(height)+1+'px',
    printBackground:true,margin:{top:0,bottom:0,left:0,right:0}})
  await svg.screenshot({path:'picture/mrt-'+name+'.png',omitBackground:false})
  console.log(name,width,height)
 }
 await page.setContent('<!doctype html><meta charset="utf-8"><body style="margin:0"></body>')
 await page.addScriptTag({path:process.env.MERMAID_JS||resolve('node_modules/mermaid/dist/mermaid.min.js')})
 await page.evaluate(async(text)=>{
   mermaid.initialize({startOnLoad:false,theme:'base',fontFamily:'DFKai-SB, Microsoft JhengHei, serif',
     themeVariables:{fontSize:'24px',lineColor:'#3333b3',fontFamily:'DFKai-SB, Microsoft JhengHei, serif'},
     flowchart:{htmlLabels:false,curve:'linear',padding:11,rankSpacing:29,nodeSpacing:25,diagramPadding:5,useMaxWidth:false}})
   const {svg}=await mermaid.render('workflow',text)
   document.body.innerHTML=svg
   await document.fonts.ready
 },await readFile('picture/mrt-workflow.mmd','utf8'))
 await out('workflow')
 await page.goto(pathToFileURL(resolve('../output/stations/index.html')).href+'#spatial')
 await page.locator('.diagnosis').waitFor()
 // Reuse the station coordinates, but populate the figures from the daily model.
 const rows=(await readFile('../results/daily/october.csv','utf8')).trim().split(/\r?\n/).slice(1)
 const monthly=(await readFile('../results/daily/moran.csv','utf8')).trim().split(/\r?\n/).slice(1)
 const globalI=Number(monthly.find(row=>row.startsWith('10,')).split(',')[1])
 await page.evaluate(({rows,globalI})=>{
  const data=new Map(rows.map(line=>{const [name,z,lag]=line.split(',');return [name,[+z,+lag]]}))
  const names=Array.from(document.querySelectorAll('.network .point'),p=>p.dataset.region)
  if(names.length!==119 || new Set(names).size!==data.size || !names.every(n=>data.has(n)))throw Error('station mapping')
  const aim=document.querySelector('.network .tag text').textContent.trim()
  const ordered=names.map(n=>data.get(n))
  if(Math.abs(ordered.reduce((s,[z,lag])=>s+z*lag,0)/119-globalI)>.00001)throw Error('Moran slope')
  const palette=['#174e91','#629bd0','#bed4e8','#f1cba9','#d98443','#aa441e']
  const color=z=>palette[z < -1.25?0:z < -.5?1:z<0?2:z<.5?3:z<1.25?4:5]
  const map=document.querySelectorAll('.network circle:not(.point)')
  const scatter=document.querySelectorAll('.scatter circle:not(.point)')
  if(map.length!==121 || scatter.length!==120)throw Error('marker count')
  const [z]=data.get(aim)
  map[120].setAttribute('fill',color(z))
  document.querySelector('.network .tag text:last-child').textContent='z = '+z.toFixed(2).replace('-','−')
  ordered.concat([data.get(aim)]).forEach(([x,y],i)=>{
   if(i<119)map[i].setAttribute('fill',color(x))
   scatter[i].setAttribute('cx',208+45*x)
   scatter[i].setAttribute('cy',102-43*y)
   scatter[i].setAttribute('fill',color(x))
  })
  const line=document.querySelector('.scatter line[stroke]')
  line.setAttribute('y1',102+43*3.6*globalI)
  line.setAttribute('y2',102-43*3.6*globalI)
 },{rows,globalI})
 const plots=await page.evaluate(()=>['.network','.scatter'].map(q=>{
  const svg=document.querySelector(q).cloneNode(true)
  svg.querySelectorAll('.point').forEach(p=>p.remove())
  svg.querySelectorAll('text').forEach(t=>{t.style.fontFamily="DFKai-SB, Microsoft JhengHei, serif"})
  svg.querySelectorAll('.tag text').forEach(t=>{t.style.fontSize='21px';if(t.getAttribute('y')==='16')t.setAttribute('y','20')})
  svg.querySelectorAll('text[paint-order]').forEach(t=>{t.style.fontSize='17px';t.setAttribute('stroke','#fff')})
  svg.setAttribute('width',q==='.network'?600:630)
  svg.setAttribute('height',q==='.network'?546:336)
  return svg.outerHTML
 }))
 for(const [i,tag] of plots.entries()){
  await page.setContent('<!doctype html><meta charset="utf-8"><style>body{margin:0}svg{display:block}.axis{stroke:#96a7b0;stroke-width:1.15}.tick{stroke:#dce3e6}.scatter text{font-size:13px;fill:#213437}</style><body>'+tag+'</body>')
  await out(i===0?'map':'scatter')
 }
}finally{await browser.close()}
