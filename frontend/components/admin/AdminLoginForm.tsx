"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function AdminLoginForm() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await api.adminLogin(username, password);
      router.replace("/admin");
    } catch (reason) {
      setError((reason as Error).message || "Sign in failed. Check your credentials and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f2f5f7] px-4 py-10">
      <section className="w-full max-w-md rounded-2xl bg-white p-7 shadow-xl shadow-slate-900/5 ring-1 ring-slate-200 sm:p-9">
        <Link href="/" className="text-lg font-bold tracking-tight text-primary">Safar<span className="text-slate-900">AI</span><span className="ml-2 text-xs font-medium uppercase tracking-widest text-slate-400">Operations</span></Link>
        <div className="mt-8">
          <h1 className="text-2xl font-bold text-slate-950">Admin sign in</h1>
          <p className="mt-2 text-sm leading-6 text-slate-500">Sign in to manage trips, bookings, and daily operations.</p>
        </div>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <label className="block text-sm font-medium text-slate-700">Username
            <input autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-3 outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10" />
          </label>
          <label className="block text-sm font-medium text-slate-700">Password
            <input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-300 px-3.5 py-3 outline-none transition focus:border-primary focus:ring-4 focus:ring-primary/10" />
          </label>
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700">{error}</p>}
          <button type="submit" disabled={loading} className="w-full rounded-lg bg-slate-950 px-4 py-3 font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60">{loading ? "Signing in…" : "Sign in to dashboard"}</button>
        </form>
        <p className="mt-6 border-t border-slate-100 pt-5 text-xs leading-5 text-slate-400">Authorized staff only. Admin credentials are configured on the server.</p>
      </section>
    </main>
  );
}
