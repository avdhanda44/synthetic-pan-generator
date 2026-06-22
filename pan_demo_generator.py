import argparse
import io
import json
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
from reportlab.lib.colors import HexColor, black
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as pdf_canvas


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
PAN_OUTPUT_DIR = OUTPUT_DIR / "pan"
PAN_IMAGE_DIR = PAN_OUTPUT_DIR / "image"
PAN_PDF_DIR = PAN_OUTPUT_DIR / "pdf"
PAN_SCANNED_PDF_DIR = PAN_PDF_DIR / "scanned"
PAN_DIGITAL_PDF_DIR = PAN_PDF_DIR / "digital"
GROUND_TRUTH_DIR = OUTPUT_DIR / "ground_truth"
GROUND_TRUTH_IMAGE_DIR = GROUND_TRUTH_DIR / "image"
GROUND_TRUTH_PDF_DIR = GROUND_TRUTH_DIR / "pdf"
GROUND_TRUTH_SCANNED_PDF_DIR = GROUND_TRUTH_PDF_DIR / "scanned"
GROUND_TRUTH_DIGITAL_PDF_DIR = GROUND_TRUTH_PDF_DIR / "digital"
ASSET_DIR = BASE_DIR / "assets"
QR_ASSET_PATH = ASSET_DIR / "myQR.png"
EMBLEM_ASSET_PATH = ASSET_DIR / "INDIANEMBLEM.png"

CARD_W, CARD_H = 1012, 638
CARD_ISSUE_DATE = "15/11/2021"
CARD_ISSUE_DATE_TEXT = "15112021"

IMAGE_VARIANTS = {
    "clean": "png",
    "rotated": "png",
    "blurred": "png",
    "cropped": "png",
    "skewed": "png",
    "mobile_photo": "jpg",
    "low_light": "png",
    "overexposed": "png",
    "shadow": "png",
    "partial_crop": "png",
    "low_resolution": "png",
    "jpeg_heavy_compression": "jpg",
}

DIGITAL_PDF_VARIANTS = (
    "clean_digital",
    "rotated_page",
    "skewed_text",
    "cropped_page",
    "partial_content",
    "low_contrast_text",
)

PDF_FONT_REGULAR = "PanLatin"
PDF_FONT_BOLD = "PanLatinBold"
PDF_FONT_DEVANAGARI = "PanDevanagari"
PDF_FONT_DEVANAGARI_BOLD = "PanDevanagariBold"

SAMPLE_RECORDS = [
    {
        "record_id": 101,
        "fullname": "Priya Sharma",
        "fathername": "Rajesh Sharma",
        "dob": "1994-03-18",
        "gender": "FEMALE",
        "pan_number": "ABCPS1234D",
    },
    {
        "record_id": 102,
        "fullname": "Arjun Mehta",
        "fathername": "Vijay Mehta",
        "dob": "1991-11-05",
        "gender": "MALE",
        "pan_number": "DEFPM5678K",
    },
    {
        "record_id": 103,
        "fullname": "Sneha Iyer",
        "fathername": "Mohan Iyer",
        "dob": "1996-06-30",
        "gender": "FEMALE",
        "pan_number": "GHIPI9012L",
    },
    {
        "record_id": 104,
        "fullname": "Rohit Verma",
        "fathername": "Sanjay Verma",
        "dob": "1989-09-22",
        "gender": "MALE",
        "pan_number": "JKLPV3456M",
    },
    {
        "record_id": 105,
        "fullname": "Anjali Nair",
        "fathername": "Rajesh Nair",
        "dob": "1998-01-14",
        "gender": "FEMALE",
        "pan_number": "MNOPN7890Q",
    },
]


