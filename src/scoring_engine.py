"""
Scoring Engine v4 - Stop-Scroll Optimized
Filosofi: 3 detik pertama harus bikin orang berhenti scroll.

5 Content Type yang proven stop scroll:
1. Q&A Berbobot    — pertanyaan + jawaban substantif dalam 1 clip
2. Fun Fact        — angka, statistik, fakta mengejutkan
3. Strong Statement — opini bold, unpopular opinion, konklusi kuat
4. Confession/Story — pengakuan personal, cerita emosional
5. Edukasi         — how-to, tips, penjelasan step-by-step

Engine baru:
- Score tiap clip berdasarkan 5 type di atas
- Pilih TYPE yang paling cocok, bukan gabungan semua
- Penalty keras untuk clip yang tidak masuk satupun type
- Bonus besar untuk hook 3 detik pertama yang kuat
"""

import re
from typing import List, Dict, Tuple


# ═══════════════════════════════════════════════════════════════
# TYPE 1: Q&A BERBOBOT
# Pertanyaan yang diikuti jawaban substantif
# ═══════════════════════════════════════════════════════════════

QA_QUESTION_PATTERNS = [
    # Pertanyaan langsung
    r"(kenapa|mengapa|apa (alasan|sebab))\b",
    r"(gimana|bagaimana) (cara|bisa|caranya|mungkin|lo|kamu)",
    r"(apa|apakah) (yang|itu|ini|bedanya|maksudnya|artinya|sebenarnya)",
    r"(kapan|sejak kapan|sampai kapan)\b",
    r"(siapa|siapakah)\b",
    r"(berapa|seberapa)\b",
    r"(boleh|bisa|harus|perlu) (ga|gak|nggak|tidak)\?",
    r"\bwhy\b|\bhow\b|\bwhat\b|\bwhen\b|\bwho\b",
    # Pertanyaan retoris berbobot
    r"(pernah nggak|pernah ga) (lo|kamu|kalian)",
    r"(lo|kamu) (tau ga|tahu gak|sadar ga) (bahwa|kalau|kalo)",
    r"(emang|memang) (kenapa|apa|gimana|bisa)",
    r"coba (pikir|bayangin|bayangkan|tanya)",
]

QA_ANSWER_SIGNALS = [
    # Jawaban langsung
    "jawabannya", "jawaban gua", "simpelnya", "gampangnya",
    "karena", "karena itu", "makanya", "itulah kenapa",
    "alasannya", "sebabnya", "faktanya", "ternyata",
    "yang perlu lo tau", "yang harus lo pahami",
    "intinya", "pointnya", "intinya adalah", "kesimpulannya",
    "sebenarnya", "sebenernya", "yang bener adalah",
    "gua kasih tau", "gua jelasin", "gua ceritain",
    "rahasianya", "triknya", "kuncinya",
    "buktinya", "contohnya", "misalnya",
    "studi bilang", "riset menunjukkan", "data bilang",
    "pengalaman gua", "gua udah buktiin", "terbukti",
    # Transisi jawaban
    "nah, jadi", "nah makanya", "dan itu karena",
    "so basically", "basically", "essentially",
    "jadi gini", "jadi begini", "gini loh",
]

# ═══════════════════════════════════════════════════════════════
# TYPE 2: FUN FACT / STATISTIK / ANGKA MENGEJUTKAN
# ═══════════════════════════════════════════════════════════════

FUNFACT_PATTERNS = [
    r"\b\d+[\.,]?\d*\s*(persen|%|juta|miliar|triliun|ribu|ratus)\b",
    r"\b(tahun|bulan|minggu|hari|jam) ke[-\s]?\d+\b",
    r"\b\d+\s*(dari|orang|perusahaan|negara|kali|x)\b",
    r"\b(1 dari|satu dari)\s*\d+\b",
    r"\b(setiap|per) (detik|menit|jam|hari|bulan|tahun)\b",
]

