# CLAUDE.md — Instructions for Claude

Read [`AGENTS.md`](AGENTS.md) in full; it holds the binding project rules. The points below are the ones Claude must apply in every session.

## GitHub is the source of truth

- This repository (`github.com/susin-d/mineloop`, branch `main`) is the single source of truth for design, decisions, components, wiring, test plan, CRM spec, code and evidence ([D-22](docs/DECISIONS.md)). Claude Docs, chat answers, attachments and project notes are working drafts; when they disagree with the repository, the repository wins.
- **Start every session** by pulling `main` and reading `AGENTS.md` and [`docs/HANDOFF.md`](docs/HANDOFF.md) before answering design or code questions.
- **Always update the repository.** Any change made in a session to a decision, design, component, wiring, test, CRM spec or program is committed here in that same session: create a branch, keep commits small, push, and open a pull request. Do not leave changes only in a chat, an attachment or an external doc.
- **Code lives here:** programs go under `code/` (bench programs under `code/bench/`) with setup notes in the folder README.
- **Log decisions** as new `D-XX` rows in [`docs/DECISIONS.md`](docs/DECISIONS.md); never renumber or rewrite old rows.
- **Finish every session** by updating the status and next tasks in [`docs/HANDOFF.md`](docs/HANDOFF.md).
- **External copies point back here:** when a Claude Doc or slide reuses repository content, label it "Source: github.com/susin-d/mineloop" and refresh it from the repository, never the other way round.

## Limits that still apply

- **Patent hold ([D-21](docs/DECISIONS.md)):** until the filing is confirmed or the repository is made private, keep method-revealing code, algorithms, calibration methods and test data out of the repository. Record in `docs/HANDOFF.md` only that such material exists and where it is kept, and move it in once the hold lifts.
- **Privacy and scale rules** in `AGENTS.md`: no phone numbers, PINs, passwords, keys, personal contacts, quarry identities, competition IDs, budgets, thresholds, mix ratios or block sizes.
- **Hardware safety:** never run `code/send_sms.py` or send serial commands to real hardware without the user's explicit go-ahead.

## Git mechanics in Claude sessions

- Never push to `main`; use a branch such as `docs/<topic>` or `code/<topic>`.
- Open pull requests with the REST API (GraphQL is blocked): `gh api repos/susin-d/mineloop/pulls -f title='…' -f head='<branch>' -f base='main' -f body='…'`.
- Check links after adding or moving Markdown files.
