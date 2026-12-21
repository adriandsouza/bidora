export interface User {
  id: number;
  name: string;
  email: string;
  role: "BUYER" | "ADMIN";
}
export interface Auction {
  id: number;
  status: string;
  end_time: string;
  highest_bid: string | null;
  starting_price: string;
  minimum_increment: string;
  revision: number;
  bid_count?: number;
}
export interface Product {
  server_time: string;
  id: number;
  title: string;
  description: string;
  category: string;
  category_id: number;
  price: string;
  stock: number;
  listing_type: string;
  specifications: Record<string, string>;
  tags: string[];
  images: { path: string; alt: string }[];
  auction: Auction | null;
}
export interface Category {
  id: number;
  name: string;
}
export interface SearchResult {
  items: Product[];
  total: number;
  page: number;
  size: number;
  filters: Record<string, string | null>;
  ai_fallback: boolean;
}
export interface AuctionState {
  id: number;
  status: string;
  start_time: string;
  end_time: string;
  server_time: string;
  highest_bid: string | null;
  highest_bidder_id: number | null;
  minimum_bid: string;
  revision: number;
  history: { id: number; amount: string; bidder: string; created_at: string }[];
}
export interface Order {
  id: number;
  title?: string | null;
  total: string;
  status: string;
  auction_id: number | null;
  created_at: string;
  items?: {
    title: string;
    quantity: number;
    unit_price: string;
    line_total: string;
    product_id: number;
  }[];
}
