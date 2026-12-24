import {chromium} from 'playwright-core'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import {mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
const url=process.argv[2]||pathToFileURL(resolve('../../output/stations/daily/index.html')).href
const b=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
await mkdir('shots',{recursive:true})
try{
 for(const width of [1360,820,390]){
  const p=await b.newPage({viewport:{width,height:926}})
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message))
  await p.goto(url)
  await p.locator('aside').waitFor({timeout:8000})
  assert.equal(await p.locator('[data-station]').count(),119)
  assert.equal(await p.locator('.values strong').first().innerText(),'10,241')
  assert.equal(await p.locator('.values strong').nth(1).innerText(),'10,272')
  await p.screenshot({path:'shots/daily'+width+'.png',fullPage:true})
  for(const [v,x] of [['local','10,068'],['system','10,137'],['spatial','10,241'],['pairs','10,202'],['ordered','10,235']]){
   await p.getByLabel('模型輸入').selectOption(v)
   assert.equal(await p.locator('.values strong').first().innerText(),x)
   assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  }
  await p.getByLabel('選擇車站').selectOption({label:'廣慈/奉天宮'})
  await p.getByLabel('日期').selectOption({label:'2026-10-31'})
  await p.getByLabel('預測時段').selectOption({label:'02 時'})
  await p.getByLabel('下一筆').click()
  assert.match(await p.locator('.values').innerText(),/06 時/)
  await p.getByRole('button',{name:'預測誤差'}).click()
  await p.locator('[data-station="淡水"]').click()
  assert.match(await p.locator('.note').innerText(),/淡水/)
  assert.deepEqual(errors,[])
  console.log(width,'passed')
  await p.close()
 }
}finally{await b.close()}
