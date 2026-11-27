import React, {useCallback, useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {createClient, type Session} from '@supabase/supabase-js'
import {Activity, Bell, Bookmark, Check, Clock, Columns3, ExternalLink, FileText, Globe2, LayoutGrid, List, LogOut, Menu, Moon, Newspaper, Radio, RefreshCw, Search, Settings, Sun, X} from 'lucide-react'
import './style.css'

const db = import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY
  ? createClient(import.meta.env.VITE_SUPABASE_URL, import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY) : null
const categories = ['Bangladesh','International','Politics','Business and Economy','Entertainment','Sports','Technology','Education','Lifestyle','Other']
const statuses = ['New','Selected','In Progress','Ready to Publish','Published','Rejected']
const desk = ['Saved Articles','Selected Articles','In Progress','Published','Hidden Articles']
const monitoring = ['All News','Latest News','Breaking News','Viral and Trending']
const hours = [['15','Last 15 minutes'],['30','Last 30 minutes'],['60','Last hour'],['180','Last 3 hours'],['360','Last 6 hours'],['1440','Last 24 hours'],['10080','Last 7 days']]
const refreshInterval=300_000
const rollingWindow=86_400_000
const sortOptions=[['newest','Newest First'],['oldest','Oldest First'],['source-az','Website Name (A–Z)'],['source-za','Website Name (Z–A)']]
const restricted = new Set(['star','waadaa','alo','ittefaq'])
const sections = ['News Sources','Analytics','Settings']
type Member = {id:string; name:string; role:string}
type Source = {id:string; name:string; website:string; method:string; enabled:boolean; last_attempt:string|null; last_success:string|null; error:string|null}
type Health = {source_id:string; last_items:number|null; latest_error:string|null}
type Story = {id:number; source_id:string; url:string; headline:string; description:string|null; image_url:string|null; category:string; language:string|null; published_at:string|null; publication_day:string|null; source_updated_at:string|null; collected_at:string; sort_at:string; status:string; selected_by:string|null; assigned_to:string|null; breaking:boolean; saved:boolean; unread:boolean; keywords:string[]}
type Metrics = {today:number;hour:number;active:number;saved:number;selected:number;published:number;last:string|null;sources:Record<string,number>;categories:Record<string,number>;team:Record<string,number>}
type Related = Pick<Story,'id'|'source_id'|'headline'|'url'>
type Note = {id:number;user_id:string;body:string;created_at:string}
type Prefs = {retention_days:number;interval_minutes:number;last_run:string|null}
const time = (date:string|null) => date ? new Intl.DateTimeFormat('en-GB',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Dhaka'}).format(new Date(date))+' BST' : '—'
const relative = (date:string) => {
  const m = Math.max(0, Math.floor((Date.now()-Date.parse(date))/60000))
  return m < 1 ? 'Just now' : m < 60 ? m+'m ago' : m < 1440 ? Math.floor(m/60)+'h ago' : Math.floor(m/1440)+'d ago'
}
const errorText = (e:unknown) => typeof e==='object' && e && 'message' in e ? String(e.message) : String(e)
function Brand(){return <div className="brand"><span className="brand-mark">V</span><div>Vantage<small>NEWSROOM</small></div></div>}
function App(){
  const [session,setSession] = useState<Session|null|undefined>()
  const [dark,setDark] = useState(localStorage.getItem('theme')==='dark')
  useEffect(()=>{document.documentElement.dataset.theme=dark?'dark':'light';localStorage.setItem('theme',dark?'dark':'light')},[dark])
  useEffect(()=>{
    if (!db) return
    let active = true
    void db.auth.getSession().then(({data})=>{if(active)setSession(data.session)})
    const {data}=db.auth.onAuthStateChange((_event,s)=>setSession(s))
    return ()=>{active=false;data.subscription.unsubscribe()}
  },[])
  const [authError,setAuthError]=useState('')
  const [busy,setBusy]=useState(false)
  const [recover,setRecover]=useState(false)
  const [recoveryFlow,setRecoveryFlow]=useState(location.hash.includes('type=recovery') || location.hash.includes('type=invite'))
  useEffect(()=>{
    const sub=db?.auth.onAuthStateChange(event=>{if(event==='PASSWORD_RECOVERY')setRecoveryFlow(true)})
    return ()=>sub?.data.subscription.unsubscribe()
  },[])
  const theme=<button className="icon theme" aria-label="Toggle theme" onClick={()=>setDark(!dark)}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button>
  if (db && session && !recoveryFlow) return <Dashboard key={session.user.id} session={session} theme={theme}/>
  return <div className="auth"><aside><Brand/><div><p className="eyebrow">THE EDITORIAL DESK</p><h1>Stay ahead of<br/>the news.</h1><p>Monitor Bangladesh’s headlines and coordinate coverage from one newsroom.</p></div><div className="auth-footer"><Radio size={16}/> Bangladesh Standard Time · UTC+06</div></aside><main>{theme}<div className="auth-form"><div className="auth-icon"><Newspaper size={24}/></div><h2>{recoveryFlow?'Set your password':recover?'Reset your password':'Sign in to Vantage'}</h2><p>{db ? 'Use your newsroom account to continue.' : 'Connect your Supabase project to activate team sign-in and the live feed.'}</p>
  {db && session===undefined ? <p>Checking session…</p> : db ? <form onSubmit={async e=>{
    e.preventDefault();setBusy(true);setAuthError('')
    const fields=new FormData(e.currentTarget)
    try {
      const email=String(fields.get('email')||'')
      const password=String(fields.get('password')||'')
      const result=recoveryFlow ? await db.auth.updateUser({password}) : recover
        ? await db.auth.resetPasswordForEmail(email,{redirectTo:location.origin}) : await db.auth.signInWithPassword({email,password})
      if(result.error) throw result.error
      if(recoveryFlow){setRecoveryFlow(false);history.replaceState(null,'',location.pathname)}
      if(recover)setAuthError('If the account exists, a reset link will be emailed.')
    } catch(err){setAuthError(errorText(err))} finally{setBusy(false)}
  }}>{!recoveryFlow && <label>Email address<input type="email" name="email" required autoComplete="username"/></label>}{!recover && <label>Password<input name="password" type="password" required minLength={recoveryFlow?12:1} autoComplete={recoveryFlow?'new-password':'current-password'}/></label>}<button className="primary" disabled={busy}>{busy?'Please wait…':recoveryFlow?'Set password':recover?'Send reset link':'Sign in'}</button>{!recoveryFlow && <button type="button" className="quiet" onClick={()=>{setRecover(!recover);setAuthError('')}}>{recover?'Back to sign in':'Forgot password?'}</button>}</form> : <div className="notice">Set <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_PUBLISHABLE_KEY</code>, then rebuild. Setup steps are included in the project README.</div>}
  {authError && <p role="status">{authError}</p>}</div></main></div>
}
function Dashboard({session,theme}:{session:Session;theme:React.ReactNode}){
  const client=db!
  const [page,setPage]=useState('All News')
  const [collapsed,setCollapsed]=useState(false)
  const [mobile,setMobile]=useState(false)
  const [grid,setGrid]=useState(localStorage.getItem('view')!=='list')
  const [member,setMember]=useState<Member|null|undefined>()
  const [team,setTeam]=useState<Member[]>([])
  const [sources,setSources]=useState<Source[]>([])
  const [data,setData]=useState<Story[]>([])
  const [metrics,setMetrics]=useState<Metrics>()
  const [prefs,setPrefs]=useState<Prefs>()
  const [keywords,setKeywords]=useState<string[]>([])
  const [query,setQuery]=useState('')
  const [search,setSearch]=useState('')
  const [sourceFilter,setSourceFilter]=useState(()=>localStorage.getItem('vantage-source')||'')
  const [sortMode,setSortMode]=useState(()=>localStorage.getItem('vantage-sort')||'newest')
  const [sourceCounts,setSourceCounts]=useState<Record<string,number>>({})
  const [sourceHealth,setSourceHealth]=useState<Health[]>([])
  const [lastRefresh,setLastRefresh]=useState<number|null>(null)
  const [nextRefresh,setNextRefresh]=useState(Date.now()+refreshInterval)
  const [now,setNow]=useState(Date.now())
  const [category,setCategory]=useState('')
  const [language,setLanguage]=useState('')
  const [minutes,setMinutes]=useState('')
  const [day,setDay]=useState('')
  const [status,setStatus]=useState('')
  const [assignee,setAssignee]=useState('')
  const [loading,setLoading]=useState(false)
  const [hasMore,setHasMore]=useState(false)
  const [pending,setPending]=useState(0)
  const [message,setMessage]=useState('')
  const [notes,setNotes]=useState<Note[]>([])
  const [related,setRelated]=useState<Related[]>([])
  const [keywordAlerts,setKeywordAlerts]=useState(localStorage.getItem('keyword-alerts')==='on')
  const [detail,setDetail]=useState<number|null>(null)
  const [notify,setNotify]=useState(localStorage.getItem('notifications')==='on')
  const dataRef=useRef<Story[]>([])
  const loaded=useRef(false)
  const start=useRef(Date.now())
  const newest=useRef<number>(0)
  const countRef=useRef(0)
  const polling=useRef<ReturnType<typeof setTimeout>|null>(null)
  const revisions=useRef(0)
  const memberId=session.user.id
  const admin=member?.role==='admin'
  const current=data.find(s=>s.id===detail)
  const isFeed=!sections.includes(page)
  const archive=desk.includes(page)
  const visible=data.filter(story=>archive||Boolean(story.published_at &&
    Date.parse(story.published_at)>now-rollingWindow && Date.parse(story.published_at)<=now))
  const seconds=Math.max(0,Math.ceil((nextRefresh-now)/1000))
  const countdown=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
  const name=(id:string|null)=>team.find(t=>t.id===id)?.name||'Former teammate'
  const sourceName=(id:string)=>sources.find(s=>s.id===id)?.name||id
  const show=(text:string)=>setMessage(text)
  const mutate=async (operation:PromiseLike<{error:unknown}>, success?:string)=>{
    const {error}=await operation
    if(error){show(errorText(error));return false}
    if(success)show(success)
    return true
  }
  useEffect(()=>{const timeout=setTimeout(()=>setSearch(query.trim()),220);return()=>clearTimeout(timeout)},[query])
  useEffect(()=>{if(message){const timeout=setTimeout(()=>setMessage(''),6500);return()=>clearTimeout(timeout)}},[message])
  useEffect(()=>{localStorage.setItem('view',grid?'grid':'list')},[grid])
  useEffect(()=>{localStorage.setItem('vantage-source',sourceFilter);localStorage.setItem('vantage-sort',sortMode)},[sourceFilter,sortMode])
  useEffect(()=>{const id=window.setInterval(()=>setNow(Date.now()),1000);return()=>window.clearInterval(id)},[])
  const ancillary=useCallback(async()=>{
    const results=await Promise.all([
      client.from('profiles').select().order('name'),client.from('news_sources').select().order('name'),
      client.rpc('metrics'),client.from('settings').select('retention_days,interval_minutes,last_run').single(),
      client.from('monitored_keywords').select('keyword').order('keyword'),client.rpc('newsroom_source_counts')
    ])
    const first=results[0]
    if(first.error){setMessage(first.error.message);return}
    setTeam(first.data||[])
    const me=(first.data||[]).find(row=>row.id===memberId)||null
    setMember(me)
    if(!me)return
    if(results[1].data)setSources(results[1].data)
    if(results[2].data)setMetrics(results[2].data)
    if(results[3].data)setPrefs(results[3].data)
    if(results[4].data)setKeywords(results[4].data.map(row=>row.keyword))
    if(results[5].data)setSourceCounts(results[5].data)
    if(me.role==='admin'){
      const {data:health}=await client.rpc('newsroom_source_health')
      if(health)setSourceHealth(health)
    }
  },[client,memberId])
  useEffect(()=>{void ancillary()},[ancillary])
  const getFeed=useCallback(async (mode:'replace'|'append'|'refresh'='replace')=>{
    if(!member || !isFeed)return
    const revision=++revisions.current
    if(mode!=='refresh')setLoading(true)
    const offset=mode==='append'?dataRef.current.length:0
    const size=mode==='refresh'?Math.max(30,dataRef.current.length):30
    const min=minutes|| (page==='Latest News'?'1440':'')
    const when=day?new Date(day+'T00:00:00+06:00').getTime():null
    const cutoff=Math.max(min?Date.now()-Number(min)*60000:0,when??0)
    const views:Record<string,string>={'Breaking News':'breaking','Viral and Trending':'trending','Saved Articles':'saved','Hidden Articles':'hidden'}
    const deskStatus:Record<string,string>={'Selected Articles':'Selected','In Progress':'In Progress','Published':'Published'}
    const {data:rows,error}=await client.rpc('newsroom_feed',{
      search_text:search,sources:sourceFilter?[sourceFilter]:[],section:categories.includes(page)?page:category,lang:language,
      after_time:cutoff?new Date(cutoff).toISOString():null,before_time:when===null?null:new Date(when+86400000).toISOString(),
      story_status:deskStatus[page]||status,assignee:assignee||null,view_name:views[page]||'',
      sort_mode:sortMode,page_offset:offset,page_size:size+1,archive
    })
    if(revision!==revisions.current)return
    setLoading(false)
    if(error){setMessage(error.message);return}
    const incoming=((rows||[]) as Story[]).slice(0,size)
    const anchor=mode==='refresh'&&window.scrollY>100
      ? Array.from(document.querySelectorAll<HTMLElement>('[data-story-id]')).find(node=>node.getBoundingClientRect().bottom>100)
      : undefined
    const top=anchor?.getBoundingClientRect().top
    if(mode!=='append')setLastRefresh(Date.now())
    dataRef.current=mode==='append'?[...dataRef.current,...incoming.filter(s=>!dataRef.current.some(p=>p.id===s.id))]:incoming
    if(mode!=='append'){
      newest.current=Math.max(0,...incoming.map(s=>s.id))
      start.current=Date.now();countRef.current=0;setPending(0);loaded.current=true
    }
    setHasMore((rows?.length||0)>size && offset+size<300)
    setData(dataRef.current)
    if(anchor&&top!==undefined)requestAnimationFrame(()=>{
      if(anchor.isConnected)window.scrollBy(0,anchor.getBoundingClientRect().top-top)
    })
  },[client,member?.id,isFeed,page,minutes,day,search,sourceFilter,category,language,status,assignee,sortMode,archive])
  useEffect(()=>{void getFeed()},[getFeed])
  const checkNew=useCallback(async()=>{
    if(!loaded.current)return
    const {count}=await client.from('articles').select('id',{count:'exact',head:true}).gte('collected_at',new Date(start.current).toISOString()).gt('id',newest.current).gt('published_at',new Date(Date.now()-rollingWindow).toISOString()).lte('published_at',new Date().toISOString())
    if(count!==null){
      if(count>countRef.current && notify && 'Notification' in window && Notification.permission==='granted'){
        try {
          if(keywordAlerts){
            const {data:matches}=await client.rpc('keyword_alerts',{since_time:new Date(start.current).toISOString()})
            if(matches?.length)new Notification('Vantage keyword alert',{body:matches[0].keyword+' · '+matches[0].headline})
          } else new Notification('New articles in Vantage',{body:count+' articles are available in the newsroom.'})
        } catch { /* Browser notifications may be unavailable on mobile. */ }
      }
      countRef.current=count;setPending(count)
    }
  },[client,notify,keywordAlerts])
  useEffect(()=>{
    if(!member)return
    let timer:number|undefined
    let active=true
    const queue=()=>{window.clearTimeout(timer);timer=window.setTimeout(async()=>{
      await checkNew()
      if(active){void getFeed('refresh');void ancillary()}
    },1200)}
    const channel=client.channel('vantage-desk')
      .on('postgres_changes',{event:'INSERT',schema:'public',table:'articles'},queue)
      .on('postgres_changes',{event:'UPDATE',schema:'public',table:'articles'},queue)
      .on('postgres_changes',{event:'*',schema:'public',table:'editorial_assignments'},queue)
      .subscribe()
    const tick=()=>{
      setNextRefresh(Date.now()+refreshInterval)
      polling.current=setTimeout(async()=>{
        await checkNew()
        if(active){void getFeed('refresh');void ancillary();tick()}
      },refreshInterval)
    }
    tick()
    return()=>{active=false;if(polling.current)clearTimeout(polling.current);window.clearTimeout(timer);void client.removeChannel(channel)}
  },[client,member?.id,checkNew,getFeed,ancillary])
  const fetchNotes=useCallback(async()=>{
    if(detail===null){setNotes([]);return}
    const response=await client.from('article_notes').select().eq('article_id',detail).order('created_at')
    if(response.data)setNotes(response.data)
  },[client,detail])
  useEffect(()=>{
    void fetchNotes()
    setRelated([])
    if(detail===null)return
    let active=true
    void client.rpc('related',{story:detail}).then(({data})=>{if(active && data)setRelated(data)})

    const channel=client.channel('vantage-notes-'+detail).on('postgres_changes',{event:'INSERT',schema:'public',table:'article_notes',filter:'article_id=eq.'+detail},()=>void fetchNotes()).subscribe()
    return()=>{active=false;void client.removeChannel(channel)}
  },[fetchNotes,detail,client])
  const patch=(id:number,fields:Partial<Story>)=>{dataRef.current=dataRef.current.map(s=>s.id===id?{...s,...fields}:s);setData(dataRef.current)}
  const update=async(s:Story,change:string,value:string)=>{
    if(await mutate(client.rpc('update_story',{story:s.id,change,value}))){
      if(change==='status')patch(s.id,{status:value,selected_by:value==='Selected'&&s.status!=='Selected'?memberId:s.selected_by})
      if(change==='assignment')patch(s.id,{assigned_to:value||null})
      if(change==='breaking')patch(s.id,{breaking:value==='true'})
      void ancillary()
    }
  }
  const save=async(s:Story)=>{
    const table=client.from('saved_articles')
    if(await mutate(s.saved?table.delete().eq('article_id',s.id).eq('user_id',memberId):table.insert({article_id:s.id,user_id:memberId}),s.saved?'Removed from saved articles.':'Article saved.')){
      patch(s.id,{saved:!s.saved});void ancillary()
    }
  }
  const preference=async(s:Story,hidden:boolean)=>{
    if(await mutate(client.from('article_preferences').upsert({article_id:s.id,user_id:memberId,hidden,read:true},{onConflict:'user_id,article_id'}))){
      patch(s.id,{unread:false})
      if(hidden || page==='Hidden Articles'){dataRef.current=dataRef.current.filter(x=>x.id!==s.id);setData(dataRef.current);setDetail(null)}
    }
  }
  const copy=async(value:string,label:string)=>{
    try{await navigator.clipboard.writeText(value);show(label+' copied.')}catch{show('Clipboard access is unavailable.')}
  }
  const go=(next:string)=>{revisions.current++;setPage(next);setCategory('');setStatus('');setDetail(null);setMobile(false);setData([]);dataRef.current=[];loaded.current=false}
  const refresh=async()=>{
    const res=await client.rpc('request_refresh')
    show(res.error ? res.error.message : res.data?'Collection requested for the next scheduled runner.':'A refresh was already requested in the last 10 minutes.')
    await ancillary()
  }
  if(member===undefined)return <main className="center"><Brand/><p>{message||'Loading your newsroom…'}</p></main>
  if(!member)return <main className="center"><Brand/><h1>Team access required</h1><p>Ask your Vantage administrator to grant this account a newsroom profile.</p><button className="primary" onClick={()=>void client.auth.signOut()}>Sign out</button></main>
  const stats=[['Collected today',metrics?.today,Newspaper],['Last hour',metrics?.hour,Clock],['Active sources',metrics?.active,Radio],['Saved',metrics?.saved,Bookmark]] as const
  const nav=(items:string[])=>items.map(item=><button key={item} className={page===item?'active':''} aria-current={page===item?'page':undefined} onClick={()=>{if(page!==item)go(item)}}>
    {item==='News Sources'?<Radio size={16}/>:item==='Analytics'?<Activity size={16}/>:item==='Settings'?<Settings size={16}/>:item==='Saved Articles'?<Bookmark size={16}/>:<span className="nav-dot"/>}<span>{item}</span>{page===item&&<span className="nav-indicator"/>}</button>)
  return <div className={collapsed?'layout collapsed':'layout'}>
    {mobile&&<button className="scrim" aria-label="Close navigation" onClick={()=>setMobile(false)}/>}
    <aside className={mobile?'sidebar expanded':'sidebar'}><div className="side-head"><Brand/><button className="icon side-toggle" aria-label="Toggle sidebar" onClick={()=>{setCollapsed(!collapsed);setMobile(false)}}><Columns3 size={17}/></button></div><nav><h3>MONITORING</h3>{nav(monitoring)}<h3>CATEGORIES</h3>{nav(categories.slice(0,-1))}<h3>EDITORIAL DESK</h3>{nav(desk)}<h3>WORKSPACE</h3>{nav(admin?sections:sections.filter(section=>section!=='News Sources'))}</nav><footer><span className="avatar">{member.name.slice(0,2).toUpperCase()}</span><div><strong>{member.name}</strong><small>{admin?'Administrator':'Editor'}</small></div><button className="icon" aria-label="Sign out" onClick={()=>void client.auth.signOut()}><LogOut size={17}/></button></footer></aside>
    <div className="workspace"><header className="top"><div className="top-title"><button className="icon mobile-toggle" aria-label="Open navigation" onClick={()=>setMobile(true)}><Menu size={20}/></button>{collapsed&&<button className="icon desktop-toggle" aria-label="Expand sidebar" onClick={()=>setCollapsed(false)}><Menu size={19}/></button>}<Globe2 size={17}/><span>Vantage Newsroom</span></div><div className="top-actions"><span className="zone">Asia/Dhaka · UTC+06</span>{theme}<button className="icon" aria-label="Notification settings" onClick={()=>go('Settings')}><Bell size={18}/></button></div></header>
    <main className="content"><div className="page-head"><div><p className="eyebrow">{isFeed?'NEWS MONITOR':'WORKSPACE'}</p><h1>{page}</h1><p>{page==='Breaking News'?'Stories flagged by a newsroom administrator.':page==='Viral and Trending'?'Stories with editorial actions by at least two team members in the last 24 hours.':page==='Latest News'?'Headlines from the last 24 hours.':isFeed?'Monitor headlines and coordinate editorial coverage.':page==='News Sources'?'Publisher status, collection methods and scraper health.':page==='Analytics'?'Collection and editorial activity across your newsroom.':'Manage team preferences and monitoring.'}</p></div>{isFeed&&<button className="outline refresh" onClick={()=>{void getFeed('refresh');void ancillary()}}><RefreshCw size={16}/> Refresh Now</button>}</div>
    {isFeed&&<>
      <div className="stats">{stats.map(([label,value,Icon])=><section className="stat" key={label}><div><p>{label}</p><strong>{value??'—'}</strong></div><span><Icon size={19}/></span></section>)}</div>
      <section className="toolbar" aria-label="Feed filters"><div className="filter-top"><label className="search"><Search size={19}/><input placeholder="Search headlines in বাংলা or English" aria-label="Search headlines" value={query} onChange={e=>setQuery(e.target.value)}/>{query&&<button className="icon" aria-label="Clear search" onClick={()=>setQuery('')}><X size={15}/></button>}</label><div className="segmented"><button aria-pressed={grid} aria-label="Grid view" onClick={()=>setGrid(true)}><LayoutGrid size={17}/></button><button aria-pressed={!grid} aria-label="List view" onClick={()=>setGrid(false)}><List size={18}/></button></div></div>
      <div className="filters">
      <select aria-label="News source" value={sourceFilter} onChange={e=>setSourceFilter(e.target.value)}>
        <option value="">All Sources ({Object.values(sourceCounts).reduce((sum,n)=>sum+n,0)})</option>
        {sources.map(source=><option key={source.id} value={source.id}>{source.name} ({sourceCounts[source.id]??0})</option>)}
      </select>
      <select aria-label="Sort articles" value={sortMode} onChange={e=>setSortMode(e.target.value)}>
        {sortOptions.map(([value,label])=><option key={value} value={value}>{label}</option>)}
      </select>
      {!categories.includes(page)&&<select aria-label="Category" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{categories.map(c=><option key={c}>{c}</option>)}</select>}
      <select aria-label="Language" value={language} onChange={e=>setLanguage(e.target.value)}><option value="">All languages</option><option value="bn">বাংলা</option><option value="en">English</option></select>
      <select aria-label="Time range" value={minutes} onChange={e=>setMinutes(e.target.value)}><option value="">{archive?'Any time':'Last 24 hours'}</option>{hours.filter(([key])=>archive||Number(key)<1440).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select>
      <input aria-label="Publication date in Dhaka" type="date" value={day} onChange={e=>setDay(e.target.value)}/>
      {!['Selected Articles','In Progress','Published'].includes(page)&&<select aria-label="Editorial status" value={status} onChange={e=>setStatus(e.target.value)}><option value="">All statuses</option>{statuses.map(s=><option key={s}>{s}</option>)}</select>}
      <select aria-label="Assignee" value={assignee} onChange={e=>setAssignee(e.target.value)}><option value="">Any assignee</option>{team.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></div></section>
      <div className="feed-head"><strong>{archive?'Editorial archive':'News feed · Last 24 hours'}</strong>
      <div className="feed-timing"><span>Dashboard {lastRefresh?time(new Date(lastRefresh).toISOString()):'—'}</span>
      <span>Collection {metrics?.last?time(metrics.last):'—'}</span><span>Next refresh {countdown}</span></div></div>
      {pending>0&&<button className="new-banner" onClick={()=>void getFeed('refresh')}><RefreshCw size={16}/> Show {pending} new {pending===1?'article':'articles'}</button>}
      {loading&&!visible.length?<div className="empty"><RefreshCw size={24}/><h2>Loading headlines</h2></div>:!visible.length?<div className="empty"><Newspaper size={28}/><h2>No articles in this view</h2><p>Try another source or clear a filter.</p></div>:<div className={grid?'stories grid':'stories list'}>{visible.map(s=><article key={s.id} data-story-id={s.id} className="story">
      {s.image_url&&<div className="story-image"><img loading="lazy" decoding="async" referrerPolicy="no-referrer" src={s.image_url} alt="" onError={e=>{e.currentTarget.parentElement!.hidden=true}}/></div>}
      <div className="story-body"><div className="story-source">{s.unread&&<span className="unread" title="Unread"/>}<strong>{sourceName(s.source_id)}</strong><span>·</span><span title={time(s.sort_at)}>{s.published_at?'':'Collected '}{relative(s.sort_at)}</span></div>
      <h2 lang={s.language||undefined}><a href={s.url} target="_blank" rel="noreferrer" onClick={()=>{if(page!=='Hidden Articles'&&s.unread)void preference(s,false)}}>{s.headline}</a></h2>
      {s.description&&<p className="excerpt" lang={s.language||undefined}>{s.description}</p>}
      <p className="date">{s.published_at?'Published ':s.publication_day?'Published '+s.publication_day+' · Collected ':'Collected '}{time(s.sort_at)}</p>
      <div className="tags"><span>{s.category}</span><span className={'status '+(s.status==='New'?'':'worked')}>{s.status}</span>{s.breaking&&<span className="breaking">Breaking</span>}{s.keywords.map(k=><mark key={k}>{k}</mark>)}</div>
      {s.selected_by&&<p className="selector">Selected by {name(s.selected_by)}{s.assigned_to?' · Assigned to '+name(s.assigned_to):''}</p>}
      <div className="story-actions"><button className="icon" aria-label={s.saved?'Unsave article':'Save article'} aria-pressed={s.saved} onClick={()=>void save(s)}><Bookmark size={17} fill={s.saved?'currentColor':'none'}/></button><button className="quiet" onClick={()=>{setDetail(s.id);if(s.unread&&page!=='Hidden Articles')void preference(s,false)}}>Story actions</button><a className="icon original" href={s.url} target="_blank" rel="noreferrer" aria-label="Open original article" onClick={()=>{if(page!=='Hidden Articles'&&s.unread)void preference(s,false)}}><ExternalLink size={17}/></a></div></div></article>)}</div>}
      {hasMore&&<div className="load"><button className="outline" disabled={loading} onClick={()=>void getFeed('append')}>{loading?'Loading…':'Load more articles'}</button></div>}
    </>}
    {page==='News Sources'&&admin&&<><div className="panel"><button className="outline" onClick={()=>void refresh()}><RefreshCw size={16}/> Request next collection</button></div><div className="panel source-table"><table><thead><tr><th>Publisher</th><th>Method</th><th>Health</th><th>Last attempt</th><th>Last success</th><th>Last run</th><th>Last 24 hours</th>{admin&&<th>Enabled</th>}</tr></thead><tbody>{sources.map(s=><tr key={s.id}><td><a href={s.website} target="_blank" rel="noreferrer">{s.name}</a><small>{s.website}</small>{sourceHealth.find(row=>row.source_id===s.id)?.latest_error&&<small className="warn">{sourceHealth.find(row=>row.source_id===s.id)?.latest_error}</small>}</td><td>{s.method}</td><td><span className={'health-dot '+(s.enabled && s.last_success && !s.error && Date.now()-Date.parse(s.last_success)<Math.max(45,(prefs?.interval_minutes||10)*3)*60000?'healthy':'')}/>{s.method==='Adapter required'?'Needs adapter':!s.enabled?(restricted.has(s.id)?'Disabled · permission required':'Disabled'):s.error?'Failed':!sourceCounts[s.id]?'No Recent Articles':s.last_success&&now-Date.parse(s.last_success)<Math.max(30,(prefs?.interval_minutes||5)*3)*60000?'Working':'Failed · stale'}</td><td>{time(s.last_attempt)}</td><td>{time(s.last_success)}</td><td>{sourceHealth.find(row=>row.source_id===s.id)?.last_items??'—'}</td><td>{sourceCounts[s.id]??0}</td>{admin&&<td><input aria-label={'Enable '+s.name} type="checkbox" checked={s.enabled} disabled={s.method==='Adapter required'} onChange={async e=>{const enabled=e.target.checked;if(enabled&&restricted.has(s.id)&&!window.confirm('Confirm Vantage has publisher permission to monitor and display this source for newsroom use.'))return;if(await mutate(client.from('news_sources').update({enabled}).eq('id',s.id)))void ancillary()}}/></td>}</tr>)}</tbody></table></div>
      {admin&&<><section className="panel"><h2>Register a publisher</h2><p>New publishers start disabled. Follow the adapter guide in the README before enabling collection.</p><form className="inline-form" onSubmit={async e=>{e.preventDefault();const form=e.currentTarget;const f=new FormData(form);const website=new URL(String(f.get('website')));if(website.protocol!=='https:'||website.username||website.password){show('Enter an HTTPS publisher website.');return}if(await mutate(client.from('news_sources').insert({id:crypto.randomUUID(),name:String(f.get('name')).trim(),website:website.origin,method:'Adapter required'}),'Publisher registered.')){form.reset();void ancillary()}}}><input name="name" required maxLength={120} placeholder="Publisher name" aria-label="Publisher name"/><input name="website" type="url" required placeholder="https://publisher.example" aria-label="Publisher URL"/><button className="primary">Register publisher</button></form></section></>}
    </>}
    {page==='Analytics'&&<><div className="stats">{[...stats,['Selected',metrics?.selected,Check],['Published',metrics?.published,FileText]].map(([label,value,Icon])=><section className="stat" key={String(label)}><div><p>{String(label)}</p><strong>{String(value??'—')}</strong></div>{typeof Icon!=='string'&&typeof Icon!=='number'&&Icon&&<span><Icon size={18}/></span>}</section>)}</div><div className="chart-grid">{([['By source today',metrics?.sources,sourceName],['By category today',metrics?.categories,(k:string)=>k],['Team activity · last 7 days',metrics?.team,name]] as const).map(([title,values,label])=><section className="panel chart" key={title}><h2>{title}</h2>{!values||!Object.keys(values).length?<p>No recorded activity.</p>:Object.entries(values).sort((a,b)=>b[1]-a[1]).map(([key,value])=><div className="bar-row" key={key}><span>{label(key)}</span><strong>{value}</strong><progress value={value} max={Math.max(...Object.values(values))}/></div>)}</section>)}</div></>}
    {page==='Settings'&&<><section className="panel"><h2>Account password</h2><form className="inline-form" onSubmit={async e=>{
      e.preventDefault();const form=e.currentTarget;const password=String(new FormData(form).get('password'))
      if(await mutate(client.auth.updateUser({password}),'Password changed.'))form.reset()
    }}><label>New password<input type="password" name="password" autoComplete="new-password" required minLength={12}/></label><button className="outline">Change password</button></form></section><section className="panel"><h2>Notifications</h2><p>Browser alerts are available while the newsroom is open.</p><button className="outline" onClick={async()=>{if(notify){setNotify(false);localStorage.setItem('notifications','off');return}if(!('Notification' in window)){show('This browser does not support notifications.');return}const permission=await Notification.requestPermission();if(permission==='granted'){setNotify(true);localStorage.setItem('notifications','on')}else show('Notification permission was not granted.')}}>{notify?'Disable':'Enable'} browser alerts</button><label className="check"><input type="checkbox" checked={keywordAlerts} onChange={e=>{setKeywordAlerts(e.target.checked);localStorage.setItem('keyword-alerts',e.target.checked?'on':'off')}}/>Only notify for monitored keywords</label></section>
    {admin&&<><section className="panel"><h2>Collection and retention</h2><p>The cloud runner checks every five minutes. Longer intervals skip scheduled ticks. Saved stories and active editorial work are retained.</p>{prefs&&<form className="inline-form" onSubmit={async e=>{e.preventDefault();const f=new FormData(e.currentTarget);if(await mutate(client.from('settings').update({interval_minutes:Number(f.get('interval')),retention_days:Number(f.get('retention'))}).eq('id',1),'Settings saved.'))void ancillary()}}><label>Interval in minutes<input name="interval" type="number" min="5" max="1440" required defaultValue={prefs.interval_minutes}/></label><label>Retention in days<input name="retention" type="number" min="1" max="90" required defaultValue={prefs.retention_days}/></label><button className="primary">Save settings</button></form>}</section>
    <section className="panel"><h2>Monitored keywords</h2><p>Bengali and English matches are highlighted in the feed.</p><div className="tags editable">{keywords.map(k=><button className="outline" key={k} onClick={async()=>{if(await mutate(client.from('monitored_keywords').delete().eq('keyword',k)))void ancillary()}} aria-label={'Remove '+k}>{k}<X size={14}/></button>)}</div><form className="inline-form" onSubmit={async e=>{e.preventDefault();const form=e.currentTarget;const keyword=String(new FormData(form).get('keyword')).trim().normalize('NFC');if(await mutate(client.from('monitored_keywords').insert({keyword}))){form.reset();void ancillary()}}}><input name="keyword" required maxLength={80} placeholder="Bengali or English keyword" aria-label="Keyword"/><button className="primary">Add keyword</button></form></section>
    <section className="panel"><h2>Team members</h2><p>Invite accounts and grant newsroom access in Supabase using the README. Existing members’ roles can be changed here.</p>{team.map(t=><div className="team-row" key={t.id}><span>{t.name}</span><select aria-label={t.name+' role'} value={t.role} disabled={t.id===memberId} onChange={async e=>{if(await mutate(client.rpc('team_role',{member:t.id,next_role:e.target.value}),'Role updated.'))void ancillary()}}><option value="admin">Administrator</option><option value="editor">Editor</option></select>{t.id!==memberId&&<button className="outline" onClick={async()=>{if(window.confirm('Remove newsroom access for '+t.name+'?')&&await mutate(client.rpc('team_role',{member:t.id,next_role:'remove'}),'Newsroom access removed.'))void ancillary()}}>Remove access</button>}</div>)}</section></>}
    </>}
    </main></div>
    {current&&<div className="modal-backdrop" onClick={()=>setDetail(null)}><section className="modal" role="dialog" aria-modal="true" aria-label="Story actions" onClick={e=>e.stopPropagation()} onKeyDown={e=>{if(e.key==='Escape')setDetail(null)}}><button className="icon close" autoFocus aria-label="Close story actions" onClick={()=>setDetail(null)}><X size={20}/></button><p className="eyebrow">{sourceName(current.source_id)}</p><h2 lang={current.language||undefined}>{current.headline}</h2><p className="date">Collected {time(current.collected_at)}{current.source_updated_at?' · Updated '+time(current.source_updated_at):''}</p><div className="action-wrap"><a href={current.url} target="_blank" rel="noreferrer" className="outline">Open original</a><button className="outline" onClick={()=>void copy(current.url,'Link')}>Copy link</button><button className="outline" onClick={()=>void copy(current.headline,'Headline')}>Copy headline</button><button className="outline" onClick={()=>void save(current)}>{current.saved?'Unsave':'Save'}</button><button className="outline" onClick={()=>void preference(current,page!=='Hidden Articles')}>{page==='Hidden Articles'?'Unhide':'Hide article'}</button></div><div className="action-wrap"><button className="primary" onClick={()=>void update(current,'status','Selected')}>Select for coverage</button><button className="outline" onClick={()=>void update(current,'status','In Progress')}>Mark in progress</button><button className="outline" onClick={()=>void update(current,'status','Published')}>Mark published</button></div>
    <div className="dialog-fields"><label>Editorial status<select value={current.status} onChange={e=>void update(current,'status',e.target.value)}>{statuses.map(s=><option key={s}>{s}</option>)}</select></label><label>Assigned to<select value={current.assigned_to||''} onChange={e=>void update(current,'assignment',e.target.value)}><option value="">Unassigned</option>{team.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></label></div>
    {current.selected_by&&<p>Selected by {name(current.selected_by)}</p>}{admin&&<label className="check"><input type="checkbox" checked={current.breaking} onChange={e=>void update(current,'breaking',String(e.target.checked))}/>Flag as breaking</label>}
    {!!related.length&&<div className="related"><h3>Possibly related coverage</h3><ul>{related.map(r=><li key={r.id}><a href={r.url} target="_blank" rel="noreferrer">{r.headline}</a><small>{sourceName(r.source_id)}</small></li>)}</ul></div>}
    <h3>Internal notes</h3>{notes.map(n=><div className="note" key={n.id}><small>{name(n.user_id)} · {time(n.created_at)}</small><p>{n.body}</p></div>)}<form onSubmit={async e=>{e.preventDefault();const form=e.currentTarget;const body=String(new FormData(form).get('body')).trim();if(body&&await mutate(client.from('article_notes').insert({article_id:current.id,body}))){form.reset();void fetchNotes()}}}><textarea name="body" required maxLength={4000} placeholder="Add an internal note" aria-label="Internal note"/><button className="primary">Post note</button></form></section></div>}
    {message&&<div className="toast" role="status">{message}<button className="icon" aria-label="Dismiss message" onClick={()=>setMessage('')}><X size={17}/></button></div>}
    </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
