import { useQuery } from "@tanstack/react-query";
import { Gavel, Search, ShieldCheck, Sparkles, Truck } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Button } from "../components/ui/button";
import { api } from "../lib/api";
import type { Category, SearchResult } from "../types";

import { ErrorBox, Loading, ProductCard } from "../components/marketplace";

export function SearchForm() {
  const navigate = useNavigate();
  return (
    <form
      className="search-form"
      onSubmit={(e) => {
        e.preventDefault();
        const q = new FormData(e.currentTarget).get("q");
        navigate("/catalogue?smart=1&q=" + encodeURIComponent(String(q)));
      }}
    >
      <Sparkles size={20} />
      <input
        name="q"
        aria-label="Describe what you are looking for"
        placeholder="Try “comfortable office chair under 20k”"
        required
        maxLength={500}
      />
      <Button type="submit">
        <Search size={18} />
        <span>Find it</span>
      </Button>
    </form>
  );
}

export function Home() {
  const { data, error, isPending, refetch } = useQuery({
    queryKey: ["featured"],
    queryFn: () =>
      api<SearchResult>("/products?size=8&listing_type=FIXED_PRICE"),
  });
  const categories = useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Category[]>("/categories"),
  });
  const categoryImages: Record<string, string> = {
    Furniture: "chair",
    Electronics: "electronics",
    Watches: "watches",
    "Home & Living": "home",
    Outdoors: "backpack",
    Collectibles: "chess",
  };
  return (
    <>
      <section className="hero">
        <div className="hero-copy">
          <p className="eyebrow">THE CONSIDERED MARKETPLACE</p>
          <h1>
            Your next favourite.
            <br />
            <span className="hero-subtitle">At your kind of price.</span>
          </h1>
          <p>
            Discover beautiful essentials and unexpected finds. <br />
            Buy it now, or make your next great bid.
          </p>
          <div className="hero-actions">
            <Button asChild>
              <Link to="/catalogue">Shop the collection</Link>
            </Button>
            <Button variant="outline" asChild>
              <Link to="/auctions">
                <Gavel size={17} />
                Join a live auction
              </Link>
            </Button>
          </div>
          <div className="hero-note">
            <span className="live-dot" />
            Live auctions. Real possibilities.
          </div>
        </div>
        <div className="hero-image">
          <img
            src="/images/furniture.jpg"
            alt="A thoughtfully furnished living room with a leather sofa"
          />
          <div className="hero-caption">
            <span>THE FURNITURE EDIT</span>
            <strong>Make room for something good.</strong>
            <Link to="/catalogue?category=Furniture">Discover furniture</Link>
          </div>
        </div>
      </section>
      <section className="category-strip" aria-label="Shop by category">
        {categories.data?.map((category) => (
          <Link
            key={category.id}
            to={"/catalogue?category=" + encodeURIComponent(category.name)}
          >
            <img
              src={
                "/images/" +
                (categoryImages[category.name] ?? "furniture") +
                ".jpg"
              }
              alt=""
            />
            <span>{category.name}</span>
          </Link>
        ))}
      </section>
      <div className="benefits">
        <span>
          <ShieldCheck />
          Secure accounts & fair bidding
        </span>
        <span>
          <Gavel />
          Live updates. Transparent auctions.
        </span>
        <span>
          <Truck />
          Finds for every corner of life
        </span>
      </div>
      <section className="discovery">
        <div>
          <p className="eyebrow">A BETTER WAY TO FIND IT</p>
          <h2>Tell us what you have in mind.</h2>
          <p>Describe your find. We’ll help narrow it down.</p>
        </div>
        <SearchForm />
      </section>
      <section className="section">
        <div className="section-head">
          <div>
            <p className="eyebrow">CURATED FOR YOUR EVERYDAY</p>
            <h2>Good things, waiting to be found.</h2>
          </div>
          <Link to="/catalogue">View all products</Link>
        </div>
        <ErrorBox error={error} />
        {error && (
          <Button variant="outline" onClick={() => void refetch()}>
            Try again
          </Button>
        )}
        {isPending ? (
          <Loading />
        ) : (
          <div className="grid">
            {data?.items.map((p) => <ProductCard p={p} key={p.id} />)}
          </div>
        )}
      </section>
    </>
  );
}

