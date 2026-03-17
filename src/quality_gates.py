"""
Quality Gates v2 - FYP-Optimized Filtering
Gate 1: Intentionality   — score, hook, arc cukup kuat?
Gate 2: Duration/Density — durasi & WPM acceptable?
Gate 3: Cold Open        — bisa berdiri sendiri tanpa context?
Gate 4: Diversity        — tidak terlalu mirip clip lain? (NEW)
"""

import re
from typing import List, Dict, Tuple

WEAK_OPENERS = [
    # Hanya pure filler tanpa konten — bukan kata transisi yang valid
    "eh", "ah", "uh", "um", "hmm", "hm",
    "and", "but", "then",  # bahasa Inggris di tengah podcast Indonesia = filler
]

# Kata yang BUKAN weak opener meski sering dianggap filler:
# "nah", "jadi", "oke", "so", "ya" = transisi valid podcast Indonesia
# "gitu", "tapi", "terus" = natural speech marker

# Keyword topic clusters untuk diversity filter
TOPIC_CLUSTERS = {
    "bisnis_uang":  ["bisnis", "usaha", "modal", "untung", "rugi", "uang", "investasi",
                     "startup", "jualan", "bangkrut", "hutang", "tabungan", "finansial"],
    "relationship": ["pacar", "hubungan", "putus", "cinta", "nikah", "gebetan", "mantan",
                     "toxic", "selingkuh", "dikhianati", "patah hati", "cemburu"],
    "karir_kerja":  ["kerja", "kantor", "boss", "resign", "dipecat", "gaji", "promosi",
                     "karir", "interview", "freelance", "remote", "startup"],
    "mental_health":["stress", "anxiety", "depresi", "mental", "burnout", "healing",
                     "overthinking", "insecure", "trauma", "healing", "terapi"],
    "keluarga":     ["orang tua", "ayah", "ibu", "keluarga", "adik", "kakak",
                     "parenting", "anak", "didik", "pola asuh"],
    "sukses_gagal": ["sukses", "gagal", "berhasil", "bangkit", "jatuh", "struggle",
                     "perjuangan", "hampir menyerah", "titik terendah", "comeback"],
    "self_dev":     ["kebiasaan", "habit", "disiplin", "produktif", "mindset",
                     "growth", "belajar", "konsisten", "motivasi", "goals"],
    "agama_hidup":  ["allah", "tuhan", "ibadah", "syukur", "rezeki", "takdir",
                     "hidayah", "doa", "sabar", "ikhlas", "percaya"],
    "kontroversi":  ["kontroversial", "unpopular opinion", "yang jarang dibahas",
                     "semua orang salah", "berani bilang", "fakta pahit"],
    "sosmed_viral": ["viral", "trending", "fyp", "tiktok", "followers", "konten",
                     "influencer", "haters", "cancel", "expose"],
}


