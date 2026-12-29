# Performance work OPT-01

Numbers: [opt01_performance.json](../evaluation/opt01_performance.json), with the method. They are from one shared
development machine with the invented demonstration data: they compare before and after, and are no capacity figures.

| Measured | Before | After |
|---|---|---|
| Summary of one report | 1.20 s | 0.04 s |
| JavaScript sent for the first visit to Home | 842 KB | 260 KB |
| All fixed files sent for the first visit to Home | 1,095 KB | 443 KB |
| Fixed files asked for again at the second visit | 21 | 2 |
| Review list, first 25 entries | 240 KB (all) | 20 KB |
| Staff workspace, `detail=summary&page_size=25` | 205 KB | 19 KB |
| Sources waiting for review, `page_size=25` | 1,022 KB (all) | 23 KB |
| Home: its data in one answer (`/api/v1/me/home`) | 12 requests | 1 request, 36 KB, 0.15 s |
| Trends and Heart: all small charts (`/api/v1/me/trends`) | 12 requests | 1 request, 25 KB, 0.07 s |

Not reached: at most 200 KB of JavaScript on Home. What is left includes the chart library, which only a change of the
page removes. The number of requests of the pages falls only when the pages call the new addresses.

## What was changed

- **Compression** (`preventvital/core/staticfiles.py`): only files below `static/`, only gzip, kept in memory after the
  first request. Answers of the API and pages are never compressed (BREACH). A part of a file (`Range`) is not compressed.
- **Keeping**: files below `static/app/assets/` with the content hash in their name are kept for a year. Other fixed files
  are asked about before each use. Pages and `/api/v1` are `no-store`.
- **Report summary**: 85% of the time was a search in the medical library for each test, to make explanations that the
  summary does not show. Each value also read all of the person's results again, twice. Both are gone; the answers are
  identical (compared for every report of the demonstration). The explanation cards still search and are as fast as before.
- **Combined answers** (`preventvital/experience/combined.py`): each part asks the release lock of the single route and
  then runs that route's own view.
- **Lists**: `page` with `page_size` (at most 100). Review list: `state`, `kind`, `topic`, `assigned=me`, `q`,
  `sort=urgent`, and `display_title`. Staff workspace: also `detail=summary`. Without these, answers are as before.

## Database connections

One web process holds at most 20 connections: 5 kept open and 15 more (`preventvital/core/admission.py` gives 7 places to
requests and 2 to the chats). A connection is checked before use, replaced after 30 minutes, waited for at most 10
seconds, and a new one is given up after 5 seconds. `GUNICORN_THREADS` (4) and `WEB_CONCURRENCY` (1) stay below this.
The database must allow 20 for each web process of each instance, about 5 for worker, maintenance and commands, and 10 in
reserve: 55 for two instances with one web process each.

When no connection can be had, the API answers 503 with `Retry-After: 30`; the chat still answers an emergency, and the
pages themselves need no connection (`tests/integration/test_pool_exhaustion.py`). A request that needs several database
steps may wait 10 seconds for each before that answer. No test was made with two real instances or a connection pooler.
