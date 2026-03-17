"""
AI Enhancer v2 - AI yang tau persis aturan scoring kita
- AI Scoring Boost pakai rules kita sebagai panduan
- Hook Rewriter
- Title & Hashtag Generator
"""
import json
import urllib.request
import urllib.error
from typing import List, Dict, Optional


# ── Ringkasan aturan kita untuk dikirim ke AI ─────────────────
SCORING_RULES_CONTEXT = """
Kamu adalah expert TikTok/Reels Indonesia content analyzer.

SISTEM SCORING YANG KITA GUNAKAN (gunakan ini sebagai panduan):

=== HOOK (35% dari total score) ===
Nilai TINGGI jika kalimat pertama mengandung:
- Confession: "gua mau jujur", "gua pernah bangkrut", "ini rahasia"
- Shock: "nggak ada yang tau", "kebanyakan orang salah", "ternyata"
- Controversy: "unpopular opinion", "banyak orang bakal marah"
- Curiosity gap: "ada satu hal yang", "tunggu sampai akhir"
- Number hook: "5 hal yang", "ada 3 cara"
- Story opener: "waktu itu", "tahun lalu gua"
- Direct address: "buat lo yang lagi", "lo harus tau"
- Ekspresi gaul kuat: "gila sih", "parah banget", "ga bohong", "serius?"

Nilai RENDAH jika dimulai dengan: "jadi", "nah", "oke", "halo", "terus"

=== STORY ARC (20% dari total score) ===
FYP butuh clip yang punya cerita LENGKAP:
- Setup (awal): "awalnya", "waktu itu", "ceritanya", "dulu"
- Konflik (tengah): "tiba-tiba", "masalahnya", "hampir", "gagal", "hancur"
- Resolusi (akhir): "akhirnya", "lesson learned", "sekarang gua", "dari situ"
Clip dengan 3 elemen = score tertinggi.
Clip terpotong di tengah tanpa resolusi = score rendah.

=== EMOTIONAL PUNCH (15%) ===
Kata dengan nilai tinggi: "hancur", "trauma", "dikhianati", "hampir mati",
"nangis", "putus asa", "gak percaya", "gila banget", "parah sih", "buset"

=== RETENTION (10%) ===
Ada signal yang bikin orang nonton sampai habis:
"dan yang lebih gila", "belum selesai", "tapi tunggu dulu",
"yang lebih parahnya", "nah di sinilah", "coba tebak"

=== PENALTIES ===
- Banyak filler words (eh, um, gitu, sih): kurangi score
- Dimulai mid-sentence atau keputus: kurangi score signifikan
- Tidak ada resolusi/ending: kurangi score
- Konten terlalu generik tanpa personal story: kurangi score
"""


