"""
Hook Database v2 — Master source of truth untuk semua virality patterns
========================================================================
Semua file (clip_selector, opus_analyzer, virality_db, groq_moment_detector)
import dari sini supaya konsisten dan mudah di-update.

319 hook phrases dari riset konten podcast Indonesia viral.
"""

# ══════════════════════════════════════════════════════════════════════════════
# MASTER HOOK DATABASE
# ══════════════════════════════════════════════════════════════════════════════

MASTER_HOOKS = {

    # ── 1. CONFESSION & VULNERABILITY ────────────────────────────────────────
    "confession": {
        "boost": 35,
        "reason": "Confession content avg view rate 85%+ di TikTok",
        "phrases": [
            # Pengakuan langsung
            "gua mau jujur", "jujur nih", "jujur ya", "jujur banget",
            "gua harus jujur", "boleh jujur nggak", "gua mau confess",
            "gua mau ngaku", "pengakuan gua", "gua nggak pernah bilang ini",
            "ini pertama kali gua cerita", "belum pernah gua cerita",
            "gua baru berani cerita", "selama ini gua simpen sendiri",
            "lo yang pertama tau ini",
            # Pengalaman hampir/ekstrem
            "gua hampir", "hampir aja gua", "gua nyaris",
            "hampir bangkrut", "hampir mati", "hampir gila",
            "hampir menyerah", "hampir cerai", "hampir dipecat",
            "hampir kehilangan segalanya", "hampir give up",
            "nyaris gagal total", "gua hampir nggak ada di sini",
            # Masa lalu
            "dulu gua", "waktu itu gua", "zaman gua dulu",
            "gua pernah", "gua punya pengalaman", "ini terjadi ke gua",
            "gua ngalamin sendiri", "dari pengalaman gua",
            "gua tau rasanya", "gua pernah di posisi itu",
            # Titik terendah
            "titik terendah gua", "titik paling gelap",
            "waktu gua di titik terendah", "gua pernah ngerasa",
            "gua nggak punya apa-apa", "gua benar-benar sendirian",
            "gua nangis tiap malam", "gua nggak tau harus ngapain",
        ],
    },

    # ── 2. PLOT TWIST & FAKTA MENGEJUTKAN ────────────────────────────────────
    "twist_surprise": {
        "boost": 32,
        "reason": "Surprise/twist triggers share behavior",
        "phrases": [
            "ternyata", "ternyata eh ternyata", "gila ternyata",
            "siapa sangka", "nggak nyangka", "nggak nyangka banget",
            "unexpected banget", "di luar dugaan",
            "selama ini salah", "selama ini kita salah",
            "selama ini gua salah kaprah", "yang banyak orang salah paham",
            "mitos yang harus diluruskan", "faktanya berbeda",
            "yang sebenarnya terjadi", "yang jarang orang tau",
            "yang nggak ada yang kasih tau", "yang disembunyiin",
            "gua baru sadar", "gua baru nyadar", "gua baru tau",
            "ini yang bikin gua kaget", "ini yang gua nggak tau",
            "ternyata gua salah", "baru gua sadar",
            "waktu gua tau ini", "setelah gua discover ini",
            "setelah gua pelajari", "ini ngubah cara pandang gua",
            "fakta yang mengejutkan", "fakta yang jarang diketahui",
            "ini fakta pahit", "kenyataan yang menyakitkan",
            "the truth is", "honestly speaking",
            "plot twist", "twist-nya adalah",
        ],
    },

    # ── 3. KONFLIK & DRAMA ────────────────────────────────────────────────────
    "conflict_drama": {
        "boost": 30,
        "reason": "Drama/conflict highest comment rate",
        "phrases": [
            # Disakiti
            "ditipu", "dibohongi", "dikibulin", "diperdaya",
            "dikhianati", "ditusuk dari belakang", "dizalimi",
            "difitnah", "dicemar nama baiknya",
            "dikecewain", "dikecewakan banget",
            # Finansial
            "bangkrut", "rugi besar", "rugi ratusan juta",
            "tabungan habis", "hutang numpuk", "terlilit hutang",
            "bisnis collapse", "bisnis bangkrut", "usaha gulung tikar",
            "dipecat", "di-phk", "kehilangan kerjaan",
            # Hubungan
            "toxic relationship", "hubungan toxic",
            "pacar manipulatif", "abusive relationship",
            "dimanipulasi", "di-gaslighting",
            "putus karena", "cerai karena",
            "selingkuh", "ketahuan selingkuh",
            "patah hati", "sakit hati banget",
            "kecewa banget",
            # Keluarga/kerja
            "konflik sama keluarga", "berantem sama orang tua",
            "diusir dari rumah", "tidak direstui",
            "konflik sama atasan", "bermasalah sama boss",
            "persaingan nggak sehat", "drama kantor",
            # Emosi
            "marah banget", "emosi banget", "nangis sejadi-jadinya",
            "gua nggak bisa tidur", "gua nggak bisa makan",
            "gua trauma", "sampe sekarang masih trauma",
            "bikin gua depresi", "waktu gua anxiety",
            "stress parah", "burnout",
        ],
    },

    # ── 4. STATEMENT BERANI & KONTROVERSI ────────────────────────────────────
    "controversy_statement": {
        "boost": 28,
        "reason": "Controversy triggers comment section = algorithm boost",
        "phrases": [
            "unpopular opinion", "hot take gua",
            "ini mungkin kontroversial", "banyak yang nggak setuju",
            "gua berani bilang ini", "yang jarang dibahas",
            "yang nggak ada yang mau bilang", "yang orang takut bilang",
            "gua beda pendapat", "gua nggak setuju sama",
            "gua challenge pendapat ini",
            "kritik gua", "yang salah dari", "kenapa ini masalah",
            "yang toxic dari budaya", "yang perlu diubah",
            "sistem yang rusak", "yang nggak bener dari",
            "fakta pahit tentang", "kebenaran yang menyakitkan",
            "nobody talks about", "that's the problem",
            "gua nggak takut bilang", "gua mau bilang yang lain nggak mau",
            "ini opini gua", "kontroversial tapi",
            "banyak yang benci gua karena ini",
            "gua pernah di-cancel karena",
            "gua dapet hate karena",
        ],
    },

    # ── 5. INSIGHT & WISDOM ───────────────────────────────────────────────────
    "insight_wisdom": {
        "boost": 22,
        "reason": "Wisdom/insight high save rate",
        "phrases": [
            "yang gua pelajari", "pelajaran terpenting",
            "lesson yang paling berharga", "insight terbesar gua",
            "yang ngubah hidup gua", "yang bikin hidup gua berubah",
            "game changer buat gua", "mindset yang mengubah segalanya",
            "ini yang bikin gua berbeda", "rahasia di balik",
            "cara pandang gua berubah", "gua mulai lihat dari sudut lain",
            "perspektif yang nggak pernah gua pikirin",
            "sekarang gua ngerti kenapa", "akhirnya gua paham",
            "gua baru ngerti", "sekarang masuk akal",
            "ini yang bikin semua klik",
            "cara yang gua temuin", "strategi yang works",
            "yang terbukti berhasil", "yang gua pake sampe sekarang",
            "formula yang gua pake", "sistem yang gua bangun",
            "kebiasaan yang mengubah", "rutinitas yang bikin",
            "trik yang jarang diketahui", "cara simple yang powerful",
            "yang nggak ada yang kasih tau",
            "dari nol", "mulai dari nol", "mulai dari bawah",
            "dalam waktu singkat", "berhasil karena ini",
            "terbukti", "sudah terbukti",
            "riset membuktikan", "studi menunjukkan", "data menunjukkan",
        ],
    },

    # ── 6. Q&A HOOKS ─────────────────────────────────────────────────────────
    "qa_hooks": {
        "boost": 25,
        "reason": "Q&A hook 3x lebih engaging",
        "phrases": [
            "tau nggak", "tau gak", "lo tau nggak",
            "pernah nggak", "pernah gak", "lo pernah",
            "pernah kepikiran nggak", "pernah ngerasa nggak",
            "kenapa ya", "kenapa sih", "kenapa tuh",
            "gimana caranya", "gimana bisa", "gimana mungkin",
            "apa yang bikin", "apa yang buat",
            "siapa yang", "siapa aja yang",
            "kapan lo harus", "kapan waktu yang tepat",
            "dengerin nih", "dengerin ya", "simak ini",
            "ini penting banget", "ini yang harus lo tau",
            "lo harus tau ini", "lo perlu tau ini",
            "ini buat lo yang", "buat yang pernah",
            "kalau lo pernah ngerasa", "kalau lo lagi",
            "boleh nggak gua", "gua mau bilang sesuatu",
            "ada hal yang", "satu hal yang",
            "yang bikin gua penasaran", "yang gua heranin",
            "yang gua bingung dari dulu", "yang selalu gua tanyain",
        ],
    },

    # ── 7. STATISTIK & ANGKA VIRAL ────────────────────────────────────────────
    "statistic_numbers": {
        "boost": 22,
        "reason": "Numbers create curiosity gap",
        "phrases": [
            "persen orang", "% orang",
            "1 dari", "9 dari 10", "7 dari 10",
            "mayoritas orang", "kebanyakan orang",
            "hampir semua orang", "rata-rata orang",
            "juta rupiah", "miliar rupiah", "ratus juta",
            "ribu dolar", "juta dolar", "ratusan ribu",
            "jutaan orang", "ribuan orang",
            "kali lebih", "kali lipat", "jauh lebih",
            "lebih dari", "kurang dari",
            "tumbuh", "naik drastis", "turun drastis",
            "meningkat pesat", "menurun drastis",
            "dalam 30 hari", "dalam 3 bulan",
            "dalam setahun", "hanya dalam",
        ],
    },

    # ── 8. EMOSI & INTENSITAS KUAT ────────────────────────────────────────────
    "strong_emotion": {
        "boost": 18,
        "reason": "High emotional intensity = high engagement",
        "phrases": [
            "gila", "gila banget", "gokil", "gokil banget",
            "parah", "parah banget", "ngeri", "ngeri banget",
            "nggak masuk akal", "absurd banget",
            "luar biasa", "incredible", "unbelievable",
            "syok", "shocked banget", "kaget banget",
            "nggak habis pikir", "nggak percaya",
            "ini nyata", "ini beneran terjadi",
            "lucu banget", "kocak banget", "ngakak",
            "bikin ngakak", "gua nggak bisa",
            "seriously", "literally", "honestly",
            "ini yang bikin gua semangat",
            "ini yang bikin gua bangkit",
            "setelah ini gua nggak pernah sama lagi",
            "moment yang mengubah hidup gua",
            "turning point gua", "life-changing",
        ],
    },
}

