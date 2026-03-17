#!/usr/bin/env python3
"""
🎙️ PODCAST CLIPPER - Auto Pipeline
Gabungan auto-subtitle-srt + AIclip

Pipeline:
  Video → Whisper (SRT) → Clip Detector → FFmpeg → Clips TikTok

Usage:
  python main.py video.mp4
  python main.py video.mp4 --clips 5 --mode ruthless
  python main.py video.mp4 --srt existing.srt  (skip transcription)
  python main.py --batch ./folder/              (batch mode)
"""

import argparse
import os
import sys
from pathlib import Path

from src.transcriber import Transcriber
from src.srt_parser import SRTParser
from src.clip_selector import ClipSelector
from src.scoring_engine import ScoringEngine
from src.quality_gates import QualityGates
from src.exporter import Exporter
from utils.logger import Logger

logger = Logger("PodcastClipper")


def run_pipeline(video_path: str, args):
    logger.banner(f"Processing: {os.path.basename(video_path)}")
    video_path = Path(video_path)
    output_dir = Path(args.output) / video_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    # ─────────────────────────────────────────
    # STEP 1: Transcribe (Whisper) → SRT
    # ─────────────────────────────────────────
    if args.srt:
        srt_path = Path(args.srt)
        logger.info(f"Using existing SRT: {srt_path}")
    else:
        logger.step(1, "Transcribing video dengan Whisper AI...")
        transcriber = Transcriber(model=args.model, language=args.language)
        srt_path = transcriber.transcribe(video_path, output_dir)
        logger.success(f"SRT saved: {srt_path}")

    # ─────────────────────────────────────────
    # STEP 2: Parse SRT → Segments
    # ─────────────────────────────────────────
    logger.step(2, "Parsing SRT file...")
    parser = SRTParser()
    segments = parser.parse(srt_path)
    logger.info(f"{len(segments)} segments parsed")

    # ─────────────────────────────────────────
    # STEP 3: Detect Candidate Clips
    # ─────────────────────────────────────────
    logger.step(3, "Mendeteksi candidate clip moments...")
    selector = ClipSelector(
        min_duration=args.min_duration,
        max_duration=args.max_duration
    )
    candidates = selector.find_candidates(segments)
    logger.info(f"{len(candidates)} candidate clips ditemukan")

    # ─────────────────────────────────────────
    # STEP 4: Scoring
    # ─────────────────────────────────────────
    logger.step(4, "Scoring setiap clip...")
    scorer = ScoringEngine()
    scored_clips = scorer.score_all(candidates)
    scored_clips.sort(key=lambda x: x['score'], reverse=True)

    # ─────────────────────────────────────────
    # STEP 5: Quality Gates
    # ─────────────────────────────────────────
    logger.step(5, "Running quality gates...")
    gates = QualityGates(
        ruthless_mode=args.mode == "ruthless",
        max_clips=args.clips
    )
    approved_clips = gates.filter(scored_clips)
    logger.success(f"{len(approved_clips)} clip APPROVED dari {len(scored_clips)} kandidat")

    if not approved_clips:
        logger.warning("Tidak ada clip yang lolos quality gate. Coba kurangi threshold.")
        return

    # ─────────────────────────────────────────
    # STEP 6: Export (FFmpeg Cut)
    # ─────────────────────────────────────────
    logger.step(6, "Cutting clips dengan FFmpeg...")
    exporter = Exporter(output_dir=output_dir)
    results = exporter.export_all(video_path, approved_clips)

    # ─────────────────────────────────────────
    # SUMMARY
    # ─────────────────────────────────────────
    logger.banner("HASIL AKHIR")
    for i, (clip, path) in enumerate(zip(approved_clips, results)):
        logger.success(
            f"Clip {i+1}: [{clip['start_time']} → {clip['end_time']}] "
            f"Score: {clip['score']:.2f} | {clip['dominant_type']} | {path}"
        )

    logger.info(f"\nOutput folder: {output_dir}")


def run_batch(folder: str, args):
    folder = Path(folder)
    videos = list(folder.glob("*.mp4")) + list(folder.glob("*.mkv")) + \
             list(folder.glob("*.mov")) + list(folder.glob("*.avi"))

    if not videos:
        logger.error("Tidak ada video ditemukan di folder!")
        return

    logger.banner(f"BATCH MODE: {len(videos)} video")
    for i, video in enumerate(videos):
        logger.info(f"\n[{i+1}/{len(videos)}] Processing: {video.name}")
        try:
            run_pipeline(str(video), args)
        except Exception as e:
            logger.error(f"Gagal proses {video.name}: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="🎙️ Podcast Clipper - Auto Video ke TikTok Clip",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    # Input
    parser.add_argument("input", nargs="?", help="Path video atau folder (batch mode)")
    parser.add_argument("--batch", action="store_true", help="Proses semua video dalam folder")
    parser.add_argument("--srt", help="Gunakan SRT yang sudah ada (skip transcription)")

    # Whisper settings
    parser.add_argument("--model", default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper model (default: base)")
    parser.add_argument("--language", default="id",
        help="Bahasa (id, en, auto) default: id")

    # Clip settings
    parser.add_argument("--clips", type=int, default=5, help="Max jumlah clip (default: 5)")
    parser.add_argument("--min-duration", type=int, default=25, help="Min durasi clip detik (default: 25)")
    parser.add_argument("--max-duration", type=int, default=90, help="Max durasi clip detik (default: 90)")
    parser.add_argument("--mode", choices=["normal", "ruthless"], default="normal",
        help="normal=lebih banyak clip, ruthless=hanya top terbaik (default: normal)")

    # Output
    parser.add_argument("--output", default="./output", help="Output folder (default: ./output)")

    args = parser.parse_args()

    if not args.input:
        parser.print_help()
        sys.exit(1)

    if args.batch:
        run_batch(args.input, args)
    else:
        run_pipeline(args.input, args)


if __name__ == "__main__":
    main()
