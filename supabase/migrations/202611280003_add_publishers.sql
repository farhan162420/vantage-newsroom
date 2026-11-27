insert into public.news_sources(id,name,website,method,enabled) values
 ('dbc','DBC News','https://dbcnews.tv/articles','Publisher links · BD News timestamps',true),
 ('rtv','RTV Online','https://rtvonline.com/all-news','Publisher publication metadata',true),
 ('tribune','Dhaka Tribune','https://www.dhakatribune.com/','News sitemap · RSS fallback',true),
 ('newage','New Age','https://www.newagebd.net/','Sitemap · publication metadata',true),
 ('channel24','Channel 24','https://www.channel24bd.tv/latest','Publisher links · BD News timestamps',true)
on conflict (id) do nothing;
