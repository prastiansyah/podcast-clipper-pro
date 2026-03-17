"""
AI Full Context Highlight Finder
=================================
Kirim seluruh transcript ke LLM → AI pilih momen terbaik sendiri.

Support provider:
  - Groq (gratis, cepat) — llama-3.3-70b-versatile
  - OpenAI (GPT-4o)
  - Anthropic Claude
  - OpenAI-compatible (custom base_url)
"""

import json
import re
from typing import List, Dict, Optional

# ── Prompt utama — sama spiritnya dengan jipraks tapi lebih fleksibel durasi ──
SYSTEM_PROMPT = """Kamu adalah editor short-form content viral kelas dunia.
Tugasmu: pilih momen TERBAIK dari transcript podcast/video ini untuk dijadikan clip pendek.

KRITERIA PILIH MOMEN (prioritas tinggi ke rendah):
1. KONFLIK / KONTROVERSI — perdebatan, ketegangan, perbedaan pendapat
2. PENGAKUAN PERSONAL — cerita pribadi, kelemahan, momen jujur
3. STATEMENT TAJAM — opini berani, fakta mengejutkan, klaim kuat
4. PUNCHLINE / HUMOR — momen lucu yang tidak terduga
5. STORY ARC LENGKAP — ada setup → konflik → resolusi yang jelas
6. HOOK KUAT — kalimat pembuka yang langsung menarik perhatian

HINDARI:
- Basa-basi / salam pembuka
- Transisi antar topik tanpa payoff
- Penjelasan teknis datar tanpa emosi
- Iklan / sponsor mention

ATURAN DURASI:
- Hitung durasi DARI timestamp asli di transcript
- JANGAN estimasi dari panjang teks
- Jika momen bagus < target durasi → perpanjang dengan konteks sebelum/sesudahnya
- Jika > target durasi → potong bagian filler di tengah

OUTPUT: JSON array SAJA, tidak ada teks lain.
Format setiap item:
{
  "start_time": "HH:MM:SS,mmm",
  "end_time": "HH:MM:SS,mmm",
  "title": "judul singkat max 60 karakter",
  "hook_text": "kalimat hook max 15 kata, bahasa casual",
  "virality_score": 8,
  "reason": "kenapa momen ini viral"
}"""

USER_PROMPT_TEMPLATE = """Platform target: {platform}
Jumlah clip yang diminta: {num_clips}
Target durasi per clip: {duration_target}

TRANSCRIPT:
{transcript}

Hasilkan TEPAT {num_clips} clip terbaik dalam format JSON array.
Pastikan durasi setiap clip sesuai target: {duration_target}"""


def _parse_srt_to_transcript(srt_content: str) -> tuple[str, List[Dict]]:
    """Parse SRT → teks transcript dengan timestamp untuk dikirim ke AI."""
    lines = srt_content.strip().split('\n')
    segments = []
    i = 0
    while i < len(lines):
        # Skip nomor
        if lines[i].strip().isdigit():
            i += 1
            if i < len(lines) and '-->' in lines[i]:
                ts_line = lines[i].strip()
                start_ts, end_ts = ts_line.split(' --> ')
                i += 1
                text_parts = []
                while i < len(lines) and lines[i].strip():
                    text_parts.append(lines[i].strip())
                    i += 1
                text = ' '.join(text_parts)
                if text:
                    segments.append({
                        'start': start_ts.strip(),
                        'end': end_ts.strip(),
                        'text': text
                    })
        i += 1

    # Format transcript untuk AI — include timestamp setiap beberapa segmen
    transcript_lines = []
    for seg in segments:
        transcript_lines.append(f"[{seg['start']}] {seg['text']}")

    return '\n'.join(transcript_lines), segments


def _ts_to_seconds(ts: str) -> float:
    """Convert HH:MM:SS,mmm ke detik."""
    ts = ts.replace(',', '.').replace(';', '.')
    parts = ts.strip().split(':')
    try:
        if len(parts) == 3:
            h, m, s = parts
            return int(h)*3600 + int(m)*60 + float(s)
        elif len(parts) == 2:
            m, s = parts
            return int(m)*60 + float(s)
        return float(parts[0])
    except:
        return 0.0


