"""
AI Scorer - Groq (Llama) powered clip scoring
Groq: gratis, super cepat (~0.3s/clip)
"""

import json
import urllib.request
import urllib.error
import re
from typing import List, Dict, Optional, Callable


GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

GROQ_MODEL_CANDIDATES = [
    "llama-3.3-70b-versatile",          # paling pintar, prioritas utama
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "llama-3.1-8b-instant",             # fallback kalau 70B kena rate limit
    "gemma2-9b-it",
]

# Header mirip curl — bypass Cloudflare Python UA filter
HEADERS = {
    "Content-Type":  "application/json",
    "User-Agent":    "curl/8.5.0",
    "Accept":        "*/*",
}

SYSTEM_PROMPT = """Kamu SENIOR EDITOR TikTok/Reels Indonesia dengan 10 tahun pengalaman.
Tugasmu: nilai potensi STOP-SCROLL sebuah clip podcast untuk TikTok/Reels Indonesia.

SCORE TINGGI (70-100) — clip yang bikin orang berhenti scroll:
① Konflik/drama nyata — pertengkaran, pengkhianatan, keputusan berat
② Pengakuan emosional — "gua pernah...", "jujur nih...", hampir bangkrut/mati/gagal
③ Plot twist — "ternyata...", "yang gua nggak tau adalah...", fakta mengejutkan
④ Opini berani/kontroversial — berani bilang yang orang lain takut bilang
⑤ Punchline kuat — humor yang build-up dengan baik, ada setup → payoff
⑥ Insight viral — cara pandang baru yang bikin penonton "ohh gitu ya!"
⑦ Angka/statistik mengejutkan — "80% orang...", "gua rugi 500 juta..."
⑧ Cerita lengkap — ada awal, konflik, resolusi dalam satu clip

SCORE RENDAH (0-40) — clip yang orang skip:
✗ Basa-basi tanpa konten ("iya betul", "nah jadi gitu", transisi)
✗ Penjelasan teknis membosankan tanpa emosi
✗ Topik tidak selesai — clip berakhir tanpa resolusi
✗ Tidak ada hook di 5 detik pertama
✗ Terlalu banyak filler ("em", "uh", "ya ya ya")

PENTING: Bahasa Indonesia casual/gaul = normal untuk podcast. Jangan penalti ini.
"Nah", "Jadi", "Gua" = bukan filler, ini gaya bicara natural Indonesia.

Output HANYA JSON, tanpa teks lain:
{
  "score": <0-100>,
  "type": "<Konflik|Pengakuan|Twist|Statement|Punchline|Insight|Statistik|Edukasi|Weak>",
  "hook_quality": "<strong|medium|weak>",
  "reason": "<alasan singkat bahasa Indonesia, max 15 kata>",
  "first_3sec": "<5-8 kata pertama clip>"
}"""


