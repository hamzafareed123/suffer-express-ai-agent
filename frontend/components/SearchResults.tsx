"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import SearchForm from "@/components/SearchForm";
import TripCard from "@/components/TripCard";
import { api, type Trip } from "@/lib/api";
import { formatDateInput, formatDisplayDate, offsetKarachiDate } from "@/lib/format";

type Props = { from: string; to: string; date: string };

export default function SearchResults({ from, to, date }: Props) {
  const router = useRouter();
  const [trips, setTrips] = useState<Trip[]>([]);
  const [loading, setLoading] = useState(Boolean(from && to && date));
  const [error, setError] = useState(!from || !to || !date ? "Choose a route and date to see available trips." : "");
  const [timeFilter, setTimeFilter] = useState("any");
  const [busClassFilter, setBusClassFilter] = useState("all");
  const [sort, setSort] = useState("departure");
  const [today, setToday] = useState("");
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setToday(formatDateInput(new Date()));
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (!from || !to || !date) return;
    let active = true;
    api
      .trips(from, to, date)
      .then((result) => {
        if (active) setTrips(result.trips);
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message || "We could not load trips. Please try again.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [from, to, date, retryKey]);

  function retrySearch() {
    setError("");
    setLoading(true);
    setRetryKey((k) => k + 1);
  }

  const visibleTrips = useMemo(() => {
    const filtered = trips.filter((trip) => {
      if (busClassFilter !== "all" && trip.bus_type.toLowerCase() !== busClassFilter) {
        return false;
      }
      if (timeFilter === "any") return true;
      const hour = new Date(trip.departure_time).toLocaleString("en-US", {
        timeZone: "Asia/Karachi",
        hour: "numeric",
        hour12: false,
      });
      const numericHour = Number(hour) % 24;
      if (timeFilter === "morning") return numericHour >= 5 && numericHour < 12;
      if (timeFilter === "afternoon") return numericHour >= 12 && numericHour < 17;
      return numericHour >= 17 || numericHour < 5;
    });
    return [...filtered].sort((a, b) =>
      sort === "price" ? a.price_pkr - b.price_pkr : a.departure_time.localeCompare(b.departure_time),
    );
  }, [trips, timeFilter, busClassFilter, sort]);

  const prevDate = date ? offsetKarachiDate(-1, date) : "";
  const nextDate = date ? offsetKarachiDate(1, date) : "";
  const canGoPrev = Boolean(prevDate && (!today || prevDate >= today));

  function goToDate(targetDate: string) {
    if (!from || !to || !targetDate) return;
    router.push(`/search?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&date=${encodeURIComponent(targetDate)}`);
  }

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
      <nav aria-label="Breadcrumb" className="mb-5 flex items-center gap-2 text-sm text-muted">
        <Link className="hover:text-primary" href="/">Home</Link>
        <span>/</span>
        <span className="font-medium text-foreground">Search results</span>
      </nav>

      <SearchForm
        initialFrom={from || "Islamabad"}
        initialTo={to || "Lahore"}
        initialDate={date || undefined}
        variant="compact"
      />

      <div className="mt-8 flex flex-col justify-between gap-4 rounded-2xl border border-border bg-white p-5 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {from && to ? (
              <>
                {from} <span className="text-primary">→</span> {to}
              </>
            ) : (
              "Available trips"
            )}
          </h1>
          {date && (
            <p className="mt-1 text-sm text-muted">
              {formatDisplayDate(date)} ({date}) · {loading ? "Loading departures…" : `${visibleTrips.length} coach${visibleTrips.length === 1 ? "" : "es"} shown`}
            </p>
          )}
        </div>

        {from && to && date && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={!canGoPrev}
              onClick={() => goToDate(prevDate)}
              className="rounded-lg border border-border bg-background px-3 py-2 text-xs font-semibold text-foreground transition hover:border-primary/40 hover:text-primary disabled:cursor-not-allowed disabled:opacity-40"
            >
              ← Prev day
            </button>
            <button
              type="button"
              onClick={() => goToDate(nextDate)}
              className="rounded-lg border border-border bg-background px-3 py-2 text-xs font-semibold text-foreground transition hover:border-primary/40 hover:text-primary"
            >
              Next day →
            </button>
          </div>
        )}
      </div>

      {/* Filters bar */}
      <div className="mt-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Coach class filter">
          {[
            { id: "all", label: "All classes" },
            { id: "executive", label: "Executive" },
            { id: "business", label: "Business" },
            { id: "standard", label: "Standard" },
          ].map((cls) => (
            <button
              key={cls.id}
              type="button"
              onClick={() => setBusClassFilter(cls.id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                busClassFilter === cls.id
                  ? "bg-primary text-white shadow-xs"
                  : "border border-border bg-white text-muted hover:border-primary/30 hover:text-primary"
              }`}
            >
              {cls.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-3">
          <label className="flex items-center gap-2 text-xs font-semibold text-muted">
            Time
            <select
              className="rounded-lg border border-border bg-white px-3 py-2 text-sm font-medium text-foreground outline-none focus:border-primary"
              value={timeFilter}
              onChange={(e) => setTimeFilter(e.target.value)}
            >
              <option value="any">Any time</option>
              <option value="morning">Morning (5am–12pm)</option>
              <option value="afternoon">Afternoon (12pm–5pm)</option>
              <option value="evening">Evening / Night</option>
            </select>
          </label>
          <label className="flex items-center gap-2 text-xs font-semibold text-muted">
            Sort
            <select
              className="rounded-lg border border-border bg-white px-3 py-2 text-sm font-medium text-foreground outline-none focus:border-primary"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option value="departure">Earliest departure</option>
              <option value="price">Lowest fare</option>
            </select>
          </label>
        </div>
      </div>

      <section className="mt-5 space-y-3.5" aria-live="polite">
        {loading &&
          [1, 2, 3].map((item) => (
            <div key={item} className="h-32 animate-pulse rounded-2xl border border-border bg-white" />
          ))}
        {!loading && error && (
          <div role="alert" className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-800 sm:flex-row sm:items-center">
            <span>{error}</span>
            {from && to && date && (
              <button
                type="button"
                onClick={retrySearch}
                className="rounded-lg bg-red-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-800"
              >
                Retry
              </button>
            )}
          </div>
        )}
        {!loading && !error && !visibleTrips.length && (
          <div className="rounded-2xl border border-border bg-white p-10 text-center">
            <p className="text-base font-bold text-foreground">No coaches found for this filter.</p>
            <p className="mt-1 text-sm text-muted">Try switching the coach class, time of day, or checking the next day.</p>
            {from && to && date && (
              <button
                type="button"
                onClick={() => {
                  setBusClassFilter("all");
                  setTimeFilter("any");
                  if (!trips.length) goToDate(nextDate);
                }}
                className="mt-4 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-white hover:bg-primary-dark"
              >
                {trips.length ? "Reset filters" : `Check ${formatDisplayDate(nextDate)}`}
              </button>
            )}
          </div>
        )}
        {!loading && !error && visibleTrips.map((trip) => <TripCard key={trip.trip_id} trip={trip} />)}
      </section>
    </main>
  );
}
