"""
Subtitle Renderer v8 - drawtext ONLY
subtitles= filter tidak work di FFmpeg essentials Windows.
Pakai drawtext yang sudah terbukti work.
"""
import subprocess, os, re, unicodedata, tempfile
from pathlib import Path

STYLES = {
    # Original
    "tiktok_bold":   dict(fontsize=44, color="white",  outline=4, shadow=4, margin_v=140, box=False),
    "tiktok_yellow": dict(fontsize=44, color="yellow", outline=4, shadow=4, margin_v=140, box=False),
    "tiktok_pop":    dict(fontsize=42, color="white",  outline=6, shadow=3, margin_v=140, box=False),
    "minimal":       dict(fontsize=36, color="white",  outline=3, shadow=2, margin_v=140, box=False),
    # Baru
    "neon_green":    dict(fontsize=44, color="lime",        outline=4, shadow=5, margin_v=140, box=False),
    "fire_orange":   dict(fontsize=44, color="orange",      outline=4, shadow=5, margin_v=140, box=False),
    "cinema":        dict(fontsize=40, color="white",       outline=3, shadow=4, margin_v=100, box=False),
    "gradient_blue": dict(fontsize=44, color="deepskyblue", outline=4, shadow=5, margin_v=140, box=False),
}


def _safe_tmp(ext: str) -> str:
    for base in ["C:\\tmp", "D:\\tmp", tempfile.gettempdir()]:
        try:
            os.makedirs(base, exist_ok=True)
            return os.path.join(base, f"s{ext}")
        except:
            continue
    return os.path.join(tempfile.gettempdir(), f"s{ext}")


# ── Symbol Auto-Detector ─────────────────────────────────────────────────────
# Map kata kunci → simbol yang render di atas subtitle
# Pakai Unicode yang support di semua font (bukan color emoji)

SYMBOL_MAP = [
    # Emosi kuat
    (["gila", "gilak", "gokil", "parah", "ngeri", "luar biasa", "amazing",
      "dahsyat", "mantap", "keren", "sick"], "!! GILA !!"),
    (["nggak nyangka", "nggak sangka", "kaget", "shocked", "terkejut",
      "ga nyangka", "ga percaya"], "!! KAGET !!"),
    (["sedih", "nangis", "nangis", "menangis", "haru", "baper",
      "menyentuh", "terharu"], "~ HARU ~"),
    (["ketawa", "ketawa", "lucu", "ngakak", "haha", "wkwk", "humor",
      "kocak", "lawak"], "haha!"),
    (["bangkrut", "rugi", "gagal", "jatuh", "hancur", "habis",
      "kalah", "disaster"], "!! SERIUS !!"),
    (["sukses", "berhasil", "profit", "untung", "menang", "juara",
      "alhamdulillah", "syukur"], "★ YES ★"),
    # Fakta / data
    (["persen", "%", "juta", "miliar", "ribu", "data", "fakta",
      "penelitian", "studi", "terbukti", "statistik"], ">> FAKTA"),
    (["rahasia", "bocoran", "exclusive", "eksklusif",
      "belum pernah", "pertama kali"], ">> RAHASIA"),
    # Pertanyaan / penasaran
    (["kenapa", "mengapa", "gimana", "bagaimana", "apa itu",
      "siapa", "kapan", "berapa"], "? ? ?"),
    # Motivasi
    (["harus", "wajib", "penting banget", "jangan lupa",
      "catat ini", "dengerin"], ">> PENTING"),
    (["tips", "cara", "strategi", "teknik", "trick", "hack"], ">> TIPS"),
]

# Kata yang menandakan pertanyaan retorik / penasaran
QUESTION_SIGNALS = [
    "kenapa", "mengapa", "gimana", "bagaimana", "apa itu",
    "beneran", "masa", "masa iya", "emang", "emangnya",
    "lo tau", "lo tahu", "kalian tahu", "tau nggak"
]

# Kata yang menandakan emphasis / seru
EXCLAIM_SIGNALS = [
    "gila", "parah", "serius", "beneran", "sungguh",
    "banget", "sangat", "amat", "luar biasa", "luar biasa",
    "nggak nyangka", "percaya nggak",
]


