from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import os

def generate_invoice_pdf(invoice_id):
    os.makedirs("invoices", exist_ok=True)

    file_path = f"invoices/{invoice_id}.pdf"

    c = canvas.Canvas(file_path, pagesize=letter)

    c.drawString(100, 750, f"Invoice ID: {invoice_id}")
    c.drawString(100, 700, "Items:")

    c.drawString(100, 670, "Printers: 40")
    c.drawString(100, 650, "Keyboards: 120")
    c.drawString(100, 630, "Mouse: 250")

    c.save()

    return file_path

