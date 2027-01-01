const {chromium, request} = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const baseURL = 'http://127.0.0.1:18003/api/v1/';
const site = 'http://127.0.0.1:18503/';
const topics = [
  ['Cursor pagination and filtering', '06-PAGINATION-FILTERING.md', [
    ['Why use cursor pagination for a changing collection?', 'Cursor pagination avoids offset drift when records are inserted or deleted.'],
    ['What does the limit parameter control?', 'The limit sets the maximum number of items returned per page.'],
    ['What does a pagination cursor store?', 'A cursor stores the sort value, a tiebreaker identifier and the direction.']
  ]],
  ['Tenant isolation in PostgreSQL', '06-RLS-DESIGN.md', [
    ['What does row-level security protect?', 'Row-level security prevents one tenant from reading another tenant’s rows.'],
    ['Why set the user context with SET LOCAL?', 'The user context resets at the end of the transaction.']
  ]]
];
const identity = {email:'reader.'+crypto.randomBytes(4).toString('hex')+'@example.com',password:crypto.randomBytes(20).toString('hex')+'Ab1!'};
let api, browser;
async function call(method,url,opts={}) {
  const r = await api.fetch(url,{method,...opts});
  console.log(method,url,r.status());
  if(!r.ok()) throw Error((await r.text()).slice(0,300));
  return r.json();
}
async function setup(){
  api=await request.newContext({baseURL});
  const auth=await call('POST','auth/signup',{data:{...identity,full_name:'LearnFlow Reader'}});
  await api.dispose();
  api=await request.newContext({baseURL,extraHTTPHeaders:{Authorization:'Bearer '+auth.access_token}});
  const me=await call('GET','auth/me');
  assert.equal(me.email,identity.email);
  console.log('Learner',me.id);
  const date=new Date().toISOString().slice(0,10);
  const plan=await call('POST','plans',{data:{name:'Database study',start_date:date+'T00:00:00Z',weekly_availability:{slots:{}}}});
  let last;
  const pending=[];
  for(const [title,name,cards] of topics){
    const source=await call('POST','sources',{multipart:{title,source_type:'markdown',file:{name,mimeType:'text/markdown',buffer:fs.readFileSync('docs/spec/'+name)}}});
    console.log('Imported',title,source.id,source.status);
    cards.forEach(([front_md,back_md],order)=>pending.push({source_id:source.id,front_md,back_md,order}));
    last=source;
    await call('POST','sessions/start-topic',{data:{source_id:source.id}});
  }
  for (const [title,item_type,hour] of [['Trace a tenant-scoped query','study',16],['Review PostgreSQL policies','review',17]]) {
    await call('POST','plans/'+plan.id+'/items',{data:{plan_id:plan.id,source_id:last.id,title,item_type,scheduled_start:date+'T'+hour+':00:00Z',scheduled_end:date+'T'+hour+':25:00Z'}});
  }
  for(const {order,...data} of pending.sort((a,b)=>a.order-b.order)){
    const card=await call('POST','memory/cards',{data});
    console.log(card.id,card.status,card.front_md);
  }
  const due=await call('GET','memory/cards/due');
  assert.equal(due.total_due,5);
  assert.equal(due.items[0].front_md,topics[0][2][0][0]);
  console.log('Due before browser submission',due.total_due);
}

