insert into public.news_sources(id,name,website,method,enabled) values
 ('somoy','Somoy News','https://somoynews.com.bd/latest','BD News · original-link metadata',true)
on conflict (id) do nothing;
