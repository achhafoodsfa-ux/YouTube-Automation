from __future__ import annotations

import json
import subprocess
import colorsys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "visuals" / "enriched_shot_plan.json"
OUT = ROOT / "visuals" / "production"

def esc_text(value: str) -> str:
    return (str(value or "")
        .replace("\\", " ")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace(",", "\\,"))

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
    for shot in shots:
        n = int(shot.get("shot_number", 0))
        duration = float(shot.get("estimated_duration", 4.0))
        narration = " ".join(str(shot.get("narration", "")).split())
        label = " ".join(narration.split()[:12])
        outfile = OUT / f"shot_{n:03d}.mp4"
        hue = (n * 37) % 360
        r, g, b = colorsys.hsv_to_rgb(hue / 360.0, 0.35, 0.22)
        color = f"0x{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"
        draw = esc_text(label[:90])
        vf = (
            f"drawtext=text='{draw}':fontcolor=white:fontsize=46:"
            "x=(w-text_w)/2:y=h*0.72:box=1:boxcolor=black@0.45:boxborderw=18"
        )
        cmd = [
            "ffmpeg","-y","-hide_banner","-loglevel","error",
            "-f","lavfi","-i",f"color=c={color}:s=1920x1080:r=30",
            "-t",str(duration),"-vf",vf,
            "-c:v","libx264","-preset","veryfast","-crf","24",
            "-pix_fmt","yuv420p","-an",str(outfile)
        ]
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError:
            print(f"ERROR: fallback render failed for shot {n}")
            return 1
    print(f"Fallback visuals generated: {len(shots)}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
