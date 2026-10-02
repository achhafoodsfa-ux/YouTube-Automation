from __future__ import annotations

import hashlib
import json
import math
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
SFX_FILE = ROOT / "sfx" / "sfx_track.mp3"
OUTPUT_DIR = ROOT / "output"
TEMP_DIR = OUTPUT_DIR / "temp_clips"
FINAL_VIDEO = OUTPUT_DIR / "final_youtube_video.mp4"
SRT_FILE = OUTPUT_DIR / "captions.srt"
ASS_FILE = OUTPUT_DIR / "captions.ass"

DEFAULT_IMPORTANT = {
    "ai", "agent", "agents", "automation", "startup", "funding", "valuation",
    "revenue", "investment", "investor", "investors", "fortune", "company",
    "companies", "technology", "software", "sdk", "api", "openai", "sierra",
    "robotics", "robot", "business", "enterprise", "billion", "million",
    "trillion", "future", "data", "model", "models", "growth", "first", "new",
}


def clean_caption(value: str) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().replace("\n", " ")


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


def ffprobe_duration(path: Path) -> float:
    """Return a media file's duration, rejecting invalid ffprobe output."""
    output = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    try:
        duration = float(output)
    except ValueError as exc:
        raise ValueError(f"ffprobe returned an invalid duration for {path}: {output!r}") from exc
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError(f"ffprobe returned a non-positive or non-finite duration for {path}: {output!r}")
    return duration


def normalized_key(word: str) -> str:
    return re.sub(r"[^a-z0-9$%.-]", "", word.lower())


def ass_escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
    )


def load_highlight_terms() -> set[str]:
    terms = set(DEFAULT_IMPORTANT)
    if SELECTION_FILE.exists():
        try:
            data = json.loads(SELECTION_FILE.read_text(encoding="utf-8"))
            selected = data.get("selected_story", {})
            title = str(selected.get("title", "") or data.get("title", ""))
            for token in re.findall(r"[A-Za-z0-9$%.-]+", title):
                key = normalized_key(token)
                if len(key) >= 2:
                    terms.add(key)
        except Exception:
            pass
    return terms


def is_important(word: str, terms: set[str]) -> bool:
    raw = word.strip(".,!?;:\"'()[]{}")
    key = normalized_key(raw)
    if not key:
        return False
    return (
        key in terms
        or bool(re.search(r"\$\d", raw))
        or bool(re.search(r"\d", raw))
        or (raw.isupper() and len(re.sub(r"[^A-Za-z]", "", raw)) >= 2)
    )


def caption_words(text: str) -> list[str]:
    cleaned = clean_caption(text)
    return cleaned.split() if cleaned else []


