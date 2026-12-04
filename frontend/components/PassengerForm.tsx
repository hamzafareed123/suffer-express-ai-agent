"use client";

import { FormEvent, useState } from "react";

type Props = {
  onSubmit: (name: string, phone: string, email: string) => void;
  loading?: boolean;
};

export default function PassengerForm({ onSubmit, loading }: Props) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");

  function handle(e: FormEvent) {
    e.preventDefault();
    onSubmit(name.trim(), phone.trim(), email.trim());
  }

  return (
    <form onSubmit={handle} className="space-y-3.5">
      <label className="block text-sm">
        <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-muted">
          Passenger full name
        </span>
        <input
          required
          minLength={2}
          maxLength={60}
          autoComplete="name"
          className="w-full rounded-xl border border-border bg-background/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Hamza Fareed"
        />
      </label>
      <label className="block text-sm">
        <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-muted">
          Email for e-ticket
        </span>
        <input
          required
          type="email"
          autoComplete="email"
          maxLength={254}
          className="w-full rounded-xl border border-border bg-background/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />
      </label>
      <label className="block text-sm">
        <span className="mb-1 block text-xs font-semibold uppercase tracking-wider text-muted">
          Mobile number (03XXXXXXXXX)
        </span>
        <input
          required
          type="tel"
          autoComplete="tel"
          className="w-full rounded-xl border border-border bg-background/50 px-3.5 py-2.5 text-sm outline-none transition focus:border-primary focus:bg-white focus:ring-4 focus:ring-primary/10"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="03001234567"
        />
      </label>
      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-xl bg-primary py-3 font-semibold text-white shadow-sm transition hover:bg-primary-dark disabled:opacity-60"
      >
        {loading ? "Confirming booking…" : "Confirm & generate ticket"}
      </button>
    </form>
  );
}
