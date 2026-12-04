"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { formatDateInput, offsetKarachiDate } from "@/lib/format";

type Props = {
  initialFrom?: string;
  initialTo?: string;
  initialDate?: string;
  variant?: "hero" | "compact";
};

export default function SearchForm({
  initialFrom = "Islamabad",
  initialTo = "Lahore",
  initialDate,
  variant = "hero",
}: Props) {
  const router = useRouter();
  const [cities, setCities] = useState<string[]>([]);
  const [destinations, setDestinations] = useState<string[]>([]);
  const [from, setFrom] = useState(initialFrom);
  const [to, setTo] = useState(initialTo);
  const [today, setToday] = useState("");
  const [tomorrow, setTomorrow] = useState("");
  const [date, setDate] = useState(initialDate || "");
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const t = formatDateInput(new Date());
      const tm = offsetKarachiDate(1, t);
      setToday(t);
      setTomorrow(tm);
      if (!initialDate) {
        setDate(tm);
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, [initialDate]);

  useEffect(() => {
    let active = true;
    api
      .cities()
      .then((r) => {
        if (active) setCities(r.cities);
      })
      .catch(() => {
        if (active) setError("Could not load cities");
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!from) return;
    let active = true;
    api
      .destinations(from)
      .then((r) => {
        if (!active) return;
        const names = r.destinations.map((d) => d.to_city);
        setDestinations(names);
        setTo((currentTo) => (names.length && !names.includes(currentTo) ? names[0] : currentTo));
      })
      .catch(() => {
        if (active) setDestinations([]);
      });
    return () => {
      active = false;
    };
  }, [from]);

  function swap() {
    setFrom(to);
    setTo(from);
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!from || !to || !date) return;
    router.push(
      `/search?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&date=${encodeURIComponent(date)}`,
    );
  }

  const fromOptions = cities.length ? cities : [from].filter(Boolean);
  const rawToOptions = destinations.length
    ? destinations
    : cities.filter((c) => c !== from);
  const toOptions = rawToOptions.length ? rawToOptions : [to].filter(Boolean);

  return (
    <form
      onSubmit={onSubmit}
      className={`animate-fade-up rounded-2xl border border-primary/10 bg-surface shadow-lg shadow-emerald-950/5 ${
        variant === "hero" ? "p-5 sm:p-7" : "p-4 sm:p-5"
      }`}
    >
      {error && (
        <p role="alert" className="mb-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr_1.15fr_auto] md:items-end">
        <label className="block text-sm">
          <span className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted">
            <span className="h-2 w-2 rounded-full bg-primary" aria-hidden="true" />
            Departure city
          </span>
          <select
            className="w-full rounded-xl border border-border bg-background/60 px-3.5 py-3 text-sm font-medium text-foreground outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
            value={from}
            onChange={(e) => setFrom(e.target.value)}
          >
            {fromOptions.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>

        <button
          type="button"
          onClick={swap}
          className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-border bg-white text-primary shadow-xs transition hover:border-primary/40 hover:bg-primary/5 md:mb-0.5"
          aria-label="Swap departure and destination cities"
          title="Swap cities"
        >
          <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 7h12m0 0-3-3m3 3-3 3M16 13H4m0 0 3-3m-3 3 3 3" />
          </svg>
        </button>

        <label className="block text-sm">
          <span className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-muted">
            <span className="h-2 w-2 rounded-full border-2 border-primary" aria-hidden="true" />
            Arrival city
          </span>
          <select
            className="w-full rounded-xl border border-border bg-background/60 px-3.5 py-3 text-sm font-medium text-foreground outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
            value={to}
            onChange={(e) => setTo(e.target.value)}
          >
            {toOptions.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>

        <div>
          <div className="mb-1.5 flex items-center justify-between gap-2">
            <label htmlFor="search-travel-date" className="text-xs font-semibold uppercase tracking-wider text-muted">
              Travel date
            </label>
            {today && tomorrow && (
              <div className="flex gap-1.5 text-[11px] font-semibold">
                <button
                  type="button"
                  onClick={() => setDate(today)}
                  className={`rounded-md px-2 py-0.5 transition ${
                    date === today ? "bg-primary text-white" : "bg-primary/10 text-primary hover:bg-primary/20"
                  }`}
                >
                  Today
                </button>
                <button
                  type="button"
                  onClick={() => setDate(tomorrow)}
                  className={`rounded-md px-2 py-0.5 transition ${
                    date === tomorrow ? "bg-primary text-white" : "bg-primary/10 text-primary hover:bg-primary/20"
                  }`}
                >
                  Tomorrow
                </button>
              </div>
            )}
          </div>
          <input
            id="search-travel-date"
            type="date"
            min={today || undefined}
            required
            className="w-full rounded-xl border border-border bg-background/60 px-3.5 py-3 text-sm font-medium text-foreground outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
            value={date}
            onChange={(e) => setDate(e.target.value)}
          />
        </div>

        <button
          type="submit"
          className="inline-flex h-[46px] items-center justify-center gap-2 rounded-xl bg-primary px-6 font-semibold text-white shadow-sm transition hover:bg-primary-dark active:scale-[0.99]"
        >
          <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <circle cx="9" cy="9" r="6" />
            <path strokeLinecap="round" d="m13.5 13.5 3.5 3.5" />
          </svg>
          Search buses
        </button>
      </div>
    </form>
  );
}
