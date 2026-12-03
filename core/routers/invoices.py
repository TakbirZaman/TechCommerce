"""
Invoice API — generate and download PDF invoices.
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import get_db
from core.models.commerce import Order
from core.services.invoice_service import generate_invoice_pdf, get_invoice_path

router = APIRouter(prefix="/api/v1/invoices", tags=["invoices"])

@router.post("/{order_number}/generate")
def generate_invoice(order_number: str, db: Session = Depends(get_db)):
    order = db.execute(select(Order).where(Order.order_number == order_number)).unique().scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    url = generate_invoice_pdf(order_number, db)
    return {"order_number": order_number, "url": url}

@router.get("/{order_number}")
def download_invoice(order_number: str, db: Session = Depends(get_db)):
    order = db.execute(select(Order).where(Order.order_number == order_number)).unique().scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    path = get_invoice_path(order_number)
    if not path.exists():
        # generate on-demand
        generate_invoice_pdf(order_number, db)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Invoice not found")
    return FileResponse(str(path), media_type="application/pdf", filename=f"invoice-{order_number}.pdf")
