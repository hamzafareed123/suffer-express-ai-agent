"use client";

import Image from "next/image";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, type BookingRecord } from "@/lib/api";
import { formatDuration, formatPkr } from "@/lib/format";
import { getBusClassInfo } from "@/lib/media";

export default function BookingDetails({ code }: { code: string }) {
  const searchParams = useSearchParams();
  const paymentReturn = searchParams.get("payment");
  const [booking, setBooking] = useState<BookingRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [startingCheckout, setStartingCheckout] = useState(false);
  const [copied, setCopied] = useState(false);

  async function startCheckout() {
    setStartingCheckout(true);
    setError("");
    try {
      if (booking?.demo_payment_available) {
        await api.demoPayment(code);
        const refreshed = await api.booking(code);
        setBooking(refreshed);
        setStartingCheckout(false);
        return;
      }
      const checkout = await api.startCheckout(code);
      window.location.assign(checkout.checkout_url);
    } catch (reason) {
      setError((reason as Error).message || "Could not start secure checkout.");
      setStartingCheckout(false);
    }
  }

  useEffect(() => {
    let active = true;
    api
      .booking(code)
      .then((data) => {
        if (active) setBooking(data);
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message || "We could not find this booking.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [code]);

  useEffect(() => {
    if (!booking || booking.status === "cancelled" || booking.payment_status !== "pending") return;
    const timer = window.setInterval(() => {
      api
        .booking(code)
        .then((data) => setBooking(data))
        .catch(() => undefined);
    }, 5000);
    return () => window.clearInterval(timer);
  }, [booking, code]);

  function copyCode() {
    if (!booking) return;
    navigator.clipboard?.writeText(booking.booking_code).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }).catch(() => undefined);
  }

  if (loading) {
    return (
      <main className="mx-auto w-full max-w-3xl flex-1 animate-pulse px-4 py-12">
        <div className="h-96 rounded-3xl bg-white" />
      </main>
    );
  }

  if (error && !booking) {
    return (
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-12">
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-800">
          <p className="font-bold">Booking not found</p>
          <p className="mt-1 text-sm">{error}</p>
        </div>
        <div className="mt-5 flex gap-4 text-sm font-semibold">
          <Link href="/booking" className="text-primary hover:underline">Try another code</Link>
          <Link href="/" className="text-muted hover:text-foreground">Return home</Link>
        </div>
      </main>
    );
  }

  if (!booking) return null;

  const isCancelled = booking.status === "cancelled";
  const busInfo = getBusClassInfo(booking.bus_type);
  const canPay =
    !isCancelled &&
    booking.payment_status !== "paid" &&
    booking.online_payment_available &&
    booking.payment_status !== "refund_pending" &&
    booking.payment_status !== "refunded";

  return (
    <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6">
      <nav aria-label="Breadcrumb" className="mb-5 flex items-center gap-2 text-sm text-muted">
        <Link href="/" className="hover:text-primary">Home</Link>
        <span>/</span>
        <Link href="/booking" className="hover:text-primary">Manage booking</Link>
        <span>/</span>
        <span className="font-medium text-foreground">{booking.booking_code}</span>
      </nav>

      <section className="overflow-hidden rounded-3xl border border-border bg-white shadow-sm">
        {/* Boarding pass header */}
        <div className={`px-6 py-8 text-center text-white sm:py-10 ${isCancelled ? "bg-slate-800" : "bg-primary"}`}>
          <span
            className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-white/15 text-2xl font-bold"
            aria-hidden="true"
          >
            {isCancelled ? "✕" : "✓"}
          </span>
          <p className="mt-3 text-sm font-medium text-white/85">
            {isCancelled ? "This booking has been cancelled" : "Your booking is confirmed"}
          </p>
          <div className="mt-2 flex items-center justify-center gap-2.5">
            <h1 className="font-mono text-3xl font-bold tracking-wider">{booking.booking_code}</h1>
            <button
              type="button"
              onClick={copyCode}
              className="rounded-lg bg-white/15 px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-white/25"
            >
              {copied ? "Copied" : "Copy"}
            </button>
          </div>
          <p className="mt-2 text-xs text-white/80">
            {isCancelled
              ? "Its seats have been released back to the trip inventory."
              : "Present this code and your CNIC at boarding."}
          </p>
        </div>

        <div className="space-y-6 p-6 sm:p-8">
          {error && (
            <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
              {error}
            </p>
          )}

          {paymentReturn === "cancelled" && booking.payment_status !== "paid" && !isCancelled && (
            <p role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
              Online checkout was cancelled before completion. You can retry payment below or pay at the terminal counter.
            </p>
          )}

          {paymentReturn === "return" && booking.payment_status === "pending" && !isCancelled && (
            <p role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
              We are verifying your payment confirmation with {booking.payment_checkout_provider === "stripe" ? "Stripe" : "Safepay"}. This page refreshes automatically.
            </p>
          )}

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl bg-background p-3.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Passenger</p>
              <p className="mt-1 font-semibold">{booking.passenger_name}</p>
            </div>
            <div className="rounded-xl bg-background p-3.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Seats</p>
              <p className="mt-1 font-semibold">{booking.seat_numbers.join(", ")}</p>
            </div>
            <div className="rounded-xl bg-background p-3.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Booking status</p>
              <p className={`mt-1 font-semibold capitalize ${isCancelled ? "text-red-700" : "text-primary"}`}>
                {booking.status}
              </p>
            </div>
          </div>

          {booking.passenger_email && !isCancelled && (
            <p className="text-sm text-muted">
              {booking.confirmation_email_status === "sent"
                ? "Confirmation email sent to"
                : booking.confirmation_email_status === "pending_configuration"
                  ? "Email delivery requires SMTP setup. Ticket email target:"
                  : "Confirmation email queued for"}{" "}
              <strong className="text-foreground">{booking.passenger_email}</strong>
            </p>
          )}

          {/* Journey summary with coach preview */}
          <div className="overflow-hidden rounded-2xl border border-border bg-background/60">
            <div className="grid sm:grid-cols-[160px_1fr]">
              <div className="relative h-36 w-full sm:h-full">
                <Image
                  src={busInfo.image}
                  alt={`${booking.bus_type} class coach`}
                  fill
                  className="object-cover"
                />
              </div>
              <div className="p-5">
                <p className="text-xl font-bold">
                  {booking.from_city} <span className="text-primary">→</span> {booking.to_city}
                </p>
                <p className="mt-1.5 text-sm text-muted">
                  {booking.departure_local} · {booking.bus_type} Class · {formatDuration(booking.duration_minutes)}
                </p>
                <div className="mt-4 space-y-1.5 text-sm">
                  <p>
                    <span className="font-semibold text-foreground">Boarding:</span>{" "}
                    <span className="text-muted">{booking.from_terminal}, {booking.from_terminal_address}</span>
                  </p>
                  <p>
                    <span className="font-semibold text-foreground">Drop-off:</span>{" "}
                    <span className="text-muted">{booking.to_terminal}</span>
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-border pt-5">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">Payment status</p>
              <p className="mt-1 font-semibold capitalize">{booking.payment_status.replaceAll("_", " ")}</p>
            </div>
            <div className="text-right">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted">Total fare</p>
              <strong className="text-2xl text-primary">{formatPkr(booking.total_price_pkr)}</strong>
            </div>
          </div>

          {!isCancelled && (
            <>
              {booking.demo_payment_available && booking.payment_status !== "paid" && (
                <p className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
                  <strong>Demo mode:</strong> the button below simulates payment. No money will be charged.
                </p>
              )}
              {booking.payment_checkout_provider === "stripe" && booking.payment_status !== "paid" && (
                <p className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
                  <strong>Stripe test mode:</strong> checkout shows {formatPkr(booking.total_price_pkr)}. This test payment will not charge real money.
                </p>
              )}
              {booking.payment_status === "paid" && booking.payment_provider === "demo" && (
                <p role="status" className="rounded-xl bg-amber-50 p-3.5 text-sm text-amber-900">
                  <strong>Demo payment recorded.</strong> No money was charged.
                </p>
              )}
              {booking.payment_status === "paid" && booking.payment_provider?.endsWith("_test") && (
                <p role="status" className="rounded-xl bg-amber-50 p-3.5 text-sm text-amber-900">
                  <strong>Test payment completed.</strong> Stripe Test Mode did not charge real money.
                </p>
              )}
              {booking.payment_status === "paid" && booking.payment_provider !== "demo" && !booking.payment_provider?.endsWith("_test") && (
                <p role="status" className="rounded-xl bg-emerald-50 p-3.5 text-sm text-emerald-800">
                  Payment received. Your seat booking is paid.
                </p>
              )}
              {booking.payment_status === "pending" && paymentReturn !== "cancelled" && paymentReturn !== "return" && (
                <p role="status" className="rounded-xl bg-amber-50 p-3.5 text-sm text-amber-900">
                  Checkout started. Waiting for {booking.payment_checkout_provider === "stripe" ? "Stripe" : "Safepay"} to confirm payment securely.
                </p>
              )}
              {booking.payment_status === "failed" && (
                <p role="status" className="rounded-xl bg-red-50 p-3.5 text-sm text-red-800">
                  The online payment did not complete. You can retry checkout or pay at the terminal.
                </p>
              )}
              {booking.payment_status === "refunded" && (
                <p role="status" className="rounded-xl bg-slate-100 p-3.5 text-sm text-slate-700">
                  This booking has been refunded.
                </p>
              )}
              {booking.payment_status === "pay_at_terminal" && (
                <p className="text-sm text-muted">
                  Pay at the terminal counter before boarding, or complete online payment below.
                </p>
              )}

              {canPay && (
                <button
                  type="button"
                  onClick={startCheckout}
                  disabled={startingCheckout}
                  className="block w-full rounded-xl bg-primary px-4 py-3.5 text-center font-semibold text-white shadow-sm transition hover:bg-primary-dark disabled:opacity-60"
                >
                  {startingCheckout
                    ? booking.demo_payment_available
                      ? "Recording demo payment…"
                      : `Connecting to ${booking.payment_checkout_provider === "stripe" ? "Stripe" : "Safepay"}…`
                    : booking.demo_payment_available
                      ? "Simulate demo payment (no charge)"
                      : booking.payment_checkout_provider === "stripe"
                        ? `Pay ${formatPkr(booking.total_price_pkr)} with Stripe`
                        : "Pay securely with Safepay"}
                </button>
              )}

              {booking.payment_status !== "paid" && !booking.online_payment_available && (
                <p className="rounded-xl bg-slate-50 p-3.5 text-sm text-slate-600">
                  Online checkout is not configured. This booking can be paid at the terminal counter.
                </p>
              )}
            </>
          )}

          {isCancelled && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700">
              This reservation was cancelled. Please check our <Link href="/info" className="font-semibold text-primary underline">refund policy</Link> or book a new departure.
            </div>
          )}

          <div className="flex flex-col gap-3 sm:flex-row">
            {booking.receipt_url && !isCancelled ? (
              <a
                href={booking.receipt_url}
                target="_blank"
                rel="noreferrer"
                className="flex-1 rounded-xl border border-primary/25 bg-primary/5 px-4 py-3 text-center text-sm font-semibold text-primary transition hover:bg-primary hover:text-white"
              >
                Download receipt (PDF)
              </a>
            ) : !isCancelled ? (
              <p className="flex-1 rounded-xl bg-amber-50 p-3 text-center text-xs text-amber-900">
                PDF receipt is not available yet.
              </p>
            ) : null}
            <Link
              href="/"
              className="flex-1 rounded-xl border border-border px-4 py-3 text-center text-sm font-semibold text-foreground transition hover:bg-background"
            >
              Book another trip
            </Link>
          </div>
        </div>
      </section>
    </main>
  );
}
