const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const {join}=require('node:path');
const assert=require('node:assert/strict');
const capture=require('./results.json');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try {
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:900},offline:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
   page.setDefaultTimeout(3000);
   await page.goto(pathToFileURL(join(__dirname,'..','Foundry-Pilot.html')).href);
   const fits=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('dialog[open]')].every(d=>d.scrollWidth<=d.clientWidth)));
   await fits();
   if(process.env.PREVIEW)await page.screenshot({path:join(process.env.PREVIEW,'agent'+width+'.png'),fullPage:true});
   for(const [i,t] of capture.turns.entries()){
    await page.locator('#turns button').nth(i).click();
    await fits();
    assert.equal(await page.locator('#answer').textContent(),t.answer.split(' [')[0]);
    assert.deepEqual(await page.locator('#refs code').allTextContents(),t.refs);
    assert.equal(await page.locator('.step').count(),t.decision==='denied'?3:5);
    if(t.decision==='denied')assert((await page.locator('#path').innerText()).includes('0 source calls'));
   }
   await page.click('#verify');
   await fits();
   assert((await page.locator('dialog').innerText()).includes('20,148'));
   await page.click('#close');
   assert.deepEqual(errors,[]);
   await page.close();
   console.log(width,'passed');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