def font(size, bold=False):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc" if bold else "/System/Library/Fonts/Helvetica.ttc",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def devanagari_font(size, bold=False):
    candidates = [
        "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        "/System/Library/Fonts/Supplemental/ITFDevanagari.ttc",
        "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
        "/System/Library/Fonts/Kohinoor.ttc",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return font(size, bold=bold)


def register_pdf_fonts():
    font_files = {
        PDF_FONT_REGULAR: "/System/Library/Fonts/Supplemental/Arial.ttf",
        PDF_FONT_BOLD: "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        PDF_FONT_DEVANAGARI: "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        PDF_FONT_DEVANAGARI_BOLD: "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
    }

    for font_name, font_path in font_files.items():
        if font_name in pdfmetrics.getRegisteredFontNames():
            continue
        if not Path(font_path).is_file():
            raise FileNotFoundError(f"Required PDF font not found: {font_path}")
        pdfmetrics.registerFont(TTFont(font_name, font_path))


def transliterate_to_devanagari(text):
    mapping = {
        "aa": "आ", "ai": "ऐ", "au": "औ", "ee": "ई", "oo": "ऊ",
        "kh": "ख", "gh": "घ", "ch": "च", "jh": "झ", "th": "थ",
        "dh": "ध", "ph": "फ", "bh": "भ", "sh": "श", "ng": "ङ",
        "ny": "ञ", "a": "अ", "b": "ब", "c": "क", "d": "द",
        "e": "ए", "f": "फ", "g": "ग", "h": "ह", "i": "इ",
        "j": "ज", "k": "क", "l": "ल", "m": "म", "n": "न",
        "o": "ओ", "p": "प", "q": "क", "r": "र", "s": "स",
        "t": "त", "u": "उ", "v": "व", "w": "व", "x": "क्स",
        "y": "य", "z": "ज",
    }
    text = str(text).strip().lower()
    result = []
    index = 0
    while index < len(text):
        if text[index].isspace():
            result.append(" ")
            index += 1
            continue
        matched = False
        for length in (3, 2, 1):
            chunk = text[index : index + length]
            if chunk in mapping:
                result.append(mapping[chunk])
                index += length
                matched = True
                break
        if not matched:
            result.append(text[index])
            index += 1
    return "".join(result)


def hindi_name_for(name):
    known_names = {
        "anjali": "अंजलि",
        "arjun": "अर्जुन",
        "asha": "आशा",
        "dev": "देव",
        "harish": "हरीश",
        "iyer": "अय्यर",
        "kabir": "कबीर",
        "madhav": "माधव",
        "mehta": "मेहता",
        "menon": "मेनन",
        "mohan": "मोहन",
        "nair": "नायर",
        "patel": "पटेल",
        "priya": "प्रिया",
        "rajesh": "राजेश",
        "rohit": "रोहित",
        "sanjay": "संजय",
        "sharma": "शर्मा",
        "sneha": "स्नेहा",
        "suresh": "सुरेश",
        "verma": "वर्मा",
        "vijay": "विजय",
    }
    words = str(name).strip().split()
    translated = []
    for word in words:
        translated.append(known_names.get(word.lower(), transliterate_to_devanagari(word)))
    return " ".join(translated)


def normalized_date(value):
    digits = re.sub(r"\D+", "", str(value))
    if len(digits) == 8:
        if digits[:4].startswith(("19", "20")):
            return digits
        return f"{digits[4:8]}{digits[2:4]}{digits[0:2]}"
    match = re.search(r"(19|20)\d{2}", str(value))
    return f"{match.group(0)}0000" if match else "00000000"


def display_date(value):
    digits = re.sub(r"\D+", "", str(value))
    if len(digits) == 8 and digits[:4].startswith(("19", "20")):
        return f"{digits[6:8]}/{digits[4:6]}/{digits[0:4]}"
    return str(value)


def output_stem(data):
    parts = re.findall(r"[A-Za-z0-9]+", str(data["fullname"]).lower())
    first_name = parts[0] if parts else "unknown"
    last_name = parts[-1] if len(parts) > 1 else first_name
    return f"{last_name}_{first_name}_{normalized_date(data['dob'])}_{int(data['record_id']):04d}"


def clean_pan_number(value):
    text = re.sub(r"[^A-Za-z0-9]", "", str(value)).upper()
    letters = re.sub(r"[^A-Z]", "", text)
    digits = re.sub(r"\D", "", text)
    first_three = (letters[:3] or "ABC").ljust(3, "X")
    fifth = (letters[4:5] or letters[3:4] or "A").ljust(1, "A")
    number = (digits[:4] or "1234").ljust(4, "0")
    suffix = (letters[5:6] or letters[-1:] or "F").ljust(1, "F")
    return f"{first_three}P{fifth}{number}{suffix}"


def paste_qr_or_pattern(canvas, draw, box, pan_number):
    x, y, size = box
    padding = 6
    draw.rectangle([x - padding, y - padding, x + size + padding, y + size + padding], fill="#F2F2EC")
    rng = random.Random(clean_pan_number(pan_number))
    cells = 55
    cell = size // cells
    for row in range(cells):
        for col in range(cells):
            in_corner = (
                (row < 8 and col < 8)
                or (row < 8 and col >= cells - 8)
                or (row >= cells - 8 and col < 8)
            )
            should_fill = rng.random() > 0.48
            if in_corner:
                local_row = row if row < 8 else row - (cells - 8)
                local_col = col if col < 8 else col - (cells - 8)
                border = local_row in {0, 1, 6, 7} or local_col in {0, 1, 6, 7}
                center = 3 <= local_row <= 4 and 3 <= local_col <= 4
                should_fill = border or center
            if should_fill:
                draw.rectangle(
                    [x + col * cell, y + row * cell, x + (col + 1) * cell - 1, y + (row + 1) * cell - 1],
                    fill="#151515",
                )


def paste_emblem(canvas, draw, box):
    x, y, width, height = box
    if EMBLEM_ASSET_PATH.exists():
        emblem = Image.open(EMBLEM_ASSET_PATH).convert("RGBA")
        emblem.thumbnail((width, height), Image.Resampling.LANCZOS)
        px = x + (width - emblem.width) // 2
        py = y + (height - emblem.height) // 2
        canvas.paste(emblem, (px, py), emblem)
        return

    draw.ellipse([x, y, x + width, y + height], fill="#5F86AF", outline="#35648D", width=2)
    draw.text((x + width // 2 - 13, y + height // 2 - 14), "☸", font=font(28, bold=True), fill="#204A70")


def draw_background_texture(draw):
    rng = random.Random(2468)
    for _ in range(14):
        x = rng.randint(-80, CARD_W - 80)
        y = rng.randint(-60, CARD_H - 60)
        w = rng.randint(140, 340)
        h = rng.randint(90, 220)
        color = rng.choice(["#78B0D8", "#94C9E8", "#6FA8D4", "#ABD8EF"])
        draw.ellipse([x, y, x + w, y + h], outline=color, width=1)
    for offset in range(-160, CARD_W, 260):
        draw.ellipse([offset, 360, offset + 320, 760], outline="#6FA7D1", width=2)


def add_scan_finish(image):
    rng = random.Random(1357)
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for _ in range(900):
        x = rng.randrange(CARD_W)
        y = rng.randrange(CARD_H)
        shade = rng.choice([(255, 255, 255, 10), (25, 55, 95, 8), (90, 130, 165, 7)])
        draw.point((x, y), fill=shade)
    for y in range(0, CARD_H, 9):
        draw.line([0, y, CARD_W, y], fill=(255, 255, 255, 3), width=1)
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB").filter(ImageFilter.GaussianBlur(radius=0.18))


def draw_sample_portrait(draw, box):
    x1, y1, x2, y2 = box
    draw.rectangle([x1, y1, x2, y2], fill="#CFE3EB", outline="#446D8D", width=2)
    cx = (x1 + x2) // 2
    draw.ellipse([cx - 52, y1 + 18, cx + 52, y1 + 126], fill="#241D2A")
    draw.ellipse([cx - 38, y1 + 42, cx + 38, y1 + 124], fill="#A86D86")
    draw.rectangle([cx - 35, y1 + 110, cx + 35, y1 + 142], fill="#9A6078")
    draw.polygon([(x1 + 22, y2), (cx - 28, y1 + 138), (cx + 28, y1 + 138), (x2 - 22, y2)], fill="#1B253D")
    draw.ellipse([cx - 21, y1 + 76, cx - 14, y1 + 83], fill="#17131A")
    draw.ellipse([cx + 14, y1 + 76, cx + 21, y1 + 83], fill="#17131A")
    draw.arc([cx - 16, y1 + 92, cx + 16, y1 + 115], 15, 165, fill="#4A2634", width=2)


def render_pan_card(data):
    img = Image.new("RGB", (CARD_W, CARD_H), "#7CB8E2")
    draw = ImageDraw.Draw(img)

    f_hi_title = devanagari_font(52, bold=True)
    f_hi_right = devanagari_font(45, bold=True)
    f_title = font(31, bold=True)
    f_right = font(34, bold=True)
    f_label_hi = devanagari_font(19, bold=True)
    f_label = font(18, bold=True)
    f_value = font(21, bold=True)
    f_hindi_value = devanagari_font(20, bold=True)
    f_pan_label = font(28, bold=True)
    f_pan = font(40, bold=True)
    f_date = font(17)

    draw.rounded_rectangle([10, 10, CARD_W - 10, CARD_H - 10], radius=28, fill="#82BFE8", outline="#5A90B8", width=3)
    draw_background_texture(draw)
    draw.rounded_rectangle([20, 20, CARD_W - 20, CARD_H - 20], radius=22, outline="#A6D7F0", width=2)

    draw.text((56, 40), "आयकर विभाग", font=f_hi_title, fill="#312329")
    draw.text((58, 104), "INCOME TAX DEPARTMENT", font=f_title, fill="#2E2428")
    draw.text((CARD_W - 352, 43), "भारत सरकार", font=f_hi_right, fill="#312329")
    draw.text((CARD_W - 360, 104), "GOVT. OF INDIA", font=f_right, fill="#2E2428")

    paste_emblem(img, draw, (CARD_W // 2 - 42, 30, 84, 84))
    draw.text((CARD_W // 2 - 36, 114), "भारत सरकार", font=devanagari_font(12), fill="#315C82")

    draw_sample_portrait(draw, (58, 190, 238, 360))

    draw.text((334, 160), "स्थायी लेखा संख्या कार्ड", font=devanagari_font(29, bold=True), fill="#254E7A")
    draw.text((298, 205), "Permanent Account Number Card", font=f_pan_label, fill="#254E7A")
    draw.text((392, 278), clean_pan_number(data["pan_number"]), font=f_pan, fill="#182533")

    paste_qr_or_pattern(img, draw, (700, 184, 260), data["pan_number"])
    draw.text((835, 468), CARD_ISSUE_DATE_TEXT, font=f_date, fill="#26384B")

    left_x = 60
    draw.text((left_x, 382), "नाम / Name", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 406), data["fullname"].upper(), font=f_value, fill="#111B28")
    draw.text((left_x, 432), data["hindi_name"], font=f_hindi_value, fill="#111B28")

    draw.text((left_x, 466), "पिता का नाम / Father's Name", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 490), data["fathername"].upper(), font=f_value, fill="#111B28")
    draw.text((left_x, 516), data["hindi_father_name"], font=f_hindi_value, fill="#111B28")

    draw.text((left_x, 544), "जन्म की तारीख/", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 568), "Date of Birth", font=f_label, fill="#223F68")
    draw.text((left_x, 590), display_date(data["dob"]), font=f_value, fill="#111B28")

    draw.text((360, 562), "हस्ताक्षर", font=devanagari_font(18, bold=True), fill="#223F68")
    draw.text((444, 562), "/ Signature", font=f_label, fill="#223F68")
    
    return add_scan_finish(img)


def perspective_coeffs(src, dst):
    matrix = []
    values = []
    for (sx, sy), (dx, dy) in zip(src, dst):
        matrix.append([sx, sy, 1, 0, 0, 0, -dx * sx, -dx * sy])
        values.append(dx)
        matrix.append([0, 0, 0, sx, sy, 1, -dy * sx, -dy * sy])
        values.append(dy)

    for col in range(8):
        pivot = max(range(col, 8), key=lambda row: abs(matrix[row][col]))
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        values[col], values[pivot] = values[pivot], values[col]
        divisor = matrix[col][col] or 1
        matrix[col] = [value / divisor for value in matrix[col]]
        values[col] /= divisor
        for row in range(8):
            if row == col:
                continue
            factor = matrix[row][col]
            matrix[row] = [
                current - factor * pivot_value
                for current, pivot_value in zip(matrix[row], matrix[col])
            ]
            values[row] -= factor * values[col]
    return tuple(values)


def apply_skew(image, rng):
    width, height = image.size
    margin = int(min(width, height) * 0.08)
    src = [(0, 0), (width, 0), (width, height), (0, height)]
    dst = [
        (rng.randint(0, margin), rng.randint(0, margin)),
        (width - rng.randint(0, margin), rng.randint(0, margin)),
        (width - rng.randint(0, margin), height - rng.randint(0, margin)),
        (rng.randint(0, margin), height - rng.randint(0, margin)),
    ]
    return image.transform(
        image.size,
        Image.PERSPECTIVE,
        perspective_coeffs(src, dst),
        resample=Image.BICUBIC,
        fillcolor=(245, 245, 240),
    )


def apply_crop(image, rng):
    width, height = image.size
    left = rng.randint(10, 40)
    top = rng.randint(8, 34)
    right = width - rng.randint(10, 40)
    bottom = height - rng.randint(8, 34)
    return image.crop((left, top, right, bottom)).resize((width, height), Image.Resampling.LANCZOS)


def add_mobile_lighting(image, rng):
    image = ImageEnhance.Brightness(image).enhance(rng.uniform(0.86, 1.14))
    image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.82, 1.20))
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    width, height = image.size
    draw.ellipse((-width * 0.18, -height * 0.22, width * 0.70, height * 0.68), fill=(255, 255, 255, 30))
    return Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")


def apply_low_light(image, rng):
    image = ImageEnhance.Brightness(image).enhance(rng.uniform(0.42, 0.62))
    image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.82, 1.08))
    return image.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.2, 0.7)))