FUNFACT_SIGNALS = [
    "tahukah kamu", "tahukah lo", "tau ga", "tau gak",
    "fun fact", "fakta menarik", "fakta unik", "fakta mengejutkan",
    "ini gila banget", "ini yang bikin gua kaget",
    "ternyata", "rupanya", "siapa sangka",
    "nggak banyak yang tau", "ga banyak yang tau",
    "studi menunjukkan", "penelitian bilang", "data menunjukkan",
    "terbukti secara ilmiah", "secara sains",
    "angka ini", "statistik ini", "fakta ini",
    "yang mengejutkan", "yang bikin kaget", "diluar dugaan",
    "rekor", "terbesar", "terkecil", "tertinggi", "terendah",
    "paling", "nomor satu", "ranking", "peringkat",
    "di dunia", "di indonesia", "di asia",
    "lebih dari", "hampir", "nyaris", "sekitar",
]

# ═══════════════════════════════════════════════════════════════
# TYPE 3: STRONG STATEMENT / OPINI BOLD
# Konklusi kuat yang bikin orang mikir / pro-kontra
# ═══════════════════════════════════════════════════════════════

STRONG_STATEMENT_PATTERNS = [
    r"(unpopular opinion|hot take|controversial|kontroversial)",
    r"(gua berani|berani bet|gua yakin|gua percaya banget)",
    r"(berhenti|stop) (percaya|lakuin|dengerin|ikutin)",
    r"(semua orang|kebanyakan orang|mayoritas) (salah|keliru|ga ngerti)",
    r"(ini|yang ini) (paling penting|game changer|beda|berbeda)",
    r"(kesalahan terbesar|pelajaran terbesar|insight terbesar)",
    r"(kalau|kalo) (gua|lo) (jujur|jujurnya|mau jujur)",
    r"(ga ada|tidak ada) (yang|orang) (kasih tau|bilang|ceritain)",
    r"(sistem|cara pikir|mindset|paradigma) (ini|yang) (salah|rusak|toxic)",
    r"(truth|the truth|faktanya) (adalah|itu|tuh)\b",
]

STRONG_STATEMENT_SIGNALS = [
    "dan gua percaya", "dan gua yakin", "gua berani bilang",
    "ini yang bikin", "yang bikin gua berubah",
    "titik balik", "game changer", "life changing",
    "yang selama ini", "yang ga pernah diajarkan",
    "sekolah ga ngajarin", "ga diajarkan di sekolah",
    "yang orang ga mau denger", "yang mungkin ga lo suka",
    "tapi ini kenyataannya", "tapi faktanya",
    "red flag", "toxic", "manipulatif", "gaslighting",
    "privilege", "bias", "sistemik",
    "mindset", "paradigma", "cara pandang",
    "fundamental", "dasarnya", "akar masalahnya",
    "ini bukan soal", "ini lebih dari sekadar",
    "lo salah", "kita semua salah", "gua juga pernah salah",
    "gua nyesel", "andai tahu", "seandainya",
]

# ═══════════════════════════════════════════════════════════════
# TYPE 4: CONFESSION / PERSONAL STORY
# Pengakuan personal, cerita emosional, momen jujur
# ═══════════════════════════════════════════════════════════════

CONFESSION_PATTERNS = [
    r"(gua|saya|aku) (mau|harus|perlu) (jujur|ngaku|cerita|bilang)",
    r"(jujur|jujurnya|terus terang),?\s*(gua|saya|aku)",
    r"(gua|saya|aku) (pernah|hampir|nyaris|sempat) (gagal|bangkrut|mati|hancur|nangis)",
    r"(ini|itu) (rahasia|confession|pengakuan|cerita) gua",
    r"(belum pernah|ga pernah) gua (cerita|bilang|ngomong) (ini|soal ini)",
    r"(yang|hal yang) (ga|nggak) (banyak|semua orang) (tau|tahu) (tentang gua|soal gua)",
    r"(gua|saya) (ditipu|dibohongi|dikhianati|dipecat|ditinggal)",
    r"(waktu itu|saat itu|ketika itu) gua (ngerasa|merasa|pikir|kira)",
]