def _detect_symbol(text: str) -> str:
    """
    Deteksi simbol yang paling cocok untuk teks ini.
    Return string simbol atau kosong kalau tidak ada yang cocok.
    """
    lower = text.lower()

    # Cek keyword map
    for keywords, symbol in SYMBOL_MAP:
        for kw in keywords:
            if kw in lower:
                return symbol

    # Fallback: cek sinyal pertanyaan/seru
    for q in QUESTION_SIGNALS:
        if q in lower:
            return "? ? ?"
    for e in EXCLAIM_SIGNALS:
        if e in lower:
            return "!! !!"

    return ""  # tidak ada simbol


def _parse_srt(srt_path: Path):
    content = Path(srt_path).read_text(encoding="utf-8", errors="ignore")
    segs = []
    for block in re.split(r'\n\s*\n', content.strip()):
        lines = [l.strip() for l in block.strip().split('\n') if l.strip()]
        ts = next((l for l in lines if '-->' in l), None)
        if not ts:
            continue
        def ts2s(t):
            t = t.strip().replace(',', '.')
            p = t.split(':')
            try: return float(p[0])*3600 + float(p[1])*60 + float(p[2])
            except: return 0.0
        pts = ts.split('-->')
        text = ' '.join(l for l in lines if '-->' not in l and not l.strip().isdigit())
        if text.strip():
            segs.append({'start': ts2s(pts[0]), 'end': ts2s(pts[1]), 'text': text.strip()})
    return segs


def _clean_drawtext(text: str) -> str:
    """Bersihkan teks supaya aman di drawtext filter."""
    # Normalize unicode ke ASCII
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode('ascii')
    # Hapus karakter yang crash drawtext
    text = re.sub(r"[\"\\%\[\]{}<>|]", "", text)
    text = text.replace("'", "").replace(":", " ").replace(",", " ")
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:80]  # max 80 karakter per baris


