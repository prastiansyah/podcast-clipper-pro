"""
SRT Syncer v2 - Pure FFmpeg, Zero pip install
Fix timing mismatch antara YouTube SRT dan video.

Cara kerja:
1. ffmpeg silencedetect → dapat semua titik awal speech dari audio
2. Bandingkan dengan timestamp pertama di SRT
3. Hitung offset rata-rata → shift semua timestamp SRT
4. Output SRT baru yang sudah fix

Keunggulan: tidak butuh webrtcvad, pyaudio, atau C++ Build Tools.
FFmpeg sudah pasti ada karena dipakai di seluruh pipeline.
"""

import subprocess
import re
import json
from pathlib import Path
from typing import Optional, Callable, List, Tuple


def ffsubsync_available() -> bool:
    """Selalu False — kita tidak pakai ffsubsync lagi"""
    return False


def install_ffsubsync(log_fn=None) -> bool:
    """Tidak perlu install apapun — pakai FFmpeg yang sudah ada"""
    log = log_fn or print
    log("  ✅ Pakai FFmpeg built-in syncer (zero install!)")
    return True


class SRTSyncer:
    """
    Auto-sync SRT ke video menggunakan FFmpeg silencedetect.
    Pure FFmpeg — tidak butuh library Python tambahan.
    """

    def __init__(self, log_fn: Callable = None):
        self.log = log_fn or print

    def sync(self, srt_path: Path, video_path: Path,
             output_path: Optional[Path] = None) -> Optional[Path]:
        """
        Sync SRT ke video.
        Return path SRT yang sudah di-sync, atau srt_path original kalau gagal.
        """
        if not srt_path.exists():
            self.log(f"  ❌ SRT tidak ditemukan: {srt_path}")
            return srt_path

        if not video_path.exists():
            self.log(f"  ❌ Video tidak ditemukan: {video_path}")
            return srt_path

        if output_path is None:
            output_path = srt_path.parent / f"{srt_path.stem}_synced.srt"

        self.log("  🔄 Syncing SRT ke audio (FFmpeg)...")

        try:
            # Step 1: Detect speech onset dari audio video
            speech_times = self._detect_speech_onsets(video_path)
            if not speech_times:
                self.log("  ⚠️  Tidak bisa detect speech dari audio, skip sync")
                return srt_path

            # Step 2: Parse SRT timestamps
            srt_entries = self._parse_srt(srt_path)
            if not srt_entries:
                self.log("  ⚠️  SRT kosong, skip sync")
                return srt_path

            # Step 3: Hitung offset terbaik
            offset = self._calculate_offset(speech_times, srt_entries)
            self.log(f"  📐 Calculated offset: {offset:+.3f}s")

            if abs(offset) < 0.1:
                self.log("  ✅ SRT sudah sinkron (offset < 0.1s), tidak perlu sync")
                return srt_path

            if abs(offset) > 120:
                self.log(f"  ⚠️  Offset terlalu besar ({offset:.1f}s), skip sync")
                return srt_path

            # Step 4: Apply offset ke semua timestamp
            synced = self._apply_offset(srt_entries, offset)

            # Step 5: Write output SRT
            self._write_srt(synced, output_path)

            direction = "maju" if offset > 0 else "mundur"
            self.log(f"  ✅ Sync done! Offset: {abs(offset):.3f}s {direction}")
            return output_path

        except Exception as e:
            self.log(f"  ⚠️  Sync error: {e} — pakai SRT original")
            return srt_path

    # ─────────────────────────────────────────────────────────
    # STEP 1: Detect speech onset dari audio via ffmpeg
    # ─────────────────────────────────────────────────────────

    def _detect_speech_onsets(self, video_path: Path,
                               max_duration: float = 300) -> List[float]:
        """
        Pakai ffmpeg silencedetect untuk cari kapan speech mulai.
        Return list waktu (detik) awal setiap segmen speech.
        """
        try:
            # ffmpeg silencedetect: cari silence lalu inverse = speech
            cmd = [
                "ffmpeg", "-i", str(video_path),
                "-t", str(max_duration),    # cukup analisis 5 menit pertama
                "-af", "silencedetect=noise=-35dB:duration=0.3",
                "-f", "null", "-",
            ]
            result = subprocess.run(
                cmd, capture_output=True, text=True,
                timeout=60, encoding="utf-8", errors="replace"
            )
            output = result.stderr  # ffmpeg output ke stderr

            # Parse silence_end = awal speech setelah silence
            speech_times = []
            for line in output.split("\n"):
                # silence_end = kapan silence berakhir = speech mulai
                m = re.search(r"silence_end:\s*([\d.]+)", line)
                if m:
                    t = float(m.group(1))
                    speech_times.append(t)

            # Tambah t=0 kalau video langsung mulai dengan speech
            if not speech_times or speech_times[0] > 5.0:
                # Cek apakah ada suara di awal
                speech_times.insert(0, 0.0)

            return speech_times[:50]  # max 50 titik sudah cukup

        except subprocess.TimeoutExpired:
            self.log("  ⚠️  ffmpeg timeout saat detect speech")
            return []
        except Exception as e:
            self.log(f"  ⚠️  ffmpeg error: {e}")
            return []

    # ─────────────────────────────────────────────────────────
    # STEP 2: Parse SRT
    # ─────────────────────────────────────────────────────────

    def _parse_srt(self, srt_path: Path) -> List[dict]:
        """Parse SRT file ke list of {index, start, end, text}"""
        entries = []
        try:
            content = srt_path.read_text(encoding="utf-8", errors="replace")
            blocks  = re.split(r"\n\n+", content.strip())

            for block in blocks:
                lines = block.strip().split("\n")
                if len(lines) < 2:
                    continue

                # Cari baris timestamp
                ts_line = None
                ts_idx  = 0
                for i, line in enumerate(lines):
                    if "-->" in line:
                        ts_line = line
                        ts_idx  = i
                        break

                if not ts_line:
                    continue

                start, end = self._parse_ts_line(ts_line)
                if start is None:
                    continue

                text = "\n".join(lines[ts_idx+1:]).strip()
                idx  = lines[0].strip() if ts_idx > 0 else str(len(entries)+1)

                entries.append({
                    "index": idx,
                    "start": start,
                    "end":   end,
                    "text":  text,
                })

        except Exception as e:
            self.log(f"  ⚠️  Parse SRT error: {e}")

        return entries

    def _parse_ts_line(self, line: str) -> Tuple[Optional[float], Optional[float]]:
        """Parse '00:01:23,456 --> 00:01:25,789' ke (start_sec, end_sec)"""
        m = re.match(
            r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)",
            line.strip()
        )
        if not m:
            return None, None

        g = m.groups()
        start = int(g[0])*3600 + int(g[1])*60 + int(g[2]) + int(g[3])/1000
        end   = int(g[4])*3600 + int(g[5])*60 + int(g[6]) + int(g[7])/1000
        return start, end

    # ─────────────────────────────────────────────────────────
    # STEP 3: Hitung offset optimal
    # ─────────────────────────────────────────────────────────

    def _calculate_offset(self, speech_times: List[float],
                           srt_entries: List[dict]) -> float:
        """
        Cari offset terbaik dengan cross-correlation sederhana.
        
        Cara: untuk setiap speech onset dari audio, cari SRT entry
        yang paling dekat. Offset = rata-rata selisihnya.
        """
        srt_starts = [e["start"] for e in srt_entries[:30]]
        if not srt_starts or not speech_times:
            return 0.0

        offsets = []

        # Untuk setiap speech onset dari audio,
        # cari SRT timestamp yang paling dekat
        for audio_t in speech_times[:20]:
            best_diff = None
            for srt_t in srt_starts:
                diff = audio_t - srt_t
                if best_diff is None or abs(diff) < abs(best_diff):
                    best_diff = diff
            if best_diff is not None and abs(best_diff) < 30:
                offsets.append(best_diff)

        if not offsets:
            return 0.0

        # Ambil median untuk robustness terhadap outlier
        offsets.sort()
        median_offset = offsets[len(offsets)//2]

        # Verifikasi: hitung berapa banyak entry yang "cocok" dengan offset ini
        # (dalam window ±1 detik)
        good_matches = 0
        for audio_t in speech_times[:20]:
            for srt_t in srt_starts:
                if abs((audio_t - srt_t) - median_offset) < 1.0:
                    good_matches += 1
                    break

        match_rate = good_matches / min(len(speech_times), 20)
        self.log(f"  📊 Match rate: {match_rate:.0%} | Candidates: {len(offsets)}")

        # Kalau match rate terlalu rendah, offset mungkin salah
        if match_rate < 0.2:
            self.log("  ⚠️  Match rate rendah, coba offset 0")
            return 0.0

        return round(median_offset, 3)

    # ─────────────────────────────────────────────────────────
    # STEP 4 & 5: Apply offset dan write SRT
    # ─────────────────────────────────────────────────────────

    def _apply_offset(self, entries: List[dict], offset: float) -> List[dict]:
        """Shift semua timestamp SRT dengan offset (detik)"""
        result = []
        for e in entries:
            new_start = max(0.0, e["start"] + offset)
            new_end   = max(new_start + 0.1, e["end"] + offset)
            result.append({
                **e,
                "start": new_start,
                "end":   new_end,
            })
        return result

    def _write_srt(self, entries: List[dict], output_path: Path):
        """Write list of entries ke file SRT"""
        lines = []
        for i, e in enumerate(entries, 1):
            lines.append(str(i))
            lines.append(f"{self._sec_to_srt(e['start'])} --> {self._sec_to_srt(e['end'])}")
            lines.append(e["text"])
            lines.append("")
        output_path.write_text("\n".join(lines), encoding="utf-8")

    @staticmethod
    def _sec_to_srt(sec: float) -> str:
        """Convert detik ke format SRT: 00:00:00,000"""
        ms  = int(round((sec % 1) * 1000))
        s   = int(sec)
        m, s = divmod(s, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def validate_sync(self, original_srt: Path, synced_srt: Path) -> dict:
        """Bandingkan SRT original vs synced"""
        try:
            orig   = self._parse_srt(original_srt)
            synced = self._parse_srt(synced_srt)
            if not orig or not synced:
                return {}

            n       = min(len(orig), len(synced), 20)
            offsets = [synced[i]["start"] - orig[i]["start"] for i in range(n)]
            avg     = sum(offsets) / len(offsets)
            mx      = max(abs(o) for o in offsets)

            return {
                "avg_offset_sec":    round(avg, 3),
                "max_offset_sec":    round(mx, 3),
                "direction":         "maju" if avg > 0 else "mundur",
                "segments_compared": n,
                "quality":           "good" if mx < 2.0 else "check" if mx < 5.0 else "poor",
            }
        except:
            return {}
