import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import { api, money } from "../lib/api";
import type { Category } from "../types";

import { ErrorBox, Loading } from "../components/marketplace";

export function Admin() {
  const query = useQuery({
    queryKey: ["admin-products"],
    queryFn: () =>
      api<
        {
          id: number;
          title: string;
          stock: number;
          price: string;
          listing_type: string;
        }[]
      >("/admin/products"),
  });
  return (
    <section className="section">
      <div className="section-head">
        <h1>Catalogue management</h1>
        <Button asChild>
          <Link to="/admin/new">Create product</Link>
        </Button>
      </div>
      <ErrorBox error={query.error} />
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th>Listing</th>
              <th>Price</th>
              <th>Stock</th>
              <th>Manage</th>
            </tr>
          </thead>
          <tbody>
            {query.data?.map((p) => (
              <tr key={p.id}>
                <td>{p.title}</td>
                <td>{p.listing_type.replaceAll("_", " ")}</td>
                <td>{money(p.price)}</td>
                <td>{p.stock}</td>
                <td>
                  <Link to={"/admin/" + p.id}>Edit</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function Editor() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [error, setError] = useState<unknown>();
  const [busy, setBusy] = useState(false);
  const [kind, setKind] = useState("FIXED_PRICE");
  const cats = useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Category[]>("/categories"),
  });
  const query = useQuery({
    queryKey: ["edit", id],
    queryFn: () => api<Record<string, unknown>>("/admin/products/" + id),
    enabled: !!id,
  });
  const data = query.data;
  useEffect(() => {
    if (data) setKind(String(data.listing_type));
  }, [data]);
  if (id && query.isPending) return <Loading />;
  return (
    <section className="section narrow">
      <h1>{id ? "Edit product" : "Create a new find"}</h1>
      <ErrorBox error={query.error ?? error} />
      <form
        key={id ?? "new"}
        className="editor"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          try {
            const raw = Object.fromEntries(new FormData(e.currentTarget));
            const body: Record<string, unknown> = {
              ...raw,
              category_id: Number(raw.category_id),
              stock: Number(raw.stock),
              specifications: JSON.parse(String(raw.specifications)),
              tags: String(raw.tags)
                .split(",")
                .map((s) => s.trim())
                .filter(Boolean),
            };
            if (kind === "FIXED_PRICE") {
              for (const f of [
                "start_time",
                "end_time",
                "starting_price",
                "minimum_increment",
                "reserve_price",
              ])
                delete body[f];
            } else {
              for (const f of ["start_time", "end_time"])
                body[f] = new Date(String(raw[f])).toISOString();
              if (!body.reserve_price) body.reserve_price = null;
            }
            await api("/admin/products" + (id ? "/" + id : ""), {
              method: id ? "PUT" : "POST",
              body: JSON.stringify(body),
            });
            navigate("/admin");
          } catch (e) {
            setError(e);
          } finally {
            setBusy(false);
          }
        }}
      >
        <label>
          Title
          <input
            name="title"
            defaultValue={String(data?.title ?? "")}
            minLength={3}
            required
          />
        </label>
        <label>
          Description
          <textarea
            name="description"
            defaultValue={String(data?.description ?? "")}
            minLength={10}
            required
          />
        </label>
        <div className="form-grid">
          <label>
            Category
            <select
              name="category_id"
              defaultValue={String(
                data?.category_id ?? cats.data?.[0]?.id ?? "",
              )}
            >
              {cats.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Listing type
            <select
              name="listing_type"
              value={kind}
              onChange={(e) => setKind(e.target.value)}
            >
              <option>FIXED_PRICE</option>
              <option>AUCTION</option>
              <option>AUCTION_WITH_BUY_NOW</option>
            </select>
          </label>
          <label>
            Price in INR
            <input
              name="price"
              type="number"
              step="0.01"
              min="0.01"
              defaultValue={String(data?.price ?? "")}
              required
            />
          </label>
          <label>
            Stock
            <input
              name="stock"
              type="number"
              min="0"
              defaultValue={String(data?.stock ?? 1)}
              required
            />
          </label>
        </div>
        <label>
          Photo
          <select
            name="image"
            defaultValue={String(data?.image ?? "/images/furniture.jpg")}
          >
            {[
              "furniture",
              "electronics",
              "watches",
              "home",
              "outdoors",
              "collectibles",
            ].map((n) => (
              <option key={n} value={"/images/" + n + ".jpg"}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label>
          Specifications (JSON object)
          <textarea
            name="specifications"
            defaultValue={JSON.stringify(
              data?.specifications ?? { Condition: "New" },
              null,
              2,
            )}
            required
          />
        </label>
        <label>
          Tags, separated by commas
          <input
            name="tags"
            defaultValue={Array.isArray(data?.tags) ? data.tags.join(", ") : ""}
          />
        </label>
        {kind !== "FIXED_PRICE" && (
          <fieldset>
            <legend>Auction rules · locked after the first bid</legend>
            <div className="form-grid">
              {["start_time", "end_time"].map((f) => (
                <label key={f}>
                  {f.replaceAll("_", " ")} (local time)
                  <input
                    name={f}
                    type="datetime-local"
                    defaultValue={
                      data?.[f]
                        ? new Date(
                            new Date(String(data[f])).getTime() -
                              new Date().getTimezoneOffset() * 60000,
                          )
                            .toISOString()
                            .slice(0, 16)
                        : undefined
                    }
                    required
                  />
                </label>
              ))}
              {["starting_price", "minimum_increment", "reserve_price"].map(
                (f) => (
                  <label key={f}>
                    {f.replaceAll("_", " ")} (INR)
                    <input
                      name={f}
                      type="number"
                      step="0.01"
                      min="0.01"
                      defaultValue={data?.[f] ? String(data[f]) : ""}
                      required={f !== "reserve_price"}
                    />
                  </label>
                ),
              )}
            </div>
          </fieldset>
        )}
        <Button disabled={busy}>{busy ? "Saving…" : "Save product"}</Button>
      </form>
    </section>
  );
}