class AIScorer:
    def __init__(self, api_key: str, log_fn: Callable = None):
        self.api_key = api_key.strip()
        self.log     = log_fn or print
        self._cache  = {}
        self._model  = None

    def is_valid(self) -> bool:
        return bool(self.api_key) and self.api_key.startswith("gsk_")

    def test_connection(self) -> tuple:
        if not self.api_key:
            return False, "❌ API key kosong"

        for model in GROQ_MODEL_CANDIDATES:
            try:
                payload = json.dumps({
                    "model":      model,
                    "messages":   [{"role": "user", "content": "Say OK"}],
                    "max_tokens": 5,
                }).encode("utf-8")

                headers = {**HEADERS, "Authorization": f"Bearer {self.api_key}"}
                req = urllib.request.Request(
                    GROQ_API_URL,
                    data    = payload,
                    headers = headers,
                    method  = "POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    resp.read()
                    self._model = model
                    return True, f"✅ Connected! Model: {model}"

            except urllib.error.HTTPError as e:
                try:
                    body = json.loads(e.read().decode())
                    msg  = body.get("error", {}).get("message", "")
                except:
                    msg = ""
                if e.code == 401:
                    return False, "❌ API key salah"
                if e.code == 403:
                    return False, f"❌ 403: {msg[:120]}"
                continue
            except Exception:
                continue

        return False, "❌ Semua model gagal"

    def score_clips(self, candidates: List[Dict],
                    pre_filter_ratio: float = 1.0) -> List[Dict]:
        if not self.is_valid():
            self.log("  ⚠️  Groq key tidak valid, skip AI scoring", kind="warning")
            return candidates

        if not candidates:
            return candidates

        if not self._model:
            ok, msg = self.test_connection()
            if not ok:
                self.log(f"  ⚠️  {msg}", kind="warning")
                return candidates

        sorted_clips = sorted(candidates, key=lambda x: x.get('score', 0), reverse=True)
        n_ai         = max(1, int(len(sorted_clips) * pre_filter_ratio))
        ai_clips     = sorted_clips[:n_ai]
        skip_clips   = sorted_clips[n_ai:]

        self.log(f"  🤖 Groq AI scoring {n_ai}/{len(candidates)} clips...", kind="info")

        results = []
        for i, clip in enumerate(ai_clips, 1):
            self.log(f"  🤖 [{i}/{n_ai}] Analyzing...", kind="info")
            ai_result = self._score_single(clip)
            clip = clip.copy()
            if ai_result:
                kw_score = clip.get('score', 0)
                ai_score = ai_result['score'] / 100.0
                blended  = round(ai_score * 0.60 + kw_score * 0.40, 3)
                clip['score']         = blended
                clip['ai_score']      = ai_result['score']
                clip['ai_type']       = ai_result.get('type', '')
                clip['ai_reason']     = ai_result.get('reason', '')
                clip['ai_hook']       = ai_result.get('first_3sec', '')
                clip['hook_quality']  = ai_result.get('hook_quality', '')
                clip['dominant_type'] = f"🤖 {ai_result.get('type', 'AI')}"
                clip['scored_by_ai']  = True
            else:
                clip['scored_by_ai'] = False
            results.append(clip)

        for clip in skip_clips:
            clip = clip.copy()
            clip['scored_by_ai'] = False
            results.append(clip)

        results.sort(key=lambda x: x.get('score', 0), reverse=True)
        ai_count = sum(1 for c in results if c.get('scored_by_ai'))
        self.log(f"  ✅ AI scoring done! {ai_count} clips di-score AI", kind="success")
        return results

    def _score_single(self, clip: Dict) -> Optional[Dict]:
        text = clip.get('text', '').strip()
        if not text:
            return None

        cache_key = text[:200]
        if cache_key in self._cache:
            return self._cache[cache_key]

        if len(text) > 600:
            text = text[:600] + "..."

        start_min = int(clip.get('start', 0) // 60)
        start_sec = int(clip.get('start', 0) % 60)
        prompt = (
            f"Analisis clip podcast berikut untuk TikTok Indonesia:\n\n"
            f"DURASI: {clip.get('duration', 0):.0f} detik | POSISI: {start_min}:{start_sec:02d}\n"
            f"TEKS:\n{text}\n\n"
            f"Score dari 0-100 sebagai konten stop-scroll TikTok."
        )

        try:
            response = self._call_api(prompt)
            if not response:
                return None
            result = self._parse_json(response)
            if result:
                self._cache[cache_key] = result
            return result
        except Exception as e:
            self.log(f"  ⚠️  AI error: {str(e)[:80]}", kind="warning")
            return None

    def _call_api(self, user_message: str, max_tokens: int = 200) -> Optional[str]:
        payload = json.dumps({
            "model":       self._model or GROQ_MODEL_CANDIDATES[0],
            "messages":    [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_message},
            ],
            "max_tokens":  max_tokens,
            "temperature": 0.1,
        }).encode("utf-8")

        headers = {**HEADERS, "Authorization": f"Bearer {self.api_key}"}
        req = urllib.request.Request(
            GROQ_API_URL,
            data    = payload,
            headers = headers,
            method  = "POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode())
                msg  = body.get("error", {}).get("message", "")
            except:
                msg = ""
            raise Exception(f"HTTP {e.code}: {msg[:80]}")

    def _parse_json(self, text: str) -> Optional[Dict]:
        m = re.search(r'\{[^{}]+\}', text, re.DOTALL)
        if m:
            try:
                result = json.loads(m.group())
                if 'score' in result:
                    result['score'] = max(0, min(100, int(result.get('score', 0))))
                    return result
            except:
                pass
        try:
            return json.loads(text)
        except:
            return None