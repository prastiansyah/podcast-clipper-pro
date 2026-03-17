"""
Exporter - Auto-cut video clips menggunakan FFmpeg
Output per clip: video (.mp4) + subtitle (.srt) yang sudah di-trim & sinkron
"""

import subprocess
import json
import re
from pathlib import Path
from typing import List, Dict, Optional


class Exporter:
    def __init__(self, output_dir: Path):
        # Sanitize setiap komponen path supaya FFmpeg tidak error
        output_dir = Path(output_dir)
        safe_parts = []
        for part in output_dir.parts:
            # Jangan sanitize drive letter (C:\, D:\, /)
            if len(part) <= 3 and (part.endswith(':\\') or part == '/'):
                safe_parts.append(part)
            else:
                safe_parts.append(self._sanitize_output_dir_part(part))
        self.output_dir = Path(*safe_parts) if safe_parts else output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _sanitize_output_dir_part(name: str) -> str:
        import unicodedata, re
        name = unicodedata.normalize('NFKD', name)
        name = name.encode('ascii', 'ignore').decode('ascii')
        name = re.sub(r'[\\/:*?"<>|]', '_', name)
        name = re.sub(r'[^\w\s._-]', '', name)
        name = re.sub(r'\s+', '_', name).strip('_. ')
        return name[:80] if name else 'clips' 

    def export_all(self, video_path: Path, clips: List[Dict],
                   source_srt: Optional[Path] = None) -> List[str]:
        self._check_ffmpeg()
        results = []

        source_segments = []
        if source_srt and Path(source_srt).exists():
            source_segments = self._parse_srt(source_srt)

        for i, clip in enumerate(clips, 1):
            base     = self._base_name(video_path, i, clip)
            mp4_path = self.output_dir / f"{base}.mp4"
            srt_path = self.output_dir / f"{base}.srt"

            # ── Cari keyframe aktual sebelum timestamp yg diminta ──
            actual_start = self._find_keyframe_before(video_path, clip['start'])
            actual_end   = clip['end']
            actual_dur   = actual_end - actual_start

            print(f"  Clip {i}: requested={clip['start']:.3f}s, "
                  f"keyframe={actual_start:.3f}s, "
                  f"drift={clip['start']-actual_start:.3f}s")

            # ── Cut video dari keyframe aktual ──
            success = self._cut_clip(video_path, actual_start, actual_dur, mp4_path)
            if success:
                results.append(str(mp4_path))
                print(f"  ✅ Clip {i} video : {mp4_path.name}")
            else:
                results.append(None)
                print(f"  ❌ Clip {i} video gagal")
                continue

            # ── Generate SRT dari actual_start (BUKAN clip['start']) ──
            if source_segments:
                self._generate_clip_srt(actual_start, actual_end, source_segments, srt_path)
            else:
                self._generate_simple_srt(clip, actual_dur, srt_path)
            print(f"  ✅ Clip {i} SRT   : {srt_path.name}")

        self._save_manifest(clips, results, video_path)
        return results

    # ─────────────────────────────────────────────────────────
    # KEYFRAME DETECTION
    # ─────────────────────────────────────────────────────────

    def _find_keyframe_before(self, video_path: Path, timestamp: float) -> float:
        """
        Pakai ffprobe untuk cari keyframe terakhir sebelum timestamp.
        Ini yang FFmpeg pakai sebagai start point saat -c copy.
        """
        search_from = max(0.0, timestamp - 8.0)
        cmd = [
            "ffprobe", "-v", "quiet",
            "-select_streams", "v",
            "-read_intervals", f"{search_from}%{timestamp + 0.5}",
            "-show_entries", "packet=pts_time,flags",
            "-of", "csv",
            str(video_path)
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            last_kf = timestamp  # fallback
            for line in result.stdout.splitlines():
                parts = line.strip().split(',')
                # Format: packet,pts_time,flags  (flags berisi 'K' jika keyframe)
                if len(parts) >= 3:
                    try:
                        pts   = float(parts[1])
                        flags = parts[2]
                        if 'K' in flags and pts <= timestamp:
                            last_kf = pts
                    except (ValueError, IndexError):
                        continue
            return last_kf
        except Exception:
            return timestamp  # fallback ke original jika ffprobe gagal

    # ─────────────────────────────────────────────────────────
    # VIDEO CUT
    # ─────────────────────────────────────────────────────────

    def _cut_clip(self, video_path: Path, actual_start: float,
                  duration: float, output_path: Path) -> bool:
        """
        Cut dari actual_start (keyframe).
        Pakai re-encode ringan supaya PTS di-reset ke 0 — wajib untuk sync subtitle.
        -c copy mempertahankan PTS original (misal 01:23:45) yang bikin subtitle desync.
        """
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{actual_start:.3f}",
            "-i", str(video_path),
            "-t", f"{duration:.3f}",
            # Re-encode ringan: CRF 18 hampir lossless, preset fast = cepat
            # Ini WAJIB supaya PTS output mulai dari 0 (bukan dari jam 01:23:45)
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "aac", "-b:a", "192k",
            str(output_path)
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return r.returncode == 0
        except subprocess.TimeoutExpired:
            print(f"  ⚠️ Timeout!")
            return False
        except FileNotFoundError:
            raise RuntimeError("FFmpeg tidak ditemukan!")

    # ─────────────────────────────────────────────────────────
    # SRT GENERATION
    # ─────────────────────────────────────────────────────────

    # ─────────────────────────────────────────────────────────
    # SRT GENERATION — TikTok Style (max 4 kata per baris)
    # ─────────────────────────────────────────────────────────

    MAX_WORDS_PER_LINE = 4   # max kata per subtitle baris
    MAX_CHARS_PER_LINE = 28  # max karakter per baris

    def _generate_clip_srt(self, actual_start: float, actual_end: float,
                           source_segments: List[Dict], srt_path: Path):
        """
        Trim + split SRT jadi TikTok-style:
        - Max 4 kata per baris
        - Timing proporsional dari durasi segment asli
        - Tidak numpuk di CapCut
        """
        # Kumpulkan segment dalam range clip
        matching = []
        for seg in source_segments:
            if seg['end'] <= actual_start or seg['start'] >= actual_end:
                continue
            s = max(seg['start'], actual_start) - actual_start
            e = min(seg['end'],   actual_end)   - actual_start
            if e > s and seg['text'].strip():
                matching.append({'start': s, 'end': e, 'text': seg['text'].strip()})

        # Split setiap segment jadi chunk kecil (max 4 kata)
        tiktok_lines = []
        for seg in matching:
            chunks = self._split_to_chunks(seg['text'], seg['start'], seg['end'])
            tiktok_lines.extend(chunks)

        # Tulis SRT
        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, line in enumerate(tiktok_lines, 1):
                f.write(f"{i}\n")
                f.write(f"{self._fmt(line['start'])} --> {self._fmt(line['end'])}\n")
                f.write(f"{line['text']}\n\n")

    def _split_to_chunks(self, text: str, start: float, end: float) -> List[Dict]:
        """
        Bagi teks jadi chunk kecil dengan timing proporsional.
        Setiap chunk max MAX_WORDS_PER_LINE kata.
        """
        words    = text.split()
        duration = end - start
        if not words or duration <= 0:
            return []

        # Bagi jadi chunks
        chunks     = []
        chunk_size = self.MAX_WORDS_PER_LINE
        word_groups = [words[i:i+chunk_size] for i in range(0, len(words), chunk_size)]

        if not word_groups:
            return []

        # Waktu per kata (proporsional)
        time_per_word = duration / len(words)
        word_idx      = 0

        for group in word_groups:
            chunk_start = start + word_idx * time_per_word
            chunk_end   = start + (word_idx + len(group)) * time_per_word
            # Slight gap antar subtitle (50ms) biar lebih crisp
            if chunks:
                gap = 0.05
                chunks[-1]['end'] = min(chunks[-1]['end'], chunk_start - gap)
            chunks.append({
                'start': chunk_start,
                'end':   chunk_end,
                'text':  ' '.join(group)
            })
            word_idx += len(group)

        return chunks

    def _generate_simple_srt(self, clip: Dict, actual_dur: float, srt_path: Path):
        """Fallback SRT dari text clip jika tidak ada source SRT"""
        words  = clip['text'].strip().split()
        if not words:
            return
        # Gunakan chunk 4 kata juga
        chunk_size  = self.MAX_WORDS_PER_LINE
        groups      = [words[i:i+chunk_size] for i in range(0, len(words), chunk_size)]
        tpc         = actual_dur / len(groups)
        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, group in enumerate(groups):
                t_s = i * tpc
                t_e = (i + 1) * tpc - 0.05
                f.write(f"{i+1}\n")
                f.write(f"{self._fmt(t_s)} --> {self._fmt(t_e)}\n")
                f.write(f"{' '.join(group)}\n\n")

    # ─────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────

    @staticmethod
    def _base_name(video_path: Path, index: int, clip: Dict) -> str:
        import re
        import unicodedata

        # Prioritas: hook yang sudah direwrite AI > hook_text > hook_preview > teks awal
        hook = (
            clip.get('hook_rewritten', '') or
            clip.get('hook_text', '')      or
            clip.get('ai_title', '')       or
            clip.get('hook_preview', '')   or
            clip.get('text', '')
        )

        # Ambil max 8 kata pertama (lebih panjang dari sebelumnya biar deskriptif)
        hook_words = hook.replace('...', '').replace('"', '').strip().split()[:8]
        hook_slug  = '_'.join(hook_words) if hook_words else 'clip'

        # Normalize unicode → ASCII
        hook_slug = unicodedata.normalize('NFKD', hook_slug)
        hook_slug = hook_slug.encode('ascii', 'ignore').decode('ascii')

        # Bersihkan karakter non-alphanumeric
        hook_slug = re.sub(r'[^\w\s-]', '', hook_slug)
        hook_slug = re.sub(r'\s+', '_', hook_slug).strip('_')
        hook_slug = re.sub(r'_+', '_', hook_slug)
        hook_slug = hook_slug[:50]  # max 50 karakter (judul AI bisa panjang)
        if not hook_slug:
            hook_slug = 'clip'

        # Timestamp singkat: mm-ss
        start_sec = int(clip.get('start', 0))
        mm = start_sec // 60
        ss = start_sec % 60
        ts = f"{mm:02d}-{ss:02d}"
        return f"{hook_slug}_{ts}"

    @staticmethod
    def _sanitize_path_component(name: str) -> str:
        """
        Bersihkan nama folder/file dari karakter yang bikin FFmpeg error.
        Dipakai untuk sanitize output_dir yang berasal dari judul video YouTube.
        """
        import unicodedata
        # Normalize unicode → ASCII
        name = unicodedata.normalize('NFKD', name)
        name = name.encode('ascii', 'ignore').decode('ascii')
        # Hapus karakter Windows-forbidden: \ / : * ? " < > |
        name = re.sub(r'[\\/:*?"<>|]', '_', name)
        # Hapus karakter spesial lain yang bikin FFmpeg bingung
        name = re.sub(r'[^\w\s._-]', '', name)
        # Collaps whitespace dan trim
        name = re.sub(r'\s+', '_', name).strip('_. ')
        return name[:80] if name else 'clips' 

    @staticmethod
    def _fmt(seconds: float) -> str:
        seconds = max(0.0, seconds)
        h  = int(seconds // 3600)
        m  = int((seconds % 3600) // 60)
        s  = int(seconds % 60)
        ms = int(round((seconds % 1) * 1000))
        if ms >= 1000:
            ms = 999
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    @staticmethod
    def _parse_srt(srt_path: Path) -> List[Dict]:
        with open(srt_path, 'r', encoding='utf-8') as f:
            content = f.read()
        segments = []
        for block in re.split(r'\n\n+', content.strip()):
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue
            m = re.match(
                r'(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})',
                lines[1]
            )
            if not m:
                continue
            def to_sec(ts):
                h, mi, s = ts.replace(',', '.').split(':')
                return int(h) * 3600 + int(mi) * 60 + float(s)
            text = ' '.join(lines[2:]).strip()
            if text:
                segments.append({
                    'start': to_sec(m.group(1)),
                    'end':   to_sec(m.group(2)),
                    'text':  text
                })
        return segments

    def _save_manifest(self, clips: List[Dict], results: List[str], video_path: Path):
        manifest = {'source_video': str(video_path), 'total_clips': len(clips), 'clips': []}
        for clip, path in zip(clips, results):
            base = Path(path).stem if path else None
            manifest['clips'].append({
                'video_file': path,
                'srt_file':   str(Path(path).parent / f"{base}.srt") if path else None,
                'start_time': clip.get('start_time', '00:00:00,000'),
                'end_time':   clip.get('end_time',   '00:00:00,000'),
                'duration_seconds': clip.get('duration_seconds', int(clip.get('duration', 0))),
                'score': clip.get('score', 0),
                'dominant_type': clip.get('dominant_type', 'unknown'),
            })
        out = self.output_dir / "manifest.json"
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        print(f"\n  📄 Manifest: {out}")

    @staticmethod
    def _check_ffmpeg():
        try:
            subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=5)
        except FileNotFoundError:
            raise RuntimeError(
                "FFmpeg tidak ditemukan!\n"
                "Windows : https://ffmpeg.org/download.html\n"
                "Mac     : brew install ffmpeg\n"
                "Linux   : sudo apt install ffmpeg"
            )