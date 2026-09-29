from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN_FILE = ROOT / "visuals" / "enriched_shot_plan.json"
SELECTION_FILE = ROOT / "research" / "final_story_selection" / "final_story_selection.json"
VISUALS_DIR = ROOT / "visuals" / "production"
VOICE_FILE = ROOT / "voice" / "voiceover.mp3"
MUSIC_FILE = ROOT / "music" / "background.mp3"
OUTPUT_DIR = ROOT / "output"
TEMP_DIR = OUTPUT_DIR / "temp_clips"
FINAL_VIDEO = OUTPUT_DIR / "final_youtube_video.mp4"
SRT_FILE = OUTPUT_DIR / "captions.srt"
ASS_FILE = OUTPUT_DIR / "captions.ass"

# Short, readable, high-energy captions. Important terms are highlighted.
DEFAULT_IMPORTANT = {
    "ai", "agent", "agents", "automation", "startup", "funding", "valuation",
    "revenue", "investment", "investor", "investors", "fortune", "fortune50",
    "company", "companies", "technology", "software", "sdk", "api", "openai",
    "sierra", "robotics", "robot", "business", "enterprise", "billion",
    "million", "trillion", "future", "data", "model", "models", "growth",
}


def clean_caption(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value.replace("\n", " ")


def srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_time(seconds: float) -> str:
    cs = max(0, int(round(seconds * 100)))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def ass_escape(text: str) -> str:
    # ASS dialogue text escaping.
    return (
        str(text)
        .replace("\\", "\\")
        .replace("{", "\{")
        .replace("}", "\}")
        .replace("\n", " ")
    )


def normalized_key(word: str) -> str:
    return re.sub(r"[^a-z0-9$%.-]", "", word.lower())


def load_highlight_terms() -> set[str]:
    terms = set(DEFAULT_IMPORTANT)
    if SELECTION_FILE.exists():
        try:
            selection = json.loads(SELECTION_FILE.read_text(encoding="utf-8"))
            title = str(selection.get("selected_story", {}).get("title", "") or selection.get("title", ""))
            for token in re.findall(r"[A-Za-z0-9$%.-]+", title):
                key = normalized_key(token)
                if len(key) >= 2:
                    terms.add(key)
        except Exception:
            pass
    return terms


def is_important(word: str, terms: set[str]) -> bool:
    raw = word.strip(".,!?;:"'()[]{}")
    key = normalized_key(raw)
    if not key:
        return False
    if key in terms:
        return True
    if re.search(r"\$\d", raw) or re.search(r"\d", raw):
        return True
    if raw.isupper() and len(re.sub(r"[^A-Za-z]", "", raw)) >= 2:
        return True
    return False


def caption_chunks(text: str, max_words: int = 3, max_chars: int = 30) -> list[list[str]]:
    words = text.split()
    if not words:
        return []

    chunks: list[list[str]] = []
    current: list[str] = []
    chars = 0
    for word in words:
        extra = len(word) if not current else len(word) + 1
        if current and (len(current) >= max_words or chars + extra > max_chars):
            chunks.append(current)
            current = []
            chars = 0
        current.append(word)
        chars += extra
    if current:
        chunks.append(current)
    return chunks


def split_timed_caption(text: str, start: float, end: float, terms: set[str]) -> list[tuple[float, float, str]]:
    chunks = caption_chunks(text)
    if not chunks:
        return []

    # Approximate word timing from character weight. This keeps captions closely
    # synchronized to TTS without requiring a paid forced-alignment service.
    weights = [sum(max(1, len(w.strip(".,!?;:"'()[]{}"))) for w in chunk) for chunk in chunks]
    total = max(1, sum(weights))
    duration = max(0.1, end - start)

    events: list[tuple[float, float, str]] = []
    cursor = start
    for idx, (chunk, weight) in enumerate(zip(chunks, weights)):
        seg = duration * weight / total
        seg_end = end if idx == len(chunks) - 1 else min(end, cursor + seg)
        parts: list[str] = []
        for word in chunk:
            safe = ass_escape(word)
            if is_important(word, terms):
                # Bold cyan/yellow-style highlight for key facts, entities,
                # figures, acronyms and high-value business terms.
                parts.append(r"{\c&H00FFFF&\b1}" + safe + r"{\c&H00FFFFFF&\b0}")
            else:
                parts.append(safe)
        events.append((cursor, max(cursor + 0.05, seg_end), " ".join(parts)))
        cursor = seg_end
    return events


def render_shot(source: Path, target: Path, duration: float) -> None:
    vf = (
        "scale=1920:1080:force_original_aspect_ratio=increase,"
        "crop=1920:1080,setsar=1,fps=30,format=yuv420p,"
        "fade=t=in:st=0:d=0.18,"
        f"fade=t=out:st={max(0.1, duration - 0.18):.3f}:d=0.18"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source),
        "-t", f"{duration:.3f}",
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "21", "-pix_fmt", "yuv420p",
        str(target),
    ]
    run(cmd)


def write_caption_files(caption_rows: list[tuple[float, float, str]]) -> None:
    terms = load_highlight_terms()
    timed_events: list[tuple[float, float, str]] = []

    for start, end, text in caption_rows:
        timed_events.extend(split_timed_caption(text, start, end, terms))

    with SRT_FILE.open("w", encoding="utf-8") as f:
        for idx, (start, end, text) in enumerate(timed_events, 1):
            # SRT gets plain text for editing/export.
            plain = re.sub(r"\{[^}]+\}", "", text)
            f.write(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{plain}\n\n")

    with ASS_FILE.open("w", encoding="utf-8") as f:
        f.write("[Script Info]\n")
        f.write("ScriptType: v4.00+\n")
        f.write("PlayResX: 1920\n")
        f.write("PlayResY: 1080\n")
        f.write("ScaledBorderAndShadow: yes\n")
        f.write("\n[V4+ Styles]\n")
        f.write("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n")
        f.write("Style: Default,DejaVu Sans,32,&H00FFFFFF,&H00FFFFFF,&H000B0B0B,&H00000000,1,0,0,0,100,100,0,0,1,4,1,2,80,80,90,1\n")
        f.write("\n[Events]\n")
        f.write("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        for start, end, text in timed_events:
            f.write(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}\n")


def build_final_render(concat_list: Path, timeline: float, has_music: bool, caption_mode: str) -> None:
    if has_music:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,"
            "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[voice];"
            "[2:a]volume=0.055,afade=t=in:st=0:d=1.5,afade=t=out:st=198:d=2[bg];"
            "[voice][bg]amix=inputs=2:duration=first:dropout_transition=2,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        inputs = [
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE),
            "-stream_loop", "-1", "-i", str(MUSIC_FILE),
        ]
    else:
        audio_filter = (
            "[1:a]highpass=f=70,lowpass=f=15000,"
            "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
        )
        inputs = [
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-i", str(VOICE_FILE),
        ]

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", audio_filter,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest",
    ]

    if caption_mode == "ass":
        caption_path = ASS_FILE.as_posix().replace(":", "\\:")
        cmd.extend(["-vf", f"subtitles='{caption_path}'"])
    cmd.append(str(FINAL_VIDEO))
    run(cmd)


def assemble_video() -> int:
    print("=" * 72)
    print("PRO VIDEO ASSEMBLER V6")
    print("1080p30 • animated shots • word-wise captions • highlighted key terms")
    print("=" * 72)

    if not PLAN_FILE.exists() or not VOICE_FILE.exists():
        print("ERROR: Missing shot plan or voiceover.")
        return 1

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if TEMP_DIR.exists():
        shutil.rmtree(TEMP_DIR)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    manifest = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    shots = manifest.get("shots", [])
    if not shots:
        print("ERROR: No shots found.")
        return 1

    valid_clips: list[Path] = []
    caption_rows: list[tuple[float, float, str]] = []
    timeline = 0.0

    for shot in shots:
        number = int(shot.get("shot_number", 0))
        duration = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        source = VISUALS_DIR / f"shot_{number:03d}.mp4"
        if not source.exists():
            print(f"[!] Missing shot {number}; skipping.")
            continue

        target = TEMP_DIR / f"shot_{number:03d}.mp4"
        caption = clean_caption(shot.get("narration", ""))

        try:
            render_shot(source, target, duration)
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"[!] Normal render failed for shot {number}: {exc}")
            retry_vf = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps=30,format=yuv420p"
            retry_cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(source),
                "-t", f"{duration:.3f}",
                "-vf", retry_vf,
                "-an",
                "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "21", "-pix_fmt", "yuv420p",
                str(target),
            ]
            try:
                run(retry_cmd)
            except (subprocess.CalledProcessError, OSError) as retry_exc:
                print(f"[!] Failed shot {number} after retry: {retry_exc}")
                continue

        valid_clips.append(target)
        caption_rows.append((timeline, timeline + duration, caption))
        timeline += duration

    if not valid_clips:
        print("ERROR: No valid visual clips were produced.")
        return 1

    concat_list = TEMP_DIR / "concat_list.txt"
    concat_list.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in valid_clips),
        encoding="utf-8",
    )
    write_caption_files(caption_rows)

    try:
        print(f"[*] Rendering final video with word-wise ASS captions ({ASS_FILE.name})...")
        build_final_render(concat_list, timeline, MUSIC_FILE.exists(), "ass")
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"[!] ASS caption render failed: {exc}")
        print("[*] Retrying final render without burned captions; SRT/ASS remain available.")
        try:
            build_final_render(concat_list, timeline, MUSIC_FILE.exists(), "none")
        except (subprocess.CalledProcessError, OSError) as final_exc:
            print(f"ERROR: Final render failed: {final_exc}")
            return 1

    print(f"SUCCESS: {FINAL_VIDEO}")
    print(f"CAPTIONS SRT: {SRT_FILE}")
    print(f"CAPTIONS ASS: {ASS_FILE}")
    print(f"Rendered shots: {len(valid_clips)}/{len(shots)}")
    if len(valid_clips) != len(shots):
        print("[!] ERROR: Some shots were unavailable or could not be rendered.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(assemble_video())
