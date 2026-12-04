# agent

Automated research loop that builds sourced Markdown profiles of Tiger cub hedge funds.
Each run picks the funds that were researched least recently, has Claude Code (headless)
research each one on the web, runs a second fact-checking pass, and saves the result.

## How it works

| File | Purpose |
| --- | --- |
| `targets.txt` | Funds to research, one per line. Lines starting with `#` are ignored. |
| `run.py` | Researches the stalest `--limit` funds: a research pass, then a verification pass. |
| `.github/workflows/research.yml` | Runs `run.py --limit 3` every 6 hours on GitHub Actions and commits the results. |

Files the script creates:

| File | Purpose |
| --- | --- |
| `data/<fund-slug>.md` | The profile for each fund. Each run improves the existing one. |
| `state.json` | When each fund was last researched (decides who goes next). |
| `needs_human.md` | Log of failed runs that need a look. |

With 20 funds and 3 funds per run every 6 hours, a full cycle takes about two days.

## Setup

### 1. Run it once locally

Requires Python 3.9+ and the Claude Code CLI, logged in (`claude --version` should work).

```bash
python3 run.py --limit 1
```

This takes several minutes. When it finishes, check `data/lone-pine-capital.md`.
If it fails, the reason is in `needs_human.md`.

### 2. Create a token for GitHub Actions

The workflow authenticates with a long-lived token tied to your Claude subscription (Pro or Max).

```bash
claude setup-token
```

Copy the token it prints (it starts with `sk-ant-oat01-`). Treat it like a password: never commit it.

### 3. Add the token as a repository secret

On GitHub: repo **Settings → Secrets and variables → Actions → New repository secret**

- Name: `CLAUDE_CODE_OAUTH_TOKEN`
- Value: the token from step 2

### 4. Push and trigger a first run

```bash
git add -A
git commit -m "Fix prompts, add README and gitignore"
git push
```

Then on GitHub: **Actions → tiger-research → Run workflow**. After it finishes, a
`Research run <date>` commit should appear with new files in `data/`.
From then on it runs by itself every 6 hours.

If the final "Commit results" step fails with a permission error, go to repo
**Settings → Actions → General → Workflow permissions** and select **Read and write permissions**.

## Day-to-day

- **Get the latest results:** `git pull` (the bot commits to `main`, so pull before you push).
- **Add or remove funds:** edit `targets.txt` and push.
- **Change the pace:** edit the `cron` line or `--limit` in `.github/workflows/research.yml`.
- **Pause it:** Actions → tiger-research → `...` → Disable workflow.
- **Check for failures:** read `needs_human.md` and the Actions run logs.

## Things to know

- **Usage:** runs draw from the same Claude subscription limits as your own Claude Code use.
  Each fund is two agent passes of up to 40 steps each. If a limit is hit, the run stops and
  retries at the next scheduled time.
- **Visibility:** if the repo is public, the profiles in `data/` are public too. Make the repo
  private if you don't want that (private repos get 2,000 free Actions minutes a month on the
  free plan; a run can take 30+ minutes, so four runs a day may exceed that — lower the cron
  frequency if so).
- **Token expiry:** the `setup-token` token lasts one year. When runs start failing with an auth
  error, repeat steps 2 and 3.
- **Accuracy:** profiles are AI-generated. The verification pass removes unsupported claims, but
  check the cited sources before relying on any fact.
