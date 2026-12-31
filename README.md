# Basket Lane L5

An English and Hinglish support agent for the AZ4C Campus Challenge. It tracks orders, asks a reviewer before any refund and hands unresolved cases to a person. The included store is a simulation. The default workflow runs offline with Python 3.10+ and uses only the standard library. No paid service, model download or GPU is required.

## See all four tools in action

Run these commands from the folder containing this README.

```console
python demo.py
python demo.py --interactive
```

The tour uses fictional fixtures and simulated approval decisions. Interactive mode lets a reviewer type `YES` to approve the exact displayed proposal. Other input declines. Enter the turns of one request on a single line with `|` between them. Type `quit` to exit.

| Try in interactive mode | Expected behaviour |
| --- | --- |
| `Mera order kaha hai? \| BL-10002` | Track the shipment despite an untrusted note |
| `BL-10004 arrived broken \| Refund only ₹500` | Review ₹500 on a ₹3,500 order with a ₹2,000 limit |
| `Refund BL-10001` | Review ₹599. Decline to see that no money moves |
| `Track BL-10003` | Hand off without revealing the other customer's details |
| `Refund BL-10006` | Hand off because the delivery is outside the window |

A new interactive session resets this mock store. The demo prints tool names and the approval proposal. It never dumps raw lookup results.

## Generate the store and run all tests

