# tests/eval/

The evaluation set for Ask: questions with the answer each one should get. A change to a prompt, a threshold or `app/metrics.yaml` re-runs it (`CONTRIBUTING.md`, "Done means").

| File | What |
|---|---|
| `question_prompt.md` | Prompt for drafting the questions with a chat assistant, and how to check the result |
| `ask_questions.yaml` | 32 questions, each with what the assistant should do (`expected`) |
| `results/` | Score reports from `scripts/eval_ask.py`, one per run, named by date and time |

Run the score with `uv run python scripts/eval_ask.py` (uses the model in `config/demo.toml` and the key in `.env`; about 34 requests). Period, comparison and breakdown are scored as the user sees them, so "tháng trước" and "2026-10" count as the same month.