CONFESSION_SIGNALS = [
    "gua hampir menyerah", "gua nyaris bangkrut", "gua sempat mau",
    "yang ga banyak tau", "yang belum gua ceritain",
    "nangis", "nangis sesenggukan", "down banget", "desperate",
    "kehilangan", "ditinggal", "sendirian", "gelap",
    "hampir mati", "hampir ga ada", "titik paling rendah",
    "paling gelap", "paling hancur", "paling susah",
    "gua bangkrut", "gua rugi", "gua gagal",
    "ditipu", "dibohongi", "dikhianati", "dimanfaatin",
    "shame", "malu banget", "memalukan",
    "dulu gua", "dulu banget gua", "zaman dulu gua",
    "pertama kalinya gua", "pertama kali dalam hidup gua",
    "ga pernah gua bayangin", "ga pernah kepikiran",
    "dan itu yang bikin gua", "dari situ gua berubah",
    "paling susah", "cobaan terberat", "ujian terbesar",
]

# ═══════════════════════════════════════════════════════════════
# TYPE 5: EDUKASI / HOW-TO / TIPS ACTIONABLE
# Konten yang ngajarin sesuatu yang bisa langsung dipraktekkan
# ═══════════════════════════════════════════════════════════════

EDUCATION_PATTERNS = [
    r"(cara|caranya|langkah) (untuk|buat|agar|supaya)",
    r"(tips|trick|trik|hack|hacks) (untuk|buat|agar)",
    r"(pertama|kedua|ketiga|keempat|kelima)[,\s]",
    r"(langkah|step) (pertama|kedua|ke[-\s]?\d+)[,\s]",
    r"\b(1\.|2\.|3\.)\s",
    r"(lo bisa|kamu bisa|cara lo) (mulai|lakuin|coba|apply)",
    r"(hindari|jangan|stop) (melakukan|lakuin|buat)\b",
    r"(seharusnya|sebaiknya|idealnya) (lo|kamu|kita)\b",
    r"(pelajaran|lesson) (yang|dari) (gua|ini|itu)\b",
    r"(rumus|formula|framework|model) (untuk|nya|ini)\b",
]

EDUCATION_SIGNALS = [
    "caranya gampang", "caranya simpel", "ini caranya",
    "yang lo harus lakuin", "yang lo perlu lakuin",
    "actionable", "practical", "bisa langsung dipraktekkin",
    "pertama", "yang pertama", "langkah pertama",
    "setelah itu", "lalu", "kemudian", "terus",
    "dan yang terakhir", "yang terakhir",
    "tips nya adalah", "triknya adalah", "rahasianya adalah",
    "lo harus tau", "lo perlu tau", "penting buat lo tau",
    "note ini", "catatin ini", "inget ini",
    "jangan lupa", "yang sering dilupain",
    "kesalahan umum", "yang sering salah",
    "contoh kasusnya", "contoh nyatanya", "real case",
    "implementasinya", "aplikasinya", "penerapannya",
    "habis dengerin ini", "setelah nonton ini",
    "lo bakal bisa", "lo bisa langsung",
]

# ═══════════════════════════════════════════════════════════════
# HOOK STRENGTH — 3 detik pertama
# ═══════════════════════════════════════════════════════════════

