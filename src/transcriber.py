"""
Transcriber - openai-whisper → SRT
Pakai openai-whisper yang stabil di Python 3.11
"""

import os
import warnings
from pathlib import Path

os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
warnings.filterwarnings("ignore")


class Transcriber:
    def __init__(self, model: str = "base", language: str = "id"):
        self.model_name = model
        self.language = language
        self._model = None

    def _load_model(self, log_fn=None):
        if self._model is None:
            try:
                import whisper
                msg = f"Loading model '{self.model_name}'..."
                print(msg)
                if log_fn:
                    log_fn(f"  ⏳ {msg}")
                self._model = whisper.load_model(self.model_name)
                if log_fn:
                    log_fn(f"  ✅ Model loaded!")
            except ImportError:
                raise ImportError(
                    "openai-whisper belum terinstall!\n"
                    "Jalankan: py -3.11 -m pip install openai-whisper"
                )
        return self._model

    def transcribe(self, video_path: Path, output_dir: Path, log_fn=None) -> Path:
        model = self._load_model(log_fn=log_fn)
        lang = None if self.language == "auto" else self.language

        if log_fn:
            log_fn(f"  🎤 Transcribing... (model={self.model_name}, lang={self.language})")

        result = model.transcribe(
            str(video_path),
            language=lang,
            verbose=False,
            task="transcribe"
        )

        if log_fn:
            log_fn(f"  ✅ {len(result['segments'])} segmen ditemukan")

        srt_path = output_dir / f"{video_path.stem}.srt"
        self._save_srt(result["segments"], srt_path)
        return srt_path

    def _save_srt(self, segments, output_path: Path):
        with open(output_path, "w", encoding="utf-8") as f:
            for i, seg in enumerate(segments, 1):
                start = self._format_time(seg["start"])
                end   = self._format_time(seg["end"])
                text  = seg["text"].strip()
                if text:
                    f.write(f"{i}\n{start} --> {end}\n{text}\n\n")

    @staticmethod
    def _format_time(seconds: float) -> str:
        h  = int(seconds // 3600)
        m  = int((seconds % 3600) // 60)
        s  = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
