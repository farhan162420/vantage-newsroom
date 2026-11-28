# Vantage Newsroom

Vantage is an invite-only editorial dashboard for monitoring Bangladeshi news. A cloud job fetches the publishers, PostgreSQL stores metadata and editorial state, and the React dashboard subscribes to database changes. Collection runs independently of the dashboard and your computer. Headlines, notes, profiles and the status of assignments are accessible only to newsroom members.

## What runs where

| Component | Service | Files |
| --- | --- | --- |
| Dashboard | Cloudflare Pages Free, Node 24, Vite, React and TypeScript | `src/`, `public/_headers` |
| Accounts and storage | Supabase Free, PostgreSQL, Auth and Realtime | `supabase/migrations/` |
| Collection | Python 3.12 on a standard GitHub-hosted Linux runner | `collector/`, `.github/workflows/collect.yml` |
| Checks | PostgreSQL via PGlite and Python fixtures | `tests/`, `.github/workflows/verify.yml` |

## 1. Create the source repository

1. Create a GitHub repository named `vantage-newsroom` with the **Public** visibility you authorized. Use an empty repository. The development code and workflow logs will be public. Team accounts, articles, assignments, notes and secrets belong in Supabase or GitHub encrypted secrets.
2. In a terminal opened in the extracted project folder, run the commands below. Replace `YOUR-OWNER` with your GitHub user or organization. If using GitHub Desktop, add the folder as a local repository and use **Publish repository** with the approved visibility. Preserve hidden files and folders when copying the project.

```sh
git init -b main
git add .
git commit -m "Add Vantage Newsroom"
git remote add origin https://github.com/YOUR-OWNER/vantage-newsroom.git
git push -u origin main
```

## 2. Create and initialize the Supabase project

