const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const {join}=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME});
 try{
 for(const width of [1360,390]){
  const page=await browser.newPage({viewport:{width,height:940},offline:true});
  page.setDefaultTimeout(3000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
  await page.goto(pathToFileURL(join(__dirname,'..','Stage-7-Acceptance.html')).href);
  const fits=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('dialog[open]')].every(d=>d.scrollWidth<=d.clientWidth)));
  const snapshot=async n=>{await fits();if(process.env.PREVIEW)await page.screenshot({path:join(process.env.PREVIEW,'ac'+n+'-'+width+'.png'),fullPage:true})};
  const content=()=>page.locator('#page').innerText();
  for(let i=0;i<3;i++){
   await page.locator('#tabs button').nth(i).click();
   await snapshot(i);
   await page.click('#output');await fits();
   assert.match(await page.locator('dialog').innerText(),[/114,000/,/Ainsley Financial/,/Margin requires Finance/][i]);
   await page.click('#close');
   if(i===0){
    assert.match(await content(),/42,000/);
    for(const summary of await page.locator('summary').all())await summary.click();
    assert.match(await content(),/ArrUsd/);await fits()
   }
   if(i===1){
    const rows=await page.locator('table').innerText();
    assert.match(await content(),/mail-17/);
    await page.locator('#page summary').last().click();await fits();
    await page.click('#revoke');assert(await page.locator('#output').isHidden());assert.doesNotMatch(await content(),/mail-17|Procurement moved/);
    assert.equal(rows,await page.locator('table').innerText());
    await page.click('#revoke');assert.match(await content(),/mail-17/);
   }
   if(i===2){
    assert.equal(await page.locator('tbody tr').count(),4);
    await page.locator('#page button').click();
    await snapshot(3);
    assert.match(await content(),/3 cases across 2 accounts/);
    assert.doesNotMatch(await content(),/Beacon Systems|case-03/);
    for(const a of await page.locator('tbody a').all()){
     await a.click();
     assert(await page.locator(await a.getAttribute('href')).evaluate(d=>d.open));
     await fits();
    }
    await page.locator('#page button').click();
   }
  }
  await page.click('#proof');await fits();
  assert.match(await page.locator('dialog').innerText(),/27,114/);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log(width,'passed');
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
