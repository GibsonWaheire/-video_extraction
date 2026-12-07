"""
Video assembly engine using FFmpeg only — no external APIs.
Handles: clip trimming, resizing to 9:16, concatenation,
         voiceover mixing, background music, caption burning.
"""

import os
import subprocess
import tempfile
import json
from typing import Optional


TIKTOK_W = 1080
TIKTOK_H = 1920
TIKTOK_FPS = 30


def run(cmd: list, label: str = ""):
    """Run an FFmpeg command, raise on failure."""
    print(f"[FFmpeg] {label}" if label else "[FFmpeg] Running...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"[FFmpeg ERROR]\n{result.stderr}")
        raise RuntimeError(f"FFmpeg failed: {label}")
    return result


def get_duration(path: str) -> float:
    """Return duration of a media file in seconds."""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_format", path],
        capture_output=True, text=True
    )
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])


def prepare_clip(input_path: str, output_path: str,
                 start: float = 0, duration: Optional[float] = None):
    """
    Trim, scale to 1080x1920 (crop to fill, no black bars),
    set fps to 30, strip audio.
    """
    # Scale + crop to fill 9:16 without black bars
    vf = (
        f"fps={TIKTOK_FPS},"
        f"scale={TIKTOK_W}:{TIKTOK_H}:force_original_aspect_ratio=increase,"
        f"crop={TIKTOK_W}:{TIKTOK_H}"
    )

    cmd = ["ffmpeg", "-y"]
    cmd += ["-ss", str(start), "-i", input_path]
    if duration:
        cmd += ["-t", str(duration)]
    cmd += ["-vf", vf, "-an", "-c:v", "libx264", "-preset", "fast",
            "-crf", "23", output_path]
    run(cmd, f"prepare clip: {os.path.basename(input_path)}")


def concatenate_clips(clip_paths: list, output_path: str):
    """Concatenate prepared clips into one video (no audio)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt",
                                     delete=False) as f:
        for p in clip_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
        list_file = f.name

    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", list_file,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        output_path
    ]
    run(cmd, "concatenate clips")
    os.unlink(list_file)


def mix_audio(video_path: str, voiceover_path: str,
              music_path: Optional[str], output_path: str,
              music_volume: float = 0.15):
    """
    Mix voiceover + optional background music onto the video.
    Music is looped and ducked to music_volume (0–1).
    """
    video_dur = get_duration(video_path)

    if music_path:
        # Loop music to cover full video duration, lower its volume
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", voiceover_path,
            "-stream_loop", "-1", "-i", music_path,
            "-filter_complex",
            (
                f"[1:a]apad,atrim=0:{video_dur}[vo];"
                f"[2:a]volume={music_volume},apad,atrim=0:{video_dur}[bg];"
                f"[vo][bg]amix=inputs=2:duration=first[aout]"
            ),
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-shortest",
            output_path
        ]
    else:
        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-i", voiceover_path,
            "-filter_complex",
            f"[1:a]apad,atrim=0:{video_dur}[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-shortest",
            output_path
        ]
    run(cmd, "mix audio")


def burn_captions(video_path: str, srt_path: str, output_path: str,
                  font_size: int = 48, font_color: str = "white",
                  outline_color: str = "black"):
    """Burn .srt subtitles onto video using FFmpeg subtitles filter."""
    # Escape path for FFmpeg filter
    safe_srt = srt_path.replace("\\", "/").replace(":", "\\:")

    vf = (
        f"subtitles='{safe_srt}':"
        f"force_style='FontSize={font_size},"
        f"PrimaryColour=&H00FFFFFF,"
        f"OutlineColour=&H00000000,"
        f"Outline=2,"
        f"Bold=1,"
        f"Alignment=2,"
        f"MarginV=80'"
    )

    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "copy", output_path
    ]
    run(cmd, "burn captions")


def add_title_card(video_path: str, title: str, output_path: str,
                   duration: float = 2.0):
    """Prepend a black title card with centered text."""
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        title_clip = f.name

    # Create title card
    safe_title = title.replace("'", "\\'").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi",
        "-i", f"color=c=black:s={TIKTOK_W}x{TIKTOK_H}:r={TIKTOK_FPS}:d={duration}",
        "-vf",
        (
            f"drawtext=text='{safe_title}':"
            f"fontcolor=white:fontsize=72:x=(w-text_w)/2:y=(h-text_h)/2:"
            f"box=1:boxcolor=black@0.5:boxborderw=20"
        ),
        "-c:v", "libx264", "-preset", "fast", title_clip
    ]
    run(cmd, "create title card")

    # Concat title + video (video has audio, title does not — add silence)
    video_dur = get_duration(video_path)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(f"file '{os.path.abspath(title_clip)}'\n")
        f.write(f"file '{os.path.abspath(video_path)}'\n")
        list_file = f.name

    cmd2 = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", list_file,
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-shortest",
        output_path
    ]
    run(cmd2, "prepend title card")
    os.unlink(title_clip)
    os.unlink(list_file)
