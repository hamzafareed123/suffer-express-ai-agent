"""Call service functions by hand (no LLM). Usage: python -m scripts.tool_cli"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from app.config import settings
from app.db import close_pool, open_pool
from app.services import booking, catalog, company


def pp(data):
    print(json.dumps(data, indent=2, default=str))


def main():
    open_pool()
    print("Safar Express tool CLI. Commands: cities, destinations, trips, seats, hold, confirm, booking, company, quit")
    session = "cli-session-1"
    tz = ZoneInfo(settings.TIMEZONE)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    while True:
        try:
            line = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line or line in {"quit", "exit", "q"}:
            break
        parts = line.split()
        cmd = parts[0].lower()
        try:
            if cmd == "cities":
                pp(catalog.list_cities())
            elif cmd == "destinations":
                city = parts[1] if len(parts) > 1 else "Lahore"
                pp(catalog.list_destinations(city))
            elif cmd == "trips":
                frm = parts[1] if len(parts) > 1 else "Islamabad"
                to = parts[2] if len(parts) > 2 else "Lahore"
                d = parts[3] if len(parts) > 3 else tomorrow
                pp(catalog.list_trips(frm, to, d)[:5])
            elif cmd == "seats":
                tid = int(parts[1])
                pp(catalog.get_seats(tid))
            elif cmd == "hold":
                tid = int(parts[1])
                seats = [int(x) for x in parts[2].split(",")]
                pp(booking.hold_seats(tid, seats, session))
            elif cmd == "confirm":
                tid = int(parts[1])
                seats = [int(x) for x in parts[2].split(",")]
                name = parts[3] if len(parts) > 3 else "Hamza Fareed"
                phone = parts[4] if len(parts) > 4 else "03001234567"
                pp(booking.confirm_booking(tid, seats, session, name, phone))
            elif cmd == "booking":
                pp(booking.get_booking(parts[1]))
            elif cmd == "company":
                topic = parts[1] if len(parts) > 1 else None
                pp(company.get_company_info(topic))
            else:
                print("Unknown command")
        except Exception as e:
            print(f"ERROR: {e}")

    close_pool()


if __name__ == "__main__":
    main()
