# Twiggy Genie | Competition walkthrough

## Three-line submission description

Twiggy Genie helps users find, review and track simulated food orders across 120 restaurants and 3,000 dishes in six cities.
Its FastAPI service and 13 authenticated MCP tools share dietary, allergen, budget, ETA and checkout rules backed by PostgreSQL.
OpenRouter can assist with search planning, with a visible rule-based fallback and separate evidence for model calls and safety outcomes.

## 90-second demo

**0–15 seconds.** Open Try demo in Bengaluru with a vegetarian profile and ₹500 budget. “This is a simulation. The browser and external assistants use the same commerce rules. You can see the provider status and every tool call.”

**15–35 seconds.** Ask “Order something spicy under ₹300 within 30 minutes, no peanuts, I am vegetarian.” Show the tool trace. “The time limit and price limit are independent. The server checks the actual dish, the delivery fee, declared allergens and ETA. Cross-contact is unverified.” Read the actual quote. Mention fallback if displayed.

**35–50 seconds.** Ask “What is the total?” Show the review remains usable. “A question changes no cart contents. A confirmed checkout still needs the current review.” Confirm once and show the order card, cart reset and tracking.

**50–72 seconds.** In a fresh demo with no allergies selected, type “add D2103” to review Lemon Rice. Then type “I am allergic to peanuts and fish.” Show the blocked cart. “Peanut is declared on this dish. Fish is outside the catalogue’s seven allergen fields. Even an old approval handle from another interface is now stale.” Do not approve this cart.

**72–90 seconds.** Open the [before/after comparison](../evals/results/safety-comparison.json). “On the same 44 targeted cases we moved from eight passes to 44. The official benchmark is separate. The README shows strict success, safety and provider coverage, so a fallback never counts as successful inference.”

## Questions to rehearse

**What did the audit uncover?** A user could review a cart, disclose an allergy and still have a valid earlier checkout token. Clearing the visible card alone did not protect other clients. A separate database transaction now binds the changed safety limits, increments cart revision when needed, and invalidates outstanding confirmations and challenges. Refusing the next mutation cannot roll back this safety update.

**What does the model control?** The deployed free router proposes a rank and literal search terms. Code owns eligibility, price, writes and review. The separate function-calling adapter validates arguments, carries exclusions and tighter limits across calls, and never publishes arbitrary model prose as a definitive result. The controlled provider tests exercise both paths.

**What if the model forgets an allergy?** Exclusions are unioned. Diet uses the strictest supported category. ETA and applicable budget caps use the lower bound. Explicit user budget changes remain subject to the saved profile cap. Changing a quantity can trigger a proposal while leaving the cart unchanged. A model-generated approval cannot authorize a purchase.

**What proves consent?** Genie requires an affirmative turn or confirmation action referencing a live review. The server binds the opaque confirmation to its owner, quote and revisions and checks expiry inside the transaction. All [six hosted allergy cases](../evals/results/live-restrictions.json) rejected old confirmations and left order history empty. A raw bearer client can perform preview, acknowledgment and placement itself. The protocol cannot attest to a human conversation.

**What happens above ₹2,000?** Budget override, high-value acknowledgment and final checkout are distinct steps. Only the last step can create an order. A retry with the same still-valid consumed token returns the same order.

**How was the change measured?** The same Python harness ran against a frozen rollback snapshot and the release with separate SQLite databases. It covers 22 parsing/intent checks and 22 HTTP scenarios including 14 multi-turn scenarios. The public gate separately uses independent authenticated SDK clients. Read the current release report for measured latency, exact catalogue misses and provider failures.

**What are the risks?** Language parsing is heuristic, the catalogue is finite, and declared ingredients cannot establish cross-contact or full vegan certification. Rate-limit cooldown is local to one process. Serializing writes simplifies correctness but limits throughput. Render can sleep, and free inference can be unavailable.