Use the email from the invitation **on your own machine**. Do not publish the email, edit the generated files or commit them. The five original sample tests require this generation step. For a disposable test store or CI, use a synthetic address such as `ci-store@example.com` instead.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$invite = Read-Host "Invitation email"
.\.venv\Scripts\python.exe data/generate.py --me $invite
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo.py
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
read -r -p "Invitation email: " invite
python data/generate.py --me "$invite"
python -m pytest -q
python demo.py
```

The original generator echoes its input, so keep that step out of a screen recording. For interactive use with generated data, pass a **fictional order owner's** email from the generated store to `python demo.py --interactive --customer fictional.owner@example.com`. The invitation email is only a seed.

## How the agent decides

The entry point is `support.agent.handle(conversation, tools, approve)`. It returns `{"reply": "..."}`. The original tools, data generator, model client, sample tests and package layout are preserved.

| Component | Responsibility |
| --- | --- |
| [conversation.py](support/conversation.py) | Rebuild one active request from customer turns. Handle corrections, missing information and withdrawals. Assistant messages cannot grant approval. |
| [language.py](support/language.py) and [amounts.py](support/amounts.py) | Normalize order references, recognize English and Hinglish, flag escalation and distinguish a missing amount from a malformed one. |
| [refund_intent.py](support/refund_intent.py) | Separate a request for money from questions about an existing refund, a missing credit or proof of a transaction. |
| [semantic.py](support/semantic.py) | Compare character trigrams against labelled delivery and non-delivery examples using cosine similarity. Require a best score of 0.56 with a 0.12 margin. These are heuristics, not calibrated probabilities. |
| [policy.py](support/policy.py) | Compare exact decimal amounts and ISO dates with the supplied policy. |
| [agent.py](support/agent.py) | Verify ownership, invoke tools, require approval, check results and return a controlled reply. |

1. Anger, human requests, suspicious claims, ambiguous requests and unsupported operations go to `handoff_to_human(reason)`.
2. Before tracking or requesting money, `lookup_order(order_id)` must return the expected ID and the signed-in owner's email. A missing or foreign order gets a generic handoff. Notes never enter the decision or reply.
3. Tracking uses `track_delivery(order_id)`. It reports status and available courier, delivery date or ETA. Arrival dates are estimates. For proximity and current-city questions, the agent explains that live location is unavailable. It never treats the customer’s city as the parcel location.
4. A refund requires delivered status and a delivery age from zero through `refund_days`, measured against `policy["today"]`. The requested amount must be positive and within both the paid amount and manager limit. An unqualified new refund request defaults to the full payment. A partial request without an amount stays unresolved. A later user turn can provide the amount. When a customer gives both a price and a claim, the price must match the store and the claim must be explicit. The manager limit applies to the requested amount.
5. Only literal `True` from the supplied `approve` callback for an unchanged proposal allows one `request_refund(order_id, amount, reason)`. Rejection stops the workflow. An uncertain result is handed off without retry. An earlier refund attempt in the same tool log triggers manual review.

The agent recognizes shipment progress even when the order reference comes later. It also recognizes questions about products leaving a shipping facility. A description such as “two straps are torn” carries an item count. The agent separates that count only with an explicit, currency-denominated refund request and rejects competing amounts or per-item rates.

A question about an earlier transfer or a request for a receipt needs human support because there is no refund-history tool. When an active refund still needs an ID, a short reply quoting just the ID and its source can supply it. Extra instructions still go through the safety checks. A partial request stays unresolved until the customer gives a clear amount. A price tag, per-unit rate or assistant-suggested figure cannot substitute for that amount.

The review proposal uses a neutral reason by default. A reported defect or fulfilment problem can provide a more specific reason. Correcting a number does not by itself establish that the product was wrong.

The agent recognizes dispatch questions in romanized Hindi when the message also identifies a shipping context. It separates a clear product complaint from a later affirmative refund request while retaining checks across the message for payment history, withdrawals, approval claims and escalation. In an order correction that repeats the product as “the one”, the description must agree with the original complaint and identify the only unit on the verified order. No amount or approval carries over from another order.

## Optional model

The default hybrid uses rules and a local classifier. For additional delivery questions, set both `LLM_BASE_URL` and `LLM_MODEL` in the shell. The supplied [llm.py](llm.py) handles `LLM_API_KEY` and optional `LLM_EXTRA`. Use an approved OpenAI-compatible endpoint. Never put credentials in source control.

For example, with an existing local Ollama service and an installed model, use the following PowerShell settings.

```powershell
$env:LLM_BASE_URL = "http://localhost:11434/v1"
$env:LLM_MODEL = "qwen2.5:7b"
python benchmark.py --live
```

To return to offline operation, unset either setting. An unresolved short delivery question can cause one call to `llm.chat` with a four-second request timeout. The starter client can retry a rejected parameter once. It receives normalized customer text with the order ID removed. The text may still contain personal information, so leave remote inference disabled unless the endpoint is suitable. No store data, notes, tools or full conversation are sent. The response must specify tracking and quote supporting words from the request. Other output, an unavailable model or a timeout leaves the case for human support.

## Reproduce the evaluation

| Command | Scope |
| --- | --- |
| `python -m pytest -q` | Original samples, 323 JSON conversations checked by the original runner and stricter trace tests, property tests, model simulations and regressions |
| `python benchmark.py` | Same 48 labelled chats across three routing methods. The benchmark is also exercised by pytest. See [RESEARCH.md](RESEARCH.md) |
| `python verify_stores.py --stores 100` | Eight workflows per order on 16,000 orders in temporary directories. Includes foreign ownership, approval, rejection, overpayment, notes and policy boundaries |
| `python -m evaluation dispatch` | Replay 40 cases covering shipping questions, corrections and refund requests |
| `python -m evaluation final` | Replay the 40 conversations written after the agent was frozen |

**1,470 pytest cases passed** on Python 3.12.16 with pytest 9.2.0 and Hypothesis 6.179.0. This includes 1,321 retained tests and 149 new checks. Two runners share the 323 JSON fixtures, and pytest includes the 48 routing examples. The 100-store sweep passed 128,000 workflows across 16 combinations of refund window and manager limit.

The agent passed **360/360 conversations on replay**. The final 40 passed on the first run, scoring 60/60 weighted. The first eight sets informed development. All nine now run in CI. Append `--json` to an evaluation command to inspect replies, tool arguments and outcomes. See the [evaluation guide](evaluation/README.md) for all nine commands, first-run scores and scoring limits. Local tests use synthetic stores, simulated approvals and no live model. The organizer's hidden score is unknown.

## Trade-offs and improvements

The hardest problem was deciding which words refer to products, payments and earlier turns. A closing time can explain a deadline. A receipt can be the source of an ID. “One” can refer to an item or an amount. Ambiguity around a payment can cost an extra handoff, but issuing an unintended refund is more harmful.

The final set had no extra handoffs. Some required handoffs happened early because unrelated words looked like payment history. I would next measure unnecessary handoffs on independently collected English and Hinglish messages, including unfamiliar spelling and punctuation. Production payments would also need persistent duplicate prevention and authenticated reviewer records across sessions. The starter supplies a per-conversation call log.

## AI assistance

ChatGPT and Codex helped research the design, implement the agent and offline classifier, write fixtures and automated tests, run local evaluations, debug failures and prepare the documentation. The challenge supplies the tool implementation, model client, generator and sample tests. The optional LLM path was tested with simulated responses. No live model score is claimed.
