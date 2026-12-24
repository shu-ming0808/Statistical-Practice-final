import {build} from 'esbuild'
import {readFile,writeFile,mkdir} from 'node:fs/promises'
const daily=process.argv.includes('--daily')
const out='../../output/stations'+(daily?'/daily':'')
const plugins=daily?[{name:'daily',setup(b){
 b.onLoad({filter:/[\\/]data\.json$/},async()=>({loader:'json',contents:await readFile('daily.json','utf8')}))
}}]:[]
const js=await build({plugins,entryPoints:['app.jsx'],bundle:true,write:false,minify:true,
  legalComments:'inline',define:{'process.env.NODE_ENV':'"production"'},target:['es2020']})
const css=(await Promise.all(['style.css','research.css'].map(name=>readFile(name,'utf8')))).join('\n')
const content=js.outputFiles[0].text.replaceAll('</script','<\\/script')
const html='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+(daily?'北捷日常進站人次預測':'臺北捷運｜人流預測與空間統計')+'</title><style>'+css+'</style></head><body><div id="root"></div><script>'+content+'</script></body></html>'
await mkdir(out,{recursive:true})
await writeFile(out+'/index.html',html)
