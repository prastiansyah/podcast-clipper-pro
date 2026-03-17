"""
Karaoke Subtitle Renderer v2 — ASS-based (FAST)
================================================
Render karaoke subtitle via ASS format + FFmpeg subtitles filter.
- Kata aktif = KUNING + bold
- Kata sudah lewat = putih redup
- Kata berikutnya = abu-abu
- Emoji otomatis dari 1796 trigger words

Pendekatan ASS jauh lebih cepat dari PNG overlay:
- Tidak ada PNG frame generation
- Satu pass FFmpeg saja
- ~10-30 detik per clip vs ~10-16 menit sebelumnya
"""

import os, re, subprocess, tempfile
from pathlib import Path
from typing import List, Dict, Optional, Tuple

from src.emoji_triggers import detect_emoji, detect_emoji_for_word
try:
    from src.emoji_triggers_en import detect_emoji_for_word_en
except ImportError:
    detect_emoji_for_word_en = None


# ══════════════════════════════════════════════════════════════════════════════
# STYLE CONFIG
# ══════════════════════════════════════════════════════════════════════════════

KARAOKE_STYLES = {
    "default": dict(
        fontsize       = 18,         # ASS font size (point)
        fontname       = "Arial",
        active_color   = "&H0000FFFF",   # kuning (ASS: &HAABBGGRR)
        spoken_color   = "&H00C8C8C8",   # putih redup
        upcoming_color = "&H00787878",   # abu
        outline_color  = "&H00000000",   # hitam
        shadow_color   = "&H80000000",
        outline        = 2,
        shadow         = 1,
        margin_v       = 40,         # margin dari bawah (pixel)
        bold           = True,
    ),
    "bold_pop": dict(
        fontsize       = 22,
        fontname       = "Arial",
        active_color   = "&H0000F0FF",   # kuning terang
        spoken_color   = "&H00FFFFFF",   # putih penuh
        upcoming_color = "&H00969696",
        outline_color  = "&H00000000",
        shadow_color   = "&H90000000",
        outline        = 3,
        shadow         = 2,
        margin_v       = 40,
        bold           = True,
    ),
    "minimal": dict(
        fontsize       = 16,
        fontname       = "Arial",
        active_color   = "&H0000FFFF",
        spoken_color   = "&H00DCDCDC",
        upcoming_color = "&H00646464",
        outline_color  = "&H00000000",
        shadow_color   = "&H60000000",
        outline        = 1,
        shadow         = 1,
        margin_v       = 40,
        bold           = False,
    ),
}


def _safe_tmp_dir() -> Path:
    for base in ["C:\\tmp\\karaoke", "D:\\tmp\\karaoke", tempfile.gettempdir()]:
        try:
            p = Path(base)
            p.mkdir(parents=True, exist_ok=True)
            return p
        except:
            continue
    return Path(tempfile.mkdtemp())


