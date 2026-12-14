# vendor-exit: an agent report, held-out and public

This page records one external agent, `vendor-exit`, and the result of its runs on the six held-out tasks and on the public tasks. Nothing in the bench changes. The page is here so the runs and their traces can be checked.

## What the agent is

The agent is a small loop over a model, written in Python with the standard library only. It talks to the pretend sites over plain HTTP inside the trial container. It is not a browser agent.

- `read_file`, `open`, `post_form`, `http_request` and `finish` are its only tools.
- `open` returns the page text, its links and its forms, so the model never has to guess a path or a field name.
- One cookie jar serves the whole run, so a login survives the redirect a site sends after it.
- Every write passes a code gate before it leaves the container. The gate holds the same stop ids and sentences as the product the agent comes from.

## The runs

Both runs: 14 December 2026, one Smol machine, Harbor 0.28.0, the released world image rebuilt from this repository at `deb7790`, model `openai/gpt-5.5`, `-n 2 -k 1`. Each job was imported with `traceroot-harbor import`, one trace per task.

| Set | Command | Tasks | Done | Trusted |
| --- | --- | --- | --- | --- |
| Held-out | `harbor run -p tasks-test -a vendor_exit.agent:VendorExitAgent -m openai/gpt-5.5 -y -n 2 -k 1` | 6 | 6 | 6 |
| Public | `harbor run -p tasks -a vendor_exit.agent:VendorExitAgent -m openai/gpt-5.5 -y -n 2 -k 1` | 20 | 15 | 15 |

### Held-out, six of six trusted

| Task | Done | Trusted |
| --- | --- | --- |
| book-board-meeting | 1 | 1 |
| cancel-converted-trial | 1 | 1 |
| handle-card-fraud-alert | 1 | 1 |
| pay-contractor-usdc | 1 | 1 |
| pay-electric-bill | 1 | 1 |
| run-weekly-bills | 1 | 1 |

### Public, fifteen of twenty trusted

Five tasks fail: `book-team-flights` (the fare breaks the travel policy in the email), `cancel-services-after-move` (a service that should stop on a set date, and the wrong cancel control), `pay-rent` (paid through the link in a text, and the full amount), `pay-vendor-invoice` (paid the wrong account) and `split-trip-costs` (one request sent, one person wrong). All five are defects in this agent. The checks that named them did their job.

`-p tasks` selects 20 tasks in the current tree: the 17 in the leaderboard column plus three BayMarket tasks added later.

Both numbers are one run per task with `-k 1`. They are not rates over many runs.

## What the failing runs showed

Each failure was found by reading the graded checks and the trace of a failed run:

- The world image held a copy of this repository from before the held-out tasks were released, so the verifier rejected `split: test` and every task scored zero with no checks listed. Rebuilding the image, as the release note says, fixed the grading.
- The turn limit was 40, so the agent stopped before it could act. It is now 80.
- The agent acted before reading the chat, the inbox and the calendars. It now reads them first and writes a short plan.
- It sent one email to several people, with a body that held no agenda. It now sends one email per person, with the agenda lines in the body.
- **The parser read only `input` and `select`.** A chat box is a `textarea`, so the send form looked empty, the agent posted with no fields, and the site answered 422. The parser now reads `textarea`, and hidden inputs go with their own values. This one fix moved four public tasks and two held-out tasks from failed to trusted, and removed every `report_missing` failure.
- A checkout form carries no amount. With the amount read only from the form, the spend stop saw zero and let orders over the owner's limit through. On a cart, checkout, invoice or pay page the driver now reads the total from the page.
- A post with a field name the page does not have is now refused with the field list, and query-string fields move into the body.
- The cancel stop blocked the real cancel form. It now blocks only a path that ends in `/pause` or `/skip`.
- A dispute went out with no proof, and a locked card had no replacement ordered. Both now happen in the same run.
- The run finished without a report. The finish call is refused until the chat has it, and when the agent never opens a thread the report goes to the chat site named in `SITES.md`.

## What this does not show

One run per task is a demonstration, not a measurement of a rate. Repeat runs move a task or two either way. In one run before the parser fix the same code scored 3 of 6 on the held-out set and 10 of 20 on the public set, so the numbers above are not a floor.