def apply_overexposed(image, rng):
    image = ImageEnhance.Brightness(image).enhance(rng.uniform(1.38, 1.72))
    image = ImageEnhance.Contrast(image).enhance(rng.uniform(0.72, 0.92))
    return image


def apply_shadow(image, rng):
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    width, height = base.size
    side = rng.choice(["left", "right", "top"])

    if side == "left":
        points = [(0, 0), (int(width * 0.48), 0), (int(width * 0.24), height), (0, height)]
    elif side == "right":
        points = [(width, 0), (int(width * 0.58), 0), (int(width * 0.78), height), (width, height)]
    else:
        points = [(0, 0), (width, 0), (width, int(height * 0.34)), (0, int(height * 0.52))]

    draw.polygon(points, fill=(0, 0, 0, rng.randint(70, 115)))
    return Image.alpha_composite(base, overlay).convert("RGB")


def apply_partial_crop(image, rng):
    width, height = image.size
    crop_side = rng.choice(["left", "right", "top", "bottom"])
    crop_ratio = rng.uniform(0.08, 0.18)
    left, top, right, bottom = 0, 0, width, height

    if crop_side == "left":
        left = int(width * crop_ratio)
    elif crop_side == "right":
        right = int(width * (1 - crop_ratio))
    elif crop_side == "top":
        top = int(height * crop_ratio)
    else:
        bottom = int(height * (1 - crop_ratio))

    cropped = image.crop((left, top, right, bottom))
    canvas = Image.new("RGB", (width, height), (238, 238, 232))
    canvas.paste(cropped.resize((right - left, bottom - top), Image.Resampling.LANCZOS), (left, top))
    return canvas


