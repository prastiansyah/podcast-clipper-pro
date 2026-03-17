"""
Groq Whisper Transcriber
- 10x lebih cepat dari local Whisper
- Tidak perlu download 2.88GB model
- Gratis: 4,000,000 detik audio/hari
"""

import json
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from typing import Callable, Optional
import datetime

GROQ_AUDIO_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODEL     = "whisper-large-v3-turbo"

UA_HEADERS = {
    "Authorization": "",  # diisi saat call
    "User-Agent":    "curl/8.5.0",
    "Accept":        "*/*",
}

# Counter usage harian — simpan di file lokal
USAGE_FILE = Path(__file__).parent.parent / ".groq_usage.json"


def _load_usage() -> dict:
    today = datetime.date.today().isoformat()
    try:
        data = json.loads(USAGE_FILE.read_text())
        if data.get("date") != today:
            return {"date": today, "seconds": 0}
        return data
    except:
        return {"date": today, "seconds": 0}


def _save_usage(seconds_used: float):
    usage = _load_usage()
    usage["seconds"] = usage.get("seconds", 0) + seconds_used
    USAGE_FILE.write_text(json.dumps(usage), encoding="utf-8")


def get_daily_usage() -> dict:
    """Return usage info hari ini"""
    usage   = _load_usage()
    used    = usage.get("seconds", 0)
    limit   = 4_000_000
    pct     = (used / limit) * 100
    remain  = limit - used
    warn    = pct >= 80
    return {
        "used_seconds":      used,
        "used_hours":        used / 3600,
        "limit_seconds":     limit,
        "remaining_seconds": remain,
        "remaining_hours":   remain / 3600,
        "percent":           pct,
        "warning":           warn,
        "date":              usage.get("date"),
    }