def caption_word_groups(words: list[str], window: int = 4) -> list[list[str]]:
    if not words:
        return []
    if len(words) <= window:
        return [words]
    groups = []
    for i in range(len(words)):
        left = max(0, i - (window - 1) // 2)
        right = min(len(words), left + window)
        left = max(0, right - window)
        groups.append(words[left:right])
    return groups


def is_number_like(word: str) -> bool:
    return bool(re.search(r"\d", word)) or bool(re.search(r"[$€£]\s*\d", word))


def colorize_word(word: str, active: bool, terms: set[str]) -> str:
    safe = ass_escape(word)
    if is_important(word, terms):
        # Gold/yellow for important facts, companies, metrics and named entities.
        return r"{\c&H00FFFF&\b1}" + safe + r"{\c&H00FFFFFF&\b0}"
    if active:
        # Cyan/blue for the currently spoken word.
        return r"{\c&HFFFF00&\b1}" + safe + r"{\c&H00FFFFFF&\b0}"
    if is_number_like(word):
        # Third accent color for numbers/currency.
        return r"{\c&H66CCFF&\b1}" + safe + r"{\c&H00FFFFFF&\b0}"
    return safe


def timed_caption_events(
    text: str, start: float, end: float, terms: set[str]
) -> list[tuple[float, float, str]]:
    words = caption_words(text)
    if not words:
        return []

    clean_words = [re.sub(r"\s+", " ", w).strip() for w in words]
    weights = [max(1, len(re.sub(r"[^A-Za-z0-9]", "", w))) for w in clean_words]
    total_weight = max(1, sum(weights))
    duration = max(0.1, end - start)
    word_times: list[tuple[float, float]] = []
    cursor = start

    for i, weight in enumerate(weights):
        portion = duration * weight / total_weight
        next_cursor = end if i == len(weights) - 1 else min(end, cursor + portion)
        # Keep each word on screen long enough to read while retaining a fast,
        # documentary "karaoke" feel.
        next_cursor = max(cursor + 0.16, next_cursor)
        if i == len(weights) - 1:
            next_cursor = end
        word_times.append((cursor, min(end, next_cursor)))
        cursor = min(end, next_cursor)

    events: list[tuple[float, float, str]] = []
    groups = caption_word_groups(clean_words, window=4)

    for i, (ws, we) in enumerate(word_times):
        group = groups[i]
        # Keep the current spoken word visually centered in the displayed window.
        rendered = []
        for word in group:
            active = word == clean_words[i]
            rendered.append(colorize_word(word, active, terms))
        events.append((ws, max(ws + 0.12, we), " ".join(rendered)))

    return events


def write_caption_files(rows: list[tuple[float, float, str]]) -> int:
    terms = load_highlight_terms()
    events: list[tuple[float, float, str]] = []

    for start, end, text in rows:
        events.extend(timed_caption_events(text, start, end, terms))

    with SRT_FILE.open("w", encoding="utf-8") as f:
        for idx, (start, end, text) in enumerate(events, 1):
            plain = re.sub(r"\{[^}]+\}", "", text)
            f.write(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{plain}\n\n")

    with ASS_FILE.open("w", encoding="utf-8") as f:
        f.write(
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            "PlayResX: 1920\n"
            "PlayResY: 1080\n"
            "ScaledBorderAndShadow: yes\n\n"
        )
        f.write("[V4+ Styles]\n")
        f.write(
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        )
        f.write(
            "Style: Default,DejaVu Sans,42,&H00FFFFFF,&H00FFFFFF,&H00101010,"
            "&H96000000,1,0,0,0,100,100,0,0,1,3,2,2,90,90,75,1\n\n"
        )
        f.write("[Events]\n")
        f.write(
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
            "Effect, Text\n"
        )
        for start, end, text in events:
            f.write(
                f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,"
                f"{{\\an2\\bord3\\shad2}}{text}\n"
            )

    return len(events)

def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def render_shot(source: Path, target: Path, duration: float) -> None:
    # Light editorial treatment: clean framing, tiny contrast/saturation lift,
    # subtle sharpness and short fades. Narration is never rendered into the shot.
    fade_out = max(0.18, duration - 0.15)
    vf = (
        "scale=1980:1114:force_original_aspect_ratio=increase,"
        "crop=1920:1080:(in_w-1920)/2:(in_h-1080)/2,"
        "setsar=1,fps=30,format=yuv420p,"
        "eq=contrast=1.02:saturation=1.04:brightness=0.005,"
        "unsharp=5:5:0.22:5:5:0,"
        "fade=t=in:st=0:d=0.12,"
        f"fade=t=out:st={fade_out:.3f}:d=0.15"
    )

    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source),
        "-t", f"{duration:.3f}",
        "-vf", vf,
        "-an",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "21",
        "-pix_fmt", "yuv420p",
        str(target),
    ])


def build_final_render(
    concat_list: Path,
    has_music: bool,
    has_sfx: bool,
    caption_mode: bool,
    timeline_duration: float | None = None,
) -> None:
    # Voice is split so it can drive sidechain ducking for both music and SFX
    # while remaining the main audible program.
    inputs = [
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-i", str(VOICE_FILE),
    ]

    audio = (
        "[1:a]highpass=f=70,lowpass=f=15000,"
        "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[voice];"
    )

    sidechain_labels = ["[voicemix]"]
    extra_index = 2

    if has_music:
        inputs.extend(["-stream_loop", "-1", "-i", str(MUSIC_FILE)])
        audio += (
            "[voice]asplit=3[voicemix][voicemusic][voicesfx];"
            f"[{extra_index}:a]volume=0.045,highpass=f=80,lowpass=f=12000[rawmusic];"
            "[rawmusic][voicemusic]"
            "sidechaincompress=threshold=0.02:ratio=7:attack=25:release=500[duckmusic];"
        )
        sidechain_labels.append("[duckmusic]")
        extra_index += 1
        voice_sfx_label = "[voicesfx]"
    else:
        audio += "[voice]asplit=2[voicemix][voicesfx];"
        voice_sfx_label = "[voicesfx]"

    if has_sfx:
        inputs.extend(["-i", str(SFX_FILE)])
        audio += (
            f"[{extra_index}:a]volume=0.55,highpass=f=120,lowpass=f=9000[rawsfx];"
            f"[rawsfx]{voice_sfx_label}"
            "sidechaincompress=threshold=0.025:ratio=4:attack=5:release=180[ducksfx];"
        )
        sidechain_labels.append("[ducksfx]")

    audio += (
        f"{''.join(sidechain_labels)}"
        f"amix=inputs={len(sidechain_labels)}:duration=first:dropout_transition=2,"
        "loudnorm=I=-14:TP=-1.0:LRA=11[aout]"
    )

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", audio,
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "48000",
    ]

    filters = []
    voice_duration = None
    if timeline_duration is not None:
        voice_duration = ffprobe_duration(VOICE_FILE)
        # The shot planner rounds individual shot lengths, which can leave the
        # assembled video a fraction shorter than the narration. Hold the final
        # video frame long enough to cover the full voice track instead of allowing
        # -shortest to trim the narration.
        pad = max(0.0, voice_duration - timeline_duration)
        if pad > 0.02:
            filters.append(f"tpad=stop_mode=clone:stop_duration={pad:.3f}")

    if caption_mode:
        caption_path = ASS_FILE.as_posix().replace(":", r"\:")
        filters.append(f"subtitles='{caption_path}'")

    if filters:
        cmd += ["-vf", ",".join(filters)]

    if timeline_duration is not None:
        cmd += ["-t", f"{max(timeline_duration, voice_duration):.3f}"]

    cmd.append(str(FINAL_VIDEO))
    run(cmd)



