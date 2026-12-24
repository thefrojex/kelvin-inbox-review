# Kelvin inbox review

The first decision was whether a ticket match was enough to reply. Three emails asked about the same technician, but the export could only tell us the appointment window. This pilot looks up tickets, drafts straightforward status updates and puts exceptions in front of an agent.

[Try the live demo](https://thefrojex.github.io/kelvin-inbox-review/report/inbox-review.html) · [Client note](client-note.pdf) · [All 24 decisions](report/decisions.json) · [Tests](test_review.py)

### Try the queue

Open **report/inbox-review.html** in a browser. It runs offline. Start with Urgent, then check Drafts against the ticket evidence. Search by message ID, subject or ticket number. Use **Looks right** or **Needs correction** to rate the recommendation, then **Export feedback** before closing or refreshing. The download contains message IDs, suggested routing, a draft flag and ratings. It does not include email text. No button sends email, changes tickets or alerts staff.

The sample is historical. Never send a draft from this replay. The suggested team roles are placeholders for Kelvin to confirm.

## Reproduce

Use Python 3.10 or later from the repository root. No packages, API keys or network access are required.

```sh
python3 review.py sample.json --out rerun
```

Open `rerun/inbox-review.html`. To run the eight regression tests separately, use

```sh
python3 -m unittest -v
```

To use the original file, pass its path in place of sample.json. For example, if it is in the same folder, run the following command.

```sh
python3 review.py "client-inbox.json" --out original-run
```

The included sample keeps all 24 messages and 13 ticket rows, removes the client brief and masks a phone number and an identity number. Both inputs produce the same report. The script reads only inbox and open_tickets_export. Keep review.py and queue.html together. Open the generated inbox-review.html, not the unpopulated queue.html template.

## Reading the results

The replay ends at 16:40 IST on 11 December 2026. Ticket evidence is from 07:00 IST. The timestamps determine the replay date. The export includes two closed records despite its label.

**report/decisions.json** has a chronological row for every message, with its source ID, ticket lookup, suggested owner, reason, next step and optional draft. The item field points to the message anchoring the review item. The linked emails remain individually visible. Queue counts are by item. A draft belongs only to the latest message in an eligible group.

| Queue | Items | Source emails | Suggested handling |
| --- | ---: | ---: | --- |
| Urgent | 1 | 1 | Human safety response |
| Review | 10 | 12 | Staff checks and follow-up |
| Drafts | 8 | 9 | Verify sender and live record before using any wording |
| Other | 2 | 2 | Supplier and sales mail outside support |
| Total | 21 | 24 | No outbound actions |

Try m11 for the safety override, m03 for the complaint on a closed record, m08 for restricted content, m14 and m21 for distinct lookup failures, and m24 for a Hinglish draft. The three messages about SR-40112 are shown together for dispatch. The two about SR-40099 receive one suggested reply. Without sender and thread IDs these are possible links only. Check them individually before resolving any request.

## Limits and controls

- Local rules identify risk and service intent. The program makes no model calls. The small English and Hinglish vocabulary will miss unfamiliar phrasing. Unrecognised requests go to staff, and the rules cannot guarantee detection of all hazards or personal information.
- A draft requires one exact ticket after normalising case and common SR separators, familiar status language and a supported ticket state. Missing, partial, ambiguous or duplicate references cannot populate drafts. Conflicting intents on the same exact reference block status drafting.
- The snapshot must precede or equal receipt and fall on the replay date. Scheduled visits require a valid, future-day window. Unassigned and awaiting-part records must have no visit date or slot. These checks do not establish freshness or ownership.
- The public example uses fictional correspondence. Reports contain message text and service data, so keep any real runs private. The identity message is withheld, and common contact patterns are masked. No attachments, sender data, prior replies, refund ledger, approved policies or live dispatch information were available.
- Before live use, validate on more labelled mail, agree on escalation owners and response times, check sender identity and current ticket state, and track duplicate replies by conversation. Keep manual handling in place during evaluation. The tests are regression checks, not an accuracy estimate.

## What I would change first

Replace the static ticket lookup with a read-only check that verifies the sender against the live booking. A matching reference is useful for an agent, but anyone who knows a ticket number could type it into an email. Until identity and current status are verified, the tool has no send path.

## A week at 1,800 emails

At five working days a week, that averages 360 messages a day across three agents. For a pilot, read new messages from a restricted mailbox, track message IDs to avoid replaying work, and route safety alerts to an on-call person with an acknowledgement deadline. Keep agents in the existing inbox. Sample the decisions daily, record corrections in a restricted log, and measure response time and missed escalations alongside edits.

The current program costs zero in model fees. The main variable is staff time. If review adds 30 seconds per email, that is 15 team hours a week, or 5 hours per agent. At an illustrative ₹300 per hour, the extra review would cost ₹4,500 a week before any time saved. Measure net handling time before budgeting. This excludes integration, hosting and support.

## How Codex was used

Codex read the fictional brief and sample, generated the Python rules, browser interface, tests and client note, and ran the checks. Testing on the original data exposed a 12-digit callback number being mistaken for an identity number. The revised rule masks the phone while keeping the repeat repair complaint visible. A regression test covers both cases.
