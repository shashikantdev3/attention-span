# Attention Span

**Today's AI news, traced back to its roots.**

A daily AI news bulletin with a memory. Every story is tagged with the same index as a source-checked history of AI
from 1943 to today, a glossary with lineage, the labs and the people behind it. It runs twice a day on a laptop
and publishes as a static site on GitHub Pages.

- **Today**: the last 24 hours, picked, summarised from the sources, with a "like I'm 5" line for each story.
- **Timeline**: 103 moments from 1943 to 2026 in seven eras. 91 dates are machine-checked against arXiv, Crossref or the source page.
- **Concepts**: 97 terms as an A to Z index, each with its layer in the AI stack, a plain definition and what it evolved from and led to.
- **Labs**: one page per lab with its dated releases and news.
- **Attention Heads**: what 51 people who shape AI posted in the last 7 days, quoted in full, each with a plain
  "What it means" note and a "Most active this week" board. Free sources only: Bluesky's public API and X links you paste.
- **Context Window**: X posts worth reading, picked by an editor each evening and shown through X's own embedded post,
  each with "What it means". A Hall of fame keeps the posts that changed the field. Nothing is scraped from X.
- **Dropout**: major outages and breaches at the services people build on (Azure, Microsoft 365, AWS, Google Cloud,
  Cloudflare, GitHub, Terraform and HashiCorp, OpenAI, Claude): what broke, for how long, why, whether it is fixed and what
  to do. Facts come from official status pages first. It is a twice-daily record, not a live alarm.
- **Week in Review**: the stories that mattered most each week, the themes, the labs and the most active voices,
  with a one-click plain-text summary to share.
- **People**: ten people who shape the field, with their history and news mentions.
- **Stack map**: nine layers from math and neurons to data and BI.

## The index

Every record (news story, history entry, concept, person) uses the same tags, so each section is a filter over one dataset.

| Tag | Values |
| --- | --- |
| Type | paper, model, product, event, person, concept |
| Lab | OpenAI, Anthropic, Google and DeepMind, Microsoft and GitHub, Meta, Mistral, DeepSeek, Qwen, NVIDIA, IBM, Stability, SSI, academia, governments, others |
| Era | Foundations (1943 to 1969), Winters and expert systems (1970 to 1992), Statistical learning (1993 to 2011), Deep learning (2012 to 2016), Transformers and scale (2017 to 2021), Generative boom (2022 to 2023), Agents and reasoning (2024 to now) |
| Layer | Math and neurons, Learning methods, Architectures, Models, Training and alignment, Building with AI, Evaluation and safety, Infrastructure, Data and BI |
| Lineage | each concept's `evolved_from`; `led_to` is computed so the two directions never disagree |

## How a nightly edition is made

1. **Collect** the last 24 hours from 40 sources (`pipeline/sources.json`): official blogs of OpenAI, Anthropic
   (news, research and the Frontier Red Team), Google, DeepMind, Microsoft, Azure AI Foundry, GitHub, Meta, Mistral,
   Qwen, NVIDIA and Hugging Face; the Power BI and Fabric blogs; feature releases of the tools builders use every day
   (Claude Code, Codex CLI, Ollama and vLLM); Hacker News; Hugging Face daily papers and trending models; new GitHub
   repos; tech press (TechCrunch, The Verge, Ars Technica, VentureBeat, MIT Technology Review, The Decoder, GeekWire, Techmeme);
   the Latent Space AINews digest; the personal blogs of the people tracked; and your own `state/inbox.txt`.
   Release feeds keep only stable feature releases, so a patch or a release candidate never becomes a story.
2. **Group** duplicates into stories (TF-IDF similarity, pure Python). The number of independent sources is the buzz signal.
3. **Edit**: one call to Gemini Flash picks up to 12 stories that matter to builders (Claude Sonnet if both Flash
   models are busy, then Flash-Lite). Before that, code gives every story a signal score from 0 to 100
   (`pipeline/signals.py`): Hacker News points and comments, a "heated debate" flag when comments are high relative
   to points, independent sources, a lab's own post, a company leader (CEO, CTO, founder) and "industry shift" wording
   (memo, manifesto, layoffs, hiring, interviews and so on). The editor sees the score and its reasons. Rules in code
   then always include a major lab's own announcement with a strong signal, add up to 3 stories scoring 60 or more
   that the editor left out, and spotlight a picked story scoring 65 or more that is about an industry shift (never
   a Launch HN or Show HN post).