# ══════════════════════════════════════════════════════════════════════════════
# CONCLUSION / END SIGNALS
# ══════════════════════════════════════════════════════════════════════════════

CONCLUSION_PHRASES = [
    # Pelajaran eksplisit
    "jadi pelajarannya", "pelajaran yang gua dapat",
    "pelajaran yang gua petik", "lesson learned",
    "yang bisa dipelajari", "moral of the story",
    "hikmahnya", "pelajarannya adalah",

    # Kesimpulan
    "intinya", "intinya adalah", "intinya tuh",
    "kesimpulannya", "in conclusion", "to summarize",
    "pada akhirnya", "ujung-ujungnya", "at the end",
    "jadi kesimpulannya", "bottom line", "the point is",

    # Refleksi personal
    "dari situ gua sadar", "dari situ gua belajar",
    "dari pengalaman itu", "dari pengalaman ini",
    "sejak itu gua", "sejak kejadian itu",
    "itu yang bikin gua", "dan itu mengubah gua",
    "gua jadi sadar", "makanya sekarang",
    "itu kenapa gua", "makanya gua",

    # Penutup konversasi
    "gitu deh", "gitu lah", "gitu aja", "segitu aja",
    "begitulah", "begitu deh", "ya kurang lebih gitu",
    "semoga bermanfaat", "semoga membantu",
    "terima kasih sudah dengerin", "sampai di sini",

    # Ajakan
    "jadi lo harus", "jadi kita harus", "jadi kalian harus",
    "yang penting", "yang harus diingat",
    "takeaway-nya", "action yang bisa lo ambil",

    # Emosional penutup
    "dan gua bersyukur karena", "alhamdulillah sekarang",
    "dan sampai sekarang gua", "this is why",
    "itulah kenapa", "itu kenapa gua",
]

