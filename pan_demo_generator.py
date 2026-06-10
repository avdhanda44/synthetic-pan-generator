import argparse
import io
import json
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "outputs"
PAN_OUTPUT_DIR = OUTPUT_DIR / "pan"
GROUND_TRUTH_DIR = OUTPUT_DIR / "ground_truth"
ASSET_DIR = BASE_DIR / "assets"
QR_ASSET_PATH = ASSET_DIR / "myQR.png"
EMBLEM_ASSET_PATH = ASSET_DIR / "INDIANEMBLEM.png"

CARD_W, CARD_H = 1012, 638

IMAGE_VARIANTS = {
    "clean": "png",
    "rotated": "png",
    "blurred": "png",
    "cropped": "png",
    "skewed": "png",
    "compressed": "jpg",
    "mobile_photo": "jpg",
}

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
    return text or "ABCDE1234F"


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
    f_pan_label = font(28, bold=True)
    f_pan = font(40, bold=True)
    f_date = font(17)
    f_demo = font(15, bold=True)
    f_small = font(15)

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
    draw.text((835, 468), "15112021", font=f_date, fill="#26384B")

    left_x = 60
    draw.text((left_x, 382), "नाम / Name", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 410), data["fullname"].upper(), font=f_value, fill="#111B28")

    draw.text((left_x, 470), "पिता का नाम / Father's Name", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 498), data["fathername"].upper(), font=f_value, fill="#111B28")

    draw.text((left_x, 526), "जन्म की तारीख/", font=f_label_hi, fill="#223F68")
    draw.text((left_x, 552), "Date of Birth", font=f_label, fill="#223F68")
    draw.text((left_x, 580), display_date(data["dob"]), font=f_value, fill="#111B28")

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


def variant_images(image, seed):
    rng = random.Random(seed)
    compressed_buffer = io.BytesIO()
    image.convert("RGB").save(compressed_buffer, format="JPEG", quality=rng.randint(24, 48))
    compressed_buffer.seek(0)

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
        "compressed": Image.open(compressed_buffer).copy(),
        "mobile_photo": mobile_photo,
    }


def save_variant_image(image, path, ext):
    if ext == "jpg":
        image.convert("RGB").save(path, format="JPEG", quality=70, optimize=True)
        return
    image.save(path)


def ground_truth_payload(data, variant, source_file):
    return {
        "document_type": "pan",
        "variant": variant,
        "pan_number": clean_pan_number(data["pan_number"]),
        "name": data["fullname"],
        "father_name": data["fathername"],
        "date_of_birth": data["dob"],
        "gender": data["gender"].upper(),
        "source_file": source_file.name,
        "is_demo": True,
    }


def save_ground_truth(data, variant, source_file):
    path = GROUND_TRUTH_DIR / f"{output_stem(data)}_front_{variant}.json"
    payload = ground_truth_payload(data, variant, source_file)
    path.write_text(json.dumps(payload, indent=4, ensure_ascii=False), encoding="utf-8")
    return path


def export_pan_card(data):
    PAN_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)

    image = render_pan_card(data)
    stem = output_stem(data)
    seed = int(data["record_id"]) * 1000
    paths = {}

    for variant, variant_image in variant_images(image, seed).items():
        ext = IMAGE_VARIANTS[variant]
        image_path = PAN_OUTPUT_DIR / f"{stem}_front_{variant}.{ext}"
        save_variant_image(variant_image, image_path, ext)
        json_path = save_ground_truth(data, variant, image_path)
        paths[f"front_{variant}_{ext}"] = image_path
        paths[f"front_{variant}_json"] = json_path

    pdf_path = PAN_OUTPUT_DIR / f"{stem}_front.pdf"
    image.save(pdf_path, "PDF", resolution=100.0)
    paths["front_pdf"] = pdf_path
    return paths


def build_data_from_args(args):
    return {
        "record_id": args.record_id or 0,
        "fullname": (args.fullname or "").strip(),
        "fathername": (args.fathername or "").strip(),
        "dob": (args.dob or "").strip(),
        "gender": (args.gender or "UNKNOWN").strip().upper(),
        "pan_number": clean_pan_number(args.pan_number or ""),
    }


def print_paths(paths):
    for label, path in paths.items():
        print(f"{label}: {path}")


def main():
    parser = argparse.ArgumentParser(description="Generate demo PAN-card-style image variants and JSON labels.")
    parser.add_argument("--sample", action="store_true", help="Generate one built-in sample record.")
    parser.add_argument("--sample-batch", action="store_true", help="Generate five built-in sample records.")
    parser.add_argument("--record-id", type=int, default=0, help="Integer ID used in output filenames.")
    parser.add_argument("--fullname", help="Full name for the generated record.")
    parser.add_argument("--fathername", help="Father's name for the generated record.")
    parser.add_argument("--dob", help="Date of birth, for example 1994-03-18.")
    parser.add_argument("--gender", help="Gender value.")
    parser.add_argument("--pan-number", help="PAN number, for example ABCDE1234F.")
    args = parser.parse_args()

    if args.sample_batch:
        for record in SAMPLE_RECORDS:
            print(f"\n{record['record_id']:04d} {record['fullname']}")
            print_paths(export_pan_card(record))
        return

    if args.sample:
        print_paths(export_pan_card(SAMPLE_RECORDS[0]))
        return

    if args.fullname:
        data = build_data_from_args(args)
        required = ["fullname", "fathername", "dob", "pan_number"]
        missing = [key for key in required if not data[key]]
        if missing:
            raise SystemExit(f"Missing required fields: {', '.join(missing)}")
        print_paths(export_pan_card(data))
        return

    parser.print_help()


if __name__ == "__main__":
    main()
