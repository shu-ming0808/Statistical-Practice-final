import {chromium} from 'playwright-core'
import {mkdir} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import assert from 'node:assert/strict'
const url=process.argv[2]||pathToFileURL(resolve('../../output/stations/index.html')).href
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true})
const errors=[]
await mkdir('shots',{recursive:true})
try{
for(const [width,height] of [[1360,920],[820,990],[390,844]]){
 const p=await browser.newPage({viewport:{width,height}})
 p.on('pageerror',e=>errors.push(String(e)))
 await p.goto(url)
 await p.locator('aside').waitFor({timeout:9000})
 assert.equal(await p.locator('[data-station]').count(),119)
 assert.equal(await p.locator('.values strong').first().innerText(),'2,335')
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert.deepEqual(await p.locator('.network').evaluate(svg=>{
  const box=svg.getBoundingClientRect()
  return [...svg.querySelectorAll('text')].filter(t=>{
   const r=t.getBoundingClientRect()
   return r.left<box.left||r.right>box.right||r.top<box.top||r.bottom>box.bottom
  }).map(t=>t.textContent)
 }),[])
 await p.screenshot({path:'shots/'+width+'.png',fullPage:true})
 await p.getByLabel('日期').selectOption({label:'2026-10-31'})
 assert.equal(await p.locator('.toolbar select').last().locator('option').count(),20)
 await p.getByLabel('預測時段').selectOption({label:'02 時'})
 await p.getByLabel('下一筆').click()
 assert.match(await p.locator('.values').innerText(),/06 時/)
 await p.getByRole('button',{name:'預測誤差'}).click()
 await p.locator('[data-station="淡水"]').click()
 assert.match(await p.locator('.note').innerText(),/淡水/)
 await p.getByLabel('切換站點縮放').click()
 await p.getByLabel('選擇車站').selectOption({label:'廣慈/奉天宮'})
 assert.match(await p.locator('.note').innerText(),/廣慈/)
 await p.getByRole('button',{name:'實際人次'}).click()
 await p.locator('.row').first().click()
 assert.equal(await p.locator('aside select option:checked').innerText(),await p.locator('.row').first().locator('span').first().innerText())
 await p.getByRole('link',{name:'空間統計'}).click()
 await p.locator('.diagnosis').waitFor()
 assert.equal(await p.locator('[data-region]').count(),119)
 assert.equal(await p.locator('.global strong').innerText(),'0.472')
 assert.equal(await p.locator('.nearby button').count(),5)
 assert.equal(await p.locator('.scatter circle.point').count(),119)
 assert.equal(await p.locator('.scoreLine.system_geo b').first().innerText(),'59.19')
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 assert.deepEqual(await p.locator('.network').evaluate(svg=>{
  const box=svg.getBoundingClientRect()
  return [...svg.querySelectorAll('text')].filter(t=>{
   const r=t.getBoundingClientRect()
   return r.left<box.left||r.right>box.right||r.top<box.top||r.bottom>box.bottom
  }).map(t=>t.textContent)
 }),[])
 await p.mouse.move(2,2)
 await p.screenshot({path:'shots/space'+width+'.png',fullPage:true})
 await p.getByRole('button',{name:'9 月',exact:true}).click()
 assert.equal(await p.locator('.global strong').innerText(),'0.238')
 await p.getByRole('button',{name:'11 月',exact:true}).click()
 assert.equal(await p.locator('.global strong').innerText(),'0.226')
 await p.locator('[data-region="淡水"]').click()
 await p.mouse.move(2,2)
 assert.equal(await p.locator('aside select option:checked').innerText(),'淡水')
 await p.getByLabel('空間地圖縮放').click()
 await p.getByLabel('檢視車站').selectOption({label:'廣慈/奉天宮'})
 const name=await p.locator('.nearby button').first().innerText()
 await p.locator('.nearby button').first().click()
 assert.equal(await p.locator('aside select option:checked').innerText(),name)
 await p.locator('summary').click()
 assert.ok(await p.locator('details p').first().isVisible())
 await p.getByRole('link',{name:'逐時預測'}).click()
 await p.locator('.values').waitFor()
 await p.close()
 console.log(width,'OK')
}
assert.deepEqual(errors,[])
}finally{await browser.close()}
