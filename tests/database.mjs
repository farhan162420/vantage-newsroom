import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {PGlite} from '@electric-sql/pglite'
import {pg_trgm} from '@electric-sql/pglite/contrib/pg_trgm'

const db = new PGlite({extensions:{pg_trgm}})
const admin = '00000000-0000-0000-0000-000000000001'
const editor = '00000000-0000-0000-0000-000000000002'
const outsider = '00000000-0000-0000-0000-000000000003'
try {
  await db.exec(`
  create schema auth;
  create schema extensions;
  create role anon;
  create role authenticated;
  create role service_role bypassrls;
  create table auth.users(id uuid primary key);
  create function auth.uid() returns uuid language sql stable as $$
    select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
  $$;
  grant usage on schema auth to public;
  grant usage on schema extensions to authenticated;
  create publication supabase_realtime;
  insert into auth.users values ('${admin}'),('${editor}'),('${outsider}');
  `)
  await db.exec(await readFile(new URL('../supabase/migrations/202611280001_newsroom.sql',import.meta.url),'utf8'))
  await db.exec(await readFile(new URL('../supabase/migrations/202611280002_rolling_news_feed.sql',import.meta.url),'utf8'))
  await db.query('insert into profiles values ($1,$2,$3),($4,$5,$6)',[admin,'Desk Admin','admin',editor,'Desk Editor','editor'])
  async function as(role, uid=''){
    await db.exec('reset role')
    await db.query("select set_config('request.jwt.claim.sub',$1,false)",[uid])
    await db.exec('set role '+role)
  }
  const base = {url:'https://www.prothomalo.com/bangladesh/sample',external_id:'sample',headline:'ঢাকায় সংবাদ পরীক্ষা',category:'Bangladesh',language:'bn',publication_day:new Date().toISOString().slice(0,10)}
  await as('service_role')
  const token = (await db.query('select claim_collection() token')).rows[0].token
  assert.ok(token)
  assert.equal((await db.query('select claim_collection(true) token')).rows[0].token,null)
  await db.query('select finish_collection($1)',[token])
  const ingest = (article) => db.query("select ingest('alo',$1::jsonb) n",[JSON.stringify([article])])
  assert.equal((await ingest(base)).rows[0].n,1)
  assert.equal((await ingest({...base,url:base.url+'-updated'})).rows[0].n,0)
  await as('anon')
  await assert.rejects(db.query('select * from articles'))
  await as('authenticated',outsider)
  assert.equal((await db.query('select * from feed()')).rows.length,0)
  await assert.rejects(db.query("select update_story(1,'status','Selected')"),/Team access required/)
  await as('authenticated',editor)
  assert.equal((await db.query("select * from feed(search_text=>'ঢাকায়', lang=>'bn', sources=>array['alo'])")).rows.length,1)
  assert.equal((await db.query("select * from feed(search_text=>'%')")).rows.length,0)
  await db.query("select update_story(1,'status','Selected')")
  await db.query('insert into saved_articles values(1,$1)',[editor])
  await db.query("insert into article_notes(article_id,body) values(1,'Coverage note')")
  assert.equal((await db.query('select * from feed(view_name=>\'saved\')')).rows.length,1)
  await assert.rejects(db.query("select update_story(1,'breaking','true')"),/Unsupported/)
  await db.query("update news_sources set enabled=false where id='tbs'")
  assert.equal((await db.query("select enabled from news_sources where id='tbs'")).rows[0].enabled,true)
  await as('authenticated',admin)
  assert.equal((await db.query('select * from editorial_assignments')).rows[0].selected_by,editor)
  assert.equal((await db.query('select * from saved_articles')).rows.length,0)
  assert.equal((await db.query('select * from article_notes')).rows.length,1)
  await db.query("select update_story(1,'breaking','true')")
  assert.equal((await db.query("select * from feed(view_name=>'breaking')")).rows.length,1)
  assert.equal((await db.query("select request_refresh() allowed")).rows[0].allowed,true)
  assert.equal((await db.query("select request_refresh() allowed")).rows[0].allowed,false)
  await db.exec('reset role')
  await db.exec("update articles set collected_at=now()-interval '40 days'")
  await db.exec('select prune()')
  assert.equal((await db.query('select * from articles')).rows.length,1)
  await db.exec(`insert into public.articles(source_id,url,headline,category,language,published_at) values
    ('alo','https://www.prothomalo.com/new','নতুন বাংলা খবর','Bangladesh','bn', now()-interval '2 hours'),
    ('tbs','https://www.tbsnews.net/new','Newest English headline','Bangladesh','en', now()-interval '1 hour'),
    ('tbs','https://www.tbsnews.net/old','Expired headline','Bangladesh','en', now()-interval '24 hours 1 second'),
    ('tbs','https://www.tbsnews.net/future','Future headline','Bangladesh','en', now()+interval '1 hour')`)
  await as('authenticated',editor)
  const order = async (mode) => (await db.query("select source_id from newsroom_feed(sort_mode=>$1)",[mode])).rows.map(x=>x.source_id)
  assert.deepEqual(await order('newest'),['tbs','alo'])
  assert.deepEqual(await order('oldest'),['alo','tbs'])
  assert.deepEqual(await order('source-az'),['alo','tbs'])
  assert.deepEqual(await order('source-za'),['tbs','alo'])
  const page = await db.query("select headline from newsroom_feed(sources=>array['alo'],search_text=>'বাংলা',page_size=>1)")
  assert.equal(page.rows[0].headline,'নতুন বাংলা খবর')
  assert.equal((await db.query("select * from newsroom_feed(archive=>true,view_name=>'saved')")).rows.length,1)
  assert.deepEqual((await db.query("select newsroom_source_counts() counts")).rows[0].counts,{alo:1,tbs:1})
  assert.equal((await db.query("select * from newsroom_source_health()")).rows.length,0)
  await as('authenticated',admin)
  assert.equal((await db.query("select * from newsroom_source_health()")).rows.length,5)
  await as('anon')
  await assert.rejects(db.query('select * from newsroom_feed()'))
  console.log('Database migration, Bengali search, deduplication, retention, leases and team permissions passed.')
} finally {await db.close()}
