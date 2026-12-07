"""QR codes for certificate verification links (encoder: reportlab, already a dependency)."""

import base64
import io

from PIL import Image, ImageDraw
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel


def generate_qr_image(text: str, box_size: int = 8, border: int = 4) -> Image.Image:
    """Renders a standard QR code matrix into a crisp PIL Image."""
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(text)
    qr.make()
    size = qr.getModuleCount()
    total_size = (size + border * 2) * box_size

    img = Image.new('RGB', (total_size, total_size), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    for r in range(size):
        for c in range(size):
            if qr.isDark(r, c):
                x0 = (c + border) * box_size
                y0 = (r + border) * box_size
                x1 = x0 + box_size
                y1 = y0 + box_size
                draw.rectangle([x0, y0, x1, y1], fill=(6, 78, 59))  # Deep Emerald Green

    return img


def generate_qr_base64_data_uri(text: str) -> str:
    """Returns a data URI string (data:image/png;base64,...) for embedding in HTML/templates."""
    img = generate_qr_image(text, box_size=6, border=3)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    encoded = base64.b64encode(buf.getvalue()).decode('utf-8')
    return f"data:image/png;base64,{encoded}"
