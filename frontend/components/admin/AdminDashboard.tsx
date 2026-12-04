"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { api, type AdminBooking } from "@/lib/api";
import { formatPkr } from "@/lib/format";

type Stats = {
  total_bookings: number;
  revenue_pkr: number;
  average_occupancy_percent: number;
  route_occupancy: { from_city: string; to_city: string; occupancy_percent: number }[];
};

export default function AdminDashboard() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [stats, setStats] = useState<Stats | null>(null);
  const [bookings, setBookings] = useState<AdminBooking[]>([]);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [signingOut, setSigningOut] = useState(false);
  const [notifications, setNotifications] = useState<AdminBooking[]>([]);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notificationsRead, setNotificationsRead] = useState(false);
  const [liveError, setLiveError] = useState("");
  const notificationsMenuRef = useRef<HTMLDivElement>(null);
  const knownBookingCodes = useRef(new Set<string>());
  const polling = useRef(false);

  useEffect(() => {
    let active = true;
    Promise.all([api.adminSession(), api.adminStats(), api.adminBookings()])
      .then(([session, nextStats, bookingData]) => {
        if (!active) return;
        setUsername(session.username);
        setStats(nextStats);
        setBookings(bookingData.bookings);
        knownBookingCodes.current = new Set(bookingData.bookings.map((booking) => booking.booking_code));
      })
      .catch((reason: Error & { status?: number }) => {
        if (!active) return;
        if (reason.status === 401) router.replace("/admin/login");
        else setError(reason.message || "Could not load admin data.");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [router]);

  useEffect(() => {
    if (loading) return;
    let active = true;

    async function refreshLiveData() {
      if (document.hidden || polling.current) return;
      polling.current = true;
      try {
        const [bookingData, nextStats] = await Promise.all([api.adminBookings(), api.adminStats()]);
        if (!active) return;
        const freshBookings = bookingData.bookings.filter(
          (booking) => !knownBookingCodes.current.has(booking.booking_code),
        );
        for (const booking of bookingData.bookings) {
          knownBookingCodes.current.add(booking.booking_code);
        }
        setBookings(bookingData.bookings);
        setStats(nextStats);
        setLiveError("");
        if (freshBookings.length) {
          setNotifications((current) => [...freshBookings, ...current].slice(0, 5));
          setNotificationsRead(false);
        }
      } catch (reason) {
        if (!active) return;
        const failure = reason as Error & { status?: number };
        if (failure.status === 401) router.replace("/admin/login");
        else setLiveError("Live updates paused briefly. Retrying automatically.");
      } finally {
        polling.current = false;
      }
    }

    const interval = window.setInterval(() => { void refreshLiveData(); }, 5_000);
    const handleVisibility = () => { if (!document.hidden) void refreshLiveData(); };
    document.addEventListener("visibilitychange", handleVisibility);
    return () => {
      active = false;
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [loading, router]);

  useEffect(() => {
    if (!notificationsOpen) return;
    function closeOnOutsideClick(event: MouseEvent) {
      if (!notificationsMenuRef.current?.contains(event.target as Node)) setNotificationsOpen(false);
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setNotificationsOpen(false);
    }
    document.addEventListener("mousedown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("mousedown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [notificationsOpen]);

  const filtered = useMemo(() => bookings.filter((booking) => {
    const search = query.trim().toLowerCase();
    const matchesQuery = !search || [booking.booking_code, booking.passenger_name, booking.from_city, booking.to_city]
      .some((value) => value.toLowerCase().includes(search));
    const matchesStatus = statusFilter === "all" || booking.status === statusFilter;
    return matchesQuery && matchesStatus;
  }), [bookings, query, statusFilter]);

  async function logout() {
    setSigningOut(true);
    try { await api.adminLogout(); } catch { /* the session may already have expired */ }
    router.replace("/admin/login");
  }

  if (loading) return <main className="min-h-screen animate-pulse bg-[#f2f5f7] p-8"><div className="mx-auto h-40 max-w-7xl rounded-2xl bg-white" /></main>;

  return (
    <main className="min-h-screen bg-[#f2f5f7] text-slate-900">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between px-4 py-4 sm:px-8">
          <div className="flex items-center gap-3"><div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-sm font-bold text-white">SE</div><div><p className="font-bold leading-5">Safar Express</p><p className="text-xs text-slate-500">Operations dashboard</p></div></div>
          <div className="flex items-center gap-3">
            <div className="relative" ref={notificationsMenuRef}>
              <button
                type="button"
                onClick={() => {
                  const open = !notificationsOpen;
                  setNotificationsOpen(open);
                  if (open) setNotificationsRead(true);
                }}
                aria-label={`Notifications${notifications.length && !notificationsRead ? `, ${notifications.length} unread` : ""}`}
                aria-expanded={notificationsOpen}
                aria-haspopup="dialog"
                className="relative flex h-10 w-10 items-center justify-center rounded-full text-rose-600 transition hover:bg-rose-50 focus:outline-none focus:ring-2 focus:ring-rose-300"
              >
                <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="h-6 w-6" stroke="currentColor" strokeWidth="1.8">
                  <path strokeLinecap="round" strokeLinejoin="round" d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />
                </svg>
                {notifications.length > 0 && !notificationsRead && <span className="absolute right-0.5 top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold leading-none text-white">{notifications.length}</span>}
              </button>
              {notificationsOpen && <section role="dialog" aria-label="Booking notifications" className="absolute right-0 top-full z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-slate-200 bg-white text-left shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3"><div><h2 className="font-bold text-slate-900">Notifications</h2><p className="text-xs text-slate-500">Live booking updates</p></div>{notifications.length > 0 && <button type="button" onClick={() => { setNotifications([]); setNotificationsRead(true); }} className="text-xs font-semibold text-rose-700 hover:underline">Clear</button>}</div>
                {notifications.length > 0 ? <ul className="max-h-96 divide-y divide-slate-100 overflow-y-auto" aria-live="polite">{notifications.map((booking) => <li key={booking.booking_code} className="px-4 py-3 hover:bg-slate-50"><p className="flex items-center justify-between gap-3"><strong className="text-sm text-slate-900">New booking</strong><span className="text-xs font-semibold text-primary">{formatPkr(booking.total_price_pkr)}</span></p><p className="mt-1 text-xs text-slate-600"><strong>{booking.booking_code}</strong> · {booking.passenger_name}</p><p className="mt-1 text-xs text-slate-500">{booking.from_city} to {booking.to_city}</p></li>)}</ul> : <p className="px-4 py-8 text-center text-sm text-slate-500">You’re all caught up.</p>}
              </section>}
            </div>
            <span className="hidden text-sm text-slate-500 sm:inline">Signed in as <strong className="text-slate-800">{username}</strong></span><button type="button" onClick={logout} disabled={signingOut} className="rounded-lg border border-slate-200 px-3.5 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-60">{signingOut ? "Signing out…" : "Sign out"}</button>
          </div>
        </div>
      </header>

      <div className="mx-auto grid max-w-[1440px] gap-8 px-4 py-7 sm:px-8 lg:grid-cols-[220px_minmax(0,1fr)]">
        <aside className="hidden lg:block">
          <p className="px-3 pb-2 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">Workspace</p>
          <a href="#overview" className="flex items-center gap-3 rounded-lg bg-primary/10 px-3 py-2.5 text-sm font-semibold text-primary"><span aria-hidden="true">▦</span> Overview</a>
          <a href="#bookings" className="mt-1 flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-600 hover:bg-white"><span aria-hidden="true">▤</span> Bookings</a>
          <div className="mt-8 rounded-xl border border-slate-200 bg-white p-4"><p className="text-xs font-semibold text-slate-700">Operations status</p><p className="mt-2 flex items-center gap-2 text-xs text-slate-500"><span className="h-2 w-2 rounded-full bg-emerald-500" /> Database connected</p><p className="mt-1 text-xs text-slate-400">Pakistan Standard Time</p></div>
        </aside>

        <div className="min-w-0 space-y-7">
          <section id="overview" className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-sm font-semibold text-primary">Operations</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Dashboard</h1><p className="mt-1 text-sm text-slate-500">Live booking and fleet performance overview.</p></div><p className="flex items-center gap-2 rounded-lg bg-white px-3 py-2 text-xs font-medium text-slate-500 ring-1 ring-slate-200"><span className={`h-2 w-2 rounded-full ${liveError ? "bg-amber-500" : "animate-pulse bg-emerald-500"}`} />{liveError ? "Reconnecting" : "Live · checks every 5 seconds"}</p></section>

          {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div>}
          {liveError && <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{liveError}</div>}
          {stats && <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" aria-label="Key performance indicators">
            <Metric label="Confirmed bookings" value={stats.total_bookings.toLocaleString()} hint="All time" icon="↗" />
            <Metric label="Provider-confirmed revenue" value={formatPkr(stats.revenue_pkr)} hint="Test and simulated payments excluded" icon="₨" />
            <Metric label="Average seat occupancy" value={`${stats.average_occupancy_percent}%`} hint="Upcoming scheduled trips" icon="◉" />
          </section>}

          {stats && <section className="grid gap-4 xl:grid-cols-[1.2fr_0.8fr]">
            <div className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6"><div className="flex items-center justify-between"><div><h2 className="font-bold">Route occupancy</h2><p className="mt-1 text-xs text-slate-500">Seats booked on upcoming departures</p></div><span className="rounded-md bg-slate-100 px-2 py-1 text-xs text-slate-500">By route</span></div>
              <div className="mt-5 space-y-4">{stats.route_occupancy.slice(0, 6).map((route) => <div key={`${route.from_city}-${route.to_city}`}><div className="mb-1.5 flex justify-between gap-3 text-xs"><span className="font-medium text-slate-700">{route.from_city} <span className="text-slate-400">→</span> {route.to_city}</span><span className="tabular-nums text-slate-500">{route.occupancy_percent}%</span></div><div className="h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-primary" style={{ width: `${Math.min(100, route.occupancy_percent)}%` }} /></div></div>)}{!stats.route_occupancy.length && <p className="py-6 text-center text-sm text-slate-400">No upcoming route data yet.</p>}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5 sm:p-6"><h2 className="font-bold">Today’s operations</h2><p className="mt-1 text-xs text-slate-500">Quick snapshot</p><div className="mt-5 divide-y divide-slate-100"><Snapshot label="Upcoming routes" value={stats.route_occupancy.length.toString()} /><Snapshot label="Average occupancy" value={`${stats.average_occupancy_percent}%`} /><Snapshot label="Total bookings" value={stats.total_bookings.toLocaleString()} /></div><a href="#bookings" className="mt-5 inline-flex text-sm font-semibold text-primary hover:underline">Review bookings <span className="ml-1">→</span></a></div>
          </section>}

          <section id="bookings" className="overflow-hidden rounded-xl border border-slate-200 bg-white">
            <div className="flex flex-col gap-4 border-b border-slate-200 p-5 sm:flex-row sm:items-center sm:justify-between sm:px-6"><div><h2 className="font-bold">Recent bookings</h2><p className="mt-1 text-xs text-slate-500">Search and review passenger reservations.</p></div><div className="flex flex-col gap-2 sm:flex-row"><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search code, passenger, route" className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-primary sm:w-64" /><select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter booking status" className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"><option value="all">All statuses</option><option value="confirmed">Confirmed</option><option value="cancelled">Cancelled</option></select></div></div>
            {error ? <div className="p-8 text-center text-sm text-slate-500">Booking records are unavailable right now.</div> : filtered.length ? <div className="overflow-x-auto"><table className="w-full min-w-[980px] text-left text-sm"><thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500"><tr><th className="px-6 py-3 font-semibold">Booking</th><th className="px-4 py-3 font-semibold">Passenger</th><th className="px-4 py-3 font-semibold">Journey</th><th className="px-4 py-3 font-semibold">Departure</th><th className="px-4 py-3 font-semibold">Seats</th><th className="px-4 py-3 font-semibold">Fare</th><th className="px-4 py-3 font-semibold">Payment</th><th className="px-4 py-3 font-semibold">Status</th></tr></thead><tbody className="divide-y divide-slate-100">{filtered.map((booking) => <tr key={booking.booking_code} className="hover:bg-slate-50/70"><td className="whitespace-nowrap px-6 py-4 font-semibold text-primary">{booking.booking_code}</td><td className="px-4 py-4"><p className="font-medium">{booking.passenger_name}</p><p className="mt-0.5 text-xs text-slate-400">•••• {booking.passenger_phone.slice(-4)}</p></td><td className="whitespace-nowrap px-4 py-4 text-slate-600">{booking.from_city} → {booking.to_city}<p className="mt-0.5 text-xs text-slate-400">{booking.bus_type}</p></td><td className="whitespace-nowrap px-4 py-4 text-slate-600">{booking.departure_local}</td><td className="px-4 py-4 text-slate-600">{booking.seat_numbers.join(", ")}</td><td className="whitespace-nowrap px-4 py-4 font-medium">{formatPkr(booking.total_price_pkr)}</td><td className="px-4 py-4"><PaymentBadge status={booking.payment_status} /></td><td className="px-4 py-4"><StatusBadge status={booking.status} /></td></tr>)}</tbody></table></div> : <div className="p-10 text-center"><p className="font-semibold text-slate-700">No bookings match this filter.</p><p className="mt-1 text-sm text-slate-500">Try changing your search or status selection.</p></div>}
            <div className="border-t border-slate-100 px-6 py-3 text-xs text-slate-400">Showing {filtered.length} of {bookings.length} bookings</div>
          </section>
        </div>
      </div>
    </main>
  );
}

function Metric({ label, value, hint, icon }: { label: string; value: string; hint: string; icon: string }) {
  return <article className="rounded-xl border border-slate-200 bg-white p-5"><div className="flex items-start justify-between"><p className="text-sm font-medium text-slate-500">{label}</p><span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 font-bold text-primary">{icon}</span></div><p className="mt-4 text-2xl font-bold tracking-tight tabular-nums">{value}</p><p className="mt-1 text-xs text-slate-400">{hint}</p></article>;
}

function Snapshot({ label, value }: { label: string; value: string }) {
  return <div className="flex items-center justify-between py-3 text-sm"><span className="text-slate-500">{label}</span><strong className="tabular-nums">{value}</strong></div>;
}

function StatusBadge({ status }: { status: string }) {
  const confirmed = status === "confirmed";
  return <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${confirmed ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600"}`}><span className={`h-1.5 w-1.5 rounded-full ${confirmed ? "bg-emerald-500" : "bg-slate-400"}`} />{status}</span>;
}

function PaymentBadge({ status }: { status: string }) {
  const style = status === "paid" ? "bg-emerald-50 text-emerald-700" : status === "pending" ? "bg-amber-50 text-amber-700" : "bg-slate-100 text-slate-600";
  return <span className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${style}`}>{status.replaceAll("_", " ")}</span>;
}
