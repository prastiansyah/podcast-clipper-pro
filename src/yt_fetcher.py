"""
YouTube Subtitle Fetcher
Fetch auto-generated atau manual subtitle dari YouTube
tanpa API key, tanpa dependency tambahan.
Fallback ke Whisper kalau tidak ada subtitle.
"""

import re
import json
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Optional, List, Dict, Tuple
from pathlib import Path


class YTFetcher:

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8",
    }

    def __init__(self, log_fn=None):
        self.log = log_fn or print

    # ─────────────────────────────────────────────────────────
    # PUBLIC: fetch_all — download video info + subtitle
    # ─────────────────────────────────────────────────────────

    def fetch_subtitle(self, url: str,
                       lang: str = "id",
                       output_srt: Optional[Path] = None) -> Optional[Path]:
        """
        Fetch subtitle dari YouTube URL.
        Return: path ke file .srt atau None kalau gagal.
        
        Priority:
        1. Manual subtitle (paling akurat)
        2. Auto-generated (Indonesia)
        3. Auto-generated (English) + flag
        4. None → caller fallback ke Whisper
        """
        video_id = self._extract_id(url)
        if not video_id:
            self.log("  ❌ URL YouTube tidak valid")
            return None

        self.log(f"  🔍 Fetching subtitle untuk: {video_id}")

        # Ambil halaman YouTube untuk extract caption tracks
        tracks = self._get_caption_tracks(video_id)
        if not tracks:
            self.log("  ⚠️  Tidak ada subtitle tersedia di video ini")
            return None

        # Log semua track yang tersedia
        self.log(f"  📋 Tersedia {len(tracks)} subtitle tracks:")
        for t in tracks[:5]:
            self.log(f"     • {t.get('name','?')} [{t.get('languageCode','?')}] {'(auto)' if t.get('kind')=='asr' else '(manual)'}")

        # Pilih track terbaik
        best = self._pick_best_track(tracks, lang)
        if not best:
            self.log("  ⚠️  Tidak ada subtitle Indonesia/English")
            return None

        kind = "auto-generated" if best.get('kind') == 'asr' else "manual"
        self.log(f"  ✅ Pakai: {best.get('name','?')} [{best.get('languageCode','?')}] ({kind})")

        # Download & convert ke SRT
        srt_content = self._download_and_convert(best)
        if not srt_content:
            self.log("  ❌ Gagal download subtitle")
            return None

        # Simpan ke file
        if output_srt is None:
            output_srt = Path.cwd() / f"{video_id}.srt"

        output_srt.write_text(srt_content, encoding="utf-8")
        lines = srt_content.count("\n\n")
        self.log(f"  ✅ SRT saved: {output_srt.name} ({lines} segments)")
        return output_srt

    def get_video_info(self, url: str) -> Dict:
        """Return basic info: title, duration, has_subtitle, subtitle_langs"""
        video_id = self._extract_id(url)
        if not video_id:
            return {}
        try:
            tracks  = self._get_caption_tracks(video_id)
            langs   = [t.get('languageCode','?') for t in tracks]
            has_id  = any('id' in l for l in langs)
            has_en  = any('en' in l for l in langs)
            return {
                'video_id':    video_id,
                'has_subtitle': len(tracks) > 0,
                'has_indonesian': has_id,
                'has_english':    has_en,
                'available_langs': langs[:8],
                'track_count':    len(tracks),
            }
        except:
            return {'video_id': video_id, 'has_subtitle': False}

    # ─────────────────────────────────────────────────────────
    # EXTRACT VIDEO ID
    # ─────────────────────────────────────────────────────────

    def _extract_id(self, url: str) -> Optional[str]:
        """Extract video ID dari berbagai format URL YouTube"""
        patterns = [
            r'(?:v=|v/|youtu\.be/|embed/|shorts/)([a-zA-Z0-9_-]{11})',
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        # Mungkin sudah berupa video ID langsung
        if re.match(r'^[a-zA-Z0-9_-]{11}$', url.strip()):
            return url.strip()
        return None

    # ─────────────────────────────────────────────────────────
    # GET CAPTION TRACKS dari halaman YouTube
    # ─────────────────────────────────────────────────────────

    def _get_caption_tracks(self, video_id: str) -> List[Dict]:
        """
        Fetch halaman YouTube → extract captionTracks dari ytInitialPlayerResponse
        """
        url = f"https://www.youtube.com/watch?v={video_id}"
        try:
            req  = urllib.request.Request(url, headers=self.HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                html = resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            self.log(f"  ❌ Gagal fetch halaman YouTube: {e}")
            return []

        # Extract ytInitialPlayerResponse
        match = re.search(
            r'ytInitialPlayerResponse\s*=\s*(\{.+?\});(?:var|const|let|\s*<)',
            html, re.DOTALL
        )
        if not match:
            # Coba pattern alternatif
            match = re.search(
                r'"captionTracks":(\[.*?\])',
                html, re.DOTALL
            )
            if match:
                try:
                    return json.loads(match.group(1))
                except:
                    return []
            return []

        try:
            data   = json.loads(match.group(1))
            tracks = (data
                      .get('captions', {})
                      .get('playerCaptionsTracklistRenderer', {})
                      .get('captionTracks', []))
            return tracks
        except:
            # Fallback: cari captionTracks langsung
            m2 = re.search(r'"captionTracks":(\[.*?\])', html, re.DOTALL)
            if m2:
                try:
                    return json.loads(m2.group(1))
                except:
                    pass
            return []

    # ─────────────────────────────────────────────────────────
    # PICK BEST TRACK
    # ─────────────────────────────────────────────────────────

    def _pick_best_track(self, tracks: List[Dict], preferred_lang: str = "id") -> Optional[Dict]:
        """
        Priority:
        1. Manual subtitle bahasa preferred
        2. Auto-generated bahasa preferred
        3. Manual English
        4. Auto-generated English
        5. Track pertama yang ada
        """
        def score(t):
            lang = t.get('languageCode', '')
            kind = t.get('kind', '')
            is_manual = kind != 'asr'
            is_preferred = preferred_lang in lang
            is_english = 'en' in lang

            if is_preferred and is_manual:   return 100
            if is_preferred:                  return 90
            if is_english and is_manual:      return 50
            if is_english:                    return 40
            return 10

        if not tracks:
            return None
        return max(tracks, key=score)

    # ─────────────────────────────────────────────────────────
    # DOWNLOAD & CONVERT KE SRT
    # ─────────────────────────────────────────────────────────

    def _download_and_convert(self, track: Dict) -> Optional[str]:
        """Download XML/VTT dari track URL → convert ke SRT"""
        base_url = track.get('baseUrl', '')
        if not base_url:
            return None

        # Request format JSON3 (lebih mudah di-parse)
        json_url = base_url + "&fmt=json3"
        try:
            req  = urllib.request.Request(json_url, headers=self.HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return self._json3_to_srt(data)
        except:
            pass

        # Fallback: XML format
        try:
            req  = urllib.request.Request(base_url, headers=self.HEADERS)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read().decode("utf-8")
            return self._xml_to_srt(xml_data)
        except Exception as e:
            self.log(f"  ❌ Download subtitle gagal: {e}")
            return None

    def _json3_to_srt(self, data: Dict) -> str:
        """Convert YouTube JSON3 format ke SRT"""
        events  = data.get('events', [])
        entries = []

        for ev in events:
            # Skip non-text events
            if 'segs' not in ev:
                continue

            start_ms = ev.get('tStartMs', 0)
            dur_ms   = ev.get('dDurationMs', 3000)
            end_ms   = start_ms + dur_ms

            # Gabung semua segs
            text = ''.join(s.get('utf8', '') for s in ev['segs'])
            text = text.strip()
            if not text or text == '\n':
                continue

            # Clean up
            text = re.sub(r'\n+', ' ', text).strip()
            text = re.sub(r'\s+', ' ', text)
            if not text:
                continue

            entries.append((start_ms, end_ms, text))

        return self._entries_to_srt(entries)

    def _xml_to_srt(self, xml_data: str) -> str:
        """Convert YouTube XML transcript ke SRT"""
        # Clean HTML entities dulu
        xml_data = xml_data.replace('&amp;', '&').replace('&lt;', '<') \
                           .replace('&gt;', '>').replace('&#39;', "'") \
                           .replace('&quot;', '"')

        try:
            root    = ET.fromstring(xml_data)
            entries = []
            for text_el in root.findall('.//text'):
                start = float(text_el.get('start', 0))
                dur   = float(text_el.get('dur', 2.0))
                end   = start + dur
                raw   = (text_el.text or '').strip()
                raw   = re.sub(r'\s+', ' ', raw)
                if raw:
                    entries.append((int(start*1000), int(end*1000), raw))
            return self._entries_to_srt(entries)
        except Exception as e:
            return ""

    def _entries_to_srt(self, entries: List[Tuple]) -> str:
        """Convert list (start_ms, end_ms, text) ke SRT string"""
        lines = []
        for i, (start_ms, end_ms, text) in enumerate(entries, 1):
            lines.append(str(i))
            lines.append(f"{self._ms_to_srt(start_ms)} --> {self._ms_to_srt(end_ms)}")
            lines.append(text)
            lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _ms_to_srt(ms: int) -> str:
        """Convert milliseconds ke SRT timestamp: 00:00:00,000"""
        s, ms  = divmod(ms, 1000)
        m, s   = divmod(s, 60)
        h, m   = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


# ── Quick test ─────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    url = sys.argv[1] if len(sys.argv) > 1 else "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    f   = YTFetcher(print)
    info = f.get_video_info(url)
    print(f"\nInfo: {info}")
    srt  = f.fetch_subtitle(url, lang="id", output_srt=Path("test_output.srt"))
    if srt:
        print(f"\nSRT saved: {srt}")
        print(open(srt).read()[:500])
