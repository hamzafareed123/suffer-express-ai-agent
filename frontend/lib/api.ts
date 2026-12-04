const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.message === "string" && body.message) {
        message = body.message;
      } else if (typeof body.error === "string" && body.error) {
        message = body.error;
      } else if (typeof body.detail === "string" && body.detail) {
        message = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length) {
        message = body.detail
          .map((item: { msg?: string; loc?: unknown[] }) => {
            const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : undefined;
            return field && item.msg ? `${String(field).replaceAll("_", " ")}: ${item.msg}` : item.msg;
          })
          .filter(Boolean)
          .join("; ") || message;
      }
    } catch {
      /* ignore */
    }
    const err = new Error(message) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<T>;
}

export type Trip = {
  trip_id: number;
  from_city: string;
  to_city: string;
  bus_type: string;
  departure_time: string;
  departure_local: string;
  arrival_local: string;
  duration_minutes: number;
  price_pkr: number;
  available_seats: number;
  from_terminal: string;
  to_terminal: string;
};

export type Seat = { seat_number: number; status: string };

export type BookingRecord = {
  booking_id?: number;
  booking_code: string;
  trip_id?: number;
  passenger_name: string;
  passenger_phone?: string;
  passenger_email: string | null;
  confirmation_email_status?: string;
  seat_numbers: number[];
  price_per_seat_pkr?: number;
  total_price_pkr: number;
  status: "confirmed" | "cancelled";
  departure_time?: string;
  departure_local: string;
  duration_minutes: number;
  distance_km?: number;
  from_city: string;
  to_city: string;
  from_terminal: string;
  from_terminal_address: string;
  to_terminal: string;
  bus_type: string;
  receipt_url: string | null;
  created_at?: string;
  payment_status: "pay_at_terminal" | "pending" | "paid" | "failed" | "refund_pending" | "refunded";
  online_payment_available: boolean;
  demo_payment_available: boolean;
  payment_provider: string | null;
  payment_checkout_provider: "stripe" | "safepay" | null;
};

export const api = {
  cities: () => request<{ cities: string[] }>("/api/cities"),
  destinations: (from: string) =>
    request<{
      destinations: {
        to_city: string;
        starting_price_pkr: number;
        duration_minutes: number;
      }[];
    }>(`/api/destinations?from=${encodeURIComponent(from)}`),
  trips: (from: string, to: string, date: string) =>
    request<{ trips: Trip[] }>(
      `/api/trips?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&date=${date}`
    ),
  trip: (id: number) => request<Trip>(`/api/trips/${id}`),
  seats: (id: number) =>
    request<{ seats: Seat[]; available_seat_numbers: number[] }>(
      `/api/trips/${id}/seats`
    ),
  company: () =>
    request<{
      name: string;
      phone: string;
      whatsapp: string;
      email: string;
      topics: { topic: string; title: string; content: string }[];
    }>("/api/company"),
  hold: (trip_id: number, seat_numbers: number[], session_id: string) =>
    request<{ held_until: string; total_price_pkr: number; hold_minutes: number }>("/api/bookings/hold", {
      method: "POST",
      body: JSON.stringify({ trip_id, seat_numbers, session_id }),
    }),
  release: (trip_id: number, seat_numbers: number[], session_id: string) =>
    request("/api/bookings/release", {
      method: "POST",
      body: JSON.stringify({ trip_id, seat_numbers, session_id }),
    }),
  confirm: (body: {
    trip_id: number;
    seat_numbers: number[];
    session_id: string;
    passenger_name: string;
    passenger_phone: string;
    passenger_email: string;
  }) =>
    request<{ booking_code: string; receipt_url?: string; confirmation_email_status: string }>("/api/bookings/confirm", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  booking: (code: string) => request<BookingRecord>(`/api/bookings/${encodeURIComponent(code)}`),
  startCheckout: (code: string) =>
    request<{ booking_code: string; checkout_url: string; payment_status: string; expires_at: string }>(`/api/bookings/${encodeURIComponent(code)}/checkout`, { method: "POST" }),
  demoPayment: (code: string) =>
    request<{ booking_code: string; payment_status: string; payment_provider: "demo"; simulated: true; message: string }>(`/api/bookings/${encodeURIComponent(code)}/demo-payment`, { method: "POST" }),
  adminLogin: (username: string, password: string) =>
    request<{ authenticated: boolean }>("/api/admin/login", {
      method: "POST",
      credentials: "include",
      body: JSON.stringify({ username, password }),
    }),
  adminSession: () =>
    request<{ authenticated: boolean; username: string }>("/api/admin/session", {
      credentials: "include",
    }),
  adminLogout: () =>
    request<{ authenticated: boolean }>("/api/admin/logout", {
      method: "POST",
      credentials: "include",
    }),
  adminBookings: () =>
    request<{ bookings: AdminBooking[] }>("/api/admin/bookings", { credentials: "include" }),
  adminStats: () =>
    request<{
      total_bookings: number;
      revenue_pkr: number;
      average_occupancy_percent: number;
      route_occupancy: { from_city: string; to_city: string; occupancy_percent: number }[];
    }>("/api/admin/stats", { credentials: "include" }),
  chat: (session_id: string, message: string) =>
    request<{
      reply: string;
      awaiting_confirmation: boolean;
      actions: { label: "Download receipt" | "View booking" | "Pay online"; url: string }[];
      tool_calls: { name: string; args: unknown; result?: string }[];
    }>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ session_id, message }),
    }),
  routes: () =>
    request<{
      routes: {
        from_city: string;
        to_city: string;
        min_price_pkr: number | null;
        duration_minutes: number;
      }[];
    }>("/api/routes"),
};

export type AdminBooking = {
  booking_code: string;
  passenger_name: string;
  passenger_phone: string;
  seat_numbers: number[];
  total_price_pkr: number;
  status: string;
  payment_status: string;
  payment_provider: string | null;
  from_city: string;
  to_city: string;
  bus_type: string;
  departure_time: string;
  departure_local: string;
  created_at: string;
};

export { API_URL };