let page, passed=0, shots=0;
const nav = route => page.locator('[data-testid="stSidebarNav"] a[href$="/'+route+'"]');
const mainArea = () => page.locator('[data-testid="stMain"]');
const read = () => mainArea().innerText({timeout:2000});
const waitText = text => mainArea().getByText(text,{exact:false}).first().waitFor();
const field = key => page.locator('.st-key-'+key+' input').first();
const click = name => page.getByRole('button',{name}).click();
const pass = label => console.log('PASS', ++passed, label);
const desktop={width:1440,height:1000};
async function login(){
  await field('sign_in_email').fill(identity.email);
  await field('sign_in_password').fill(identity.password);
  await click(/^Sign in$/);
  await nav('profile_settings').waitFor({state:'attached'});
  await page.waitForTimeout(900);
  assert.equal(await nav('smart_revision').count(),1);
}
async function go(route,marker){
  if(await page.locator('[data-testid="stSidebar"][aria-expanded="false"]').count()) {
    await page.locator('[data-testid="stExpandSidebarButton"]').click();
  }
  await nav(route).click();
  await page.waitForURL('**/'+route);
  await waitText(marker);
  await page.waitForTimeout(650);
}
async function capture(name, expected){
  for (const [label,width,height] of [['desktop',1440,960],['tablet',768,1024],['mobile',375,812]]){
    await page.setViewportSize({width,height});
    await page.mouse.move(1,1);
    await page.waitForTimeout(550);
    if(width<1000 && await page.locator('[data-testid="stSidebar"][aria-expanded="true"]').count()){
      await page.locator('[data-testid="stSidebarCollapseButton"]').click();
      await page.waitForTimeout(400);
    }
    const fullHeight=await mainArea().evaluate(el=>el.scrollHeight);
    if(fullHeight>height) await page.setViewportSize({width,height:fullHeight+12});
    await page.evaluate(()=>document.fonts.ready);
    await page.waitForTimeout(550);
    const body=await read();
    assert.doesNotMatch(body,/development data|fictional|fixture|couldn't|unavailable|try again|Traceback|HTTP [45]\d\d/i);
    for(const part of expected) assert.ok(body.includes(part),part+' missing from '+body);
    assert.equal(await page.locator('[data-testid="stException"], [data-testid="stAlertContentError"]').count(),0);
    if(width<1000) assert.equal(await page.locator('[data-testid="stSidebar"][aria-expanded="true"]').count(),0);
    const file=name+'-'+label+'.png';
    const png=await page.screenshot({path:path.join(__dirname,'screenshots',file),animations:'disabled'});
    assert.equal(png.readUInt32BE(16),width);
    console.log(file,width+'x'+png.readUInt32BE(20));
    shots++;
  }
  await page.setViewportSize(desktop);
  await page.waitForTimeout(500);
}
async function main(){
  assert.deepEqual(Object.keys(process.env).filter(k=>/^LEARNFLOW_.*DEV_FIXTURES$|^DEV_FIXTURES_ENABLED$/i.test(k)),[]);
  console.log('Start',new Date().toISOString(),'Playwright',require('playwright-core/package.json').version);
  await setup();
  browser=await chromium.launch({channel:'chrome'});
  console.log('Chrome',browser.version());
  page=await browser.newPage({viewport:desktop});
  page.setDefaultTimeout(14000);
  await page.goto(site);
  await login();
  await waitText('LearnFlow Reader');
  pass('Browser login and authenticated dashboard, one Smart Revision link');
  await go('todays_learning','Start session');
  await capture('todays-learning',[topics[1][0],'Trace a tenant-scoped query','Review PostgreSQL policies','5']);
  pass('Today shows active topic, two activities and due cards');
  await go('knowledge_bank',topics[0][0]);
  await mainArea().getByText(topics[1][0],{exact:true}).click();
  await waitText('markdown');
  await capture('knowledge-bank',[topics[0][0],topics[1][0],'markdown']);
  pass('Knowledge Bank lists both live imports, expanded source metadata');
  await go('memory_vault','5 of 5 cards');
  await capture('memory-vault',['5 of 5 cards',topics[0][2][1][0],topics[1][2][0][0]]);
  pass('Vault lists cards from both topics');
  await go('smart_revision','Reveal answer');
  await click(/Reveal answer/);
  await waitText('How well did you remember?');
  await capture('smart-revision',['5 remaining',topics[0][2][0][1],'Due queue']);
  pass('Smart Revision shows the due queue and reveals the answer');
  await go('active_recall_coach','Your answer');
  const answer='Cursor pagination avoids offset drift when records are inserted or deleted during a request.';
  console.log('Submitting through browser:',answer);
  await page.locator('.st-key-coach_answer textarea').fill(answer);
  await click(/Submit answer/);
  await waitText('Key points hit');
  console.log((await read()).replace(/\s+/g,' '));
  await capture('active-recall',['Correct','Score · 100%','Good recall!',topics[0][2][0][0]]);
  await click(/Next card/);
  await waitText(topics[1][2][0][0]);
  const second='Row-level security prevents one tenant from reading rows belonging to another tenant.';
  console.log('Submitting through browser:',second);
  await page.locator('.st-key-coach_answer textarea').fill(second);
  await click(/Submit answer/);
  await waitText('Key points hit');
  assert.match(await read(),/Correct/);
  console.log((await read()).replace(/\s+/g,' '));
  const due=await call('GET','memory/cards/due');
  console.log('After two submissions, total_due',due.total_due,'returned items',due.items.length);
  assert.equal(due.total_due,3);
  pass('Two graded answers displayed, total_due reduced from five to three');
  await go('learning_history','1-2 of 2 sessions');
  const history=await call('GET','analytics/sessions/history');
  console.log('History',JSON.stringify(history));
  assert.equal(history.total,2);
  for(const [title] of topics) assert(history.items.some(i=>i.topic_name===title && i.cards_reviewed===1 && i.accuracy_pct===100));
  await mainArea().locator('[data-testid="stDataFrame"]').waitFor();
  await capture('history',['Current streak','1-2 of 2 sessions','Recall over the last 30 days']);
  pass('History table, two topics with a real review each');
  await go('memory_analytics','Mastery by topic');
  const stats=await call('GET','analytics/memory/cards/stats');
  const trends=await call('GET','analytics/recall-trends?days=30');
  const summary=await call('GET','analytics/mastery-summary');
  console.log('Stats, trends and topics',JSON.stringify({stats,trends,summary}));
  assert.equal(stats.total,5);
  assert.equal(stats.new,3);
  assert.equal(trends.data.at(-1).reviews,2);
  assert.equal(summary.topics.length,2);
  await mainArea().locator('[data-testid="stDataFrame"]').waitFor();
  await capture('analytics',['Total cards','60%','Card states','Mastery by topic']);
  pass('Analytics reports five cards, three new, two reviews and two topics');
  await go('profile_settings','Study preferences');
  const name=field('profile_name'), budget=field('profile_budget');
  console.log('Before edit',await name.inputValue(),await budget.inputValue());
  assert.equal(await name.inputValue(),'LearnFlow Reader');
  assert.equal(await budget.inputValue(),'300');
  await name.fill('Database Reader');
  await budget.fill('245');
  await click(/Save changes/);
  await waitText('have been saved');
  console.log('Save acknowledged by Streamlit');
  // New browser session and independent profile read each use the auth quota.
  const pause=61000-(Date.now()%60000);
  console.log('Waiting for next auth window before hard reload (ms)',pause);
  await page.waitForTimeout(pause);
  await page.reload();
  await login();
  if(!page.url().endsWith('/profile_settings')) await go('profile_settings','Study preferences');
  await waitText('Study preferences');
  assert.equal(await name.inputValue(),'Database Reader');
  assert.equal(await budget.inputValue(),'245');
  const persisted=await call('GET','auth/me');
  assert.equal(persisted.email,identity.email);
  assert.equal(persisted.full_name,'Database Reader');
  assert.equal(persisted.weekly_time_budget_minutes,245);
  console.log('After reload and sign-in, form and GET agree',persisted.id,persisted.full_name,persisted.weekly_time_budget_minutes);
  await capture('profile',['Database Reader',identity.email,'Study preferences']);
  pass('Profile name and weekly budget persisted through reload and sign-in');
  assert.equal(shots,24);
  console.log('Finished',new Date().toISOString(),passed,'passed, 0 failed,',shots,'screenshots');
}
main().catch(async e=>{
  console.error('FAIL after',passed,'passes',e);
  if(page) console.error((await read().catch(()=>'' )).slice(0,1600));
  process.exitCode=1;
}).finally(async()=>{await browser?.close();await api?.dispose()});
