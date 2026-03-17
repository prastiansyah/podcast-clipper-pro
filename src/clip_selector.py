"""
Clip Selector v6 - Duration-First Approach
==========================================
User set min/max durasi → sistem WAJIB hasilkan clip dalam range itu.

Logika:
1. Slide window seukuran [min_dur, max_dur] sepanjang video
2. Di tiap window, cari START terbaik (ada hook/audio spike)
3. Extend END sampai kalimat selesai dalam batas max_dur
4. Score tiap candidate → ambil yang terbaik
"""

import re
from typing import List, Dict, Optional

# ══════════════════════════════════════════════════════════════════════════════
# KEYWORD BANK — Podcast Indonesia (casual, slang, formal, daerah)
# ══════════════════════════════════════════════════════════════════════════════

# ── Penanda akhir kalimat ────────────────────────────────────────────────────
SENTENCE_ENDERS = [
    # Tanda baca standar
    r'[.!?]\s*$',

    # Partikel penutup khas Indonesia
    r'(gitu|gitu deh|gitu loh|gitu ya|gitu kan|gitu aja)\s*[.,]?\s*$',
    r'(kan\?|kan\.|ya\?|ya\.|loh\.|loh\?|dong\.|deh\.|nih\.|tuh\.)\s*$',
    r'(banget\.?|beneran\.?|serius\.?|literally\.?)\s*$',
    r'(tau nggak|tau kan|ngerti kan|paham kan|maksudnya)\s*[?.]?\s*$',
    r'(lah|lho|kok|sih|deh|dong|nih|nah)\s*[.!?]\s*$',

    # Konklusi / wrap up
    r'(intinya|pokoknya|makanya|akhirnya|kesimpulannya)[^.]*[.,]?\s*$',
    r'(pada akhirnya|ujung-ujungnya|at the end of the day)[^.]*\.?\s*$',
    r'(so yeah|so yep|anyway|well)[^.]*[.,]?\s*$',

    # Ekspresi emosional penutup
    r'(alhamdulillah|syukurlah|masya allah|subhanallah)\s*[.,]?\s*$',
    r'(hahaha|wkwk|wkwkwk|hehe|xixi)\s*$',
    r'(astaga|aduh|hadeh|yaelah|ya ampun)\s*[.,!]?\s*$',
    r'(mantap|keren|luar biasa|amazing|incredible)\s*[.,!]?\s*$',

    # Angka / statistik sebagai penutup kalimat
    r'\d+\s*(persen|%|juta|miliar|ribu|orang|tahun|hari|bulan)\s*[.,!]?\s*$',
]

# ── Tanda kalimat masih berlanjut ────────────────────────────────────────────
MID_SENTENCE = [
    # Koma dan konjungsi
    r',\s*$',
    r'\s(dan|tapi|tetapi|namun|akan tetapi|melainkan)\s*$',
    r'\s(atau|maupun|ataupun)\s*$',
    r'\s(karena|soalnya|sebab|lantaran|makanya)\s*$',
    r'\s(kalo|kalau|jika|bila|apabila|seandainya)\s*$',
    r'\s(ketika|saat|waktu|pas|sewaktu)\s*$',
    r'\s(dengan|bersama|melalui|lewat|via)\s*$',
    r'\s(untuk|buat|demi|agar|supaya)\s*$',
    r'\s(yang|ini|itu|tersebut)\s*$',
    r'\s(dia|mereka|kita|kami|kalian|saya|gua|gue|lo|lu|beliau)\s*$',
    r'\s(adalah|merupakan|yaitu|yakni|seperti|misalnya|contohnya)\s*$',
    r'\s(juga|pun|bahkan|malah|malahan|justru)\s*$',
    r'\s(masih|sudah|lagi|terus|kemudian|lalu|setelah)\s*$',
    r'\s(di|ke|dari|pada|dalam|antara|selama)\s*$',

    # Ellipsis dan pause
    r'\.\.\.\s*$',
    r'—\s*$',
    r'–\s*$',

    # Filler yang menandakan lanjut bicara
    r'\s(em|emm|eem|ehm|um|umm|uh|uhh|hmm|hm)\s*$',
]

