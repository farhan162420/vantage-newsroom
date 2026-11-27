create function public.newsroom_feed(
  search_text text default '', sources text[] default '{}', section text default '',
  lang text default '', after_time timestamptz default null, before_time timestamptz default null,
  story_status text default '', assignee uuid default null, view_name text default '',
  sort_mode text default 'newest', page_offset integer default 0, page_size integer default 30, archive boolean default false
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
 join public.news_sources ns on ns.id=a.source_id
 left join public.editorial_assignments e on e.article_id=a.id
 left join public.saved_articles s on s.article_id=a.id and s.user_id=auth.uid()
 left join public.article_preferences p on p.article_id=a.id and p.user_id=auth.uid()
 where (archive or a.published_at > now()-interval '24 hours' and a.published_at <= now())
   and (coalesce(p.hidden,false) = (view_name='hidden'))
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
 order by case when sort_mode='source-az' then lower(ns.name) end asc,
          case when sort_mode='source-za' then lower(ns.name) end desc,
          case when sort_mode='oldest' then a.sort_at end asc,
          a.sort_at desc, a.id desc
 offset greatest(0,page_offset) limit least(301,greatest(1,page_size))
$$;


create index articles_published_source on public.articles(published_at desc,source_id);

create function public.newsroom_source_counts() returns jsonb
language sql stable set search_path='' as $$
 select coalesce(jsonb_object_agg(source_id,n),'{}'::jsonb)
 from (select source_id,count(*) n from public.articles
 where published_at > now()-interval '24 hours' and published_at <= now()
 group by source_id) counts
$$;

create function public.newsroom_source_health() returns table(source_id text,last_items integer,latest_error text)
language sql stable set search_path='' as $$
 select s.id,l.items,left(regexp_replace(coalesce(l.error,s.error), 'https?://[^[:space:]]+', '[URL]', 'g'), 240)
 from public.news_sources s
 left join lateral (select items,error from public.scraper_logs where scraper_logs.source_id=s.id
 order by attempted_at desc,id desc limit 1) l on true
 where public.is_admin()
$$;

alter table public.settings drop constraint settings_interval_minutes_check;
alter table public.settings add constraint settings_interval_minutes_check check(interval_minutes between 5 and 1440);
alter table public.settings alter column interval_minutes set default 5;
update public.settings set interval_minutes=5 where id=1;

revoke all on function public.newsroom_feed(text,text[],text,text,timestamptz,timestamptz,text,uuid,text,text,integer,integer,boolean),
 public.newsroom_source_counts(), public.newsroom_source_health() from public, anon;
grant execute on function public.newsroom_feed(text,text[],text,text,timestamptz,timestamptz,text,uuid,text,text,integer,integer,boolean),
 public.newsroom_source_counts(), public.newsroom_source_health() to authenticated;
