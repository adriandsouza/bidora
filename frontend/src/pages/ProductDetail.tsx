import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ShoppingBag } from "lucide-react";
import React, { useContext, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import { api, date, key, money } from "../lib/api";
import type { AuctionState, Product } from "../types";

import {
  Countdown,
  ErrorBox,
  Loading,
  ProductCard,
} from "../components/marketplace";
import { Notice, useUser } from "../lib/session";

export function Detail() {
  const { id } = useParams();
  const { data: p, error } = useQuery({
    queryKey: ["product", id],
    queryFn: () => api<Product>("/products/" + id),
  });
  const similar = useQuery({
    queryKey: ["similar", id],
    queryFn: () => api<Product[]>("/products/" + id + "/similar"),
  });
  const { data: user } = useUser();
  const notify = useContext(Notice);
  const qc = useQueryClient();
  const [amount, setAmount] = useState("");
  const [bidError, setBidError] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const [image, setImage] = useState(0);
  const state = useQuery({
    queryKey: ["auction", p?.auction?.id],
    queryFn: () => api<AuctionState>("/auctions/" + p!.auction!.id),
    enabled: !!p?.auction,
    refetchInterval: 3000,
  });
  const a = state.data;
  useEffect(() => {
    if (!p?.auction) return;
    const source = new EventSource("/api/auctions/" + p.auction.id + "/events");
    source.addEventListener("state", (event) =>
      qc.setQueryData(
        ["auction", p.auction!.id],
        JSON.parse((event as MessageEvent).data),
      ),
    );
    return () => source.close();
  }, [p?.auction, p, qc]);
  if (error) return <ErrorBox error={error} />;
  if (!p) return <Loading />;
  async function bid(quick = false) {
    if (!p?.auction || !a) return;
    setBusy(true);
    setBidError(undefined);
    try {
      await api("/auctions/" + p.auction.id + "/bids", {
        method: "POST",
        headers: { "Idempotency-Key": key() },
        body: JSON.stringify({ amount: quick ? a.minimum_bid : amount }),
      });
      notify("Your bid was accepted.");
      setAmount("");
      await qc.invalidateQueries({ queryKey: ["auction", p.auction.id] });
    } catch (e) {
      setBidError(e);
      await qc.invalidateQueries({ queryKey: ["auction", p.auction.id] });
    } finally {
      setBusy(false);
    }
  }
  async function add() {
    try {
      await api("/cart/" + p!.id, {
        method: "PUT",
        body: JSON.stringify({ quantity: 1 }),
      });
      notify("Added to your bag. Checkout secures your purchase.");
    } catch (e) {
      setBidError(e);
    }
  }
  return (
    <section className="section">
      <div className="breadcrumb">
        <Link to="/catalogue">Marketplace</Link> / {p.category} / {p.title}
      </div>
      <div className="detail-layout">
        <div>
          <div className="gallery">
            <img src={p.images[image]?.path} alt={p.images[image]?.alt} />
          </div>
          <div className="thumbnails">
            {p.images.map((im, i) => (
              <button
                key={im.path}
                onClick={() => setImage(i)}
                aria-label={"View image " + (i + 1)}
              >
                <img src={im.path} alt={im.alt} />
              </button>
            ))}
          </div>
        </div>
        <div className="detail-info">
          <p className="eyebrow">
            {p.category} · {p.listing_type.replaceAll("_", " ")}
          </p>
          <h1>{p.title}</h1>
          <p className="description">{p.description}</p>
          {a ? (
            <div className="bid-panel">
              <div className="price-row">
                <div>
                  <small>Current highest bid</small>
                  <strong>
                    {money(a.highest_bid ?? p.auction?.starting_price)}
                  </strong>
                </div>
                <Countdown end={a.end_time} server={a.server_time} />
              </div>
              <p>Ends {date(a.end_time)} IST</p>
              {user && a.highest_bidder_id === user.id ? (
                <p className="winning">
                  You’re currently winning this auction.
                </p>
              ) : user && a.highest_bid ? (
                <p className="muted">
                  Another buyer leads. Your next bid could change that.
                </p>
              ) : null}
              <p>
                Minimum acceptable bid: <strong>{money(a.minimum_bid)}</strong>
              </p>
              {a.status === "OPEN" &&
              new Date(a.end_time) > new Date(a.server_time) ? (
                user ? (
                  <>
                    <form
                      className="bid-form"
                      onSubmit={(e) => {
                        e.preventDefault();
                        void bid();
                      }}
                    >
                      <label htmlFor="bid-amount" className="sr-only">
                        Your bid in INR
                      </label>
                      <input
                        id="bid-amount"
                        type="number"
                        step="0.01"
                        min={a.minimum_bid}
                        value={amount}
                        onChange={(e) => setAmount(e.target.value)}
                        placeholder={a.minimum_bid}
                        required
                      />
                      <Button disabled={busy}>Place bid</Button>
                    </form>
                    <Button
                      variant="outline"
                      disabled={busy}
                      onClick={() => void bid(true)}
                    >
                      Quick bid {money(a.minimum_bid)}
                    </Button>
                  </>
                ) : (
                  <Button asChild>
                    <Link to="/login">Sign in to bid</Link>
                  </Button>
                )
              ) : (
                <p className="urgent">
                  Auction{" "}
                  {a.status === "OPEN"
                    ? "ended"
                    : a.status.replaceAll("_", " ").toLowerCase()}
                </p>
              )}
              <p className="muted">
                A bid in the final 2 minutes extends the deadline by 2 minutes.
              </p>
            </div>
          ) : (
            <div className="detail-price">
              <strong>{money(p.price)}</strong>
              <p>{p.stock > 0 ? `${p.stock} available` : "Sold out"}</p>
            </div>
          )}
          <ErrorBox error={bidError} />
          {p.listing_type !== "AUCTION" &&
            p.stock > 0 &&
            (!a || a.status === "OPEN") && (
              <Button
                className="wide"
                onClick={() => void add()}
                disabled={!user}
              >
                <ShoppingBag size={18} />
                {user
                  ? p.auction
                    ? "Buy Now · " + money(p.price)
                    : "Add to bag"
                  : "Sign in to purchase"}
              </Button>
            )}
          <h3>Product details</h3>
          <dl>
            {Object.entries(p.specifications).map(([k, v]) => (
              <React.Fragment key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </React.Fragment>
            ))}
          </dl>
        </div>
      </div>
      {a && (
        <section className="history">
          <h2>Bid history</h2>
          <p className="muted">
            Latest accepted bids · bidder names are masked
          </p>
          {a.history.length ? (
            <table>
              <thead>
                <tr>
                  <th>Bidder</th>
                  <th>Amount</th>
                  <th>Time (IST)</th>
                </tr>
              </thead>
              <tbody>
                {a.history.map((b) => (
                  <tr key={b.id}>
                    <td>{b.bidder}</td>
                    <td>{money(b.amount)}</td>
                    <td>{date(b.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p>Be the first to place a bid.</p>
          )}
        </section>
      )}
      <div className="section-head">
        <h2>More like this</h2>
      </div>
      <div className="grid">
        {similar.data?.map((s) => <ProductCard key={s.id} p={s} />)}
      </div>
    </section>
  );
}
