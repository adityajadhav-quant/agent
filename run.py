#!/usr/bin/env python3
"""Tiger cub research, quote-first.

Each fund goes through three stages, all in one run:

1. Collect. Opus searches for sources where the founder and current leaders speak in their
   own words. This script downloads each page and saves its full text under sources/.
2. Extract. Opus reads every saved source and copies out the people's exact sentences, plus
   the facts each source states with the passage that states them. Code then checks every
   quote and passage word for word against the saved text and drops anything that does not
   match. Near-duplicate quotes are merged in code (own words over others', fullest version,
   then newest).
3. Assemble. Fable orders the checked quotes into a readable brief. Code checks every quote in
   the brief against the checked list. A brief that still fails after one retry loses the
   failing paragraphs, so no unchecked quote is ever saved.

Outputs per fund: profiles/<fund>.md (every checked quote and fact, grouped by section, with
sources) and briefs/<fund>.md (the readable brief). Source texts stay out of git; each run
uploads them as an artifact.

The job is finite. A fund is finished once its brief is saved; a fund that errors twice is
given up on and listed in status/failures.md. When no fund is left, the run writes
status/complete.txt and the workflow stops. To research again, delete status/progress.json
and status/complete.txt.
"""
import argparse, hashlib, io, json, re, subprocess, sys, threading, time, unicodedata
import urllib.request
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).parent
FUNDS = ROOT / "funds.txt"                 # the funds to research, one per line
SOURCES = ROOT / "sources"                 # full source texts (not committed)
PROFILES = ROOT / "profiles"               # every checked quote and fact, per fund
BRIEFS = ROOT / "briefs"                   # one readable brief per fund
STATUS = ROOT / "status"
PROGRESS = STATUS / "progress.json"        # per-fund state for this pass
FAILURES = STATUS / "failures.md"          # funds that failed and need a look
COMPLETE = STATUS / "complete.txt"         # present once every fund is finished

RESEARCH_MODEL = "opus"     # collect and extract
WRITER_MODEL = "fable"      # assemble; falls back to Opus if Fable is unavailable
PASS_TIMEOUT = 1800         # seconds allowed for one Claude call
MAX_ATTEMPTS = 2            # errors allowed per fund before it is given up on
MIN_SOURCE_WORDS = 300      # pages shorter than this are paywalls, stubs or errors
THIN_SOURCES = 8            # fewer readable sources than this after round 1: search wider
MAX_SOURCES = 40            # cap on saved sources per fund
CHUNK_CHARS = 40000         # source text sent to the extractor per call
SECTIONS = ["tiger", "background", "philosophy", "process", "lessons", "influences", "firm"]
SECTION_TITLES = {
    "tiger": "Tiger years", "background": "Background", "philosophy": "How they think",
    "process": "How they analyse a company", "lessons": "Mistakes and lessons",
    "influences": "People and books", "firm": "The firm",
}
# Lower is better: their own words in full beat a journalist's selection.
KIND_RANK = {"transcript": 0, "letter": 0, "talk": 0, "interview": 1, "firm": 2,
             "filing": 2, "article": 3}

COLLECT_PROMPT = """You are finding sources for a research file on the hedge fund {name}.
Find where its founder and its current investment leaders speak in their own words, and the
best factual sources on the firm and on their careers.

Search for:
- Interview and podcast transcripts, conference and panel transcripts, university talks,
  student-magazine interviews (such as Graham & Doddsville), and investor letters published in full.
- Each current investment leader by name (CIO, co-CIOs, deputy CIO), not only the founder.
- Their years at Tiger Management, or at the Tiger cub they came from: how they joined, what
  they covered, what they say they learned, why they left.
- Firm facts: the firm's own website, SEC Form ADV, and established financial press.

Rules:
- Prefer pages where the person's words appear in full: transcripts first, then long Q&A
  interviews, then articles that quote them.
- Use search results only; do not fetch pages.
- Skip video pages (YouTube), audio-only pages, social media, and paywalled sites (WSJ, FT,
  Bloomberg, Institutional Investor).
- Return 12 to 25 sources, the best first.

Output ONLY a JSON array, no other text:
[{{"url": "...", "title": "...", "kind": "transcript|interview|letter|talk|article|filing|firm",
  "speakers": ["..."], "date": "YYYY-MM-DD, YYYY-MM, YYYY or unknown"}}]
"""