def _ts(seconds: float) -> str:
    """Convert seconds → ASS timestamp H:MM:SS.cc"""
    h  = int(seconds // 3600)
    m  = int((seconds % 3600) // 60)
    s  = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _parse_srt(srt_path: Path) -> List[Dict]:
    """Parse SRT → list of segments dengan per-word timing.
    Kalau ada ## JSON word timestamps (dari Groq word-level), pakai itu.
    Kalau tidak, bagi rata per kata (fallback).
    """
    import json as _json
    content = Path(srt_path).read_text(encoding="utf-8", errors="ignore")
    segments = []

    for block in re.split(r'\n\s*\n', content.strip()):
        lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
        ts_line = next((l for l in lines if '-->' in l), None)
        if not ts_line:
            continue

        def ts2s(t):
            t = t.strip().replace(',', '.')
            p = t.split(':')
            try:
                return float(p[0])*3600 + float(p[1])*60 + float(p[2])
            except:
                return 0.0

        pts = ts_line.split('-->')
        t0  = ts2s(pts[0])
        t1  = ts2s(pts[1])

        # Cek apakah ada ## word timing JSON
        word_json_line = next((l for l in lines if l.startswith('##')), None)
        text_lines = [l for l in lines if '-->' not in l
                      and not l.strip().isdigit()
                      and not l.startswith('##')]
        text = ' '.join(text_lines).strip()
        if not text:
            continue

        if word_json_line:
            # Pakai word timestamps dari Groq — akurat sync!
            try:
                word_timings = _json.loads(word_json_line[2:])
                # Pastikan format benar
                word_timings = [
                    {'word': w['word'], 'start': float(w['start']), 'end': float(w['end'])}
                    for w in word_timings if w.get('word')
                ]
            except:
                word_timings = None
        else:
            word_timings = None

        if not word_timings:
            # Fallback: bagi rata
            words = text.split()
            if not words:
                continue
            dur = max((t1 - t0) / len(words), 0.05)
            word_timings = [
                {'word': w, 'start': round(t0 + i*dur, 3), 'end': round(min(t0 + (i+1)*dur, t1), 3)}
                for i, w in enumerate(words)
            ]

        segments.append({'start': t0, 'end': t1, 'text': text, 'words': word_timings})

    return segments


def _escape_ass(text: str) -> str:
    """Escape karakter spesial untuk ASS."""
    text = text.replace('\\', '\\\\')
    text = text.replace('{', '\\{').replace('}', '\\}')
    return text


def _build_ass(segments: List[Dict], style: Dict,
               video_w: int, video_h: int,
               y_position_pct: float,
               emoji_above: bool,
               margin_v_px: int = None) -> str:
    """
    Build ASS subtitle file dengan karaoke per-word coloring.
    Setiap kata aktif = kuning, sisanya putih/abu.
    Emoji muncul sebagai teks di atas/bawah kalimat.
    """
    bold_val   = "-1" if style['bold'] else "0"
    margin_v   = style['margin_v']

    # margin_v ASS = jarak dari bawah dalam pixel
    if margin_v_px is not None:
        margin_v = max(10, margin_v_px)
    else:
        # y_position_pct: 0.0=atas, 1.0=bawah → 0.82 = 18% dari bawah
        margin_v = int(video_h * (1.0 - y_position_pct))
        margin_v = max(20, margin_v)

    ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {video_w}
PlayResY: {video_h}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style['fontname']},{style['fontsize']},{style['active_color']},{style['upcoming_color']},{style['outline_color']},{style['shadow_color']},{bold_val},0,0,0,100,100,0,0,1,{style['outline']},{style['shadow']},2,10,10,{margin_v},1
Style: Spoken,{style['fontname']},{style['fontsize']},{style['spoken_color']},{style['upcoming_color']},{style['outline_color']},{style['shadow_color']},{bold_val},0,0,0,100,100,0,0,1,{style['outline']},{style['shadow']},2,10,10,{margin_v},1
Style: Upcoming,{style['fontname']},{style['fontsize']},{style['upcoming_color']},{style['upcoming_color']},{style['outline_color']},{style['shadow_color']},0,0,0,0,100,100,0,0,1,{style['outline']},{style['shadow']},2,10,10,{margin_v},1
Style: Emoji,{style['fontname']},{int(style['fontsize']*1.5)},&H00FFFFFF,&H00FFFFFF,{style['outline_color']},{style['shadow_color']},0,0,0,0,100,100,0,0,1,1,1,2,10,10,{margin_v + int(style['fontsize']*2.5)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    # Shortcut warna dari style
    c_active   = style['active_color']
    c_spoken   = style['spoken_color']
    c_upcoming = style['upcoming_color']
    fs_base    = style['fontsize']
    fs_big     = int(fs_base * 1.2)

    dialogue_lines = []

    for seg in segments:
        words     = seg['words']
        seg_text  = seg['text']
        n_words   = len(words)

        # Untuk tiap kata yang aktif, buat satu dialogue line
        for wi, word_data in enumerate(words):
            ws = word_data['start']
            we = word_data['end']

            # Build inline ASS colored text
            # Kata sebelumnya = spoken color, aktif = active color, berikutnya = upcoming
            parts = []
            for j, w in enumerate(words):
                escaped = _escape_ass(w['word'])
                if j < wi:
                    # Sudah diucapkan
                    parts.append("{\\c" + c_spoken + "\\b1}" + escaped)
                elif j == wi:
                    parts.append("{\\c" + c_active + "\\b1\\fs" + str(fs_big) + "}" + escaped + "{\\fs" + str(fs_base) + "}")
                else:
                    # Belum diucapkan
                    parts.append("{\\c" + c_upcoming + "\\b0}" + escaped)

            line_text = " ".join(parts)

            dialogue_lines.append(
                f"Dialogue: 0,{_ts(ws)},{_ts(we)},Default,,0,0,0,,{line_text}"
            )

            # Emoji — muncul selama kata aktif
            if language == "en" and detect_emoji_for_word_en:
                emoji = detect_emoji_for_word_en(word_data['word'], seg_text)
            else:
                emoji = detect_emoji_for_word(word_data['word'], seg_text)
            if emoji:
                emoji_escaped = _escape_ass(emoji)
                margin_emoji = margin_v + int(style['fontsize'] * 2.5) if emoji_above else max(0, margin_v - int(style['fontsize'] * 2.5))
                dialogue_lines.append(
                    f"Dialogue: 1,{_ts(ws)},{_ts(we)},Emoji,,0,0,{margin_emoji},,{emoji_escaped}"
                )

    return ass_header + "\n".join(dialogue_lines) + "\n"


def _get_video_size(video_path: Path) -> Tuple[int, int]:
    import json
    try:
        cmd = ["ffprobe", "-v", "quiet", "-print_format", "json",
               "-show_streams", str(video_path)]
        r   = subprocess.run(cmd, capture_output=True, timeout=30)
        for s in json.loads(r.stdout.decode('utf-8','replace')).get("streams", []):
            if s.get("codec_type") == "video":
                return s["width"], s["height"]
    except:
        pass
    return 1080, 1920


class KaraokeRenderer:
    def __init__(self, log_fn=None):
        self.log = log_fn or print

    def available(self) -> bool:
        return True  # Tidak butuh Pillow lagi

    def render(
        self,
        video_path: Path,
        srt_path: Path,
        output_path: Path,
        style_name: str       = "default",
        y_position_pct: float = 0.82,
        emoji_above: bool     = True,
        margin_v_px: int      = None,   # override margin dari bawah (pixel)
        font_size_px: int     = None,   # override ukuran font dari slider
        language: str         = "id",   # "id" atau "en" untuk switch emoji triggers
    ) -> bool:
        video_path  = Path(video_path)
        srt_path    = Path(srt_path)
        output_path = Path(output_path)

        if not srt_path.exists():
            self.log("  ⚠️  SRT tidak ada, skip karaoke", kind="warning")
            return False

        segments = _parse_srt(srt_path)
        if not segments:
            self.log("  ⚠️  SRT kosong", kind="warning")
            return False

        n_words = sum(len(s['words']) for s in segments)
        self.log(f"  🎤 Karaoke render: {len(segments)} segments, {n_words} kata", kind="info")

        video_w, video_h = _get_video_size(video_path)
        style = dict(KARAOKE_STYLES.get(style_name, KARAOKE_STYLES["default"]))

        # Build ASS file
        # Terapkan override font dari slider gui
        if font_size_px is not None:
            # Konversi pixel → ASS point (ASS point ≈ pixel * 0.75 untuk 1080p)
            ass_pt = max(10, int(font_size_px * 0.72))
            style['fontsize'] = ass_pt

        ass_content = _build_ass(segments, style, video_w, video_h,
                                  y_position_pct, emoji_above,
                                  margin_v_px=margin_v_px)

        tmp_dir  = _safe_tmp_dir()
        ass_path = tmp_dir / f"karaoke_{video_path.stem}.ass"
        # Pastikan emoji yang tidak support di font diganti teks kosong
        ass_path.write_text(ass_content, encoding="utf-8")

        self.log(f"  📝 ASS generated → FFmpeg burn (1 pass)...", kind="info")

        # Satu pass FFmpeg — jauh lebih cepat
        # Windows: pakai relative path — cd ke folder ASS dulu
        # FFmpeg -vf subtitles=filename.ass (tanpa full path, tanpa drive letter issue)
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path.resolve()),
            "-vf", f"subtitles={ass_path.name}",
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "aac", "-b:a", "192k",
            str(output_path.resolve())
        ]

        r = subprocess.run(cmd, capture_output=True, timeout=600,
                           cwd=str(ass_path.parent))

        # Cleanup
        try:
            ass_path.unlink()
        except:
            pass

        if r.returncode != 0:
            err = (r.stderr or b"").decode('utf-8','replace')[-400:]
            self.log(f"  ❌ FFmpeg error: {err[:200]}", kind="error")

            # Fallback: drawtext sederhana
            self.log("  🔄 Fallback ke drawtext...", kind="warning")
            return self._fallback_drawtext(video_path, segments, style, output_path)

        self.log(f"  ✅ Karaoke selesai: {output_path.name}", kind="success")
        return True

    def _fallback_drawtext(self, video_path, segments, style, output_path) -> bool:
        """Fallback sederhana — satu kata per subtitle tanpa warna."""
        tmp_dir  = _safe_tmp_dir()
        srt_path = tmp_dir / "fallback.srt"

        srt_lines = []
        idx = 1
        for seg in segments:
            for word_data in seg['words']:
                srt_lines.append(str(idx))
                ws = word_data['start']
                we = word_data['end']
                def fmt(s):
                    h=int(s//3600); m=int((s%3600)//60); sec=int(s%60); ms=int((s%1)*1000)
                    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
                srt_lines.append(f"{fmt(ws)} --> {fmt(we)}")
                srt_lines.append(word_data['word'])
                srt_lines.append("")
                idx += 1

        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path.resolve()),
            "-vf", f"subtitles={srt_path.name}",
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "copy",
            str(output_path.resolve())
        ]
        r = subprocess.run(cmd, capture_output=True, timeout=300,
                           cwd=str(srt_path.parent))
        try: srt_path.unlink()
        except: pass
        return r.returncode == 0


if __name__ == "__main__":
    print(f"KaraokeRenderer v2 — ASS-based, 1 pass FFmpeg")
    print(f"Styles: {list(KARAOKE_STYLES.keys())}")