def apply_low_resolution(image, rng):
    width, height = image.size
    scale = rng.uniform(0.28, 0.42)
    small = image.resize((int(width * scale), int(height * scale)), Image.Resampling.BILINEAR)
    return small.resize((width, height), Image.Resampling.BILINEAR)


def apply_jpeg_heavy_compression(image, rng):
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=rng.randint(12, 24), optimize=True)
    buffer.seek(0)
    return Image.open(buffer).convert("RGB")


def variant_images(image, seed):
    rng = random.Random(seed)
    mobile_photo = add_mobile_lighting(apply_skew(image, rng), rng)
    mobile_photo = mobile_photo.rotate(
        rng.uniform(-4, 4),
        expand=False,
        fillcolor=(230, 230, 225),
        resample=Image.BICUBIC,
    ).filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.6, 1.4)))

    return {
        "clean": image.copy(),
        "rotated": image.rotate(
            rng.uniform(-10, 10),
            expand=True,
            fillcolor=(245, 245, 240),
            resample=Image.BICUBIC,
        ),
        "blurred": image.filter(ImageFilter.GaussianBlur(radius=rng.uniform(1.5, 3.4))),
        "cropped": apply_crop(image, rng),
        "skewed": apply_skew(image, rng),
        "mobile_photo": mobile_photo,
        "low_light": apply_low_light(image, rng),
        "overexposed": apply_overexposed(image, rng),
        "shadow": apply_shadow(image, rng),
        "partial_crop": apply_partial_crop(image, rng),
        "low_resolution": apply_low_resolution(image, rng),
        "jpeg_heavy_compression": apply_jpeg_heavy_compression(image, rng),
    }