1. In a Supabase organization on the Free plan, create a project named **Vantage Newsroom**. Choose a region near the editors. Save the database password in your password manager.
2. Open **SQL Editor → New query**. Paste the entire `supabase/migrations/202611280001_newsroom.sql` file and run it once on the new project. It creates the tables, policies, five registered publishers and Realtime publication entries. For subsequent changes, use a new versioned migration and apply it with the [Supabase CLI](https://supabase.com/docs/guides/local-development).
3. In **Authentication → Sign In / Providers**, keep email and password enabled and disable public signup. For a password reset, configure email delivery and redirect URLs. On the free built-in SMTP service, email delivery is restricted. For an initial team of four, the manual account path below works without SMTP. Use your organization’s SMTP only if you already have suitable access. [Supabase SMTP restrictions](https://supabase.com/docs/guides/auth/auth-smtp)
4. In **Connect** or **Project Settings → API Keys**, copy the project URL and publishable key. Use those for the browser. In **Legacy API keys**, copy the `service_role` JWT directly to the GitHub Actions secret described below. Keep the service role key and database password out of the repository, browser build, chat, screenshots and logs.

## 3. Create the administrator and invite editors

1. In **Authentication → Users → Add user**, create the administrator with a strong temporary password and confirm the account. Copy the UUID from the user record.
2. In SQL Editor, add the profile below, replacing the UUID and name. A signed-in account receives newsroom access only when its profile exists.

```sql
insert into public.profiles(id,name,role)
values ('00000000-0000-0000-0000-000000000000','Your name','admin');
```

3. With email delivery configured, invite each editor from **Authentication → Users**, then add their UUID with role `editor`. The configured site URL should point to the dashboard so the invite opens its password setup screen.
4. If using the manual method, create each editor as in step 1 and exchange temporary credentials through your password manager or approved secure channel. An editor can change their password from dashboard Settings. Profile names and roles are visible to teammates. The application admin can change roles and remove newsroom access. Supabase project administrators create or revoke underlying Auth accounts.
5. When someone leaves, remove their application access from **Settings → Team members**, and revoke or remove the Auth account in Supabase.

## 4. Start cloud collection

1. Open the repository’s **Settings → Secrets and variables → Actions → New repository secret**. Add `SUPABASE_SERVICE_ROLE_KEY` using the service role JWT from step 2. The workflow uses Vantage’s public production project URL directly. If deploying a copy against a different Supabase project, update `SUPABASE_URL` in `.github/workflows/collect.yml` before configuring that project’s service role key.
2. In **Actions → Collect news**, enable the workflow if GitHub prompts you. Select **Run workflow** for the first run. Open the job to see which publishers succeeded. Open the Supabase `news_sources` table to see timestamps and errors.
3. Enable additional publishers in the dashboard only when their terms or written permission cover Vantage’s newsroom use. Four sources with explicit commercial-use restrictions ship disabled. A published sitemap describes a discovery endpoint. Publisher permissions govern production use.
4. The workflow runs on the default branch every five minutes at :03, :08, :13 and subsequent five-minute slots. GitHub can delay or drop scheduled runs under load and automatically disables schedules in public repositories after 60 days of repository inactivity. Inspect the workflow regularly, particularly if newsroom source status turns stale. GitHub Actions is a target cadence service without a five-minute uptime guarantee. [GitHub scheduling documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
5. **Request collection** queues a shared, rate-limited request for the next scheduled tick, including when the administrator has set a longer interval. **Run workflow** is the immediate operator action. The database lease and the GitHub concurrency group prevent collector overlap.

## 5. Deploy the frontend

1. In Cloudflare, open **Workers & Pages → Create application → Pages → Import an existing Git repository**. Connect the public source repository. Select `main`.
2. Set the build command to `npm run build` and the output directory to `dist`. Set `NODE_VERSION` to `24`. Cloudflare installs the npm dependencies from the lockfile.
3. Add build environment variables `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`. These are shipped to the browser. Add the same variables to Preview only if previews should access that Supabase project.
4. Deploy. Cloudflare will return the shared `pages.dev` URL. In Supabase **Authentication → URL Configuration**, enter that exact URL as the **Site URL**, and allow it as a redirect URL. Use the same HTTPS URL for all four editors.
5. Verify in a private window that the URL opens the sign-in page. Sign in with the administrator and an editor from two browser sessions. Select a story as one user and verify the other session sees the update and selector. Confirm an outsider cannot query stories and a new article appears or queues at the top without scrolling the page. Close both browsers, wait for the next Actions run, and confirm the publisher timestamps advanced. A local build or healthy first run alone does not verify ongoing unattended deployment.

## 6. Publisher research and operating policy

Probes performed on 28 November 2026 Bangladesh time. Robots rules apply to every outbound fetch. The collector uses a named user agent, respects the publisher’s crawl delay, applies bounded exponential retry for transient request failures, and stops a source’s fetch loop on access restrictions or rate limiting. It follows same-publisher HTTPS redirects only. Responses are size limited. Collection stores metadata and URLs, with no article bodies and no downloads of article images. The browser can load remote thumbnails that publishers make available.

| Publisher | Observed format and choice | Production availability |
| --- | --- | --- |
| The Business Standard | [RSS](https://www.tbsnews.net/rss.xml) was stale. The [sitemap index](https://www.tbsnews.net/sitemap.xml) has rolling XML partitions with modification times. The newest partition and article metadata supply headlines, short descriptions and publication times across categories, including categories also exposed by the [latest page](https://www.tbsnews.net/latest). The [robots file](https://www.tbsnews.net/robots.txt) asks for a 10-second crawl delay. | Enabled for metadata discovery. Review permission for any broader reuse. |
| The Daily Star | [Main RSS](https://www.thedailystar.net/rss.xml) and [front-page RSS](https://www.thedailystar.net/frontpage/rss.xml) were stale. The [sitemap index](https://www.thedailystar.net/sitemap.xml) and article metadata were current. The [top news page](https://www.thedailystar.net/top-news) shows current articles across categories. Article pages may give only a publication date, plus a separate update time. | Disabled pending permission under its [commercial-use copyright notice](https://www.thedailystar.net/todays-news). |
| The Daily Waadaa | Its [robots file](https://www.dailywaadaa.com/robots.txt) advertises a [news sitemap](https://www.dailywaadaa.com/news_sitemap.xml) with headlines, language and publication times. Section paths and sitemap keywords help map categories. | Disabled pending permission under its [terms](https://www.dailywaadaa.com/terms-of-use). |
| Prothom Alo | The [news sitemap](https://www.prothomalo.com/news_sitemap.xml) advertised in [robots.txt](https://www.prothomalo.com/robots.txt) provides Bengali headlines, publication times, images and section paths. Article slugs are stable identifiers. | Disabled pending permission under its [terms](https://www.prothomalo.com/terms). |
| Ittefaq | Its [robots file](https://www.ittefaq.com.bd/robots.txt) advertises a hyphenated [news sitemap](https://www.ittefaq.com.bd/news-sitemap.xml). It provides Bengali headlines, numeric identifiers, section paths, and timestamps with an explicit UTC offset. | Disabled pending permission under its [terms](https://www.ittefaq.com.bd/terms/). |

### Verified fallbacks

| Publisher | RSS fallback observed | Current production position |
| --- | --- | --- |
| The Business Standard | [Bangladesh](https://www.tbsnews.net/bangladesh/rss.xml), [World](https://www.tbsnews.net/world/rss.xml), [Economy](https://www.tbsnews.net/economy/rss.xml), [Sports](https://www.tbsnews.net/sports/rss.xml) | Sitemap and article metadata are primary. The four section feeds are used when primary collection fails transiently. The older site-wide feed is excluded. |
| The Daily Star | [News](https://www.thedailystar.net/news/rss.xml), [Top News](https://www.thedailystar.net/top-news/rss.xml) | The two feeds supply precise publication times for matching URLs and additional recent entries once use is authorized. The site-wide RSS feed was stale. |
| Daily Waadaa | [RSS](https://www.dailywaadaa.com/feed) | Current secondary feed behind the news sitemap. Production use needs authorization. |
| Prothom Alo | [RSS](https://www.prothomalo.com/feed) | Current secondary feed behind the news sitemap. Its terms expressly cover RSS and restrict use to non-commercial purposes. |
| Ittefaq | [BD News source listing](https://bd-news.com/source/ittefaq/) | The personal production deployment uses the BD News listing because the GitHub runner cannot retrieve Ittefaq’s robots.txt. Source attribution and article links remain Ittefaq; only listing metadata is imported. |

For approved third-party or publisher syndication, set the GitHub Actions repository secret `VANTAGE_SYNDICATION_FEEDS` to a JSON mapping from publisher IDs to arrays of authorized HTTPS RSS 2.0 URLs. Then enable the relevant source in the administrator panel. When configured, the collector for that publisher uses the approved feeds exclusively. An indexed result must carry the original publisher URL and a timezone-aware publication date within 24 hours. This path stores only headline, link, publication time and publisher attribution plus inferred category/language. It does not import images or article text.

The [Google News](https://news.google.com/) RSS samples for all five publishers used Google redirect URLs in place of original story links. [GDELT DOC API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) requests failed in the execution environment. Its article list timestamp is a discovery time, so it is insufficient for the rolling feed. These indexes are discovery leads and are not production inputs. Robots, access denials and rate limits stop follow-up requests to the publisher rather than triggering an alternate route around the restriction.

For a restricted publisher, ask for an authorized RSS feed, sitemap or licensing arrangement for internal editorial monitoring. If a publisher offers a different endpoint under permission, update its adapter and test it before enabling collection. English and Bengali are collected across sources. Sources that publish a separate edition on a different domain need a reviewed adapter for that domain. Excerpts and image URLs are optional and omitted when the selected metadata source lacks them.

## 7. Operating the newsroom

- **All News** orders by publication timestamp, with collected time used and labeled where necessary. Date-only publication data is displayed separately. All displayed times use Asia/Dhaka. Search matches the original headline in Bengali or English. Filters combine source selections, category, time, calendar day, language, status and assignee.
- **Latest News** defaults to 24 hours. **Breaking News** requires an explicit administrator flag. **Viral and Trending** measures internal newsroom interest, defined as editorial actions by two distinct team members on a story during 24 hours.
- In **Story actions**, select coverage, assign a teammate, update status, and write notes. Bookmarks, hidden items and read state are personal. Editorial status, selector, assignments and notes are shared. The dashboard shows new batches immediately at the top of the unfiltered feed, or offers a new-articles button if you’re reading elsewhere.
- Use **Settings** to configure retention, the collection interval, keywords and browser alerts. Browser alerts need permission and an open tab. Keyword alerts use case-insensitive substring matching against the headline and available description. Email or push notifications while the tab is closed are outside the deployed browser workflow.
- **Analytics** shows counts by source and category for the current Dhaka day, activity by editor over seven days, and editorial totals. Saved count reflects the signed-in user’s bookmarks.
- The collector reconciles normalized canonical URLs and stable source IDs atomically. Similar headlines across publishers within 18 hours and a common category can appear in **Possibly related coverage**, preserving separate records and original links.
- Retention defaults to 30 days after first collection. Saved stories, selected stories, publications, assigned stories, stories with notes, and other active workflow items survive pruning. Scraper log history is kept 14 days and activity logs 90 days.

The main feed is limited to the rolling 24 hours based on the publisher’s timestamp. Date-only and missing timestamps are excluded from the live feed. The editorial archive remains available in the Saved, Selected, In Progress, Published and Hidden views. Source counts describe the live window. The dashboard refreshes every five minutes and updates in response to Supabase Realtime where available.

## 8. Testing and maintenance

Run the following from the project root on Node 24 and Python 3.12:

```sh
npm ci
npm test
npm run build
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m collector.run --probe
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` for the activation step. Live probes contact each publisher, make no database writes, and print only counts and example timestamps. Run one adapter with `python -m collector.run --probe --source star`, using one of `tbs`, `star`, `waadaa`, `alo` or `ittefaq`. For local dashboard development, copy `.env.example` to `.env.local`, fill only the two browser values, and run `npm run dev`. Add the localhost URL to Supabase Auth redirect allowlists if testing invite/reset locally.

When a source appears stale or reports errors, check the Actions log and **News Sources → Recent scraper errors**. If robots rules or publisher policy changed, disable the source. If XML layout changed, capture a permitted minimal fixture or write a synthetic structural equivalent, adapt parsing, run tests and a live probe, and push the fix. Keep consent records outside the public repository.

To register a new source:

1. Register the source URL in **News Sources**. It will have a generated identifier and a disabled **Adapter required** status.
2. Review terms and robots, locate the most current permitted RSS feed or news sitemap, and document the method. Write a module in `collector/adapters/` with `collect(known, maximum)` returning a list of normalized article dictionaries and a list of recoverable errors. Use the host-bound `Publisher` client in `collector/core.py`. Keep the origin fixed in code and review redirects, rate limits, freshness, identifiers and timezones.
3. Add the generated identifier and module function to `ADAPTERS` in `collector/run.py`. If using the discovery URL/version cache, extend the cache-loading branch for the adapter. Add tests and run a single-source probe before pushing.
4. After the workflow uses the new code, set the registered source’s method to the reviewed method in Supabase SQL Editor. Then enable it in **News Sources** and verify its first run. To retire a source, disable it to preserve existing editorial links.

## 9. Free-tier capacity

Checked on 28 November 2026 Bangladesh time against [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/), and [Supabase pricing](https://supabase.com/pricing).

- At 288 schedules per day, expect 8,640 runs per 30-day month and up to 43,200 source checks for five enabled sources. Three news sitemaps use one sitemap request per run, plus robots checks. The two sitemap-index adapters use an index, a partition and up to 16 metadata requests each per run, with a database cache that avoids fetching unchanged articles. A typical 1–3 billed runner minutes yields 8,640–25,920 minutes monthly. Standard GitHub-hosted runners in approved public repositories are free. A private repository with a 2,000-minute allowance cannot sustain that cadence. If moving private, set a longer cron interval and measure billed runtime before enabling it.
- Supabase Free advertises a 500 MB database and 5 GB of uncached egress, plus cached egress separately. Four accounts are well within the free MAU allowance. At 300–1,500 unique articles a day, 30 days holds 9,000–45,000 articles. At an estimated 3 KB per row including typical indexes this is roughly 27–135 MB plus logs, notes and preserved stories. Monitor actual usage under Supabase **Reports → Usage**. Per-client egress depends on editor browsing and Realtime activity.
- Cloudflare Pages Free allows 500 builds per month. Collection runs update Supabase and consume no Pages builds. Free-tier providers can pause inactive projects or change plan limits. No paid APIs are required.

## Deployment record

The current workspace verified the migration in a local PostgreSQL engine, the role and retention checks, the Python fixture tests, a production bundle build, and read-only live collection probes. Hosted authentication, GitHub scheduling, and a shared production URL require connected accounts and a provisioned Supabase project.

### Additional personal-newsroom sources

Dhaka Tribune uses its current news sitemap with RSS and BD News fallbacks. RTV Online and New Age read structured publication times from publisher pages listed in their archive or sitemap. DBC News uses the public endpoint behind its [latest articles page](https://dbcnews.tv/articles). The collector uses the publisher's Bengali relative times as estimates until the publisher supplies an absolute timestamp. Channel 24 uses timestamps shown by BD News for unambiguous headline matches, which can differ from the publisher's own time. Google redirect links, ambiguous matches, and undated entries are excluded from the rolling feed.
