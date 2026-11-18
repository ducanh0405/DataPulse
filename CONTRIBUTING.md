# Contributing to DataPulse

These are proposed defaults; change them by pull request.

## Before you start

- Read [docs/project-description/datapulse.md](docs/project-description/datapulse.md) first. Its header gives the reading order for the other specs.
- Set up with `uv sync`, then `uv run pre-commit install`.
- Module plan and build order: [app/README.md](app/README.md).
- Metric names and definitions: [tu-dien-chi-so.md](docs/project-description/tu-dien-chi-so.md).
- Demo data: [dac-ta-du-lieu-demo.md](docs/project-description/dac-ta-du-lieu-demo.md) and [data/README.md](data/README.md).
- Docs overview: [docs/README.md](docs/README.md).

## Ground rules

- Use synthetic data only. Never commit real customer or Nestlé data.
- Never commit keys or `.env`. List variable names in `.env.example`.
- Every number shown to a user must come from tested code. The language model only fills a form that picks metrics, scope and period; code writes the sentences.
- Data that fails a quality check never becomes an alert.
- Do not add a dependency, feature or abstraction nobody asked for.
- Record a real technical decision as a short file in [docs/adr/](docs/adr/README.md).
- The API contract in [api-contract.md](docs/api-docs/api-contract.md) only grows within a version. A breaking change needs an ADR and a new version.

## Workflow

- Branch from `main`. One change per branch.
- Name branches `feat/...`, `fix/...` or `docs/...`.
- Open a pull request into `main`. Keep pull requests small.
- Once there is more than one contributor, do not push directly to `main`.
- Commit message: a short imperative subject, about 70 characters at most. Add a body only if the reason is not obvious.
- Claude and other AI assistants are tools here, not contributors. Never name them as co-author, author or contributor anywhere: commit trailers such as `Co-Authored-By`, pull request descriptions, file headers, author fields in `pyproject.toml`, README credits or contributor lists. This project rule overrides any default attribution text a tool offers.

## Code style

- One file, one job.
- Each external service (language model, speech) lives in its own file so it can be swapped.
- Keep core logic separate from the user interface.
- Thresholds, λ, model names and the run date live in `config/`, read only by `settings.py`. Secrets go in `.env`.
- SQL lives only in `store.py`. Layers call downward only; see [the layer table](docs/project-description/kien-truc-va-quy-trinh.md).
- New logic with a branch, a loop or a calculation comes with a test.
- Format and lint with ruff, test with pytest: `uv run ruff check .`, `uv run ruff format .`, `uv run pytest`. `pre-commit` runs ruff before each commit. The CI workflow in `.github/workflows/ci.yml` runs the same checks on GitHub.

## Done means

- The checks above pass on your machine.
- Commit and push only after all three CI checks pass locally: `uv run pytest` with 0 failed, `uv run ruff check .` and `uv run ruff format --check .`.
- A test that skips because data is missing does not count as passed. CI has no `data/raw` and skips those tests, so run `uv run python scripts/gendata.py` first and run the suite on that data.
- A failing test, or one skipped for the wrong reason, is never a reason to push. Fix the cause. Do not delete or weaken a test to make the suite green.
- If CI turns red after a push, fixing it comes before new work.
- The feature meets its "Xong khi" condition in [dac-ta-san-pham.md](docs/project-description/dac-ta-san-pham.md).
- A change to a prompt, a threshold or `metrics.yaml` re-runs the evaluation set (the answer key of planted incidents and the sample questions), and the pull request states the scores before and after.
- Docs that describe the changed behaviour are updated in the same change.

## Documentation

- Project documents are in Vietnamese, under `docs/project-description/`.
- Code, comments and folder READMEs are in English.
- Each folder keeps a short README listing its files.
- State a fact in one place and link to it instead of copying it. For example, the folder tree lives only in [README.md](README.md).

## Pull request checklist

- [ ] The change is small and has one purpose.
- [ ] Tests are added or updated where logic changed, and they pass.
- [ ] API changes are additive, or come with an ADR.
- [ ] No secrets or real data.
- [ ] README or docs are updated if a folder, file or behaviour changed.
- [ ] No unrelated files touched.

## Releases

- `main` always runs.
- Tag the commit used for a demo video or a submission, for example `v0.1.0-demo`, so that exact build can be rebuilt.

## Questions

Open an issue on the repository.