4. **Write** each story only from its fetched source text (Gemini Flash-Lite).
5. **Fact-check** with a different model family (Claude Sonnet, falling back to Groq gpt-oss-120b) and with code:
   every number must appear in the sources. A failing story is rewritten once, then dropped.
6. **Save** to cumulative JSON in `docs/data/editions/`. Nothing is deleted.
7. **Attention Heads**: read the new public Bluesky posts of the people in `seed/heads.py`, plus any links in
   `state/heads_inbox.txt`; keep the posts about AI or data; write a short note on each from the post alone; check every
   note with a second model and every number with code. Saved to `docs/data/heads.json`. A failure here never stops the edition.

**Editions without the pipeline.** Every edition since 23 November 2026 was researched on the web by an AI assistant and
added with `tools/manual_edition.py` (notes on posts with `tools/manual_heads.py`). They skip the second-model check in
steps 5 and 7; code still checks dates, links and format. The site says so on each story page.

Free tiers used: Gemini (Flash for the editor, Flash-Lite for writing) and Groq. A night uses about 25 to 40 calls.
Claude (prepaid credits) checks the facts and stands in for the editor when Gemini is busy, about $0.10 to $0.20 a night.
Attention Heads needs no extra keys: Bluesky's public API and X's embed service are free and open.
Answers are cached in `state/cache/`, so an interrupted run can resume without spending quota twice.

## Setup (once)

```
pip install -r requirements.txt
```

Create `.env` in the repo root (it is git-ignored). **One key is enough to start**; add more and each one becomes a fallback:

```
ANTHROPIC_API_KEY=your-claude-key      # best results; also needed for the missed-story search and the X post picks
OPENAI_API_KEY=your-openai-key         # works too: set OPENAI_MODEL to the model you want
OPENAI_MODEL=your-openai-model
GEMINI_API_KEY=your-gemini-key         # free tier
GROQ_API_KEY=your-groq-key             # free tier
OPENROUTER_API_KEY=your-openrouter-key # optional: the headline honesty check below
```

Which model does what:

- **Twice-daily run** (`tools/twice_daily.py`): Claude Sonnet picks and writes the stories, Claude Haiku writes the
  Context Window notes, and the free Gemini and Groq models are the fallbacks.
- **Plain run** (`python run_daily.py`): writing starts on the free Gemini and Groq tiers; the fact-checker uses Claude first.
- Any step can be changed in `.env`, for example `LLM_CHAIN_WRITER=openai:your-model,gemini:gemini-3.5-flash-lite`.
- If a key is missing or its credits run out, the run moves on to the next model in the chain by itself.
  Each run's log shows how many paid tokens it used.

## Every night

```
python run_daily.py
```

It takes about 4 to 8 minutes. If it stops part way (network drop), run `python run_daily.py --resume`.
Then read the report in `state/reports/<date>.md`. To publish:

```
git add docs state
git commit -m "Edition 2026-10-08"
git push
```

By default it looks back to the previous edition (at least 24 hours, at most 72), so a missed night is caught up
automatically. A run before 06:00 is filed under the day that just ended.

Options: `--hours 48` to set the look-back yourself, `--max 12` stories, `--date 2026-10-09` to set the edition date,
`--dry-run` to test without writing.

### Run it automatically every night (Windows)

```
powershell -ExecutionPolicy Bypass -File tools\schedule_nightly.ps1
```

This registers a Task Scheduler job that runs `tools\nightly.bat` at 23:45 each night. If the laptop is asleep at
23:45, it runs when the laptop wakes. It writes the edition and appends to `state\reports\nightly.log`, but never
commits or pushes. Change the end date at the top of the script. To remove it:
`Unregister-ScheduledTask -TaskName "Attention Span nightly" -Confirm:$false`