# ── Penanda awal topik baru / START yang bagus ───────────────────────────────
TOPIC_STARTERS = [
    # Transisi standar
    r'^(nah[,\s]|nah ini|nah jadi)',
    r'^(oke[,\s]|oke jadi|oke nah|oke so)',
    r'^(baik[,\s]|baik jadi|baik nah)',
    r'^(jadi[,\s]|jadi nih|jadi gini|jadi ceritanya|jadi begini)',
    r'^(so[,\s]|so basically|so gini|so ceritanya)',
    r'^(sekarang[,\s]|sekarang gua|sekarang kita)',
    r'^(yak[,\s]|yak jadi|yak oke)',

    # Numbering / list
    r'^(yang (pertama|kedua|ketiga|keempat|kelima|selanjutnya|terakhir))',
    r'^(nomor (satu|dua|tiga|empat|lima|enam))',
    r'^(pertama[,\s]|kedua[,\s]|ketiga[,\s])',
    r'^(satu[,\s]|dua[,\s]|tiga[,\s])',
    r'^(poin (satu|pertama|kedua|selanjutnya))',

    # Interjeksi pengalihan
    r'^(oh iya[,\s]|oh iya btw|oh btw)',
    r'^(btw[,\s]|by the way)',
    r'^(ngomong-ngomong|berbicara soal|ngomongin soal|soal itu)',
    r'^(balik (lagi|ke topik)|balik ke)',
    r'^(lanjut[,\s]|lanjut nih|lanjut ya)',
    r'^(next[,\s]|next nih|next ya)',

    # Hook langsung
    r'^(tau nggak[,\s]|tau gak[,\s]|tau ga[,\s])',
    r'^(dengerin (nih|ya|dulu)|dengerin gua)',
    r'^(gua mau (cerita|nanya|bilang|kasih tau))',
    r'^(lo tau (nggak|gak|ga))',
    r'^(satu (hal|lagi|yang) yang)',
    r'^(ada (satu|sesuatu|hal) yang |ada yang)',

    # Pertanyaan retorik pembuka
    r'^(kenapa (coba|tuh|sih|ya))',
    r'^(gimana (ya|nih|sih|coba|caranya))',
    r'^(apa yang|apa sih|apa tuh)',
    r'^(siapa yang|siapa sih)',
    r'^(kapan (sih|tuh|ya))',

    # Emosional / reaksi
    r'^(gila (nih|ya|sih|tuh|bro|men))',
    r'^(parah (nih|ya|sih|tuh|bro))',
    r'^(serius (nih|ya|sih|lo|gua))',
    r'^(jujur (nih|ya|gua|sih|deh))',
    r'^(honestly[,\s]|frankly[,\s])',
    r'^(yang bikin gua kaget)',
    r'^(ini yang (menarik|gila|parah|lucu|penting|bikin))',
]

