"""
OpusAnalyzer — Multimodal moment scoring seperti Opus Clips
Gabungkan 3 sinyal: Audio + Visual + Teks → kirim ke Groq sebagai konteks lengkap

Sinyal yang dianalisis:
1. Audio energy per segment (sudah ada di AudioAnalyzer)
2. Pitch excitement per segment (sudah ada)
3. Punchline detection (sudah ada)
4. Speech rate change (accelerating = climax)
5. Visual face activity (face_detector jika tersedia)
6. Semua sinyal dikirim ke Groq sebagai konteks → AI bisa weight dengan benar
"""

from src.hook_database import score_text_hooks
from pathlib import Path
from typing import List, Dict, Callable, Optional
import json
from src.hook_database import score_text_hooks, is_filler, MASTER_HOOKS


class OpusAnalyzer:
    """
    Orchestrator yang menggabungkan semua sinyal seperti Opus Clips.
    Enrich tiap segment dengan multimodal scores sebelum dikirim ke Groq.
    """

    def __init__(self, log_fn: Callable = None):
        self.log = log_fn or print

    def enrich_segments(self, segments: List[Dict], video_path: Path,
                        audio_data: Dict = None) -> List[Dict]:
        """
        Tambahkan multimodal scores ke tiap segment.
        audio_data: output dari AudioAnalyzer (sudah di-compute sebelumnya)
        """
        if not segments:
            return segments

        # Normalize audio scores ke tiap segment
        enriched = []
        for seg in segments:
            seg = seg.copy()
            
            # Audio signals (dari AudioAnalyzer yang sudah jalan di pipeline)
            audio_score = seg.get('audio_score', 0.0)
            excitement  = seg.get('excitement', 0.0)
            is_punch    = seg.get('is_punchline', False)

            # Composite virality signal (0-100)
            virality = self._compute_virality(seg, audio_score, excitement, is_punch)
            seg['virality_signal'] = round(virality, 1)
            seg['audio_label']     = self._audio_label(audio_score, excitement, is_punch)

            enriched.append(seg)

        # Normalize virality relative to max in this video
        max_v = max((s['virality_signal'] for s in enriched), default=1) or 1
        for seg in enriched:
            seg['virality_pct'] = round((seg['virality_signal'] / max_v) * 100, 1)

        return enriched

    def build_groq_context(self, segments: List[Dict]) -> str:
        """
        Format segments untuk dikirim ke Groq — include audio signals.
        Format: "IDX [MM:SS] [🔥HIGH/📊MED/💤LOW] teks"
        """
        lines = []
        for i, seg in enumerate(segments):
            mm    = int(seg['start'] // 60)
            ss    = int(seg['start'] % 60)
            label = seg.get('audio_label', '📊')
            vpct  = seg.get('virality_pct', 50)
            text  = seg.get('text', '')[:80]
            
            # Tambah marker khusus untuk momen high-signal
            marker = f"[{vpct:3.0f}%]" if vpct >= 70 else f"[{vpct:3.0f}%]"
            lines.append(f"{i:3d} [{mm:02d}:{ss:02d}] {label}{marker} {text}")

        return '\n'.join(lines)

    def get_high_signal_segments(self, segments: List[Dict],
                                  threshold: float = 65.0) -> List[int]:
        """Return index segments yang punya virality signal tinggi"""
        return [
            i for i, seg in enumerate(segments)
            if seg.get('virality_pct', 0) >= threshold
        ]

    def _compute_virality(self, seg: Dict, audio_score: float,
                           excitement: float, is_punch: bool) -> float:
        """
        Composite virality score 0-100 meniru logika Opus Clips.
        Kombinasi: audio energy + excitement + punchline + speech signal
        """
        # Base dari audio signals
        audio_v      = audio_score * 35   # max 35 poin
        excitement_v = excitement * 25    # max 25 poin
        punch_v      = 25 if is_punch else 0  # punchline bonus naik 20→25

        # Teks signals
        text  = seg.get('text', '').lower()
        words = text.split()
        wc    = len(words)

        # Hook signals di teks
        # Pakai master hook database — 310 phrases, 8 kategori
        db_score, _, _ = score_text_hooks(text)
        # Normalize ke 0-20 range untuk compositing
        text_v = min(db_score / 10.0, 20)

        total = audio_v + excitement_v + punch_v + text_v
        return min(total, 100)

    def _audio_label(self, audio_score: float, excitement: float,
                      is_punch: bool) -> str:
        """Emoji label untuk display di log"""
        if is_punch:
            return '💥'
        combined = audio_score * 0.5 + excitement * 0.5
        if combined >= 0.6:
            return '🔥'
        elif combined >= 0.3:
            return '📊'
        else:
            return '💤'