class SubtitleRenderer:
    def __init__(self, log_fn=None):
        self.log = log_fn or print

    def burn(self, video_path: Path, srt_path: Path, output_path: Path,
             style: str = "tiktok_bold", highlight_mode: str = "auto",
             speaker_colors: bool = False,
             fontsize_override: int = None,
             margin_v_override: int = None) -> bool:

        srt_path    = Path(srt_path)
        video_path  = Path(video_path)
        output_path = Path(output_path)

        if not srt_path.exists():
            self.log("  ⚠️  SRT tidak ada, skip burn subtitle")
            return False

        segs = _parse_srt(srt_path)
        if not segs:
            self.log("  ⚠️  SRT kosong / tidak bisa di-parse")
            return False

        self.log(f"  💬 Burning subtitle [{style}] — {len(segs)} lines via drawtext...")

        s = dict(STYLES.get(style, STYLES["tiktok_bold"]))  # copy dict
        # Apply user override dari slider
        if fontsize_override is not None:
            s['fontsize'] = fontsize_override
        if margin_v_override is not None:
            s['margin_v'] = margin_v_override
        ok       = self._burn_drawtext(video_path, output_path, segs, s)
        return ok

    def _burn_drawtext(self, video_path, output_path, segs, s) -> bool:
        fontsize = s['fontsize']
        color    = s['color']
        outline  = s['outline']
        shadow_v = s['shadow']
        margin_v = s['margin_v']

        # Cinema style: huruf lebih jarang (letter spacing via padding)
        # Neon: shadow lebih besar biar glowing
        if 'neon' in (list(STYLES.keys())[list(STYLES.values()).index(s)] if s in STYLES.values() else ''):
            shadow_v = max(shadow_v, 6)

        # Bagi teks panjang jadi 2 baris (max 35 karakter per baris)
        def split_lines(text, max_chars=35):
            words  = text.split()
            lines  = []
            cur    = []
            for w in words:
                if len(' '.join(cur + [w])) > max_chars and cur:
                    lines.append(' '.join(cur))
                    cur = [w]
                else:
                    cur.append(w)
            if cur:
                lines.append(' '.join(cur))
            return lines[:3]  # max 3 baris

        symbol_size = max(28, fontsize - 4)  # simbol sedikit lebih kecil dari subtitle

        # Bangun semua drawtext entries
        dt_entries = []
        for seg in segs:
            txt = _clean_drawtext(seg['text'])
            if not txt:
                continue
            lines = split_lines(txt)
            t0    = seg['start']
            t1    = seg['end']
            n     = len(lines)

            # Hitung total tinggi blok subtitle
            block_h = n * (fontsize + 6)

            for li, line in enumerate(lines):
                if not line.strip():
                    continue
                y_offset = margin_v + (n - li - 1) * (fontsize + 6)
                dt_entries.append({
                    'text':     line,
                    'y':        f"h-{y_offset}",
                    't0':       t0,
                    't1':       t1,
                    'fontsize': fontsize,
                    'color':    color,
                })

            # Tambah simbol DI ATAS blok subtitle
            symbol = _detect_symbol(seg['text'])
            if symbol:
                sym_clean = _clean_drawtext(symbol)
                if sym_clean:
                    # Posisi: di atas baris paling atas subtitle + gap 8px
                    sym_y = margin_v + block_h + 8
                    dt_entries.append({
                        'text':     sym_clean,
                        'y':        f"h-{sym_y}",
                        't0':       t0,
                        't1':       t1,
                        'fontsize': symbol_size,
                        'color':    "yellow",  # simbol selalu kuning biar eye-catching
                    })

        if not dt_entries:
            self.log("  ❌ Tidak ada teks subtitle yang valid")
            return False

        # Proses per chunk 20 entries (hindari command line overflow)
        CHUNK     = 20
        chunks    = [dt_entries[i:i+CHUNK] for i in range(0, len(dt_entries), CHUNK)]
        cur_input = video_path
        tmp_files = []
        tmp_flt   = _safe_tmp(".txt")

        self.log(f"  🖊️  {len(dt_entries)} entries → {len(chunks)} pass")

        for ci, chunk in enumerate(chunks):
            is_last = ci == len(chunks) - 1
            out_tmp = Path(output_path).parent / f"_dt{ci}.mp4" if not is_last else output_path

            # Build filter string
            dt_parts = []
            for e in chunk:
                fs  = e.get('fontsize', fontsize)
                clr = e.get('color', color)
                # Shadow warna sesuai style
                shadow_color = "black"
                if clr in ("lime", "deepskyblue"):
                    shadow_color = "black"
                elif clr == "orange":
                    shadow_color = "darkred"

                dt = (
                    f"drawtext="
                    f"text='{e['text']}'"
                    f":fontsize={fs}"
                    f":fontcolor={clr}"
                    f":x=(w-text_w)/2"
                    f":y={e['y']}"
                    f":borderw={outline}"
                    f":bordercolor=black"
                    f":shadowx={shadow_v}:shadowy={shadow_v}:shadowcolor={shadow_color}"
                    f":enable=between(t\\,{e['t0']:.3f}\\,{e['t1']:.3f})"
                )
                dt_parts.append(dt)

            filter_str = "setpts=PTS-STARTPTS," + ",".join(dt_parts)

            # Tulis ke filter script file
            with open(tmp_flt, 'w', encoding='utf-8') as f:
                f.write(filter_str)

            cmd = [
                "ffmpeg", "-y",
                "-i", str(cur_input),
                "-filter_script:v", tmp_flt,
                "-af", "asetpts=PTS-STARTPTS",
                "-c:v", "libx264", "-crf", "18", "-preset", "fast",
                "-c:a", "aac", "-b:a", "192k",
                str(out_tmp)
            ]

            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

            if r.returncode != 0:
                self.log(f"  ❌ Pass {ci+1}/{len(chunks)} gagal: {(r.stderr or '')[-200:]}")
                for f in tmp_files:
                    try: Path(f).unlink()
                    except: pass
                try: os.unlink(tmp_flt)
                except: pass
                return False

            # Hapus tmp dari pass sebelumnya
            if cur_input != video_path:
                try: Path(cur_input).unlink()
                except: pass

            cur_input = out_tmp
            if not is_last:
                tmp_files.append(str(out_tmp))

        try: os.unlink(tmp_flt)
        except: pass

        self.log(f"  ✅ Burned: {Path(output_path).name}")
        return True

    def burn_all_styles(self, video_path: Path, srt_path: Path,
                        output_dir: Path) -> dict:
        results = {}
        for style_name in STYLES:
            out = Path(output_dir) / f"{Path(video_path).stem}_{style_name}.mp4"
            ok  = self.burn(video_path, srt_path, out, style=style_name)
            if ok:
                results[style_name] = str(out)
        return results