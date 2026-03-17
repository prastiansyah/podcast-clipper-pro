"""
Groq Moment Detector v4 — 2-Phase Architecture
================================================
FASE 1 — AI (Llama 3.3 70B):
  Baca transcript + audio signals → identifikasi INTI MOMEN
  Output: core_moment_seconds (timestamp), bukan index segment

FASE 2 — Boundary Finder:
  Dari timestamp inti, cari START dan END yang presisi
  - START: mundur dari inti, cari awal kalimat bersih + jeda alami
  - END  : maju dari inti, cari konklusi / akhir kalimat + jeda alami
  Tidak pernah potong di tengah kalimat
"""

import json
import urllib.request
import re
from pathlib import Path
from typing import List, Dict, Callable, Optional

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL    = "llama-3.3-70b-versatile"

# ── Kata sinyal START yang bagus ──────────────────────────────────────────────
START_SIGNALS = [
    r'^(nah[,\s]|nah ini|nah jadi)',
    r'^(jadi[,\s]|jadi nih|jadi gini|jadi ceritanya)',
    r'^(so[,\s]|so basically|so gini)',
    r'^(tau (nggak|gak|ga)[,\s])',
    r'^(gua mau (cerita|bilang|kasih tau|jujur))',
    r'^(dengerin (nih|ya|dulu))',
    r'^(ini yang (menarik|gila|parah|penting|bikin))',
    r'^(jujur (nih|ya|gua|deh))',
    r'^(sebenarnya|sebenernya|faktanya|ternyata)',
    r'^(oh iya[,\s]|btw[,\s])',
    r'^(yang (pertama|kedua|ketiga|menarik|penting))',
    r'^(ada (satu|hal|sesuatu) yang)',
    r'^(gila[,\s]|parah[,\s]|serius[,\s])',
    r'^(oke[,\s]|baik[,\s])',
    r'^(lanjut[,\s]|next[,\s])',
    r'^(boleh (nggak|gak) gua (jujur|bilang))',
    r'^(hampir|pernah|waktu itu gua)',
]

# ── Kata sinyal END yang bagus ────────────────────────────────────────────────
END_SIGNALS = [
    r'(jadi intinya|intinya adalah|intinya tuh)',
    r'(kesimpulannya|pada akhirnya|ujung-ujungnya)',
    r'(jadi pelajarannya|pelajaran yang (gua|aku) (dapat|petik))',
    r'(dari situ (gua|aku) (sadar|nyadar|belajar))',
    r'(dari pengalaman (itu|ini))',
    r'(makanya (sekarang|gua|kita))',
    r'(dan akhirnya|akhirnya gua sadar)',
    r'(gitu deh|gitu lah|gitu aja|segitu aja)',
    r'(semoga (bermanfaat|membantu|berguna))',
    r'(itulah kenapa|itu kenapa gua)',
    r'(dan itulah yang (mengubah|bikin|buat))',
    r'(bottom line(nya)?|the point is)',
    r'(setuju (nggak|gak)\?|betul (kan|nggak)\?)',
    r'(gimana menurut lo\?|menurut kalian\?)',
    r'(hahaha|(wk){2,})\s*$',
    r'(lucu (kan|ya|nggak|banget)\?)',
]

# ── Filler — JANGAN jadikan START ─────────────────────────────────────────────
FILLER_SIGNALS = [
    r'^(em+|uh+|hmm+|ahh?|uhh?)$',
    r'^(iya|iya iya|ya ya|mm+|hm+)$',
    r'^(oh|oh iya|oh gitu|oh ok)$',
    r'^(okay|ok|oke|okee)$',
    r'^(betul|bener|benar)$',
    r'^(wah|wow|haha|hehe|wkwk)$',
]

# ── Mid-sentence — JANGAN jadikan END ────────────────────────────────────────
MID_SENTENCE = [
    r',\s*$',
    r'\s(dan|tapi|atau|karena|kalau|ketika|dengan|untuk|yang)\s*$',
    r'\s(adalah|seperti|misalnya|yaitu)\s*$',
    r'\.\.\.\s*$',
    r'—\s*$',
    r'\s(juga|bahkan|malah|justru|masih|terus|kemudian)\s*$',
]


