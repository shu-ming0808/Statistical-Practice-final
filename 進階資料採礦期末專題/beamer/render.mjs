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
