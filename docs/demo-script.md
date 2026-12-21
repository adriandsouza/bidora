# Seven-minute demonstration

Prepare before recording:

- Start normal Compose; sign in using separate browser profiles for Aanya and Rohan,
  plus an admin profile. Arrange the buyer windows side by side.
- Wait for models and at least 36 embeddings. Run a real AI search and open similar
  products once to warm inference; model readiness alone does not guarantee latency.
- Ensure fixed-price stock is available and choose a separate long-running hybrid
  listing for the Buy Now purchase.
- Confirm **Alder red leather sofa** and **Ergo mesh office chair** have no bids and
  are unsold. Immediately before pressing Record, run:

  ```sh
  docker compose exec backend uv run python -m app.seed --reset-demo
  ```

  This development-only command preserves bids/sales and unrelated data. It gives
  eligible seeded sofa/chair auctions approximately 3/6 minutes respectively. If
  either has already been bid on or sold, create equivalent demo auctions in admin
  and adjust the schedule; the reset deliberately will not erase that history.

0:00–0:45 — Browse the homepage, categories, keyword search, price filters and sorting.
Briefly show mobile layout, local images and the three listing types.

0:45–1:25 — Run “red leather sofa under 50k” with AI enabled. Show the interpreted
Furniture/price chips and actual catalogue matches. Open a product and explain the
similar-products panel uses stored embeddings and real product IDs.

1:25–2:10 — Both buyers open **Ergo mesh office chair**, the six-minute auction with
no reserve. Aanya bids, then Rohan counters. Show the other window updating without
refresh, masked history and winning/outbid state. Attempt a low bid and show 409.
Do not bid on this auction again: bids in its final two minutes would postpone closure.

2:10–2:45 — Open **Alder red leather sofa**, the three-minute auction. Accept its
first minimum bid inside the final two minutes and show exactly two minutes added
to the existing deadline. Its seeded reserve exceeds the starting bid, so keeping
that bid below reserve also demonstrates NO_SALE when it closes around minute five.
Explain that rejected bids never extend the deadline.

2:45–3:45 — Add a fixed-price item to the bag, adjust quantity, simulate declined
payment and show the bag is preserved. Retry successfully and open the order.
Purchase the separate long-running hybrid via Buy Now and explain subsequent bids
are rejected. Avoid purchasing the six-minute auction reserved for winner allocation.

3:45–4:30 — Admin: create/edit a product and show auction configuration. Explain
server-side buyer/admin authorization and why auction edits are blocked after bids.

4:30–5:15 — Show actual PostgreSQL test output. Highlight the 20-session and 20-HTTP
identical-bid tests, persisted-state assertions, stock races and shared auction locks
across bidding, Buy Now and closure.

5:15–5:55 — Stop Ollama and search “wireless headphones” with AI enabled. Show the
fallback indicator and normal catalogue results. Restart Ollama. The database and
auction worker keep running throughout:

```sh
docker compose stop ollama
docker compose start ollama
```

5:55–6:45 — Watch the office-chair auction close at approximately minute six. Rohan
sees its title in My Wins, opens Pay Now and completes mock payment. Show the paid
order and explain reserve-met versus no-sale closure. The sofa should already have
closed with NO_SALE if its accepted bid remained below reserve.

6:45–7:15 — Show the architecture diagram. Explain SSE snapshots, PostgreSQL row
locking, the local model/provider interface, and documented trade-offs. Proxy bidding,
a hosted demo and hosted benchmark results are optional and are not claimed.

Demo accounts: admin@bidora.example.com, aanya@bidora.example.com and
rohan@bidora.example.com. Local-only password: `BidoraDemo!2026`.
