import { useQuery } from "@tanstack/react-query";
import { ShoppingBag } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "../components/ui/button";
import { api, key, money } from "../lib/api";

import { ErrorBox } from "../components/marketplace";

interface CartData {
  items: {
    product_id: number;
    title: string;
    price: string;
    quantity: number;
    stock: number;
    listing_type: string;
  }[];
  total: string;
}

export function Cart() {
  const query = useQuery({
    queryKey: ["cart"],
    queryFn: () => api<CartData>("/cart"),
  });
  const [error, setError] = useState<unknown>();
  async function change(id: number, quantity: number) {
    try {
      await api("/cart/" + id, {
        method: quantity ? "PUT" : "DELETE",
        body: quantity ? JSON.stringify({ quantity }) : undefined,
      });
      await query.refetch();
    } catch (e) {
      setError(e);
    }
  }
  return (
    <section className="section narrow">
      <p className="eyebrow">YOUR NEXT FAVOURITES</p>
      <h1>Your shopping bag</h1>
      <ErrorBox error={query.error ?? error} />
      {query.data?.items.length ? (
        <>
          <div className="cart-list">
            {query.data.items.map((i) => (
              <div className="cart-row" key={i.product_id}>
                <div>
                  <Link to={"/products/" + i.product_id}>{i.title}</Link>
                  <p>{money(i.price)} each</p>
                </div>
                <input
                  aria-label={"Quantity for " + i.title}
                  type="number"
                  min="1"
                  max={
                    i.listing_type === "FIXED_PRICE" ? Math.min(99, i.stock) : 1
                  }
                  value={i.quantity}
                  onChange={(e) =>
                    void change(i.product_id, Number(e.target.value))
                  }
                />
                <Button
                  variant="ghost"
                  onClick={() => void change(i.product_id, 0)}
                >
                  Remove
                </Button>
              </div>
            ))}
          </div>
          <div className="summary">
            <h2>Total {money(query.data.total)}</h2>
            <p>Availability and current prices are confirmed at checkout.</p>
            <Button asChild>
              <Link to="/checkout">Continue to checkout</Link>
            </Button>
          </div>
        </>
      ) : (
        <div className="empty">
          <ShoppingBag />
          <h2>Your bag is waiting for a good find.</h2>
          <Link to="/catalogue">Explore the collection</Link>
        </div>
      )}
    </section>
  );
}

export function Checkout() {
  const cart = useQuery({
    queryKey: ["cart"],
    queryFn: () => api<CartData>("/cart"),
  });
  const [fail, setFail] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const [requestKey] = useState(key);
  const navigate = useNavigate();
  return (
    <section className="section narrow">
      <p className="eyebrow">ONE LAST STEP</p>
      <h1>Checkout</h1>
      <p>
        This demo uses mock payments. No card details or real money are
        collected.
      </p>
      <ErrorBox error={cart.error ?? error} />
      {cart.data && (
        <div className="summary">
          <h2>{money(cart.data.total)}</h2>
          <p>
            {cart.data.items.length} items · Prices and stock will be
            revalidated
          </p>
          <label className="check">
            <input
              type="checkbox"
              checked={fail}
              onChange={(e) => setFail(e.target.checked)}
            />
            Simulate declined payment
          </label>
          <Button
            disabled={busy || !cart.data.items.length}
            onClick={async () => {
              setBusy(true);
              try {
                const o = await api<{ order_id: number }>("/orders/checkout", {
                  method: "POST",
                  headers: { "Idempotency-Key": requestKey },
                  body: JSON.stringify({ fail }),
                });
                navigate("/confirmation/" + o.order_id);
              } catch (e) {
                setError(e);
              } finally {
                setBusy(false);
              }
            }}
          >
            {busy ? "Processing…" : "Pay " + money(cart.data.total)}
          </Button>
        </div>
      )}
    </section>
  );
}