# ── Sinyal hook kuat / momen viral ──────────────────────────────────────────
HOOK_PATTERNS = [
    # Kejujuran & pengakuan
    r'(jujur|jujur nih|jujur ya|gua mau jujur|jujur aja)',
    r'(gua (mau |bisa |harus )?(akui|ngaku|cerita|bilang))',
    r'(pengakuan|confess|confession|baru pertama kali)',
    r'(belum pernah (gua |aku )?(cerita|bilang|ngomong|ungkapin))',
    r'(ini (rahasia|privasi|personal|sensitif))',

    # Fakta mengejutkan
    r'(faktanya|faktanya adalah|fact(a|nya)?)',
    r'(ternyata|ternyata (nih|ya|loh|guys|bro))',
    r'(sebenarnya|sebenernya|sebenarnya (tuh|nih|ya|loh))',
    r'(siapa sangka|nggak nyangka|nggak percaya|nggak (nyangka|kepikiran))',
    r'(ini (mengejutkan|shocking|gila|bikin kaget))',
    r'(yang (bikin|buat) gua kaget|yang bikin gua syok)',
    r'(plot twist|twist(nya)?|balik (lagi|badan))',

    # Pengalaman ekstrem
    r'(gua (hampir|pernah|nyaris|sempat))',
    r'(pernah (nggak|gak|ga)|pernah (lo|kamu|kalian))',
    r'(lo pernah (ngerasain|ngalamin|dapet|ketemu))',
    r'(gua (pernah|waktu itu|dulu) (hampir|sampai|bisa))',
    r'(hampir (mati|bangkrut|gagal|gila|nyerah|keluar))',
    r'(titik (terendah|paling rendah|paling parah))',

    # Angka / statistik viral
    r'\d+\s*(persen|%)',
    r'(\d+\s*(juta|miliar|triliun|ribu))',
    r'(\d+\s*(kali|x)\s*(lebih|lipat|ganda))',
    r'(dari \d+|sebesar \d+|mencapai \d+)',
    r'(rekor|all time (high|low)|tertinggi|terendah)',

    # Konflik & drama
    r'(ribut|berantem|bertengkar|konflik|drama)',
    r'(ditipu|dikecewakan|dikhianati|dizalimi|difitnah)',
    r'(marah|emosi|nangis|nangis sebentar|nangis dulu)',
    r'(kecewa|patah hati|sakit hati|tersakiti)',
    r'(dipecat|resign|keluar|cabut|hengkang)',
    r'(bangkrut|rugi|gagal|jatuh|terpuruk|kolaps)',
    r'(hampir (menyerah|nyerah|give up))',

    # Insight / wisdom
    r'(yang gua (pelajari|sadari|temukan|discover))',
    r'(gua baru (sadar|nyadar|tau|realize))',
    r'(selama ini (gua|kita|orang) (salah|keliru|nggak tau))',
    r'(cara (pandang|pikir|liat) gua berubah)',
    r'(game changer|mindset shift|eye opener)',
    r'(ini yang (kebanyakan|rata-rata|banyak) orang (nggak|tidak) tau)',

    # Pertanyaan provocative
    r'(kenapa (sih|tuh|ya|coba) (kita|orang|gua|lo))',
    r'(apa (yang|sih) bikin)',
    r'(gimana (bisa|mungkin|caranya))',
    r'(boleh (nggak|gak|ga) gua (jujur|bilang|nanya))',

    # Kata emosional kuat
    r'(gila|gokil|ngeri|parah|kaget|syok|shocked)',
    r'(lebay|mau mati|hampir gila|stress banget)',
    r'(nggak (nyangka|percaya|habis pikir|masuk akal))',
    r'(luar biasa|extraordinary|incredible|unbelievable)',

    # Status / pencapaian / kegagalan
    r'(sukses|berhasil|achieve|accomplish|capai)',
    r'(gagal|failure|fail(ed)?|mentok|stuck)',
    r'(dari (nol|0)|mulai dari (bawah|nol|awal))',
    r'(perjalanan|journey|proses|struggle)',

    # Tips & cara
    r'(rahasia|tips|cara|strategi|teknik|metode|formula)',
    r'(\d+\s*(cara|tips|langkah|step|hal))',
    r'(caranya (adalah|gini|begini|simpel|gampang))',
    r'(kunci(nya)?|rahasianya|triknya|formulanya)',
]