**Add X posts to the Context Window**: X posts are never fetched or scraped. You pick them while reading X and paste
the links:

```
python tools/add_posts.py                 # paste anything (a WhatsApp chat works), then Ctrl+Z and Enter
python tools/add_posts.py --classic "coined vibe coding" https://x.com/karpathy/status/1886192184808149383
python run_daily.py --heads-only          # publish them now instead of waiting for the night run
```

Links can carry timestamps, text or `?s=20`; twitter.com and fxtwitter.com links are cleaned to x.com. Only posts by the
accounts in `seed/heads.py` (51 people and 32 official accounts) are used. Each post is read through X's official embed
service, gets a fact-checked "What it means" note, and is shown on the site through X's embedded-post widget.
Once a week every X post is checked again; a post its author deleted is removed. `--classic` puts a post in the Hall of fame.

**Add a story the nightly run missed to a past edition**: `python tools/add_story.py URL --date 2026-10-10 --rank 2`.
Put the maker's own post first. It goes through the same writer and fact-checker, and is marked as added by the editor.

**Add a link the feeds missed** (for example an X post): put it in `state/inbox.txt`, one per line, as `URL | short note`.

**Approve new glossary terms** proposed by the writer: `python tools/review_terms.py`, then `python seed/build_seed.py`.

## Twice a day, automatically (Windows)

`tools/twice_daily.py` does a whole update for everything published since its last run:

1. builds the edition of each day in the window, or extends it if it already exists (old stories keep their places, repeats are dropped)
2. asks Claude with web search for important stories the feeds missed and adds them through the writer and fact-checker
3. finds X posts through public newsletters and Techmeme, checks each through X's official oEmbed endpoint, and adds posts by people on the roster to the Context Window (others are listed for you to decide)
4. scans the changes against a private blocklist kept outside the repo (`BLOCKLIST_FILE` in `.env`)
5. writes the git commands to `state/tmp/publish/PUBLISH.md`, shows a Windows notification and opens the report

It never commits or pushes. Claude (`ANTHROPIC_API_KEY`) goes first for picking, writing and notes; Gemini and Groq stay as fallbacks.

Register it once (PowerShell, from the repo folder):

```
powershell -ExecutionPolicy Bypass -File tools\schedule_twice_daily.ps1
```

It runs at **06:30 and 18:30 IST**. 06:30 IST is 8 PM ET / 5 PM PT the evening before, so the whole US working day is in when India wakes up. 18:30 IST is 8 AM ET / 5 AM PT, so Asia and Europe's day is in when the US wakes up. `python tools/twice_daily.py --plan` prints the window and the days it would touch, without changing anything.

## Research helpers (missed stories and X posts)

Two optional tools for days when the feeds miss things. Neither publishes anything.

- `python tools/harvest_x.py --since 2026-11-01T00:00Z --until 2026-11-03T12:00Z` reads public AI newsletters and digests
  (latent.space AINews, Another Daily AI Newsletter, digg.com/ai, Simon Willison, Techmeme) and lists the X post links they
  publish, with the text around each link. It never requests x.com or twitter.com. If ANTHROPIC_API_KEY is set, Claude picks
  the notable posts from that list. Chosen links still go through X's official oEmbed check before they appear on the site.
- `python tools/research.py --since ... --until ... --focus news` asks Claude, with the API's web search tool, for important
  stories in a window. x.com and twitter.com are blocked domains for the search. Each call is capped (`--searches`, default 8)
  and prints its cost (about $0.60 for 8 searches with Sonnet).

Output goes to `state/research/` (git-ignored).

## Headline honesty check (decision model)

```
python tools/check_headlines.py                  # the latest edition
python tools/check_headlines.py --all            # every edition so far
python tools/check_headlines.py --headline "..." --text "..." --original "..."
```

A decision model answers typed questions with probabilities instead of writing text, in one short call.
This uses Microsoft-Decision-1 through OpenRouter to ask three questions about every headline: is each claim backed
by our fact-checked summary (yes or no), is our wording the same, stronger or weaker than the publisher's headline,
and how much hype it has (0 to 4). Flagged headlines go to `state/reports/headline_honesty_<date>.md` for a person
to reread; every answer is kept in `state/reports/headline_honesty.json`. One check costs about $0.00002.
Use `--model` to try another decision model, for example TypeSafe's Jev.

