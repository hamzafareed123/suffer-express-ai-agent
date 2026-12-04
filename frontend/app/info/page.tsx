"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { FLEET_GALLERY } from "@/lib/media";
import { openSafarChat } from "@/components/Navbar";

type CompanyInfo = Awaited<ReturnType<typeof api.company>>;

export default function InfoPage() {
  const [company, setCompany] = useState<CompanyInfo | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .company()
      .then(setCompany)
      .catch((reason: Error) => setError(reason.message || "Company information is temporarily unavailable."));
  }, []);

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">Travel with confidence</p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight sm:text-4xl">Policies, fleet &amp; support</h1>
          <p className="mt-2 max-w-2xl text-sm leading-6 text-muted">
            Everything you need before boarding — luggage allowances, refund timelines, coach amenities, and customer helpline details.
          </p>
        </div>
        <button
          type="button"
          onClick={() => openSafarChat("Tell me about luggage and refund policies")}
          className="inline-flex w-fit items-center gap-2 rounded-xl border border-primary/20 bg-white px-4 py-2.5 text-xs font-semibold text-primary shadow-xs transition hover:bg-primary hover:text-white"
        >
          Ask AI about policies →
        </button>
      </div>

      {error && (
        <p role="alert" className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </p>
      )}

      {!company && !error && (
        <div className="mt-8 grid animate-pulse gap-4 md:grid-cols-2">
          {[1, 2, 3, 4].map((item) => (
            <div key={item} className="h-36 rounded-2xl bg-white" />
          ))}
        </div>
      )}

      {company && (
        <>
          <section className="mt-8 overflow-hidden rounded-3xl bg-primary text-white shadow-sm">
            <div className="grid md:grid-cols-[1.2fr_0.8fr]">
              <div className="p-6 sm:p-8">
                <p className="text-xs font-semibold uppercase tracking-wider text-emerald-100">Official operator</p>
                <h2 className="mt-1 text-2xl font-bold sm:text-3xl">{company.name}</h2>
                <p className="mt-2 max-w-lg text-sm text-emerald-50/90">
                  Direct intercity coach service connecting major cities across Pakistan with reserved seating and digital receipts.
                </p>
                <div className="mt-6 flex flex-wrap gap-3 text-sm">
                  <a href={`tel:${company.phone}`} className="rounded-xl bg-white/15 px-4 py-2 font-medium hover:bg-white/25">
                    Call: {company.phone}
                  </a>
                  <a
                    href={`https://wa.me/${company.whatsapp.replace(/\D/g, "")}`}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-xl bg-white/15 px-4 py-2 font-medium hover:bg-white/25"
                  >
                    WhatsApp support
                  </a>
                  <a href={`mailto:${company.email}`} className="rounded-xl bg-white/15 px-4 py-2 font-medium hover:bg-white/25">
                    {company.email}
                  </a>
                </div>
              </div>
              <div className="relative h-52 w-full md:h-full">
                <Image
                  src="/images/hero-coach.jpg"
                  alt="Safar Express intercity coach"
                  fill
                  className="object-cover"
                />
              </div>
            </div>
          </section>

          <section className="mt-8 grid gap-4 md:grid-cols-2">
            {company.topics.map((topic) => (
              <article key={topic.topic} className="rounded-2xl border border-border bg-white p-6 shadow-xs">
                <h2 className="text-lg font-bold text-foreground">{topic.title}</h2>
                <p className="mt-2.5 whitespace-pre-line text-sm leading-6 text-muted">{topic.content}</p>
              </article>
            ))}
          </section>
        </>
      )}

      <section className="mt-12">
        <h2 className="text-xl font-bold">Our coach classes</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {FLEET_GALLERY.slice(0, 3).map((item) => (
            <article key={item.key} className="overflow-hidden rounded-2xl border border-border bg-white shadow-xs">
              <div className="relative h-44 w-full">
                <Image src={item.image} alt={item.title} fill className="object-cover" />
              </div>
              <div className="p-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-primary">{item.subtitle}</p>
                <h3 className="mt-1 font-bold">{item.title}</h3>
                <p className="mt-1.5 text-xs leading-5 text-muted">{item.description}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <div className="mt-10 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-white p-6">
        <div>
          <p className="font-bold">Ready to plan your journey?</p>
          <p className="text-sm text-muted">Search live schedules or ask our assistant for terminal directions.</p>
        </div>
        <Link href="/" className="rounded-xl bg-primary px-5 py-3 text-sm font-semibold text-white hover:bg-primary-dark">
          Search trips
        </Link>
      </div>
      <p className="mt-6 text-center text-xs text-muted">Demo details and policies are fictional placeholders.</p>
    </main>
  );
}