def save_variant_image(image, path, ext):
    if ext == "jpg":
        image.convert("RGB").save(path, format="JPEG", quality=70, optimize=True)
        return
    image.save(path)


def ground_truth_payload(data, variant, source_file):
    return {
        "pan_number": clean_pan_number(data["pan_number"]),
        "name": data["fullname"],
        "hindi_name": data["hindi_name"],
        "father_name": data["fathername"],
        "hindi_father_name": data["hindi_father_name"],
        "date_of_birth": data["dob"],
        "signature_present": True,
        "card_issue_date_text": CARD_ISSUE_DATE_TEXT,
    }


def save_image_ground_truth(data, variant, source_file):
    GROUND_TRUTH_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    path = GROUND_TRUTH_IMAGE_DIR / f"{Path(source_file).stem}.json"
    payload = ground_truth_payload(data, variant, source_file)
    path.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")
    return path


def save_scanned_pdf_ground_truth(data, variant, source_file):
    GROUND_TRUTH_SCANNED_PDF_DIR.mkdir(parents=True, exist_ok=True)
    path = GROUND_TRUTH_SCANNED_PDF_DIR / f"{Path(source_file).stem}.json"
    payload = {
        "pdf_type": "scanned",
        "variant": variant,
        "pages": {
            "1": "front",
        },
        "front": ground_truth_payload(data, variant, source_file),
    }
    path.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")
    return path


def digital_unavailable_fields(variant):
    if variant == "cropped_page":
        return ["date_of_birth", "signature_present"]
    if variant == "partial_content":
        return ["name", "hindi_name", "father_name", "hindi_father_name"]
    return []


def save_digital_pdf_ground_truth(data, variant, source_file):
    GROUND_TRUTH_DIGITAL_PDF_DIR.mkdir(parents=True, exist_ok=True)
    path = GROUND_TRUTH_DIGITAL_PDF_DIR / f"{Path(source_file).stem}.json"
    front = ground_truth_payload(data, variant, source_file)
    unavailable_fields = digital_unavailable_fields(variant)

    for field_name in unavailable_fields:
        front[field_name] = False if field_name == "signature_present" else ""

    payload = {
        "pdf_type": "digital",
        "variant": variant,
        "pages": {
            "1": "front",
        },
        "intentionally_unavailable_fields": {
            "front": unavailable_fields,
        },
        "front": front,
    }
    path.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")
    return path


def prepare_record(data):
    prepared = dict(data)
    prepared["record_id"] = int(prepared.get("record_id") or 0)
    prepared["fullname"] = str(prepared.get("fullname") or "").strip()
    prepared["fathername"] = str(prepared.get("fathername") or "").strip()
    prepared["dob"] = str(prepared.get("dob") or "").strip()
    prepared["gender"] = str(prepared.get("gender") or "UNKNOWN").strip().upper()
    prepared["pan_number"] = clean_pan_number(prepared.get("pan_number") or "")
    prepared["hindi_name"] = str(prepared.get("hindi_name") or "").strip() or hindi_name_for(prepared["fullname"])
    prepared["hindi_father_name"] = (
        str(prepared.get("hindi_father_name") or "").strip()
        or hindi_name_for(prepared["fathername"])
    )
    return prepared


def pdf_y(top_y, height=0):
    return CARD_H - top_y - height


def digital_text_color(color, variant):
    if variant != "low_contrast_text":
        return color

    if color == HexColor("#254E7A"):
        return HexColor("#8FA8BE")
    return HexColor("#929DA4")


