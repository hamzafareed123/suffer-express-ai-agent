"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import Countdown from "@/components/Countdown";
import PassengerForm from "@/components/PassengerForm";
import SeatMap from "@/components/SeatMap";
import { api, type Seat, type Trip } from "@/lib/api";
import { formatDuration, formatPkr } from "@/lib/format";
import { getBusClassInfo } from "@/lib/media";
import { getSessionId } from "@/lib/session";

export default function TripBooking({ tripId }: { tripId: number }) {
  const router = useRouter();
  const validTripId = Number.isInteger(tripId) && tripId > 0;
  const [trip, setTrip] = useState<Trip | null>(null);
  const [seats, setSeats] = useState<Seat[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [heldUntil, setHeldUntil] = useState<string | null>(null);
  const [holdMinutes, setHoldMinutes] = useState(5);
  const [loading, setLoading] = useState(validTripId);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState(validTripId ? "" : "Invalid trip ID.");

  const activeHoldRef = useRef<{ tripId: number; seats: number[] } | null>(null);

  const refreshSeats = useCallback(async () => {
    const result = await api.seats(tripId);
    setSeats(result.seats);
    return result.seats;
  }, [tripId]);

  useEffect(() => {
    if (!validTripId) return;
    let active = true;
    Promise.all([api.trip(tripId), api.seats(tripId)])
      .then(([tripResult, seatResult]) => {
        if (!active) return;
        setTrip(tripResult);
        setSeats(seatResult.seats);
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message || "Could not load this trip.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [tripId, validTripId]);

  useEffect(() => {
    if (!validTripId || heldUntil) return;
    const timer = window.setInterval(() => {
      refreshSeats()
        .then((fresh) => {
          setSelected((current) => {
            const unavailable = current.filter(
              (n) => fresh.find((s) => s.seat_number === n)?.status !== "available",
            );
            if (!unavailable.length) return current;
            setNotice(
              `Seat${unavailable.length > 1 ? "s" : ""} ${unavailable.join(", ")} became unavailable and ${unavailable.length > 1 ? "were" : "was"} removed from your selection.`,
            );
            return current.filter((n) => !unavailable.includes(n));
          });
        })
        .catch(() => undefined);
    }, 10_000);
    return () => window.clearInterval(timer);
  }, [heldUntil, refreshSeats, validTripId]);

  useEffect(() => {
    return () => {
      const hold = activeHoldRef.current;
      if (hold && hold.seats.length) {
        api.release(hold.tripId, hold.seats, getSessionId()).catch(() => undefined);
      }
    };
  }, []);

  async function holdSeats() {
    if (!selected.length) return;
    setSubmitting(true);
    setNotice("");
    setError("");
    try {
      const seatsToHold = [...selected];
      const held = await api.hold(tripId, seatsToHold, getSessionId());
      activeHoldRef.current = { tripId, seats: seatsToHold };
      setHeldUntil(held.held_until);
      setHoldMinutes(held.hold_minutes);
      await refreshSeats().catch(() => undefined);
    } catch (reason) {
      const failure = reason as Error & { status?: number };
      if (failure.status === 409) {
        await refreshSeats().catch(() => undefined);
        setSelected([]);
        setNotice("One or more seats were just taken. Choose from the refreshed seat map.");
      } else {
        setError(failure.message || "We could not hold those seats. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function confirmBooking(name: string, phone: string, email: string) {
    if (!heldUntil || !selected.length) return;
    setSubmitting(true);
    setError("");
    try {
      const booking = await api.confirm({
        trip_id: tripId,
        seat_numbers: selected,
        session_id: getSessionId(),
        passenger_name: name,
        passenger_phone: phone,
        passenger_email: email,
      });
      activeHoldRef.current = null;
      setHeldUntil(null);
      router.push(`/booking/${encodeURIComponent(booking.booking_code)}`);
    } catch (reason) {
      const failure = reason as Error & { status?: number };
      setError(failure.message || "We could not confirm this booking.");
      if (failure.status === 410 || failure.status === 409) {
        activeHoldRef.current = null;
        setHeldUntil(null);
        setSelected([]);
        await refreshSeats().catch(() => undefined);
      }
    } finally {
      setSubmitting(false);
    }
  }

  const releaseHold = useCallback(async (expired = false) => {
    const hold = activeHoldRef.current;
    activeHoldRef.current = null;
    if (hold && hold.seats.length) {
      await api.release(hold.tripId, hold.seats, getSessionId()).catch(() => undefined);
    }
    setHeldUntil(null);
    setSelected([]);
    if (expired) {
      setNotice("Your temporary seat hold expired. Please select your seats again.");
    }
    await refreshSeats().catch(() => undefined);
  }, [refreshSeats]);

  if (loading) {
    return (
      <main className="mx-auto w-full max-w-6xl flex-1 animate-pulse px-4 py-10 sm:px-6 lg:px-8">
        <div className="h-10 w-56 rounded-lg bg-white" />
        <div className="mt-5 h-36 rounded-2xl bg-white" />
        <div className="mt-6 grid gap-8 lg:grid-cols-[1fr_360px]">
          <div className="h-[520px] rounded-2xl bg-white" />
          <div className="h-80 rounded-2xl bg-white" />
        </div>
      </main>
    );
  }

  if (error && !trip) {
    return (
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-12">
        <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-800">
          <p className="font-semibold">Unable to load trip</p>
          <p className="mt-1 text-sm">{error}</p>
        </div>
        <Link href="/" className="mt-5 inline-flex items-center gap-2 text-sm font-semibold text-primary hover:underline">
          ← Back to search
        </Link>
      </main>
    );
  }

  if (!trip) return null;

  const tripDate = trip.departure_time ? trip.departure_time.slice(0, 10) : "";
  const searchHref = tripDate
    ? `/search?from=${encodeURIComponent(trip.from_city)}&to=${encodeURIComponent(trip.to_city)}&date=${encodeURIComponent(tripDate)}`
    : `/search?from=${encodeURIComponent(trip.from_city)}&to=${encodeURIComponent(trip.to_city)}`;
  const busInfo = getBusClassInfo(trip.bus_type);
  const availableCount = seats.filter((s) => s.status === "available").length;

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
      <nav aria-label="Breadcrumb" className="mb-5 flex flex-wrap items-center gap-2 text-sm text-muted">
        <Link href="/" className="hover:text-primary">Home</Link>
        <span>/</span>
        <Link href={searchHref} className="hover:text-primary">{trip.from_city} to {trip.to_city}</Link>
        <span>/</span>
        <span className="font-medium text-foreground">Seat selection</span>
      </nav>

      {/* Multi-step checkout progress */}
      <div className="mb-6 grid grid-cols-3 gap-2 rounded-2xl border border-border bg-white p-3 text-xs sm:text-sm">
        <div className={`flex items-center gap-2 rounded-xl px-3 py-2 ${!heldUntil ? "bg-primary/10 font-semibold text-primary" : "text-primary"}`}>
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary text-[11px] font-bold text-white">
            {heldUntil ? "✓" : "1"}
          </span>
          <span className="truncate">Select seats</span>
        </div>
        <div className={`flex items-center gap-2 rounded-xl px-3 py-2 ${heldUntil ? "bg-primary/10 font-semibold text-primary" : "text-muted"}`}>
          <span className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${heldUntil ? "bg-primary text-white" : "bg-slate-100 text-slate-500"}`}>
            2
          </span>
          <span className="truncate">Passenger details</span>
        </div>
        <div className="flex items-center gap-2 rounded-xl px-3 py-2 text-muted">
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-100 text-[11px] font-bold text-slate-500">
            3
          </span>
          <span className="truncate">Ticket &amp; payment</span>
        </div>
      </div>

      {/* Rich trip summary card with coach photo */}
      <section className="overflow-hidden rounded-2xl border border-border bg-white shadow-xs">
        <div className="grid md:grid-cols-[240px_1fr]">
          <div className="relative h-44 md:h-auto">
            <Image
              src={busInfo.image}
              alt={`${trip.bus_type} class coach`}
              fill
              className="object-cover"
            />
            <span className={`absolute left-3 top-3 rounded-full px-2.5 py-1 text-xs font-semibold shadow-xs ${busInfo.badgeClass}`}>
              {trip.bus_type} Class
            </span>
          </div>
          <div className="p-5 sm:p-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
                  {trip.from_city} <span className="text-primary">→</span> {trip.to_city}
                </h1>
                <p className="mt-1 text-sm text-muted">
                  Departs <strong className="text-foreground">{trip.departure_local}</strong> · Arrives {trip.arrival_local} ({formatDuration(trip.duration_minutes)})
                </p>
              </div>
              <div className="text-left sm:text-right">
                <p className="text-xs uppercase tracking-wider text-muted">Fare per seat</p>
                <p className="text-2xl font-bold text-primary">{formatPkr(trip.price_pkr)}</p>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-1.5">
              {busInfo.amenities.map((item) => (
                <span key={item} className="rounded-full bg-background px-2.5 py-1 text-xs font-medium text-muted ring-1 ring-border">
                  {item}
                </span>
              ))}
            </div>

            <div className="mt-5 grid gap-4 border-t border-border pt-4 sm:grid-cols-2">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Boarding terminal</p>
                <p className="mt-0.5 text-sm font-semibold">{trip.from_terminal}</p>
              </div>
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-muted">Drop-off terminal</p>
                <p className="mt-0.5 text-sm font-semibold">{trip.to_terminal}</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {notice && (
        <p role="status" className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-800">
          {error}
        </p>
      )}

      <div className="mt-7 grid gap-8 lg:grid-cols-[1fr_370px]">
        <section className="rounded-2xl border border-border bg-white p-5 shadow-xs sm:p-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold">Select up to 4 seats</h2>
              <p className="text-xs text-muted">Click any available seat to add it to your booking.</p>
            </div>
            <span className="rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold text-primary">
              {availableCount} available
            </span>
          </div>
          <SeatMap
            seats={seats}
            selected={selected}
            onChange={setSelected}
            disabled={Boolean(heldUntil)}
            onLimit={() => setNotice("You can select up to 4 seats per booking.")}
          />
        </section>

        <aside className="h-fit rounded-2xl border border-border bg-white p-5 shadow-xs sm:sticky sm:top-24 sm:p-6">
          <h2 className="text-lg font-bold">Booking summary</h2>
          <div className="mt-4 rounded-xl bg-background p-3.5">
            <p className="text-xs font-medium uppercase tracking-wider text-muted">Selected seats</p>
            <p className="mt-1 text-base font-bold text-foreground">
              {selected.length ? selected.map((s) => `Seat ${s}`).join(", ") : "No seats selected yet"}
            </p>
          </div>

          <div className="mt-4 space-y-2 border-t border-border pt-4 text-sm">
            <div className="flex justify-between text-muted">
              <span>{formatPkr(trip.price_pkr)} × {selected.length} seat{selected.length === 1 ? "" : "s"}</span>
              <span>{formatPkr(trip.price_pkr * selected.length)}</span>
            </div>
            <div className="flex justify-between text-base font-bold">
              <span>Total fare</span>
              <span className="text-primary">{formatPkr(trip.price_pkr * selected.length)}</span>
            </div>
          </div>

          {heldUntil ? (
            <div className="mt-5 space-y-4 border-t border-border pt-4">
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs leading-5 text-amber-950">
                Seats held for {holdMinutes} minutes. <Countdown untilIso={heldUntil} onExpire={() => void releaseHold(true)} />
              </div>
              <PassengerForm onSubmit={confirmBooking} loading={submitting} />
              <button
                type="button"
                disabled={submitting}
                onClick={() => void releaseHold(false)}
                className="w-full rounded-lg py-2 text-xs font-semibold text-muted underline hover:text-foreground disabled:opacity-50"
              >
                Change seats (release hold)
              </button>
            </div>
          ) : (
            <button
              type="button"
              disabled={!selected.length || submitting}
              onClick={holdSeats}
              className="mt-5 w-full rounded-xl bg-primary px-4 py-3.5 font-semibold text-white shadow-sm transition hover:bg-primary-dark disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Holding seats…" : "Hold seats & continue"}
            </button>
          )}
        </aside>
      </div>
    </main>
  );
}