_JSON_OUT = """Output ONLY a JSON array of new sources (none already tried), no other text:
[{{"url": "...", "title": "...", "kind": "transcript|interview|letter|talk|article|filing|firm",
  "speakers": ["..."], "date": "YYYY-MM-DD, YYYY-MM, YYYY or unknown"}}]
Output [] if you find nothing new.

Already tried:
{tried}
"""

MORE_THIN_PROMPT = """Little has been found so far on the hedge fund {name}. Search wider for any
place its founder or current investment leaders speak in their own words: smaller podcasts and
their show notes or transcripts, university and business-school talks, student publications,
alumni magazines, conference agendas with transcripts, local and trade press, charity or board
speeches, earlier roles before the fund, and interviews under former firm names.
Skip video pages, social media and paywalled sites. Use search results only.
Return up to 20 sources.
""" + _JSON_OUT

MORE_RICH_PROMPT = """There is a lot published on the hedge fund {name}. Search deeper for where its
founder and each current investment leader speak at length in their own words and are not yet
covered: full transcripts of long interviews and podcasts, investor letters published in full,
university talks, and anything on their early career, their Tiger years, their mistakes, and
the people and books that shaped them. Search each leader by name.
Skip video pages, social media and paywalled sites. Use search results only.
Return up to 20 sources.
""" + _JSON_OUT

EXTRACT_PROMPT = """Below is text from one source about the hedge fund {name}.
Source: {title} ({url}); type: {kind}; date: {date}.

Copy out two things.

A. QUOTES. Every passage where the founder or a current or former investment leader of {name}
   speaks in their own words about: investing, their career, their years at Tiger Management
   (or the cub they came from), how they analyse companies, mistakes and lessons, people and
   books that shaped them, or how the firm works.
   - Copy the words exactly as they appear in the text: same words, same order, same
     spelling. No ellipses, no fixed grammar, no joined passages, no words added.
   - Keep whole sentences, and enough of the passage that it cannot be misread out of context
     (up to about 120 words).
   - Only the person's own words: in a Q&A, the answer, not the question; in an article, only
     words inside quotation marks that are attributed to them. Leave out the quotation marks.

B. FACTS. Dates, roles, career moves, education, firm size and performance, and their Tiger
   story, as this source states them. For each: the claim in one short plain sentence, and
   the exact passage from the text that states it, copied word for word.

Give each item a section: tiger, background, philosophy, process, lessons, influences, firm.

Output ONLY JSON, no other text:
{{"quotes": [{{"speaker": "full name", "text": "...", "section": "...", "topic": "2 to 6 words"}}],
 "facts": [{{"claim": "...", "evidence": "...", "section": "..."}}]}}
If the text has nothing relevant, output {{"quotes": [], "facts": []}}.

Text:
<<<
{text}
>>>
"""

ASSEMBLE_PROMPT = """You are writing a brief on {name} for an investor who wants to learn how its
founder and current leaders think. Your only material is the checked quotes and facts below,
each with an id.

Sections, in this order; skip any you have nothing for:
1. A "# " title naming the founder and the fund.
2. Who they are: early life, education and career before the fund. Then their own Tiger
   story: how they came to Tiger Management (or the cub they came from), what they covered,
   what they say they learned there, and how and why they left to start the firm. Write this
   story properly for this person. Do not open with a general account of Julian Robertson or
   of Tiger cubs; readers already have that.
3. How they think.
4. How they analyse a company.
5. Mistakes and lessons.
6. A section for each current investment leader other than the founder (CIO, co-CIO, deputy):
   background and their own views.
7. People and books that shaped them.
8. The firm today: size, strategy and performance, with dates.

How much to write: there are {n_quotes} checked quotes from {n_sources} sources.
- If the material is rich, be selective and go deep: choose the quotes that best show how
  they actually think and decide, the most specific and revealing ones over general remarks,
  and build each section into a full, connected account.
- If the material is thin, use what there is and keep the brief short. Never pad or stretch.

How to write it:
- Let them speak. Most of the brief should be their quotes, in double quotation marks, copied
  exactly from the list. You may use part of a quote if it is one unbroken run of its words
  and keeps its meaning. Never join pieces, change a word, or use ellipses.
- Put the id straight after each quote, like "..." [q12], and after each sentence that states
  a fact, like [f4]. The ids are replaced with source links afterwards.
- Your own words are only for two things: the background and Tiger story, where every
  sentence rests on listed facts and ends with their ids; and short linking phrases between
  quotes, such as "On shorting, he said" or "Twenty years later, he put it this way". Add no
  interpretation, opinion or outside knowledge.
- When quotes say the same thing, use one: their own telling over someone describing them,
  the fullest version, and for views that change, the most recent with its year. If a view
  clearly changed, keep both, each with its year.
- If sources give different figures, state both with their ids; do not pick one.
- Order quotes within a section so they read as a line of thought, or in time order. If two
  quotes do not connect without a bridge you would have to invent, start a new paragraph.
- Use each quote at most once. One paragraph or bullet per line.
- Before you finish, read the brief from the top as a new reader would and fix the order,
  repeats and jumps in time.
- Output ONLY the Markdown brief.

Quotes:
{quotes}

Facts:
{facts}
"""

