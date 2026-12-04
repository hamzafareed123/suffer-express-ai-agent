"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import Link from "next/link";
import { openSafarChat } from "@/components/Navbar";

export default function ManageBookingLookupPage() {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = code.trim().toUpperCase();
    if (!cleaned) {
      setError("Enter your booking reference code (e.g. SAF-XXXXXX).");
      return;
    }
    setError("");
    router.push(`/booking/${encodeURIComponent(cleaned)}`);
  }

  return (
    <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12 sm:px-6 lg:px-8">
      <div className="grid gap-8 md:grid-cols-[1.15fr_0.85fr] md:items-center">
        <section className="rounded-3xl border border-border bg-white p-6 shadow-sm sm:p-8">
          <p className="text-xs font-bold uppercase tracking-[0.18em] text-primary">
            Manage booking
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight">
            Find your e-ticket
          </h1>
          <p className="mt-2 text-sm leading-6 text-muted">
            Enter your Safar Express booking code to view departure details, download your PDF receipt, or complete online payment.
          </p>

          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <label className="block text-sm">
              <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-muted">
                Booking reference code
              </span>
              <input
                value={code}
                onChange={(e) => setCode(e.target.value.toUpperCase())}
                placeholder="SAF-XXXXXX"
                maxLength={20}
                className="w-full rounded-xl border border-border bg-background/60 px-4 py-3 font-mono text-base font-semibold uppercase tracking-wider outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
              />
            </label>
            {error && (
              <p role="alert" className="text-sm text-red-700">
                {error}
              </p>
            )}
            <button
              type="submit"
              className="w-full rounded-xl bg-primary px-5 py-3.5 font-semibold text-white shadow-sm transition hover:bg-primary-dark"
            >
              View booking &amp; receipt
            </button>
          </form>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5 text-xs text-muted">
            <span>Need to cancel or check refund terms?</span>
            <button
              type="button"
              onClick={() => openSafarChat("I want to check or cancel my booking")}
              className="font-semibold text-primary hover:underline"
            >
              Ask AI Assistant →
            </button>
          </div>
        </section>

        <div className="overflow-hidden rounded-3xl border border-border bg-white shadow-sm">
          <div className="relative h-56 w-full">
            <Image
              src="/images/coach-executive.jpg"
              alt="Executive class cabin interior"
              fill
              className="object-cover"
            />
          </div>
          <div className="p-5">
            <h2 className="font-bold text-foreground">Boarding checklist</h2>
            <ul className="mt-3 space-y-2 text-xs leading-5 text-muted">
              <li>• Arrive at the terminal 30 minutes before departure (45 min for Karachi &amp; Quetta).</li>
              <li>• Keep your CNIC and booking code or PDF receipt handy.</li>
              <li>• One bag up to 20 kg is included free with your seat.</li>
            </ul>
            <Link
              href="/info"
              className="mt-4 inline-block text-xs font-semibold text-primary hover:underline"
            >
              View full travel policies →
            </Link>
          </div>
        </div>
      </div>
    </main>
  );
}
