# Tiger cub research

Researching the Tiger cub hedge funds: the firms founded by people who trained under
Julian Robertson at Tiger Management, and the "grand-cubs" founded by their alumni.

The goal is to understand how these investors actually pick stocks: who runs each firm,
what they look for, how they build a long/short book, and where to hear it in their own words.

This repo does two things:

1. **Automated profiles.** A scheduled job researches a few funds at a time on the web,
   fact-checks its own output, and saves a sourced profile per fund in `profiles/` and a
   readable write-up in `briefs/`.
2. **Research notes.** The sections below collect what has been learned so far and the best
   sources to read and watch.

## The Tiger family

```mermaid
flowchart LR
    T["<b>Julian Robertson</b><br/>Tiger Management"]

    T --> LP["<b>Lone Pine</b> · Steve Mandel<br/>now: Craver and Anne, co-CIOs"]
    T --> VK["<b>Viking Global</b> · Andreas Halvorsen<br/>now: Walsh, CIO; Mankodi, deputy CIO"]
    T --> MV["<b>Maverick</b> · Lee Ainslie<br/>now: Silver and Tykocinski, co-CIOs"]
    T --> CT["<b>Coatue</b> · Philippe Laffont<br/>Thomas Laffont leads privates"]
    T --> TG["<b>Tiger Global</b> · Chase Coleman<br/>Coleman leads all investing"]
    T --> DC["<b>Discovery</b> · Rob Citrone<br/>macro and EM"]
    T --> SF["<b>Steadfast</b> · Robert Pitts<br/>equity, about $10B"]
    T --> EG["<b>Egerton</b> · W. Bollinger<br/>European equity"]
    T --> DF["<b>Deerfield</b> · Arnold Snider<br/>healthcare"]
    T --> LS["<b>Light Street</b> · Glen Kacher<br/>tech long/short"]
    T --> PT["<b>Pantera</b> · Dan Morehead<br/>crypto"]
    T --> BR["<b>Blue Ridge</b> · John Griffin<br/>closed 2017"]
    T --> SH["<b>Shumway</b> · Chris Shumway<br/>family office since 2011"]
    T --> MX["<b>Matrix</b> · David Goel<br/>closed 2024"]
    T --> AR["<b>Archegos</b> · Bill Hwang<br/>failed 2021"]

    LP --> TY["<b>Tybourne</b> · Eashwar Krishnan<br/>2012, Asia"]
    VK --> D1["<b>D1 Capital</b> · Dan Sundheim<br/>2018"]
    VK --> AV["<b>Avantyr</b> · Ning Jin<br/>ex-Viking co-CIO, 2025"]
    VK --> AG["<b>Avala Global</b> · Divya Nettimi<br/>2022"]
    VK --> AN["<b>Anomaly</b> · Ben Jacobs<br/>2019"]
    CT --> SY["<b>Sylebra</b> · Fieler and Gibson<br/>2011"]
    TG --> AD["<b>Addition</b> · Lee Fixel<br/>2020"]
    TG --> SRS["<b>SRS</b> · Karthik Sarma<br/>2007"]
    BR --> AW["<b>Alpha Wave Global</b> · Rick Gerson<br/>2011"]
    SH --> TC["<b>Trend Capital</b> · Ashwin Vasan<br/>closed 2023"]

    classDef root fill:#ddf4ff,stroke:#0969da,stroke-width:2px,color:#1f2328
    classDef big fill:#dafbe1,stroke:#1a7f37,stroke-width:2px,color:#1f2328
    classDef active fill:#ffffff,stroke:#1a7f37,color:#1f2328
    classDef closed fill:#f6f8fa,stroke:#8c959f,color:#59636e,stroke-dasharray:4 3
    classDef failed fill:#ffebe9,stroke:#cf222e,stroke-width:2px,color:#1f2328
    class T root
    class LP,VK,MV,CT,TG big
    class DC,SF,EG,DF,LS,PT,TY,D1,AV,AG,AN,SY,AD,SRS,AW active
    class BR,SH,MX,TC closed
    class AR failed
```

Filled green: the five largest active cubs. Green outline: active. Grey dashed: closed. Red: failed.
The right-hand column shows grand-cubs, with the year each started.

