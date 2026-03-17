"""
Subtitle Highlighter — TikTok-style per-kata highlight
Fitur:
1. Auto-detect kata penting (virality patterns)
2. Highlight 1 kata per frame beda warna (karaoke-style)
3. Warna berbeda per speaker (jika ada info speaker)

Convert SRT → ASS (Advanced SubStation Alpha) yang support per-kata styling
"""

import re
from pathlib import Path
from typing import List, Dict, Optional

# ── Kata-kata yang auto di-highlight ────────────────────────────────────────
AUTO_HIGHLIGHT_WORDS = {
    # Confessions / emosional
    "jujur", "serius", "beneran", "kaget", "gila", "gilak", "gokil",
    "ngeri", "gak nyangka", "nggak nyangka", "parah",
    # Numbers / facts
    "persen", "juta", "miliar", "ribu", "pertama", "kedua", "ketiga",
    # Hook words
    "rahasia", "ternyata", "faktanya", "buktinya", "sebenarnya",
    "kenapa", "gimana", "akhirnya", "terbukti",
    # Strong emotions
    "sedih", "senang", "takut", "marah", "bangga", "malu", "kecewa",
    "sukses", "gagal", "bangkrut", "kaya", "miskin",
    # Action
    "berhenti", "mulai", "ubah", "pindah", "resign", "keluar", "masuk",
}

# ── Warna speaker (untuk multi-speaker mode) ────────────────────────────────
SPEAKER_COLORS = [
    "&H00FFFFFF",   # Speaker 0 — putih
    "&H0000FFFF",   # Speaker 1 — kuning
    "&H00FF9900",   # Speaker 2 — oranye
    "&H0000FF7F",   # Speaker 3 — hijau muda
    "&H00FF69B4",   # Speaker 4 — pink
]

HIGHLIGHT_COLOR  = "&H0000FFFF"   # kuning — kata penting
HIGHLIGHT2_COLOR = "&H0000AAFF"   # oranye — angka/statistik


class SubtitleHighlighter:
    def __init__(self, log_fn=None):
        self.log = log_fn or print

    def convert_srt_to_ass(self, srt_path: Path, ass_path: Path,
                           style: str = "tiktok_bold",
                           highlight_mode: str = "auto",
                           speaker_colors: bool = False) -> bool:
        """
        Convert SRT ke ASS dengan per-kata highlight.
        
        highlight_mode:
          "auto"     → auto-detect kata penting dari AUTO_HIGHLIGHT_WORDS
          "karaoke"  → highlight 1 kata aktif beda warna saat diucapkan
          "none"     → tidak ada highlight, hanya convert format
        """
        try:
            segments = self._parse_srt(srt_path)
            if not segments:
                return False

            ass_content = self._build_ass(segments, style, highlight_mode, speaker_colors)
            ass_path.write_text(ass_content, encoding="utf-8")
            self.log(f"  💬 ASS generated: {ass_path.name} ({len(segments)} lines)")
            return True

        except Exception as e:
            self.log(f"  ⚠️  Highlight convert error: {e}")
            return False

    def _build_ass(self, segments: List[Dict], style: str,
                   highlight_mode: str, speaker_colors: bool) -> str:

        # ASS header + styles
        header = self._ass_header(style)

        events = []
        for seg in segments:
            text    = seg["text"]
            start   = self._sec_to_ass(seg["start"])
            end     = self._sec_to_ass(seg["end"])
            speaker = seg.get("speaker", 0)

            # Choose base color
            if speaker_colors and speaker < len(SPEAKER_COLORS):
                base_color = SPEAKER_COLORS[speaker]
            else:
                base_color = "&H00FFFFFF"

            # Apply highlight
            if highlight_mode == "auto":
                styled_text = self._apply_auto_highlight(text, base_color)
            elif highlight_mode == "karaoke":
                styled_text = self._apply_karaoke(text, seg["start"], seg["end"], base_color)
            else:
                styled_text = self._apply_color(text, base_color)

            events.append(
                f"Dialogue: 0,{start},{end},Default,,0,0,0,,{styled_text}"
            )

        return header + "\n".join(events) + "\n"

    def _apply_auto_highlight(self, text: str, base_color: str) -> str:
        """
        Highlight kata-kata penting dengan warna kuning.
        Sisanya warna base (putih atau warna speaker).
        """
        words = text.split()
        result = []
        for word in words:
            clean = re.sub(r'[^\w]', '', word.lower())
            is_number = bool(re.search(r'\d+', word))

            if clean in AUTO_HIGHLIGHT_WORDS:
                # Kata penting → kuning bold
                result.append(
                    f"{{\\c{HIGHLIGHT_COLOR}\\b1}}{word}{{\\c{base_color}\\b0}}"
                )
            elif is_number:
                # Angka → oranye
                result.append(
                    f"{{\\c{HIGHLIGHT2_COLOR}\\b1}}{word}{{\\c{base_color}\\b0}}"
                )
            else:
                result.append(word)

        return " ".join(result)

    def _apply_karaoke(self, text: str, start: float, end: float,
                       base_color: str) -> str:
        """
        Karaoke-style: 1 kata highlight per timing.
        Setiap kata muncul highlight saat diucapkan.
        """
        words = text.split()
        if not words:
            return text

        dur_total  = end - start
        time_per_w = dur_total / len(words)  # detik per kata
        result     = []

        for i, word in enumerate(words):
            clean   = re.sub(r'[^\w]', '', word.lower())
            cs      = int(time_per_w * 100)  # centiseconds
            is_imp  = clean in AUTO_HIGHLIGHT_WORDS

            if is_imp:
                result.append(f"{{\\k{cs}\\c{HIGHLIGHT_COLOR}\\b1}}{word}{{\\b0}}")
            else:
                result.append(f"{{\\k{cs}}}{word}")

        return " ".join(result)

    def _apply_color(self, text: str, color: str) -> str:
        return f"{{\\c{color}}}{text}"

    def _ass_header(self, style: str) -> str:
        styles_map = {
            "tiktok_bold": dict(fontsize=18, bold=-1,
                                primary="&H00FFFFFF", outline="&H00000000",
                                marginv=120, outline_w=4),
            "tiktok_yellow": dict(fontsize=18, bold=-1,
                                  primary="&H0000FFFF", outline="&H00000000",
                                  marginv=120, outline_w=4),
            "tiktok_pop": dict(fontsize=17, bold=-1,
                               primary="&H00FFFFFF", outline="&H00000000",
                               marginv=120, outline_w=1),
        }
        s = styles_map.get(style, styles_map["tiktok_bold"])
        bold_val = -1 if s.get("bold", -1) else 0

        return f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