def draw_pdf_text(
    canvas,
    x,
    top_y,
    text,
    size=18,
    bold=False,
    hindi=False,
    color=black,
    variant="clean_digital",
):
    font_name = (
        PDF_FONT_DEVANAGARI_BOLD
        if hindi and bold
        else PDF_FONT_DEVANAGARI
        if hindi
        else PDF_FONT_BOLD
        if bold
        else PDF_FONT_REGULAR
    )
    baseline_y = pdf_y(top_y, size)
    canvas.saveState()
    canvas.setFont(font_name, size)
    canvas.setFillColor(digital_text_color(color, variant))

    if variant == "skewed_text":
        canvas.translate(x, baseline_y)
        canvas.skew(4, 0)
        canvas.drawString(0, 0, str(text))
    else:
        canvas.drawString(x, baseline_y, str(text))

    canvas.restoreState()


def draw_digital_emblem(canvas):
    if EMBLEM_ASSET_PATH.is_file():
        canvas.drawImage(
            ImageReader(str(EMBLEM_ASSET_PATH)),
            CARD_W // 2 - 42,
            pdf_y(30, 84),
            width=84,
            height=84,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )


def draw_digital_portrait(canvas):
    x, top_y, width, height = 58, 190, 180, 170
    y = pdf_y(top_y, height)
    canvas.setFillColor(HexColor("#CFE3EB"))
    canvas.setStrokeColor(HexColor("#446D8D"))
    canvas.rect(x, y, width, height, stroke=1, fill=1)
    canvas.setFillColor(HexColor("#241D2A"))
    canvas.circle(x + width / 2, y + height - 62, 52, stroke=0, fill=1)
    canvas.setFillColor(HexColor("#A86D86"))
    canvas.circle(x + width / 2, y + height - 82, 38, stroke=0, fill=1)
    canvas.setFillColor(HexColor("#1B253D"))
    canvas.roundRect(x + 22, y, width - 44, 68, 12, stroke=0, fill=1)


def draw_digital_qr(canvas, pan_number):
    x, top_y, size = 700, 184, 260
    y = pdf_y(top_y, size)
    canvas.setFillColor(HexColor("#F2F2EC"))
    canvas.rect(x - 6, y - 6, size + 12, size + 12, stroke=0, fill=1)
    rng = random.Random(clean_pan_number(pan_number))
    cells = 55
    cell = size / cells
    canvas.setFillColor(HexColor("#151515"))

    for row in range(cells):
        for col in range(cells):
            in_corner = (
                (row < 8 and col < 8)
                or (row < 8 and col >= cells - 8)
                or (row >= cells - 8 and col < 8)
            )
            should_fill = rng.random() > 0.48
            if in_corner:
                local_row = row if row < 8 else row - (cells - 8)
                local_col = col if col < 8 else col - (cells - 8)
                border = local_row in {0, 1, 6, 7} or local_col in {0, 1, 6, 7}
                center = 3 <= local_row <= 4 and 3 <= local_col <= 4
                should_fill = border or center
            if should_fill:
                canvas.rect(
                    x + col * cell,
                    y + (cells - row - 1) * cell,
                    cell,
                    cell,
                    stroke=0,
                    fill=1,
                )


def begin_digital_page_variant(canvas, variant):
    canvas.saveState()
    if variant == "rotated_page":
        canvas.translate(CARD_W / 2, CARD_H / 2)
        canvas.rotate(3)
        canvas.translate(-CARD_W / 2, -CARD_H / 2)
    elif variant == "cropped_page":
        clip_path = canvas.beginPath()
        clip_path.rect(0, 92, CARD_W, CARD_H - 92)
        canvas.clipPath(clip_path, stroke=0, fill=0)


