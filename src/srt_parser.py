"""
SRT Parser - Convert SRT file → internal segment format
"""

import re
from pathlib import Path
from typing import List, Dict


class SRTParser:
    def parse(self, srt_path: Path) -> List[Dict]:
        """Parse SRT file → list of segments"""
        with open(srt_path, "r", encoding="utf-8") as f:
            content = f.read()

        segments = []
        blocks = re.split(r'\n\n+', content.strip())

        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue

            # Parse index
            try:
                index = int(lines[0].strip())
            except ValueError:
                continue

            # Parse timestamps
            time_match = re.match(
                r'(\d{2}:\d{2}:\d{2}[,\.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,\.]\d{3})',
                lines[1]
            )
            if not time_match:
                continue

            start_str = time_match.group(1).replace(',', '.')
            end_str = time_match.group(2).replace(',', '.')

            start_sec = self._time_to_seconds(start_str)
            end_sec = self._time_to_seconds(end_str)

            # Parse text
            text = ' '.join(lines[2:]).strip()
            text = re.sub(r'<[^>]+>', '', text)  # remove HTML tags

            if text:
                segments.append({
                    'index':       index,
                    'start':       start_sec,
                    'end':         end_sec,
                    'start_time':  self._seconds_to_time(start_sec),
                    'end_time':    self._seconds_to_time(end_sec),
                    'text':        text,
                    'duration':    end_sec - start_sec,
                    'word_count':  len(text.split()),
                    # Default audio signals — akan di-enrich setelah parse
                    'audio_score': 0.5,
                    'excitement':  0.3,
                    'is_punchline': False,
                    'virality_pct': 0,
                })

        return segments

    def enrich_gaps(self, segments: list) -> list:
        """
        Hitung gap antar segment dan enrich audio signals dari teks.
        Penting untuk SRT yang tidak punya audio data asli.
        """
        import re as _re
        ENERGY_WORDS = {
            'high': ['gila','parah','gokil','ngeri','kaget','syok','astaga','serius',
                     'nggak percaya','nggak nyangka','wow','luar biasa','amazing',
                     '!','?!','konflik','ribut','berantem','jujur','ternyata','bangkrut'],
            'low':  ['iya','mm','hmm','oh','oke','ya','betul','benar','baik'],
        }
        for i, seg in enumerate(segments):
            # Gap ke segment berikutnya
            if i < len(segments) - 1:
                gap = segments[i+1]['start'] - seg['end']
                seg['gap_after'] = max(0, gap)
            else:
                seg['gap_after'] = 1.0

            # Estimasi audio energy dari teks
            txt = seg['text'].lower()
            wc  = seg['word_count']

            # Excitement: kalimat tanya/seru + kata energi
            exc = 0.3
            if any(w in txt for w in ENERGY_WORDS['high']): exc += 0.25
            if any(w in txt for w in ENERGY_WORDS['low']):  exc -= 0.1
            if '?' in txt or '!' in txt: exc += 0.15
            if wc > 15: exc += 0.1   # kalimat panjang = lebih substantif
            seg['excitement'] = round(min(1.0, max(0.0, exc)), 2)

            # Audio score: proxy dari panjang kalimat dan energi
            seg['audio_score'] = round(min(1.0, 0.3 + (wc / 20) * 0.4 + exc * 0.3), 2)

            # Punchline detection dari teks
            PUNCH = ['hahaha','wkwk','lucu','kocak','ngakak','astaga',
                     'parah','gila','plot twist','tapi tunggu']
            seg['is_punchline'] = any(p in txt for p in PUNCH)

        return segments

    @staticmethod
    def _time_to_seconds(time_str: str) -> float:
        """Convert HH:MM:SS.mmm → seconds"""
        parts = time_str.replace(',', '.').split(':')
        h, m = int(parts[0]), int(parts[1])
        s = float(parts[2])
        return h * 3600 + m * 60 + s

    @staticmethod
    def _seconds_to_time(seconds: float) -> str:
        """Convert seconds → HH:MM:SS"""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        return f"{h:02d}:{m:02d}:{s:02d}"