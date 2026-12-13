// ================= DANE Z API =================

export type Status = "new" | "preparing" | "ready" | "delivered" | "cancelled";

export interface Drink {
  drink_id: number;
  name: string;
  price_grosz: number;
  available: boolean;
}

export interface OrderItem {
  item_id: number;
  name: string;
  price_grosz: number;
  status: Status;
}

export interface Order {
  order_id: string;
  table_id: number;
  created_at_ms: number;
  items: OrderItem[];
}

export interface Glass {
  glass_id: number;
  table_id: number | null;
  manual_table_id: number | null;
  mass_g: number;
  tare_g: number | null;
  fill_percent: number | null;
  present: boolean | null;
  stale: boolean;
}
