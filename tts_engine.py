"""
Local TTS engine — no external APIs.
Priority: macOS 'say' > Coqui TTS > pyttsx3
"""

import os
import subprocess
import sys


def generate_voiceover(text: str, output_path: str, voice: str = "Samantha",
                       rate: int = 175) -> str:
    """
    Generate a voiceover from text using the best available local TTS.
    Returns the path to the generated audio file (.aiff or .wav).

    macOS built-in voices (high quality, no install needed):
      Samantha, Alex, Victoria, Tom, Karen, Daniel, Moira, Tessa
    """
    output_path = os.path.abspath(output_path)

    # Strategy 1: macOS 'say' command (best quality on Mac, zero install)
    if sys.platform == "darwin":
        # say outputs .aiff — convert to wav via ffmpeg if available
        aiff_path = output_path.replace(".wav", ".aiff").replace(".mp3", ".aiff")
        if not aiff_path.endswith(".aiff"):
            aiff_path = output_path + ".aiff"

        print(f"[TTS] Using macOS 'say' with voice: {voice}")
        result = subprocess.run(
            ["say", "-v", voice, "-r", str(rate), "-o", aiff_path, text],
            capture_output=True, text=True
        )
        if result.returncode == 0 and os.path.exists(aiff_path):
            # Try converting to wav with ffmpeg
            try:
                wav_path = aiff_path.replace(".aiff", ".wav")
                conv = subprocess.run(
                    ["ffmpeg", "-y", "-i", aiff_path, wav_path],
                    capture_output=True
                )
                if conv.returncode == 0:
                    os.remove(aiff_path)
                    print(f"[TTS] Voiceover saved to: {wav_path}")
                    return wav_path
            except FileNotFoundError:
                pass
            # ffmpeg not ready yet — return the .aiff, ffmpeg will handle it later
            print(f"[TTS] Voiceover saved to: {aiff_path}")
            return aiff_path
        print(f"[TTS] 'say' failed: {result.stderr}")

    # Strategy 2: Coqui TTS
    try:
        from TTS.api import TTS
        print("[TTS] Using Coqui TTS (high quality)...")
        tts = TTS(model_name="tts_models/en/ljspeech/tacotron2-DDC",
                  progress_bar=False)
        tts.tts_to_file(text=text, file_path=output_path)
        print(f"[TTS] Voiceover saved to: {output_path}")
        return output_path
    except ImportError:
        pass

    # Strategy 3: pyttsx3
    try:
        import pyttsx3
        print("[TTS] Using pyttsx3 (basic quality)...")
        engine = pyttsx3.init()
        engine.setProperty("rate", rate)
        wav_path = os.path.splitext(output_path)[0] + ".wav"
        engine.save_to_file(text, wav_path)
        engine.runAndWait()
        print(f"[TTS] Voiceover saved to: {wav_path}")
        return wav_path
    except ImportError:
        pass

    print("[TTS] ERROR: No TTS engine available.")
    sys.exit(1)


def list_macos_voices():
    """Print available macOS voices."""
    result = subprocess.run(["say", "-v", "?"], capture_output=True, text=True)
    for line in result.stdout.splitlines():
        if "en_" in line or "en-" in line:
            print(line)
