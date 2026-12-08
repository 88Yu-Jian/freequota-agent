# freequota-agent

> A personal AI agent that only spends **free quotas**: it picks a platform for
> you, fails over automatically, and keeps a local ledger of what you used today.

MIT License · Zero runtime dependencies · Python 3.9+

[中文说明](README.md)

---

## Try it online

👉 **https://lez33mzv6b1zj.space.mcode.cn** — open it and start, nothing to install.

- Weather / translation / search / image / math: **keyless, 0 tokens**;
- Free-form chat: the keyless text endpoint enforces a bot check for browser requests
  (HTTP 403), so paste one of your own platform keys in the top-right panel — it still spends
  that platform's free tier, and the key stays in your browser only.

Share the link with friends, or use the CLI below, which answers with **no key at all**.

## What it is

Most "personal agent" tutorials make you sign up for a pile of paid API keys.
freequota-agent goes the other way: it wires the public **free tiers** of
Gemini, Groq, OpenRouter, Cerebras, Mistral, Zhipu GLM, Alibaba DashScope,
Volcano Ark, SiliconFlow, Cloudflare Workers AI, keyless Pollinations and a
local Ollama into one
routing layer. Fill in **one or more** API keys and you are running: every ready
platform joins the routing pool, the agent tries them in order, and when one
errors out or runs out of free quota it fails over to the next one. Every call
is recorded locally so you can see where the free budget went.

On top of that it ships **keyless tools** (weather, translation, search, text to
image, time, calculator). Those requests never touch an LLM at all.

## Three design goals

1. **Free** - only free tiers are used. When a quota runs out the provider is
   skipped, never silently switched to a paid one.
2. **Simple** - one `.env`, one command. No Docker, no vector store, no
   orchestration framework.
3. **Visible** - `fqa quota` shows how many requests each platform served today
   and how much is left.

## Quick start

**For friends: two zero-friction options**

1. **Just open the web app**: https://lez33mzv6b1zj.space.mcode.cn
   (GitHub Pages mirror: https://88yu-jian.github.io/freequota-agent/ ) —
   weather / translate / search / image / math all work with no key.
2. **Windows, no commands**: download
   https://github.com/88yu-Jian/freequota-agent/archive/refs/heads/main.zip,
   unzip it and **double-click `run.bat`** (it points you to the Python
   installer if you do not have it). macOS / Linux: run `./run.sh`.

**Developers**

```bash
git clone https://github.com/88Yu-Jian/freequota-agent.git
cd freequota-agent

cp .env.example .env      # paste one or more API keys

python fqa.py providers
python fqa.py chat "Explain vector databases in one sentence"
```

Prefer an installed command?

```bash
pip install -e .
fqa chat "Write a quick sort in Python"
```

> **No API key needed to start**: `fqa chat "your question"` falls back to the
> keyless Pollinations text endpoint. Once you add a key, the keyed platforms
> are tried first.

## Commands

| Command | What it does | Uses LLM quota? |
| --- | --- | --- |
| `fqa chat "..."` | Chat with the agent (auto routing + failover) | yes, on the cheapest ready platform |
| `fqa weather Beijing` | Current weather and 3-day forecast | no |
| `fqa translate "hello" --to zh` | Translate | no |
| `fqa search "query"` | Web facts and encyclopedia summaries | no |
| `fqa image "a dog wearing a hat"` | Generate an image link | no |
| `fqa providers` | Platforms, models, free tiers, readiness | no |
| `fqa quota` | Today's usage per platform | no |
| `fqa doctor` | Configuration check | no |
| `fqa reset [--provider groq]` | Clear the local usage ledger | no |

Flags: `--prefer groq`, `--no-tools`, `--steps`, `--json`.

## How routing works

1. The provider must be configured (key present, account id present, not
   disabled with `XXX_ENABLED=0`).
2. The provider must still have free quota left today.
3. A provider that failed three times in a row is circuit-broken for two
   minutes.
4. What is left is ordered by priority plus remaining quota; `--prefer` (or
   `FREEQUOTA_PREFER`) pins your favourite platform to the front.
5. A provider that failed during a request is not retried; the next one is used.

## Built-in tools (no key required)

| Tool | Backend |
| --- | --- |
| `weather` | Open-Meteo (geocoding + forecast) |
| `translate` | MyMemory |
| `search` | DuckDuckGo instant answers + Wikipedia |
| `image` | Pollinations |
| `time` | Python zoneinfo |
| `calc` | Python AST (no eval) |

## Configuration

Everything comes from environment variables or a `.env` file in the project
root (environment variables win). See `.env.example` for the full list of
platform keys plus the optional `FREEQUOTA_PREFER`, `FREEQUOTA_ORDER`,
`FREEQUOTA_MAX_STEPS`, `FREEQUOTA_TIMEOUT` and `FREEQUOTA_HOME` settings.

**Configure one platform or many.** Every ready platform joins the routing pool:
they are tried in priority order, and an error, an exhausted free tier or an
open circuit breaker moves the request to the next one. When one platform burns
its quota faster, later requests lean towards the platform with more quota
left. Set the sequence yourself with `FREEQUOTA_ORDER=groq,zhipu,ark` (or
`--order groq,zhipu,ark`); anything you list overrides the built-in priority,
and platforms you leave out are ranked after them.

### Where to put your keys

| Option | How | Scope |
| --- | --- | --- |
| **Web app** | Paste into the "platform keys" panel on the right, then Save | that browser only |
| **CLI (recommended)** | `fqa config` → pick the platform number → paste the key | **global**, stored in `~/.freequota/.env`, works from any directory |
| **Project folder** | `cp .env.example .env` and fill it in | that folder only |

`fqa config --show` lists what is configured (keys are masked), `fqa config --clear` removes them.

Keys never leave your machine: the agent sends them only to the platform they
belong to, and the usage ledger lives in `~/.freequota/usage.json`.

## Development

```bash
python -m unittest discover -s tests -v
python examples/demo.py
```

Adding a platform takes two steps: add a spec in `providers/specs.py` and
reuse `OpenAICompatibleProvider` in `providers/llm.py` (most platforms speak
the OpenAI chat-completions dialect).

## Disclaimer

- Only public free endpoints are used; follow each platform's terms and rate limits.
- Free quotas change; the numbers in the docs are a snapshot, not a contract.
- Third-party tools (Open-Meteo, MyMemory, DuckDuckGo, Pollinations, Wikipedia)
  have their own usage policies - please do not abuse them.
- Provided "as is", without any warranty.

## License

MIT (c) freequota-agent contributors