def draw_digital_pan_card(canvas, data, variant):
    canvas.setFillColor(HexColor("#82BFE8"))
    canvas.roundRect(10, 10, CARD_W - 20, CARD_H - 20, 28, stroke=0, fill=1)
    canvas.setStrokeColor(HexColor("#A6D7F0"))
    canvas.setLineWidth(2)
    canvas.roundRect(20, 20, CARD_W - 40, CARD_H - 40, 22, stroke=1, fill=0)

    draw_pdf_text(canvas, 56, 40, "आयकर विभाग", 52, bold=True, hindi=True, color=HexColor("#312329"), variant=variant)
    draw_pdf_text(canvas, 58, 104, "INCOME TAX DEPARTMENT", 31, bold=True, color=HexColor("#2E2428"), variant=variant)
    draw_pdf_text(canvas, CARD_W - 352, 43, "भारत सरकार", 45, bold=True, hindi=True, color=HexColor("#312329"), variant=variant)
    draw_pdf_text(canvas, CARD_W - 360, 104, "GOVT. OF INDIA", 34, bold=True, color=HexColor("#2E2428"), variant=variant)
    draw_digital_emblem(canvas)
    draw_pdf_text(canvas, CARD_W // 2 - 36, 114, "भारत सरकार", 12, hindi=True, color=HexColor("#315C82"), variant=variant)

    draw_digital_portrait(canvas)
    draw_pdf_text(canvas, 334, 160, "स्थायी लेखा संख्या कार्ड", 29, bold=True, hindi=True, color=HexColor("#254E7A"), variant=variant)
    draw_pdf_text(canvas, 298, 205, "Permanent Account Number Card", 28, bold=True, color=HexColor("#254E7A"), variant=variant)
    draw_pdf_text(canvas, 392, 278, clean_pan_number(data["pan_number"]), 40, bold=True, color=HexColor("#182533"), variant=variant)
    draw_digital_qr(canvas, data["pan_number"])
    draw_pdf_text(canvas, 835, 468, CARD_ISSUE_DATE_TEXT, 17, color=HexColor("#26384B"), variant=variant)

    left_x = 60
    if variant != "partial_content":
        draw_pdf_text(canvas, left_x, 382, "नाम / Name", 19, bold=True, hindi=True, color=HexColor("#223F68"), variant=variant)
        draw_pdf_text(canvas, left_x, 406, data["fullname"].upper(), 21, bold=True, color=HexColor("#111B28"), variant=variant)
        draw_pdf_text(canvas, left_x, 432, data["hindi_name"], 20, bold=True, hindi=True, color=HexColor("#111B28"), variant=variant)
        draw_pdf_text(canvas, left_x, 466, "पिता का नाम / Father's Name", 19, bold=True, hindi=True, color=HexColor("#223F68"), variant=variant)
        draw_pdf_text(canvas, left_x, 490, data["fathername"].upper(), 21, bold=True, color=HexColor("#111B28"), variant=variant)
        draw_pdf_text(canvas, left_x, 516, data["hindi_father_name"], 20, bold=True, hindi=True, color=HexColor("#111B28"), variant=variant)

    if variant != "cropped_page":
        draw_pdf_text(canvas, left_x, 544, "जन्म की तारीख/", 19, bold=True, hindi=True, color=HexColor("#223F68"), variant=variant)
        draw_pdf_text(canvas, left_x, 568, "Date of Birth", 18, bold=True, color=HexColor("#223F68"), variant=variant)
        draw_pdf_text(canvas, left_x, 590, display_date(data["dob"]), 21, bold=True, color=HexColor("#111B28"), variant=variant)
        draw_pdf_text(canvas, 360, 562, "हस्ताक्षर", 18, bold=True, hindi=True, color=HexColor("#223F68"), variant=variant)
        draw_pdf_text(canvas, 444, 562, "/ Signature", 18, bold=True, color=HexColor("#223F68"), variant=variant)


def export_digital_pdfs(data, stem, paths):
    register_pdf_fonts()
    PAN_DIGITAL_PDF_DIR.mkdir(parents=True, exist_ok=True)

    for variant in DIGITAL_PDF_VARIANTS:
        pdf_path = PAN_DIGITAL_PDF_DIR / f"{stem}_{variant}.pdf"
        canvas = pdf_canvas.Canvas(
            str(pdf_path),
            pagesize=(CARD_W, CARD_H),
            pageCompression=1,
        )
        canvas.setTitle(f"Demo PAN - {data['fullname']} - {variant}")
        begin_digital_page_variant(canvas, variant)
        draw_digital_pan_card(canvas, data, variant)
        canvas.restoreState()
        canvas.showPage()
        canvas.save()

        json_path = save_digital_pdf_ground_truth(data, variant, pdf_path)
        paths[f"front_{variant}_pdf"] = pdf_path
        paths[f"front_{variant}_pdf_json"] = json_path

        if variant == "clean_digital":
            paths["front_digital_pdf"] = pdf_path
            paths["front_digital_pdf_json"] = json_path


def export_pan_card(data, pdf_type="both"):
    if pdf_type not in {"scanned", "digital", "both"}:
        raise ValueError("pdf_type must be one of: scanned, digital, both")

    PAN_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    PAN_SCANNED_PDF_DIR.mkdir(parents=True, exist_ok=True)
    PAN_DIGITAL_PDF_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_SCANNED_PDF_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIGITAL_PDF_DIR.mkdir(parents=True, exist_ok=True)

    data = prepare_record(data)
    image = render_pan_card(data)
    stem = output_stem(data)
    seed = int(data["record_id"]) * 1000
    paths = {}

    for variant, variant_image in variant_images(image, seed).items():
        ext = IMAGE_VARIANTS[variant]
        image_path = PAN_IMAGE_DIR / f"{stem}_front_{variant}.{ext}"
        save_variant_image(variant_image, image_path, ext)
        json_path = save_image_ground_truth(data, variant, image_path)
        paths[f"front_{variant}_{ext}"] = image_path
        paths[f"front_{variant}_json"] = json_path

        if pdf_type in {"scanned", "both"}:
            pdf_path = PAN_SCANNED_PDF_DIR / f"{stem}_{variant}.pdf"
            variant_image.convert("RGB").save(pdf_path, "PDF", resolution=100.0)
            pdf_json_path = save_scanned_pdf_ground_truth(data, variant, pdf_path)
            paths[f"front_{variant}_pdf"] = pdf_path
            paths[f"front_{variant}_pdf_json"] = pdf_json_path

            if variant == "clean":
                paths["front_pdf"] = pdf_path
                paths["front_pdf_json"] = pdf_json_path

    if pdf_type in {"digital", "both"}:
        export_digital_pdfs(data, stem, paths)

    return paths


def clear_previous_outputs():
    output_dirs = [PAN_OUTPUT_DIR, GROUND_TRUTH_DIR]

    for output_dir in output_dirs:
        output_dir.mkdir(parents=True, exist_ok=True)
        for path in output_dir.rglob("*"):
            if path.is_file() and path.name != ".gitkeep":
                path.unlink()


def build_data_from_args(args):
    data = {
        "record_id": args.record_id or 0,
        "fullname": (args.fullname or "").strip(),
        "hindi_name": (args.hindi_name or "").strip(),
        "fathername": (args.fathername or "").strip(),
        "hindi_father_name": (args.hindi_father_name or "").strip(),
        "dob": (args.dob or "").strip(),
        "gender": (args.gender or "UNKNOWN").strip().upper(),
        "pan_number": clean_pan_number(args.pan_number or ""),
    }
    if not data["hindi_name"]:
        data["hindi_name"] = hindi_name_for(data["fullname"])
    if not data["hindi_father_name"]:
        data["hindi_father_name"] = hindi_name_for(data["fathername"])
    return data


def prompt_for_inputs():
    def ask(field_name, default="", required=False):
        while True:
            prompt_text = field_name
            if default:
                prompt_text += f" [{default}]"
            prompt_text += ": "
            value = input(prompt_text).strip()
            if not value and default:
                value = default
            if required and not value:
                print("This field is required.")
                continue
            return value

    print("Enter PAN record details.")
    print("Date of birth format: YYYY-MM-DD")
    data = {
        "record_id": int(ask("Record ID (optional, integer)", "0") or 0),
        "fullname": ask("Full name", required=True),
        "hindi_name": ask("Hindi name (optional)"),
        "fathername": ask("Father's name", required=True),
        "hindi_father_name": ask("Hindi father's name (optional)"),
        "dob": ask("Date of birth (YYYY-MM-DD)", required=True),
        "gender": ask("Gender", "UNKNOWN").upper(),
        "pan_number": clean_pan_number(ask("PAN number", required=True)),
    }
    if not data["hindi_name"]:
        data["hindi_name"] = hindi_name_for(data["fullname"])
    if not data["hindi_father_name"]:
        data["hindi_father_name"] = hindi_name_for(data["fathername"])
    return data


def print_paths(paths):
    for label, path in paths.items():
        print(f"{label}: {path}")


def main():
    parser = argparse.ArgumentParser(description="Generate demo PAN-card-style image variants and JSON labels.")
    parser.add_argument("--sample", action="store_true", help="Generate one built-in sample record.")
    parser.add_argument("--sample-batch", action="store_true", help="Generate five built-in sample records.")
    parser.add_argument("--record-id", type=int, default=0, help="Integer ID used in output filenames.")
    parser.add_argument("--fullname", help="Full name for the generated record.")
    parser.add_argument("--hindi-name", dest="hindi_name", help="Hindi full name for the generated record.")
    parser.add_argument("--fathername", help="Father's name for the generated record.")
    parser.add_argument("--hindi-father-name", dest="hindi_father_name", help="Hindi father's name for the generated record.")
    parser.add_argument("--dob", help="Date of birth, for example 1994-03-18.")
    parser.add_argument("--gender", help="Gender value.")
    parser.add_argument("--pan-number", help="PAN number, for example ABCDE1234F.")
    parser.add_argument("--prompt", action="store_true", help="Ask for input values interactively in the terminal.")
    parser.add_argument(
        "--pdf-type",
        choices=("scanned", "digital", "both"),
        default="both",
        help="PDF format to generate. Default: both.",
    )
    parser.add_argument(
        "--clear-output",
        action="store_true",
        help="Delete generated images, PDFs, and ground-truth JSON before continuing.",
    )
    args = parser.parse_args()

    if args.clear_output:
        clear_previous_outputs()
        print("Generated output files cleared.")
        if not args.sample_batch and not args.sample and not args.prompt and not args.fullname:
            return

    if args.sample_batch:
        for record in SAMPLE_RECORDS:
            print(f"\n{record['record_id']:04d} {record['fullname']}")
            print_paths(export_pan_card(record, pdf_type=args.pdf_type))
        return

    if args.sample:
        print_paths(export_pan_card(SAMPLE_RECORDS[0], pdf_type=args.pdf_type))
        return

    if args.prompt:
        print_paths(export_pan_card(prompt_for_inputs(), pdf_type=args.pdf_type))
        return

    if args.fullname:
        data = build_data_from_args(args)
        required = ["fullname", "fathername", "dob", "pan_number"]
        missing = [key for key in required if not data[key]]
        if missing:
            raise SystemExit(f"Missing required fields: {', '.join(missing)}")
        print_paths(export_pan_card(data, pdf_type=args.pdf_type))
        return

    parser.print_help()


if __name__ == "__main__":
    main()
