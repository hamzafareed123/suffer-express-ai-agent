"""PDF receipt generation with reportlab."""

from __future__ import annotations

import io
from datetime import datetime
from zoneinfo import ZoneInfo

from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.config import settings

TZ = ZoneInfo(settings.TIMEZONE)


def generate_receipt_pdf(booking: dict) -> bytes:
    """
    Generate a one-page A5 PDF ticket receipt.

    Avoid unicode arrows/emoji — built-in PDF fonts cannot render them.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A5)
    width, height = A5
    y = height - 18 * mm

    def line(text: str, size: int = 10, bold: bool = False, gap: float = 6 * mm):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        c.drawString(14 * mm, y, text)
        y -= gap

    line("Safar Express Bus Ticket Receipt", size=14, bold=True, gap=8 * mm)
    line(f"Company: {booking.get('company_name', settings.COMPANY_NAME)}", size=10)
    line(f"Booking code: {booking['booking_code']}", size=16, bold=True, gap=8 * mm)

    # Optional QR code of the booking code
    try:
        import qrcode
        from reportlab.lib.utils import ImageReader

        qr = qrcode.QRCode(box_size=2, border=1)
        qr.add_data(booking["booking_code"])
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        qr_buf = io.BytesIO()
        img.save(qr_buf, format="PNG")
        qr_buf.seek(0)
        c.drawImage(ImageReader(qr_buf), width - 42 * mm, height - 48 * mm, 28 * mm, 28 * mm)
    except Exception:
        pass

    line(f"Passenger: {booking['passenger_name']}")
    line(f"Phone: {booking['passenger_phone']}")
    line(f"Route: {booking['from_city']} to {booking['to_city']}", bold=True)
    line(f"Bus type: {booking['bus_type']}")
    line(f"Departure: {booking['departure_local']}")
    line(f"Terminal: {booking['from_terminal']}")
    if booking.get("from_terminal_address"):
        line(f"Address: {booking['from_terminal_address']}", size=9)
    seats = ", ".join(str(n) for n in booking["seat_numbers"])
    line(f"Seats: {seats}")
    line(f"Price per seat: PKR {booking['price_per_seat_pkr']:,}")
    line(f"Total: PKR {booking['total_price_pkr']:,}", size=12, bold=True, gap=8 * mm)
    line(f"Status: {booking['status']}")
    issued = datetime.now(TZ).strftime("%Y-%m-%d %H:%M %Z")
    line(f"Issued at: {issued}", size=9)
    y -= 4 * mm
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(14 * mm, y, "Demo receipt - not a valid travel document")

    c.showPage()
    c.save()
    return buffer.getvalue()