class QualityGates:
    def __init__(
        self,
        ruthless_mode: bool = False,
        max_clips:     int  = 5,
        min_score:     float = 0.15,
        min_duration:  float = 15,
        max_duration:  float = 300,  # default tinggi — ikut setting user
    ):
        self.ruthless_mode = ruthless_mode
        self.max_clips     = max_clips
        self.min_score     = min_score if not ruthless_mode else 0.35
        self.min_duration  = min_duration
        self.max_duration  = max_duration
        if ruthless_mode:
            self.max_clips = min(max_clips, 2)

    def filter(self, scored_clips: List[Dict]) -> List[Dict]:
        approved = []
        rejected = []

        # Deteksi SRT-only mode: tidak ada audio_score → skip score gate
        # (score gate hanya reliable kalau ada audio analysis)
        if scored_clips:
            has_audio = any(c.get('audio_score', 0) > 0 for c in scored_clips)
            if not has_audio:
                # SRT-only mode: disable score threshold, pakai hook dan duration saja
                self._srt_only_mode = True
                print(f"  ℹ️  SRT-only mode: Gate 1 score check dinonaktifkan")
            else:
                self._srt_only_mode = False
                # Audio mode: kalau max score masih di bawah threshold, turunkan adaptif
                scores = [c.get('score', 0) for c in scored_clips]
                max_score = max(scores)
                if max_score < self.min_score:
                    self.min_score = max_score * 0.6
                    print(f"  ⚠️  Adaptif threshold: → {self.min_score:.3f}")
        else:
            self._srt_only_mode = False

        for clip in scored_clips:
            # Gate 1-3
            ok1, r1 = self._gate1_intentionality(clip)
            if not ok1:
                rejected.append(f"  ❌ G1 [{clip['start_time']}]: {r1}")
                continue

            ok2, r2 = self._gate2_duration_density(clip)
            if not ok2:
                rejected.append(f"  ❌ G2 [{clip['start_time']}]: {r2}")
                continue

            ok3, r3 = self._gate3_cold_open(clip)
            if not ok3:
                rejected.append(f"  ❌ G3 [{clip['start_time']}]: {r3}")
                continue

            # Gate 4: Diversity (cek terhadap clip yang sudah approved)
            ok4, r4 = self._gate4_diversity(clip, approved)
            if not ok4:
                rejected.append(f"  ⏭️  G4 [{clip['start_time']}]: {r4}")
                continue

            approved.append(clip)

        if rejected:
            print(f"  Rejected {len(rejected)} clips:")
            for r in rejected[:8]:
                print(r)

        # Ruthless: top 20%
        if self.ruthless_mode and approved:
            cutoff   = max(1, int(len(approved) * 0.20))
            approved = approved[:cutoff]

        return approved[:self.max_clips]

    # ── GATE 1: Intentionality ────────────────────────────────

    def _gate1_intentionality(self, clip: Dict) -> Tuple[bool, str]:
        # SRT-only mode: skip score dan hook check (tidak ada audio signal)
        if not getattr(self, '_srt_only_mode', False):
            score = clip.get('score', 0)
            if score < self.min_score:
                return False, f"Score rendah ({score:.3f} < {self.min_score:.3f})"

            has_audio = clip.get('audio_score', 0) > 0
            if has_audio:
                hook_score = clip.get('hook_score', 0)
                if hook_score < 0.08 and not self.ruthless_mode:
                    return False, f"Hook lemah ({hook_score:.3f})"

        if clip['word_count'] < 15:
            return False, f"Kata terlalu sedikit ({clip['word_count']})"

        return True, "OK"

    # ── GATE 2: Duration & Density ───────────────────────────

    def _gate2_duration_density(self, clip: Dict) -> Tuple[bool, str]:
        dur = clip['duration']
        if dur < self.min_duration:
            return False, f"Terlalu pendek ({dur:.0f}s < {self.min_duration:.0f}s)"
        if dur > self.max_duration:
            return False, f"Terlalu panjang ({dur:.0f}s > {self.max_duration:.0f}s)"

        wpm = (clip['word_count'] / dur) * 60
        if wpm < 35:
            return False, f"Terlalu banyak silence (WPM: {wpm:.0f})"
        if wpm > 250:
            return False, f"Terlalu cepat (WPM: {wpm:.0f})"

        return True, "OK"

    # ── GATE 3: Cold Open ─────────────────────────────────────

    def _gate3_cold_open(self, clip: Dict) -> Tuple[bool, str]:
        text = clip['text'].strip()
        if not text:
            return False, "Tidak ada teks"

        words       = text.split()
        first_word  = words[0].lower().rstrip('.,!?') if words else ''

        # Non-ruthless: cek minimal — hanya reject kalau jelas mid-sentence
        if not self.ruthless_mode:
            # Reject kalau dimulai dengan pronoun/konjungsi tanpa konteks
            mid_signals = [r"^-nya\b", r"^nya\b", r"^,", r"^\.\.\."]
            for sig in mid_signals:
                if re.match(sig, text.lower()):
                    return False, "Dimulai mid-sentence"
            return True, "OK"

        # 3+ filler di awal = reject
        first_5 = ' '.join(words[:5]).lower()
        weak_count = sum(1 for w in WEAK_OPENERS if first_5.startswith(w + ' '))
        if weak_count >= 3:
            return False, f"Terlalu banyak filler di awal"

        # Cek apakah terlihat mid-sentence
        MID_SIGNALS = [r"^nya\b", r"^-nya\b"]
        for sig in MID_SIGNALS:
            if re.match(sig, text.lower()):
                return False, "Dimulai mid-sentence"

        return True, "OK"

    # ── GATE 4: Diversity ─────────────────────────────────────

    def _gate4_diversity(self, clip: Dict, approved: List[Dict]) -> Tuple[bool, str]:
        """
        Pastikan clip tidak terlalu mirip dengan clip yang sudah approved.
        Cek dari 2 sisi:
        1. Topic cluster overlap — tema yang sama
        2. Text similarity — kata-kata yang sama
        """
        if not approved:
            return True, "OK"

        clip_topic  = self._get_topic(clip['text'])
        clip_words  = set(clip['text'].lower().split())

        for prev in approved:
            prev_topic = self._get_topic(prev['text'])

            # Gunakan timestamp overlap — lebih reliable dari word similarity
            # Clips overlap > 50% durasi = terlalu mirip
            overlap = max(0, min(clip['end'], prev['end']) - max(clip['start'], prev['start']))
            shorter = min(clip['duration'], prev['duration'])
            time_sim = overlap / shorter if shorter > 0 else 0
            if time_sim > 0.5:
                return False, f"Timestamp terlalu overlap ({time_sim:.0%})"

            # Topic cluster sama: cek word overlap tapi threshold lebih tinggi
            if clip_topic and prev_topic and clip_topic == prev_topic:
                prev_words = set(prev['text'].lower().split())
                common = clip_words & prev_words
                sim    = len(common) / max(len(clip_words | prev_words), 1)
                if sim > 0.80:  # hanya reject kalau sangat mirip
                    return False, f"Konten identik (topic: {clip_topic}, sim: {sim:.0%})"

        return True, "OK"

    def _get_topic(self, text: str) -> str:
        """Deteksi topic cluster dari teks"""
        lower = text.lower()
        for topic, keywords in TOPIC_CLUSTERS.items():
            hits = sum(1 for kw in keywords if kw in lower)
            if hits >= 2:
                return topic
        return ""