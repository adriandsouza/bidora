import { useQuery } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { useContext, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import { api, date, money } from "../lib/api";
import type { Order } from "../types";

import { ErrorBox } from "../components/marketplace";
import { Notice } from "../lib/session";

export function Orders({ wins = false }: { wins?: boolean }) {
  const query = useQuery({
    queryKey: ["orders"],
    queryFn: () => api<Order[]>("/orders"),
    refetchInterval: wins ? 3000 : false,
  });
  const visibleOrders = query.data?.filter(
    (order) => !wins || order.auction_id,
  );
  return (
    <section className="section narrow">
      <h1>{wins ? "Your winning finds" : "Your orders"}</h1>
      <ErrorBox error={query.error} />
      {visibleOrders?.map((o) => (
        <div className="order-row" key={o.id}>
          <div>
            <Link to={"/orders/" + o.id}>
              <h3>{wins && o.title ? o.title : `Order #${o.id}`}</h3>
            </Link>
            <p>{date(o.created_at)}</p>
          </div>
          <strong>{money(o.total)}</strong>
          {o.status === "PENDING_PAYMENT" ? (
            <Button asChild>
              <Link to={"/orders/" + o.id}>Pay Now</Link>
            </Button>
          ) : (
            <span className="badge">{o.status}</span>
          )}
        </div>
      ))}
      {visibleOrders?.length === 0 && (
        <div className="empty">
          Your next favourite is still out there.{" "}
          <Link to="/catalogue">Discover products</Link>
        </div>
      )}
    </section>
  );
}

export function OrderDetail({
  confirmation = false,
}: {
  confirmation?: boolean;
}) {
  const { id } = useParams();
  const query = useQuery({
    queryKey: ["order", id],
    queryFn: () => api<Order>("/orders/" + id),
  });
  const [error, setError] = useState<unknown>();
  const notify = useContext(Notice);
  return (
    <section className="section narrow">
      {confirmation && <CheckCircle2 className="success-icon" size={42} />}
      <h1>{confirmation ? "Your find is confirmed." : "Order #" + id}</h1>
      <ErrorBox error={query.error ?? error} />
      {query.data && (
        <>
          <p>
            {date(query.data.created_at)} ·{" "}
            {query.data.status.replaceAll("_", " ")}
          </p>
          {query.data.items?.map((i) => (
            <div className="cart-row" key={i.product_id}>
              <Link to={"/products/" + i.product_id}>
                {i.title} × {i.quantity}
              </Link>
              <strong>{money(i.line_total)}</strong>
            </div>
          ))}
          <h2>Total {money(query.data.total)}</h2>
          {query.data.status === "PENDING_PAYMENT" && (
            <Button
              onClick={async () => {
                try {
                  await api("/orders/" + id + "/pay", {
                    method: "POST",
                    body: JSON.stringify({ fail: false }),
                  });
                  await query.refetch();
                  notify("Payment confirmed. Your winning find is yours.");
                } catch (e) {
                  setError(e);
                }
              }}
            >
              Pay Now · {money(query.data.total)}
            </Button>
          )}
          <p>
            <Link to="/orders">View all orders</Link>
          </p>
        </>
      )}
    </section>
  );
}

export function MyBids() {
  const query = useQuery({
    queryKey: ["my-bids"],
    queryFn: () =>
      api<
        {
          product_id: number;
          title: string;
          amount: string;
          winning: boolean;
          status: string;
        }[]
      >("/auctions/mine/bids"),
    refetchInterval: 3000,
  });
  return (
    <section className="section narrow">
      <h1>Your bids</h1>
      <ErrorBox error={query.error} />
      {query.data?.map((b, i) => (
        <Link className="order-row" to={"/products/" + b.product_id} key={i}>
          <h3>{b.title}</h3>
          <strong>{money(b.amount)}</strong>
          <span>
            {b.status !== "OPEN"
              ? b.status
              : b.winning
                ? "You’re winning"
                : "Outbid"}
          </span>
        </Link>
      ))}
      {query.data?.length === 0 && (
        <div className="empty">
          No bids yet. <Link to="/auctions">Join a live auction</Link>
        </div>
      )}
    </section>
  );
}
