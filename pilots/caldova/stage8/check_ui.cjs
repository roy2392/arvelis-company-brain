const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const {join}=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try{
  for(const width of [1360,390]){
   const page=await browser.newPage({viewport:{width,height:940},offline:true});
   const errors=[];
   page.on('pageerror',e=>errors.push(e.message));
   page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
   page.setDefaultTimeout(3000);
   await page.goto(pathToFileURL(join(__dirname,'..','Release-Review.html')).href);
   if(process.env.PREVIEW)await page.screenshot({path:join(process.env.PREVIEW,'review'+width+'.png'),fullPage:true});
   for(const [i,v] of ['Recorded','Review required','Blocked','Digest matched'].entries()){
    await page.locator('#tabs button').nth(i).click();
    assert.equal(await page.locator('#verdict').textContent(),v);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   }
   for(const s of await page.locator('summary').all())await s.click();
   assert.match(await page.locator('#live').innerText(),/GraphNotQueryable/);
   assert.equal(await page.locator('#drills .line').count(),6);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errors,[]);
   await page.close();console.log(width,'passed')
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