FIX_PROMPT = """Your brief on {name} below breaks these rules:

{problems}

Fix only these points and output ONLY the corrected Markdown brief. Every quote must be an
unbroken run of words from the quote whose id follows it, and every sentence in your own
words must end with the ids of the facts it rests on.

Quotes:
{quotes}

Facts:
{facts}

Brief:
{brief}
"""


# ---------------------------------------------------------------- helpers

def log(msg):
    print(msg, flush=True)


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


_PUNCT = str.maketrans({"‘": "'", "’": "'", "‛": "'", "′": "'",
                        "“": '"', "”": '"', "„": '"', "«": '"',
                        "»": '"', "–": "-", "—": "-", "−": "-",
                        " ": " ", "…": "..."})


def norm(text):
    """Text for word-for-word matching: same characters, ignoring typography and case."""
    text = unicodedata.normalize("NFKC", text).translate(_PUNCT).replace('"', "")
    return re.sub(r"\s+", " ", text).strip().lower()


def core(text):
    """The part of a quote that must be found: without outer punctuation."""
    return norm(text).strip(" .,;:!?-'")


def found_in(snippet, haystack_norm):
    c = core(snippet)
    return bool(c) and c in haystack_norm


def parse_json(text, opener):
    closer = "]" if opener == "[" else "}"
    start, end = text.find(opener), text.rfind(closer)
    if start < 0 or end < start:
        raise ValueError("no JSON in the output")
    return json.loads(text[start:end + 1])


class UsageLimit(Exception):
    pass


def ask_claude(prompt, label, model, max_turns, tools=None, fallback=None):
    """Run one headless Claude Code call and print what it does as it goes."""
    try:
        return _ask(prompt, label, model, max_turns, tools)
    except UsageLimit:
        raise
    except Exception as e:
        if not fallback:
            raise
        log(f"    [{label}] {model} failed ({str(e)[:120]}); retrying with {fallback}")
        return _ask(prompt, label, fallback, max_turns, tools)


def _ask(prompt, label, model, max_turns, tools):
    cmd = ["claude", "-p", "--output-format", "stream-json", "--verbose",
           "--model", model, "--max-turns", str(max_turns)]
    if tools:
        cmd += ["--allowedTools", tools]
    start = time.time()
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    proc.stdin.write(prompt)   # prompts with whole sources are too long for the command line
    proc.stdin.close()
    killer = threading.Timer(PASS_TIMEOUT, proc.kill)
    killer.start()
    result, stray, step = None, [], 0

    def stamp():
        mins, secs = divmod(int(time.time() - start), 60)
        return f"    [{label} {mins:02d}:{secs:02d}]"

    try:
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except ValueError:
                stray.append(line)
                continue
            kind = event.get("type")
            if kind == "assistant":
                for block in event.get("message", {}).get("content") or []:
                    if block.get("type") == "tool_use":
                        step += 1
                        args = block.get("input") or {}
                        log(f"{stamp()} step {step}: {block.get('name')} "
                            f"{args.get('query') or args.get('url') or ''}"[:240])
            elif kind == "result":
                result = event
    finally:
        killer.cancel()
        proc.wait()

    if result is None:
        if time.time() - start >= PASS_TIMEOUT:
            raise RuntimeError(f"{label} timed out after {PASS_TIMEOUT // 60} minutes")
        raise RuntimeError(("\n".join(stray[-5:]) or f"claude exited with {proc.returncode}")[:500])
    text = (result.get("result") or "").strip()
    if result.get("is_error") or result.get("subtype") != "success" or not text:
        reason = text or result.get("subtype") or "no output"
        if "limit" in reason.lower():
            raise UsageLimit(reason[:300])
        raise RuntimeError(f"{label} failed: {reason}"[:500])
    cost = result.get("total_cost_usd")
    log(f"{stamp()} done with {model}: {result.get('num_turns', '?')} turns"
        + (f", ${cost:.2f} at API prices" if isinstance(cost, (int, float)) else ""))
    return text


