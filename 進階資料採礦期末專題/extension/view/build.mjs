import {build} from 'esbuild'
import {readFile,writeFile,mkdir} from 'node:fs/promises'
const out='../../output/stations'
const js=await build({entryPoints:['app.jsx'],bundle:true,write:false,minify:true,
  legalComments:'inline',define:{'process.env.NODE_ENV':'"production"'},target:['es2020']})
const css=await readFile('style.css','utf8')
const content=js.outputFiles[0].text.replaceAll('</script','<\\/script')
const html='<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>臺北捷運｜下一小時人流預測回放</title><style>'+css+'</style></head><body><div id="root"></div><script>'+content+'</script></body></html>'
await mkdir(out,{recursive:true})
await writeFile(out+'/index.html',html)
