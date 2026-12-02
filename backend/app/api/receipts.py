"""Public receipt download endpoint."""

from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException, Response

from app.services.booking import get_booking
from app.services.receipts import generate_receipt_pdf

router = APIRouter(tags=["receipts"])


@router.get("/receipts/{receipt_name}")
def download_receipt(receipt_name: str):
    match = re.fullmatch(r"(SAF-[A-Z0-9]{6})\.pdf", receipt_name, re.IGNORECASE)
    if not match:
        raise HTTPException(status_code=404, detail="Receipt not found")

    booking_code = match.group(1).upper()
    booking = get_booking(booking_code)
    if booking["receipt_path"] != f"{booking_code}.pdf":
        raise HTTPException(status_code=404, detail="Receipt not found")

    return Response(
        content=generate_receipt_pdf(booking),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{booking_code}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )
