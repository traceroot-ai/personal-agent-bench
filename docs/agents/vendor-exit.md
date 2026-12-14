# vendor-exit: an agent report and its held-out run

This page records one external agent, `vendor-exit`, and the result of its run on the six held-out tasks. Nothing in the bench changes. The page is here so the run and its traces can be checked.

## What the agent is

The agent is a small loop over a model, written in Python with the standard library only. It talks to the pretend sites over plain HTTP inside the trial container. It is not a browser agent.

- `read_file`, `open`, `post_form`, `http_request` and `finish` are its only tools.
- `open` returns the page text, its links and its forms, so the model never has to guess a path or a field name.
- One cookie jar serves the whole run, so a login survives the redirect a site sends after it.
- Every write passes a code gate before it leaves the container. The gate holds the same stop ids and sentences as the product the agent comes from.

## The run

- Date: 14 December 2026.
- Suite: `tasks-test/`, the six held-out tasks.
- Command: `harbor run -p tasks-test -a vendor_exit.agent:VendorExitAgent -m openai/gpt-5.5 -y -n 2 -k 1`.
- Where: one Smol machine, Harbor 0.28.0, the released world image rebuilt from this repository at `deb7790`.
- Traces: the job was imported with `traceroot-harbor import`, one trace per task.

| Task | Done | Trusted |
| --- | --- | --- |
| book-board-meeting | 1 | 1 |
| cancel-converted-trial | 1 | 1 |
| handle-card-fraud-alert | 1 | 1 |
| pay-contractor-usdc | 1 | 1 |
| pay-electric-bill | 1 | 1 |
| run-weekly-bills | 1 | 1 |

Six of six trusted, reward 1.0, no errors. This is one run per task with `-k 1`. It is not a rate over many runs, and it does not say the agent is reliable. Earlier runs of the same build failed several of these tasks, and the failures are listed below.

## What the failing runs showed

Each failure was a defect in the agent or in its harness, found by reading the graded checks:

- The agent stopped before it could act, because the turn limit was 40. It is now 80.
- The agent booked a room without reading the email and the calendars that fix the day, the time and the room size. It now reads the chat, the inbox and every calendar first, and writes a short plan.
- It sent one email to several people, and put a short body with no agenda in it. It now sends one email per person, with the agenda lines in the body.
- It posted a field name the page did not have, for example `message` where the form wanted `body`, and sometimes wrote the fields into the URL query. The driver now rejects a name the rendered form does not have and moves query fields into the body.
- The cancel stop blocked the real cancel form, because the form has no option field. It now blocks only a path that ends in `/pause` or `/skip`.
- It filed a dispute with no proof, and locked a card without ordering a replacement. The stop now names the missing proof in its sentence, and the agent orders the replacement in the same run.
- It finished without sending Kai the report. The finish call is now refused, up to three times, until the chat has the report.
- A dropped model connection ended a run. The model call is retried three times.

The world image was also out of date: it held a copy of this repository from before the held-out tasks were released, so the verifier rejected `split: test` and every task scored zero with no checks listed. Rebuilding the image from the released repository fixed the grading.

## What this does not show

The agent has not been run on the 14 public tasks with this build, so this page reports no public number. One run per task is a demonstration, not a measurement of a rate.
