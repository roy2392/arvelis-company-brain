const {chromium}=require('playwright');
const {pathToFileURL}=require('node:url');
const {join}=require('node:path');
const assert=require('node:assert/strict');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME});
  try {
    for (const width of [1360,390]){
      const page=await browser.newPage({viewport:{width,height:900},offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
      page.setDefaultTimeout(3000);
      await page.goto(pathToFileURL(join(__dirname,'..','Portfolio-Comparison.html')).href);
      assert.deepEqual(await page.locator('.hero').allTextContents(),['$114,000','$42,000']);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      if (process.env.PREVIEW) await page.screenshot({path:join(process.env.PREVIEW,'compare'+width+'.png'),fullPage:true});
      for(const p of await page.locator('.profile').all()){
        for(const row of await p.locator('.row').all()){
          const name=await row.locator('span').first().textContent();
          await row.click();
          assert.equal(await p.locator('.graph h3').textContent(),name);
          await p.getByRole('button',{name:/Source records/}).click();
          assert.equal(await page.locator('dialog tbody tr').count(),90);
          assert.equal(await page.locator('dialog tbody tr').filter({hasText:'Generated'}).count(),83);
          assert.equal(await page.locator('dialog h2').textContent(),name);
          await page.keyboard.press('Escape');
        }
      }
      for (const id of ['trace','control']){
        await page.locator('#'+id).click();
        if(id==='trace'){
          assert.match(await page.locator('dialog').innerText(),/NuveiBrainPilotOntology/);
          await page.locator('summary').click();
          const bindings=require('./evidence/bindings.json');
          assert((await page.locator('dialog').innerText()).includes(bindings.sha256));
        }
        assert(await page.locator('dialog').evaluate(d=>d.scrollWidth<=d.clientWidth));
        await page.locator('#close').click();
      }
      assert.deepEqual(errors,[]);
      await page.close();
      console.log(width,'passed');
    }
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
