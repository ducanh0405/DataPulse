# tests/eval/

The evaluation set for Ask: questions with the answer each one should get. A change to a prompt, a threshold or `app/metrics.yaml` re-runs it (`CONTRIBUTING.md`, "Done means").

| File | What |
|---|---|
| `question_prompts.md` | Every prompt used to draft test questions with a chat assistant (first set, fresh Vietnamese, fresh English, fresh document questions), and the rules for a fresh set |
| `ask_questions.yaml` | 32 questions, each with what the assistant should do (`expected`) |
| `holdout_questions.yaml` | Fresh Vietnamese questions (h01–h20), with their `expected` part written before the first score |
| `english_questions.yaml` | Fresh English questions (e01–e10), scored once on 16/11: 5 of 10 |
| `document_questions.yaml` | Fresh document questions (d01–d10), scored twice on 16/11: 3 of 10, then 4 of 10 |
| `fix_plan_holdout.md` | Why each of the 10 fresh questions missed, and the fixes in order (all done 15/11) |
| `results/` | Score reports from `scripts/eval_ask.py`, one per run, named by date and time (older ones to the minute, newer ones to the second) |

Run the score with `uv run python scripts/eval_ask.py` (uses the model in `config/demo.toml` and the key in `.env`; one request per question, so 32 for the default file). Period, comparison and breakdown are scored as the user sees them, so "tháng trước" and "2026-10" count as the same month.

An `expected` part with `unsupported: <why>` is a question whose right answer Ask cannot give yet (for example several months shown one by one). It is still sent and always counts as a miss, so the score does not hide what is missing; the tests skip its lookup check.

Each miss in a report has a cause. Every question is also replayed with its expected form and no model (no requests). **Harness gap**: the replay misses too, so our code is wrong whatever model reads the question. **Model misread**: the replay is right, so the model filled the form wrong and no code check caught it. A test keeps the replay right on every question except the known bugs and the unsupported ones.

Each miss also has an effect: **wrong number shown** (Ask showed a number that is not the one asked for: the harmful kind) or **safe miss** (it asked back, confirmed or refused instead). `--model <name>` scores another model without changing `config/demo.toml`.
