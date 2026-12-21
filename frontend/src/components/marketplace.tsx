import { Clock } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { money } from "../lib/api";
import type { Product } from "../types";

export function ErrorBox({ error }: { error: unknown }) {
  return error ? (
    <p role="alert" className="error">
      {error instanceof Error ? error.message : "Something went wrong."}
    </p>
  ) : null;
}
export function Loading() {
  return (
    <div className="grid">
      {Array.from({ length: 8 }, (_, i) => (
        <div className="skeleton" key={i} />
      ))}
    </div>
  );
}
export function Countdown({ end, server }: { end: string; server?: string }) {
  const [now, setNow] = useState(() =>
    server ? Date.parse(server) : Date.now(),
  );
  useEffect(() => {
    const started = Date.now();
    const serverStarted = server ? Date.parse(server) : started;
    const timer = setInterval(
      () => setNow(serverStarted + Date.now() - started),
      1000,
    );
    return () => clearInterval(timer);
  }, [server]);
  const s = Math.max(0, Math.floor((Date.parse(end) - now) / 1000));
  return (
    <span className={s < 120 ? "urgent" : ""}>
      <Clock size={13} />
      {s === 0
        ? "Ended"
        : s > 86400
          ? `${Math.floor(s / 86400)}d ${Math.floor((s % 86400) / 3600)}h`
          : `${Math.floor(s / 3600)
              .toString()
              .padStart(2, "0")}:${Math.floor((s % 3600) / 60)
              .toString()
              .padStart(2, "0")}:${(s % 60).toString().padStart(2, "0")}`}
    </span>
  );
}
export function ProductCard({ p }: { p: Product }) {
  return (
    <article className="product">
      <Link to={"/products/" + p.id}>
        <div className="product-image">
          <img
            src={p.images[0]?.path}
            alt={p.images[0]?.alt ?? p.title}
            loading="lazy"
          />
          <span className={"badge " + (p.auction ? "auction" : "")}>
            {p.auction ? "LIVE AUCTION" : "BUY NOW"}
          </span>
        </div>
        <p className="eyebrow">{p.category}</p>
        <h3>{p.title}</h3>
        <div className="price-row">
          <div>
            <small>{p.auction ? "Current bid from" : "Price"}</small>
            <strong>
              {money(
                p.auction?.highest_bid ?? p.auction?.starting_price ?? p.price,
              )}
            </strong>
          </div>
          {p.auction ? (
            <Countdown end={p.auction.end_time} server={p.server_time} />
          ) : (
            <span className="muted">In stock</span>
          )}
        </div>
        {p.auction && (
          <p className="muted">
            {p.auction.bid_count ?? 0} bids ·{" "}
            {p.listing_type === "AUCTION_WITH_BUY_NOW"
              ? "Buy Now available"
              : "Auction only"}
          </p>
        )}
        <span className="card-action">
          {p.auction ? "View auction" : "Explore product"}
        </span>
      </Link>
    </article>
  );
}
