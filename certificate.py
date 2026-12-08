from io import BytesIO
from PIL import Image, ImageDraw, ImageFont

def make_certificate(name: str, score: int, total: int, gift: str) -> bytes:
    width, height = 1200, 800
    image = Image.new("RGB", (width, height), "#10243a")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((28, 28, width-28, height-28), radius=36, outline="#e6c46a", width=8)
    draw.rounded_rectangle((52, 52, width-52, height-52), radius=28, outline="#ffffff", width=2)
    def font(size):
        for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                     "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"):
            try: return ImageFont.truetype(path, size)
            except OSError: pass
        return ImageFont.load_default()
    title_font, body_font, small_font = font(58), font(36), font(25)
    draw.text((width//2, 145), "QORBOBO SOVG‘ASI", fill="#f4d77b", font=title_font, anchor="mm")
    draw.text((width//2, 255), "NATIJA SERTIFIKATI", fill="white", font=body_font, anchor="mm")
    draw.line((190, 315, 1010, 315), fill="#e6c46a", width=3)
    draw.text((width//2, 390), name[:32], fill="#ffffff", font=body_font, anchor="mm")
    draw.text((width//2, 475), f"Natija: {score}/{total}", fill="#f4d77b", font=body_font, anchor="mm")
    draw.text((width//2, 545), gift[:36], fill="white", font=body_font, anchor="mm")
    draw.text((width//2, 675), "Yangi yil quvonchi va do‘stlik tilaklari bilan!", fill="#d8e3ed", font=small_font, anchor="mm")
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
