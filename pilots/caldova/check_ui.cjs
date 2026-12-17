const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const {join} = require('node:path');

(async () => {
  const browser=await chromium.launch({executablePath:process.env.CHROME});
  try {
    for(const width of [1360,390]) {
      const page=await browser.newPage({viewport:{width,height:890},offline:true});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push(r.url())});
      page.setDefaultTimeout(4000);
      await page.goto(pathToFileURL(join(__dirname,'Renewal-Risk.html')).href);
      const button=name=>page.getByRole('button',{name});
      await page.locator('#amount').waitFor();
      assert.deepEqual(errors,[]);
      assert.equal(await page.locator('#amount').textContent(),'$156,000');
      assert.equal(await page.locator('.row').count(),2);
      assert.equal(await page.locator('#detail h2').textContent(),'Pravora Financial');
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      if(process.env.PREVIEW)await page.screenshot({path:join(process.env.PREVIEW,width+'.png'),fullPage:true});
      await button(/Beacon Systems/).click();
      await button(/Inspect source/).click();
      assert.equal(await page.locator('tbody tr').count(),7);
      assert.match(await page.locator('dialog').innerText(),/demo-contract-acct-26/);
      assert.equal(await page.locator('tbody tr').last().locator('td').nth(1).textContent(),'44');
      await page.keyboard.press('Escape');
      await button(/All renewals/).click();
      assert.equal(await page.locator('.row').count(),10);
      await button(/How it works/).click();
      await button(/Close/).click();
      for (const [q, count] of [['Q2 2027',5],['Q4 2026',10],['Q1 2027',10]]) {
        await page.locator('select').selectOption(q);
        await button(/All renewals/).click();
        assert.equal(await page.locator('.row').count(),count);
        for (const row of await page.locator('.row').all()) {
          await row.click();
          const name=await row.locator('b').first().textContent();
          assert.equal(await page.locator('#detail h2').textContent(),name);
          await button(/Inspect source/).click();
          assert((await page.locator('dialog').innerText()).includes(name));
          assert.equal(await page.locator('tbody tr').count(),7);
          assert(await page.locator('dialog').evaluate(d=>d.scrollWidth<=d.clientWidth));
          await button('Close').click();
        }
      }
      await button(/my EMEA/).click();
      assert.match(await page.locator('dialog').innerText(),/No personal total/);
      assert.doesNotMatch(await page.locator('dialog').innerText(),/\$/);
      await button(/Return to/).click();
      assert.deepEqual(errors,[]);
      await page.close();
      console.log(width,'passed');
    }
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
