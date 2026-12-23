"""Create the synthetic receipt used by Task 4 (no personal data)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LINES = ["SAMPLE CAFE", "Date: 2026-01-15", "Currency: USD", "",
         "Coffee          3.50", "Bagel           2.25", "",
         "TOTAL           5.75"]

image = Image.new("RGB", (520, 420), "white")
draw = ImageDraw.Draw(image)
font = ImageFont.load_default(size=28)
for row, line in enumerate(LINES):
    draw.text((50, 40 + row * 44), line, fill="black", font=font)
image.save(Path(__file__).resolve().parent.parent / "assets" / "sample_receipt.png")
