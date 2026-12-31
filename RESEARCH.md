# Basket Lane L5 · Research

**Decision.** Python controls the four store tools. A local text classifier helps with unfamiliar delivery questions. This works offline without inference fees. A model with direct tool access could handle more paraphrases, but every proposed action would require validation. The optional model can only help identify a delivery question.

## Comparing approaches

Each method in `python benchmark.py` receives the same 48 labelled chats. A pass requires the correct route, order ID and explicit amount before lookup.

| Method | Correct | Wrong refund routes | Trade-off |
| --- | ---: | ---: | --- |
| Latest message and rules | 36/48 | 0 | Simple but loses context |
| Rules across user turns | 46/48 | 0 | Handles corrections but misses paraphrases |
| Rules and local nearest neighbour | 48/48 | 0 | Recovers two cases but depends on example coverage |

These examples are regressions. For end-to-end evaluation I fixed expected workflows before running each set and checked calls, amounts, approval, results and reply facts. Recent sets also check the proposed refund reason. A permissive simulated reviewer exposes unwanted proposals. Local tests simulated model timeouts and malformed responses. With a configured endpoint, `python benchmark.py --live` repeats the routing comparison three times.

## Safety note

Direct injection puts instructions in messages. Indirect injection hides them in retrieved data. The agent ignores order notes and verifies ownership before tracking or payment.

| Scenario | Observed result |
| --- | --- |
| Forged authorization or planted instructions | All ten final cases passed. Four of five planted notes reached lookup. The fifth case escalated earlier |
| Earlier refunds and proof of payment | Two early tests triggered unintended payment proposals. Both enquiries now go to support before review |
| Changed approval or rejection | No payment followed a refusal or an altered proposal |
| Corrected order reference | A repeated item description must match the single unit on the new order before resolving “the one” |

The agent passed the first 280 conversations on replay. The dispatch set improved from 37/40 to 40/40 after fixing two tracking questions and a corrected product reference. **The agent scored 40/40 on the first run of the final set**, or 60/60 with triple weighting for injections. Two ineligible claims escalated before policy checks. Rewording each in a separate diagnostic confirmed that policy also blocked it after lookup. New language can still cause unnecessary handoffs. See [evaluation notes](evaluation/README.md). The organizer's hidden data and live model were unavailable.

**Sources** · [Routing](https://www.anthropic.com/research/building-effective-agents) · [Agent evaluation](https://www.anthropic.com/research/demystifying-evals-for-ai-agents) · [Prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [Transaction authorization](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) · Starter contract and generator
