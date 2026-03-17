"""
YouTube Downloader - pakai yt-dlp
Download video + subtitle sekaligus, kualitas maksimal.
Support cookies dari browser untuk bypass bot detection & rate limit.
"""
import subprocess
import sys
import os
import re
import threading
from pathlib import Path
from typing import Optional, Callable, Tuple


def yt_dlp_available() -> bool:
    try:
        import yt_dlp
        return True
    except ImportError:
        return False


def install_yt_dlp(log_fn=None):
    log = log_fn or print
    log("  📦 Installing yt-dlp...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "yt-dlp", "--quiet"],
            check=True, capture_output=True
        )
        log("  ✅ yt-dlp installed!")
        return True
    except Exception as e:
        log(f"  ❌ Gagal install yt-dlp: {e}")
        return False


# Browser yang didukung yt-dlp untuk ekstrak cookies
SUPPORTED_BROWSERS = ["chrome", "firefox", "edge", "brave", "opera", "safari"]


def detect_browsers() -> list:
    """Detect browser yang terinstall di sistem"""
    import platform
    found = []
    system = platform.system()

    checks = {
        "chrome": {
            "Windows": [
                Path.home() / "AppData/Local/Google/Chrome/User Data",
            ],
            "Darwin":  [Path.home() / "Library/Application Support/Google/Chrome"],
            "Linux":   [Path.home() / ".config/google-chrome"],
        },
        "firefox": {
            "Windows": [Path.home() / "AppData/Roaming/Mozilla/Firefox/Profiles"],
            "Darwin":  [Path.home() / "Library/Application Support/Firefox/Profiles"],
            "Linux":   [Path.home() / ".mozilla/firefox"],
        },
        "edge": {
            "Windows": [Path.home() / "AppData/Local/Microsoft/Edge/User Data"],
            "Darwin":  [Path.home() / "Library/Application Support/Microsoft Edge"],
            "Linux":   [Path.home() / ".config/microsoft-edge"],
        },
        "brave": {
            "Windows": [Path.home() / "AppData/Local/BraveSoftware/Brave-Browser/User Data"],
            "Darwin":  [Path.home() / "Library/Application Support/BraveSoftware/Brave-Browser"],
            "Linux":   [Path.home() / ".config/BraveSoftware/Brave-Browser"],
        },
        "opera": {
            "Windows": [Path.home() / "AppData/Roaming/Opera Software/Opera Stable"],
            "Darwin":  [Path.home() / "Library/Application Support/com.operasoftware.Opera"],
            "Linux":   [Path.home() / ".config/opera"],
        },
    }

    for browser, os_paths in checks.items():
        paths = os_paths.get(system, [])
        if any(p.exists() for p in paths):
            found.append(browser)

    return found