class GroqMomentDetector:
    def __init__(self, api_key: str, provider: str = "groq", log_fn: Callable = None):
        self.api_key  = api_key.strip()
        self.provider = provider.lower()  # groq | openai | claude
        self.log      = log_fn or print

    def available(self) -> bool:
        if not self.api_key:
            return False
        if self.provider == "groq":
            return self.api_key.startswith("gsk_")
        if self.provider == "openai":
            return self.api_key.startswith("sk-")
        if self.provider == "claude":
            return self.api_key.startswith("sk-ant-")
        return bool(self.api_key)

    # ══════════════════════════════════════════════════════════════════════
    # ENTRY POINT
    # ══════════════════════════════════════════════════════════════════════

    def detect_moments(self, srt_path: Path, max_clips: int = 5,
                       min_dur: float = 60, max_dur: float = 180,
                       enriched_segments: List[Dict] = None,
                       skip_seconds: float = 0) -> List[Dict]:
        if not self.available():
            return []

        segments = self._parse_srt(srt_path)
        if not segments:
            self.log("  ⚠️  SRT kosong", kind="warning")
            return []

        # ── FIX: Terapkan skip_intro SEBELUM AI membaca transcript ──
        if skip_seconds > 0:
            orig = len(segments)
            segments = [s for s in segments if s['start'] >= skip_seconds]
            self.log(f"  ⏭️  Skip {skip_seconds:.0f}s intro ({orig - len(segments)} seg dilewati)", kind="info")
            if not segments:
                self.log("  ⚠️  Semua segment ter-skip", kind="warning")
                return []

        if enriched_segments:
            # Sync skip ke enriched_segments juga
            if skip_seconds > 0:
                enriched_segments = [s for s in enriched_segments if s.get('start', 0) >= skip_seconds]
            segments = self._merge_audio_scores(segments, enriched_segments)

        try:
            from src.opus_analyzer import OpusAnalyzer
            from src.virality_db import ViralityDB
            analyzer = OpusAnalyzer(log_fn=self.log)
            vdb      = ViralityDB()
            segments = analyzer.enrich_segments(segments, srt_path.parent)
            for seg in segments:
                db_boost, dom_type, _ = vdb.score_text(seg.get('text', ''))
                seg['db_virality'] = db_boost
                seg['db_type']     = dom_type
        except Exception as e:
            self.log(f"  ⚠️  Enrich error: {e}", kind="warning")

        total_dur = segments[-1]['end'] if segments else 0
        self.log(f"  🎙️  {len(segments)} segments, {total_dur/60:.1f} menit", kind="info")

        # ── FASE 1: AI identifikasi INTI momen ─────────────────────────────
        picks = self._call_ai_phase1(segments, max_clips, min_dur, max_dur)

        if not picks:
            self.log("  ⚠️  AI tidak return momen", kind="warning")
            return []

        self.log(f"  🧠 AI identifikasi {len(picks)} inti momen", kind="success")
        for i, p in enumerate(picks):
            cs = int(p.get('core_seconds', 0))
            self.log(
                f"  #{i+1} [{cs//60:02d}:{cs%60:02d}] "
                f"{p.get('moment_type','?')} — {p.get('why_viral','')[:55]}",
                kind="detail"
            )

        # ── FASE 2: Boundary Finder ─────────────────────────────────────────
        moments = []
        used    = []

        for pick in picks:
            core_sec = float(pick.get('core_seconds', 0))
            mtype    = pick.get('moment_type', 'statement')
            why      = pick.get('why_viral', '')
            hook     = pick.get('hook_idea', '')
            ai_score = float(pick.get('virality_score', 7)) / 10.0

            if any(abs(core_sec - u) < min_dur * 0.7 for u in used):
                self.log(f"  ⚠️  [{core_sec//60:.0f}:{core_sec%60:02.0f}] overlap, skip", kind="warning")
                continue

            moment = self._find_boundaries(
                segments, core_sec, min_dur, max_dur,
                mtype=mtype, why=why, hook=hook, ai_score=ai_score
            )

            if moment:
                moments.append(moment)
                used.append(core_sec)
                self.log(
                    f"  ✅ [{moment['start_time'][:8]} → {moment['end_time'][:8]}] "
                    f"{moment['duration']:.0f}s — {why[:45]}",
                    kind="success"
                )
            else:
                self.log(
                    f"  ⚠️  Tidak bisa boundary [{core_sec//60:.0f}:{core_sec%60:02.0f}]",
                    kind="warning"
                )

        moments.sort(key=lambda x: x.get('score', 0), reverse=True)
        return moments[:max_clips]

    # ══════════════════════════════════════════════════════════════════════
    # FASE 1 — PANGGIL AI
    # ══════════════════════════════════════════════════════════════════════

    def _call_ai_phase1(self, segments: List[Dict], max_clips: int,
                        min_dur: float, max_dur: float,
                        max_lines: int = 400) -> List[Dict]:
        total = len(segments)

        if total <= max_lines:
            sampled = segments
            self.log(f"  📡 Full context: {total} seg", kind="info")
        else:
            # Sampling v2: HIGH signal + konteks lokal (3 seg sebelum/sesudah spike)
            # supaya AI punya cukup konteks untuk nilai setiap momen
            high_idx = set()
            for i, s in enumerate(segments):
                sig = s.get('virality_pct', 0) * 0.6 + max(s.get('db_virality', 0), 0) * 0.4
                if sig >= 50 or s.get('is_punchline'):
                    # Ambil juga 3 seg sebelum dan sesudah untuk konteks
                    for j in range(max(0, i-3), min(total, i+4)):
                        high_idx.add(j)

            # Regular sampling untuk coverage merata
            step = max(1, total // (max_lines - min(len(high_idx), max_lines // 2)))
            combined = {}
            for i in range(0, total, step):
                combined[segments[i]['start']] = segments[i]
            for i in high_idx:
                combined[segments[i]['start']] = segments[i]

            sampled = sorted(combined.values(), key=lambda x: x['start'])[:max_lines]
            coverage = len(sampled) / total * 100
            self.log(f"  📡 Smart sampling {len(sampled)}/{total} seg ({coverage:.0f}% coverage)", kind="info")

        # Build transcript
        lines = []
        for seg in sampled:
            mm   = int(seg['start'] // 60)
            ss   = int(seg['start'] % 60)
            vpct = seg.get('virality_pct', 0)
            dbv  = seg.get('db_virality', 0)
            sig  = "🔥" if (vpct * 0.6 + max(dbv,0) * 0.4) >= 65 else (
                   "📊" if (vpct * 0.6 + max(dbv,0) * 0.4) >= 35 else "💤")
            punch = "💥" if seg.get('is_punchline') else ""
            text  = seg.get('text', '')[:90].strip()
            lines.append(f"[{mm:02d}:{ss:02d}] {sig}{punch} {text}")

        transcript = "\n".join(lines)
        total_min  = int(segments[-1]['end'] // 60)

        # Auto-detect language dari transcript
        _lang = getattr(self, '_language', 'id')
        if _lang == 'auto':
            _sample = transcript[:500].lower().split()
            _en_hits = sum(1 for w in ['the','and','that','this','with','have','from','they','what','when','will'] if w in _sample)
            _lang = 'en' if _en_hits >= 4 else 'id'

        if _lang == 'en':
            system_prompt = """You are a SENIOR VIRAL CONTENT EDITOR specializing in geopolitics and political podcasts for TikTok/Reels/YouTube Shorts.
10+ years experience finding moments that make people stop scrolling.

YOUR APPROACH:
- Read transcript with audio signals (🔥=high energy, 💤=low energy, 💥=punchline moment)
- Target viewers of: Lex Fridman, Peter Zeihan, Mearsheimer, Col. Macgregor, Tucker Carlson, Ray Dalio
- Find: bombshell revelations, bold predictions, historical parallels, heated disagreements, geopolitical turning points
- Output ONLY core second timestamps — editor handles start/end padding
- ALWAYS read [MM:SS] from transcript — NEVER fabricate timestamps"""
        else:
            system_prompt = """Kamu SENIOR EDITOR konten podcast viral Indonesia, spesialis TikTok/Reels.
Pengalamanmu: 10 tahun memilih momen yang bikin orang stop scroll.

CARA KERJAMU:
- Baca transcript dengan sinyal audio (🔥=energi tinggi, 💤=rendah, 💥=punchline)
- Identifikasi INTI momen — titik paling penting dari setiap cerita
- Output HANYA timestamp detik dari INTI momen — editor yang cari awal/akhir
- WAJIB baca [MM:SS] dari transcript — DILARANG mengarang timestamp"""

        if _lang == 'en':
            user_prompt = f"""GEOPOLITICAL/POLITICAL PODCAST TRANSCRIPT (~{total_min} min):
{transcript}

---
YOUR TASK: Find up to {min(max_clips * 2, 18)} POTENTIAL VIRAL MOMENTS.
Do NOT self-filter — include all strong moments even if you're unsure.
The user will manually select the final clips from your list.

CRITERIA (priority order):
① BOMBSHELL & REVELATION — leaked intel, shocking admission, "what nobody tells you"
② BOLD PREDICTION — "mark my words", "I've been saying this", "this will end badly"
③ HISTORICAL PARALLEL — "just like before WW2", "Rome did this", Cold War analogy
④ HEATED DISAGREEMENT — "that's completely wrong", "the experts are lying", pushback
⑤ GEOPOLITICAL TURNING POINT — sanctions, invasion, nuclear threshold crossed
⑥ VIRAL INSIGHT — counterintuitive take, paradigm shift, "the real reason is"

AVOID: pleasantries, sponsor reads, topic transitions, off-topic tangents

IMPORTANT: Scan the ENTIRE transcript — great moments are often in the MIDDLE or END of the podcast, not just the beginning. Do NOT cluster all selections at the start. Spread your picks across the full duration.

HOW TO CALCULATE core_seconds:
[MM:SS] → core_seconds = (MM × 60) + SS
Example: [03:45] → core_seconds = (3 × 60) + 45 = 225

Pick the MOST IMPORTANT point of the moment (climax/punchline/revelation).
Editor will take {int(min_dur//2)}-{int(max_dur//2)} seconds before+after.

OUTPUT — JSON array only:
[
  {{
    "core_seconds": 225,
    "moment_type": "revelation|prediction|historical|disagreement|geopolitical|insight",
    "why_viral": "Short reason (max 80 chars)",
    "hook_idea": "TikTok hook (max 10 words, punchy English)",
    "virality_score": 8
  }}
]"""
        else:
            user_prompt = f"""TRANSCRIPT PODCAST (~{total_min} menit):
{transcript}

---
TUGASMU: Temukan sampai {min(max_clips * 2, 18)} MOMEN POTENSIAL.
JANGAN self-filter — masukkan semua momen kuat meski kamu tidak 100% yakin.
User yang akan pilih sendiri dari daftar yang kamu beri.

KRITERIA (urutan prioritas):
① KONFLIK & KETEGANGAN — perdebatan, argumen, drama
② PENGAKUAN & VULNERABILITY — cerita personal, confess
③ PLOT TWIST — "ternyata...", fakta mengejutkan
④ STATEMENT BERANI — opini kontroversial, kritik tajam
⑤ PUNCHLINE & HUMOR — momen lucu yang ada build-up
⑥ INSIGHT VIRAL — cara pandang baru, bikin orang "ohh!"

HINDARI: basa-basi, promo, transisi tanpa payoff

PENTING: Scan SELURUH transcript — momen terbaik sering ada di TENGAH atau AKHIR podcast, bukan hanya awal. JANGAN cluster semua pilihan di bagian awal. Sebar pilihan di seluruh durasi video.

CARA HITUNG core_seconds:
[MM:SS] → core_seconds = (MM × 60) + SS
Contoh: [03:45] → core_seconds = (3 × 60) + 45 = 225

Pilih titik PALING PENTING dari momen (biasanya klimaks/punchline-nya).
Editor akan ambil {int(min_dur//2)}-{int(max_dur//2)} detik sebelum+sesudah.

OUTPUT — JSON array saja:
[
  {{
    "core_seconds": 225,
    "moment_type": "konflik|pengakuan|twist|statement|punchline|insight",
    "why_viral": "Alasan singkat (max 80 karakter)",
    "hook_idea": "Hook TikTok (max 12 kata, bahasa gaul)",
    "virality_score": 8
  }}
]"""

        try:
            raw_text = self._call_api(system_prompt, user_prompt)
            if not raw_text:
                return []
            clean = re.sub(r"```(?:json)?|```", "", raw_text).strip()
            parsed = json.loads(clean)
            if isinstance(parsed, dict):
                for v in parsed.values():
                    if isinstance(v, list):
                        return v
            if isinstance(parsed, list):
                return parsed
            return []
        except Exception as e:
            self.log(f"  ❌ AI parse error: {str(e)[:100]}", kind="error")
            return []

    # ══════════════════════════════════════════════════════════════════════
    # FASE 2 — BOUNDARY FINDER
    # ══════════════════════════════════════════════════════════════════════

    def _call_api(self, system_prompt: str, user_prompt: str,
                  max_tokens: int = 3000, temperature: float = 0.35) -> str:
        """
        Route ke provider yang dipilih: Groq / OpenAI / Claude
        Semua pakai urllib — tidak butuh library tambahan
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ]

        # ── Groq & OpenAI — format sama (OpenAI-compatible) ──────────────────
        if self.provider in ("groq", "openai"):
            url   = ("https://api.groq.com/openai/v1/chat/completions"
                     if self.provider == "groq"
                     else "https://api.openai.com/v1/chat/completions")
            model = (GROQ_MODEL
                     if self.provider == "groq"
                     else "gpt-4o")

            payload = json.dumps({
                "model":       model,
                "messages":    messages,
                "max_tokens":  max_tokens,
                "temperature": temperature,
            }).encode("utf-8")

            req = urllib.request.Request(
                url, data=payload,
                headers={
                    "Content-Type":  "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                    "User-Agent":    "curl/8.5.0",
                    "Accept":        "*/*",
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data    = json.loads(resp.read().decode())
                content = data["choices"][0]["message"]["content"].strip()
                tok_in  = data.get("usage", {}).get("prompt_tokens", 0)
                tok_out = data.get("usage", {}).get("completion_tokens", 0)
                self.log(f"  📊 {self.provider.title()} token: {tok_in} in / {tok_out} out", kind="detail")
                return content

        # ── Claude (Anthropic Messages API) ──────────────────────────────────
        elif self.provider == "claude":
            payload = json.dumps({
                "model":      "claude-sonnet-4-6",
                "max_tokens": max_tokens,
                "system":     system_prompt,
                "messages":   [{"role": "user", "content": user_prompt}],
            }).encode("utf-8")

            req = urllib.request.Request(
                "https://api.anthropic.com/v1/messages",
                data=payload,
                headers={
                    "Content-Type":      "application/json",
                    "x-api-key":         self.api_key,
                    "anthropic-version": "2023-06-01",
                    "User-Agent":        "curl/8.5.0",
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                data    = json.loads(resp.read().decode())
                content = data["content"][0]["text"].strip()
                tok_in  = data.get("usage", {}).get("input_tokens", 0)
                tok_out = data.get("usage", {}).get("output_tokens", 0)
                self.log(f"  📊 Claude token: {tok_in} in / {tok_out} out", kind="detail")
                return content

        raise ValueError(f"Provider tidak dikenal: {self.provider}")

    def _find_boundaries(self, segments: List[Dict], core_sec: float,
                         min_dur: float, max_dur: float,
                         mtype: str = "", why: str = "",
                         hook: str = "", ai_score: float = 0.7) -> Optional[Dict]:
        if not segments:
            return None

        # Ambil area di sekitar core_sec — window lebar supaya ada cukup konteks
        window_before = max(min_dur * 1.5, 90)   # minimal 90s sebelum core
        window_after  = max(max_dur * 1.2, 90)   # minimal 90s sesudah core
        area = [s for s in segments
                if s['start'] >= core_sec - window_before
                and s['end']  <= core_sec + window_after]

        if len(area) < 5:
            # Fallback: ambil berdasarkan index ± 60 segments
            closest_idx = min(range(len(segments)),
                              key=lambda i: abs(segments[i]['start'] - core_sec))
            lo   = max(0, closest_idx - 60)
            hi   = min(len(segments), closest_idx + 120)
            area = segments[lo:hi]

        if len(area) < 3:
            # Last resort: gunakan seluruh area setelah skip
            area = [s for s in segments
                    if abs(s['start'] - core_sec) < max_dur * 2]

        if len(area) < 2:
            return None

        # Index segment terdekat core
        core_idx = min(range(len(area)),
                       key=lambda i: abs(area[i]['start'] - core_sec))

        # Cari START
        start_idx = self._find_start(area, core_idx, min_dur)
        # Cari END
        end_idx   = self._find_end(area, start_idx, core_idx, min_dur, max_dur)

        if end_idx <= start_idx:
            return None

        actual_start = area[start_idx]['start']
        actual_end   = area[end_idx]['end']
        dur          = actual_end - actual_start

        if not (min_dur * 0.75 <= dur <= max_dur * 1.2):
            return None

        clip_segs = area[start_idx:end_idx + 1]
        text      = " ".join(s['text'].strip() for s in clip_segs)

        avg_audio = sum(s.get('audio_score', 0.5) for s in clip_segs) / len(clip_segs)
        avg_exc   = sum(s.get('excitement',  0.3)  for s in clip_segs) / len(clip_segs)
        has_punch = any(s.get('is_punchline', False) for s in clip_segs)
        avg_vir   = sum(s.get('virality_pct', 50)   for s in clip_segs) / len(clip_segs)

        # Score gabungan: AI anchor (50%) + audio energy (30%) + excitement (20%)
        # Lebih balance — audio energy tinggi bisa naikkan klip walaupun AI score medium
        avg_db_vir = sum(max(s.get('db_virality', 0), 0) for s in clip_segs) / len(clip_segs)
        score = (ai_score * 0.50
                 + avg_audio * 0.30
                 + avg_exc   * 0.15
                 + min(avg_db_vir / 100, 0.15) * 0.05)
        if has_punch:
            score = min(1.0, score + 0.12)
        if avg_vir >= 70:
            score = min(1.0, score + 0.08)  # boost kalau banyak kata viral

        def _ts(s):
            h  = int(s // 3600)
            m  = int((s % 3600) // 60)
            sc = int(s % 60)
            ms = int((s % 1) * 1000)
            return f"{h:02d}:{m:02d}:{sc:02d},{ms:03d}"

        return {
            'start':            actual_start,
            'end':              actual_end,
            'duration':         dur,
            'duration_seconds': int(dur),
            'start_time':       _ts(actual_start),
            'end_time':         _ts(actual_end),
            'text':             text,
            'word_count':       len(text.split()),
            'hook_text':        hook,
            'hook_score':       0.75,
            'arc_score':        0.75,
            'score':            round(score, 3),
            'audio_score':      avg_audio,
            'excitement':       avg_exc,
            'is_punchline':     has_punch,
            'virality_pct':     avg_vir,
            'virality_signal':  avg_vir,
            'type':             mtype,
            'why_viral':        why,
            'dominant_type':    f"🧠 AI·{mtype[:8]}",
            'boundary_type':    'ai_detected',
            'ai_pick':          True,
            'scored_by_ai':     True,
            'has_hook':         True,
            'has_conclusion':   True,
        }

    def _find_start(self, area: List[Dict], core_idx: int, min_dur: float) -> int:
        """
        Mundur dari core, cari START paling bersih.
        Score tinggi = jeda panjang + sinyal awal topik + bukan filler
        """
        # Mundur lebih jauh — ambil setup/konteks sebelum momen inti
        max_back = min_dur * 1.2   # bisa mundur sampai 120% min_dur
        core_t   = area[core_idx]['start']

        best_i, best_score = core_idx, 0

        for i in range(core_idx, -1, -1):
            seg = area[i]
            if core_t - seg['start'] > max_back:
                break

            text = seg['text'].strip().lower()
            if self._is_filler(text):
                continue

            score = 0.0

            # Jeda sebelum segment
            gap = seg['start'] - area[i-1]['end'] if i > 0 else 1.5
            if gap >= 1.5:
                score += 4
            elif gap >= 0.8:
                score += 3
            elif gap >= 0.4:
                score += 1.5

            # Sinyal awal topik
            if self._has_start_signal(text):
                score += 5

            # Makin dekat ke core = lebih aman
            prox = 1.0 - (core_t - seg['start']) / max(max_back, 1)
            score += prox

            if score > best_score:
                best_score = score
                best_i     = i

        return best_i

    def _find_end(self, area: List[Dict], start_idx: int,
                  core_idx: int, min_dur: float, max_dur: float) -> int:
        """
        Maju dari start, cari END paling bersih.
        Score tinggi = sinyal konklusi + kalimat selesai + jeda panjang setelah
        """
        start_t  = area[start_idx]['start']
        zone_lo  = start_t + min_dur * 0.8                   # mulai lebih awal
        zone_hi  = start_t + min_dur + (max_dur - min_dur) * 0.95  # lebih lebar

        best_i, best_score      = -1, -999
        last_complete           = -1
        last_conc               = -1

        for i in range(start_idx + 1, len(area)):
            seg     = area[i]
            cur_dur = seg['end'] - start_t

            if cur_dur > max_dur * 1.15:
                break
            if cur_dur < min_dur * 0.65:
                continue

            text      = seg['text'].strip()
            gap_after = area[i+1]['start'] - seg['end'] if i + 1 < len(area) else 1.5
            score     = 0.0

            # Kalimat selesai
            if self._is_sentence_end(text):
                score += 2
                last_complete = i
            # Mid-sentence = penalti ringan (jangan terlalu keras — lebih baik potong
            # di mid-sentence daripada ketinggalan momen)
            if self._is_mid_sentence(text):
                score -= 1.5

            # Sinyal konklusi
            if self._has_end_signal(text.lower()):
                score += 6
                last_conc = i

            # Jeda setelah
            if gap_after >= 1.5:
                score += 3
            elif gap_after >= 0.8:
                score += 2
            elif gap_after >= 0.4:
                score += 1

            # Dalam zone ideal
            if zone_lo <= seg['end'] <= zone_hi:
                score += 2

            # Sudah mencakup core
            if i >= core_idx:
                score += 1.5

            if score > best_score:
                best_score = score
                best_i     = i

        if best_i == -1:
            if last_conc != -1:
                return last_conc
            if last_complete != -1:
                return last_complete
            # Last resort: durasi masuk range
            for i in range(len(area) - 1, start_idx, -1):
                if min_dur <= area[i]['end'] - start_t <= max_dur:
                    return i

        return best_i if best_i != -1 else min(start_idx + 20, len(area) - 1)

    # ══════════════════════════════════════════════════════════════════════
    # SIGNAL DETECTORS
    # ══════════════════════════════════════════════════════════════════════

    def _is_filler(self, text: str) -> bool:
        text = text.strip().lower()
        if len(text.split()) > 3:
            return False
        for p in FILLER_SIGNALS:
            if re.search(p, text, re.IGNORECASE):
                return True
        return False

    def _has_start_signal(self, text: str) -> bool:
        text = text.strip().lower()
        for p in START_SIGNALS:
            if re.search(p, text, re.IGNORECASE):
                return True
        return False

    def _has_end_signal(self, text: str) -> bool:
        text = text.strip().lower()
        for p in END_SIGNALS:
            if re.search(p, text, re.IGNORECASE):
                return True
        return False

    def _is_sentence_end(self, text: str) -> bool:
        text = text.strip()
        if re.search(r'[.!?]\s*$', text):
            return True
        if re.search(r'(gitu|gitu deh|gitu loh|kan\?|ya\?|loh\.|dong\.)\s*$', text, re.I):
            return True
        return not self._is_mid_sentence(text)

    def _is_mid_sentence(self, text: str) -> bool:
        text = text.strip()
        for p in MID_SENTENCE:
            if re.search(p, text, re.IGNORECASE):
                return True
        return False

    # ══════════════════════════════════════════════════════════════════════
    # UTILITIES
    # ══════════════════════════════════════════════════════════════════════

    def _merge_audio_scores(self, srt_segs, enriched):
        score_map = {}
        for seg in enriched:
            score_map[round(seg['start'], 1)] = {
                'audio_score':  seg.get('audio_score', 0),
                'excitement':   seg.get('excitement', 0),
                'is_punchline': seg.get('is_punchline', False),
                'virality_pct': seg.get('virality_pct', 50),
                'audio_label':  seg.get('audio_label', '📊'),
            }
        merged = []
        for seg in srt_segs:
            seg  = seg.copy()
            key  = round(seg['start'], 1)
            best = min(score_map.keys(), key=lambda k: abs(k - key), default=None)
            if best is not None and abs(best - key) <= 1.0:
                seg.update(score_map[best])
            else:
                seg.setdefault('audio_score', 0)
                seg.setdefault('excitement',  0)
                seg.setdefault('is_punchline', False)
                seg.setdefault('virality_pct', 50)
            merged.append(seg)
        return merged

    def _parse_srt(self, srt_path: Path) -> List[Dict]:
        try:
            raw = srt_path.read_text(encoding="utf-8", errors="ignore")
        except:
            return []
        segments = []
        for block in re.split(r'\n\s*\n', raw.strip()):
            lines  = [l.strip() for l in block.strip().split('\n') if l.strip()]
            ts_ln  = next((l for l in lines if '-->' in l), None)
            if not ts_ln:
                continue
            parts = ts_ln.split('-->')
            start = self._ts_to_sec(parts[0].strip())
            end   = self._ts_to_sec(parts[1].strip())
            text  = ' '.join(l for l in lines if '-->' not in l and not l.isdigit())
            if text:
                segments.append({
                    'start': start, 'end': end, 'text': text,
                    'audio_score': 0, 'excitement': 0,
                    'is_punchline': False, 'virality_pct': 50,
                })
        return segments

    @staticmethod
    def _ts_to_sec(ts: str) -> float:
        ts = ts.replace(',', '.').strip()
        parts = ts.split(':')
        try:
            if len(parts) == 3:
                return float(parts[0])*3600 + float(parts[1])*60 + float(parts[2])
            elif len(parts) == 2:
                return float(parts[0])*60 + float(parts[1])
        except:
            pass
        return 0.0

    def _rewrite_hook(self, text: str) -> Optional[str]:
        try:
            payload = json.dumps({
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content":
                     "Kamu copywriter TikTok Indonesia. Tulis 1 kalimat hook dari teks podcast ini "
                     "agar bikin orang stop scroll. Maksimal 12 kata, bahasa gaul. Balas hook saja."},
                    {"role": "user", "content": text[:300]},
                ],
                "max_tokens": 60, "temperature": 0.7,
            }).encode("utf-8")
            req = urllib.request.Request(
                GROQ_CHAT_URL, data=payload,
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}",
                         "User-Agent": "curl/8.5.0"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode())
                return data["choices"][0]["message"]["content"].strip()
        except:
            return None

    def _generate_metadata(self, text: str) -> Optional[dict]:
        try:
            payload = json.dumps({
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content":
                     "Buat title TikTok (maks 60 karakter) dan 5 hashtag relevan. "
                     "Balas JSON saja: {\"title\":\"...\",\"hashtags\":\"#a #b #c #d #e\"}"},
                    {"role": "user", "content": text[:300]},
                ],
                "max_tokens": 100, "temperature": 0.5,
            }).encode("utf-8")
            req = urllib.request.Request(
                GROQ_CHAT_URL, data=payload,
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}",
                         "User-Agent": "curl/8.5.0"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as resp:
                data    = json.loads(resp.read().decode())
                content = re.sub(r'```(?:json)?', '',
                                 data["choices"][0]["message"]["content"]).strip()
                return json.loads(content)
        except:
            return None