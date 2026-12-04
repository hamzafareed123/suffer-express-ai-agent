"use client";

import type { Seat } from "@/lib/api";

const MAX = 4;

type Props = {
  seats: Seat[];
  selected: number[];
  onChange: (seats: number[]) => void;
  onLimit?: () => void;
  disabled?: boolean;
};

export default function SeatMap({
  seats,
  selected,
  onChange,
  onLimit,
  disabled = false,
}: Props) {
  const byNumber = new Map(seats.map((s) => [s.seat_number, s.status]));

  function toggle(n: number) {
    if (disabled) return;
    const status = byNumber.get(n);
    if (status !== "available" && !selected.includes(n)) return;
    if (selected.includes(n)) {
      onChange(selected.filter((x) => x !== n));
      return;
    }
    if (selected.length >= MAX) {
      onLimit?.();
      return;
    }
    onChange([...selected, n].sort((a, b) => a - b));
  }

  function seatClass(n: number) {
    const status = byNumber.get(n) || "available";
    const isSelected = selected.includes(n);
    if (isSelected) {
      return disabled
        ? "bg-primary/85 text-white border-primary cursor-not-allowed shadow-sm"
        : "bg-primary text-white border-primary shadow-sm ring-2 ring-primary/20";
    }
    if (status === "booked") {
      return "bg-slate-100 text-slate-400 border-slate-200 cursor-not-allowed";
    }
    if (status === "held") {
      return "bg-amber-50 text-held border-amber-300 cursor-not-allowed";
    }
    if (disabled) {
      return "bg-slate-50 text-slate-400 border-slate-200 cursor-not-allowed";
    }
    return "bg-white text-primary border-primary/35 hover:border-primary hover:bg-primary/5 cursor-pointer";
  }

  const maxSeatNumber = seats.reduce((acc, s) => Math.max(acc, s.seat_number), 0);
  const rowCount = Math.max(10, Math.ceil(maxSeatNumber / 4));
  const rows = Array.from({ length: rowCount }, (_, i) => {
    const base = i * 4;
    return [base + 1, base + 2, base + 3, base + 4].filter(
      (n) => maxSeatNumber === 0 || n <= maxSeatNumber,
    );
  });

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-3 text-xs text-muted">
          <Legend className="border-primary/40 bg-white" label="Available" />
          <Legend className="border-primary bg-primary text-white" label="Selected" />
          <Legend className="border-amber-300 bg-amber-50 text-held" label="Held" />
          <Legend className="border-slate-200 bg-slate-100 text-slate-400" label="Booked" />
        </div>
        {disabled && (
          <span className="rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
            Seats locked during hold
          </span>
        )}
      </div>

      <div className="mx-auto max-w-[340px] rounded-[2.25rem] border-2 border-slate-200 bg-surface px-4 pb-5 pt-4 shadow-sm">
        <div className="mb-4 flex items-center justify-between border-b border-slate-100 px-2 pb-3">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-primary">
            Door / Entry
          </span>
          <span className="flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-[10px] font-semibold text-slate-700">
            <BusIcon /> Captain
          </span>
        </div>

        <div className="mb-2 grid grid-cols-[1fr_1fr_20px_1fr_1fr] text-center text-[10px] font-medium uppercase tracking-wider text-slate-400">
          <span>Win</span>
          <span>Aisle</span>
          <span />
          <span>Aisle</span>
          <span>Win</span>
        </div>

        <div className="space-y-2.5">
          {rows.map((row, idx) => (
            <div key={idx} className="grid grid-cols-[1fr_1fr_20px_1fr_1fr] items-center gap-1.5">
              {[row[0], row[1]].map((n) =>
                n ? (
                  <SeatButton
                    key={n}
                    seatNumber={n}
                    status={byNumber.get(n) || "available"}
                    isSelected={selected.includes(n)}
                    disabled={disabled || (!selected.includes(n) && byNumber.get(n) !== "available")}
                    className={seatClass(n)}
                    onClick={() => toggle(n)}
                  />
                ) : (
                  <span key={`empty-l-${idx}`} />
                ),
              )}
              <span className="text-center text-[10px] font-medium tabular-nums text-slate-300">
                {idx + 1}
              </span>
              {[row[2], row[3]].map((n) =>
                n ? (
                  <SeatButton
                    key={n}
                    seatNumber={n}
                    status={byNumber.get(n) || "available"}
                    isSelected={selected.includes(n)}
                    disabled={disabled || (!selected.includes(n) && byNumber.get(n) !== "available")}
                    className={seatClass(n)}
                    onClick={() => toggle(n)}
                  />
                ) : (
                  <span key={`empty-r-${idx}`} />
                ),
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function SeatButton({
  seatNumber,
  status,
  isSelected,
  disabled,
  className,
  onClick,
}: {
  seatNumber: number;
  status: string;
  isSelected: boolean;
  disabled: boolean;
  className: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={`Seat ${seatNumber}, ${isSelected ? "selected" : status}`}
      aria-pressed={isSelected}
      className={`flex h-12 flex-col items-center justify-center gap-0.5 rounded-xl border text-[10px] font-bold transition ${className}`}
    >
      <SeatIcon />
      <span>{seatNumber}</span>
    </button>
  );
}

function SeatIcon() {
  return (
    <svg viewBox="0 0 28 26" className="h-5 w-5" fill="none" aria-hidden="true">
      <path
        d="M7 6.5A3.5 3.5 0 0 1 10.5 3h7A3.5 3.5 0 0 1 21 6.5v4H7v-4Z"
        fill="currentColor"
        fillOpacity=".18"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="M6.5 11h15l2.2 8.1a2 2 0 0 1-1.9 2.5H6.2a2 2 0 0 1-1.9-2.5L6.5 11Z"
        fill="currentColor"
        fillOpacity=".12"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path d="M8 21.7v1.5m12-1.5v1.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

function BusIcon() {
  return (
    <svg viewBox="0 0 20 20" className="h-3.5 w-3.5" fill="none" aria-hidden="true">
      <path
        d="M4 14V6.5C4 4.6 5.4 4 10 4s6 .6 6 2.5V14M4 9h12M6 15v1m8-1v1M4 14h12"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="6.5" cy="12" r=".8" fill="currentColor" />
      <circle cx="13.5" cy="12" r=".8" fill="currentColor" />
    </svg>
  );
}

function Legend({ className, label }: { className: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`inline-block h-3.5 w-3.5 rounded border ${className}`} />
      {label}
    </span>
  );
}