# ---------------------------------------------------------------- stage 1: collect

def page_text(url):
    """Download a page or PDF and return its main text ('' if it cannot be read)."""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = resp.read(20_000_000)
        ctype = resp.headers.get("Content-Type", "")
    if "pdf" in ctype or url.lower().split("?")[0].endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    import trafilatura
    html = data.decode("utf-8", errors="replace")
    return trafilatura.extract(html, include_comments=False, include_tables=True,
                               favor_recall=True) or ""


def collect(name, folder):
    """Find sources and save their full text. Returns the list of saved sources.

    Depth follows the material: a fund with few readable sources gets a second, wider search;
    a well-covered fund gets a second search for more of the leaders' own words.
    """
    folder.mkdir(parents=True, exist_ok=True)
    saved, seen = [], set()
    found = parse_json(ask_claude(COLLECT_PROMPT.format(name=name), "collect",
                                  RESEARCH_MODEL, 30, tools="WebSearch"), "[")
    _save_sources(found, folder, saved, seen)
    thin = len(saved) < THIN_SOURCES
    log(f"    round 1: {len(saved)} readable sources; "
        + ("thin, searching wider" if thin else "well covered, searching deeper"))
    more = (MORE_THIN_PROMPT if thin else MORE_RICH_PROMPT).format(
        name=name, tried="\n".join(sorted(seen)) or "(none)")
    try:
        found = parse_json(ask_claude(more, "collect 2", RESEARCH_MODEL, 30,
                                      tools="WebSearch"), "[")
        _save_sources(found, folder, saved, seen)
    except UsageLimit:
        raise
    except Exception as e:
        log(f"    round 2 skipped: {str(e)[:120]}")
    (folder / "index.json").write_text(json.dumps(saved, indent=2))
    return saved


def _save_sources(found, folder, saved, seen):
    for item in found:
        if len(saved) >= MAX_SOURCES:
            return
        url = (item.get("url") or "").strip()
        if not url.startswith("http") or url in seen:
            continue
        seen.add(url)
        try:
            text = page_text(url)
        except Exception as e:
            log(f"    skip {url[:100]}: {str(e)[:80]}")
            continue
        words = len(text.split())
        digest = hashlib.sha1(norm(text).encode()).hexdigest()
        if words < MIN_SOURCE_WORDS:
            log(f"    skip {url[:100]}: only {words} words (paywall or empty page)")
            continue
        if digest in {s["hash"] for s in saved}:
            log(f"    skip {url[:100]}: same text as a saved source")
            continue
        sid = f"s{len(saved) + 1:02d}"
        (folder / f"{sid}.txt").write_text(text)
        saved.append({"id": sid, "url": url, "title": (item.get("title") or url).strip(),
                      "kind": item.get("kind") or "article", "date": item.get("date") or "unknown",
                      "words": words, "hash": digest})
        log(f"    saved {sid}: {words} words, {url[:100]}")


# ---------------------------------------------------------------- stage 2: extract

def chunks(text):
    step = CHUNK_CHARS - 1000           # overlap so a passage on a boundary is not lost
    return [text[i:i + CHUNK_CHARS] for i in range(0, max(len(text), 1), step)]


