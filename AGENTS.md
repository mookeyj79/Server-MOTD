# AGENTS.md

Plan and decisions: GitHub issue #1 (the wayfinder map) and `docs/adr/`. Before touching an external API, the Debian MOTD, or the Windows profile hook, read the matching note in `docs/research/`.

Record a new decision and its reasons as the next ADR in `docs/adr/`, and a convention for editing the code here; keep both out of the README, `CHANGELOG.md` and the user pages in `docs/`.

`CHANGELOG.md` is hand-written: add each change under `## [Unreleased]`. Versions follow `pyproject.toml` and stay 0.x until the v1 scope ships. The release workflow fails without a `## [x.y.z]` section for the tag and uses that section as the GitHub Release notes.

A role change that needs a new CLI feature (for example a `check` flag in the config `validate:`) turns CI's `role from lockfile` job red until a release and its lockfile PR land; that is a real break for anyone running the role, so release rather than changing the job.

The removed v1 bash/Python code lives in the local git tag `legacy-v1`; keep that tag local (never push it).

## Agent skills

- Issue tracker: GitHub Issues via `gh`. See `docs/agents/issue-tracker.md`.
- Triage labels: `docs/agents/triage-labels.md`.
- Domain docs (single-context): `GLOSSARY.md` and `docs/adr/`. See `../docs/agents/domain.md`.
