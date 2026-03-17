"""
Feedback Loop - Sistem belajar dari rating user
User rate clip 👍/👎 → sistem calibrate scoring untuk podcast ini
Makin sering dipakai makin akurat untuk konten spesifik.
"""
import json
import os
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

FEEDBACK_FILE = Path.home() / ".podcast_clipper" / "feedback.json"


class FeedbackLoop:
    """
    Simpan rating user → extract pola → adjust scoring weights.
    
    Cara kerja:
    1. User rate clip: good / bad
    2. Sistem extract features dari clip yang di-rate
    3. Features yang sering muncul di clip 'good' → boost weight-nya
    4. Features yang sering muncul di clip 'bad' → reduce weight-nya
    """

    def __init__(self, log_fn=None):
        self.log      = log_fn or print
        self.feedback = self._load()

    # ─────────────────────────────────────────────────────────
    # PUBLIC API
    # ─────────────────────────────────────────────────────────

    def record(self, clip: Dict, rating: str, podcast_name: str = ""):
        """
        Record rating untuk sebuah clip.
        rating: 'good' | 'bad' | 'ok'
        """
        entry = {
            'timestamp':    datetime.now().isoformat(),
            'podcast':      podcast_name,
            'rating':       rating,
            'score':        clip.get('score', 0),
            'hook_score':   clip.get('hook_score', 0),
            'arc_score':    clip.get('arc_score', 0),
            'dominant':     clip.get('dominant_type', ''),
            'boundary':     clip.get('boundary_type', ''),
            'is_punchline': clip.get('is_punchline', False),
            'duration':     clip.get('duration_seconds', 0),
            'start_min':    round(clip.get('start', 0) / 60, 1),
            'excitement':   clip.get('excitement', 0),
            'audio_score':  clip.get('audio_score', 0),
            'breakdown':    clip.get('score_breakdown', {}),
        }

        if 'history' not in self.feedback:
            self.feedback['history'] = []
        self.feedback['history'].append(entry)

        # Update calibration setiap 5 rating
        if len(self.feedback['history']) % 5 == 0:
            self._recalibrate()

        self._save()
        self.log(f"  ✅ Feedback recorded: {rating} (total: {len(self.feedback['history'])})")

    def get_calibration(self) -> Dict:
        """
        Return calibration multipliers untuk scoring engine.
        Nilai > 1.0 = boost, < 1.0 = reduce.
        """
        return self.feedback.get('calibration', {
            'hook':       1.0,
            'story_arc':  1.0,
            'emotional':  1.0,
            'retention':  1.0,
            'punchline':  1.0,
            'excitement': 1.0,
            'boundary_pause':    1.0,
            'boundary_punchline':1.0,
            'boundary_topic':    1.0,
        })

    def get_stats(self) -> Dict:
        history = self.feedback.get('history', [])
        if not history:
            return {'total': 0, 'good': 0, 'bad': 0, 'accuracy': 'N/A'}

        good = sum(1 for h in history if h['rating'] == 'good')
        bad  = sum(1 for h in history if h['rating'] == 'bad')
        ok   = sum(1 for h in history if h['rating'] == 'ok')
        total = len(history)

        # Estimasi accuracy: % clip rated 'good' dari total rated
        accuracy = f"{round(good/total*100)}%" if total > 0 else "N/A"

        return {
            'total':    total,
            'good':     good,
            'bad':      bad,
            'ok':       ok,
            'accuracy': accuracy,
            'calibration': self.feedback.get('calibration', {}),
        }

    def apply_calibration(self, clips: List[Dict]) -> List[Dict]:
        """Apply calibration ke list clips sebelum filtering."""
        cal = self.get_calibration()
        if not any(v != 1.0 for v in cal.values()):
            return clips  # Belum ada calibration

        adjusted = []
        for clip in clips:
            clip = clip.copy()
            orig_score = clip.get('score', 0)

            multiplier = 1.0

            # Boost/reduce berdasarkan dominant type
            dominant = clip.get('dominant_type', '')
            if dominant == 'hook':
                multiplier *= cal.get('hook', 1.0)
            elif dominant == 'emotional':
                multiplier *= cal.get('emotional', 1.0)
            elif dominant == 'retention':
                multiplier *= cal.get('retention', 1.0)

            # Punchline calibration
            if clip.get('is_punchline'):
                multiplier *= cal.get('punchline', 1.0)

            # Excitement calibration
            if clip.get('excitement', 0) > 0.5:
                multiplier *= cal.get('excitement', 1.0)

            # Boundary type calibration
            boundary = clip.get('boundary_type', 'window')
            if boundary == 'pause':
                multiplier *= cal.get('boundary_pause', 1.0)
            elif boundary == 'punchline':
                multiplier *= cal.get('boundary_punchline', 1.0)
            elif boundary == 'topic':
                multiplier *= cal.get('boundary_topic', 1.0)

            clip['score'] = round(min(orig_score * multiplier, 1.0), 3)
            clip['calibration_applied'] = round(multiplier, 3)
            adjusted.append(clip)

        adjusted.sort(key=lambda x: x['score'], reverse=True)
        return adjusted

    # ─────────────────────────────────────────────────────────
    # CALIBRATION ENGINE
    # ─────────────────────────────────────────────────────────

    def _recalibrate(self):
        """
        Analisis pola dari feedback history.
        Features yang konsisten di 'good' clips → boost.
        Features yang konsisten di 'bad' clips → reduce.
        """
        history = self.feedback.get('history', [])
        if len(history) < 5:
            return

        good_clips = [h for h in history if h['rating'] == 'good']
        bad_clips  = [h for h in history if h['rating'] == 'bad']

        if not good_clips:
            return

        cal = self.feedback.get('calibration', {
            'hook': 1.0, 'story_arc': 1.0, 'emotional': 1.0,
            'retention': 1.0, 'punchline': 1.0, 'excitement': 1.0,
            'boundary_pause': 1.0, 'boundary_punchline': 1.0, 'boundary_topic': 1.0
        })

        # Hitung rata-rata score setiap dimension di good vs bad clips
        def avg(clips, key):
            vals = [c.get(key, 0) for c in clips if c.get(key, 0) > 0]
            return sum(vals) / len(vals) if vals else 0

        def avg_breakdown(clips, key):
            vals = [c.get('breakdown', {}).get(key, 0) for c in clips]
            return sum(vals) / len(vals) if vals else 0

        g_hook     = avg_breakdown(good_clips, 'hook')
        b_hook     = avg_breakdown(bad_clips,  'hook')
        g_arc      = avg_breakdown(good_clips, 'story_arc')
        b_arc      = avg_breakdown(bad_clips,  'story_arc')
        g_emo      = avg_breakdown(good_clips, 'emotional')
        b_emo      = avg_breakdown(bad_clips,  'emotional')
        g_ret      = avg_breakdown(good_clips, 'retention')
        b_ret      = avg_breakdown(bad_clips,  'retention')

        g_punch    = sum(1 for c in good_clips if c.get('is_punchline')) / max(len(good_clips), 1)
        b_punch    = sum(1 for c in bad_clips  if c.get('is_punchline')) / max(len(bad_clips), 1) if bad_clips else 0

        g_exc      = avg(good_clips, 'excitement')
        b_exc      = avg(bad_clips,  'excitement')

        # Boundary type analysis
        for btype in ['pause', 'punchline', 'topic']:
            g_rate = sum(1 for c in good_clips if c.get('boundary') == btype) / max(len(good_clips), 1)
            b_rate = sum(1 for c in bad_clips  if c.get('boundary') == btype) / max(len(bad_clips),  1) if bad_clips else 0
            ratio  = (g_rate + 0.01) / (b_rate + 0.01)
            # Smooth update: blend 70% old + 30% new
            current = cal.get(f'boundary_{btype}', 1.0)
            new_val = current * 0.7 + min(max(ratio * 0.9, 0.5), 1.5) * 0.3
            cal[f'boundary_{btype}'] = round(new_val, 3)

        # Update multipliers dengan smooth blending
        def update_multiplier(current, good_val, bad_val, key):
            if good_val == 0 and bad_val == 0:
                return current
            ratio = (good_val + 0.01) / (bad_val + 0.01)
            # Clamp rasio jangan terlalu ekstrem
            ratio = min(max(ratio, 0.6), 1.6)
            # Smooth update
            return round(current * 0.7 + ratio * 0.9 * 0.3, 3)

        cal['hook']       = update_multiplier(cal['hook'],      g_hook, b_hook, 'hook')
        cal['story_arc']  = update_multiplier(cal['story_arc'], g_arc,  b_arc,  'arc')
        cal['emotional']  = update_multiplier(cal['emotional'], g_emo,  b_emo,  'emo')
        cal['retention']  = update_multiplier(cal['retention'], g_ret,  b_ret,  'ret')
        cal['punchline']  = update_multiplier(cal['punchline'], g_punch, b_punch, 'punch')
        cal['excitement'] = update_multiplier(cal['excitement'], g_exc, b_exc, 'exc')

        self.feedback['calibration'] = cal
        self.log(f"  🔄 Calibration updated: hook={cal['hook']:.2f} arc={cal['story_arc']:.2f} "
                 f"emo={cal['emotional']:.2f} punch={cal['punchline']:.2f}")

    # ─────────────────────────────────────────────────────────
    # PERSISTENCE
    # ─────────────────────────────────────────────────────────

    def _load(self) -> Dict:
        try:
            FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
            if FEEDBACK_FILE.exists():
                return json.loads(FEEDBACK_FILE.read_text())
        except:
            pass
        return {'history': [], 'calibration': {}}

    def _save(self):
        try:
            FEEDBACK_FILE.parent.mkdir(parents=True, exist_ok=True)
            FEEDBACK_FILE.write_text(json.dumps(self.feedback, indent=2, encoding="utf-8"))
        except Exception as e:
            self.log(f"  ⚠️  Gagal simpan feedback: {e}")