Julian Robertson started Tiger Management in 1980 and closed it to outside money in 2000.
Tiger was an equity fund with a macro book alongside it. Most of the cubs kept only the equity
side: fundamental, single-stock long/short, with the short book meant to earn money and not
only to hedge.

### The largest active cubs

As of December 2026, from firm websites and press reports.

| Firm | Founder | Investment leadership now | Notes |
| --- | --- | --- | --- |
| Viking Global | Andreas Halvorsen (now CEO) | CIO Justin Walsh; Deputy CIO Previn Mankodi | About $55B. Ning Jin, co-CIO from 2017, left in 2024 to launch Avantyr |
| Lone Pine Capital | Stephen Mandel (stepped back about 2018) | Co-CIOs David Craver and Rahul Anne | About $20B, about 75% long-only. Kelly Granat, co-CIO until 2026, is leaving for Atreides |
| Maverick Capital | Lee Ainslie | Co-CIOs Ben Silver and David Tykocinski | Fundamental book supported by a quant research team |
| Coatue Management | Philippe Laffont | Philippe Laffont; Thomas Laffont leads private investing | Technology focus, large private book |
| Tiger Global Management | Chase Coleman | Coleman oversees all investing | Over $50B, public and venture |
| D1 Capital Partners | Dan Sundheim (ex-Viking) | Sundheim places almost all trades himself | About $25B, roughly two-thirds private |

### Other cubs

| Firm | Founder | Status |
| --- | --- | --- |
| Discovery Capital | Rob Citrone | Active; macro plus stocks |
| Steadfast Capital | Robert Pitts | Active |
| Blue Ridge Capital | John Griffin | Closed 2017 |
| Shumway Capital | Chris Shumway | Returned outside money in 2011; now a family office |
| Matrix Capital | David Goel | Closed 2024 |
| Archegos (earlier Tiger Asia) | Bill Hwang | Collapsed in 2021 under heavy leverage; the cautionary case |

### Grand-cubs

Funds started by alumni of the cubs. Founder and start year in brackets.

- **From Viking** (the most spin-offs): D1 (Dan Sundheim, 2018), Avala Global (Divya Nettimi, 2021),
  Anomaly (Ben Jacobs, 2019), Avantyr (Ning Jin, 2025), Junto (James Parsons), Voyager Global
  (Grant Wonders, 2021)
- **From Tiger Global:** Addition (Lee Fixel, 2020), SRS (Karthik Sarma, 2007), Cat Rock
  (Alexander Captain, 2015), Untitled (Neeraj Chandra, 2020)
- **From Lone Pine:** Tybourne (Eashwar Krishnan, 2012, Asia), White Elm (Matthew Iorio, 2007)
- **From Maverick:** Foxhaven (Mike Pausic, 2013), ROAM Global (Rishi Renjen, 2018),
  Tri Locum (Prashanth Jayaram, 2020)
- **From Coatue:** Sylebra (Jeff Fieler and Daniel Gibson, 2011)
- **From Blue Ridge:** Alpha Wave Global, formerly Falcon Edge (Rick Gerson, 2011), Slate Path
  (David Greenspan, 2012), Valiant (Chris Hansen, 2008)

