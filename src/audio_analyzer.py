"""
Audio Analyzer v2 - FYP-Optimized
- Energy spike detection
- Pause/silence detection (dramatic pause = punchline incoming)
- Pitch excitement detection (suara tinggi = emosional)
- Punchline position detection (clip mulai 2-3s sebelum pause panjang)
- Speech rate analysis
"""
import os, subprocess, tempfile
from pathlib import Path
from typing import List, Dict, Optional, Tuple

def available() -> bool:
    try:
        import librosa
        return True
    except ImportError:
        return False

class AudioAnalyzer:
    def __init__(self, log_fn=None):
        self.log = log_fn or print
        self.ok  = available()
        if not self.ok:
            self.log("  ⚠️  librosa tidak ada → audio analysis skip")
            self.log("      Install: pip install librosa soundfile")

    def analyze(self, video_path: Path, segments: List[Dict]) -> List[Dict]:
        if not self.ok:
            for s in segments:
                s['audio_score'] = 0.0
                s['is_punchline'] = False
                s['excitement']   = 0.0
            return segments
        try:
            wav = self._extract_wav(video_path)
            if not wav:
                return segments

            self.log("  🎵 Analyzing audio energy, pitch & punchlines...")
            energy     = self._energy_map(wav)
            pauses     = self._pause_list(wav)
            pitch_map  = self._pitch_excitement(wav)
            punchlines = self._find_punchlines(pauses)
            rates      = self._speech_rates(segments)

            self.log(f"  🎯 Found {len(punchlines)} punchline moments")

            enriched = []
            for seg in segments:
                seg = seg.copy()
                audio_s, excitement, is_punch = self._score(
                    seg['start'], seg['end'],
                    energy, pauses, pitch_map, punchlines, rates
                )
                seg['audio_score']  = round(audio_s, 3)
                seg['excitement']   = round(excitement, 3)
                seg['is_punchline'] = is_punch
                enriched.append(seg)

            try: os.remove(wav)
            except: pass

            punch_count = sum(1 for s in enriched if s['is_punchline'])
            self.log(f"  ✅ Audio done — {len(enriched)} segments | {punch_count} punchlines")
            return enriched

        except Exception as e:
            self.log(f"  ⚠️  Audio gagal: {e}")
            for s in segments:
                s.setdefault('audio_score', 0.0)
                s.setdefault('is_punchline', False)
                s.setdefault('excitement', 0.0)
            return segments

    # ─────────────────────────────────────────────────────────
    # PITCH EXCITEMENT DETECTION
    # Suara tinggi + volume naik = pembicara excited/emosional
    # ─────────────────────────────────────────────────────────

    def _pitch_excitement(self, wav: str) -> Dict[float, float]:
        """
        Hitung excitement score per 0.5 detik dari kombinasi:
        - Pitch (F0) naik dari baseline = excited
        - Pitch variance tinggi = emosional
        """
        try:
            import librosa
            import numpy as np

            y, sr  = librosa.load(wav, sr=16000)
            hop    = int(sr * 0.25)

            # Extract F0 (fundamental frequency = pitch)
            f0, voiced_flag, _ = librosa.pyin(
                y,
                fmin=librosa.note_to_hz('C2'),
                fmax=librosa.note_to_hz('C7'),
                hop_length=hop
            )

            times = librosa.frames_to_time(range(len(f0)), sr=sr, hop_length=hop)

            # Baseline pitch (median dari semua voiced frames)
            voiced_f0  = f0[voiced_flag & ~np.isnan(f0)]
            if len(voiced_f0) == 0:
                return {}
            baseline   = float(np.median(voiced_f0))

            pitch_map  = {}
            window     = 8  # ~2 detik window

            for i, (t, p) in enumerate(zip(times, f0)):
                if np.isnan(p) or not voiced_flag[i]:
                    pitch_map[float(t)] = 0.0
                    continue

                # Seberapa jauh pitch di atas baseline
                ratio = p / baseline
                # Score: 1.0 jika pitch 50% di atas baseline
                excitement = min((ratio - 1.0) / 0.5, 1.0) if ratio > 1.0 else 0.0

                # Pitch variance dalam window = emosional
                lo = max(0, i - window)
                hi = min(len(f0), i + window)
                chunk = f0[lo:hi]
                chunk = chunk[~np.isnan(chunk)]
                if len(chunk) > 2:
                    variance = float(np.std(chunk) / (np.mean(chunk) + 1))
                    excitement = min(excitement + variance * 2, 1.0)

                pitch_map[float(t)] = round(excitement, 3)

            return pitch_map

        except Exception as e:
            return {}

    # ─────────────────────────────────────────────────────────
    # PUNCHLINE DETECTOR
    # Punchline/konklusi selalu datang SETELAH pause panjang
    # Clip terbaik = dimulai 2-3 detik sebelum pause panjang
    # ─────────────────────────────────────────────────────────

    def _find_punchlines(self, pauses: List[Dict]) -> List[Dict]:
        """
        Identifikasi momen punchline dari pola pause.
        Pause > 0.8 detik di tengah kalimat = punchline incoming.
        Cluster pause yang berdekatan = climax moment.
        """
        if not pauses:
            return []

        punchlines = []

        # Sort by duration descending
        significant = [p for p in pauses if p['dur'] >= 0.5]
        significant.sort(key=lambda x: x['dur'], reverse=True)

        # Top 30% pause terpanjang = kandidat punchline
        n_top = max(1, len(significant) // 3)
        top_pauses = significant[:n_top]

        for p in top_pauses:
            # Waktu ideal mulai clip = 2-4 detik sebelum pause
            ideal_start = max(0, p['start'] - 3.0)
            # Punchline ada di SETELAH pause
            punchline_at = p['end']

            punchlines.append({
                'pause_start':   p['start'],
                'pause_end':     p['end'],
                'pause_dur':     p['dur'],
                'ideal_clip_start': ideal_start,
                'punchline_at':  punchline_at,
                'score':         min(p['dur'] / 2.0, 1.0)  # max score di 2 detik
            })

        return punchlines

    # ─────────────────────────────────────────────────────────
    # SCORING
    # ─────────────────────────────────────────────────────────

    def _score(self, start: float, end: float,
               energy: Dict, pauses: List[Dict],
               pitch_map: Dict, punchlines: List[Dict],
               rates: Dict) -> Tuple[float, float, bool]:
        """
        Return: (audio_score, excitement_score, is_punchline)
        """
        # Energy score
        en = [v for t, v in energy.items() if start <= t <= end]
        e_score = (sum(en)/len(en)*0.4 + max(en)*0.6) if en else 0.0

        # Pause score (ada dramatic pause di dalam atau tepat sebelum clip)
        p_score = 0.0
        for p in pauses:
            if abs(p['end'] - start) <= 2.0:
                p_score = max(p_score, p['score'] * 0.9)  # pause tepat sebelum = kuat
            elif start <= p['start'] <= end:
                p_score = max(p_score, p['score'] * 0.5)

        # Pitch excitement score
        px = [v for t, v in pitch_map.items() if start <= t <= end]
        excitement = (sum(px)/len(px)) if px else 0.0
        # Peak excitement lebih penting dari rata-rata
        if px:
            excitement = excitement * 0.4 + max(px) * 0.6

        # Speech rate score
        rs = [v for t, v in rates.items() if start <= t <= end]
        r_score = sum(rs)/len(rs) if rs else 0.0

        # Punchline bonus — clip yang berisi punchline dapat bonus besar
        is_punchline = False
        punch_bonus  = 0.0
        for punch in punchlines:
            # Clip ideal: dimulai sebelum pause, berisi punchline setelah pause
            if (start <= punch['ideal_clip_start'] + 3.0 and
                    end >= punch['punchline_at']):
                is_punchline = True
                punch_bonus  = punch['score'] * 0.3
                break

        # Final audio score
        audio_score = min(
            e_score    * 0.35 +
            p_score    * 0.25 +
            excitement * 0.25 +
            r_score    * 0.15 +
            punch_bonus,
            1.0
        )

        return audio_score, excitement, is_punchline

    # ─────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────

    def _extract_wav(self, video_path: Path) -> Optional[str]:
        tmp = tempfile.mktemp(suffix=".wav")
        cmd = ["ffmpeg", "-y", "-i", str(video_path),
               "-vn", "-ar", "16000", "-ac", "1", "-f", "wav", tmp]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=120)
            return tmp if r.returncode == 0 else None
        except:
            return None

    def _energy_map(self, wav: str) -> Dict[float, float]:
        import librosa, numpy as np
        y, sr = librosa.load(wav, sr=16000)
        hop   = int(sr * 0.25)
        rms   = librosa.feature.rms(y=y, frame_length=int(sr*0.5), hop_length=hop)[0]
        times = librosa.frames_to_time(range(len(rms)), sr=sr, hop_length=hop)
        mx    = rms.max() or 1
        return {float(t): float(e/mx) for t, e in zip(times, rms)}

    def _pause_list(self, wav: str) -> List[Dict]:
        import librosa
        y, sr  = librosa.load(wav, sr=16000)
        ivs    = librosa.effects.split(y, top_db=30)
        pauses = []
        for i in range(1, len(ivs)):
            gs = ivs[i-1][1] / sr
            ge = ivs[i][0]   / sr
            gd = ge - gs
            if gd >= 0.3:
                score = min(gd / 1.5, 1.0) if gd < 3.0 else 0.3
                pauses.append({'start': gs, 'end': ge, 'dur': gd, 'score': score})
        return pauses

    def _speech_rates(self, segments: List[Dict]) -> Dict[float, float]:
        rates, wpms = {}, []
        for s in segments:
            dur = s['end'] - s['start']
            if dur < 0.1: continue
            wpm = (len(s.get('text','').split()) / dur) * 60
            wpms.append(wpm)
            rates[s['start']] = wpm
        mx = max(wpms) if wpms else 1
        return {t: min(w/mx, 1.0) for t, w in rates.items()}

    # ─────────────────────────────────────────────────────────
    # PUBLIC: get punchline moments untuk ClipSelector
    # ─────────────────────────────────────────────────────────

    def get_punchline_starts(self, video_path: Path) -> List[float]:
        """Return list of ideal clip start times berdasarkan punchline detection"""
        if not self.ok:
            return []
        try:
            wav = self._extract_wav(video_path)
            if not wav:
                return []
            pauses     = self._pause_list(wav)
            punchlines = self._find_punchlines(pauses)
            try: os.remove(wav)
            except: pass
            return [p['ideal_clip_start'] for p in punchlines]
        except:
            return []
