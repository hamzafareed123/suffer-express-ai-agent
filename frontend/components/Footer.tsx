"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export default function Footer() {
  const pathname = usePathname();
  if (pathname.startsWith("/admin")) return null;

  return (
    <footer className="mt-16 border-t border-border bg-surface">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-lg font-bold tracking-tight text-foreground">
              Safar<span className="text-primary">Express</span>
            </p>
            <p className="mt-2 text-xs leading-5 text-muted">
              Intercity bus travel across 16 Pakistani cities with live seat selection, instant PDF e-tickets, and bilingual AI booking help.
            </p>
          </div>

          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-foreground">Popular routes</p>
            <ul className="mt-3 space-y-2 text-xs text-muted">
              <li>
                <Link href="/search?from=Islamabad&to=Lahore" className="hover:text-primary">
                  Islamabad → Lahore
                </Link>
              </li>
              <li>
                <Link href="/search?from=Lahore&to=Karachi" className="hover:text-primary">
                  Lahore → Karachi
                </Link>
              </li>
              <li>
                <Link href="/search?from=Islamabad&to=Peshawar" className="hover:text-primary">
                  Islamabad → Peshawar
                </Link>
              </li>
              <li>
                <Link href="/search?from=Lahore&to=Multan" className="hover:text-primary">
                  Lahore → Multan
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-foreground">Passengers</p>
            <ul className="mt-3 space-y-2 text-xs text-muted">
              <li>
                <Link href="/" className="hover:text-primary">Search schedules</Link>
              </li>
              <li>
                <Link href="/booking" className="hover:text-primary">Find my booking</Link>
              </li>
              <li>
                <Link href="/info" className="hover:text-primary">Terminals &amp; policies</Link>
              </li>
              <li>
                <Link href="/privacy" className="hover:text-primary">Privacy policy</Link>
              </li>
            </ul>
          </div>

          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-foreground">Coach classes</p>
            <ul className="mt-3 space-y-2 text-xs text-muted">
              <li>Executive · Leather, Wi-Fi &amp; USB</li>
              <li>Business · 2+2 Ergonomic &amp; AC</li>
              <li>Standard · Reliable Intercity AC</li>
            </ul>
          </div>
        </div>

        <div className="mt-8 flex flex-col items-center justify-between gap-3 border-t border-border pt-6 text-xs text-muted sm:flex-row">
          <p>Safar Express — Demo travel information, terminals, and prices are placeholders.</p>
          <p>All departure times shown in Pakistan Standard Time (PKT).</p>
        </div>
      </div>
    </footer>
  );
}