def extract(name, folder, sources):
    """Pull quotes and facts from every source and keep only those found word for word."""
    quotes, facts, dropped = [], [], 0
    for src in sources:
        text = (folder / f"{src['id']}.txt").read_text()
        haystack = norm(text)
        for n, part in enumerate(chunks(text), 1):
            try:
                out = parse_json(ask_claude(
                    EXTRACT_PROMPT.format(name=name, title=src["title"], url=src["url"],
                                          kind=src["kind"], date=src["date"], text=part),
                    f"extract {src['id']}.{n}", RESEARCH_MODEL, 3), "{")
            except UsageLimit:
                raise
            except Exception as e:
                log(f"    extract {src['id']}.{n} skipped: {str(e)[:120]}")
                continue
            for q in out.get("quotes") or []:
                ok = (len(core(q.get("text", "")).split()) >= 6
                      and found_in(q["text"], haystack))
                if ok:
                    quotes.append({**q, "source": src["id"],
                                   "section": q.get("section") if q.get("section") in SECTIONS else "philosophy"})
                else:
                    dropped += 1
            for f in out.get("facts") or []:
                ok = (len(core(f.get("evidence", "")).split()) >= 4
                      and f.get("claim") and found_in(f["evidence"], haystack))
                if ok:
                    facts.append({**f, "source": src["id"],
                                  "section": f.get("section") if f.get("section") in SECTIONS else "firm"})
                else:
                    dropped += 1
    by_id = {s["id"]: s for s in sources}
    quotes = dedupe_quotes(quotes, by_id)
    facts = dedupe_facts(facts)
    for i, q in enumerate(quotes, 1):
        q["id"] = f"q{i}"
    for i, f in enumerate(facts, 1):
        f["id"] = f"f{i}"
    log(f"  checked: {len(quotes)} quotes and {len(facts)} facts kept, "
        f"{dropped} dropped for not matching their source word for word")
    return quotes, facts


def _better(a, b, by_id):
    """The quote to keep of two near-duplicates."""
    def key(q):
        src = by_id[q["source"]]
        return (KIND_RANK.get(src["kind"], 3), -len(core(q["text"])), _neg_date(src["date"]))
    return a if key(a) <= key(b) else b


def _neg_date(d):
    digits = re.sub(r"\D", "", d or "")[:8].ljust(8, "0")
    return -int(digits) if digits.strip("0") else 0


def dedupe_quotes(quotes, by_id):
    kept = []
    for q in quotes:
        cq, speaker = core(q["text"]), (q.get("speaker") or "").lower()
        for i, k in enumerate(kept):
            if (k.get("speaker") or "").lower() != speaker:
                continue
            ck = core(k["text"])
            same = cq in ck or ck in cq
            if not same:
                m = SequenceMatcher(None, cq, ck, autojunk=False)
                same = m.quick_ratio() > 0.8 and m.ratio() > 0.8
            if same:
                kept[i] = _better(q, k, by_id)
                break
        else:
            kept.append(q)
    return kept


def dedupe_facts(facts):
    kept, seen = [], set()
    for f in facts:
        key = (f["source"], core(f["evidence"]))
        if key not in seen:
            seen.add(key)
            kept.append(f)
    return kept


# ---------------------------------------------------------------- stage 3: assemble

def material(quotes, facts, by_id):
    q_lines = [f"[{q['id']}] {q.get('speaker', '?')} ({by_id[q['source']]['date']}, "
               f"{by_id[q['source']]['kind']}; {q['section']}, {q.get('topic', '')}): \"{q['text']}\""
               for q in quotes]
    f_lines = [f"[{f['id']}] {f['claim']} (source date {by_id[f['source']]['date']}; "
               f"passage: \"{f['evidence']}\")" for f in facts]
    return "\n".join(q_lines), "\n".join(f_lines)


QUOTE_RE = re.compile(r'[“"]([^“”"\n]+)[”"]\s*\[((?:[qf]\d+)(?:\s*[,;]\s*[qf]\d+)*)\]')
LOOSE_QUOTE_RE = re.compile(r'[“"]([^“”"\n]+)[”"]')
ID_RE = re.compile(r"\s*\[((?:[qf]\d+)(?:\s*[,;]\s*[qf]\d+)*)\]")