export function Catalogue({ auctions = false }: { auctions?: boolean }) {
  const [params, setParams] = useSearchParams();
  const [draft, setDraft] = useState(params.get("q") ?? "");
  const cat = useQuery({
    queryKey: ["categories"],
    queryFn: () => api<Category[]>("/categories"),
  });
  const query = new URLSearchParams(params);
  if (auctions) {
    query.set("sort", params.get("sort") ?? "ending_soon");
    query.set("auction_only", "true");
  }
  if (params.get("smart") === "1") query.set("smart", "true");
  const { data, error, isPending, refetch } = useQuery({
    queryKey: ["catalogue", query.toString(), auctions],
    queryFn: () => api<SearchResult>("/products?" + query),
  });
  function update(k: string, v: string) {
    setParams((old) => {
      const n = new URLSearchParams(old);
      if (v) {
        n.set(k, v);
      } else {
        n.delete(k);
      }
      n.delete("page");
      return n;
    });
  }
  const shown = data?.items;
  return (
    <section className="section">
      <p className="eyebrow">
        {auctions ? "FIND YOUR MOMENT" : "THE BIDORA COLLECTION"}
      </p>
      <h1>{auctions ? "Live auctions" : "Explore the marketplace"}</h1>
      <form
        className="catalogue-search"
        onSubmit={(e) => {
          e.preventDefault();
          update("q", draft);
        }}
      >
        <Search size={20} />
        <input
          aria-label="Search catalogue"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="Search products or describe your perfect find"
        />
        <label className="check">
          <input
            type="checkbox"
            checked={params.get("smart") === "1"}
            onChange={(e) => update("smart", e.target.checked ? "1" : "")}
          />
          AI search
        </label>
        <Button type="submit">Search</Button>
      </form>
      <div className="filters">
        <select
          aria-label="Category"
          value={params.get("category") ?? ""}
          onChange={(e) => update("category", e.target.value)}
        >
          <option value="">All categories</option>
          {cat.data?.map((c) => <option key={c.id}>{c.name}</option>)}
        </select>
        <input
          aria-label="Minimum price"
          type="number"
          min="0"
          placeholder="Min ₹"
          value={params.get("min_price") ?? ""}
          onChange={(e) => update("min_price", e.target.value)}
        />
        <input
          aria-label="Maximum price"
          type="number"
          min="0"
          placeholder="Max ₹"
          value={params.get("max_price") ?? ""}
          onChange={(e) => update("max_price", e.target.value)}
        />
        <select
          aria-label="Listing type"
          value={params.get("listing_type") ?? ""}
          onChange={(e) => update("listing_type", e.target.value)}
        >
          <option value="">All listing types</option>
          <option value="FIXED_PRICE">Buy Now</option>
          <option value="AUCTION">Auction</option>
          <option value="AUCTION_WITH_BUY_NOW">Auction with Buy Now</option>
        </select>
        <select
          aria-label="Sort products"
          value={params.get("sort") ?? (auctions ? "ending_soon" : "newest")}
          onChange={(e) => update("sort", e.target.value)}
        >
          <option value="newest">Newest arrivals</option>
          <option value="price_asc">Price: low to high</option>
          <option value="price_desc">Price: high to low</option>
          <option value="ending_soon">Ending soon</option>
        </select>
      </div>
      {data?.filters && (
        <div className="chips">
          {Object.entries(data.filters)
            .filter(([k, v]) => v && k !== "semantic_query")
            .map(([k, v]) => (
              <button
                key={k}
                onClick={() => {
                  update(k, String(v));
                  update("smart", "");
                }}
              >
                {k.replaceAll("_", " ")}: {v} · edit
              </button>
            ))}
        </div>
      )}
      {data?.ai_fallback && (
        <p className="muted">
          AI is taking a break. Showing regular keyword search results.
        </p>
      )}
      <ErrorBox error={error} />
      {error && (
        <Button variant="outline" onClick={() => void refetch()}>
          Try again
        </Button>
      )}
      {data && <p className="muted">{data.total} finds in the collection</p>}
      {isPending ? (
        <Loading />
      ) : error && !data ? null : shown?.length ? (
        <div className="grid">
          {shown.map((p) => (
            <ProductCard p={p} key={p.id} />
          ))}
        </div>
      ) : (
        <div className="empty">
          <Search />
          <h2>No finds just yet</h2>
          <p>Try a different search or clear your filters.</p>
          <Button
            onClick={() => {
              setDraft("");
              setParams({});
            }}
          >
            Clear filters
          </Button>
        </div>
      )}
      {data && (
        <div className="pagination">
          <Button
            variant="outline"
            disabled={Number(params.get("page") ?? 1) <= 1}
            onClick={() =>
              setParams((old) => {
                const n = new URLSearchParams(old);
                n.set("page", String(Number(n.get("page") ?? 1) - 1));
                return n;
              })
            }
          >
            Previous
          </Button>
          <span>Page {params.get("page") ?? 1}</span>
          <Button
            variant="outline"
            disabled={
              !data || Number(params.get("page") ?? 1) * data.size >= data.total
            }
            onClick={() =>
              setParams((old) => {
                const n = new URLSearchParams(old);
                n.set("page", String(Number(n.get("page") ?? 1) + 1));
                return n;
              })
            }
          >
            Next
          </Button>
        </div>
      )}
    </section>
  );
}
