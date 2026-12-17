# CLAUDE.md — Instructions for Claude

Read [`AGENTS.md`](AGENTS.md) in full; it holds the binding project rules. The points below are the ones Claude must apply in every session.

## GitHub is the source of truth

- This repository (`github.com/susin-d/mineloop`, branch `main`) is the single source of truth for design, decisions, components, wiring, test plan, CRM spec, code and evidence ([D-22](docs/DECISIONS.md)). Claude Docs, chat answers, attachments and project notes are working drafts; when they disagree with the repository, the repository wins.
- **Start every session** by pulling `main` and reading `AGENTS.md` and [`docs/HANDOFF.md`](docs/HANDOFF.md) before answering design or code questions.
- **Always update the repository.** Any change made in a session to a decision, design, component, wiring, test, CRM spec or program is committed here in that same session: edit and commit directly on `main`, keep commits small, and push `main` ([D-60](docs/DECISIONS.md)). Do not leave changes only in a chat, an attachment or an external doc.
- **Code lives here:** programs go under `code/<part>` (`hub`, `station1` Mega, `station2` Uno, `station3` NodeMCU pit node, `gsm`; [D-61](docs/DECISIONS.md), [D-63](docs/DECISIONS.md)) with setup notes in the folder README.
- **Log decisions** as new `D-XX` rows in [`docs/DECISIONS.md`](docs/DECISIONS.md); never renumber or rewrite old rows.
- **Finish every session** by updating the status and next tasks in [`docs/HANDOFF.md`](docs/HANDOFF.md).
- **External copies point back here:** when a Claude Doc or slide reuses repository content, label it "Source: github.com/susin-d/mineloop" and refresh it from the repository, never the other way round.

## Limits that still apply

- **Patent (D-21 superseded by [D-23](docs/DECISIONS.md)):** the repository is private, so commit all code, algorithms, calibration methods and test data here. Never make the repository public, or copy method details to public places, until the patent filing is confirmed.
- **Privacy and scale rules** in `AGENTS.md`: no phone numbers, PINs, passwords, keys, personal contacts, quarry identities, competition IDs, budgets, thresholds, mix ratios or block sizes.
- **Hardware safety:** never run `mineloop-sms` (`code/gsm`) or send serial commands to real hardware without the user's explicit go-ahead.

## Git mechanics in Claude sessions

- Always edit and commit on `main` ([D-60](docs/DECISIONS.md)): pull `main` first, commit there, and push `main`. Do not create topic branches or pull requests unless the user asks for one.
- If a pull request is requested, open it with the REST API (GraphQL is blocked): `gh api repos/susin-d/mineloop/pulls -f title='…' -f head='<branch>' -f base='main' -f body='…'`.
- Check links after adding or moving Markdown files.
