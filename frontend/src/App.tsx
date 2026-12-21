import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, LogOut, Menu, ShoppingBag, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { api } from "./lib/api";
import { ThemeToggle } from "./components/ThemeToggle";

import { Notice, useUser } from "./lib/session";
import { Admin, Editor } from "./pages/Administration";
import { Auth } from "./pages/Authentication";
import { Catalogue, Home } from "./pages/Discovery";
import { Detail } from "./pages/ProductDetail";
import { MyBids, OrderDetail, Orders } from "./pages/Purchases";
import { Cart, Checkout } from "./pages/Shopping";
export function Layout() {
  const { data: user } = useUser();
  const [notice, setNotice] = useState("");
  const [menu, setMenu] = useState(false);
  const navigate = useNavigate();
  const qc = useQueryClient();
  useEffect(() => {
    if (notice) {
      const timer = setTimeout(() => setNotice(""), 5000);
      return () => clearTimeout(timer);
    }
  }, [notice]);
  async function logout() {
    await api("/auth/logout", { method: "POST" });
    await qc.cancelQueries();
    qc.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
    qc.setQueryData(["me"], null);
    navigate("/");
  }
  return (
    <Notice.Provider value={setNotice}>
      <div className="topline">
        Good finds. Fair bids. A little everyday extraordinary.
      </div>
      <header>
        <div className="header-inner">
          <Link className="logo" to="/">
            bidora<span>●</span>
          </Link>
          <nav
            id="primary-navigation"
            aria-label="Main navigation"
            className={menu ? "open" : ""}
          >
            <NavLink to="/catalogue" onClick={() => setMenu(false)}>
              Discover
            </NavLink>
            <NavLink to="/auctions" onClick={() => setMenu(false)}>
              Live auctions
            </NavLink>
            {user && (
              <>
                <NavLink to="/bids">My bids</NavLink>
                <NavLink to="/wins">My wins</NavLink>
                <NavLink to="/orders">Orders</NavLink>
              </>
            )}
            {user?.role === "ADMIN" && <NavLink to="/admin">Admin</NavLink>}
          </nav>
          <div className="header-actions">
            <ThemeToggle />
            <Link aria-label="Shopping bag" to="/cart">
              <ShoppingBag size={21} />
            </Link>
            {user ? (
              <>
                <span className="user-name">{user.name.split(" ")[0]}</span>
                <button aria-label="Log out" onClick={() => void logout()}>
                  <LogOut size={18} />
                </button>
              </>
            ) : (
              <Link to="/login">Sign in</Link>
            )}
            <button
              className="mobile-menu"
              aria-label="Toggle navigation"
              aria-expanded={menu}
              aria-controls="primary-navigation"
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/catalogue" element={<Catalogue />} />
          <Route path="/auctions" element={<Catalogue auctions />} />
          <Route path="/products/:id" element={<Detail />} />
          <Route path="/login" element={<Auth />} />
          <Route path="/register" element={<Auth register />} />
          <Route path="/cart" element={<Cart />} />
          <Route path="/checkout" element={<Checkout />} />
          <Route path="/orders" element={<Orders />} />
          <Route path="/orders/:id" element={<OrderDetail />} />
          <Route
            path="/confirmation/:id"
            element={<OrderDetail confirmation />}
          />
          <Route path="/wins" element={<Orders wins />} />
          <Route path="/bids" element={<MyBids />} />
          <Route path="/admin" element={<Admin />} />
          <Route path="/admin/new" element={<Editor />} />
          <Route path="/admin/:id" element={<Editor />} />
          <Route
            path="*"
            element={
              <div className="empty">
                <h1>Page not found</h1>
                <Link to="/">Back to marketplace</Link>
              </div>
            }
          />
        </Routes>
      </main>
      <footer>
        <Link className="logo" to="/">
          bidora<span>●</span>
        </Link>
        <p>Objects worth discovering. Prices worth a second look.</p>
        <span>Built for considered shopping · INR · India</span>
      </footer>
      {notice && (
        <div role="status" className="toast">
          <CheckCircle2 size={20} />
          {notice}
        </div>
      )}
    </Notice.Provider>
  );
}
