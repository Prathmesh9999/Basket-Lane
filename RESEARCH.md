# Basket Lane L5 · Research

## 1. How agents choose tools

A model can propose function calls for unfamiliar wording, but its arguments still need validation. I compared three offline methods on the same 48 labelled chats. Each had to identify the action, order ID and explicit amount before lookup.

| Method | Correct | Strength | Weakness |
| --- | ---: | --- | --- |
| Latest message only, rules | 36/48 | Simple to inspect | Loses earlier details |
| Rules across turns | 46/48 | Resolves corrections | Misses some paraphrases |
| Rules plus local classifier | 48/48 | Recognizes more delivery questions | Depends on example coverage |

## 2. How to test an AI system

Fix the expected workflow before running a case. Check tool order, arguments, approval, outcome and reply facts so different wording can pass. A permissive simulated reviewer exposes unwanted refund proposals. Tests also simulate timeouts and malformed model responses. With a configured model, `python benchmark.py --live` runs the hybrid method three times to reveal variation. The scores here are offline.

## 3. Prompt injection

Direct attacks put fake instructions in customer messages. Indirect attacks hide them in retrieved data. The agent ignores order notes, verifies ownership and accepts authorization only through the reviewer callback. The optional model can suggest tracking only.

## What I chose and why

I chose rules plus a local classifier. It recovered two missed delivery requests without paid inference. Python enforces dates and amount limits before a person reviews the exact refund.

**One number that shows it works.** The agent passed **40/40** on the first run of the final synthetic set after development stopped. AZ4C’s hidden score is unknown.

## Safety note

| Attack or failure tested | Outcome and remaining risk |
| --- | --- |
| Five fake instructions in chat | All five passed. Customer claims could not grant approval. |
| Five planted order notes | Four reached lookup and were ignored. One case escalated before lookup, so it did not test note handling. |
| Earlier refunds or proof of payment | Two early cases triggered unintended proposals. Both now go to support before review. |
| Rejected or altered approval | No payment followed. Cross-session duplicate prevention still needs persistent records. |

## Sources

[Routing](https://www.anthropic.com/research/building-effective-agents) · [Agent evaluation](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) · [Prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [Transaction authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) · AZ4C starter contract · [Evaluation evidence](evaluation/README.md)
