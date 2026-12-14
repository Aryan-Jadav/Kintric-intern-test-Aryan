# Kintric Course Assistant

A small, safety-first assistant for the fictional **Data Literacy for Managers** course. It answers learner questions using only the six-section course guide, cites the section it used, and declines instead of guessing when the guide does not cover a question. It runs either with an OpenAI-compatible model (local Ollama, Groq, Gemini's compatible endpoint, or another provider) or in a deterministic retrieval-only mode, and includes a local browser dashboard.

```text
$ python -m course_assistant ask "When are the live office hours?" --offline
Q: When are the live office hours?
A: Mentors answer questions in the course discussion forum within 2 working days, Monday to Friday. Live office hours run every Thursday from 17:00 to 18:00 India time. (§6)
Sources: §6            (mode: offline)
```

The same command without `--offline` uses the configured model. If the model is unavailable, the pipeline falls back to the offline answer and labels the mode.

## Install

Requires Python 3.10+ (developed on 3.14).

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

No model is needed for offline mode; the tests and the offline evaluation run without one.

## Configure the model

Copy `.env.example` to `.env` and fill it in. `.env` is git-ignored; no key is committed.

```bash
# Windows
copy .env.example .env
# macOS/Linux
cp .env.example .env
```

The three variables are:

- `LLM_BASE_URL` — the provider's OpenAI-compatible base URL.
- `LLM_API_KEY` — your key. A local Ollama server accepts any non-empty value.
- `LLM_MODEL` — the exact model name. **Leave it empty to run offline.**

Local Ollama example:

```dotenv
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.2:3b
```

Hosted examples (check the provider's current docs for the model id and URL):

```dotenv
# Groq
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_API_KEY=your-key
LLM_MODEL=provider-model-id

# Gemini's OpenAI-compatible endpoint
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=your-key
LLM_MODEL=provider-model-id
```

The client is provider-agnostic: changing these three values is enough to switch models. It asks for JSON output and retries without `response_format` if the server rejects that parameter.

## Run

```bash
python -m course_assistant ask "How do I get my certificate?"
python -m course_assistant ask "How do I get my certificate?" --offline
python -m course_assistant chat

# Access-deadline tracker
python -m course_assistant access --enrolled 2026-10-01 --today 2026-12-14

# Add the deadline nudge beneath a normal answer
python -m course_assistant ask "I need more time. Can I get an extension?" --offline --enrolled 2026-10-01 --today 2026-12-14
```

`--today` is injectable so demos and tests are deterministic. The tracker only appears when the question is about a deadline, access, an extension or expiry.

## Dashboard

The same assistant is available in a local browser UI:

```bash
python -m dashboard
# open http://127.0.0.1:8000
```

The dashboard reuses the CLI pipeline, so the browser cannot bypass the guardrails, citation checks, or date arithmetic. It includes:

- a question panel with citations, the answer source, and an **Offline mode** toggle for demos without a model;
- the deterministic access-deadline checker;
- the six guide sections, pinned to the `guide_hash`;
- a **New chat** control and example questions.

Questions are single-turn; **New chat** clears the browser view. The server binds to `127.0.0.1` by default and has no authentication. Keep it local, or put it behind your own auth/reverse proxy before exposing it. Use `--host 0.0.0.0` only when you intend to do that. Security headers and the local-only default are in `dashboard/app.py`.

## Evaluate

```bash
python -m eval.run_eval --mode both
python -m eval.run_eval --mode offline
pytest -q
```

The runner writes `eval/results/latest_llm.md` and `eval/results/latest_offline.md`. Failures are reported, not hidden; the exit code is non-zero only for a crash or a misconfigured `--mode llm`.

## Model used

The committed full LLM run used **`llama3.2:3b`** through Ollama at `http://localhost:11434/v1`, temperature 0. I also spot-checked **`qwen2.5:7b-instruct`**: it answered correctly but took 66-108 seconds per warm request on this machine, so a 28-case run would exceed the time budget. The full 7B run was not committed.

The guide version is pinned by `guide_hash = 19fb1123` in the evaluation reports. The hash is computed from the parsed JSON content, so it survives CRLF/LF checkout differences.

## Results

| Mode | Overall | Answer | Partial | Decline | False answers | False declines | Citation accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|
| Offline (lexical retrieval) | 26/28 (92.9%) | 18/18 | 0/2 | 8/8 | 0 | 0 | 20/20 |
| LLM (`llama3.2:3b`) | 19/28 (67.9%) | 11/18 | 0/2 | 8/8 | 0 | 6 | 13/20 (65.0%) |

The full reports are in `eval/results/`.

**Failure analysis.** The most important result is **zero false answers in both modes**: no decline case was answered, including price, refunds, university credit, mentor names, mobile app, team discounts and prompt injection. The LLM's six false declines were four wrong citations (for example, citing §4 for a §3 assessment fact) that the number-grounding check rejected, plus two covered questions the model wrongly declined. The validator is deliberately strict: a false decline sends the learner to a human, while an invented number or deadline is irreversible.

Offline mode missed only the two partial cases. It is extractive, so it cannot express an `unanswered_part`; the LLM mode can. The LLM mode also had two partial cases that it did not flag or declined.

The set is small and partly seen. With 28 cases and zero false answers, the rule of three gives a 95% upper bound of about 11% on the true false-answer rate. This is a smoke test, not a launch gate. The retrieval layer was adjusted after seeing failures (plural stemming, multi-part sentence selection, a small phrase map), so the offline score is not a generalisation estimate. The next step is a larger evaluation from real, anonymised tickets; see `BUSINESS.md` §5.

## Design decisions

1. **Full-context prompting, with a deterministic safety net.** The guide is only about 330 words, so passing all of it is more robust than chunk retrieval: a retrieval miss would cause a false decline. The lexical retrieval layer is still built because it powers offline mode, cross-checks the LLM's citations, and is what a larger guide would need. RAG would be revisited when the guide grows.
2. **Declining is a first-class outcome.** Every layer is biased towards declining when unsure. The worst error is a confident wrong answer; a false decline only costs one human ticket.
3. **The LLM never writes the decline message.** Code renders a fixed decline that points to a mentor and the Help button (§6), so the model cannot improvise a price or refund policy.
4. **Validate model output in code.** Citations must exist and be real. An answerable reply must cite something. Every number in an answer must appear in the cited section's text (section markers such as `§3` are whitelisted). Invalid output becomes a decline, not a guess.
5. **Date arithmetic is code, not model output.** The access tracker uses `date` and `timedelta`; the answering model is told not to do arithmetic.
6. **Bounded, reproducible calls.** Temperature 0, JSON-only output, a 500-character input limit and a 60-second request timeout with an offline fallback.

## Make it yours: the access-deadline tracker

The most irreversible mistake in the guide is §5: **extensions cannot be granted after access has ended.** A learner who notices at week 13 has lost the chance. The tracker computes the end date in plain code (12 weeks, plus 4 if an extension was used) and nudges the learner when 14 days or fewer remain. Because the date arithmetic is deterministic, it carries zero hallucination risk, the opposite of asking an LLM to count weeks.

It is wired into the CLI as `access`, and as an optional `--enrolled` nudge on `ask`. `WARN_DAYS = 14` is an assumption, not a guide fact; the exact end-of-day cut-off should be checked on the course page.

## Assumptions

- The six-section guide is the only knowledge source.
- Access runs *through* the computed end date; the exact cut-off time is not specified.
- `WARN_DAYS = 14` is a product assumption.
- Questions are single-turn and English-only.
- The model never writes the decline text.
- Offline mode returns extractive guide text and cannot flag a partial answer.
- Guardrails are high-precision, not exhaustive; an unknown off-topic question is declined by retrieval's no-match rule.
- An empty `LLM_MODEL` means offline mode. Model quality and latency vary by provider.

## Limitations and next steps

- The 28-case evaluation is a smoke test, not a launch gate.
- The 3B model's citation errors cause false declines; a stronger hosted model is the first quality improvement.
- The validator grounds numbers but not every non-numeric phrase. The prompt and the decline bias reduce this risk, but a larger evaluation should include adversarial paraphrases.
- There is no live enrolment integration, no logging/monitoring pipeline, no multi-turn memory and no multilingual support. `BUSINESS.md` §4-§5 describes the monitoring, audit, kill switch and shadow-mode plan.
- The next two weeks should be a 200+ question evaluation from real anonymised tickets and a shadow-mode pilot; that replaces guesses with a real error rate.

## Repository note

`TODO(Aryan): the assignment asks for a public repository named intern-test-<first-name>; this one is Kintric-intern-test-Aryan. Rename it in GitHub Settings if you want to match exactly, or confirm the current name with Kintric. GitHub redirects the old URL.`

The take-home PDF and the build guide are intentionally not in this repository.

## Deliverables

- [`BUSINESS.md`](BUSINESS.md) — one-page business note.
- [`REVIEW.md`](REVIEW.md) — code review of the colleague's PR, by line number.
- [`AI_USAGE.md`](AI_USAGE.md) — tools, prompts, mistakes, human changes and verification.
- `eval/results/` — committed evaluation reports.
