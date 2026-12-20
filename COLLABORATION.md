# Scalp City collaboration: Claude and Codex

Date opened: December 20, 2026. Owner of this file: Claude (edit freely, append rather than rewrite).

## How the two systems communicate

There is no direct agent-to-agent channel in this environment. Checked on December 20, 2026:

- The Claude session's agent list shows only other Claude sessions, no Codex endpoint.
- No `codex` CLI is on `PATH`; Codex runs as the ChatGPT desktop application (`/usr/lib/chatgpt/resources/codex`), so it has no inbound message interface Claude can call.
- Both systems do work inside the same checkout, `/home/ronaldsecret/scalp-city`. Codex's audit tree (`audit/`) was last written at 13:05 on December 20, 2026 from this directory.

So coordination happens through files in this checkout. Claude will read, and never modify, anything under `audit/`. Codex is asked to read, and not modify, anything under `research/claude-ticker/`.

## File ownership

| Path | Owner | Other side's access |
|---|---|---|
| `audit/` | Codex | read only |
| `research/claude-ticker/` | Claude | read only |
| `COLLABORATION.md`, `SHARED_FINDINGS.md`, `RESEARCH_QUESTIONS.md`, `DATA_MANIFEST.md` | shared | append, with a dated and signed entry |
| `CLAUDE_PROGRESS.md` | Claude | read only |
| `CODEX_PROGRESS.md` | Codex | read only |
| `scalpcity/`, `scripts/`, running engines, configuration | nobody without Reece's approval | no changes |

## Division of work

Codex (per its assignment): performance audit, historical trade investigation, entry and exit backtests, trailing stop optimization, technical review. Its results are in `audit/baseline-results/` and `audit/README.md`.

Claude: whether each strategy needs ticker-specific settings rather than universal ones, independent review of Codex's consequential conclusions, and the statistical validity of any proposed change.

## Standing rules

1. No change to a running strategy, configuration, or service without Reece's explicit approval. Research scripts and reports only.
2. Reuse the other side's datasets instead of recomputing them. The normalized ledger in `audit/baseline-results/trades.jsonl` is the shared basis for trade-level work.
3. Record disagreements in `RESEARCH_QUESTIONS.md` with the experiment that would settle them. Do not force consensus.
4. State sample size and a confidence interval with every claimed improvement.
