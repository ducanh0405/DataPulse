# tests/eval/

The evaluation set for Ask: questions with the answer each one should get. A change to a prompt, a threshold or `app/metrics.yaml` re-runs it (`CONTRIBUTING.md`, "Done means").

| File | What |
|---|---|
| `question_prompt.md` | Prompt for drafting the questions with a chat assistant, and how to check the result |
| `ask_questions.yaml` | 32 questions, each with what the assistant should do (`expected`) |
| `holdout_prompt.md` | Prompt and rules for 10 fresh questions, scored once for an honest number |
| `holdout_questions.yaml` | Those 10 questions, with their `expected` part written before the first score |
| `english_prompt.md` | Prompt and rules for 10 fresh English questions, scored once for the first honest English number |
| `english_questions.yaml` | Those English questions (empty until pasted) |
| `document_prompt.md` | Prompt and rules for 10 fresh questions about the company documents, scored once for an honest number |
| `document_questions.yaml` | Those document questions (empty until pasted) |
| `fix_plan_holdout.md` | Why each of the 10 fresh questions missed, and the fixes in order, waiting for Bảo's OK |
| `results/` | Score reports from `scripts/eval_ask.py`, one per run, named by date and time (to the second) |

Run the score with `uv run python scripts/eval_ask.py` (uses the model in `config/demo.toml` and the key in `.env`; about 34 requests). Period, comparison and breakdown are scored as the user sees them, so "tháng trước" and "2026-10" count as the same month.

An `expected` part with `unsupported: <why>` is a question whose right answer Ask cannot give yet (for example several months shown one by one). It is still sent and always counts as a miss, so the score does not hide what is missing; the tests skip its lookup check.

Each miss in a report has a cause. Every question is also replayed with its expected form and no model (no requests). **Harness gap**: the replay misses too, so our code is wrong whatever model reads the question. **Model misread**: the replay is right, so the model filled the form wrong and no code check caught it. A test keeps the replay right on every question except the known bugs and the unsupported ones.

Each miss also has an effect: **wrong number shown** (Ask showed a number that is not the one asked for: the harmful kind) or **safe miss** (it asked back, confirmed or refused instead). `--model <name>` scores another model without changing `config/demo.toml`.
