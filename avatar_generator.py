from __future__ import annotations

import math
import struct
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
VOICE = ROOT / "voice" / "voiceover.mp3"
OUT_DIR = ROOT / "output" / "avatar"
INTRO = OUT_DIR / "avatar_intro.mov"
OUTRO = OUT_DIR / "avatar_outro.mov"
PCM = OUT_DIR / "voice_pcm.raw"

W, H = 720, 720
FPS = 30
INTRO_SECONDS = 8.0
OUTRO_SECONDS = 8.0


def decode_audio(start: float, duration: float) -> list[float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.3f}", "-t", f"{duration:.3f}",
        "-i", str(VOICE),
        "-f", "s16le", "-ac", "1", "-ar", "8000", "-"
    ]
    raw = subprocess.check_output(cmd)
    samples = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    return [abs(v) / 32768.0 for v in samples]


def rms_level(samples: list[float], idx: int, samples_per_frame: int) -> float:
    a = idx * samples_per_frame
    b = min(len(samples), a + samples_per_frame)
    if b <= a:
        return 0.0
    power = sum(v * v for v in samples[a:b]) / (b - a)
    return math.sqrt(power)


def round_rect(d: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=1):
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def make_frame(level: float, frame_no: int, total_frames: int) -> Image.Image:
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # soft transparent tech glow
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((135, 55, 585, 560), fill=(38, 120, 210, 55))
    glow = glow.filter(ImageFilter.GaussianBlur(46))
    img.alpha_composite(glow)

    d = ImageDraw.Draw(img)
    sway = math.sin(frame_no / FPS * 1.4) * 4
    nod = math.sin(frame_no / FPS * 2.2) * 2
    cx = 360 + sway

    # torso / jacket
    round_rect(d, (170 + sway, 505 + nod, 550 + sway, 720), 90, (26, 34, 50, 255), (95, 130, 175, 240), 3)
    round_rect(d, (255 + sway, 515 + nod, 465 + sway, 720), 35, (18, 24, 36, 255))
    d.polygon([(338+sway, 525+nod), (382+sway, 525+nod), (403+sway, 720), (317+sway, 720)],
              fill=(54, 82, 112, 255))
    d.polygon([(337+sway, 530+nod), (383+sway, 530+nod), (360+sway, 605+nod)],
              fill=(235, 240, 246, 255))

    # neck + ears
    round_rect(d, (320 + sway, 442 + nod, 400 + sway, 565 + nod), 26, (151, 112, 92, 255))
    d.ellipse((217+sway, 245+nod, 285+sway, 395+nod), fill=(157, 118, 98, 255))
    d.ellipse((435+sway, 245+nod, 503+sway, 395+nod), fill=(157, 118, 98, 255))

    # face
    round_rect(d, (250+sway, 115+nod, 470+sway, 505+nod), 105, (170, 128, 106, 255), (112, 82, 71, 255), 3)

    # hair
    d.pieslice((245+sway, 75+nod, 475+sway, 290+nod), 180, 355, fill=(35, 27, 25, 255))
    d.polygon([
        (248+sway, 178+nod), (270+sway, 115+nod), (330+sway, 83+nod),
        (415+sway, 91+nod), (468+sway, 148+nod), (462+sway, 205+nod),
        (430+sway, 164+nod), (386+sway, 147+nod), (320+sway, 149+nod),
        (279+sway, 194+nod)
    ], fill=(35, 27, 25, 255))

    # eyebrows + eyes, with deterministic blinking
    blink_cycle = frame_no % int(FPS * 4.7)
    blink = blink_cycle < 5
    brow_y = 270 + nod
    d.line((286+sway, brow_y, 331+sway, brow_y-5), fill=(71, 49, 43, 255), width=8)
    d.line((389+sway, brow_y-5, 434+sway, brow_y), fill=(71, 49, 43, 255), width=8)

    if blink:
        d.line((291+sway, 302+nod, 332+sway, 302+nod), fill=(79, 55, 48, 255), width=6)
        d.line((388+sway, 302+nod, 429+sway, 302+nod), fill=(79, 55, 48, 255), width=6)
    else:
        d.ellipse((289+sway, 288+nod, 334+sway, 320+nod), fill=(246, 248, 250, 255))
        d.ellipse((386+sway, 288+nod, 431+sway, 320+nod), fill=(246, 248, 250, 255))
        d.ellipse((306+sway, 296+nod, 319+sway, 313+nod), fill=(24, 28, 34, 255))
        d.ellipse((399+sway, 296+nod, 412+sway, 313+nod), fill=(24, 28, 34, 255))

    # nose
    d.line((360+sway, 300+nod, 347+sway, 360+nod, 372+sway, 360+nod),
           fill=(126, 89, 75, 255), width=5)

    # mouth opens with speech amplitude; add slight smile curve when quiet
    opening = 5 + min(42, level * 95)
    mouth_y = 410 + nod
    if level > 0.035:
        round_rect(d, (315+sway, mouth_y-opening/2, 405+sway, mouth_y+opening/2),
                   max(6, opening/2), (55, 25, 29, 255), (95, 57, 56, 255), 3)
        # teeth/tongue detail
        if opening > 16:
            round_rect(d, (329+sway, mouth_y-opening/2+4, 391+sway, mouth_y-2),
                       8, (238, 235, 229, 255))
            d.ellipse((340+sway, mouth_y+2, 380+sway, mouth_y+opening/2-3),
                       fill=(194, 76, 82, 255))
    else:
        d.arc((320+sway, mouth_y-16, 400+sway, mouth_y+18), 15, 165,
              fill=(93, 52, 51, 255), width=4)

    # presenter tag
    round_rect(d, (215, 45, 505, 92), 20, (9, 18, 29, 225), (89, 159, 224, 220), 2)
    d.text((242, 57), "AI & FUTURE TECHNOLOGY", fill=(228, 241, 252, 255))

    return img


def render_segment(start: float, duration: float, outfile: Path) -> None:
    samples = decode_audio(start, duration)
    samples_per_frame = max(1, int(8000 / FPS))
    frames = int(round(duration * FPS))
    tmp = OUT_DIR / f"{outfile.stem}_frames"
    tmp.mkdir(parents=True, exist_ok=True)

    # Adaptive gate avoids a static mouth when the neural TTS is soft.
    max_rms = max(0.05, max(samples) if samples else 0.1)

    for i in range(frames):
        level = rms_level(samples, i, samples_per_frame)
        level = min(1.0, level / max_rms)
        img = make_frame(level, i, frames)
        img.save(tmp / f"{i:05d}.png")

    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(FPS),
        "-i", str(tmp / "%05d.png"),
        "-c:v", "qtrle", "-pix_fmt", "argb",
        "-movflags", "+faststart",
        str(outfile),
    ], check=True)

    shutil_rmtree(tmp)


def shutil_rmtree(path: Path) -> None:
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    if not VOICE.exists():
        print("ERROR: voiceover missing")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Intro uses first 8 seconds; outro uses the final 8 seconds.
    import subprocess as sp
    probe = sp.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(VOICE)
    ], text=True).strip()
    total = float(probe)

    render_segment(0.0, min(INTRO_SECONDS, total), INTRO)
    outro_start = max(0.0, total - OUTRO_SECONDS)
    render_segment(outro_start, min(OUTRO_SECONDS, total), OUTRO)

    print(f"Avatar intro: {INTRO}")
    print(f"Avatar outro: {OUTRO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