class AIEnhancer:
    def __init__(self, api_key: str, provider: str = "anthropic", log_fn=None):
        self.api_key  = api_key.strip()
        self.provider = provider
        self.log      = log_fn or print
        self.enabled  = bool(self.api_key)

        if not self.enabled:
            self.log("  ⚠️  Tidak ada API key — AI mode dinonaktifkan")

    # ─────────────────────────────────────────────────────────
    # AI SCORING BOOST — Pakai rules kita
    # ─────────────────────────────────────────────────────────

    def boost_scores(self, clips: List[Dict]) -> List[Dict]:
        """
        AI re-evaluasi clip menggunakan rules scoring kita.
        Blend: 60% rule-based + 40% AI → hasil lebih akurat & konsisten.
        """
        if not self.enabled:
            return clips

        self.log(f"  🤖 AI scoring {len(clips)} clips (pakai rules kita)...")
        enriched = []
        for i, clip in enumerate(clips, 1):
            clip = clip.copy()
            try:
                ai_result = self._ai_score_clip(clip)
                ai_score  = ai_result['score']
                ai_reason = ai_result.get('reason', '')
                ai_detail = ai_result.get('detail', {})

                original = clip.get('score', 0)
                blended  = round(original * 0.60 + ai_score * 0.40, 3)

                clip['score_original'] = original
                clip['score_ai']       = ai_score
                clip['score']          = blended
                clip['ai_reason']      = ai_reason
                clip['ai_detail']      = ai_detail

                # Log perbandingan
                change = "↑" if blended > original else "↓" if blended < original else "="
                self.log(f"  Clip {i}: {original:.2f} {change} {blended:.2f} | AI: {ai_score:.2f} | {ai_reason[:50]}")

            except Exception as e:
                self.log(f"  ⚠️  Clip {i} AI score gagal: {e}")
            enriched.append(clip)

        # Re-sort setelah AI scoring
        enriched.sort(key=lambda x: x['score'], reverse=True)
        return enriched

    def _ai_score_clip(self, clip: Dict) -> Dict:
        text       = clip.get('text', '')[:500]
        hook_prev  = clip.get('hook_preview', text[:80])
        rb_score   = clip.get('score', 0)
        rb_hook    = clip.get('hook_score', 0)
        rb_arc     = clip.get('arc_score', 0)
        rb_ret     = clip.get('retention_score', 0)
        duration   = clip.get('duration_seconds', 0)
        start_time = clip.get('start_time', '00:00:00')

        prompt = f"""{SCORING_RULES_CONTEXT}

---
CLIP YANG PERLU DI-EVALUATE:
Timestamp: {start_time}
Durasi: {duration} detik
Hook (kalimat pertama): "{hook_prev}"
Teks lengkap: "{text}"

Rule-based scores (untuk referensi):
- Overall: {rb_score:.2f}
- Hook: {rb_hook:.2f}  
- Story Arc: {rb_arc:.2f}
- Retention: {rb_ret:.2f}

TUGASMU:
Evaluasi clip ini berdasarkan sistem scoring di atas.
Apakah rule-based score sudah tepat? Koreksi jika perlu.

Pertimbangkan:
1. Apakah hook benar-benar stop-scroll worthy?
2. Apakah ada story arc yang lengkap (setup-konflik-resolusi)?
3. Apakah ada momen yang bikin orang nonton sampai habis?
4. Apakah clip ini bisa berdiri sendiri tanpa context sebelumnya?
5. Seberapa besar potensi FYP di TikTok Indonesia?

Output JSON only:
{{
  "score": 0.75,
  "reason": "alasan singkat 1 kalimat",
  "detail": {{
    "hook": 0.8,
    "arc": 0.6,
    "retention": 0.5,
    "standalone": true,
    "fyp_potential": "high"
  }}
}}"""

        response = self._call_api(prompt, max_tokens=200)
        import re
        match = re.search(r'\{.*?\}', response, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
                score = float(data.get('score', 0.5))
                # Clamp 0-1
                score = max(0.0, min(1.0, score))
                return {
                    'score':  score,
                    'reason': data.get('reason', ''),
                    'detail': data.get('detail', {})
                }
            except:
                pass
        return {'score': rb_score, 'reason': 'parse error', 'detail': {}}

    # ─────────────────────────────────────────────────────────
    # HOOK REWRITER
    # ─────────────────────────────────────────────────────────

    def rewrite_hooks(self, clips: List[Dict]) -> List[Dict]:
        if not self.enabled:
            return clips

        self.log(f"  🤖 Rewriting hooks {len(clips)} clips...")
        enriched = []
        for i, clip in enumerate(clips, 1):
            clip = clip.copy()
            try:
                hooks = self._generate_hooks(clip)
                clip['ai_hooks'] = hooks
                self.log(f"  ✅ Clip {i}: {hooks[0][:50]}...")
            except Exception as e:
                self.log(f"  ⚠️  Clip {i} hook gagal: {e}")
                clip['ai_hooks'] = []
            enriched.append(clip)
        return enriched

    def _generate_hooks(self, clip: Dict) -> List[str]:
        text      = clip.get('text', '')[:600]
        hook_prev = clip.get('hook_preview', text[:100])
        arc_score = clip.get('arc_score', 0)
        dominant  = clip.get('dominant_type', '')

        prompt = f"""Kamu copywriter viral TikTok Indonesia.

Transkrip clip podcast:
"{text}"

Hook asli: "{hook_prev}"
Dominant type: {dominant}
Story arc score: {arc_score:.2f}

Buat 3 hook caption yang bikin orang STOP SCROLL.
Rules:
- Max 12 kata per hook
- Bahasa Indonesia natural/gaul
- Jangan mulai dengan "Jadi", "Nah", "Oke"
- Tiap hook pakai strategi berbeda:
  Hook 1: Confession/shock ("Gua mau jujur..." / "Ga ada yang tau...")
  Hook 2: Curiosity gap ("Ada 1 hal yang..." / "Tunggu sampe lo denger...")
  Hook 3: Relatable/direct ("Lo pernah ngerasa..." / "Buat lo yang lagi...")

Output JSON array: ["Hook 1", "Hook 2", "Hook 3"]
JSON only."""

        response = self._call_api(prompt)
        import re
        match = re.search(r'\[.*?\]', response, re.DOTALL)
        if match:
            try:
                hooks = json.loads(match.group())
                return [h for h in hooks[:3] if h]
            except:
                pass
        return [hook_prev]

    # ─────────────────────────────────────────────────────────
    # TITLE & HASHTAG
    # ─────────────────────────────────────────────────────────

    def generate_metadata(self, clips: List[Dict]) -> List[Dict]:
        if not self.enabled:
            return clips

        self.log(f"  🤖 Generating titles & hashtags...")
        enriched = []
        for i, clip in enumerate(clips, 1):
            clip = clip.copy()
            try:
                meta = self._generate_meta(clip)
                clip['ai_title']    = meta.get('title', '')
                clip['ai_hashtags'] = meta.get('hashtags', [])
                self.log(f"  ✅ Clip {i}: {meta.get('title','')[:40]}")
            except Exception as e:
                self.log(f"  ⚠️  Metadata clip {i} gagal: {e}")
            enriched.append(clip)
        return enriched

    def _generate_meta(self, clip: Dict) -> Dict:
        text   = clip.get('text', '')[:400]
        hooks  = clip.get('ai_hooks', [])
        hook   = hooks[0] if hooks else clip.get('hook_preview', '')[:100]
        domain = clip.get('dominant_type', 'story')

        prompt = f"""Kamu content creator TikTok Indonesia.

Hook: "{hook}"
Dominant type: {domain}
Transkrip: "{text[:300]}"

Buat:
1. Title TikTok (max 30 karakter, bikin penasaran)
2. 10 hashtag relevan (mix: viral + niche + Indo)
   Include: #podcast #podcastclips #podcastindonesia + hashtag spesifik topik

Output JSON: {{"title": "...", "hashtags": ["#tag1", "#tag2", ...]}}
JSON only."""

        response = self._call_api(prompt, max_tokens=250)
        import re
        match = re.search(r'\{.*?\}', response, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except:
                pass
        return {}

    # ─────────────────────────────────────────────────────────
    # API CALLER
    # ─────────────────────────────────────────────────────────

    def _call_api(self, prompt: str, max_tokens: int = 400) -> str:
        if self.provider == "anthropic":
            return self._call_anthropic(prompt, max_tokens)
        return self._call_openai(prompt, max_tokens)

    def _call_anthropic(self, prompt: str, max_tokens: int) -> str:
        url  = "https://api.anthropic.com/v1/messages"
        data = json.dumps({
            "model":      "claude-haiku-4-5-20251001",
            "max_tokens": max_tokens,
            "messages":   [{"role": "user", "content": prompt}]
        }).encode()

        req = urllib.request.Request(url, data=data, headers={
            "Content-Type":      "application/json",
            "x-api-key":         self.api_key,
            "anthropic-version": "2023-06-01"
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())['content'][0]['text']

    def _call_openai(self, prompt: str, max_tokens: int) -> str:
        url  = "https://api.openai.com/v1/chat/completions"
        data = json.dumps({
            "model":      "gpt-4o-mini",
            "max_tokens": max_tokens,
            "messages":   [{"role": "user", "content": prompt}]
        }).encode()

        req = urllib.request.Request(url, data=data, headers={
            "Content-Type":  "application/json",
            "Authorization": f"Bearer {self.api_key}"
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())['choices'][0]['message']['content']

    def test_connection(self) -> tuple:
        if not self.api_key:
            return False, "API key kosong"
        try:
            self._call_api("Reply 'OK' only.", max_tokens=10)
            return True, f"✅ Koneksi {self.provider} berhasil!"
        except urllib.error.HTTPError as e:
            if e.code == 401: return False, "❌ API key tidak valid"
            if e.code == 429: return False, "❌ Rate limit / quota habis"
            return False, f"❌ HTTP Error {e.code}"
        except Exception as e:
            return False, f"❌ Error: {e}"