def _seconds_to_ts(sec: float) -> str:
    """Convert detik ke HH:MM:SS,mmm."""
    h  = int(sec // 3600)
    m  = int((sec % 3600) // 60)
    s  = sec % 60
    ms = int((s % 1) * 1000)
    return f"{h:02d}:{m:02d}:{int(s):02d},{ms:03d}"


def _parse_ai_response(text: str) -> List[Dict]:
    """Parse JSON dari respons AI — robust terhadap markdown/preamble."""
    # Coba ekstrak JSON array dari response
    text = text.strip()

    # Hapus markdown code block
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*', '', text)

    # Cari array JSON
    match = re.search(r'\[.*\]', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Fallback: coba parse langsung
    try:
        return json.loads(text)
    except:
        return []


class AIHighlightFinder:
    """
    Kirim transcript ke AI → dapat timestamp momen terbaik.
    Support: Groq, OpenAI, Claude, custom endpoint.
    """

    def __init__(self, provider: str = "groq", api_key: str = "",
                 model: str = None, log_fn=None):
        self.provider  = provider.lower()
        self.api_key   = api_key
        self.log       = log_fn or print

        # Model defaults per provider
        MODEL_DEFAULTS = {
            "groq":      "llama-3.3-70b-versatile",
            "openai":    "gpt-4o-mini",
            "claude":    "claude-sonnet-4-20250514",
            "anthropic": "claude-sonnet-4-20250514",
        }
        self.model = model or MODEL_DEFAULTS.get(self.provider, "llama-3.3-70b-versatile")

    def find_highlights(self, srt_content: str, num_clips: int = 3,
                        platform: str = "tiktok") -> List[Dict]:
        """
        Analisis SRT → return list of clip timestamps.

        Returns:
            [{"start_time": "...", "end_time": "...", "title": "...",
              "hook_text": "...", "virality_score": 8}]
        """
        transcript, segments = _parse_srt_to_transcript(srt_content)

        if not segments:
            self.log("⚠️ Tidak ada segment di SRT", )
            return []

        # Duration target sesuai platform
        if platform == "ytshort":
            duration_target = "30–58 detik (MAKSIMAL 58 detik, WAJIB)"
        else:
            duration_target = "60–180 detik (target 90–120 detik)"

        user_prompt = USER_PROMPT_TEMPLATE.format(
            platform="TikTok" if platform == "tiktok" else "YouTube Shorts",
            num_clips=num_clips,
            duration_target=duration_target,
            transcript=transcript,
        )

        self.log(f"  🤖 AI Highlight Finder ({self.provider} / {self.model})")
        self.log(f"  📄 Transcript: {len(segments)} segments → kirim ke AI...")

        try:
            raw = self._call_ai(user_prompt)
            clips = _parse_ai_response(raw)

            if not clips:
                self.log("  ⚠️ AI tidak return JSON valid, fallback ke algoritma biasa")
                return []

            self.log(f"  ✅ AI menemukan {len(clips)} momen potensial")

            # Validasi & fix durasi
            validated = self._validate_clips(clips, segments, platform)
            self.log(f"  ✅ {len(validated)} clip lolos validasi durasi")
            return validated

        except Exception as e:
            self.log(f"  ❌ AI Highlight Finder error: {e}")
            return []

    def _call_ai(self, user_prompt: str) -> str:
        """Panggil AI sesuai provider."""
        if self.provider in ("groq", "openai"):
            return self._call_openai_compatible(
                base_url="https://api.groq.com/openai/v1" if self.provider == "groq"
                         else "https://api.openai.com/v1",
                user_prompt=user_prompt
            )
        elif self.provider in ("claude", "anthropic"):
            return self._call_claude(user_prompt)
        else:
            # Fallback ke Groq
            return self._call_openai_compatible(
                base_url="https://api.groq.com/openai/v1",
                user_prompt=user_prompt
            )

    def _call_openai_compatible(self, base_url: str, user_prompt: str) -> str:
        from openai import OpenAI
        client = OpenAI(api_key=self.api_key, base_url=base_url)
        resp = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.7,
            max_tokens=4096,
        )
        return resp.choices[0].message.content

    def _call_claude(self, user_prompt: str) -> str:
        import anthropic
        client = anthropic.Anthropic(api_key=self.api_key)
        msg = client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return msg.content[0].text

    def _validate_clips(self, clips: List[Dict], segments: List[Dict],
                        platform: str) -> List[Dict]:
        """Validasi durasi clip — fix kalau terlalu pendek/panjang."""
        if platform == "ytshort":
            min_dur, max_dur = 30, 58
        else:
            min_dur, max_dur = 45, 180

        valid = []
        for c in clips:
            try:
                start_s = _ts_to_seconds(c.get("start_time", "0:0:0,0"))
                end_s   = _ts_to_seconds(c.get("end_time",   "0:0:0,0"))
                dur     = end_s - start_s

                if dur < 1:
                    continue

                # Terlalu pendek → extend end
                if dur < min_dur:
                    end_s = start_s + min_dur
                    c["end_time"] = _seconds_to_ts(end_s)
                    dur = min_dur

                # Terlalu panjang → trim end
                if dur > max_dur:
                    end_s = start_s + max_dur
                    c["end_time"] = _seconds_to_ts(end_s)
                    dur = max_dur

                c["duration"]        = round(dur, 1)
                c["ai_selected"]     = True
                c["start_seconds"]   = start_s
                c["end_seconds"]     = end_s
                valid.append(c)
            except Exception:
                continue

        return valid