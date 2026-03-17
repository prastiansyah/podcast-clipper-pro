"""
Thumbnail Generator - Pakai FFmpeg + Pillow (NO opencv required)
- Extract frame terbaik pakai FFmpeg
- Overlay hook text pakai Pillow
- Export JPG siap upload TikTok
"""
import subprocess
import tempfile
import os
import re
from pathlib import Path
from typing import Optional


def available() -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFont
        return True
    except ImportError:
        return False


class ThumbnailGenerator:
    def __init__(self, log_fn=None):
        self.log = log_fn or print
        self.ok  = available()
        if not self.ok:
            self.log("  ⚠️  Pillow tidak ada → thumbnail skip")
            self.log("      Install: py -3.11 -m pip install Pillow")

    def generate(self, video_path: Path, hook_text: str, output_path: Path) -> bool:
        """Generate thumbnail: best frame saja, tanpa text overlay"""
        try:
            self.log(f"  🖼️  Generating thumbnail...")

            frame_path = self._extract_frame(video_path)
            if not frame_path:
                self.log("  ⚠️  Gagal extract frame untuk thumbnail")
                return False

            import shutil
            shutil.copy(frame_path, str(output_path))

            try: os.remove(frame_path)
            except: pass

            self.log(f"  ✅ Thumbnail: {output_path.name}")
            return True

        except Exception as e:
            self.log(f"  ⚠️  Thumbnail error: {e}")
            return False

    # ─────────────────────────────────────────────────────────
    # FRAME EXTRACTION (FFmpeg only — no opencv)
    # ─────────────────────────────────────────────────────────

    def _extract_frame(self, video_path: Path) -> Optional[str]:
        """
        Ambil frame terbaik dari video pakai FFmpeg thumbnail filter.
        thumbnail=60 = pilih frame paling representatif dari 60 frame pertama.
        """
        tmp = tempfile.mktemp(suffix=".jpg")

        # Coba thumbnail filter (pilih frame terbaik)
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-vf", "thumbnail=60",
            "-frames:v", "1",
            "-q:v", "2",   # kualitas JPEG tinggi
            tmp
        ]
        r = subprocess.run(cmd, capture_output=True, timeout=30)
        if r.returncode == 0 and os.path.exists(tmp):
            return tmp

        # Fallback: ambil frame di detik ke-2
        cmd2 = [
            "ffmpeg", "-y",
            "-ss", "2",
            "-i", str(video_path),
            "-frames:v", "1",
            "-q:v", "2",
            tmp
        ]
        r2 = subprocess.run(cmd2, capture_output=True, timeout=30)
        return tmp if r2.returncode == 0 else None

    # ─────────────────────────────────────────────────────────
    # TEXT OVERLAY (Pillow)
    # ─────────────────────────────────────────────────────────

    def _overlay_text(self, frame_path: str, hook_text: str, output_path: Path) -> bool:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
        import textwrap

        img  = Image.open(frame_path).convert("RGB")
        W, H = img.size
        draw = ImageDraw.Draw(img)

        # ── Gradient overlay di bagian bawah ────────────────────
        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        grad_draw = ImageDraw.Draw(grad)
        grad_h = H // 2
        for y in range(grad_h):
            alpha = int(210 * (y / grad_h) ** 1.5)
            grad_draw.line([(0, H - grad_h + y), (W, H - grad_h + y)],
                           fill=(0, 0, 0, alpha))
        img = Image.alpha_composite(img.convert("RGBA"), grad).convert("RGB")
        draw = ImageDraw.Draw(img)

        # ── Font setup ───────────────────────────────────────────
        font_size  = max(28, W // 18)
        font_small = max(18, W // 28)

        def load_font(size):
            for name in ["arialbd.ttf", "arial.ttf", "DejaVuSans-Bold.ttf",
                         "DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]:
                try:
                    return ImageFont.truetype(name, size)
                except:
                    continue
            return ImageFont.load_default()

        font  = load_font(font_size)
        font2 = load_font(font_small)

        # ── Bersihkan hook text ──────────────────────────────────
        clean = hook_text.replace('...', '').strip()
        clean = re.sub(r'\s+', ' ', clean)

        # Wrap text — max ~22 karakter per baris untuk readability
        max_chars = max(16, W // font_size + 4)
        lines     = textwrap.wrap(clean[:120], width=max_chars)
        if not lines:
            lines = [clean[:50]]

        # ── Hitung posisi teks ───────────────────────────────────
        line_h    = font_size + 10
        total_h   = len(lines) * line_h
        y_start   = H - total_h - 45  # 45px dari bawah

        # ── Render setiap baris ──────────────────────────────────
        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            tw   = bbox[2] - bbox[0]
            x    = (W - tw) // 2
            y    = y_start + i * line_h

            # Outline tebal hitam (8 arah)
            for dx, dy in [(-3,-3),(3,-3),(-3,3),(3,3),
                           (0,-3),(0,3),(-3,0),(3,0)]:
                draw.text((x+dx, y+dy), line, font=font, fill=(0, 0, 0))

            # Teks utama putih
            draw.text((x, y), line, font=font, fill=(255, 255, 255))

        # ── Label hook kecil di atas teks ────────────────────────
        label = "🪝 HOOK"
        try:
            lb = draw.textbbox((0, 0), label, font=font2)
            lw = lb[2] - lb[0]
            draw.text(((W - lw) // 2, y_start - font_small - 8),
                      label, font=font2, fill=(196, 181, 253))
        except:
            pass

        img.save(str(output_path), "JPEG", quality=92)
        return True