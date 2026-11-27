create extension if not exists pg_trgm with schema extensions;

create table public.profiles (
  id uuid primary key references auth.users on delete cascade,
  name text not null check (length(name) between 1 and 80),
  role text not null default 'editor' check (role in ('admin','editor'))
);
create function public.is_member() returns boolean language sql stable security definer set search_path='' as $$
 select exists(select 1 from public.profiles where id=auth.uid())
$$;
create function public.is_admin() returns boolean language sql stable security definer set search_path='' as $$
 select exists(select 1 from public.profiles where id=auth.uid() and role='admin')
$$;

create table public.settings (
  id integer primary key check(id=1),
  retention_days integer not null default 30 check(retention_days between 1 and 90),
  interval_minutes integer not null default 10 check(interval_minutes between 10 and 1440),
  lease_until timestamptz not null default '-infinity',
  lease_token uuid,
  last_run timestamptz,
  refresh_requested_at timestamptz
);
insert into public.settings(id) values(1);

create table public.news_sources (
  id text primary key,
  name text not null check(length(name) between 1 and 120),
  website text not null check(website ~ '^https://[^/[:space:]]+'),
  method text not null,
  enabled boolean not null default false,
  last_attempt timestamptz,
  last_success timestamptz,
  error text
);
insert into public.news_sources(id,name,website,method,enabled) values
 ('tbs','The Business Standard','https://www.tbsnews.net','Sitemap + metadata',true),
 ('star','The Daily Star','https://www.thedailystar.net','Sitemap + metadata',false),
 ('waadaa','The Daily Waadaa','https://www.dailywaadaa.com','News sitemap',false),
 ('alo','Prothom Alo','https://www.prothomalo.com','News sitemap',false),
 ('ittefaq','Ittefaq','https://www.ittefaq.com.bd','News sitemap',false);

create table public.articles (
  id bigint generated always as identity primary key,
  source_id text not null references public.news_sources,
  url text not null check(url ~ '^https://'),
  external_id text,
  headline text not null check(length(headline) between 1 and 1000),
  description text,
  image_url text,
  category text not null,
  language text,
  published_at timestamptz,
  publication_day date,
  source_updated_at timestamptz,
  collected_at timestamptz not null default now(),
  sort_at timestamptz generated always as (coalesce(published_at,collected_at)) stored,
  unique(source_id,url),
  unique(source_id,external_id)
);
create index articles_sort on public.articles(sort_at desc,id desc);
create index articles_collected on public.articles(collected_at);
create index articles_category on public.articles(category,sort_at desc);
create index articles_headline on public.articles using gin(headline extensions.gin_trgm_ops);

create table public.editorial_assignments (
  article_id bigint primary key references public.articles on delete cascade,
  status text not null default 'New' check(status in ('New','Selected','In Progress','Ready to Publish','Published','Rejected')),
  selected_by uuid references public.profiles on delete set null,
  assigned_to uuid references public.profiles on delete set null,
  breaking boolean not null default false,
  updated_at timestamptz not null default now()
);
create index assignments_status on public.editorial_assignments(status,assigned_to);
create table public.saved_articles (
  article_id bigint references public.articles on delete cascade,
  user_id uuid references public.profiles on delete cascade,
  primary key(user_id,article_id)
);
create index saved_article_lookup on public.saved_articles(article_id);
create table public.article_notes (
  id bigint generated always as identity primary key,
  article_id bigint not null references public.articles on delete cascade,
  user_id uuid references public.profiles on delete set null default auth.uid(),
  body text not null check(length(btrim(body)) between 1 and 4000),
  created_at timestamptz not null default now()
);
create index notes_article on public.article_notes(article_id);
create table public.article_preferences (
  article_id bigint references public.articles on delete cascade,
  user_id uuid references public.profiles on delete cascade default auth.uid(),
  hidden boolean not null default false,
  read boolean not null default true,
  primary key(user_id,article_id)
);
create table public.monitored_keywords (
  keyword text primary key check(length(trim(keyword)) between 1 and 80)
);
create table public.scraper_logs (
  id bigint generated always as identity primary key,
  source_id text not null references public.news_sources,
  attempted_at timestamptz not null default now(),
  items integer not null,
  error text
);
create index logs_source_time on public.scraper_logs(source_id,attempted_at desc);
create table public.editorial_activity (
  id bigint generated always as identity primary key,
  article_id bigint references public.articles on delete set null,
  user_id uuid references public.profiles on delete set null,
  action text not null,
  happened_at timestamptz not null default now()
);
create index activity_time on public.editorial_activity(happened_at);
create table public.discovery_cache (
  source_id text references public.news_sources on delete cascade,
  url text,
  version timestamptz not null,
  primary key(source_id,url)
);