The fullest public list is
[Wikipedia's list of Tiger cubs](https://en.wikipedia.org/wiki/List_of_Tiger_Cubs_(finance)).
Its status column can be out of date.

The funds this repo researches are in [`funds.txt`](funds.txt).

## What the cubs have in common

Patterns that repeat across their interviews, talks and letters:

- **Management is the first filter.** It is Robertson's first question, and Mandel traces most
  of his mistakes to misjudging the people. Judge management by past decisions and by what
  former colleagues say, not by answers in a meeting.
- **A different view from consensus on a few key drivers.** Know two or three drivers of a
  business better than anyone who is not an insider.
- **Primary research along the value chain.** Competitors, customers and suppliers before
  management.
- **A horizon of two to five years.** Laffont, Sundheim and Craver talk about three to five
  years; Ainslie two to three.
- **Analyse each industry on its own terms.** One valuation metric does not fit a technology
  company, a bank and a retailer.
- **Quality of growth, not only the rate.** Organic growth beats acquired growth.
- **Cheapness needs a reason to change.** A catalyst for longs; a misperception and a trigger
  for shorts.
- **Shorts are a different game.** Smaller positions, shorter holding periods, more
  event-driven. Typical targets: poor management, extreme overvaluation, an industry in decline.
- **The most common regret:** selling great companies too early, or passing on quality because
  of valuation.
- **Process discipline.** Rebuild the ideal portfolio regularly with no "holds", use
  checklists, and manage risk by theme, not line by line.

Where they differ: Maverick analyses every quarter against its own expectations, while Lone
Pine says it does not care about beats and misses and relies on a three-to-five-year view.
Maverick runs a balanced long/short book; Lone Pine keeps a smaller short book in industries
where value is being destroyed.

## Sources

### Watch

Video titles are as listed on YouTube. These are leads to watch, not yet summarised here.

| Who | Video |
| --- | --- |
| Julian Robertson | [OneWire Open Door interview](https://www.youtube.com/watch?v=apco3D5B_7A) |
| Julian Robertson | [CNBC full interview](https://www.youtube.com/watch?v=AsposEFoeCs) |
| Lee Ainslie (Maverick) | [Bloomberg Wealth with David Rubenstein](https://www.youtube.com/watch?v=Cial1pYv3EY) |
| Lee Ainslie (Maverick) | [OneWire Open Door interview](https://www.youtube.com/watch?v=KfZPQDmx3W4) |
| Lee Ainslie (Maverick) | [Why Maverick Capital still shorts stocks](https://www.youtube.com/watch?v=p5puriW4A2E) |
| Philippe Laffont (Coatue) | [Bloomberg Wealth with David Rubenstein](https://www.youtube.com/watch?v=VPWD0MpUBuM) |
| Philippe Laffont (Coatue) | [OneWire Open Door interview, part 1](https://www.youtube.com/watch?v=NaHV2z-roic) |
| Philippe Laffont (Coatue) | [CNBC Squawk Pod, June 2026](https://www.youtube.com/watch?v=ZTnyA6rFoFc) |
| Dan Sundheim (D1) | [Bloomberg Wealth with David Rubenstein](https://www.youtube.com/watch?v=j-uK-8Qqz2U) |
| Dan Sundheim (D1) | [Invest Like the Best with Patrick O'Shaughnessy](https://www.youtube.com/watch?v=mBtmTmCC0ZM) |

### Read

| Who | Source |
| --- | --- |
| Julian Robertson | [Graham & Doddsville interview, excerpted](https://acquirersmultiple.com/2017/01/julian-robertson-start-with-management-avoid-reits/) |
| Julian Robertson, John Griffin | [UVa investing symposium 2013, notes](https://www.marketfolly.com/2013/06/notes-from-virginia-investment.html) |
| Lee Ainslie | [McKinsey: Inside a hedge fund (2006)](https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/inside-a-hedge-fund-an-interview-with-the-managing-partner-of-maverick-capital) |
| Lee Ainslie | [Graham & Doddsville, Winter 2014](https://medium.com/graham-and-doddsville/lee-ainslie-no-holds-investing-da9d86106c5c) |
| Ben Silver, David Tykocinski (Maverick) | [Goldman Sachs: Maverick co-CIOs on finding the AI winners](https://www.goldmansachs.com/insights/goldman-sachs-exchanges/maverick-capital-co-cios-on-finding-the-ai-winners) |
| David Craver (Lone Pine) | [Goldman Sachs: Fundamentals Still Matter, transcript](https://www.goldmansachs.com/pdfs/insights/goldman-sachs-exchanges/fundamentals-still-matter-lone-pines-david-craver/transcript.pdf) |
| Kelly Granat (Lone Pine) | [Milken panel transcript, 2024](https://aletteraday.substack.com/p/letter-262-kelly-granat-2024) |
| Stephen Mandel (Lone Pine) | [Yale SOM event write-up, 2026](https://som.yale.edu/story/2026/food-finance-stephen-mandel-founder-lone-pine-capital-evolving-markets-and-building) |
| Andreas Halvorsen (Viking) | [Milken talk, summarised (2013)](https://www.marketfolly.com/2013/02/viking-globals-andreas-halvorsen-rare.html) |
| Dan Sundheim (D1) | [Cheeky Pint podcast transcript, 2025](https://cheekypint.substack.com/p/dan-sundheim-of-d1-capital-on-the) |
| Philippe Laffont (Coatue) | [OneWire interview, quoted (2013)](https://www.marketfolly.com/2013/07/coatues-philippe-laffont-on-investing.html) |
| Chase Coleman (Tiger Global) | [CNBC on his 20-year letter (2021)](https://www.cnbc.com/2021/03/17/hedge-fund-manager-chase-coleman-learned-from-these-investing-mistakes.html) |
| Rob Citrone (Discovery) | [Goldman Sachs Great Investors transcript, 2025](https://www.goldmansachs.com/pdfs/insights/goldman-sachs-exchanges/a-world-of-opportunity-rob-citrones-best-ideas/transcript.pdf) |
| John Griffin (Blue Ridge) | [Hedge fund analyst checklist from his UVa class](https://mebfaber.com/2011/01/20/hedge-fund-analyst-checklist/) |
| Chris Shumway | [Institutional Investor: Lessons from Shumway's shutdown (2011)](https://www.institutionalinvestor.com/article/2bsz8nnbw5wea2zxnf1fk/portfolio/lessons-from-shumways-shutdown) |
| Archegos | [ESMA: Leverage and derivatives, the case of Archegos (2022)](https://www.esma.europa.eu/sites/default/files/library/esma50-165-2096_leverage_and_derivatives_the_case_of_archegos.pdf) |

### Books and case studies

- *Julian Robertson: A Tiger in the Land of Bulls and Bears* by Daniel Strachman
- *More Money Than God* by Sebastian Mallaby, which covers Tiger and the cubs
- Harvard Business School case: *Maverick Capital* (204-013), on growth and portfolio construction
- Harvard Business School case: *Viking Global Investors: Public Heritage, Private Opportunities* (2023)

None of the big cubs has written a book on their own process, which is why talks, letters and
podcasts are the main sources.

## How the automated research works

```
funds.txt                      the funds to research, one per line
profiles/                      one sourced fact sheet per fund, with exact quotes and links
briefs/                        one readable write-up per fund and its founder
status/last_researched.json    when each fund was last researched
status/failures.md             funds that failed and need a look
run.py                         the research script
.github/workflows/research.yml the schedule that runs it
```

- **`funds.txt`**: lines starting with `#` are ignored.
- **`profiles/`**: each run improves the existing profile for a fund.
- **`briefs/`**: the founder's story, how they invest, their lessons, and a section on each
  current investment leader. Written from the fact-checked profile only, so nothing is added that the
  profile does not support. Start here to read about a fund; go to the profile for the evidence.
- **`status/last_researched.json`**: decides which funds go next. Keep it; without it the
  rotation starts over.
- **`status/failures.md`**: one line per failure with the date, the fund and the reason.
  Empty means every fund so far succeeded.
- **`run.py`**: researches the funds that were researched least recently: a research pass,
  a fact-checking pass, then a pass that writes the brief. All run on Claude Opus through
  Claude Code.
- **`research.yml`**: runs `run.py --limit 3` every 6 hours on GitHub Actions and commits the
  results.

Each profile covers the founders and their Tiger link, current investment leadership, style and
philosophy, stock selection process, size and status, reported performance, and the best
primary sources. Every fact must carry a source link and a short quote from that page.

With 19 funds and 3 per run every 6 hours, a full cycle takes about two days.

## Day to day

- **Get the latest results:** `git pull`. The job commits to `main`, so pull before you push.
- **Add or remove funds:** edit `funds.txt` and push.
- **Change the pace:** edit the `cron` line or `--limit` in `.github/workflows/research.yml`.
- **Run it now:** Actions → tiger-research → Run workflow.
- **Pause it:** Actions → tiger-research → `...` → Disable workflow.
- **Check for failures:** read `status/failures.md` and the Actions run logs.

## Things to know

- **Accuracy:** profiles are AI-generated. The fact-checking pass removes unsupported claims,
  but check the cited sources before relying on any fact. The notes in this README are
  hand-compiled and dated; firm sizes and leadership change.
- **Usage:** runs draw from the same Claude subscription limits as your own use, and Opus uses
  them faster. If a limit is hit, the run stops and retries at the next scheduled time.
- **Token:** the job signs in with the `CLAUDE_CODE_OAUTH_TOKEN` repository secret, which lasts
  one year. When runs start failing with a sign-in error, create a new one with
  `claude setup-token` and update the secret.
- **Visibility:** this repo is public, so the profiles in `profiles/` are public too.