def problems(brief, quotes, facts):
    """Every way the brief breaks the quote rules, as (line number, message)."""
    qtext = {q["id"]: norm(q["text"]) for q in quotes}
    known = set(qtext) | {f["id"] for f in facts}
    found = []
    for n, line in enumerate(brief.splitlines()):
        if not line.strip():
            continue
        for ids in ID_RE.findall(line):
            for i in re.split(r"\s*[,;]\s*", ids):
                if i not in known:
                    found.append((n, f"unknown id [{i}]"))
        attributed = set()
        for m in QUOTE_RE.finditer(line):
            attributed.add(m.start())
            ids = re.split(r"\s*[,;]\s*", m.group(2))
            if not any(i in qtext and core(m.group(1)) in qtext[i] for i in ids):
                found.append((n, f'quote not found word for word in [{", ".join(ids)}]: "{m.group(1)[:80]}"'))
        for m in LOOSE_QUOTE_RE.finditer(line):
            if m.start() not in attributed and len(m.group(1).split()) >= 5:
                found.append((n, f'quote without an id: "{m.group(1)[:80]}"'))
        if line.lstrip().startswith("#"):
            continue
        prose = ID_RE.sub("", LOOSE_QUOTE_RE.sub("", line))
        if len(prose.split()) > 30 and not ID_RE.search(line):
            found.append((n, f"own-words passage with no fact ids: \"{line.strip()[:80]}\""))
    return found


def link_sources(brief, quotes, facts, by_id):
    """Replace ids with source links at the end of each paragraph or bullet."""
    src_of = {x["id"]: x["source"] for x in quotes + facts}
    out = []
    for line in brief.splitlines():
        ids = [i for g in ID_RE.findall(line) for i in re.split(r"\s*[,;]\s*", g)]
        line = ID_RE.sub("", line).rstrip()
        sids = list(dict.fromkeys(src_of[i] for i in ids if i in src_of))
        if sids and not line.lstrip().startswith("#"):
            links = "; ".join(f"[{_short(by_id[s]['title'])}]({by_id[s]['url']})" for s in sids)
            line += f" ({links})"
        out.append(line)
    return drop_empty_headings(re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()) + "\n"


def drop_empty_headings(text):
    """Remove headings left with nothing under them (after failing passages are removed)."""
    lines = text.splitlines()
    keep = []
    for i, line in enumerate(lines):
        level = len(line) - len(line.lstrip("#"))
        if line.startswith("#") and line[level:level + 1] == " " and level > 1:
            rest = next((l for l in lines[i + 1:] if l.strip()), "")
            nxt = len(rest) - len(rest.lstrip("#"))
            if not rest or (rest.startswith("#") and nxt <= level):
                continue
        keep.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()


def _short(title):
    title = re.sub(r"[\[\]]", "", title).strip()
    return title if len(title) <= 70 else title[:67].rsplit(" ", 1)[0] + "..."


def assemble(name, quotes, facts, by_id):
    q_text, f_text = material(quotes, facts, by_id)
    brief = ask_claude(ASSEMBLE_PROMPT.format(name=name, quotes=q_text, facts=f_text,
                                              n_quotes=len(quotes),
                                              n_sources=len({q["source"] for q in quotes})),
                       "assemble", WRITER_MODEL, 3, fallback=RESEARCH_MODEL)
    brief = brief[brief.find("# "):] if "# " in brief else brief
    found = problems(brief, quotes, facts)
    if found:
        log(f"  {len(found)} problems in the brief; asking for one fix")
        listed = "\n".join(f"- {msg}" for _, msg in found[:60])
        brief = ask_claude(FIX_PROMPT.format(name=name, problems=listed, quotes=q_text,
                                             facts=f_text, brief=brief),
                           "fix", WRITER_MODEL, 3, fallback=RESEARCH_MODEL)
        brief = brief[brief.find("# "):] if "# " in brief else brief
        found = problems(brief, quotes, facts)
    if found:
        bad = {n for n, _ in found}
        for _, msg in found:
            log(f"  removed: {msg}")
        brief = "\n".join(l for n, l in enumerate(brief.splitlines()) if n not in bad)
    return link_sources(brief, quotes, facts, by_id), len(found)


# ---------------------------------------------------------------- outputs