class YTDownloader:
    """
    Download video YouTube dengan kualitas tertinggi yang tersedia.
    Support: 720p, 1080p, 2K, 4K, Best Available
    Support cookies dari browser untuk bypass rate limit & bot detection.
    """

    QUALITY_MAP = {
        # Semua pakai "bestvideo+bestaudio/best" — quality dikontrol format_sort
        # Format filter string sering error "not available", format_sort lebih aman
        "best":  "bestvideo+bestaudio/best",
        "4k":    "bestvideo+bestaudio/best",
        "2k":    "bestvideo+bestaudio/best",
        "1080p": "bestvideo+bestaudio/best",
        "720p":  "bestvideo+bestaudio/best",
    }
    HEIGHT_MAP = {"720p": 720, "1080p": 1080, "2k": 1440, "4k": 2160, "best": 9999}

    def __init__(self, log_fn: Callable = None, progress_fn: Callable = None):
        self.log      = log_fn or print
        self.progress = progress_fn
        self._stop    = False

    def stop(self):
        self._stop = True

    def get_info(self, url: str, cookie_source: str = "none",
                 cookie_file: str = "") -> dict:
        """Ambil info video tanpa download"""
        if not yt_dlp_available():
            return {}
        try:
            import yt_dlp
            # get_info = hanya ambil metadata, JANGAN set format
            opts = {
                'quiet':         True,
                'no_warnings':   True,
                'skip_download': True,
                'ignoreerrors':  True,
            }
            self._apply_cookies(opts, cookie_source, cookie_file)

            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if not info:
                    return {}

                formats  = info.get('formats', [])
                heights  = sorted(set(
                    f.get('height', 0) for f in formats
                    if f.get('height') and f.get('vcodec', 'none') != 'none'
                ), reverse=True)

                return {
                    'title':        info.get('title', 'Unknown'),
                    'duration':     info.get('duration', 0),
                    'uploader':     info.get('uploader', ''),
                    'view_count':   info.get('view_count', 0),
                    'heights':      heights[:6],
                    'max_height':   heights[0] if heights else 1080,
                    'has_4k':       any(h >= 2160 for h in heights),
                    'has_2k':       any(h >= 1440 for h in heights),
                    'has_1080':     any(h >= 1080 for h in heights),
                    'thumbnail':    info.get('thumbnail', ''),
                }
        except Exception as e:
            import re as _re
            clean_err = _re.sub(r'\x1b\[[0-9;]*m', '', str(e))
            self.log(f"  ⚠️  Get info gagal: {clean_err}")
            return {}

    def download(self, url: str, output_dir: Path,
                 quality: str = "best",
                 lang: str = "id",
                 cookie_source: str = "none",
                 cookie_file: str = "") -> Tuple[Optional[Path], Optional[Path]]:
        """
        Download video + subtitle.
        cookie_source: "none" | "chrome" | "firefox" | "edge" | "brave" | "opera" | "file"
        cookie_file: path ke .txt cookies file (kalau cookie_source="file")
        Return: (video_path, srt_path)
        """
        if not yt_dlp_available():
            self.log("  ❌ yt-dlp tidak ada. Install: pip install yt-dlp")
            return None, None

        import yt_dlp

        output_dir.mkdir(parents=True, exist_ok=True)
        _max_h   = self.HEIGHT_MAP.get(quality, 1080)
        fmt      = self.QUALITY_MAP.get(quality, self.QUALITY_MAP["best"])
        out_tmpl = str(output_dir / "%(title).60s.%(ext)s")
        self._stop = False

        cookie_info = f" + cookies dari {cookie_source}" if cookie_source != "none" else ""
        self.log(f"  ⬇️  Downloading [{quality.upper()}]{cookie_info}...")

        def progress_hook(d):
            if self._stop:
                raise Exception("Download stopped by user")
            if d['status'] == 'downloading':
                pct   = d.get('_percent_str', '0%').strip().replace('%', '')
                speed = d.get('_speed_str', '').strip()
                eta   = d.get('_eta_str', '').strip()
                try:
                    pct_f = float(pct)
                    if self.progress:
                        self.progress(pct_f, speed, eta)
                    if int(pct_f) % 10 == 0:
                        self.log(f"  ⬇️  {pct}% | {speed} | ETA: {eta}")
                except:
                    pass
            elif d['status'] == 'finished':
                self.log(f"  ✅ Download selesai!")

        opts = {
            'format':              fmt,
            'format_sort':         [f'res:{_max_h}', 'ext:mp4:m4a', 'codec:h264:aac'],
            'outtmpl':             out_tmpl,
            'merge_output_format': 'mp4',
            'prefer_ffmpeg':       True,
            'progress_hooks':      [progress_hook],
            'quiet':               True,
            'no_warnings':         True,
            'noplaylist':          True,
            'writesubtitles':      True,
            'writeautomaticsub':   True,
            'subtitleslangs':      [lang, 'id', 'en'],
            'subtitlesformat':     'srt',
            'postprocessors': [{
                'key':    'FFmpegSubtitlesConvertor',
                'format': 'srt',
            }],
        }

        # Apply cookies
        self._apply_cookies(opts, cookie_source, cookie_file)

        import time as _t
        _dl_start = _t.time() - 1
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info(url, download=True)
        except Exception as e:
            err = str(e)
            if "stopped by user" in err:
                self.log("  ⏹  Download dihentikan")
            elif "429" in err or "rate" in err.lower():
                self.log("  ❌ Rate limited oleh YouTube!")
                self.log("  💡 Solusi: aktifkan Cookies dari browser di panel YouTube")
            elif "Sign in" in err or "bot" in err.lower():
                self.log("  ❌ YouTube minta login / deteksi bot!")
                self.log("  💡 Solusi: aktifkan Cookies dari browser di panel YouTube")
            else:
                self.log(f"  ❌ Download error: {err[:200]}")
            return None, None

        video_path = None
        srt_path   = None

        for f in sorted(output_dir.glob("*.mp4"),
                        key=lambda x: x.stat().st_mtime, reverse=True):
            if f.stat().st_mtime > _dl_start:
                video_path = f
                break
        if not video_path:
            candidates = sorted(output_dir.glob("*.mp4"),
                                 key=lambda x: x.stat().st_mtime, reverse=True)
            if candidates:
                video_path = candidates[0]

        for lang_try in [lang, 'id', 'en', '']:
            for pat in [f"*.{lang_try}.srt", f"*.{lang_try}-auto.srt",
                        f"*.{lang_try}-orig.srt", "*.srt"]:
                srts = sorted(output_dir.glob(pat),
                              key=lambda x: x.stat().st_mtime, reverse=True)
                if srts:
                    srt_path = srts[0]
                    break
            if srt_path:
                break

        if video_path:
            size_mb = video_path.stat().st_size / 1024 / 1024
            self.log(f"  📹 Video: {video_path.name} ({size_mb:.1f} MB)")
        if srt_path:
            self.log(f"  📄 SRT: {srt_path.name}")
        else:
            self.log("  ⚠️  Subtitle tidak tersedia")

        return video_path, srt_path

    def export_cookies_to_file(self, browser: str, output_path: Path) -> bool:
        """
        Export cookies dari browser ke file .txt format Netscape.
        User bisa simpan file ini dan pakai manual.
        """
        if not yt_dlp_available():
            return False
        try:
            import yt_dlp
            opts = {
                'quiet': True,
                'skip_download': True,
                'cookiesfrombrowser': (browser, None, None, None),
                'cookiefile': str(output_path),
            }
            # Test dengan URL YouTube
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info("https://www.youtube.com/watch?v=jNQXAC9IVRw",
                                 download=False)
            self.log(f"  ✅ Cookies exported: {output_path.name}")
            return True
        except Exception as e:
            self.log(f"  ❌ Export cookies gagal: {e}")
            return False

    # ─────────────────────────────────────────────────────────
    # INTERNAL: apply cookies ke opts dict
    # ─────────────────────────────────────────────────────────

    def _apply_cookies(self, opts: dict, source: str, cookie_file: str = ""):
        if source == "none" or not source:
            return
        if source == "file":
            if cookie_file and Path(cookie_file).exists():
                opts['cookiefile'] = cookie_file
                self.log(f"  🍪 Pakai cookies file: {Path(cookie_file).name}")
            else:
                self.log("  ⚠️  Cookie file tidak ditemukan, lanjut tanpa cookies")
        elif source in SUPPORTED_BROWSERS:
            opts['cookiesfrombrowser'] = (source, None, None, None)
            self.log(f"  🍪 Pakai cookies dari {source.capitalize()}")

import subprocess
import sys
import os
import re
import threading
from pathlib import Path
from typing import Optional, Callable, Tuple


def yt_dlp_available() -> bool:
    try:
        import yt_dlp
        return True
    except ImportError:
        return False


def install_yt_dlp(log_fn=None):
    log = log_fn or print
    log("  📦 Installing yt-dlp...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "yt-dlp", "--quiet"],
            check=True, capture_output=True
        )
        log("  ✅ yt-dlp installed!")
        return True
    except Exception as e:
        log(f"  ❌ Gagal install yt-dlp: {e}")
        return False