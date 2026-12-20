# Seven-minute demonstration

Preparation: start Compose, wait for `/api/ai/status` to show 36 embedded products,
then run `docker compose exec backend uv run python -m app.seed --reset-demo`.
This only resets tagged unbid demo auctions and preserves unrelated data and sales.
Use an unbid 3-minute auction for the anti-sniping demonstration. If previously bid,
use a newly created admin listing with a short deadline instead. Open separate
browser profiles for Aanya and Rohan, plus one admin profile.

0:00–0:45 — Show the homepage and responsive mobile layout. Browse six categories,
price filters and sorting. Explain local photos/fonts and the three listing types.

0:45–1:30 — Search “red leather sofa under 50k” with AI enabled. Show interpreted
category and price chips, editable controls and actual catalogue results. Open a
product and explain similar products from pgvector. Show AI readiness.

1:30–2:45 — Sign in as the two buyers in independent browser profiles. Open the same
auction. Submit its minimum first bid; show the other browser update without reload.
Bid as the second buyer and show the first buyer’s outbid state and masked history.
Attempt an insufficient bid using Swagger or developer tools and show HTTP 409.

2:45–3:30 — Return to the short demo auction as it enters the final two minutes.
Accept a valid bid and show the deadline increase by exactly two minutes. Explain
that it extends the existing deadline, not the arrival time, and rejected bids do
not extend. Mention database time is read after the row lock.

3:30–4:15 — Show a preconfigured expired auction close. Explain reserve met, reserve
not met and no-bid outcomes. Open My Wins for the winner and use Pay Now to complete
the mock payment. Order detail snapshots the winning price.

4:15–5:00 — Add a fixed-price item to the bag, change quantity and proceed to checkout.
Simulate decline, verify inventory and bag are preserved, then retry successfully.
Explain that cart contents never reserve auction stock. Show Buy Now on a hybrid
listing, then demonstrate that bidding is rejected after purchase.

5:00–5:40 — Admin dashboard: create a product, edit a fixed-price product and show
that editing an auction with bids is rejected. Buyer registration cannot grant an
admin role and admin endpoints enforce authorization on the server.

5:40–6:20 — Run or show the captured real PostgreSQL test output. Highlight the
20-session identical-bid test and bid/closure, bid/Buy Now, worker and stock races.
Explain unique constraints as a second safeguard after locking.

6:20–7:00 — Stop Ollama, run a natural-language query and show normal search fallback.
Explain that deterministic shopping remains usable. Restart Ollama. Close with the
architecture diagram, exact-scan pgvector choice and LISTEN/NOTIFY as a measured
future optimization. Do not imply the optional proxy feature exists.

Demo accounts: admin@bidora.example.com, aanya@bidora.example.com and
rohan@bidora.example.com. Local-only password: `BidoraDemo!2026`.