do $$
declare t text;
begin
  foreach t in array array['profiles','settings','news_sources','articles','editorial_assignments','saved_articles','article_preferences','article_notes','monitored_keywords','editorial_activity','scraper_logs','discovery_cache'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop;
  foreach t in array array['profiles','news_sources','articles','editorial_assignments','article_notes','monitored_keywords','editorial_activity'] loop
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy members_read on public.%I for select to authenticated using (public.is_member())', t);
  end loop;
end $$;
grant select(id, retention_days, interval_minutes, last_run, refresh_requested_at) on public.settings to authenticated;
grant update(retention_days,interval_minutes) on public.settings to authenticated;
grant select on public.scraper_logs to authenticated;
grant update(enabled) on public.news_sources to authenticated;
grant insert(id,name,website,method) on public.news_sources to authenticated;
grant insert,delete on public.monitored_keywords to authenticated;
grant select,insert,delete on public.saved_articles to authenticated;
grant select,insert,update on public.article_preferences to authenticated;
grant insert(article_id,body) on public.article_notes to authenticated;
create policy settings_read on public.settings for select to authenticated using(public.is_member());
create policy settings_update on public.settings for update to authenticated using(public.is_admin()) with check(public.is_admin());
create policy logs_read on public.scraper_logs for select to authenticated using(public.is_admin());
create policy sources_update on public.news_sources for update to authenticated using(public.is_admin()) with check(public.is_admin());
create policy sources_register on public.news_sources for insert to authenticated with check(public.is_admin() and not enabled and method='Adapter required');
create policy keywords_write on public.monitored_keywords for all to authenticated using(public.is_admin()) with check(public.is_admin());
create policy saved_own on public.saved_articles for all to authenticated using(public.is_member() and user_id=auth.uid()) with check(public.is_member() and user_id=auth.uid());
create policy prefs_own on public.article_preferences for all to authenticated using(public.is_member() and user_id=auth.uid()) with check(public.is_member() and user_id=auth.uid());
create policy note_member on public.article_notes for insert to authenticated with check(public.is_member() and user_id=auth.uid());

create function public.team_role(member uuid, next_role text) returns void language plpgsql security definer set search_path='' as $$
begin
  if not public.is_admin() then raise exception 'Administrator required'; end if;
  if member=auth.uid() then raise exception 'Use a second administrator to change your role or access'; end if;
  if next_role='remove' then
    delete from public.profiles where id=member;
  else
    update public.profiles set role=next_role where id=member;
  end if;
end $$;
create function public.update_story(story bigint, change text, value text) returns void language plpgsql security definer set search_path='' as $$
begin
  if not public.is_member() then raise exception 'Team access required'; end if;
  insert into public.editorial_assignments(article_id) values(story) on conflict do nothing;
  if change='status' then
    update public.editorial_assignments set status=value,updated_at=now(),
      selected_by=case when value='Selected' and status <> 'Selected' then auth.uid() else selected_by end where article_id=story;
  elsif change='assignment' then
    update public.editorial_assignments set assigned_to=nullif(value,'')::uuid,updated_at=now() where article_id=story;
  elsif change='breaking' and public.is_admin() then
    update public.editorial_assignments set breaking=value::boolean,updated_at=now() where article_id=story;
  else raise exception 'Unsupported editorial change'; end if;
  insert into public.editorial_activity(article_id,user_id,action) values(story,auth.uid(),change || ': ' || coalesce(value,''));
end $$;

create function public.feed(
  search_text text default '', sources text[] default '{}', section text default '',
  lang text default '', after_time timestamptz default null, before_time timestamptz default null,
  story_status text default '', assignee uuid default null, view_name text default '',
  cursor_time timestamptz default null, cursor_id bigint default null
) returns table (
  id bigint, source_id text,url text, headline text,description text,image_url text,category text,language text,
  published_at timestamptz,publication_day date,source_updated_at timestamptz,collected_at timestamptz,sort_at timestamptz,
  status text, selected_by uuid, assigned_to uuid, breaking boolean, saved boolean, unread boolean, keywords text[]
) language sql stable set search_path='' as $$
 select a.id,a.source_id,a.url,a.headline,a.description,a.image_url,a.category,a.language,
   a.published_at,a.publication_day,a.source_updated_at,a.collected_at,a.sort_at,
   coalesce(e.status,'New'), e.selected_by,e.assigned_to,coalesce(e.breaking,false),s.article_id is not null,not coalesce(p.read,false),
   array(select k.keyword from public.monitored_keywords k where strpos(lower(a.headline||' '||coalesce(a.description,'')),lower(k.keyword))>0)
 from public.articles a
 left join public.editorial_assignments e on e.article_id=a.id
 left join public.saved_articles s on s.article_id=a.id and s.user_id=auth.uid()
 left join public.article_preferences p on p.article_id=a.id and p.user_id=auth.uid()
 where (coalesce(p.hidden,false) = (view_name='hidden'))
   and (search_text='' or a.headline ilike '%'||replace(replace(replace(search_text,chr(92),chr(92)||chr(92)),'%',chr(92)||'%'),'_',chr(92)||'_')||'%')
   and (cardinality(sources)=0 or a.source_id=any(sources))
   and (section='' or a.category=section) and (lang='' or a.language=lang)
   and (after_time is null or (case when before_time is not null and a.published_at is null and a.publication_day is not null then a.publication_day::timestamp at time zone 'Asia/Dhaka' else a.sort_at end)>=after_time)
   and (before_time is null or (case when a.published_at is null and a.publication_day is not null then a.publication_day::timestamp at time zone 'Asia/Dhaka' else a.sort_at end)<before_time)
   and (story_status='' or coalesce(e.status,'New')=story_status)
   and (assignee is null or e.assigned_to=assignee)
   and (view_name<>'saved' or s.article_id is not null)
   and (view_name<>'breaking' or e.breaking)
   and (view_name<>'trending' or exists(select 1 from public.editorial_activity x where x.article_id=a.id and x.happened_at>=now()-interval '24 hours' group by x.article_id having count(distinct x.user_id)>=2))
   and (cursor_time is null or (a.sort_at,a.id)<(cursor_time,cursor_id))
 order by a.sort_at desc,a.id desc limit 30
$$;

create function public.related(story bigint) returns table(id bigint,source_id text,headline text,url text)
language sql stable set search_path='' as $$
 select a.id,a.source_id,a.headline,a.url
 from public.articles ref join public.articles a on a.id<>ref.id and a.source_id<>ref.source_id
   and a.sort_at between ref.sort_at-interval '18 hours' and ref.sort_at+interval '18 hours'
   and a.category=ref.category
 where ref.id=story and extensions.similarity(lower(a.headline),lower(ref.headline))>=0.45
 order by extensions.similarity(lower(a.headline),lower(ref.headline)) desc limit 6
$$;

create function public.keyword_alerts(since_time timestamptz) returns table(headline text,keyword text)
language sql stable set search_path='' as $$
 select a.headline,k.keyword from public.articles a join public.monitored_keywords k
   on strpos(lower(a.headline||' '||coalesce(a.description,'')),lower(k.keyword))>0
 where a.collected_at>=since_time order by a.collected_at desc limit 3
$$;

create function public.metrics() returns jsonb language sql stable set search_path='' as $$
 with today as (select * from public.articles where collected_at >= date_trunc('day',now() at time zone 'Asia/Dhaka') at time zone 'Asia/Dhaka')
 select jsonb_build_object(
  'today',(select count(*) from today),
  'hour',(select count(*) from public.articles where collected_at>=now()-interval '1 hour'),
  'active',(select count(*) from public.news_sources where enabled and method<>'Adapter required'),
  'saved',(select count(*) from public.saved_articles),
  'selected',(select count(*) from public.editorial_assignments where status='Selected'),
  'published',(select count(*) from public.editorial_assignments where status='Published'),
  'last',(select max(last_success) from public.news_sources),
  'sources',(select coalesce(jsonb_object_agg(source_id,n),'{}') from (select source_id,count(*) n from today group by source_id) t),
  'categories',(select coalesce(jsonb_object_agg(category,n),'{}') from (select category,count(*) n from today group by category) t),
  'team',(select coalesce(jsonb_object_agg(user_id,n),'{}') from (select user_id,count(*) n from public.editorial_activity where user_id is not null and happened_at>=now()-interval '7 days' group by user_id) t)
 )
$$;

create function public.request_refresh() returns boolean language plpgsql security definer set search_path='' as $$
begin
  if not public.is_member() then raise exception 'Team access required'; end if;
  update public.settings set refresh_requested_at=now()
  where id=1 and coalesce(refresh_requested_at,'-infinity')<now()-interval '10 minutes';
  return found;
end $$;

create function public.claim_collection(force_run boolean default false) returns uuid language sql security definer set search_path='' as $$
 update public.settings set lease_until=now()+interval '9 minutes',lease_token=gen_random_uuid(),last_run=now()
 where id=1 and lease_until<now() and (force_run or last_run is null
   or last_run+make_interval(mins=>interval_minutes)<=now()+interval '4 minutes'
   or refresh_requested_at>last_run)
 returning lease_token
$$;
create function public.finish_collection(token uuid) returns void language sql security definer set search_path='' as $$
 update public.settings set lease_until='-infinity',lease_token=null where id=1 and lease_token=token
$$;
create function public.ingest(source_key text, batch jsonb) returns integer language plpgsql security definer set search_path='' as $$
declare a record; existing bigint; inserted integer:=0; cutoff timestamptz;
begin
  perform pg_advisory_xact_lock(hashtextextended(source_key,0));
  select now()-make_interval(days=>retention_days) into cutoff from public.settings where id=1;
  for a in select * from jsonb_to_recordset(batch) as x(url text, external_id text, headline text, description text,
    image_url text, category text, language text, published_at timestamptz, publication_day date, source_updated_at timestamptz,
    discovery_url text, discovery_version timestamptz)
  loop
    select id into existing from public.articles where source_id=source_key
      and (url=a.url or external_id=a.external_id) order by (url=a.url) desc limit 1;
    if existing is null and coalesce(a.published_at,a.publication_day::timestamp at time zone 'Asia/Dhaka',now())<cutoff then
      continue;
    elsif existing is null then
      insert into public.articles(source_id,url,external_id,headline,description,image_url,category,language,published_at,publication_day,source_updated_at)
      values(source_key,a.url,a.external_id,a.headline,a.description,a.image_url,a.category,a.language,a.published_at,a.publication_day,a.source_updated_at);
      inserted:=inserted+1;
    else
      update public.articles set headline=a.headline,description=coalesce(a.description,description),
        image_url=coalesce(a.image_url,image_url),category=a.category,language=coalesce(a.language,language),
        published_at=coalesce(a.published_at,published_at),publication_day=coalesce(a.publication_day,publication_day),source_updated_at=greatest(a.source_updated_at,source_updated_at)
      where id=existing and (a.source_updated_at is null or source_updated_at is null or a.source_updated_at>=source_updated_at)
      and (headline,description,image_url,category,language,published_at,publication_day,source_updated_at) is distinct from
        (a.headline,coalesce(a.description,description),coalesce(a.image_url,image_url),a.category,coalesce(a.language,language),
         coalesce(a.published_at,published_at),coalesce(a.publication_day,publication_day),greatest(a.source_updated_at,source_updated_at));
    end if;
    if a.discovery_url is not null then
      insert into public.discovery_cache values(source_key,a.discovery_url,a.discovery_version)
      on conflict(source_id,url) do update set version=excluded.version;
    end if;
  end loop;
  return inserted;
end $$;
create function public.prune() returns void language plpgsql security definer set search_path='' as $$
begin
 delete from public.articles a where collected_at<now()-make_interval(days=>(select retention_days from public.settings where id=1))
   and not exists(select 1 from public.saved_articles s where s.article_id=a.id)
   and not exists(select 1 from public.editorial_assignments e where e.article_id=a.id and (e.status not in ('New','Rejected') or e.assigned_to is not null))
   and not exists(select 1 from public.article_notes n where n.article_id=a.id);
 delete from public.scraper_logs where attempted_at<now()-interval '14 days';
 delete from public.discovery_cache where version<now()-interval '3 days';
 delete from public.editorial_activity where happened_at<now()-interval '90 days';
end $$;

revoke execute on all functions in schema public from public, anon, authenticated;
grant execute on function public.is_member(), public.is_admin(),public.request_refresh(),public.team_role(uuid,text),public.update_story(bigint,text,text),public.metrics(),public.related(bigint),public.keyword_alerts(timestamptz),
 public.feed(text,text[],text,text,timestamptz,timestamptz,text,uuid,text,timestamptz,bigint) to authenticated;
grant execute on function public.claim_collection(boolean),public.finish_collection(uuid),public.ingest(text,jsonb),public.prune() to service_role;
grant all on all tables in schema public to service_role;
grant usage,select on all sequences in schema public to service_role,authenticated;
alter publication supabase_realtime add table public.articles, public.editorial_assignments, public.article_notes, public.news_sources;
