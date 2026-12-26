import {chromium} from "playwright-core"
import {readFile} from "node:fs/promises"
import {resolve} from "node:path"
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
try{
const page=await browser.newPage({viewport:{width:1560,height:840}})
await page.setContent('<meta charset="utf-8"><style>@page{margin:0}body{margin:0}svg{display:block}</style><body></body>')
await page.addScriptTag({path:process.env.MERMAID_JS||resolve('node_modules/mermaid/dist/mermaid.min.js')})
await page.evaluate(async code=>{
 mermaid.initialize({startOnLoad:false,theme:'base',fontFamily:'DFKai-SB, Microsoft JhengHei, serif',
 themeVariables:{fontSize:'24px',fontFamily:'DFKai-SB, Microsoft JhengHei, serif',lineColor:'#222222'},
 flowchart:{useMaxWidth:false,htmlLabels:false,padding:12,curve:'linear',rankSpacing:47,nodeSpacing:27,diagramPadding:4}})
 document.body.innerHTML=(await mermaid.render('steps',code)).svg
 await document.fonts.ready
},await readFile('picture/mrt-process.mmd','utf8'))
const {width,height}=await page.locator('svg').boundingBox()
await page.pdf({path:'picture/mrt-process.pdf',width:Math.ceil(width+2)+'px',height:Math.ceil(height+2)+'px',printBackground:true})
}finally{await browser.close()}