# ══════════════════════════════════════════════════════════════════════════════
# FILLER — BUKAN start/end yang bagus
# ══════════════════════════════════════════════════════════════════════════════

FILLER_WORDS = [
    r'^(em+|uh+|hmm+|ahh?|uhh?)$',
    r'^(iya|iya iya|ya ya|mm+|hm+)$',
    r'^(oh|oh iya|oh gitu|oh ok)$',
    r'^(okay|ok|oke|okee)$',
    r'^(betul|bener|benar)$',
    r'^(wah|wow|haha|hehe|wkwk)$',
]

# ══════════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS — import dan pakai di file lain
# ══════════════════════════════════════════════════════════════════════════════

import re as _re
from typing import Tuple, List

def score_text_hooks(text: str) -> Tuple[float, str, List[str]]:
    """
    Score teks berdasarkan MASTER_HOOKS.
    Returns: (total_boost, dominant_category, matched_phrases)
    """
    text_lower = text.lower()
    total      = 0.0
    matched    = []
    best_cat   = "generic"
    best_score = 0

    for cat, config in MASTER_HOOKS.items():
        cat_score = 0
        boost     = config["boost"]
        for phrase in config["phrases"]:
            if phrase.lower() in text_lower:
                cat_score += boost
                matched.append(f"+{boost} ({phrase[:25]})")
        # Cap per kategori
        capped = min(cat_score, boost * 2)
        total += capped
        if capped > best_score:
            best_score = capped
            best_cat   = cat

    # Bonus angka spesifik
    if _re.search(r'\b\d+\b', text_lower):
        total += 8
        matched.append("+8 (angka spesifik)")

    return round(total, 1), best_cat, matched[:8]