## Dropout: outages and breaches

`docs/data/outages.json` holds the log, newest first; `tools/outages.py` keeps it.

```
python tools/outages.py collect            # reads the public status feeds, closes entries that were fixed,
                                           # writes new major incidents to state/tmp/outages_pending.json
python tools/outages.py apply --file x.json  # adds or updates entries written from those records
python tools/outages.py check              # fields, dates, causes and sources; must report 0 errors
python tools/bundle_data.py                # rebuilds the page, docs/dropout.html and the offline copy
```

- **What gets in:** incidents the company itself rates major or critical, or that the press reported widely. Blips that hit
  one model or one small feature stay out (their ids go to `state/outages_skipped.json`), so this is not a full count.
- **Cause:** technical fault, bad update or change, overload, breach, attack, a service it relies on, or not disclosed. A cause is
  given only when the company or a named report gives one.
- **Feeds:** Cloudflare, GitHub, HashiCorp, OpenAI and Claude (status page API), Google Cloud (JSON) and AWS (JSON, without
  severity). Azure and Microsoft 365 have no usable feed of past incidents, so those come from Azure's incident history
  page and from press reports.

## Pages for search engines

The site is one JavaScript page, which search engines read poorly, so every bundle step also writes plain HTML pages:
`docs/s/` (stories), `docs/e/` (editions), `docs/w/` (weeks), `docs/c/` (concepts), plus `docs/sitemap.xml`,
`docs/robots.txt` and `docs/feed.xml` (RSS). Set `SITE_URL` in `.env` if the site address changes. After the first
publish, add the sitemap in Google Search Console: `https://shashikantdev3.github.io/attention-span/sitemap.xml`.

## Editing the history and glossary

The seed lives in `seed/` as Python lists: `timeline.py`, `concepts.py`, `people.py`, `taxonomy.py`.
After any edit:

```
python tools/verify_seed.py     # checks every date and link (takes about 5 minutes)
python seed/build_seed.py       # validates references and writes docs/data
```

`build_seed.py` refuses to build if a reference is broken, a lineage loops, a date is malformed or text contains an em dash.

## View the site locally

```
python -m http.server -d docs 8000
```

Open http://localhost:8000. On GitHub: Settings, Pages, deploy from branch `main`, folder `/docs`.

## Run your own or contribute

The code is MIT-licensed, so anyone can fork it, change it and run their own digest, including for work.

1. Fork the repo and clone your fork.
2. `pip install -r requirements.txt`, then create `.env` with at least one key (see Setup).
3. Edit the sources in `pipeline/sources.json` and the people in `seed/heads.py` to fit your topic.
4. Run `python run_daily.py` once, then `tools/twice_daily.py` (or `tools\schedule_twice_daily.ps1` on Windows) to keep it going.
5. Turn on GitHub Pages for the `docs/` folder of your fork.

Ideas and fixes are welcome as issues or pull requests: new sources, other model providers, better fact-checking,
new pages. See [CONTRIBUTING.md](CONTRIBUTING.md). The data and written content stay under CC BY-NC 4.0 (below),
so a fork should build its own editions rather than republish these ones commercially.

## Data and licence

All data is plain JSON in `docs/data/`.

- **Code**: [MIT](LICENSE). Use it for anything, including commercial work.
- **Data and written content**: [CC BY-NC 4.0](LICENSE-DATA.md). Free for non-commercial use with credit:
  "Attention Span by Shashikant, CC BY-NC 4.0".
- **Commercial use of the data**: needs permission, see [COMMERCIAL.md](COMMERCIAL.md).
- Linked articles and papers belong to their publishers and are not covered by either licence.

Built by [Shashikant](https://github.com/shashikantdev3). To learn how the things in the news are built, take the free
[DevWithData AI engineering course](https://devwithdata.com/): Python, LLMs, RAG, agents, MCP and evals.
