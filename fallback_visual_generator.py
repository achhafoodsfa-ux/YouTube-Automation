from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "visuals" / "enriched_shot_plan.json"
OUT = ROOT / "visuals" / "production"
TMP = OUT / "_generated_png"
MANIFEST = OUT / "source_manifest.json"
MISSING_FILE = OUT / "missing_visuals.json"
FALLBACK_REPORT = OUT / "fallback_visual_report.json"

W, H = 1920, 1080
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(size: int, bold: bool = False):
    path = FONT_BOLD if bold else FONT_REG
    return ImageFont.truetype(path, size)


def seed_for(shot: dict) -> int:
    raw = f"{shot.get('shot_number')}|{shot.get('visual_idea')}|{shot.get('search_query')}"
    return int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8], 16)


def shots_needing_fallback(shots: list[dict], output_dir: Path | None = None) -> list[dict]:
    """Return only planned shots without a usable-sized clip; preserve real footage."""
    output_dir = output_dir or OUT
    missing = []
    seen_numbers = set()
    for shot in shots:
        number = int(shot.get("shot_number", 0))
        if number < 1:
            raise ValueError(f"Invalid shot number: {number}")
        if number in seen_numbers:
            continue
        seen_numbers.add(number)
        path = output_dir / f"shot_{number:03d}.mp4"
        if not path.is_file() or path.stat().st_size < 16_384:
            missing.append(shot)
    return missing


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def gradient_background(seed: int) -> Image.Image:
    img = Image.new("RGB", (W, H))
    px = img.load()
    a = 10 + seed % 18
    b = 26 + (seed // 7) % 22
    for y in range(H):
        t = y / (H - 1)
        r = int(a + 18 * (1 - t))
        g = int(12 + 20 * (1 - t))
        bl = int(b + 28 * t)
        for x in range(W):
            glow = int(18 * math.exp(-(((x-W*0.68)/(W*0.65))**2 + ((y-H*0.38)/(H*0.55))**2)))
            px[x, y] = (min(255, r + glow//3), min(255, g + glow//2), min(255, bl + glow))
    return img


def glow_circle(base: Image.Image, xy, radius: int, fill):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    for rr in range(radius * 3, radius, -8):
        alpha = max(3, int(65 * (radius / rr) ** 2))
        d.ellipse((x-rr, y-rr, x+rr, y+rr), fill=(*fill, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(18))
    base.alpha_composite(layer)
    ImageDraw.Draw(base).ellipse((x-radius, y-radius, x+radius, y+radius), fill=(*fill, 235))


def draw_city(img: Image.Image, seed: int):
    d = ImageDraw.Draw(img)
    base_y = 860
    for i in range(18):
        x = 40 + i * 105
        h = 170 + ((seed >> (i % 16)) & 0x1F) * 10
        bw = 70 + ((seed + i * 17) % 50)
        d.rounded_rectangle((x, base_y-h, x+bw, base_y), 8, fill=(27, 31, 52), outline=(65, 75, 110), width=3)
        for wy in range(base_y-h+30, base_y-24, 36):
            for wx in range(x+14, x+bw-10, 27):
                on = ((wx + wy + seed + i) % 4) != 0
                d.rounded_rectangle((wx, wy, wx+11, wy+14), 3,
                                    fill=(98, 170, 225) if on else (47, 52, 73))
    # road
    d.polygon([(0, H), (W*0.43, base_y), (W*0.57, base_y), (W, H)], fill=(16, 18, 28))
    for k in range(8):
        x = W*0.5 + (k-4)*150
        d.polygon([(x, H*0.88), (x+28, H*0.88), (W*0.5+(k-4)*42+20, base_y+8),
                   (W*0.5+(k-4)*42, base_y+8)], fill=(230, 220, 170))
    # flying cars / nodes
    for cx, cy in [(350, 245), (1370, 210), (1080, 320)]:
        d.rounded_rectangle((cx, cy, cx+120, cy+32), 16, fill=(58, 94, 150))
        glow_circle(img, (cx+60, cy+18), 8, (90, 210, 255))
    glow_circle(img, (1480, 360), 72, (83, 166, 255))


def draw_interface(img: Image.Image, seed: int):
    d = ImageDraw.Draw(img)
    # laptop frame
    d.rounded_rectangle((430, 205, 1510, 815), 28, fill=(22, 25, 38), outline=(103, 119, 145), width=4)
    d.rounded_rectangle((505, 275, 1435, 735), 18, fill=(9, 12, 21))
    d.rectangle((500, 740, 1440, 782), fill=(31, 34, 47))
    # dashboard cards
    cards = [(555, 325, 840, 505), (875, 325, 1160, 505), (1195, 325, 1385, 505),
             (555, 540, 1020, 690), (1045, 540, 1385, 690)]
    for i, box in enumerate(cards):
        d.rounded_rectangle(box, 14, fill=(18, 23, 35), outline=(57, 78, 112), width=2)
        x1, y1, x2, y2 = box
        if i in (0, 1, 3):
            pts = []
            for n in range(8):
                x = x1 + 22 + n * ((x2-x1-44)/7)
                y = y2 - 26 - ((seed + n*37 + i*23) % 90)
                pts.append((int(x), int(y)))
            d.line(pts, fill=(74, 180, 230), width=5)
        else:
            for n in range(4):
                w = 24 + ((seed+n*13) % 50)
                d.rounded_rectangle((x1+22+n*42, y1+35, x1+40+n*42, y2-30),
                                     6, fill=(67, 105+min(70,n*12), 160+min(70,n*10)))
    # human silhouette
    d.ellipse((170, 390, 300, 520), fill=(98, 108, 134))
    d.rounded_rectangle((135, 520, 335, 820), 50, fill=(73, 85, 112))


def draw_robot(img: Image.Image, seed: int):
    d = ImageDraw.Draw(img)
    # body
    d.rounded_rectangle((760, 430, 1160, 880), 70, fill=(47, 57, 77), outline=(114, 151, 192), width=5)
    d.rounded_rectangle((680, 220, 1240, 610), 90, fill=(54, 65, 88), outline=(132, 169, 214), width=6)
    d.rounded_rectangle((770, 300, 1150, 520), 55, fill=(13, 17, 27), outline=(83, 122, 170), width=4)
    for ex in (860, 1060):
        glow_circle(img, (ex, 390), 32, (91, 206, 255))
    d.arc((825, 405, 1095, 495), 15, 165, fill=(112, 178, 220), width=6)
    # antenna + circuits
    d.line((960, 220, 960, 145), fill=(121, 154, 190), width=7)
    glow_circle(img, (960, 132), 12, (122, 223, 255))
    for i in range(7):
        y = 270 + i*80
        d.line((600, y, 680, y), fill=(77, 103, 140), width=4)
        d.line((1240, y, 1320, y), fill=(77, 103, 140), width=4)
        glow_circle(img, (600, y), 7, (88, 200, 244))
        glow_circle(img, (1320, y), 7, (88, 200, 244))
    # data particles
    for i in range(25):
        x = 260 + ((seed + i*97) % 1400)
        y = 100 + ((seed // 3 + i*53) % 820)
        r = 3 + i % 5
        d.ellipse((x-r, y-r, x+r, y+r), fill=(90, 120, 180))


def draw_funding(img: Image.Image, seed: int):
    d = ImageDraw.Draw(img)
    # bars
    left, bottom = 350, 820
    vals = [180, 260, 350, 470, 650]
    for i, val in enumerate(vals):
        x = left + i*220
        d.rounded_rectangle((x, bottom-val, x+120, bottom), 18, fill=(66, 125+min(80,i*15), 205))
    # arrow
    pts = [(left-20, 735), (left+320, 650), (left+620, 500), (left+1000, 300), (left+1210, 205)]
    d.line(pts, fill=(106, 224, 255), width=16, joint="curve")
    d.polygon([(left+1210,205),(left+1155,210),(left+1190,260)], fill=(106,224,255))
    # money cards
    d.rounded_rectangle((1210, 720, 1660, 900), 28, fill=(19, 28, 48), outline=(89, 132, 179), width=4)
    d.text((1260, 755), "$950M", font=font(78, True), fill=(226, 238, 248))
    d.text((1280, 846), "NEW FUNDING", font=font(28, True), fill=(116, 176, 218))


def draw_calendar(img: Image.Image):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((600, 200, 1320, 860), 40, fill=(23, 28, 43), outline=(114, 139, 172), width=5)
    d.rectangle((600, 200, 1320, 350), fill=(72, 102, 148))
    d.text((835, 235), "2024", font=font(72, True), fill=(245, 247, 250))
    for row in range(5):
        for col in range(7):
            x = 655 + col*93
            y = 405 + row*82
            d.rounded_rectangle((x, y, x+52, y+48), 10, fill=(41, 49, 68))
    d.ellipse((875, 560, 1035, 720), outline=(103, 208, 238), width=10)
    d.line((955, 640, 955, 590), fill=(229,240,247), width=8)
    d.line((955, 640, 995, 664), fill=(229,240,247), width=8)


def draw_profiles(img: Image.Image, split: bool = False):
    d = ImageDraw.Draw(img)
    centers = [(760, 420)] if not split else [(650, 430), (1270, 430)]
    if split:
        d.line((960, 140, 960, 940), fill=(71, 88, 116), width=5)
    for idx, (cx, cy) in enumerate(centers):
        r = 130 if split else 155
        d.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(73, 87, 112), outline=(133,155,184), width=5)
        d.ellipse((cx-62, cy-90, cx+62, cy+34), fill=(152, 165, 184))
        d.rounded_rectangle((cx-105, cy+15, cx+105, cy+210), 55, fill=(102, 117, 145))
        # book / paper accents
        for j in range(3):
            x = cx - 230 + j*70
            if not split and j == 2:
                x = cx + 180
            d.rounded_rectangle((x, 700+j*18, x+52, 770+j*18), 6,
                                 fill=(37, 46, 66), outline=(82, 111, 145), width=2)


def draw_workspace(img: Image.Image, seed: int):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((530, 250, 1390, 770), 35, fill=(26, 31, 44), outline=(107,123,153), width=5)
    d.rounded_rectangle((590, 310, 1330, 690), 18, fill=(9, 12, 20))
    # code lines
    colors = [(69, 153, 202), (111, 190, 146), (182, 122, 217), (224, 164, 92)]
    for i in range(11):
        y = 350 + i*28
        x = 640 + ((seed + i*31) % 70)
        d.rounded_rectangle((x, y, x + 120 + ((seed+i*17)%250), y+10), 4, fill=colors[i % len(colors)])
    # desk + hands
    d.rectangle((480, 790, 1440, 830), fill=(56, 63, 79))
    d.ellipse((680, 735, 820, 835), fill=(139, 121, 109))
    d.ellipse((1120, 735, 1260, 835), fill=(139, 121, 109))


def choose_scene(img: Image.Image, shot: dict, seed: int):
    q = str(shot.get("search_query", "")).lower()
    idea = str(shot.get("visual_idea", "")).lower()
    text_blob = f"{q} {idea}"
    if "funding" in text_blob or "valuation" in text_blob or "money" in text_blob:
        draw_funding(img, seed)
    elif "calendar" in text_blob or "2024" in text_blob or "clock" in text_blob:
        draw_calendar(img)
    elif "co-founder" in text_blob or "split-screen" in text_blob or "two people" in text_blob:
        draw_profiles(img, split=True)
    elif "portrait" in text_blob or "entrepreneur" in text_blob or "person's face" in text_blob:
        draw_profiles(img, split=False)
    elif "developer" in text_blob or "workspace" in text_blob or "computer" in text_blob or "coding" in text_blob:
        draw_workspace(img, seed)
    elif "robot" in text_blob or "android" in text_blob or "ai learning" in text_blob:
        draw_robot(img, seed)
    elif "interface" in text_blob or "tablet" in text_blob or "dashboard" in text_blob or "software" in text_blob:
        draw_interface(img, seed)
    elif "city" in text_blob or "futuristic" in text_blob or "skyline" in text_blob:
        draw_city(img, seed)
    else:
        draw_interface(img, seed)


def make_png(shot: dict) -> Path:
    seed = seed_for(shot)
    img = gradient_background(seed).convert("RGBA")
    # cinematic glow and vignette
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((W*0.18, H*0.10, W*0.82, H*0.92), fill=(47, 95, 155, 45))
    glow = glow.filter(ImageFilter.GaussianBlur(80))
    img.alpha_composite(glow)
    choose_scene(img, shot, seed)

    # subtle vignette
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for pad in range(220, 0, -20):
        alpha = int(2 + (220-pad)/3)
        od.rectangle((pad, pad, W-pad, H-pad), outline=(0, 0, 0, alpha), width=20)
    overlay = overlay.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(overlay)

    TMP.mkdir(parents=True, exist_ok=True)
    out = TMP / f"shot_{int(shot.get('shot_number', 0)):03d}.png"
    img.convert("RGB").save(out, quality=94)
    return out


def render_video(png: Path, outfile: Path, duration: float, shot_number: int):
    # Ken Burns-style motion gives even procedural fallback scenes real movement.
    frames = max(1, int(round(duration * 30)))
    zoom = min(1.10, 1.015 + (shot_number % 7) * 0.006)
    vf = (
        f"zoompan=z='min(zoom+0.00035,{zoom:.3f})':"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s=1920x1080:fps=30,"
        "format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(png),
        "-t", f"{duration:.3f}",
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p", str(outfile),
    ]
    subprocess.run(cmd, check=True)


def main() -> int:
    if not PLAN.exists():
        print("ERROR: enriched shot plan missing")
        return 1

    data = json.loads(PLAN.read_text(encoding="utf-8"))
    shots = data.get("shots", [])
    if not shots:
        print("ERROR: no shots in plan")
        return 1

    OUT.mkdir(parents=True, exist_ok=True)
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)

    try:
        targets = shots_needing_fallback(shots)
    except (TypeError, ValueError) as exc:
        print(f"ERROR: Invalid shot plan for fallback generation: {exc}")
        return 1

    if not targets:
        print("Fallback visuals not needed; every planned shot already has a clip.")
        return 0

    generated_rows = []
    for shot in targets:
        n = int(shot.get("shot_number", 0))
        duration = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        outfile = OUT / f"shot_{n:03d}.mp4"
        png = make_png(shot)

        try:
            render_video(png, outfile, duration, n)
            if not outfile.is_file() or outfile.stat().st_size < 16_384:
                raise RuntimeError("fallback render produced a missing or undersized video")
            generated_rows.append({
                "shot_number": n,
                "source": "Original local motion graphic",
                "visual_provider": "fallback_visual_generator",
                "duration_seconds": duration,
                "sha256": sha256_file(outfile),
                "license": "Original locally generated motion graphic; no third-party stock asset.",
            })
        except (subprocess.CalledProcessError, OSError, RuntimeError) as exc:
            print(f"ERROR: fallback render failed for shot {n}: {exc}")
            return 1

    try:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    except (OSError, json.JSONDecodeError):
        manifest = {}
    if not isinstance(manifest, dict):
        manifest = {}
    existing_rows = manifest.get("shots", [])
    if not isinstance(existing_rows, list):
        existing_rows = []
    generated_numbers = {row["shot_number"] for row in generated_rows}

    def row_shot_number(row):
        try:
            return int(row.get("shot_number", -1)) if isinstance(row, dict) else None
        except (TypeError, ValueError):
            return None

    manifest["version"] = manifest.get("version", "6.0")
    manifest["shots"] = [
        row for row in existing_rows
        if row_shot_number(row) not in generated_numbers
    ] + generated_rows
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    FALLBACK_REPORT.write_text(
        json.dumps({
            "version": "1.0",
            "generated_count": len(generated_rows),
            "generated_shots": generated_rows,
            "remaining_missing_shots": [],
        }, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    if MISSING_FILE.exists():
        try:
            missing_report = json.loads(MISSING_FILE.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            missing_report = {}
        if not isinstance(missing_report, dict):
            missing_report = {}
        missing_report.update({
            "count": 0,
            "shots": [],
            "requires_ai_fallback": False,
            "requires_local_fallback": False,
            "fallback_generated_shots": sorted(generated_numbers),
        })
        MISSING_FILE.write_text(
            json.dumps(missing_report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    print(f"Original motion-graphic fallback generated: {len(generated_rows)} missing shots")
    print(f"Fallback report: {FALLBACK_REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
