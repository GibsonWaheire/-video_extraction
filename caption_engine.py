"""
Caption engine using faster-whisper (local, no external APIs).
Transcribes audio and generates a .srt subtitle file.
"""

import os


def seconds_to_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def generate_srt(audio_path: str, srt_output_path: str,
                 model_size: str = "base") -> str:
    """
    Transcribe audio with faster-whisper (local) and write a .srt file.
    Returns path to the .srt file, or None on failure.

    model_size options: tiny, base, small, medium, large-v2
    (smaller = faster, larger = more accurate)
    """
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("[Captions] ERROR: faster-whisper not installed.")
        print("           Run: ./venv/bin/pip install faster-whisper")
        return None

    print(f"[Captions] Transcribing with faster-whisper '{model_size}' model (local)...")
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio_path, beam_size=5)

    print(f"[Captions] Detected language: {info.language} "
          f"(probability: {info.language_probability:.2f})")

    srt_segments = list(segments)
    if not srt_segments:
        print("[Captions] No speech detected.")
        return None

    with open(srt_output_path, "w", encoding="utf-8") as f:
        for i, seg in enumerate(srt_segments, start=1):
            start = seconds_to_srt_time(seg.start)
            end = seconds_to_srt_time(seg.end)
            text = seg.text.strip()
            f.write(f"{i}\n{start} --> {end}\n{text}\n\n")

    print(f"[Captions] SRT saved to: {srt_output_path}")
    return srt_output_path
