// Disposable PrePR server only. No real runner attached.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict');
const url=process.env.PREPR_TEST_URL || 'http://127.0.0.1:18745';
(async()=>{
  const id='phone-'+Date.now();
  const file={path:'demo.txt',oldPath:'demo.txt',status:'M',old:'before\n',new:'after\n',added:1,removed:1};
  const fixture={id,title:'Android review with a long title and small screen',checks:'Tests passed',repos:[
    {name:'app',source:'/demo',branch:'main',base:'a'.repeat(40),head:'b'.repeat(40),files:[file]}]};
  const publish=async()=>{
    const r=await fetch(url+'/api/reviews',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(fixture)});
    assert.equal(r.status,200);return (await r.json()).snapshot;
  };
  const snapshot=await publish(), link=url+'/?review='+id;
  const browser=await chromium.launch({headless:true});
  try {
    const page=await browser.newPage({isMobile:true,hasTouch:true,viewport:{width:360,height:800}});
    page.setDefaultTimeout(6000);
    const errors=[], writes=[];
    page.on('pageerror',err=>errors.push(err.message));
    page.on('request',req=>{if(req.method()!=='GET')writes.push(req.url())});
    await page.addInitScript(()=>{
      Object.defineProperty(window,'localStorage',{get(){throw Error('Storage denied')}});
      Object.defineProperty(navigator,'clipboard',{value:undefined});
    });
    const button=name=>page.getByRole('button',{name,exact:true});
    async function checkWidth(name) {
      for(const width of [320,360,390,430]){
        await page.setViewportSize({width,height:760});
        const box=await button(name).boundingBox();
        assert.ok(box && box.x>=0 && box.x+box.width<=width, name+' off screen at '+width);
        assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth &&
          document.querySelector('#app').scrollWidth<=innerWidth),'overflow at '+width);
      }
    }
    const grant=await fetch(url+'/api/phone',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action:'open',review:id,snapshot})});
    const {token}=await grant.json();
    const previewLink=link+'&phone='+token+'&snapshot='+snapshot;
    let reads=0;
    await page.route('**/api/reviews/'+id+'?snapshot='+snapshot+'&phone=*', route=>
      ++reads===1 ? route.abort() : route.continue());
    await page.goto(previewLink);
    await page.locator('.diff.unified').waitFor();
    assert.equal(reads,2);
    // A wrap-content WebView may measure the page with just the header visible.
    await page.setViewportSize({width:390,height:100});
    assert.ok(await page.evaluate(()=>document.querySelector('#app').clientHeight>300 &&
      document.scrollingElement.scrollHeight>300),'diff must contribute to document height');
    await checkWidth('Ship via chat');
    await page.locator('.checks summary').tap();
    await page.locator('.checks pre').waitFor();
    await page.locator('.checks summary').tap();
    assert.equal(await button('Close').isVisible(),false);
    await page.locator('.viewed-toggle').tap();
    await button('Ship via chat').tap();
    const message=page.getByRole('textbox',{name:'Approval message'});
    assert.equal(await message.inputValue(),`Ship PrePR ${id} snapshot ${snapshot}`);
    await button('Copy message').tap();
    await button('Select and copy').waitFor();
    await button('Cancel').tap();
    assert.deepEqual(writes,[]);
    assert.equal((await (await fetch(url+'/api/reviews/'+id)).json()).decision,null);
    file.new='newer\n';const latest=await publish();
    assert.equal(new URL(page.url()).searchParams.get('snapshot'),String(snapshot));
    assert.ok(await page.locator('#review-tools select').isDisabled());
    assert.ok(await page.locator('.all-reviews').isHidden());
    await button('Refresh').tap();
    await page.getByText('Comments refreshed').waitFor();
    assert.equal(await page.getByText('newer',{exact:true}).count(),0);
    await fetch(url+'/api/phone',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"action":"off"}'});
    await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
    await page.getByText(/Phone preview ended/).waitFor();
    assert.equal(await page.locator('.code-line').count(),0);
    await page.goto(previewLink);
    await page.getByText(/Phone preview ended/).waitFor();
    assert.deepEqual(writes,[]);
    await page.goto(link);
    await button('Start watching').waitFor();
    await checkWidth('Ship it');
    await button('Comment on after line 1').tap();
    await page.getByRole('textbox',{name:'Comment on after line 1'}).fill('Why?');
    await button('Post comment').tap();
    await page.getByText('Why?',{exact:true}).waitFor();
    // Server received the request. Phone lost the response.
    await page.route('**/decision',async route=>{await route.fetch();await route.abort()});
    await button('Ship it').tap();
    await page.locator('#submission[data-status=requested]').waitFor();
    const decision=(await (await fetch(url+'/api/reviews/'+id)).json()).decision;
    assert.equal(decision.snapshot_id,latest);assert.equal(decision.status,'requested');
    assert.equal(writes.filter(path=>path.endsWith('/decision')).length,1);
    assert.deepEqual(errors,[]);
    console.log('Android preview and direct submission passed');
  } finally { await browser.close(); }
})();