# ── Sinyal penutup / END yang bagus ─────────────────────────────────────────
CONCLUSION_SIGNALS = [
    # Pelajaran eksplisit
    r'(jadi pelajarannya|pelajaran yang (gua|aku|kita) (dapat|petik|ambil))',
    r'(yang (bisa|dapat|kita) (pelajari|petik|ambil) (dari|adalah))',
    r'(lesson (learned|yang gua dapat|dari ini))',
    r'(moral of the story|hikmahnya|pelajarannya)',

    # Kesimpulan
    r'(intinya (adalah|tuh|nih|ya|sih)?)',
    r'(kesimpulannya|in conclusion|to summarize|to sum up)',
    r'(pada akhirnya|ujung-ujungnya|at the end)',
    r'(jadi (kesimpulannya|intinya|pointnya|poinnya))',
    r'(bottom line(nya)?|the point is|pointnya)',

    # Refleksi personal
    r'(dari situ (gua|aku) (sadar|nyadar|belajar|tau))',
    r'(dari pengalaman (itu|ini|tersebut))',
    r'(sejak (itu|saat itu|kejadian itu) gua)',
    r'(itu (yang|lah) (bikin|buat|jadiin) gua)',
    r'(dan (itu|itulah) yang (ngubah|mengubah|bikin berubah))',
    r'(gua (jadi|mulai|akhirnya) (sadar|nyadar|paham|ngerti))',
    r'(makanya (sekarang|gua|kita)|itu kenapa (gua|kita|aku))',
    r'(dan itu (ngerubah|mengubah|bikin) gua)',

    # Penutup konversasi
    r'(gitu deh|gitu lah|gitu aja|segitu aja|segitu dulu)',
    r'(begitulah|begitu lah|begitu deh)',
    r'(ya (kira-kira|kurang lebih|begitu|gitu))',
    r'(kurang lebih (gitu|begitu|seperti itu))',
    r'(semoga (bermanfaat|membantu|berguna|menginspirasi))',
    r'(terima kasih (sudah|telah|udah) (dengerin|nonton|nyimak))',
    r'(sampai (di sini|sini aja|sini dulu))',

    # Ajakan / CTA sebagai penutup
    r'(jadi (lo|kalian|kita) (harus|perlu|bisa|boleh))',
    r'(yang (penting|harus diingat|perlu diketahui))',
    r'(take(away)?(-nya)?|hal yang bisa (lo|kita) (lakukan|ambil))',
    r'(action(nya)?|langkah (selanjutnya|berikutnya|konkret))',

    # Emosional penutup
    r'(dan gua (bersyukur|bangga|seneng|lega|bahagia) karena)',
    r'(alhamdulillah (sekarang|akhirnya|udah|sudah))',
    r'(dan sampai (sekarang|saat ini) gua (masih|tetap))',
    r'(this is (why|the reason) (gua|I|aku))',

    # Punchline penutup
    r'(hahaha|(wk)+|xixi)\s*$',
    r'(lucu (kan|ya|nggak|banget)\?)',
    r'(gimana (tuh|nih|ya) (menurut lo|menurut kalian)\?)',
    r'(setuju (nggak|gak|ga)\?|betul (kan|nggak)\?)',
]

# ── Sinyal filler / noise yang harus diabaikan ───────────────────────────────
FILLER_SIGNALS = [
    r'^(em+|uh+|hmm+|ahh?|uhh?|ehh?)\s*$',
    r'^(iya|iya iya|iya betul|iya bener|iya dong)\s*$',
    r'^(oh|oh iya|oh gitu|oh ok|oh okay|oh okee)\s*$',
    r'^(ya|ya ya|ya iya|ya dong|ya kan)\s*$',
    r'^(mm+|mmhm+)\s*$',
    r'^(hm+|hmm+|hmhm)\s*$',
    r'^(okay|ok|oke|okee|okey)\s*$',
    r'^(betul|bener|benar|correct|right|exactly)\s*$',
    r'^(wah|wow|oh wow|oh wah)\s*$',
    r'^(haha|hehe|wkwk)\s*$',
]


