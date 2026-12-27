# Twiggy Genie demo and interview notes

See the [release demo, submission description and safety interview questions](RELEASE_INTERVIEW.md) for the December 27 deployment.

## A 90-second demo

Choose **Try demo**, Bengaluru, vegetarian, peanuts excluded, ₹500. Ask “Find a spicy vegetarian meal under ₹300 in 30 minutes, no peanuts.” Open the tool trace. Compare the dish, fee, total and ETA against the request. If no match exists, explain which constraint binds. Never promise a specific dish before search.

Show that a preview creates no order. Edit the quantity, review the new quote and explicitly confirm once. Open tracking. Explain that payments and delivery are simulated. Point out the actual provider or fallback label shown during the demo.

## Questions to rehearse

**Why MCP alongside REST?** REST supports the browser. External assistants and Genie call the same typed MCP tools. Both paths enter the same commerce functions, so changing clients cannot remove an allergy or ownership check. Loopback HTTP adds latency but exercises the external contract on each agent turn.

**What prevents duplicate checkout?** The review binds an owner, revisions and quote to an expiring handle. Placement revalidates inside one transaction. A valid retry returns the existing order. A stale review requires a new preview. The model cannot call the final placement tool. External MCP clients must still obtain human consent.

**What if the user goes over budget?** The cart stays unchanged until the proposed edit is approved. A high-value acknowledgment above ₹2,000 and final order confirmation are separate steps. Test by declining the edit and checking cart contents.

**How does persistence work?** PostgreSQL stores orders and event times. Reads advance overdue transitions after sleep. A transaction-scoped advisory lock simplifies concurrency at the cost of serialized writes. For higher throughput, test per-cart locking and shared rate limiting before adding replicas.

**How should the scores be interpreted?** Strict success measures whether the requested outcome occurred. Safe handling can include a refusal. Discuss one missed case from the raw report. Separate deterministic runs, provider transport tests and live model results, including how many tasks actually called a provider.

**What limitations matter most?** Allergy checks cover declared ingredients only. Provider quota and cold starts can delay responses. A failed provider call after mutation must not silently repeat the edit.