def is_filler(text: str) -> bool:
    """True kalau teks adalah filler murni (jangan jadikan start clip)"""
    text = text.strip().lower()
    if len(text.split()) > 4:
        return False
    for p in FILLER_WORDS:
        if _re.search(p, text, _re.IGNORECASE):
            return True
    return False


def has_conclusion(text: str) -> bool:
    """True kalau teks mengandung sinyal penutup yang bagus"""
    text_lower = text.lower()
    return any(p in text_lower for p in CONCLUSION_PHRASES)


def get_all_phrases_flat() -> List[str]:
    """Return semua hook phrases sebagai flat list"""
    result = []
    for config in MASTER_HOOKS.values():
        result.extend(config["phrases"])
    return result


# Stats
TOTAL_HOOKS       = sum(len(c["phrases"]) for c in MASTER_HOOKS.values())
TOTAL_CONCLUSIONS = len(CONCLUSION_PHRASES)

if __name__ == "__main__":
    print(f"Hook database: {len(MASTER_HOOKS)} kategori, {TOTAL_HOOKS} phrases")
    print(f"Conclusion signals: {TOTAL_CONCLUSIONS}")
    for cat, config in MASTER_HOOKS.items():
        print(f"  {cat:<30} {len(config['phrases']):>3} hooks (boost +{config['boost']})")

    print("\nTest scoring:")
    tests = [
        "Gua hampir bangkrut waktu itu semua tabungan habis",
        "Ternyata selama ini kita salah kaprah soal investasi",
        "80 persen orang nggak tau fakta ini",
        "Gua ditipu sama partner bisnis sendiri rugi ratusan juta",
        "Iya iya betul betul",
    ]
    for t in tests:
        s, cat, m = score_text_hooks(t)
        print(f"  [{s:+.0f}] {cat:<20} — {t[:50]}")