import Image from "next/image";
import Link from "next/link";
import type { Trip } from "@/lib/api";
import { formatDuration, formatPkr } from "@/lib/format";
import { getBusClassInfo } from "@/lib/media";

export default function TripCard({ trip }: { trip: Trip }) {
  const busInfo = getBusClassInfo(trip.bus_type);
  const lowSeats = trip.available_seats > 0 && trip.available_seats <= 6;
  const soldOut = trip.available_seats <= 0;

  return (
    <article className="group overflow-hidden rounded-2xl border border-border bg-surface shadow-xs transition hover:border-primary/35 hover:shadow-md">
      <div className="grid sm:grid-cols-[150px_1fr_auto]">
        <div className="relative h-32 overflow-hidden sm:h-full">
          <Image
            src={busInfo.image}
            alt={`${trip.bus_type} coach`}
            fill
            className="object-cover transition duration-500 group-hover:scale-105"
          />
          <span className={`absolute left-2.5 top-2.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold shadow-xs ${busInfo.badgeClass}`}>
            {trip.bus_type}
          </span>
        </div>

        <div className="flex flex-col justify-between p-4 sm:p-5">
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <div>
                <p className="text-xl font-bold tracking-tight text-foreground">{trip.departure_local}</p>
                <p className="text-xs text-muted">{trip.from_terminal}</p>
              </div>
              <div className="flex items-center gap-2 px-1 text-xs font-medium text-muted">
                <span className="h-px w-6 bg-border" />
                <span className="rounded-full bg-background px-2 py-0.5 ring-1 ring-border">
                  {formatDuration(trip.duration_minutes)}
                </span>
                <span className="h-px w-6 bg-border" />
              </div>
              <div>
                <p className="text-base font-semibold text-foreground">{trip.arrival_local}</p>
                <p className="text-xs text-muted">{trip.to_terminal}</p>
              </div>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {busInfo.amenities.slice(0, 3).map((amenity) => (
              <span
                key={amenity}
                className="rounded-md bg-background px-2 py-0.5 text-[11px] font-medium text-muted"
              >
                {amenity}
              </span>
            ))}
          </div>
        </div>

        <div className="flex flex-row items-center justify-between gap-4 border-t border-border bg-background/40 px-4 py-3.5 sm:flex-col sm:items-end sm:justify-center sm:border-l sm:border-t-0 sm:px-6">
          <div className="sm:text-right">
            <p className="text-xl font-bold text-primary">{formatPkr(trip.price_pkr)}</p>
            <p className={`mt-0.5 text-xs font-semibold ${soldOut ? "text-red-600" : lowSeats ? "text-amber-700" : "text-muted"}`}>
              {soldOut ? "Sold out" : lowSeats ? `Only ${trip.available_seats} left!` : `${trip.available_seats} seats left`}
            </p>
          </div>
          {soldOut ? (
            <span className="rounded-xl bg-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-500">
              Full
            </span>
          ) : (
            <Link
              href={`/trips/${trip.trip_id}`}
              className="inline-flex items-center justify-center rounded-xl bg-primary px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-primary-dark"
            >
              Select seats
            </Link>
          )}
        </div>
      </div>
    </article>
  );
}