def apply_avatar_overlay(timeline: float) -> bool:
    avatar_dir = OUTPUT_DIR / "avatar"
    intro = avatar_dir / "avatar_intro.mov"
    outro = avatar_dir / "avatar_outro.mov"
    if not intro.exists() or not outro.exists():
        print("[!] Presenter avatar clips not available; keeping main edit.")
        return False

    avatar_out = OUTPUT_DIR / "final_youtube_video_avatar.mp4"
    outro_start = max(0.0, timeline - 8.0)

    filter_complex = (
        "[1:v]scale=420:420[av1];"
        "[2:v]scale=420:420[av2];"
        "[0:v][av1]overlay=x=1440:y=285:enable='between(t,0,8)'[v1];"
        f"[v1][av2]overlay=x=1440:y=285:enable='gte(t,{outro_start:.3f})'[v]"
    )

    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(FINAL_VIDEO),
        "-i", str(intro),
        "-i", str(outro),
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-c:a", "copy",
        "-movflags", "+faststart", str(avatar_out),
    ])
    avatar_out.replace(FINAL_VIDEO)
    print(f"Presenter avatar integrated: {FINAL_VIDEO}")
    return True


def assemble_video() -> int:
    print("=" * 72)
    print("PRO VIDEO ASSEMBLER V7")
    print("unique shots • original documentary music • SFX • word-wise captions")
    print("key-term highlights • editorial image treatment • final QC gate")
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

    seen_numbers: set[int] = set()
    seen_hashes: set[str] = set()
    valid_clips: list[Path] = []
    caption_rows: list[tuple[float, float, str]] = []
    timeline = 0.0

    for shot in shots:
        number = int(shot.get("shot_number", 0))
        if number in seen_numbers:
            print(f"ERROR: Duplicate shot number in plan: {number}")
            return 1
        seen_numbers.add(number)

        duration = max(2.5, min(6.0, float(shot.get("estimated_duration", 4.0))))
        source = VISUALS_DIR / f"shot_{number:03d}.mp4"

        if not source.exists():
            print(f"ERROR: Missing visual for shot {number}: {source}")
            return 1

        source_hash = hash_file(source)
        if source_hash in seen_hashes:
            print(f"ERROR: Duplicate visual clip detected for shot {number}.")
            print("Production stopped so the final video can never repeat a shot.")
            return 1
        seen_hashes.add(source_hash)

        target = TEMP_DIR / f"shot_{number:03d}.mp4"
        try:
            render_shot(source, target, duration)
        except (subprocess.CalledProcessError, OSError) as exc:
            print(f"[!] Normal render failed for shot {number}: {exc}")
            retry_vf = (
                "scale=1920:1080:force_original_aspect_ratio=increase,"
                "crop=1920:1080,setsar=1,fps=30,format=yuv420p"
            )
            try:
                run([
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(source),
                    "-t", f"{duration:.3f}",
                    "-vf", retry_vf,
                    "-an",
                    "-c:v", "libx264",
                    "-preset", "veryfast",
                    "-crf", "21",
                    "-pix_fmt", "yuv420p",
                    str(target),
                ])
            except (subprocess.CalledProcessError, OSError) as retry_exc:
                print(f"ERROR: Shot {number} failed after retry: {retry_exc}")
                return 1

        valid_clips.append(target)
        caption_rows.append(
            (timeline, timeline + duration, clean_caption(shot.get("narration", "")))
        )
        timeline += duration

    if len(valid_clips) != len(shots):
        print("ERROR: Final render refuses to continue with missing or duplicate shots.")
        return 1

    concat_list = TEMP_DIR / "concat_list.txt"
    concat_list.write_text(
        "".join(f"file '{p.as_posix()}'\n" for p in valid_clips),
        encoding="utf-8",
    )

    event_count = write_caption_files(caption_rows)
    print(f"[*] Generated {event_count} word-wise caption events.")

    if not MUSIC_FILE.exists():
        print("ERROR: Background music missing.")
        return 1
    if not SFX_FILE.exists():
        print("ERROR: SFX track missing.")
        return 1

    try:
        print("[*] Rendering final timeline with music, SFX and highlighted captions...")
        build_final_render(concat_list, True, True, True, timeline)
        try:
            apply_avatar_overlay(timeline)
        except (subprocess.CalledProcessError, OSError) as avatar_exc:
            print(f"[!] Presenter avatar overlay failed; retaining main edit: {avatar_exc}")
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"ERROR: Final render failed: {exc}")
        return 1

    print(f"SUCCESS: {FINAL_VIDEO}")
    print(f"CAPTIONS SRT: {SRT_FILE}")
    print(f"CAPTIONS ASS: {ASS_FILE}")
    print(f"Rendered shots: {len(valid_clips)}/{len(shots)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(assemble_video())