Collisions: Normal

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{s['fontsize']},{s['primary']},&H000000FF,{s['outline']},&H00000000,{bold_val},0,0,0,100,100,0,0,1,{s['outline_w']},2,2,10,10,{s['marginv']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def _parse_srt(self, srt_path: Path) -> List[Dict]:
        content = srt_path.read_text(encoding="utf-8", errors="ignore")
        segments = []
        for block in re.split(r'\n\s*\n', content.strip()):
            lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
            if len(lines) < 2:
                continue
            ts = next((l for l in lines if '-->' in l), None)
            if not ts:
                continue
            parts   = ts.split('-->')
            start   = self._ts_to_sec(parts[0].strip())
            end     = self._ts_to_sec(parts[1].strip())
            text    = ' '.join(l for l in lines if '-->' not in l and not l.isdigit())
            # Try detect speaker tag like "[Speaker 1]" or "(Host)"
            speaker = 0
            m = re.match(r'^\[(\w+\s*\d*)\]|^\((\w+)\)', text)
            if m:
                tag  = (m.group(1) or m.group(2)).lower()
                text = text[m.end():].strip()
                # Map speaker name to index
                if "1" in tag or "host" in tag:
                    speaker = 0
                elif "2" in tag or "guest" in tag:
                    speaker = 1
                else:
                    speaker = 2
            if text:
                segments.append({"start": start, "end": end,
                                 "text": text, "speaker": speaker})
        return segments

    @staticmethod
    def _ts_to_sec(ts: str) -> float:
        ts = ts.replace(',', '.').strip()
        parts = ts.split(':')
        try:
            if len(parts) == 3:
                return float(parts[0])*3600 + float(parts[1])*60 + float(parts[2])
        except:
            pass
        return 0.0

    @staticmethod
    def _sec_to_ass(s: float) -> str:
        h  = int(s // 3600)
        m  = int((s % 3600) // 60)
        sc = int(s % 60)
        cs = int((s % 1) * 100)
        return f"{h}:{m:02d}:{sc:02d}.{cs:02d}"