class ClipSelector:
    def __init__(self, min_duration: int = 60, max_duration: int = 180):
        self.min_dur = min_duration
        self.max_dur = max_duration

    def find_candidates(self, segments: List[Dict],
                        punchline_starts: List[float] = None) -> List[Dict]:
        if not segments:
            return []

        total_dur = segments[-1]['end'] - segments[0]['start']

        # Kalau video lebih pendek dari min_dur → ambil semua
        if total_dur <= self.min_dur * 1.2:
            return [self._segs_to_candidate(segments, 0, len(segments)-1)]

        # ── Phase 1: Bangun thought units ────────────────────────
        units = self._build_thought_units(segments)

        # ── Phase 2: Slide window sesuai durasi user ─────────────
        candidates = self._slide_window(units)

        # ── Phase 3: Punchline bonus clips ───────────────────────
        if punchline_starts:
            candidates.extend(self._punchline_clips(units, punchline_starts))

        # ── Deduplicate ───────────────────────────────────────────
        candidates = self._deduplicate(candidates)
        candidates.sort(key=lambda x: x['start'])
        return candidates

    # ══════════════════════════════════════════════════════════════
    # PHASE 1: THOUGHT UNITS
    # ══════════════════════════════════════════════════════════════

    def _build_thought_units(self, segments: List[Dict]) -> List[Dict]:
        units = []
        i     = 0
        total = len(segments)

        while i < total:
            unit_segs = [segments[i]]
            unit_text = segments[i]['text'].strip()
            j = i + 1

            while j < total:
                seg      = segments[j]
                gap      = seg['start'] - segments[j-1]['end']
                new_text = unit_text + ' ' + seg['text'].strip()
                wc       = len(unit_text.split())

                # Stop kalau kalimat sudah selesai dan ada pause
                if self._is_sentence_end(unit_text) and gap >= 0.3:
                    break
                if self._is_topic_start(seg['text']) and gap >= 0.2 and not self._is_filler(seg['text']):
                    break
                # Hard limit
                if wc >= 60 and gap >= 0.4:
                    j += 1
                    break
                if gap >= 2.0 and not self._is_mid_sentence(unit_text):
                    break

                unit_segs.append(seg)
                unit_text = new_text
                j += 1

            start = unit_segs[0]['start']
            end   = unit_segs[-1]['end']
            text  = ' '.join(s['text'].strip() for s in unit_segs)

            units.append({
                'start':       start,
                'end':         end,
                'duration':    end - start,
                'text':        text,
                'word_count':  len(text.split()),
                'segments':    unit_segs,
                'has_hook':    self._has_hook(text),
                'has_conc':    self._has_conclusion(text),
                'is_complete': self._is_sentence_end(text),
                'is_topic_start': self._is_topic_start(unit_segs[0]['text']),
                'audio_score': max((s.get('audio_score', 0) for s in unit_segs), default=0),
                'excitement':  max((s.get('excitement', 0) for s in unit_segs), default=0),
                'is_punchline':any(s.get('is_punchline', False) for s in unit_segs),
                'virality':    sum(s.get('virality_pct', 0) for s in unit_segs) / len(unit_segs),
            })
            i = j if j > i else i + 1

        return units

    # ══════════════════════════════════════════════════════════════
    # PHASE 2: SLIDING WINDOW — DURATION-FIRST
    # Ini inti fix: window ukurannya = [min_dur, max_dur] dari user
    # ══════════════════════════════════════════════════════════════

    def _slide_window(self, units: List[Dict]) -> List[Dict]:
        """
        Geser window setiap ~(min_dur/3) detik.
        Di tiap posisi:
        1. Cari START terbaik di sekitar window (hook/topic start)
        2. Extend END sampai kalimat selesai, dalam batas max_dur
        3. Buat candidate kalau durasi >= min_dur
        """
        candidates = []
        n          = len(units)
        step_sec   = max(10, self.min_dur // 4)  # step window
        video_start = units[0]['start']

        # Kumpulkan semua potential start points
        # Termasuk: topic starters, high audio, hooks, dan regular interval
        start_indices = set()

        for i, u in enumerate(units):
            # Selalu coba dari tiap unit yang merupakan awal topik atau punya hook
            if u['is_topic_start'] or u['has_hook'] or u['is_punchline']:
                start_indices.add(i)
            # Regular interval berdasarkan waktu
            if (u['start'] - video_start) % step_sec < u['duration']:
                start_indices.add(i)

        # Pastikan index 0 selalu dicoba
        start_indices.add(0)

        for si in sorted(start_indices):
            if si >= n:
                continue

            # Cari START terbaik: mundur sedikit kalau ada hook/topic start di dekatnya
            best_si = si
            for back in range(1, 4):
                bi = si - back
                if bi < 0:
                    break
                gap = units[si]['start'] - units[bi]['end']
                if gap > 1.0:
                    break  # terlalu jauh
                if units[bi]['has_hook'] or units[bi]['is_topic_start']:
                    best_si = bi
                    break

            # Cari END: kumpulkan semua kandidat stop point lalu pilih yang terbaik
            dur_range    = self.max_dur - self.min_dur
            # Zone ideal: 50-80% dari range (bukan 120s terus)
            target_lo    = self.min_dur + dur_range * 0.5
            target_hi    = self.min_dur + dur_range * 0.8

            last_valid_idx  = best_si
            conc_in_zone    = None   # konklusi di zone ideal
            last_conc_idx   = None   # konklusi terakhir
            complete_in_zone= None   # kalimat selesai di zone ideal
            last_complete   = best_si # kalimat selesai terakhir

            for ei in range(best_si + 1, n):
                u       = units[ei]
                cur_dur = u['end'] - units[best_si]['start']

                if cur_dur > self.max_dur:
                    break

                last_valid_idx = ei

                if cur_dur >= self.min_dur:
                    if u['is_complete'] or u['has_conc']:
                        last_complete = ei   # selalu update ke yang terbaru

                    if u['has_conc']:
                        last_conc_idx = ei
                        if target_lo <= cur_dur <= target_hi:
                            conc_in_zone = ei

                    elif u['is_complete']:
                        if target_lo <= cur_dur <= target_hi:
                            complete_in_zone = ei

            # Pilih end point — prioritas dari terbaik ke fallback:
            # 1. Konklusi di zone ideal (50-80% dari range) → paling bagus
            # 2. Konklusi terakhir sebelum max_dur
            # 3. Kalimat selesai di zone ideal
            # 4. Kalimat selesai terakhir dalam range (bukan pertama!)
            # 5. Unit terakhir dalam range (last resort)
            chosen_end = (
                conc_in_zone     if conc_in_zone     is not None else
                last_conc_idx    if last_conc_idx    is not None else
                complete_in_zone if complete_in_zone is not None else
                last_complete    if last_complete != best_si    else
                last_valid_idx
            )

            end_units = units[best_si:chosen_end + 1]
            if not end_units:
                continue

            dur = end_units[-1]['end'] - end_units[0]['start']
            if dur >= self.min_dur:
                c = self._units_to_candidate(end_units)
                candidates.append(c)

        return candidates

    # ══════════════════════════════════════════════════════════════
    # PHASE 3: PUNCHLINE CLIPS
    # ══════════════════════════════════════════════════════════════

    def _punchline_clips(self, units: List[Dict],
                         punchline_starts: List[float]) -> List[Dict]:
        candidates = []
        n = len(units)

        for ps in punchline_starts:
            # Cari unit yang mencakup punchline
            pi = None
            for i, u in enumerate(units):
                if u['start'] <= ps <= u['end'] or (pi is None and u['start'] > ps):
                    pi = max(0, i - 1) if u['start'] > ps else i
                    break

            if pi is None:
                continue

            # Mundur cari start yang bagus
            best_start = pi
            for back in range(1, 8):
                si = pi - back
                if si < 0:
                    break
                test_dur = units[pi]['end'] - units[si]['start']
                if test_dur > self.max_dur:
                    break
                best_start = si
                if units[si]['has_hook'] or units[si]['is_topic_start']:
                    break

            # Extend ke depan cari konklusi
            best_end = pi
            for fwd in range(1, 20):
                ei = pi + fwd
                if ei >= n:
                    break
                test_dur = units[ei]['end'] - units[best_start]['start']
                if test_dur > self.max_dur:
                    break
                best_end = ei
                if units[ei]['has_conc']:
                    break

            clip_units = units[best_start:best_end + 1]
            dur = clip_units[-1]['end'] - clip_units[0]['start']

            if self.min_dur <= dur <= self.max_dur * 1.1:
                c = self._units_to_candidate(clip_units)
                c['boundary_type'] = 'punchline'
                c['is_punchline']  = True
                candidates.append(c)

        return candidates

    # ══════════════════════════════════════════════════════════════
    # HELPERS
    # ══════════════════════════════════════════════════════════════

    def _units_to_candidate(self, clip_units: List[Dict]) -> Dict:
        from src.srt_parser import SRTParser
        parser = SRTParser()

        start     = clip_units[0]['start']
        end       = clip_units[-1]['end']
        dur       = end - start
        text      = ' '.join(u['text'] for u in clip_units)
        wc        = len(text.split())

        avg_audio = sum(u['audio_score'] for u in clip_units) / len(clip_units)
        avg_exc   = sum(u['excitement']  for u in clip_units) / len(clip_units)
        avg_vir   = sum(u['virality']    for u in clip_units) / len(clip_units)
        has_hook  = any(u['has_hook']    for u in clip_units)
        has_conc  = any(u['has_conc']    for u in clip_units)
        has_punch = any(u['is_punchline'] for u in clip_units)

        arc_score  = (0.5 if has_hook else 0) + (0.5 if has_conc else 0)
        hook_score = clip_units[0]['audio_score'] * 0.5 + clip_units[0]['excitement'] * 0.5

        dominant = (
            '💥 Punchline' if has_punch else
            '🎯 Full Arc'  if (has_hook and has_conc) else
            '🪝 Hook'      if has_hook else
            '✅ Complete'   if clip_units[-1]['is_complete'] else
            '📊 Standard'
        )

        return {
            'start':             start,
            'end':               end,
            'start_time':        parser._seconds_to_time(start),
            'end_time':          parser._seconds_to_time(end),
            'duration':          dur,
            'duration_seconds':  int(dur),
            'text':              text,
            'word_count':        wc,
            'audio_score':       avg_audio,
            'excitement':        avg_exc,
            'virality_pct':      avg_vir,
            'hook_score':        hook_score,
            'arc_score':         arc_score,
            'is_punchline':      has_punch,
            'has_hook':          has_hook,
            'has_conclusion':    has_conc,
            'segment_start_idx': 0,
            'segment_end_idx':   0,
            'boundary_type':     'duration_first',
            'dominant_type':     dominant,
        }

    def _segs_to_candidate(self, segments, si, ei) -> Dict:
        from src.srt_parser import SRTParser
        parser = SRTParser()
        start = segments[si]['start']
        end   = segments[ei]['end']
        text  = ' '.join(s['text'] for s in segments[si:ei+1])
        return {
            'start': start, 'end': end,
            'start_time': parser._seconds_to_time(start),
            'end_time':   parser._seconds_to_time(end),
            'duration':   end - start,
            'duration_seconds': int(end - start),
            'text': text, 'word_count': len(text.split()),
            'audio_score': 0.5, 'excitement': 0.3,
            'virality_pct': 0, 'hook_score': 0.5, 'arc_score': 0.5,
            'is_punchline': False, 'has_hook': False, 'has_conclusion': False,
            'segment_start_idx': si, 'segment_end_idx': ei,
            'boundary_type': 'full_video', 'dominant_type': '📊 Standard',
        }

    def _is_sentence_end(self, text: str) -> bool:
        text = text.strip()
        for p in SENTENCE_ENDERS:
            if re.search(p, text, re.IGNORECASE):
                return True
        return not self._is_mid_sentence(text)

    def _is_mid_sentence(self, text: str) -> bool:
        text = text.strip()
        for p in MID_SENTENCE:
            if re.search(p, text, re.IGNORECASE):
                return True
        return False

    def _is_topic_start(self, text: str) -> bool:
        text = text.strip().lower()
        for p in TOPIC_STARTERS:
            if re.search(p, text):
                return True
        return False

    def _is_filler(self, text: str) -> bool:
        """Cek apakah segment ini hanya filler/noise."""
        text = text.strip().lower()
        if len(text.split()) <= 2:  # sangat pendek
            for p in FILLER_SIGNALS:
                if re.search(p, text):
                    return True
        return False

    def _is_filler(self, text: str) -> bool:
        """Cek apakah segment ini hanya filler/noise."""
        text = text.strip().lower()
        if len(text.split()) <= 3:
            for p in FILLER_SIGNALS:
                if re.search(p, text):
                    return True
        return False

    def _has_hook(self, text: str) -> bool:
        text = text.lower()
        for p in HOOK_PATTERNS:
            if re.search(p, text):
                return True
        return False

    def _has_conclusion(self, text: str) -> bool:
        text = text.lower()
        for p in CONCLUSION_SIGNALS:
            if re.search(p, text):
                return True
        return False

    def _deduplicate(self, candidates: List[Dict]) -> List[Dict]:
        if not candidates:
            return []
        candidates.sort(key=lambda x: x['start'])
        unique = [candidates[0]]
        for cur in candidates[1:]:
            if max((self._overlap(cur, ex) for ex in unique), default=0) < 0.55:
                unique.append(cur)
        return unique

    @staticmethod
    def _overlap(a: Dict, b: Dict) -> float:
        overlap = max(0, min(a['end'], b['end']) - max(a['start'], b['start']))
        shorter = min(a['duration'], b['duration'])
        return overlap / shorter if shorter > 0 else 0