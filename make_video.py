"""
TikTok Video Creator — fully local, no external APIs.

Usage:
    python make_video.py --script "Your script here" [options]

    python make_video.py \
        --script "5 crazy facts about space" \
        --clips input/clips/clip1.mp4 input/clips/clip2.mp4 \
        --music input/music/background.mp3 \
        --title "Space Facts" \
        --output output/my_video.mp4
"""

import argparse
import os
import sys
import tempfile
import shutil
import glob

# Ensure project modules are importable regardless of cwd
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from video_engine import (
    prepare_clip, concatenate_clips, mix_audio,
    burn_captions, add_title_card, get_duration
)


def find_clips(clips_dir: str) -> list:
    """Auto-find video clips if no explicit list given."""
    exts = ["*.mp4", "*.mov", "*.avi", "*.mkv", "*.webm"]
    found = []
    for ext in exts:
        found.extend(glob.glob(os.path.join(clips_dir, ext)))
    return sorted(found)


def find_music(music_dir: str) -> str | None:
    """Auto-find first music file if none specified."""
    exts = ["*.mp3", "*.wav", "*.m4a", "*.aac"]
    for ext in exts:
        matches = glob.glob(os.path.join(music_dir, ext))
        if matches:
            return matches[0]
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Create a TikTok-ready video from clips + script"
    )
    parser.add_argument("--script", type=str,
                        help="Voiceover script text")
    parser.add_argument("--script-file", type=str,
                        help="Path to .txt file with the script")
    parser.add_argument("--clips", nargs="+",
                        help="Video clip paths (auto-detected from input/clips/ if omitted)")
    parser.add_argument("--music", type=str,
                        help="Background music path (auto-detected from input/music/ if omitted)")
    parser.add_argument("--music-volume", type=float, default=0.15,
                        help="Background music volume 0–1 (default: 0.15)")
    parser.add_argument("--title", type=str, default="",
                        help="Optional title card text at the start")
    parser.add_argument("--output", type=str, default="output/video.mp4",
                        help="Output file path (default: output/video.mp4)")
    parser.add_argument("--no-captions", action="store_true",
                        help="Skip caption generation")
    parser.add_argument("--no-voiceover", action="store_true",
                        help="Skip voiceover (use clips' original audio instead)")
    parser.add_argument("--clip-duration", type=float, default=None,
                        help="Trim each clip to this many seconds (default: use full clip)")
    parser.add_argument("--font-size", type=int, default=48,
                        help="Caption font size (default: 48)")

    args = parser.parse_args()

    # --- Resolve script ---
    script_text = None
    if args.script_file:
        with open(args.script_file, "r") as f:
            script_text = f.read().strip()
    elif args.script:
        script_text = args.script.strip()

    if not args.no_voiceover and not script_text:
        print("ERROR: Provide --script or --script-file (or use --no-voiceover).")
        sys.exit(1)

    # --- Resolve clips ---
    clips = args.clips
    if not clips:
        clips = find_clips(os.path.join(PROJECT_DIR, "input/clips"))
    if not clips:
        print("ERROR: No clips found. Put .mp4 files in input/clips/ or use --clips.")
        sys.exit(1)
    print(f"[Setup] Using {len(clips)} clip(s): {[os.path.basename(c) for c in clips]}")

    # --- Resolve music ---
    music = args.music
    if not music:
        music = find_music(os.path.join(PROJECT_DIR, "input/music"))
    if music:
        print(f"[Setup] Background music: {os.path.basename(music)}")
    else:
        print("[Setup] No background music found.")

    # --- Temp workspace ---
    work_dir = tempfile.mkdtemp(prefix="tiktok_")
    print(f"[Setup] Working directory: {work_dir}")

    try:
        output_path = args.output if os.path.isabs(args.output) else os.path.join(PROJECT_DIR, args.output)
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

        # Step 1: Prepare + resize each clip to 1080x1920
        print("\n--- Step 1: Preparing clips ---")
        prepared = []
        for i, clip in enumerate(clips):
            out = os.path.join(work_dir, f"clip_{i:03}.mp4")
            prepare_clip(clip, out, start=0, duration=args.clip_duration)
            prepared.append(out)

        # Step 2: Concatenate clips
        print("\n--- Step 2: Concatenating clips ---")
        concat_path = os.path.join(work_dir, "concat.mp4")
        if len(prepared) == 1:
            shutil.copy(prepared[0], concat_path)
        else:
            concatenate_clips(prepared, concat_path)

        total_duration = get_duration(concat_path)
        print(f"[Setup] Total video duration: {total_duration:.1f}s")

        current_video = concat_path

        # Step 3: Voiceover
        if not args.no_voiceover and script_text:
            print("\n--- Step 3: Generating voiceover ---")
            vo_path = os.path.join(work_dir, "voiceover.wav")
            from tts_engine import generate_voiceover
            vo_path = generate_voiceover(script_text, vo_path)

            mixed_path = os.path.join(work_dir, "with_audio.mp4")
            mix_audio(current_video, vo_path, music, mixed_path,
                      music_volume=args.music_volume)
            current_video = mixed_path

        elif music and args.no_voiceover:
            # Just add background music, no voiceover
            print("\n--- Step 3: Adding background music only ---")
            import subprocess
            dur = get_duration(current_video)
            mixed_path = os.path.join(work_dir, "with_audio.mp4")
            subprocess.run([
                "ffmpeg", "-y",
                "-i", current_video,
                "-stream_loop", "-1", "-i", music,
                "-filter_complex",
                f"[1:a]volume={args.music_volume},apad,atrim=0:{dur}[bg]",
                "-map", "0:v", "-map", "[bg]",
                "-c:v", "copy", "-c:a", "aac", "-shortest",
                mixed_path
            ], check=True, capture_output=True)
            current_video = mixed_path

        # Step 4: Captions
        if not args.no_captions and not args.no_voiceover and script_text:
            print("\n--- Step 4: Generating captions ---")
            # Find the audio source for Whisper
            if os.path.exists(os.path.join(work_dir, "voiceover.wav")):
                audio_for_whisper = os.path.join(work_dir, "voiceover.wav")
            else:
                audio_for_whisper = current_video

            srt_path = os.path.join(work_dir, "captions.srt")
            from caption_engine import generate_srt
            srt_result = generate_srt(audio_for_whisper, srt_path)

            if srt_result:
                captioned_path = os.path.join(work_dir, "captioned.mp4")
                burn_captions(current_video, srt_result, captioned_path,
                              font_size=args.font_size)
                current_video = captioned_path
            else:
                print("[Captions] Skipping — no captions generated.")

        # Step 5: Title card
        if args.title:
            print(f"\n--- Step 5: Adding title card: '{args.title}' ---")
            titled_path = os.path.join(work_dir, "titled.mp4")
            add_title_card(current_video, args.title, titled_path)
            current_video = titled_path

        # Step 6: Final export
        print("\n--- Step 6: Exporting final video ---")
        shutil.copy(current_video, output_path)
        print(f"\n✓ Done! Video saved to: {os.path.abspath(output_path)}")
        print(f"  Duration: {get_duration(output_path):.1f}s")
        print(f"  Format: 1080x1920 @ 30fps (TikTok ready)")

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
