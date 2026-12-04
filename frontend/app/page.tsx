"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import SearchForm from "@/components/SearchForm";
import { openSafarChat } from "@/components/Navbar";
import { api } from "@/lib/api";
import { formatDuration, formatPkr } from "@/lib/format";
import { DESTINATIONS_SHOWCASE, FLEET_GALLERY } from "@/lib/media";

type PopularRoute = {
  from_city: string;
  to_city: string;
  min_price_pkr: number | null;
  duration_minutes: number;
};

export default function Home() {
  const [routes, setRoutes] = useState<PopularRoute[]>([]);
  const [routeError, setRouteError] = useState(false);
  const [activePhotoIndex, setActivePhotoIndex] = useState<number | null>(null);

  useEffect(() => {
    api
      .routes()
      .then(({ routes: all }) => setRoutes(all.slice(0, 6)))
      .catch(() => setRouteError(true));
  }, []);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-12 pt-6 sm:px-6 lg:px-8">
      {/* Production Hero Banner */}
      <section className="relative overflow-hidden rounded-3xl bg-emerald-950 text-white shadow-xl">
        <Image
          src="/images/hero-coach.jpg"
          alt="Safar Express luxury intercity coach on motorway"
          fill
          priority
          className="object-cover object-center opacity-70"
        />
        <div
          className="absolute inset-0"
          style={{
            background:
              "linear-gradient(95deg, rgba(4, 34, 21, 0.94) 0%, rgba(4, 34, 21, 0.78) 52%, rgba(4, 34, 21, 0.25) 100%)",
          }}
        />
        <div className="relative z-10 max-w-2xl px-6 py-12 sm:px-12 sm:py-16 lg:py-20">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 px-3.5 py-1 text-xs font-semibold tracking-wide text-emerald-100 backdrop-blur-sm">
            <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
            16 Cities · Executive, Business &amp; Standard Coaches
          </div>
          <h1 className="text-4xl font-bold leading-[1.12] tracking-tight sm:text-5xl">
            Travel across Pakistan in comfort.
          </h1>
          <p className="mt-4 max-w-xl text-base leading-relaxed text-emerald-50/90 sm:text-lg">
            Compare live departures, pick your exact seat on the coach diagram, and get instant PDF e-tickets — online or with our bilingual AI concierge.
          </p>
          <div className="mt-6 flex flex-wrap gap-3 text-xs font-medium text-emerald-100/95">
            <span className="rounded-lg bg-white/10 px-3 py-1.5 backdrop-blur-xs">✓ Instant seat holds</span>
            <span className="rounded-lg bg-white/10 px-3 py-1.5 backdrop-blur-xs">✓ QR PDF boarding pass</span>
            <span className="rounded-lg bg-white/10 px-3 py-1.5 backdrop-blur-xs">✓ Urdu &amp; English AI chat</span>
          </div>
        </div>
      </section>

      {/* Overlapping Search Bar */}
      <section className="relative z-20 -mt-8 px-1 sm:px-6" aria-label="Search trips">
        <SearchForm />
      </section>

      {/* Visual Destinations Showcase */}
      <section className="mt-14" aria-labelledby="destinations-title">
        <div className="mb-5 flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">Explore destinations</p>
            <h2 id="destinations-title" className="mt-1 text-2xl font-bold tracking-tight">
              Top cities we connect
            </h2>
          </div>
          <Link
            href="/search?from=Islamabad&to=Lahore"
            className="text-sm font-semibold text-primary hover:underline"
          >
            Browse tomorrow&apos;s trips →
          </Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {DESTINATIONS_SHOWCASE.map((dest) => (
            <Link
              key={dest.city}
              href={`/search?from=${encodeURIComponent(dest.from)}&to=${encodeURIComponent(dest.city)}`}
              className="group relative flex h-64 flex-col justify-end overflow-hidden rounded-2xl bg-slate-900 p-5 text-white shadow-sm"
            >
              <Image
                src={dest.image}
                alt={`${dest.city}, Pakistan`}
                fill
                className="object-cover transition duration-500 group-hover:scale-105"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/35 to-transparent" />
              <div className="relative z-10">
                <span className="inline-block rounded-full bg-white/20 px-2.5 py-0.5 text-[11px] font-semibold backdrop-blur-xs">
                  {dest.tag}
                </span>
                <h3 className="mt-2 text-xl font-bold">{dest.city}</h3>
                <p className="mt-1 text-xs text-white/85">{dest.description}</p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      {/* Live Popular Routes from API */}
      <section className="mt-14" aria-labelledby="popular-routes-title">
        <div className="mb-5 flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">Daily departures</p>
            <h2 id="popular-routes-title" className="mt-1 text-2xl font-bold tracking-tight">
              Popular routes &amp; starting fares
            </h2>
          </div>
        </div>
        {routeError ? (
          <p className="rounded-2xl border border-border bg-white p-5 text-sm text-muted">
            Popular routes are unavailable right now. You can still search above.
          </p>
        ) : routes.length ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {routes.map((route) => (
              <Link
                key={`${route.from_city}-${route.to_city}`}
                href={`/search?from=${encodeURIComponent(route.from_city)}&to=${encodeURIComponent(route.to_city)}`}
                className="group flex items-center justify-between gap-4 rounded-2xl border border-border bg-white p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md"
              >
                <div>
                  <p className="text-base font-bold text-foreground">
                    {route.from_city} <span className="text-primary">→</span> {route.to_city}
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    Est. {formatDuration(route.duration_minutes)} · Direct coach
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-muted">From</p>
                  <p className="font-bold text-primary">
                    {route.min_price_pkr ? formatPkr(route.min_price_pkr) : "Check fares"}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <div className="grid animate-pulse gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Loading popular routes">
            {[1, 2, 3, 4, 5, 6].map((item) => (
              <div key={item} className="h-24 rounded-2xl bg-white/80" />
            ))}
          </div>
        )}
      </section>

      {/* Multi-Image Fleet & Journey Gallery */}
      <section className="mt-16" aria-labelledby="bus-gallery-title">
        <div className="mb-5 flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">Our fleet &amp; experience</p>
            <h2 id="bus-gallery-title" className="mt-1 text-2xl font-bold tracking-tight">
              Step inside our coaches
            </h2>
          </div>
          <p className="text-xs text-muted">Click any photo to view full details</p>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FLEET_GALLERY.map((item, idx) => (
            <article
              key={item.key}
              className="group overflow-hidden rounded-2xl border border-border bg-white shadow-xs transition hover:border-primary/35 hover:shadow-md"
            >
              <button
                type="button"
                onClick={() => setActivePhotoIndex(idx)}
                className="relative block h-52 w-full overflow-hidden text-left"
              >
                <Image
                  src={item.image}
                  alt={item.title}
                  fill
                  className="object-cover transition duration-500 group-hover:scale-105"
                />
                <span className="absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur-xs">
                  {item.subtitle}
                </span>
              </button>
              <div className="p-5">
                <h3 className="text-base font-bold text-foreground">{item.title}</h3>
                <p className="mt-1.5 text-xs leading-5 text-muted">{item.description}</p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {item.highlights.map((h) => (
                    <span
                      key={h}
                      className="rounded-md bg-background px-2 py-0.5 text-[11px] font-medium text-primary ring-1 ring-primary/10"
                    >
                      {h}
                    </span>
                  ))}
                </div>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* AI Concierge Callout Banner */}
      <section className="mt-14 overflow-hidden rounded-3xl border border-primary/15 bg-gradient-to-br from-emerald-950 via-primary-dark to-primary p-7 text-white shadow-lg sm:p-10">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div className="max-w-xl">
            <span className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-semibold text-emerald-100">
              <span className="h-2 w-2 rounded-full bg-emerald-400" aria-hidden="true" />
              Safar AI Concierge · English, Roman Urdu &amp; اردو
            </span>
            <h2 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
              Book seats or manage tickets just by chatting.
            </h2>
            <p className="mt-2 text-sm leading-6 text-emerald-50/90">
              Ask our AI assistant for departure times, terminal addresses, seat availability, or even voice-book your ticket in Urdu or English.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => openSafarChat("Islamabad to Lahore tomorrow")}
              className="rounded-xl bg-white px-5 py-3 text-sm font-bold text-primary shadow-sm transition hover:bg-emerald-50"
            >
              Start AI chat
            </button>
            <a
              href={`https://wa.me/${process.env.NEXT_PUBLIC_COMPANY_WHATSAPP ?? "923000000000"}?text=${encodeURIComponent("Hi! I'd like to book a bus ticket with Safar Express.")}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-5 py-3 text-sm font-semibold text-white backdrop-blur-xs transition hover:bg-white/20"
            >
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="currentColor" aria-hidden="true">
                <path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347z"/>
                <path d="M12 0C5.373 0 0 5.373 0 12c0 2.062.522 4.004 1.44 5.701L0 24l6.49-1.404A11.937 11.937 0 0 0 12 24c6.627 0 12-5.373 12-12S18.627 0 12 0zm0 21.818a9.806 9.806 0 0 1-5.016-1.374l-.36-.214-3.728.806.84-3.63-.234-.373A9.818 9.818 0 0 1 2.182 12C2.182 6.57 6.57 2.182 12 2.182S21.818 6.57 21.818 12 17.43 21.818 12 21.818z"/>
              </svg>
              Book on WhatsApp
            </a>
            <Link
              href="/booking"
              className="rounded-xl border border-white/30 bg-white/10 px-5 py-3 text-sm font-semibold text-white backdrop-blur-xs transition hover:bg-white/20"
            >
              Manage booking
            </Link>
          </div>
        </div>
      </section>

      {/* Lightbox modal for fleet photos */}
      {activePhotoIndex !== null && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={FLEET_GALLERY[activePhotoIndex].title}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 backdrop-blur-xs"
          onClick={() => setActivePhotoIndex(null)}
        >
          <div
            className="w-full max-w-3xl overflow-hidden rounded-3xl bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="relative h-[55vh] max-h-[460px] w-full bg-slate-950">
              <Image
                src={FLEET_GALLERY[activePhotoIndex].image}
                alt={FLEET_GALLERY[activePhotoIndex].title}
                fill
                className="object-cover"
              />
              <button
                type="button"
                onClick={() => setActivePhotoIndex(null)}
                aria-label="Close image preview"
                className="absolute right-4 top-4 flex h-10 w-10 items-center justify-center rounded-full bg-black/60 text-xl text-white hover:bg-black/80"
              >
                ×
              </button>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-4 p-6">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-primary">
                  {FLEET_GALLERY[activePhotoIndex].subtitle}
                </p>
                <h3 className="mt-1 text-xl font-bold">{FLEET_GALLERY[activePhotoIndex].title}</h3>
                <p className="mt-1 text-sm text-muted">{FLEET_GALLERY[activePhotoIndex].description}</p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    setActivePhotoIndex((i) =>
                      i === null ? 0 : (i - 1 + FLEET_GALLERY.length) % FLEET_GALLERY.length,
                    )
                  }
                  className="rounded-xl border border-border px-3.5 py-2 text-xs font-semibold hover:bg-background"
                >
                  ← Prev
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setActivePhotoIndex((i) =>
                      i === null ? 0 : (i + 1) % FLEET_GALLERY.length,
                    )
                  }
                  className="rounded-xl border border-border px-3.5 py-2 text-xs font-semibold hover:bg-background"
                >
                  Next →
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
