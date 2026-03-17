# 🎙️ Podcast Clipper - Auto Pipeline

Gabungan **auto-subtitle-srt** + **AIclip** jadi satu pipeline otomatis.

```
Video → Whisper AI (SRT) → Clip Detector → Quality Gates → FFmpeg → TikTok Clips
```

## ✨ Fitur

- 🎤 **Auto Transcribe** — Whisper AI (tiny/base/small/medium/large)
- 🔍 **Smart Clip Detection** — sliding window + natural boundaries
- 📊 **4-Dimensi Scoring** — emotional, opinion, surprise, conversational
- 🚪 **Quality Gates** — 3 gate system, reject clip jelek otomatis
- 🔪 **Ruthless Mode** — hanya top 20% clip yang lolos
- ✂️ **Auto Cut** — FFmpeg langsung cut video
- 📦 **Batch Mode** — proses banyak video sekaligus
- 🇮🇩 **Full Bahasa Indonesia** — keyword database Indonesia + English

## 🚀 Install

```bash
# Clone repo
git clone https://github.com/prastiansyah/podcast-clipper
cd podcast-clipper

# Install dependencies
pip install -r requirements.txt

# Install FFmpeg
# Windows: https://ffmpeg.org/download.html
# Mac: brew install ffmpeg
# Linux: sudo apt install ffmpeg
```

## 📖 Usage

### Basic (satu video)
```bash
python main.py podcast.mp4
```

### Dengan opsi lengkap
```bash
python main.py podcast.mp4 \
  --model medium \       # whisper model
  --language id \        # bahasa indonesia
  --clips 5 \            # max 5 clips
  --min-duration 25 \    # min 25 detik
  --max-duration 90 \    # max 90 detik
  --mode normal \        # normal / ruthless
  --output ./hasil/      # output folder
```

### Skip transcription (pakai SRT yang sudah ada)
```bash
python main.py podcast.mp4 --srt existing.srt
```

### Batch mode (banyak video)
```bash
python main.py ./folder_video/ --batch --model base
```

## 🎯 Mode

| Mode | Deskripsi |
|------|-----------|
| `normal` | Lebih banyak clip, threshold lebih rendah |
| `ruthless` | Hanya top 20%, maksimal 2 clip, kualitas tertinggi |

## 📊 Whisper Models

| Model | RAM | Kecepatan | Akurasi |
|-------|-----|-----------|---------|
| tiny | 1GB | ⚡⚡⚡⚡⚡ | ⭐⭐⭐ |
| base | 2GB | ⚡⚡⚡⚡ | ⭐⭐⭐⭐ |
| small | 4GB | ⚡⚡⚡ | ⭐⭐⭐⭐ |
| medium | 6GB | ⚡⚡ | ⭐⭐⭐⭐⭐ |
| large | 10GB | ⚡ | ⭐⭐⭐⭐⭐ |

**Rekomendasi:** `base` untuk testing cepat, `medium` untuk produksi.

## 📁 Output

```
output/
└── nama_video/
    ├── nama_video.srt              ← transcript
    ├── clip_01_emotional_score85_00-05-23.mp4
    ├── clip_02_opinion_score72_00-12-41.mp4
    ├── clip_03_surprise_score68_00-23-10.mp4
    └── manifest.json              ← detail semua clips + FFmpeg commands
```

## 🏗️ Arsitektur

```
main.py
├── src/
│   ├── transcriber.py      ← Whisper AI → SRT
│   ├── srt_parser.py       ← SRT → segments
│   ├── clip_selector.py    ← detect candidate moments
│   ├── scoring_engine.py   ← 4-dimensi scoring (NO API KEY)
│   ├── quality_gates.py    ← 3-gate filter system
│   └── exporter.py         ← FFmpeg auto-cut
└── utils/
    └── logger.py           ← colored terminal output
```

## 📄 License

MIT — Free untuk personal & komersial