def write_profile(name, quotes, facts, sources):
    """Every checked quote and fact, as found, grouped by section."""
    by_id = {s["id"]: s for s in sources}

    def cite(sid):
        s = by_id[sid]
        return f"[{_short(s['title'])}]({s['url']})" + (f", {s['date']}" if s["date"] != "unknown" else "")

    lines = [f"# {name}: quotes and facts", ""]
    for sec in SECTIONS:
        qs = [q for q in quotes if q["section"] == sec]
        fs = [f for f in facts if f["section"] == sec]
        if not qs and not fs:
            continue
        lines += [f"## {SECTION_TITLES[sec]}", ""]
        for q in qs:
            lines += [f"**{q.get('speaker', '')}**, {cite(q['source'])}", "",
                      f"> {q['text'].strip()}", ""]
        for f in fs:
            lines.append(f"- {f['claim'].strip()} ({cite(f['source'])})")
        if fs:
            lines.append("")
    lines += ["## Sources", ""]
    lines += [f"{i}. [{_short(s['title'])}]({s['url']}), {s['kind']}, {s['date']}"
              for i, s in enumerate(sources, 1)]
    (PROFILES / f"{slug(name)}.md").write_text("\n".join(lines).strip() + "\n")


def research(name):
    folder = SOURCES / slug(name)
    log("  stage 1: collect")
    sources = collect(name, folder)
    if not sources:
        raise RuntimeError("no readable sources found")
    log(f"  stage 2: extract from {len(sources)} sources")
    quotes, facts = extract(name, folder, sources)
    if not quotes and not facts:
        raise RuntimeError("nothing in the sources could be checked word for word")
    write_profile(name, quotes, facts, sources)
    log("  stage 3: assemble")
    brief, removed = assemble(name, quotes, facts, {s["id"]: s for s in sources})
    (BRIEFS / f"{slug(name)}.md").write_text(brief)
    log(f"  saved briefs/{slug(name)}.md ({len(brief.split())} words)"
        + (f"; {removed} failing passages removed" if removed else ""))
    return {"sources": len(sources), "quotes": len(quotes), "facts": len(facts),
            "removed": removed}


def log_failure(name, msg):
    with FAILURES.open("a") as f:
        f.write(f"- {date.today()} **{name}**: {msg}\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=3, help="funds per run")
    ap.add_argument("--budget-minutes", type=int, default=150,
                    help="start no new fund after this many minutes")
    ap.add_argument("--fund", help="research this one fund now (for testing)")
    args = ap.parse_args()

    for d in (SOURCES, PROFILES, BRIEFS, STATUS):
        d.mkdir(exist_ok=True)
    FAILURES.touch()
    if COMPLETE.exists() and not args.fund:
        log("Every fund is finished (status/complete.txt); nothing to do.")
        return
    progress = json.loads(PROGRESS.read_text()) if PROGRESS.exists() else {}
    targets = [t.strip() for t in FUNDS.read_text().splitlines()
               if t.strip() and not t.startswith("#")]

    def todo():
        return [t for t in targets if progress.get(slug(t), {}).get("state") not in ("done", "failed")]

    batch = [args.fund] if args.fund else todo()[:args.limit]
    if not batch:
        COMPLETE.write_text(f"All funds finished on {date.today()}.\n")
        log("Every fund is finished. Wrote status/complete.txt; no more runs will start.")
        return
    log(f"This run: {', '.join(batch)} ({len(todo())} funds left)")

    started, done_now = time.time(), 0
    for i, name in enumerate(batch, 1):
        if (time.time() - started) / 60 > args.budget_minutes:
            log("Time budget for this run used; the rest wait for the next run.")
            break
        entry = progress.setdefault(slug(name), {"attempts": 0})
        log(f"\n[{i}/{len(batch)}] {name}")
        try:
            stats = research(name)
            entry.update(state="done", finished=date.today().isoformat(), **stats)
            done_now += 1
        except UsageLimit as e:
            log(f"  usage limit reached ({str(e)[:120]}); stopping until the next run")
            break
        except Exception as e:
            entry["attempts"] += 1
            msg = str(e)[:300]
            log(f"  failed (attempt {entry['attempts']} of {MAX_ATTEMPTS}): {msg}")
            if entry["attempts"] >= MAX_ATTEMPTS:
                entry["state"] = "failed"
                log_failure(name, f"given up after {MAX_ATTEMPTS} attempts: {msg}")
        finally:
            PROGRESS.write_text(json.dumps(progress, indent=2))

    log(f"\nRun finished: {done_now} of {len(batch)} funds done; {len(todo())} left.")
    if not todo() and not args.fund:
        COMPLETE.write_text(f"All funds finished on {date.today()}.\n")
        log("Every fund is finished. Wrote status/complete.txt; no more runs will start.")


if __name__ == "__main__":
    main()