KILLER_HOOKS = [
    # Pattern yang proven stop scroll di 3 detik pertama
    r"(gua mau|gua harus|gua perlu) (jujur|ngaku|cerita)\b",
    r"(ini|ada) (rahasia|fakta|cerita) yang\b",
    r"(nggak|ga|tidak) (banyak|ada) yang (tau|tahu|sadar)\b",
    r"(gua|saya) (hampir|nyaris|pernah) (gagal|mati|bangkrut|hancur)\b",
    r"(kenapa|mengapa) (lo|kamu|kebanyakan orang) (selalu|masih|sering|terus)\b",
    r"(kalau|kalo) lo (masih|sering|pernah) (ngelakuin|lakuin|buat)\b",
    r"(pernah nggak|pernah ga) lo (ngerasa|merasa|mikir|bayangin)\b",
    r"(ini|itu) yang (bikin|membuat) gua\b",
    r"(\\d+) (hal|cara|tips|alasan|pelajaran|fakta) yang\b",
    r"(unpopular opinion|hot take)[:\s]",
    r"(stop|berhenti) (percaya|dengerin|lakuin)\b",
]

WEAK_HOOKS = {
    "jadi", "nah", "oke", "ok", "baik", "baiklah",
    "halo", "hai", "selamat", "ya", "iya", "terus",
    "lanjut", "next", "so", "well", "like",
    "um", "uh", "dan", "eh", "ah", "em",
    "tadi", "tadi gua", "seperti yang",
    "pertama-tama", "sebelumnya", "untuk info",
}

FILLER_WORDS = {
    "eh", "ah", "um", "uh", "hmm", "err", "eee", "aaa",
    "gitu", "gini", "sih", "lah", "deh", "dong", "kok",
    "yaa", "hmmm", "emmm",
}


# ═══════════════════════════════════════════════════════════════
# SCORING ENGINE v4
# ═══════════════════════════════════════════════════════════════

