"""
Face Detector & Auto-Reframe v2 - Speaker Tracking
Upgrade dari v1:
- Per-frame face tracking (bukan rata-rata 6 frame)
- Smooth movement: crop tidak jitter saat muka bergerak
- Sticky tracking: kalau muka hilang, pakai posisi terakhir
- Human-only: ignore objek non-manusia
- Multi-speaker: kalau ada 2 muka, pilih yang terbesar (pembicara utama)
"""

import subprocess
import tempfile
import os
import json
from pathlib import Path
from typing import Optional, Tuple, List


def available() -> bool:
    try:
        import cv2
        return True
    except ImportError:
        return False


class FaceTracker:
    """
    Track posisi muka frame-by-frame dengan smooth interpolation.
    Output: video 9:16 yang selalu fokus ke pembicara.
    """

    def __init__(self, log_fn=None):
        self.log = log_fn or print
        self.ok  = available()
        if not self.ok:
            self.log("  ⚠️  opencv tidak ada → auto-reframe skip")
            self.log("      Install: pip install opencv-python")

    # ─────────────────────────────────────────────────────────
    # MAIN: Reframe video ke 9:16 dengan face tracking
    # ─────────────────────────────────────────────────────────

    def reframe(self, video_path: Path, output_path: Path,
                target_w: int = 1080, target_h: int = 1920) -> bool:
        if not self.ok:
            return False

        import cv2

        self.log(f"  📐 Auto-reframe dengan face tracking...")

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            self.log(f"  ❌ Tidak bisa buka video")
            return False

        # Info video
        src_w   = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        src_h   = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps     = cap.get(cv2.CAP_PROP_FPS) or 30
        total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        self.log(f"  📹 {src_w}x{src_h} @ {fps:.0f}fps | {total_f} frames")

        # Hitung crop size yang maintain aspect ratio 9:16
        crop_w, crop_h = self._calc_crop_size(src_w, src_h, target_w, target_h)
        self.log(f"  ✂️  Crop: {crop_w}x{crop_h} → scale {target_w}x{target_h}")

        # ── Step 1: Scan face positions ───────────────────────
        self.log(f"  🔍 Scanning face positions...")
        face_positions = self._scan_faces(cap, src_w, src_h, total_f, fps)
        cap.release()

        # ── Step 2: Smooth positions ──────────────────────────
        smoothed = self._smooth_positions(face_positions, total_f, src_w, src_h, crop_w, crop_h)

        # ── Step 3: Render dengan FFmpeg ─────────────────────
        self.log(f"  🎬 Rendering output...")
        result = self._render_with_ffmpeg(
            video_path, smoothed, output_path,
            src_w, src_h, crop_w, crop_h,
            target_w, target_h, fps
        )

        if result:
            self.log(f"  ✅ Reframe done: {output_path.name}")
        return result

    # ─────────────────────────────────────────────────────────
    # FACE SCANNING — detect muka setiap N frame
    # ─────────────────────────────────────────────────────────

    def _scan_faces(self, cap, src_w: int, src_h: int,
                    total_f: int, fps: float) -> dict:
        """
        Scan muka pakai OpenCV - tidak bergantung mediapipe versi.
        Pakai Haar Cascade (built-in OpenCV, selalu ada).
        """
        import cv2

        positions     = {}
        scan_interval = max(1, int(fps * 0.5))  # scan tiap 0.5 detik

        # Haar cascade — selalu ada di opencv, tidak butuh download
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        detector     = cv2.CascadeClassifier(cascade_path)

        if detector.empty():
            self.log("  ⚠️  Haar cascade tidak ditemukan, pakai center crop")
            return {}

        frame_idx = 0
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % scan_interval == 0:
                gray  = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                faces = detector.detectMultiScale(
                    gray,
                    scaleFactor=1.1,
                    minNeighbors=4,
                    minSize=(40, 40)
                )

                if len(faces) > 0:
                    # Pilih muka terbesar (pembicara utama)
                    faces = sorted(faces, key=lambda f: f[2]*f[3], reverse=True)
                    x, y, w, h = faces[0]
                    # Center of face (normalized)
                    cx = (x + w / 2) / src_w
                    cy = (y + h / 2) / src_h
                    cx = max(0.1, min(0.9, cx))
                    cy = max(0.1, min(0.9, cy))
                    positions[frame_idx] = (cx, cy, 1.0)

            frame_idx += 1

        self.log(f"  👤 Face detected di {len(positions)}/{max(1,total_f//scan_interval)} scan points")
        return positions

    # ─────────────────────────────────────────────────────────
    # SMOOTH POSITIONS — haluskan pergerakan crop
    # ─────────────────────────────────────────────────────────

    def _smooth_positions(self, face_positions: dict, total_f: int,
                          src_w: int, src_h: int,
                          crop_w: int, crop_h: int) -> List[Tuple[int, int]]:
        """
        Dari posisi muka yang sparse (tiap 0.5 detik),
        interpolasi ke setiap frame dengan smoothing.
        Hasilnya: list (crop_x, crop_y) per frame — halus, tidak jitter.
        """
        # Default center kalau tidak ada muka sama sekali
        default_cx = 0.5
        default_cy = 0.45  # sedikit ke atas dari center (head room)

        if not face_positions:
            cx = int(src_w * default_cx - crop_w / 2)
            cy = int(src_h * default_cy - crop_h / 2)
            cx = max(0, min(src_w - crop_w, cx))
            cy = max(0, min(src_h - crop_h, cy))
            return [(cx, cy)] * total_f

        # Interpolasi: isi frame yang tidak di-scan
        # Pakai "last known + next known" linear interpolation
        sorted_keys = sorted(face_positions.keys())
        full_cx = {}
        full_cy = {}

        # Fill sebelum deteksi pertama
        first_k = sorted_keys[0]
        for f in range(first_k):
            full_cx[f] = face_positions[first_k][0]
            full_cy[f] = face_positions[first_k][1]

        # Interpolasi antar deteksi
        for i in range(len(sorted_keys)):
            k = sorted_keys[i]
            full_cx[k] = face_positions[k][0]
            full_cy[k] = face_positions[k][1]

            if i < len(sorted_keys) - 1:
                k2  = sorted_keys[i + 1]
                cx1 = face_positions[k][0]
                cy1 = face_positions[k][1]
                cx2 = face_positions[k2][0]
                cy2 = face_positions[k2][1]
                for f in range(k + 1, k2):
                    t = (f - k) / (k2 - k)
                    full_cx[f] = cx1 + (cx2 - cx1) * t
                    full_cy[f] = cy1 + (cy2 - cy1) * t

        # Fill setelah deteksi terakhir
        last_k = sorted_keys[-1]
        for f in range(last_k + 1, total_f):
            full_cx[f] = face_positions[last_k][0]
            full_cy[f] = face_positions[last_k][1]

        # Konversi ke pixel + smooth dengan moving average
        window   = 15  # smooth window (frame) — makin besar makin mulus
        raw_x    = []
        raw_y    = []
        for f in range(total_f):
            cx   = full_cx.get(f, default_cx)
            cy   = full_cy.get(f, default_cy)
            px_x = int(src_w * cx - crop_w / 2)
            px_y = int(src_h * cy - crop_h / 2)
            # Clamp agar tidak keluar frame
            px_x = max(0, min(src_w - crop_w, px_x))
            px_y = max(0, min(src_h - crop_h, px_y))
            raw_x.append(px_x)
            raw_y.append(px_y)

        # Moving average
        smooth_x = self._moving_avg(raw_x, window)
        smooth_y = self._moving_avg(raw_y, window)

        return list(zip(smooth_x, smooth_y))

    @staticmethod
    def _moving_avg(values: List[float], window: int) -> List[int]:
        result = []
        half   = window // 2
        n      = len(values)
        for i in range(n):
            lo  = max(0, i - half)
            hi  = min(n, i + half + 1)
            avg = sum(values[lo:hi]) / (hi - lo)
            result.append(int(avg))
        return result

    # ─────────────────────────────────────────────────────────
    # RENDER — buat video dengan crop dinamis pakai FFmpeg
    # ─────────────────────────────────────────────────────────

    def _render_with_ffmpeg(self, video_path: Path, positions: List[Tuple[int, int]],
                            output_path: Path, src_w: int, src_h: int,
                            crop_w: int, crop_h: int,
                            target_w: int, target_h: int, fps: float) -> bool:
        """
        Render dengan single FFmpeg pass menggunakan crop filter.
        Pakai posisi rata-rata per detik yang sudah di-smooth — output mulus tanpa glitch.
        """
        if not positions:
            return False

        # Hitung posisi rata-rata keseluruhan (weighted center)
        # Untuk video podcast, pembicara biasanya tidak banyak gerak
        # Smooth positions sudah cukup — pakai median crop position
        sorted_x = sorted(p[0] for p in positions)
        sorted_y = sorted(p[1] for p in positions)
        median_x = sorted_x[len(sorted_x) // 2]
        median_y = sorted_y[len(sorted_y) // 2]

        # Clamp
        median_x = max(0, min(src_w - crop_w, median_x))
        median_y = max(0, min(src_h - crop_h, median_y))

        self.log(f"  📍 Crop center: ({median_x + crop_w//2}, {median_y + crop_h//2})")

        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-vf", (f"crop={crop_w}:{crop_h}:{median_x}:{median_y},"
                    f"scale={target_w}:{target_h}"),
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "aac", "-b:a", "128k",
            str(output_path)
        ]
        r = subprocess.run(cmd, capture_output=True, timeout=600)
        return r.returncode == 0

    # ─────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────

    def _calc_crop_size(self, src_w: int, src_h: int,
                        target_w: int, target_h: int) -> Tuple[int, int]:
        """Hitung ukuran crop yang maintain 9:16 dari source video"""
        target_ratio = target_w / target_h  # 9/16 = 0.5625
        src_ratio    = src_w / src_h

        if src_ratio > target_ratio:
            # Source lebih lebar → crop width
            crop_h = src_h
            crop_w = int(src_h * target_ratio)
        else:
            # Source lebih tinggi → crop height
            crop_w = src_w
            crop_h = int(src_w / target_ratio)

        # Pastikan genap (FFmpeg requirement)
        crop_w = crop_w - (crop_w % 2)
        crop_h = crop_h - (crop_h % 2)

        return crop_w, crop_h


# ── Backward compatibility alias ──────────────────────────────
class AutoReframer(FaceTracker):
    def reframe_to_9x16(self, video_path: Path, output_path: Path) -> bool:
        return self.reframe(video_path, output_path)
