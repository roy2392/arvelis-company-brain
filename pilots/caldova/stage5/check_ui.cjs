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
   await page.goto(pathToFileURL(join(__dirname,'..','Sales-Review.html')).href);
   const fits=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('dialog[open]')].every(d=>d.scrollWidth<=d.clientWidth)));
   await fits();
   if(process.env.PREVIEW)await page.screenshot({path:join(process.env.PREVIEW,'sales'+width+'.png'),fullPage:true});
   for(const [i,region] of capture.review.regions.entries()){
    await page.locator('.region').nth(i).click();
    await fits();
    assert.equal(await page.locator('dialog small').count(),region.records.length);
    await page.keyboard.press('Escape');
   }
   for(const [i,d] of capture.review.deals.entries()){
    await page.locator('.deal').nth(i).click();
    await fits();
    const text=await page.locator('#evidence').innerText();
    assert(text.includes(d.account));
    assert(text.toLowerCase().includes(d.evidence.state));
    for(const c of d.evidence.citations)assert(text.includes(c.id)&&text.includes(c.label)&&text.includes(c.claim));
   }
   for(const p of ['A','B']){
    await page.selectOption('#user',p);
    await page.click('#checks');
    await fits();
    assert((await page.locator('dialog').innerText()).includes(p==='A'?'$114,000':'$42,000'));
    await page.click('#close');
   }
   const denied=await page.locator('body').innerText();
   assert(denied.includes('Regional review denied') && !denied.includes('11,322,000'));
   for(const d of capture.review.deals)assert(!denied.includes(d.account));
   await page.selectOption('#user','A');
   assert.equal(await page.locator('.deal').count(),3);
   assert.deepEqual(errors,[]);
   await page.close();
   console.log(width,'passed');
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
