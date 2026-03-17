"""
Virality Pattern Database — lokal version of Opus Clips' trained model
Menyimpan pola dari video yang berhasil + update dari feedback user.

Konsep: Opus Clips pakai jutaan video viral sebagai training data.
Kita pakai approach lebih sederhana: 
1. Hardcoded patterns dari research TikTok Indonesia
2. Self-learning dari feedback user (thumbs up/down per clip)
3. Pattern matching yang semakin akurat seiring waktu
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple
from src.hook_database import score_text_hooks, MASTER_HOOKS, CONCLUSION_PHRASES

DB_PATH = Path(__file__).parent.parent / ".virality_patterns.json"

# ── Hardcoded patterns dari research TikTok Indonesia viral content ──────────
# Ini equivalent dengan "training data" Opus Clips — bedanya mereka dapat
# dari jutaan video, kita dari research manual

HOOK_PATTERNS = {
    # Confession/Pengakuan — emotional trigger terkuat
    "confession": {
        "patterns": [
            "gua mau jujur", "jujur nih", "jujur ya", "gua pernah",
            "belum pernah gua cerita", "rahasia gua", "gua hampir",
            "gua hampir bangkrut", "hampir mati", "hampir menyerah",
            "dulu gua", "waktu gua hampir", "pengakuan", "confess",
            "gua nggak pernah bilang", "ini pertama kali gua cerita",
            "titik terendah", "hampir give up",
        ],
        "virality_boost": 35,
        "reason": "Confession content avg view rate 85%+ di TikTok"
    },
    # Plot twist & fakta mengejutkan
    "twist_surprise": {
        "patterns": [
            "ternyata", "nggak nyangka", "nggak percaya", "plot twist",
            "yang gua nggak tau", "selama ini salah", "salah kaprah",
            "yang jarang diketahui", "fakta yang mengejutkan",
            "siapa sangka", "gila ternyata", "baru sadar",
            "gua baru nyadar", "eye opener", "ini yang bikin gua kaget",
        ],
        "virality_boost": 32,
        "reason": "Surprise/twist triggers share behavior"
    },
    # Konflik & drama
    "conflict_drama": {
        "patterns": [
            "ditipu", "dikhianati", "dizalimi", "difitnah",
            "dipecat", "bangkrut", "rugi besar", "berantem",
            "konflik", "drama", "marah", "nangis", "patah hati",
            "kecewa banget", "sakit hati", "hampir cerai",
            "toxic", "abusive", "manipulatif",
        ],
        "virality_boost": 30,
        "reason": "Drama/conflict content highest comment rate"
    },
    # Controversial/Unpopular opinion
    "controversy": {
        "patterns": [
            "unpopular opinion", "semua orang salah", "lo salah paham",
            "yang nggak ada yang bilang", "yang jarang dibahas",
            "berani bilang", "kontroversi", "banyak yang nggak tau",
            "fakta pahit", "yang orang nggak mau denger",
            "kritik", "melawan arus", "berbeda pendapat",
        ],
        "virality_boost": 28,
        "reason": "Controversy triggers comment section = algorithm boost"
    },
    # Q&A Hooks
    "qa_strong": {
        "patterns": [
            "kenapa lo", "kenapa orang", "apa bedanya",
            "gimana caranya", "kapan lo harus", "siapa yang",
            "tau nggak", "tau gak", "lo tau nggak",
            "pernah nggak", "pernah gak", "lo pernah",
            "boleh nggak gua", "dengerin nih",
        ],
        "virality_boost": 25,
        "reason": "Q&A hook 3x lebih engaging"
    },
    # Number/Statistic
    "statistic": {
        "patterns": [
            r"\d+ persen", r"\d+%", r"\d+ juta", r"\d+ miliar",
            r"\d+ kali lebih", r"\d+ orang dari",
            "1 dari", "9 dari 10", "studi menunjukkan",
            "riset membuktikan", "faktanya", "data menunjukkan",
            "terbukti", "survey menunjukkan",
        ],
        "virality_boost": 22,
        "reason": "Numbers create curiosity gap"
    },
    # Insight & wisdom
    "insight": {
        "patterns": [
            "yang gua pelajari", "gua baru sadar", "game changer",
            "mindset shift", "ini yang ngubah gua", "cara pandang berubah",
            "setelah gua tau ini", "yang bikin gua berubah",
            "insight", "pelajaran hidup", "hikmah",
        ],
        "virality_boost": 20,
        "reason": "Wisdom/insight high save rate"
    },
    # Strong ending — clip selesai dengan baik
    "strong_ending": {
        "patterns": [
            "intinya", "kesimpulannya", "jadi pelajarannya",
            "yang gua pelajari", "moral of the story", "lesson learned",
            "dan itu yang bikin gua sadar", "dari situ gua belajar",
            "makanya sekarang", "dari pengalaman itu", "gitu deh",
            "pada akhirnya", "ujung-ujungnya", "bottom line",
        ],
        "virality_boost": 15,
        "reason": "Strong endings increase full watch rate"
    },
}

# ── Weak patterns — ini yang MENURUNKAN virality score ──────────────────────
WEAK_PATTERNS = {
    "pure_filler": {
        "patterns": [
            "iya iya iya", "ya ya ya", "betul betul betul",
            "mm mm mm", "hmm hmm", "eh eh eh",
        ],
        "virality_penalty": -20
    },
    "mid_sentence_hard": {
        "patterns": [
            "-nya dan", "terus dia bilang", "tapi dia",
            "dan kemudian dia", "lalu dia",
        ],
        "virality_penalty": -15
    },
    "basa_basi": {
        "patterns": [
            "selamat datang di", "terima kasih sudah nonton",
            "jangan lupa like", "subscribe ya", "komen di bawah",
            "follow instagram", "link di bio",
        ],
        "virality_penalty": -25
    },
}


class ViralityDB:
    """
    Local virality pattern database.
    Semakin banyak feedback user, semakin akurat prediksinya.
    """

    def __init__(self):
        self._data = self._load()

    def _load(self) -> dict:
        try:
            return json.loads(DB_PATH.read_text())
        except:
            return {
                "learned_patterns": {},   # pattern yang dipelajari dari feedback
                "type_performance": {},   # Q&A vs Confession vs Statement — mana yang terbaik
                "total_rated": 0,
            }

    def _save(self):
        try:
            DB_PATH.write_text(json.dumps(self._data, indent=2, ensure_ascii=False, encoding="utf-8"))
        except:
            pass

    def score_text(self, text: str) -> Tuple[float, str, List[str]]:
        """
        Score teks berdasarkan master hook database (310 phrases).
        Returns: (boost_score, dominant_type, matched_patterns)
        """
        # Pakai master hook database yang terpusat
        db_boost, dominant_type, matched = score_text_hooks(text)
        total_boost = db_boost

        # Check conclusion signals — strong ending boost
        text_lower = text.lower()
        for phrase in CONCLUSION_PHRASES:
            if phrase in text_lower:
                total_boost += 15
                matched.append(f"+15 (conclusion: {phrase[:20]})")
                break  # satu cukup

        # Check weak patterns (penalti basa-basi, promo, filler)
        for type_name, config in WEAK_PATTERNS.items():
            for pattern in config["patterns"]:
                if pattern.lower() in text_lower:
                    total_boost += config["virality_penalty"]
                    matched.append(f"{config['virality_penalty']} ({pattern})")

        # Apply learned patterns from user feedback
        for pattern, data in self._data.get("learned_patterns", {}).items():
            if pattern in text_lower:
                boost = data.get("avg_boost", 0)
                total_boost += boost
                if boost > 0:
                    matched.append(f"+{boost:.0f} (learned: {pattern})")

        return total_boost, dominant_type, matched

    def record_feedback(self, clip_text: str, liked: bool, clip_type: str = ""):
        """
        Record user feedback untuk improve predictions.
        Ini yang bikin sistem semakin akurat seiring waktu (seperti Opus Clips).
        """
        self._data["total_rated"] = self._data.get("total_rated", 0) + 1

        # Update type performance
        if clip_type:
            perf = self._data.setdefault("type_performance", {})
            tp   = perf.setdefault(clip_type, {"liked": 0, "total": 0})
            tp["total"] += 1
            if liked:
                tp["liked"] += 1

        # Extract key phrases (2-3 kata) dari clip
        words  = clip_text.lower().split()
        for i in range(len(words) - 1):
            bigram = f"{words[i]} {words[i+1]}"
            if len(bigram) > 6:
                lp = self._data.setdefault("learned_patterns", {})
                if bigram not in lp:
                    lp[bigram] = {"liked": 0, "total": 0, "avg_boost": 0}
                lp[bigram]["total"] += 1
                if liked:
                    lp[bigram]["liked"] += 1
                # Update avg boost
                total = lp[bigram]["total"]
                liked_count = lp[bigram]["liked"]
                like_rate   = liked_count / total
                # Boost proportional ke like rate (max ±15)
                lp[bigram]["avg_boost"] = round((like_rate - 0.5) * 30, 1)

        self._save()

    def get_best_types(self) -> List[Tuple[str, float]]:
        """Return content types sorted by like rate"""
        perf    = self._data.get("type_performance", {})
        results = []
        for type_name, data in perf.items():
            if data["total"] >= 3:
                rate = data["liked"] / data["total"]
                results.append((type_name, rate))
        return sorted(results, key=lambda x: x[1], reverse=True)

    def get_stats(self) -> dict:
        return {
            "total_rated":    self._data.get("total_rated", 0),
            "learned_patterns": len(self._data.get("learned_patterns", {})),
            "best_types":     self.get_best_types()[:3],
        }