class GroqTranscriber:
    """
    Transcribe audio/video pakai Groq Whisper API.
    Output: SRT file (sama format dengan local Whisper)
    """

    def __init__(self, api_key: str, language: str = "id", log_fn: Callable = None):
        self.api_key  = api_key.strip()
        self.language = language
        self.log      = log_fn or print

    def available(self) -> bool:
        return bool(self.api_key) and self.api_key.startswith("gsk_")

    def transcribe(self, video_path: Path, output_dir: Path) -> Optional[Path]:
        """
        Transcribe video → SRT file
        Returns path ke SRT atau None kalau gagal
        """
        if not self.available():
            return None

        # Cek usage harian
        usage = get_daily_usage()
        if usage["warning"]:
            self.log(
                f"  ⚠️  Groq Whisper sudah dipakai {usage['percent']:.1f}% hari ini "
                f"({usage['used_hours']:.1f} jam dari 1111 jam limit)",
                kind="warning"
            )

        self.log("  🚀 Groq Whisper — transkripsi cloud (10x lebih cepat)...", kind="info")

        # Extract audio dulu pakai ffmpeg — compress agresif supaya kecil
        audio_path = output_dir / f"{video_path.stem}_audio.m4a"
        try:
            import subprocess
            subprocess.run([
                "ffmpeg", "-y", "-i", str(video_path),
                "-vn", "-acodec", "aac", "-b:a", "32k", "-ac", "1",  # mono 32k — kecil tapi cukup untuk speech
                str(audio_path)
            ], capture_output=True, check=True)
            size_kb = audio_path.stat().st_size // 1024
            self.log(f"  🎵 Audio extracted: {size_kb}KB", kind="info")
        except Exception as e:
            self.log(f"  ❌ ffmpeg error: {e}", kind="error")
            return None

        # Groq limit 25MB — kalau lebih, split jadi chunks
        MAX_SIZE = 15 * 1024 * 1024  # 15MB — lebih aman untuk koneksi tidak stabil
        file_size = audio_path.stat().st_size

        try:
            if file_size <= MAX_SIZE:
                # File kecil — langsung kirim
                srt_content = self._call_groq_whisper(audio_path)
            else:
                # File besar — split per chunk ~20 menit
                self.log(f"  ✂️  File besar ({file_size//1024//1024}MB), split jadi chunks...", kind="info")
                srt_content = self._transcribe_chunked(audio_path, output_dir, video_path.stem)

            if not srt_content:
                return None

            # Simpan SRT
            srt_path = output_dir / f"{video_path.stem}.srt"
            srt_path.write_text(srt_content, encoding="utf-8")

            # Update usage counter
            try:
                duration = self._get_audio_duration(audio_path)
                _save_usage(duration)
                usage_after = get_daily_usage()
                self.log(
                    f"  📊 Groq usage hari ini: {usage_after['used_hours']:.1f} jam "
                    f"({usage_after['percent']:.1f}% dari limit harian)",
                    kind="info"
                )
                if usage_after["warning"]:
                    self.log(
                        f"  ⚠️  WARNING: Sudah pakai >80% limit! "
                        f"Sisa {usage_after['remaining_hours']:.0f} jam",
                        kind="warning"
                    )
            except:
                pass

            # Cleanup audio temp
            try: audio_path.unlink()
            except: pass

            self.log(f"  ✅ Groq Whisper selesai! SRT: {srt_path.name}", kind="success")
            return srt_path

        except Exception as e:
            import traceback
            self.log(f"  ❌ Groq Whisper error: {e}", kind="error")
            self.log(f"  🔍 Detail: {traceback.format_exc()[-300:]}", kind="error")
            # Cleanup
            try: audio_path.unlink()
            except: pass
            return None

    def _transcribe_chunked(self, audio_path: Path, output_dir: Path, stem: str) -> Optional[str]:
        """Split audio jadi chunks ~20 menit, transcribe tiap chunk, gabungkan SRT"""
        import subprocess

        # Ambil durasi total
        total_dur = self._get_audio_duration(audio_path)
        if total_dur <= 0:
            return None

        chunk_dur = 600   # 10 menit per chunk — lebih aman untuk koneksi unstable
        n_chunks  = int(total_dur // chunk_dur) + 1
        self.log(f"  ✂️  {total_dur/60:.0f} menit → {n_chunks} chunks @ 20 menit", kind="info")

        all_segments = []
        for ci in range(n_chunks):
            t_start = ci * chunk_dur
            if t_start >= total_dur:
                break

            chunk_path = output_dir / f"{stem}_chunk{ci}.mp3"
            try:
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(audio_path),
                    "-ss", str(t_start), "-t", str(chunk_dur),
                    "-ar", "16000", "-ac", "1", "-q:a", "5", str(chunk_path)
                ], capture_output=True, check=True)

                pct = int((ci / n_chunks) * 100)
                self.log(
                    f"  📤 Chunk {ci+1}/{n_chunks} — "
                    f"{t_start//60:.0f}-{min((t_start+chunk_dur)//60, total_dur//60):.0f} menit "
                    f"[{'█' * (pct//10)}{'░' * (10 - pct//10)}] {pct}%",
                    kind="info"
                )
                srt_chunk = self._call_groq_whisper(chunk_path, time_offset=t_start)

                if srt_chunk:
                    all_segments.append(srt_chunk)
                    self.log(f"  ✅ Chunk {ci+1}/{n_chunks} selesai", kind="success")
                else:
                    self.log(f"  ⚠️  Chunk {ci+1}/{n_chunks} kosong — skip", kind="warning")

                try: chunk_path.unlink()
                except: pass

            except Exception as e:
                self.log(f"  ❌ Chunk {ci+1}/{n_chunks} gagal: {e}", kind="error")
                try: chunk_path.unlink()
                except: pass

        if not all_segments:
            return None

        # Gabungkan semua SRT chunks, re-number index
        combined = []
        idx = 1
        for chunk_srt in all_segments:
            for block in chunk_srt.strip().split("\n\n"):
                if block.strip():
                    lines = block.strip().split("\n")
                    if len(lines) >= 2:
                        # Skip nomor lama, pakai idx baru
                        combined.append(f"{idx}\n" + "\n".join(lines[1:] if lines[0].isdigit() else lines))
                        idx += 1

        return "\n\n".join(combined)

    def _call_groq_whisper(self, audio_path: Path, time_offset: float = 0.0) -> Optional[str]:
        """Upload audio ke Groq, dapat SRT"""
        audio_data = audio_path.read_bytes()
        filename   = audio_path.name

        # Build multipart form data
        boundary = "----GroqBoundary7MA4YWxkTrZu0gW"
        lang_part = self.language if self.language != "auto" else ""

        parts = []
        # model
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="model"\r\n\r\n'
            f"{GROQ_MODEL}\r\n"
        )
        # response_format = verbose_json (dapat timestamps)
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="response_format"\r\n\r\n'
            f"verbose_json\r\n"
        )
        # timestamp_granularities — minta word-level timing
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="timestamp_granularities[]"\r\n\r\n'
            f"word\r\n"
        )
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="timestamp_granularities[]"\r\n\r\n'
            f"segment\r\n"
        )
        # language
        if lang_part:
            parts.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="language"\r\n\r\n'
                f"{lang_part}\r\n"
            )

        body = "".join(parts).encode("utf-8")
        # file
        file_header = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: audio/m4a\r\n\r\n"
        ).encode("utf-8")
        body = body + file_header + audio_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

        req = urllib.request.Request(
            GROQ_AUDIO_URL,
            data    = body,
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type":  f"multipart/form-data; boundary={boundary}",
                "User-Agent":    "curl/8.5.0",
                "Accept":        "*/*",
            },
            method = "POST",
        )

        self.log("  ⏳ Uploading & transcribing via Groq...", kind="info")
        # Retry 3x kalau SSL error atau timeout
        last_err = None
        for _attempt in range(3):
            try:
                with urllib.request.urlopen(req, timeout=300) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                last_err = None
                break
            except Exception as _e:
                last_err = _e
                err_msg = str(_e)
                if _attempt < 2:
                    import time as _time
                    wait = (_attempt + 1) * 5
                    self.log(f"  ⚠️  Upload error (attempt {_attempt+1}/3): {err_msg[:60]}", kind="warning")
                    self.log(f"  🔄 Retry dalam {wait}s...", kind="info")
                    _time.sleep(wait)
                    # Rebuild request untuk retry (urllib request tidak bisa di-reuse)
                    req = urllib.request.Request(
                        GROQ_AUDIO_URL,
                        data    = body,
                        headers = {
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type":  f"multipart/form-data; boundary={boundary}",
                            "User-Agent":    "curl/8.5.0",
                            "Accept":        "*/*",
                        },
                        method = "POST",
                    )
        if last_err:
            raise last_err

        # Convert verbose_json → SRT
        segments = data.get("segments", [])
        if not segments:
            text = data.get("text", "")
            if text:
                t0 = self._fmt_time(time_offset)
                t1 = self._fmt_time(time_offset + 60)
                return f"1\n{t0} --> {t1}\n{text}\n"
            return None

        return self._segments_to_srt(segments, time_offset)

    def _segments_to_srt(self, segments: list, time_offset: float = 0.0) -> str:
        """Convert Groq segments ke SRT. Embed word timestamps di baris ke-3 kalau ada."""
        srt_lines = []
        for i, seg in enumerate(segments, 1):
            start = seg.get("start", 0) + time_offset
            end   = seg.get("end",   0) + time_offset
            text  = seg.get("text", "").strip()
            if not text:
                continue

            # Embed word-level timestamps kalau tersedia
            words = seg.get("words", [])
            if words:
                import json as _json
                word_data = []
                for w in words:
                    word_data.append({
                        "word":  w.get("word", "").strip(),
                        "start": round(w.get("start", start) + time_offset, 3),
                        "end":   round(w.get("end",   end)   + time_offset, 3),
                    })
                # Simpan di baris ke-3 SRT sebagai JSON (diawali ##)
                word_json = "##" + _json.dumps(word_data, ensure_ascii=False)
                srt_lines.append(
                    f"{i}\n"
                    f"{self._fmt_time(start)} --> {self._fmt_time(end)}\n"
                    f"{text}\n"
                    f"{word_json}\n"
                )
            else:
                srt_lines.append(
                    f"{i}\n"
                    f"{self._fmt_time(start)} --> {self._fmt_time(end)}\n"
                    f"{text}\n"
                )
        return "\n".join(srt_lines)

    @staticmethod
    def _fmt_time(seconds: float) -> str:
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    @staticmethod
    def _get_audio_duration(audio_path: Path) -> float:
        try:
            import subprocess
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-print_format", "json",
                 "-show_format", str(audio_path)],
                capture_output=True
            )
            data = json.loads(result.stdout.decode('utf-8','replace'))
            return float(data["format"]["duration"])
        except:
            return 0.0