class ScoringEngine:

    def score_all(self, candidates: List[Dict]) -> List[Dict]:
        scored = []
        for clip in candidates:
            c = clip.copy()
            c.update(self._score_clip(clip))
            scored.append(c)
        return scored

    def _score_clip(self, clip: Dict) -> Dict:
        text     = clip.get('text', '')
        lower    = text.lower()
        words    = lower.split()
        duration = clip.get('duration', 60)
        start    = clip.get('start', 0)

        if not words:
            return {'score': 0.0, 'dominant_type': 'empty',
                    'hook_preview': '', 'score_breakdown': {}}

        # Ambil 3 detik pertama (estimasi: ~10-15 kata)
        hook_words = words[:12]
        hook_text  = ' '.join(hook_words)

        # Split untuk story arc
        n         = len(words)
        mid_text  = ' '.join(words[n//3 : 2*n//3])
        tail_text = ' '.join(words[2*n//3:])

        # ══ Skor 5 Content Type ══════════════════════════════════
        qa_score        = self._score_qa(lower, text)
        funfact_score   = self._score_funfact(lower)
        statement_score = self._score_strong_statement(lower)
        confession_score= self._score_confession(lower)
        edu_score       = self._score_education(lower)

        # Ambil type terbaik + runner up
        type_scores = {
            'qa':        qa_score,
            'funfact':   funfact_score,
            'statement': statement_score,
            'confession':confession_score,
            'education': edu_score,
        }
        dominant_type  = max(type_scores, key=type_scores.get)
        dominant_score = type_scores[dominant_type]
        scores_sorted  = sorted(type_scores.values(), reverse=True)
        runner_up      = scores_sorted[1] if len(scores_sorted) > 1 else 0

        # Score konten = dominant + sebagian runner up
        content_score = dominant_score * 0.75 + runner_up * 0.25

        # ══ Hook Score (3 detik pertama) ════════════════════════
        hook_score = self._score_hook_3sec(hook_text, lower)

        # ══ Penalty ═════════════════════════════════════════════
        # Tidak masuk satu pun type = penalty keras
        if dominant_score < 0.2:
            content_score *= 0.4

        # Weak hook = penalty sedang
        first_word = words[0] if words else ''
        weak_hook_penalty = 0.12 if first_word in WEAK_HOOKS else 0.0

        # Filler ratio
        filler_count = sum(1 for w in words if w in FILLER_WORDS)
        filler_ratio = filler_count / max(len(words), 1)
        filler_penalty = min(filler_ratio * 2.0, 0.2)

        # ══ Bonus sinyal audio ══════════════════════════════════
        punchline_bonus  = 0.10 if clip.get('is_punchline') or clip.get('boundary_type') == 'punchline' else 0.0
        excitement_bonus = clip.get('excitement', 0.0) * 0.05
        audio_bonus      = clip.get('audio_score', 0.0) * 0.04
        boundary_bonus   = {
            'punchline':      0.07,
            'sentence_first': 0.05,  # clip sudah confirmed satu topik + kalimat selesai
            'pause':          0.03,
            'topic':          0.02,
            'window':         0.0,
        }.get(clip.get('boundary_type', 'window'), 0.0)

        # Bonus dari Sentence-First metadata
        arc_bonus  = 0.08 if clip.get('has_hook') and clip.get('has_conclusion') else                      0.04 if clip.get('has_hook') or clip.get('has_conclusion') else 0.0
        complete_bonus = 0.03 if clip.get('dominant_type', '').startswith('🎯') else 0.0

        # ══ Timing ══════════════════════════════════════════════
        timing = self._timing_bonus(start)

        # ══ Final score ═════════════════════════════════════════
        raw = (
            hook_score    * 0.35 +   # 3 detik pertama paling penting
            content_score * 0.45 +   # kualitas konten
            timing        * 0.05 +   # posisi di video
            punchline_bonus  +
            excitement_bonus +
            audio_bonus      +
            boundary_bonus   +
            arc_bonus        +       # bonus: ada hook + konklusi = arc lengkap
            complete_bonus           # bonus: clip dominan type Full Arc
            - weak_hook_penalty
            - filler_penalty
        )

        final = round(max(0.0, min(1.0, raw)), 3)

        type_label_map = {
            'qa':         '❓ Q&A',
            'funfact':    '💡 Fun Fact',
            'statement':  '🔥 Strong Statement',
            'confession': '💬 Confession',
            'education':  '📚 Edukasi',
        }

        return {
            'score':           final,
            'hook_score':      round(hook_score, 3),
            'arc_score':       round(content_score, 3),
            'retention_score': round(runner_up, 3),
            'dominant_type':   type_label_map.get(dominant_type, dominant_type),
            'hook_preview':    ' '.join(text.split()[:12]) + '...',
            'score_breakdown': {
                'hook_3sec':      round(hook_score, 3),
                'qa':             round(qa_score, 3),
                'funfact':        round(funfact_score, 3),
                'statement':      round(statement_score, 3),
                'confession':     round(confession_score, 3),
                'education':      round(edu_score, 3),
                'timing':         round(timing, 3),
                'punchline':      round(punchline_bonus, 3),
                'excitement':     round(excitement_bonus, 3),
                'weak_penalty':   round(weak_hook_penalty, 3),
                'filler_penalty': round(filler_penalty, 3),
            }
        }

    # ─────────────────────────────────────────────────────────
    # HOOK 3 DETIK PERTAMA
    # ─────────────────────────────────────────────────────────

    def _score_hook_3sec(self, hook_text: str, full_text: str) -> float:
        score = 0.0

        # Killer hook patterns
        for pattern in KILLER_HOOKS:
            if re.search(pattern, hook_text):
                score += 0.45  # kena di 3 detik = sangat berharga
                break
            elif re.search(pattern, full_text[:len(full_text)//3]):
                score += 0.20  # kena di sepertiga awal = lumayan

        # Kata tanya di hook = curiosity gap
        if re.search(r'\b(kenapa|mengapa|gimana|bagaimana|apa|kapan|siapa|berapa)\b', hook_text):
            score += 0.20

        # Angka di hook = list hook / statistik
        if re.search(r'\b\d+\b', hook_text):
            score += 0.15

        # Kata emosi kuat di hook
        strong_emotions = ['gila', 'parah', 'gak nyangka', 'shocking', 'hancur',
                           'bangkrut', 'tipu', 'bohong', 'rahasia', 'jujur',
                           'hampir mati', 'nyaris', 'ternyata', 'sebenarnya']
        for em in strong_emotions:
            if em in hook_text:
                score += 0.15
                break

        # Ada tanda tanya atau seru di awal
        if '?' in hook_text:
            score += 0.10
        if '!' in hook_text:
            score += 0.05

        return min(score, 1.0)

    # ─────────────────────────────────────────────────────────
    # TYPE SCORERS
    # ─────────────────────────────────────────────────────────

    def _score_qa(self, lower: str, original: str) -> float:
        """Q&A berbobot: ada pertanyaan DAN jawaban substantif"""
        # Cek ada pertanyaan
        has_question = any(re.search(p, lower) for p in QA_QUESTION_PATTERNS)
        has_q_mark   = '?' in original

        # Cek ada jawaban substantif
        answer_hits = sum(1 for s in QA_ANSWER_SIGNALS if s in lower)

        if not (has_question or has_q_mark):
            return 0.0  # tidak ada pertanyaan = bukan Q&A

        if answer_hits == 0:
            return 0.15  # ada pertanyaan tapi jawaban kurang = half credit

        # Ada keduanya = clip Q&A berbobot
        score = 0.4 + min(answer_hits * 0.1, 0.4)

        # Bonus: pertanyaan + jawaban di clip yang sama = sempurna
        if (has_question or has_q_mark) and answer_hits >= 2:
            score = min(score * 1.3, 1.0)

        return min(score, 1.0)

    def _score_funfact(self, lower: str) -> float:
        """Fun fact / statistik / angka mengejutkan"""
        pattern_hits = sum(1 for p in FUNFACT_PATTERNS if re.search(p, lower))
        signal_hits  = sum(1 for s in FUNFACT_SIGNALS if s in lower)

        if pattern_hits == 0 and signal_hits == 0:
            return 0.0

        score = pattern_hits * 0.25 + signal_hits * 0.15
        # Kombinasi angka + signal verbal = lebih kuat
        if pattern_hits > 0 and signal_hits > 0:
            score *= 1.4
        return min(score, 1.0)

    def _score_strong_statement(self, lower: str) -> float:
        """Opini bold, konklusi kuat, unpopular opinion"""
        pattern_hits = sum(1 for p in STRONG_STATEMENT_PATTERNS if re.search(p, lower))
        signal_hits  = sum(1 for s in STRONG_STATEMENT_SIGNALS if s in lower)

        score = pattern_hits * 0.30 + signal_hits * 0.12
        return min(score, 1.0)

    def _score_confession(self, lower: str) -> float:
        """Confession personal, cerita emosional"""
        pattern_hits = sum(1 for p in CONFESSION_PATTERNS if re.search(p, lower))
        signal_hits  = sum(1 for s in CONFESSION_SIGNALS if s in lower)

        score = pattern_hits * 0.30 + signal_hits * 0.12
        return min(score, 1.0)

    def _score_education(self, lower: str) -> float:
        """Tips actionable, how-to, step-by-step"""
        pattern_hits = sum(1 for p in EDUCATION_PATTERNS if re.search(p, lower))
        signal_hits  = sum(1 for s in EDUCATION_SIGNALS if s in lower)

        score = pattern_hits * 0.25 + signal_hits * 0.10
        # Bonus step-by-step: ada angka urutan
        has_numbered = bool(re.search(r'\b(pertama|kedua|ketiga|langkah|step)\b', lower))
        if has_numbered and signal_hits > 0:
            score *= 1.3
        return min(score, 1.0)

    # ─────────────────────────────────────────────────────────
    # TIMING BONUS
    # ─────────────────────────────────────────────────────────

    def _timing_bonus(self, start: float) -> float:
        start_min = start / 60
        if 5 <= start_min <= 45:   return 1.0
        elif 45 < start_min <= 60: return 0.7
        elif 2 <= start_min < 5:   return 0.5
        else:                      return 0.2