#!/usr/bin/env python3
"""
🎙️ Podcast Clipper GUI
Modern dark-mode GUI menggunakan CustomTkinter
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import threading
import subprocess
import sys
import os
import json
from pathlib import Path
import time

# Fix Windows cp1252 encoding crash di subprocess threads
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ.setdefault("PYTHONUTF8", "1")
import sys
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# ─── Setup theme ──────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ─── Color Palette ────────────────────────────────────────────
COLORS = {
    "bg":         "#0f0f1a",
    "surface":    "#1a1a2e",
    "surface2":   "#16213e",
    "accent":     "#7c3aed",
    "accent2":    "#db2777",
    "success":    "#10b981",
    "warning":    "#f59e0b",
    "error":      "#ef4444",
    "text":       "#f1f5f9",
    "text_muted": "#64748b",
    "cyan":       "#22d3ee",
}


class ClipCard(ctk.CTkFrame):
    """Card widget untuk menampilkan satu clip result"""

    TYPE_COLORS = {
        "emotional":      ("#7c3aed", "#4c1d95"),
        "opinion":        ("#0891b2", "#164e63"),
        "surprise":       ("#d97706", "#78350f"),
        "conversational": ("#059669", "#064e3b"),
        "controversial":  ("#dc2626", "#7f1d1d"),
        "humor":          ("#7c3aed", "#4c1d95"),
    }
    TYPE_EMOJI = {
        "emotional": "💜", "opinion": "💡", "surprise": "⚡",
        "conversational": "💬", "controversial": "🔥", "humor": "😂",
    }

    def __init__(self, parent, clip_data: dict, index: int, **kwargs):
        super().__init__(parent, fg_color="#1e1e3a", corner_radius=12, **kwargs)
        self.clip_data = clip_data
        self._build(index)

    def _build(self, index: int):
        clip = self.clip_data
        clip_type = clip.get("dominant_type", "clip")
        score = clip.get("score", 0)
        score_pct = int(score * 100)

        accent, _ = self.TYPE_COLORS.get(clip_type, ("#7c3aed", "#4c1d95"))
        emoji = self.TYPE_EMOJI.get(clip_type, "📌")

        # ── Header row ──
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=14, pady=(12, 6))

        # Rank badge
        ctk.CTkLabel(header, text=f"#{index}", font=("Inter", 13, "bold"),
                     fg_color="#7c3aed", text_color="white",
                     corner_radius=6, width=32, height=24).pack(side="left", padx=(0, 8))

        # Type badge
        ctk.CTkLabel(header, text=f"{emoji} {clip_type}", font=("Inter", 11, "bold"),
                     fg_color=accent, text_color="white",
                     corner_radius=6, padx=8, height=24).pack(side="left", padx=(0, 8))

        # Score bar (right side)
        score_frame = ctk.CTkFrame(header, fg_color="transparent")
        score_frame.pack(side="right")
        ctk.CTkLabel(score_frame, text=f"Score: {score_pct}%",
                     font=("Inter", 11, "bold"),
                     text_color="#22d3ee").pack(side="right")

        # Hook score badge
        hook_score = clip.get('hook_score', 0)
        hook_pct   = int(hook_score * 100)
        hook_color = "#ef4444" if hook_pct >= 70 else "#f59e0b" if hook_pct >= 40 else "#64748b"
        hook_bg    = "#2e0a0a" if hook_pct >= 70 else "#2e1f0a" if hook_pct >= 40 else "#1a1a2e"
        ctk.CTkLabel(score_frame,
                     text=f"🪝 Hook {hook_pct}%",
                     font=("Inter", 10, "bold"),
                     fg_color=hook_bg, text_color=hook_color,
                     corner_radius=6, padx=6, height=20).pack(side="right", padx=(0, 8))

        # ── Score badges row ──
        badges_row = ctk.CTkFrame(header, fg_color="transparent")
        badges_row.pack(side="left", padx=(4, 0))

        arc_score = clip.get('arc_score', 0)
        arc_pct   = int(arc_score * 100)
        if arc_pct > 0:
            arc_color = "#22d3ee" if arc_pct >= 50 else "#64748b"
            ctk.CTkLabel(badges_row, text=f"🎬 Arc {arc_pct}%",
                         font=("Inter", 9), fg_color="#0a1a2e",
                         text_color=arc_color, corner_radius=4,
                         padx=5, height=18).pack(side="left", padx=2)

        if clip.get('is_punchline') or clip.get('boundary_type') == 'punchline':
            ctk.CTkLabel(badges_row, text="🎯 Punchline",
                         font=("Inter", 9, "bold"), fg_color="#1a0a00",
                         text_color="#f59e0b", corner_radius=4,
                         padx=5, height=18).pack(side="left", padx=2)

        excitement = clip.get('excitement', 0)
        if excitement > 0.4:
            ctk.CTkLabel(badges_row, text=f"🔥 Excited",
                         font=("Inter", 9), fg_color="#1a0000",
                         text_color="#ef4444", corner_radius=4,
                         padx=5, height=18).pack(side="left", padx=2)

        btype = clip.get('boundary_type', '')
        btype_label = {'pause': '⏸️ Pause', 'topic': '📌 Topic', 'punchline': '🎯 Punch'}.get(btype, '')
        if btype_label:
            ctk.CTkLabel(badges_row, text=btype_label,
                         font=("Inter", 9), fg_color="#0a0a1a",
                         text_color="#6b7280", corner_radius=4,
                         padx=5, height=18).pack(side="left", padx=2)

        # ── Timestamp ──
        ts_frame = ctk.CTkFrame(self, fg_color="#0f0f1a", corner_radius=8)
        ts_frame.pack(fill="x", padx=14, pady=4)

        ts_text = f"⏱  {clip.get('start_time', '')}  →  {clip.get('end_time', '')}   ({clip.get('duration_seconds', 0)}s)"
        ctk.CTkLabel(ts_frame, text=ts_text,
                     font=("Courier", 13, "bold"),
                     text_color="#22d3ee").pack(padx=12, pady=8)

        # ── Hook preview ──
        hook_prev = clip.get('hook_preview', '')
        if hook_prev:
            hook_frame = ctk.CTkFrame(self, fg_color="#120820", corner_radius=8)
            hook_frame.pack(fill="x", padx=14, pady=(0, 4))
            ctk.CTkLabel(hook_frame, text="🪝  HOOK PEMBUKA:",
                         font=("Inter", 9, "bold"), text_color="#7c3aed").pack(anchor="w", padx=10, pady=(6,0))
            ctk.CTkLabel(hook_frame, text=f'"{hook_prev}"',
                         font=("Inter", 11, "bold"), text_color="#c4b5fd",
                         wraplength=460, justify="left", anchor="w").pack(fill="x", padx=10, pady=(2,6))

        # ── AI Hooks (jika ada) ──
        ai_hooks = clip.get('ai_hooks', [])
        if ai_hooks:
            ai_frame = ctk.CTkFrame(self, fg_color="#0a1a0a", corner_radius=8)
            ai_frame.pack(fill="x", padx=14, pady=(0, 4))
            ctk.CTkLabel(ai_frame, text="🤖  AI HOOK ALTERNATIVES:",
                         font=("Inter", 9, "bold"), text_color="#10b981").pack(anchor="w", padx=10, pady=(6,2))
            for j, hook in enumerate(ai_hooks[:3], 1):
                hook_row = ctk.CTkFrame(ai_frame, fg_color="#0f2a0f", corner_radius=6)
                hook_row.pack(fill="x", padx=8, pady=2)
                ctk.CTkLabel(hook_row, text=f"{j}. {hook}",
                             font=("Inter", 10), text_color="#6ee7b7",
                             wraplength=440, justify="left", anchor="w").pack(
                                 side="left", fill="x", expand=True, padx=8, pady=4)
                ctk.CTkButton(hook_row, text="📋", width=26, height=26,
                              fg_color="transparent",
                              command=lambda h=hook: self._copy_text(h)).pack(side="right", padx=4)
            ctk.CTkLabel(ai_frame, text="", height=4).pack()

        # ── AI Title & Hashtags ──
        ai_title = clip.get('ai_title', '')
        ai_tags  = clip.get('ai_hashtags', [])
        if ai_title or ai_tags:
            meta_frame = ctk.CTkFrame(self, fg_color="#1a1000", corner_radius=8)
            meta_frame.pack(fill="x", padx=14, pady=(0, 4))
            if ai_title:
                ctk.CTkLabel(meta_frame, text=f"📌  {ai_title}",
                             font=("Inter", 11, "bold"), text_color="#fbbf24",
                             anchor="w").pack(fill="x", padx=10, pady=(6, 2))
            if ai_tags:
                tags_str = "  ".join(ai_tags[:8])
                ctk.CTkLabel(meta_frame, text=tags_str,
                             font=("Inter", 9), text_color="#92400e",
                             wraplength=460, justify="left").pack(fill="x", padx=10, pady=(0, 6))

        # ── Preview text ──
        preview = clip.get("text_preview") or clip.get("text", "")
        if len(preview) > 200:
            preview = preview[:200] + "..."

        ctk.CTkLabel(self, text=preview, font=("Inter", 11),
                     text_color="#94a3b8", wraplength=480,
                     justify="left", anchor="w").pack(fill="x", padx=14, pady=(0, 8))

        # ── Thumbnail preview (jika ada) ──
        thumb_file = clip.get('thumbnail_file', '')
        if thumb_file and Path(thumb_file).exists():
            thumb_section = ctk.CTkFrame(self, fg_color="#0d0d1f", corner_radius=8)
            thumb_section.pack(fill="x", padx=14, pady=(0, 4))

            th_header = ctk.CTkFrame(thumb_section, fg_color="transparent")
            th_header.pack(fill="x", padx=10, pady=(8, 4))
            ctk.CTkLabel(th_header, text="🖼️  THUMBNAIL:",
                         font=("Inter", 9, "bold"), text_color="#0891b2").pack(side="left")
            ctk.CTkButton(th_header, text="📂 Buka File",
                          width=90, height=22, font=("Inter", 9),
                          fg_color="#0c4a6e", hover_color="#075985",
                          command=lambda f=thumb_file: self._open_file(f)).pack(side="right")

            try:
                from PIL import Image as PILImage
                img = PILImage.open(thumb_file)
                max_w = 440
                ratio = max_w / img.width
                new_h = int(img.height * ratio)
                img   = img.resize((max_w, new_h), PILImage.LANCZOS)
                ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(max_w, new_h))
                ctk.CTkLabel(thumb_section, image=ctk_img, text="").pack(padx=10, pady=(0, 8))
            except Exception:
                ctk.CTkLabel(thumb_section, text=f"📁 {Path(thumb_file).name}",
                             font=("Inter", 10), text_color="#64748b").pack(padx=10, pady=(0, 8))

        # ── Action buttons ──
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkButton(btn_row, text="📋 Copy Timestamp",
                      width=130, height=28, font=("Inter", 11),
                      fg_color="#1e3a5f", hover_color="#2d5986",
                      command=lambda: self._copy_ts()).pack(side="left", padx=(0, 6))

        ctk.CTkButton(btn_row, text="⚡ Copy FFmpeg",
                      width=120, height=28, font=("Inter", 11),
                      fg_color="#2d1b69", hover_color="#4c1d95",
                      command=lambda: self._copy_ffmpeg()).pack(side="left")

        out_file = clip.get("output_file")
        if out_file and Path(out_file).exists():
            ctk.CTkButton(btn_row, text="📂 Buka Folder",
                          width=110, height=28, font=("Inter", 11),
                          fg_color="#064e3b", hover_color="#065f46",
                          command=lambda: self._open_folder(out_file)).pack(side="right")

        # ── Rating buttons (Feedback Loop) ──────────────────────
        rating_row = ctk.CTkFrame(self, fg_color="#0a0a18", corner_radius=8)
        rating_row.pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkLabel(rating_row, text="Rating clip ini:",
                     font=("Inter", 9), text_color="#374151").pack(side="left", padx=(10, 6), pady=6)

        self._rating_status = ctk.CTkLabel(rating_row, text="",
                                            font=("Inter", 9), text_color="#6b7280")
        self._rating_status.pack(side="right", padx=(0, 10))

        for emoji, label, rating_val, color in [
            ("👍", "Bagus", "good", "#059669"),
            ("🤔", "Biasa", "ok",   "#d97706"),
            ("👎", "Jelek", "bad",  "#dc2626"),
        ]:
            ctk.CTkButton(rating_row,
                          text=f"{emoji} {label}",
                          width=70, height=24, font=("Inter", 10),
                          fg_color=color, hover_color=color,
                          command=lambda r=rating_val: self._rate(r)
                          ).pack(side="left", padx=3, pady=6)

    def _rate(self, rating: str):
        """Kirim rating ke feedback loop + virality DB"""
        try:
            # FeedbackLoop — optional, skip kalau modul tidak ada
            try:
                from src.feedback_loop import FeedbackLoop
                fb = FeedbackLoop()
                fb.record(self.clip_data, rating)
            except Exception:
                pass  # feedback_loop tidak wajib ada

            # ViralityDB — optional
            try:
                from src.virality_db import ViralityDB
                vdb   = ViralityDB()
                liked = rating == "good"
                ctype = self.clip_data.get("type", self.clip_data.get("dominant_type", ""))
                vdb.record_feedback(self.clip_data.get("text", "")[:300], liked, ctype)
            except Exception:
                pass  # virality_db tidak wajib ada

            emoji = {"good": "👍 Dicatat!", "ok": "🤔 Dicatat!", "bad": "👎 Dicatat!"}.get(rating, "✅")
            self._rating_status.configure(text=emoji, text_color="#22d3ee")
        except Exception as e:
            self._rating_status.configure(text=f"✅ {rating}", text_color="#22d3ee")

    def _copy_text(self, text: str):
        self.clipboard_clear()
        self.clipboard_append(text)

    def _copy_ts(self):
        clip = self.clip_data
        text = f"{clip.get('start_time', '')} - {clip.get('end_time', '')}"
        self.clipboard_clear()
        self.clipboard_append(text)

    def _copy_ffmpeg(self):
        cmd = self.clip_data.get("ffmpeg_command", "")
        self.clipboard_clear()
        self.clipboard_append(cmd)

    def _open_file(self, file_path: str):
        """Buka file langsung (bukan folder)"""
        if sys.platform == "win32":
            os.startfile(file_path)
        elif sys.platform == "darwin":
            subprocess.run(["open", file_path])
        else:
            subprocess.run(["xdg-open", file_path])

    def _open_folder(self, file_path):
        folder = str(Path(file_path).parent)
        if sys.platform == "win32":
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.run(["open", folder])
        else:
            subprocess.run(["xdg-open", folder])


class PodcastClipperApp(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("🎙️ Podcast Clipper Pro")
        self.geometry("1000x820")
        self.minsize(900, 680)
        self.configure(fg_color=COLORS["bg"])

        # Load config
        sys.path.insert(0, str(Path(__file__).parent))
        from src.config import load as cfg_load
        self._cfg = cfg_load()

        # State
        self.video_path        = tk.StringVar()
        self.srt_path          = tk.StringVar()
        self.yt_url            = tk.StringVar()  # NEW: YouTube URL
        self.output_path       = tk.StringVar(value=str(Path.home() / "podcast_clips"))
        self.batch_mode_var    = tk.BooleanVar(value=False)
        self._batch_queue      = []   # list of video paths untuk batch
        self._batch_current    = 0
        self._batch_total      = 0
        self.model_var         = tk.StringVar(value=self._cfg.get("whisper_model", "medium"))
        self.lang_var          = tk.StringVar(value=self._cfg.get("language", "id"))
        self.clips_var         = tk.IntVar(value=self._cfg.get("max_clips", 5))
        self.min_dur_var       = tk.IntVar(value=self._cfg.get("min_clip_duration", 20))
        self.max_dur_var       = tk.IntVar(value=self._cfg.get("max_clip_duration", 120))
        self.skip_intro_var    = tk.IntVar(value=self._cfg.get("skip_intro_seconds", 90))
        self.platform_var      = tk.StringVar(value=self._cfg.get("platform", "tiktok"))
        self.use_ai_context    = tk.BooleanVar(value=self._cfg.get("use_ai_context", False))
        self.mode_var          = tk.StringVar(value=self._cfg.get("mode", "normal"))
        # transcription_mode: "whisper" | "srt" | "youtube"
        self.transcription_mode = tk.StringVar(value="whisper")
        self.use_existing_srt   = tk.BooleanVar(value=False)  # legacy compat
        self._running           = False
        self._spinner_job       = None
        self._active_step       = None

        # Feature toggles
        self.use_audio_analysis  = tk.BooleanVar(value=self._cfg.get("audio_analysis", True))
        self.use_auto_reframe    = tk.BooleanVar(value=False)  # disabled - tidak akurat
        self.use_burn_subtitles  = tk.BooleanVar(value=self._cfg.get("burn_subtitles", False))
        self.sub_highlight_var  = tk.StringVar(value=self._cfg.get("sub_highlight", "auto"))
        self.sub_speaker_color  = tk.BooleanVar(value=self._cfg.get("sub_speaker_color", False))
        self.use_karaoke_mode   = tk.BooleanVar(value=self._cfg.get("use_karaoke_mode", False))
        self.karaoke_style_var   = tk.StringVar(value=self._cfg.get("karaoke_style", "default"))
        self.karaoke_y_var       = tk.DoubleVar(value=self._cfg.get("karaoke_y_pct", 0.82))
        self.karaoke_emoji_cooldown = tk.DoubleVar(value=self._cfg.get("karaoke_emoji_cooldown", 3.0))
        self.karaoke_fontsize_var = tk.IntVar(value=self._cfg.get("karaoke_fontsize", 44))
        self.karaoke_margin_var   = tk.IntVar(value=self._cfg.get("karaoke_margin", 140))
        self.use_karaoke_mode   = tk.BooleanVar(value=self._cfg.get("use_karaoke_mode", False))
        self.karaoke_style_var   = tk.StringVar(value=self._cfg.get("karaoke_style", "default"))
        self.karaoke_y_var       = tk.DoubleVar(value=self._cfg.get("karaoke_y_pct", 0.82))
        self.karaoke_emoji_cooldown = tk.DoubleVar(value=self._cfg.get("karaoke_emoji_cooldown", 3.0))
        self.karaoke_fontsize_var = tk.IntVar(value=self._cfg.get("karaoke_fontsize", 44))
        self.karaoke_margin_var   = tk.IntVar(value=self._cfg.get("karaoke_margin", 140))
        self.use_thumbnail       = tk.BooleanVar(value=self._cfg.get("generate_thumbnail", True))

        # AI mode
        self.ai_mode_var         = tk.BooleanVar(value=self._cfg.get("ai_mode", False))
        self.api_key_var         = tk.StringVar(value=self._cfg.get("api_key", ""))
        self.groq_key_var        = tk.StringVar(value=self._cfg.get("groq_api_key", ""))
        self.use_groq_scoring    = tk.BooleanVar(value=self._cfg.get("use_groq_scoring", False))
        self.use_groq_whisper   = tk.BooleanVar(value=self._cfg.get("use_groq_whisper", False))
        self.use_groq_moments    = tk.BooleanVar(value=self._cfg.get("use_groq_moments", False))
        self.moment_provider     = tk.StringVar(value=self._cfg.get("moment_provider", "groq"))
        self.moment_openai_key   = tk.StringVar(value=self._cfg.get("moment_openai_key", ""))
        self.moment_claude_key   = tk.StringVar(value=self._cfg.get("moment_claude_key", ""))
        # AI Full Context mode
        self.use_ai_highlight    = tk.BooleanVar(value=self._cfg.get("use_ai_highlight", False))
        self.ai_hl_provider      = tk.StringVar(value=self._cfg.get("ai_hl_provider", "groq"))
        self.openai_key_var      = tk.StringVar(value=self._cfg.get("openai_api_key", ""))
        self.claude_key_var      = tk.StringVar(value=self._cfg.get("claude_api_key", ""))
        # AI Full Context mode
        self.use_ai_highlight    = tk.BooleanVar(value=self._cfg.get("use_ai_highlight", False))
        self.ai_hl_provider      = tk.StringVar(value=self._cfg.get("ai_hl_provider", "groq"))
        self.openai_key_var      = tk.StringVar(value=self._cfg.get("openai_api_key", ""))
        self.claude_key_var      = tk.StringVar(value=self._cfg.get("claude_api_key", ""))
        self.api_provider_var    = tk.StringVar(value=self._cfg.get("api_provider", "anthropic"))
        self.use_ai_hook         = tk.BooleanVar(value=self._cfg.get("ai_hook_rewriter", False))
        self.use_ai_scoring      = tk.BooleanVar(value=self._cfg.get("ai_scoring_boost", False))
        self.use_ai_metadata     = tk.BooleanVar(value=True)

        self._build_ui()

    # ═══════════════════════════════════════════════════════════
    # BUILD UI
    # ═══════════════════════════════════════════════════════════

    def _build_ui(self):
        # ── Title bar ──
        title_frame = ctk.CTkFrame(self, fg_color="#1a0a2e", height=60, corner_radius=0)
        title_frame.pack(fill="x")
        title_frame.pack_propagate(False)

        ctk.CTkLabel(title_frame, text="🎙️",
                     font=("Inter", 22),
                     text_color="#a78bfa").pack(side="left", padx=(16, 4), pady=15)
        ctk.CTkLabel(title_frame, text="Podcast Clipper Pro",
                     font=("Inter", 18, "bold"),
                     text_color="white").pack(side="left", padx=(0, 12), pady=15)
        ctk.CTkFrame(title_frame, fg_color="#7c3aed", width=2, height=24,
                     corner_radius=0).pack(side="left")
        ctk.CTkLabel(title_frame, text="Auto Video → TikTok Clips  |  AI-Powered",
                     font=("Inter", 11), text_color="#6d7a99").pack(side="left", padx=12, pady=15)

        # ── Main layout: left panel + right results ──
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=0, pady=0)

        # Left panel (settings) - fixed width
        self.left_panel = ctk.CTkScrollableFrame(content, width=310,
                                                  fg_color=COLORS["surface"],
                                                  corner_radius=0)
        self.left_panel.pack(side="left", fill="y", padx=0, pady=0)

        # Right panel (log + results)
        right = ctk.CTkFrame(content, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True)

        self._build_settings(self.left_panel)
        self._build_right(right)

    def _build_settings(self, parent):
        pad = {"padx": 16, "pady": 5}

        # ════════════════════════════════════════
        # 1. INPUT VIDEO (dari folder lokal)
        # ════════════════════════════════════════
        self._section_title(parent, "📁 INPUT VIDEO (Lokal)")

        ctk.CTkLabel(parent, text="File Video:", font=("Inter", 11),
                     text_color="#94a3b8").pack(anchor="w", **pad)
        vid_row = ctk.CTkFrame(parent, fg_color="transparent")
        vid_row.pack(fill="x", **pad)
        ctk.CTkEntry(vid_row, textvariable=self.video_path,
                     placeholder_text="Pilih file video dari folder...",
                     font=("Inter", 11), height=32).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(vid_row, text="📂", width=36, height=32,
                      fg_color="#2d1b69", hover_color="#4c1d95",
                      command=self._browse_video).pack(side="right", padx=(4, 0))

        ctk.CTkLabel(parent, text="Output Folder:", font=("Inter", 11),
                     text_color="#94a3b8").pack(anchor="w", **pad)
        out_row = ctk.CTkFrame(parent, fg_color="transparent")
        out_row.pack(fill="x", **pad)
        ctk.CTkEntry(out_row, textvariable=self.output_path,
                     font=("Inter", 11), height=32).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(out_row, text="📂", width=36, height=32,
                      fg_color="#064e3b", command=self._browse_output).pack(side="right", padx=(4, 0))

        # ════════════════════════════════════════
        # ════════════════════════════════════════
        # 1b. BATCH MODE
        # ════════════════════════════════════════
        # Wrapper selalu ter-pack → posisi tidak berubah saat toggle
        self.batch_wrapper = ctk.CTkFrame(parent, fg_color="transparent")
        self.batch_wrapper.pack(fill="x", padx=0, pady=0)

        batch_row = ctk.CTkFrame(self.batch_wrapper, fg_color="transparent")
        batch_row.pack(fill="x", padx=16, pady=(0, 4))
        ctk.CTkSwitch(batch_row, text="⚡ Batch Mode (proses banyak video sekaligus)",
                      variable=self.batch_mode_var,
                      font=("Inter", 10), text_color="#94a3b8",
                      command=self._toggle_batch_mode).pack(side="left")

        # batch_frame di dalam wrapper — show/hide tanpa mengubah posisi
        self.batch_frame = ctk.CTkFrame(self.batch_wrapper, fg_color="#0d0d20", corner_radius=8)
        # TIDAK di-pack dulu — akan di-pack saat switch aktif

        self.batch_list_label = ctk.CTkLabel(
            self.batch_frame, text="0 video dipilih",
            font=("Inter", 10, "bold"), text_color="#22d3ee"
        )
        self.batch_list_label.pack(anchor="w", padx=10, pady=(8,2))
        self.batch_listbox_frame = ctk.CTkScrollableFrame(
            self.batch_frame, height=80, fg_color="#060618"
        )
        self.batch_listbox_frame.pack(fill="x", padx=8, pady=(0,4))
        self._batch_labels = []

        btn_row = ctk.CTkFrame(self.batch_frame, fg_color="transparent")
        btn_row.pack(fill="x", padx=8, pady=(0,8))
        ctk.CTkButton(btn_row, text="➕ Tambah Video", width=120, height=28,
                      fg_color="#1e3a5f", hover_color="#2563eb",
                      font=("Inter", 10), command=self._batch_add).pack(side="left", padx=(0,4))
        ctk.CTkButton(btn_row, text="📁 Tambah Folder", width=120, height=28,
                      fg_color="#1e3a5f", hover_color="#2563eb",
                      font=("Inter", 10), command=self._batch_add_folder).pack(side="left", padx=(0,4))
        ctk.CTkButton(btn_row, text="🗑 Clear", width=60, height=28,
                      fg_color="#3d1a1a", hover_color="#7f1d1d",
                      font=("Inter", 10), command=self._batch_clear).pack(side="left")

        # 2. MODE TRANSKRIPSI
        # ════════════════════════════════════════
        self._section_title(parent, "🎤 MODE TRANSKRIPSI")

        mode_bg = ctk.CTkFrame(parent, fg_color="#0d0d20", corner_radius=8)
        mode_bg.pack(fill="x", padx=16, pady=4)

        # ── Option A: YouTube URL (PALING CEPAT) ──
        opt_yt = ctk.CTkFrame(mode_bg, fg_color="#0a0f1a", corner_radius=6)
        opt_yt.pack(fill="x", padx=8, pady=(6, 2))
        yt_header = ctk.CTkFrame(opt_yt, fg_color="transparent")
        yt_header.pack(fill="x")
        ctk.CTkRadioButton(yt_header,
                           text="▶  Download dari YouTube",
                           variable=self.transcription_mode,
                           value="youtube",
                           font=("Inter", 11, "bold"), text_color="#f87171",
                           command=self._toggle_mode).pack(side="left", anchor="w", padx=10, pady=6)
        ctk.CTkLabel(yt_header, text="⚡ TERCEPAT",
                     font=("Inter", 8, "bold"), fg_color="#7f1d1d",
                     text_color="#fca5a5", corner_radius=4,
                     padx=4).pack(side="left")

        # YouTube URL input + quality + download
        self.yt_quality     = tk.StringVar(value="best")
        # Auto-detect cookies.txt di root project
        _root = Path(__file__).parent
        _auto_cookie = next(
            (str(p) for p in [
                _root / "cookies.txt",
                _root / "youtube_cookies.txt",
                _root / "yt_cookies.txt",
                _root / "cookies" / "cookies.txt",
            ] if p.exists()), ""
        )
        self.yt_cookie_src  = tk.StringVar(value="file" if _auto_cookie else "none")
        self.yt_cookie_file = tk.StringVar(value=_auto_cookie)
        if _auto_cookie:
            self._cfg["last_cookie_file"] = _auto_cookie

        self.yt_frame = ctk.CTkFrame(mode_bg, fg_color="#1a0a0a", corner_radius=6)
        yt_inner = ctk.CTkFrame(self.yt_frame, fg_color="transparent")
        yt_inner.pack(fill="x", padx=8, pady=6)

        # URL row
        ctk.CTkLabel(yt_inner, text="▶  YouTube URL:",
                     font=("Inter", 10), text_color="#f87171").pack(anchor="w", pady=(0, 4))
        yt_row = ctk.CTkFrame(yt_inner, fg_color="transparent")
        yt_row.pack(fill="x")
        ctk.CTkEntry(yt_row, textvariable=self.yt_url,
                     placeholder_text="https://youtube.com/watch?v=...",
                     font=("Inter", 10), height=32,
                     border_color="#dc2626").pack(side="left", fill="x", expand=True)
        ctk.CTkButton(yt_row, text="🔍", width=36, height=32,
                      fg_color="#7f1d1d", hover_color="#991b1b",
                      command=self._check_yt_info).pack(side="right", padx=(4, 0))

        # Video info label
        self.yt_info_label = ctk.CTkLabel(yt_inner, text="",
                                           font=("Inter", 9), text_color="#64748b",
                                           wraplength=260, justify="left")
        self.yt_info_label.pack(anchor="w", pady=(4, 2))

        # Quality selector
        q_row = ctk.CTkFrame(yt_inner, fg_color="transparent")
        q_row.pack(fill="x", pady=(4, 2))
        ctk.CTkLabel(q_row, text="Kualitas:", font=("Inter", 10),
                     text_color="#94a3b8").pack(side="left", padx=(0, 6))
        for val, label in [
            ("720p", "720p"), ("1080p", "1080p"),
            ("2k", "2K"), ("4k", "4K ✨"), ("best", "Best 🔥"),
        ]:
            ctk.CTkRadioButton(q_row, text=label,
                               variable=self.yt_quality, value=val,
                               font=("Inter", 9)).pack(side="left", padx=2)

        # ── COOKIES PANEL ──────────────────────────────────────
        cookie_bg = ctk.CTkFrame(yt_inner, fg_color="#0d0d00", corner_radius=6)
        cookie_bg.pack(fill="x", pady=(6, 2))

        ck_header = ctk.CTkFrame(cookie_bg, fg_color="transparent")
        ck_header.pack(fill="x", padx=8, pady=(6, 2))
        ctk.CTkLabel(ck_header, text="🍪 Anti Rate-Limit (Cookies):",
                     font=("Inter", 9, "bold"), text_color="#f59e0b").pack(side="left")
        ctk.CTkButton(ck_header, text="❓ Cara Pakai",
                      width=80, height=20, font=("Inter", 8),
                      fg_color="#292900", hover_color="#3a3a00",
                      command=self._show_cookie_guide).pack(side="right")

        ck_src_row = ctk.CTkFrame(cookie_bg, fg_color="transparent")
        ck_src_row.pack(fill="x", padx=8, pady=(2, 4))
        for val, label in [
            ("none", "❌ Off"), ("chrome", "Chrome"),
            ("firefox", "Firefox"), ("edge", "Edge"),
            ("brave", "Brave"), ("file", "📄 File"),
        ]:
            ctk.CTkRadioButton(ck_src_row, text=label,
                               variable=self.yt_cookie_src, value=val,
                               font=("Inter", 9),
                               command=self._toggle_cookie_file
                               ).pack(side="left", padx=2)

        # Cookie file picker (hidden by default)
        self.ck_file_frame = ctk.CTkFrame(cookie_bg, fg_color="transparent")
        ck_file_row = ctk.CTkFrame(self.ck_file_frame, fg_color="transparent")
        ck_file_row.pack(fill="x", padx=8, pady=(0, 4))
        ctk.CTkEntry(ck_file_row, textvariable=self.yt_cookie_file,
                     placeholder_text="Pilih file cookies.txt...",
                     font=("Inter", 9), height=26).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(ck_file_row, text="📂", width=28, height=26,
                      fg_color="#292900",
                      command=self._browse_cookie_file).pack(side="right", padx=(4, 0))
        self.ck_file_frame.pack_forget()

        # Export button
        ck_exp_row = ctk.CTkFrame(cookie_bg, fg_color="transparent")
        ck_exp_row.pack(fill="x", padx=8, pady=(0, 6))
        ctk.CTkButton(ck_exp_row, text="💾 Export Cookies ke File",
                      height=22, font=("Inter", 9),
                      fg_color="#1a1400", hover_color="#292200",
                      text_color="#f59e0b",
                      command=self._export_cookies).pack(side="left")
        self.ck_export_status = ctk.CTkLabel(ck_exp_row, text="",
                                              font=("Inter", 8), text_color="#6b7280")
        self.ck_export_status.pack(side="left", padx=6)

        # Progress bar
        self.yt_progress_bar = ctk.CTkProgressBar(yt_inner,
                                                    fg_color="#1a0a0a",
                                                    progress_color="#dc2626", height=6)
        self.yt_progress_bar.pack(fill="x", pady=(6, 2))
        self.yt_progress_bar.set(0)

        self.use_auto_sync = tk.BooleanVar(value=False)  # disabled

        self.yt_status = ctk.CTkLabel(yt_inner, text="Klik 🔍 untuk cek video",
                                       font=("Inter", 9), text_color="#6b7280")
        self.yt_status.pack(anchor="w", pady=(2, 0))
        self.yt_frame.pack_forget()

        # ── Option B: Auto Whisper ──
        opt_a = ctk.CTkFrame(mode_bg, fg_color="#0a0a1a", corner_radius=6)
        opt_a.pack(fill="x", padx=8, pady=2)
        ctk.CTkRadioButton(opt_a,
                           text="🎤  Auto Transkripsi (Whisper AI)",
                           variable=self.transcription_mode,
                           value="whisper",
                           font=("Inter", 11), text_color="#a78bfa",
                           command=self._toggle_mode).pack(anchor="w", padx=10, pady=6)

        # ── Option C: Pakai SRT existing ──
        opt_b = ctk.CTkFrame(mode_bg, fg_color="#0a0a1a", corner_radius=6)
        opt_b.pack(fill="x", padx=8, pady=(2, 4))
        ctk.CTkRadioButton(opt_b,
                           text="📄  Pakai SRT yang sudah ada",
                           variable=self.transcription_mode,
                           value="srt",
                           font=("Inter", 11), text_color="#6ee7b7",
                           command=self._toggle_mode).pack(anchor="w", padx=10, pady=6)

        # SRT file picker
        self.srt_frame = ctk.CTkFrame(mode_bg, fg_color="#0a1a10", corner_radius=6)
        srt_inner = ctk.CTkFrame(self.srt_frame, fg_color="transparent")
        srt_inner.pack(fill="x", padx=8, pady=6)
        ctk.CTkLabel(srt_inner, text="📄 File SRT:", font=("Inter", 10),
                     text_color="#6ee7b7").pack(anchor="w", pady=(0, 4))
        srt_row = ctk.CTkFrame(srt_inner, fg_color="transparent")
        srt_row.pack(fill="x")
        ctk.CTkEntry(srt_row, textvariable=self.srt_path,
                     placeholder_text="Pilih file .srt...",
                     font=("Inter", 11), height=32,
                     border_color="#059669").pack(side="left", fill="x", expand=True)
        ctk.CTkButton(srt_row, text="📂", width=36, height=32,
                      fg_color="#064e3b", hover_color="#065f46",
                      command=self._browse_srt).pack(side="right", padx=(4, 0))
        self.srt_frame.pack_forget()

        # Spacer
        ctk.CTkLabel(mode_bg, text="", height=4, fg_color="transparent").pack()

        # ════════════════════════════════════════
        # 3. WHISPER SETTINGS (hanya saat mode Whisper)
        # ════════════════════════════════════════
        self.whisper_frame = ctk.CTkFrame(parent, fg_color="transparent")
        self.whisper_frame.pack(fill="x")

        ctk.CTkLabel(self.whisper_frame, text="Model Whisper:", font=("Inter", 11),
                     text_color="#94a3b8").pack(anchor="w", **pad)

        model_row1 = ctk.CTkFrame(self.whisper_frame, fg_color="transparent")
        model_row1.pack(fill="x", **pad)
        for m in ["tiny", "base", "small"]:
            ctk.CTkRadioButton(model_row1, text=m, variable=self.model_var, value=m,
                               font=("Inter", 10), text_color="#94a3b8").pack(side="left", padx=4)

        model_row2 = ctk.CTkFrame(self.whisper_frame, fg_color="transparent")
        model_row2.pack(fill="x", **pad)
        ctk.CTkRadioButton(model_row2, text="medium ⭐", variable=self.model_var, value="medium",
                           font=("Inter", 10, "bold"), text_color="#fbbf24").pack(side="left", padx=4)
        ctk.CTkRadioButton(model_row2, text="large", variable=self.model_var, value="large",
                           font=("Inter", 10), text_color="#94a3b8").pack(side="left", padx=4)

        ctk.CTkLabel(self.whisper_frame, text="⭐ medium = best untuk Indo",
                     font=("Inter", 9), text_color="#6b7280").pack(anchor="w", padx=16)

        ctk.CTkLabel(self.whisper_frame, text="Bahasa / Content Language:",
                     font=("Inter", 11), text_color="#94a3b8").pack(anchor="w", **pad)
        lang_row = ctk.CTkFrame(self.whisper_frame, fg_color="transparent")
        lang_row.pack(fill="x", **pad)
        ctk.CTkOptionMenu(lang_row, variable=self.lang_var,
                          values=["id", "en", "auto"],
                          font=("Inter", 11), height=32,
                          command=self._on_language_change).pack(side="left", fill="x", expand=True)
        self.lang_badge = ctk.CTkLabel(lang_row,
                          text="🇮🇩 Indo", font=("Inter", 9, "bold"),
                          text_color="#22d3ee", width=60)
        self.lang_badge.pack(side="right", padx=4)

        # ════════════════════════════════════════
        # 4. CLIP SETTINGS
        # ════════════════════════════════════════
        self._section_title(parent, "✂️ CLIP SETTINGS")

        ctk.CTkLabel(parent, text="Jumlah Clip (max):", font=("Inter", 11),
                     text_color="#94a3b8").pack(anchor="w", **pad)
        ctk.CTkSlider(parent, from_=1, to=10, number_of_steps=9,
                      variable=self.clips_var,
                      command=lambda v: self._update_clips_label(v)).pack(fill="x", **pad)
        self.clips_label = ctk.CTkLabel(parent, text=f"{self.clips_var.get()} clips",
                                        font=("Inter", 11, "bold"), text_color="#22d3ee")
        self.clips_label.pack(**pad)

        # ── Min – Max Durasi ─────────────────────────────────────────
        ctk.CTkLabel(parent, text="Min – Max Durasi (detik):",
                     font=("Inter", 11), text_color="#94a3b8").pack(anchor="w", **pad)

        # Slider MIN
        self.slider_min = ctk.CTkSlider(
            parent, from_=5, to=300, number_of_steps=295,
            variable=self.min_dur_var,
            command=self._on_dur_slider)
        self.slider_min.pack(fill="x", **pad)

        # Slider MAX
        self.slider_max = ctk.CTkSlider(
            parent, from_=10, to=600, number_of_steps=590,
            variable=self.max_dur_var,
            command=self._on_dur_slider)
        self.slider_max.pack(fill="x", **pad)

        self.dur_range_label = ctk.CTkLabel(
            parent,
            text=f"{self.min_dur_var.get()}s – {self.max_dur_var.get()}s",
            font=("Inter", 11, "bold"), text_color="#22d3ee")
        self.dur_range_label.pack(**pad)

        # ── Skip Opening / Intro ─────────────────────────────────────
        skip_row = ctk.CTkFrame(parent, fg_color="transparent")
        skip_row.pack(fill="x", **pad)
        ctk.CTkLabel(skip_row, text="⏭ Skip Opening:",
                     font=("Inter", 11), text_color="#94a3b8").pack(side="left")
        self.skip_intro_label = ctk.CTkLabel(
            skip_row,
            text=f"{self.skip_intro_var.get()}s",
            font=("Inter", 11, "bold"), text_color="#fb923c")
        self.skip_intro_label.pack(side="right")

        self.slider_skip = ctk.CTkSlider(
            parent, from_=0, to=300, number_of_steps=60,
            variable=self.skip_intro_var,
            button_color="#fb923c", button_hover_color="#f97316",
            progress_color="#7c3aed",
            command=self._on_skip_slider)
        self.slider_skip.pack(fill="x", **pad)

        ctk.CTkLabel(parent,
                     text="Kliping tidak akan dimulai dari bagian ini (0 = nonaktif)",
                     font=("Inter", 9), text_color="#6b7280").pack(anchor="w", **pad)

        # ── Platform Target ─────────────────────────────────────────
        ctk.CTkLabel(parent, text="Target Platform:",
                     font=("Inter", 11), text_color="#94a3b8").pack(anchor="w", **pad)
        plat_frame = ctk.CTkFrame(parent, fg_color="transparent")
        plat_frame.pack(fill="x", **pad)

        self.btn_tiktok = ctk.CTkButton(
            plat_frame, text="🎵  TikTok",
            font=("Inter", 12, "bold"), height=40,
            fg_color="#ff2d55", hover_color="#cc1a3a",
            command=lambda: self._set_platform("tiktok"))
        self.btn_tiktok.pack(side="left", fill="x", expand=True, padx=(0,4))

        self.btn_ytshort = ctk.CTkButton(
            plat_frame, text="▶  YT Short",
            font=("Inter", 12, "bold"), height=40,
            fg_color="#1e293b", hover_color="#334155",
            command=lambda: self._set_platform("ytshort"))
        self.btn_ytshort.pack(side="left", fill="x", expand=True, padx=(4,0))

        # Info durasi otomatis
        self.plat_info = ctk.CTkLabel(parent,
            text="",
            font=("Inter", 10), text_color="#94a3b8")
        self.plat_info.pack(**pad)

        # dur_label fallback (dur_range_label dibuat oleh slider section)
        self.dur_label = self.plat_info

        # Apply platform awal
        self.after(100, lambda: self._set_platform(self.platform_var.get()))

        # Mode
        ctk.CTkLabel(parent, text="Mode:", font=("Inter", 11),
                     text_color="#94a3b8").pack(anchor="w", **pad)
        mode_row = ctk.CTkFrame(parent, fg_color="transparent")
        mode_row.pack(fill="x", **pad)
        ctk.CTkRadioButton(mode_row, text="Normal", variable=self.mode_var, value="normal",
                           font=("Inter", 11)).pack(side="left", padx=(0, 12))
        ctk.CTkRadioButton(mode_row, text="🔪 Ruthless", variable=self.mode_var, value="ruthless",
                           font=("Inter", 11), text_color="#f87171").pack(side="left")

        # ════════════════════════════════════════
        # 5. FITUR TAMBAHAN
        # ════════════════════════════════════════
        self._section_title(parent, "⚙️ FITUR TAMBAHAN")

        features = [
            (self.use_audio_analysis, "🎵 Audio Energy Analysis", "#059669"),
            (self.use_thumbnail,      "🖼️  Auto Thumbnail",        "#0891b2"),
            # Auto Reframe dihapus - tidak akurat
            (self.use_burn_subtitles, "💬 Burn Subtitle ke Video", "#d97706"),
        ]
        for var, label, color in features:
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=2)
            ctk.CTkCheckBox(row, text=label, variable=var,
                            font=("Inter", 11), text_color="#94a3b8",
                            checkmark_color=color, fg_color=color).pack(side="left")

        # Subtitle style
        self.sub_style_var   = tk.StringVar(value="tiktok_bold")
        self.sub_style_frame = ctk.CTkFrame(parent, fg_color="#1a0e00", corner_radius=8)
        self.sub_style_frame.pack(fill="x", padx=16, pady=(0, 4))
        # Slider posisi & ukuran font subtitle
        sub_ctrl = ctk.CTkFrame(self.sub_style_frame, fg_color="transparent")
        sub_ctrl.pack(fill="x", padx=10, pady=(6, 2))

        # Row 1: Font size — input manual
        row_fs = ctk.CTkFrame(sub_ctrl, fg_color="transparent")
        row_fs.pack(fill="x", pady=(0, 2))
        ctk.CTkLabel(row_fs, text="Ukuran Font:", font=("Inter", 10),
                     text_color="#d97706", width=90).pack(side="left")
        self.sub_fontsize_var = tk.IntVar(value=44)
        def _on_fs_change(*_):
            try: self.sub_fontsize_var.set(max(10, min(120, int(self._fs_entry.get()))))
            except: pass
        self._fs_entry = ctk.CTkEntry(row_fs, width=60, height=28,
                                       font=("Inter", 11, "bold"),
                                       fg_color="#1e1e2e", border_color="#d97706",
                                       text_color="#fbbf24", justify="center")
        self._fs_entry.insert(0, "44")
        self._fs_entry.pack(side="right", padx=4)
        self._fs_entry.bind("<Return>", _on_fs_change)
        self._fs_entry.bind("<FocusOut>", _on_fs_change)
        ctk.CTkLabel(row_fs, text="px", font=("Inter", 10),
                     text_color="#d97706").pack(side="right")
        # Sync entry → IntVar
        def _fs_trace(*_):
            try: self._fs_entry.delete(0, "end"); self._fs_entry.insert(0, str(self.sub_fontsize_var.get()))
            except: pass

        # Row 2: Posisi — input manual
        row_mv = ctk.CTkFrame(sub_ctrl, fg_color="transparent")
        row_mv.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(row_mv, text="Posisi (atas↑):", font=("Inter", 10),
                     text_color="#d97706", width=90).pack(side="left")
        self.sub_margin_var = tk.IntVar(value=140)
        def _on_mv_change(*_):
            try: self.sub_margin_var.set(max(0, min(600, int(self._mv_entry.get()))))
            except: pass
        self._mv_entry = ctk.CTkEntry(row_mv, width=60, height=28,
                                       font=("Inter", 11, "bold"),
                                       fg_color="#1e1e2e", border_color="#d97706",
                                       text_color="#fbbf24", justify="center")
        self._mv_entry.insert(0, "140")
        self._mv_entry.pack(side="right", padx=4)
        self._mv_entry.bind("<Return>", _on_mv_change)
        self._mv_entry.bind("<FocusOut>", _on_mv_change)
        ctk.CTkLabel(row_mv, text="px", font=("Inter", 10),
                     text_color="#d97706").pack(side="right")

        ctk.CTkLabel(self.sub_style_frame, text="  Style Subtitle:",
                     font=("Inter", 10), text_color="#d97706").pack(anchor="w", padx=10, pady=(2, 2))
        styles = [
            ("tiktok_bold",    "⚡ Bold Putih",     "#ffffff"),
            ("tiktok_yellow",  "🌟 Bold Kuning",    "#fbbf24"),
            ("tiktok_pop",     "🎯 Kotak Hitam",    "#94a3b8"),
            ("minimal",        "✨ Minimal",         "#64748b"),
            ("neon_green",     "💚 Neon Hijau",     "#4ade80"),
            ("fire_orange",    "🔥 Fire Orange",    "#fb923c"),
            ("cinema",         "🎬 Cinema Putih",   "#e2e8f0"),
            ("gradient_blue",  "💙 Biru Terang",    "#60a5fa"),
        ]
        sg = ctk.CTkFrame(self.sub_style_frame, fg_color="transparent")
        sg.pack(fill="x", padx=10, pady=(0, 8))
        for i, (val, label, color) in enumerate(styles):
            ctk.CTkRadioButton(sg, text=label, variable=self.sub_style_var, value=val,
                               font=("Inter", 10), text_color=color,
                               fg_color=color).grid(row=i//2, column=i%2, sticky="w", padx=4, pady=2)

        # Highlight mode
        hl_frame = ctk.CTkFrame(self.sub_style_frame, fg_color="transparent")
        hl_frame.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkLabel(hl_frame, text="  Highlight Kata:", font=("Inter", 10),
                     text_color="#d97706").pack(anchor="w")
        hl_row = ctk.CTkFrame(hl_frame, fg_color="transparent")
        hl_row.pack(fill="x")
        for val, label in [("none", "⬜ Tidak Ada"), ("auto", "🟡 Auto (kata penting)")]:
            ctk.CTkRadioButton(hl_row, text=label, variable=self.sub_highlight_var, value=val,
                               font=("Inter", 10), text_color="#d4b483").pack(anchor="w", padx=4, pady=2)
        ctk.CTkCheckBox(hl_frame, text="🎨 Warna berbeda per speaker",
                        variable=self.sub_speaker_color,
                        font=("Inter", 10), text_color="#d4b483",
                        checkmark_color="#d97706", fg_color="#d97706").pack(anchor="w", padx=4, pady=(4,0))

        # ── Karaoke Mode ─────────────────────────────────────────
        kar_frame = ctk.CTkFrame(self.sub_style_frame, fg_color="#0a1a0a", corner_radius=8)
        kar_frame.pack(fill="x", padx=10, pady=(0, 8))

        kar_title_row = ctk.CTkFrame(kar_frame, fg_color="transparent")
        kar_title_row.pack(fill="x", padx=10, pady=(8, 4))
        ctk.CTkCheckBox(kar_title_row, text="🎤 Karaoke Mode (kata berubah warna + emoji)",
                        variable=self.use_karaoke_mode,
                        font=("Inter", 11, "bold"), text_color="#22d3ee",
                        checkmark_color="#22d3ee", fg_color="#22d3ee",
                        command=lambda: [self._toggle_karaoke_controls(), self._update_karaoke_preview()]).pack(side="left")

        # Controls karaoke (show/hide)
        self.karaoke_controls = ctk.CTkFrame(kar_frame, fg_color="transparent")

        # Style pills
        ctk.CTkLabel(self.karaoke_controls, text="  Style Karaoke:",
                     font=("Inter", 10), text_color="#22d3ee").pack(anchor="w", padx=8, pady=(4,2))
        kar_style_row = ctk.CTkFrame(self.karaoke_controls, fg_color="transparent")
        kar_style_row.pack(fill="x", padx=8)
        for val, label in [("default","⭐ Default"), ("bold_pop","💥 Bold Pop"), ("minimal","✨ Minimal")]:
            ctk.CTkRadioButton(kar_style_row, text=label, variable=self.karaoke_style_var, value=val,
                               font=("Inter", 10), text_color="#94a3b8",
                               fg_color="#22d3ee",
                               command=self._update_karaoke_preview).pack(side="left", padx=6, pady=2)

        # Preview canvas
        self.kar_preview = ctk.CTkCanvas(self.karaoke_controls, width=280, height=56,
                                         bg="#0a0a0f", highlightthickness=0)
        self.kar_preview.pack(padx=8, pady=(4, 2))
        self._update_karaoke_preview()

        # Info: pakai slider yang sama dengan Burn Subtitle
        ctk.CTkLabel(self.karaoke_controls,
                     text="  ↑ Ukuran Font & Posisi mengikuti slider Burn Subtitle di atas",
                     font=("Inter", 9, "italic"), text_color="#22d3ee",
                     justify="left").pack(anchor="w", padx=10, pady=(4, 2))

        ctk.CTkLabel(kar_frame,
                     text="  1796 trigger · 46 emoji · agama, motivasi, politik, kesehatan, teknologi, perang",
                     font=("Inter", 8), text_color="#4a9a4a",
                     justify="left").pack(anchor="w", padx=10, pady=(0, 6))

        ctk.CTkLabel(parent,
                     text="* Audio: pip install librosa\n"
                          "* Reframe: pip install mediapipe opencv-python\n"
                          "* Thumb: pip install Pillow",
                     font=("Inter", 8), text_color="#374151",
                     justify="left").pack(anchor="w", padx=16, pady=(0, 4))

        # ════════════════════════════════════════
        # Divider
        ctk.CTkFrame(parent, fg_color="#1e293b", height=1).pack(fill="x", padx=12, pady=4)

        # 6. AI MODE (paling bawah, opsional)
        # ════════════════════════════════════════
        self._section_title(parent, "🤖 AI MODE (OPSIONAL)")

        ai_toggle_row = ctk.CTkFrame(parent, fg_color="#0d0d2e", corner_radius=8)
        ai_toggle_row.pack(fill="x", padx=16, pady=6)
        ctk.CTkSwitch(ai_toggle_row,
                      text="Aktifkan AI Mode",
                      variable=self.ai_mode_var,
                      font=("Inter", 12, "bold"),
                      text_color="#c4b5fd",
                      progress_color="#7c3aed",
                      command=self._toggle_ai_panel).pack(padx=12, pady=10)

        self.ai_panel = ctk.CTkFrame(parent, fg_color="#0a0a20", corner_radius=8)
        self.ai_panel.pack(fill="x", padx=16, pady=4)

        ctk.CTkLabel(self.ai_panel, text="Provider:", font=("Inter", 10),
                     text_color="#64748b").pack(anchor="w", padx=12, pady=(8, 2))
        prov_row = ctk.CTkFrame(self.ai_panel, fg_color="transparent")
        prov_row.pack(fill="x", padx=12)
        ctk.CTkRadioButton(prov_row, text="Anthropic (Claude)",
                           variable=self.api_provider_var, value="anthropic",
                           font=("Inter", 10), text_color="#a78bfa").pack(side="left")
        ctk.CTkRadioButton(prov_row, text="OpenAI (GPT)",
                           variable=self.api_provider_var, value="openai",
                           font=("Inter", 10), text_color="#6ee7b7").pack(side="left", padx=(12, 0))

        ctk.CTkLabel(self.ai_panel, text="API Key:", font=("Inter", 10),
                     text_color="#64748b").pack(anchor="w", padx=12, pady=(8, 2))
        key_row = ctk.CTkFrame(self.ai_panel, fg_color="transparent")
        key_row.pack(fill="x", padx=12, pady=(0, 4))
        self.api_key_entry = ctk.CTkEntry(key_row,
                                          textvariable=self.api_key_var,
                                          placeholder_text="sk-... atau claude-...",
                                          show="•", font=("Inter", 10), height=30)
        self.api_key_entry.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(key_row, text="👁", width=30, height=30,
                      fg_color="#1e1e3a",
                      command=self._toggle_key_visibility).pack(side="right", padx=(4, 0))

        self.test_btn = ctk.CTkButton(self.ai_panel, text="🔌 Test Koneksi",
                                      height=28, font=("Inter", 10),
                                      fg_color="#1e3a5f", hover_color="#2d5986",
                                      command=self._test_api)
        self.test_btn.pack(fill="x", padx=12, pady=(0, 6))

        self.api_status = ctk.CTkLabel(self.ai_panel, text="",
                                       font=("Inter", 9), text_color="#64748b")
        self.api_status.pack(padx=12, pady=(0, 4))

        ctk.CTkLabel(self.ai_panel, text="Fitur AI:", font=("Inter", 10),
                     text_color="#64748b").pack(anchor="w", padx=12, pady=(4, 2))
        ai_features = [
            (self.use_ai_hook,     "🪝 Hook Rewriter",            "#c4b5fd"),
            (self.use_ai_scoring,  "📊 AI Scoring Boost",         "#6ee7b7"),
            (self.use_ai_metadata, "🏷️  Title & Hashtag Generator","#fbbf24"),
        ]
        for var, label, color in ai_features:
            ctk.CTkCheckBox(self.ai_panel, text=label, variable=var,
                            font=("Inter", 10), text_color="#94a3b8",
                            fg_color=color, checkmark_color="#0a0a20").pack(
                                anchor="w", padx=16, pady=2)

        # ── GROQ AI SCORING (GRATIS) ──────────────────────────
        groq_frame = ctk.CTkFrame(self.ai_panel, fg_color="#0d1a00", corner_radius=6)
        groq_frame.pack(fill="x", padx=12, pady=(8, 4))
        groq_header = ctk.CTkFrame(groq_frame, fg_color="transparent")
        groq_header.pack(fill="x", padx=8, pady=(6, 2))
        ctk.CTkLabel(groq_header, text="🚀 Groq AI Scoring — GRATIS & CEPAT",
                     font=("Inter", 10, "bold"), text_color="#84cc16").pack(side="left")
        ctk.CTkButton(groq_header, text="Daftar Key", width=80, height=20,
                      font=("Inter", 8), fg_color="#1a2d00", hover_color="#253f00",
                      command=lambda: __import__("webbrowser").open("https://console.groq.com/keys")
                      ).pack(side="right")
        ctk.CTkLabel(groq_frame,
                     text="Llama 3.1 — analisis konteks, jauh lebih akurat dari keyword",
                     font=("Inter", 8), text_color="#6b7280").pack(anchor="w", padx=8)
        groq_key_row = ctk.CTkFrame(groq_frame, fg_color="transparent")
        groq_key_row.pack(fill="x", padx=8, pady=(4, 2))
        self.groq_key_entry = ctk.CTkEntry(groq_key_row, textvariable=self.groq_key_var,
                                            placeholder_text="gsk_...", show="•",
                                            font=("Inter", 10), height=28, border_color="#1e3a00")
        self.groq_key_entry.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(groq_key_row, text="👁", width=28, height=28, fg_color="#1a2d00",
                      command=lambda: self.groq_key_entry.configure(
                          show="" if self.groq_key_entry.cget("show") == "•" else "•")
                      ).pack(side="left", padx=(4, 0))
        ctk.CTkButton(groq_key_row, text="✅ Test", width=55, height=28,
                      font=("Inter", 9), fg_color="#1a2d00", hover_color="#253f00",
                      command=self._test_groq).pack(side="right", padx=(4, 0))
        # Semua checkbox vertikal — tidak ada yang terpotong
        groq_checks = ctk.CTkFrame(groq_frame, fg_color="transparent")
        groq_checks.pack(fill="x", padx=8, pady=(2, 4))
        ctk.CTkCheckBox(groq_checks, text="✅ Aktifkan Groq AI Scoring",
                        variable=self.use_groq_scoring, font=("Inter", 10),
                        text_color="#a3e635", fg_color="#4d7c0f",
                        checkmark_color="#0a1400").pack(anchor="w", pady=(0, 3))
        ctk.CTkCheckBox(groq_checks, text="🎙️ Groq Whisper (transkripsi 10x lebih cepat)",
                        variable=self.use_groq_whisper, font=("Inter", 10),
                        text_color="#67e8f9", fg_color="#0e7490",
                        checkmark_color="#0a1400").pack(anchor="w", pady=(0, 3))
        # Row: checkbox + pilih provider
        moment_row = ctk.CTkFrame(groq_checks, fg_color="transparent")
        moment_row.pack(fill="x", pady=(0, 3))

        ctk.CTkCheckBox(moment_row, text="🎯 Moment Detection",
                        variable=self.use_groq_moments, font=("Inter", 10),
                        text_color="#f9a8d4", fg_color="#9d174d",
                        checkmark_color="#0a0014",
                        command=self._toggle_moment_provider).pack(side="left")

        # Provider pills
        self.mprov_frame = ctk.CTkFrame(moment_row, fg_color="transparent")
        self.mprov_frame.pack(side="left", padx=(8, 0))
        for val, label, color in [
            ("groq",   "Groq",   "#9d174d"),
            ("openai", "OpenAI", "#1d4ed8"),
            ("claude", "Claude", "#5b21b6"),
        ]:
            ctk.CTkRadioButton(
                self.mprov_frame, text=label,
                variable=self.moment_provider, value=val,
                font=("Inter", 9), text_color="#e2e8f0",
                fg_color=color,
                command=self._toggle_moment_provider
            ).pack(side="left", padx=4)

        # Key input area (muncul kalau bukan Groq)
        self.moment_key_frame = ctk.CTkFrame(groq_checks, fg_color="#0d1117", corner_radius=6)
        self.moment_key_frame.pack(fill="x", pady=(2, 4))

        # OpenAI key row
        self.moment_oai_row = ctk.CTkFrame(self.moment_key_frame, fg_color="transparent")
        ctk.CTkLabel(self.moment_oai_row, text="🔵 OpenAI Key (untuk Moment):",
                     font=("Inter", 9), text_color="#93c5fd").pack(anchor="w", padx=6, pady=(4,0))
        ctk.CTkEntry(self.moment_oai_row, textvariable=self.moment_openai_key,
                     placeholder_text="sk-...", show="•", height=26,
                     font=("Inter", 10)).pack(fill="x", padx=6, pady=(0,4))

        # Claude key row
        self.moment_cld_row = ctk.CTkFrame(self.moment_key_frame, fg_color="transparent")
        ctk.CTkLabel(self.moment_cld_row, text="🟣 Claude Key (untuk Moment):",
                     font=("Inter", 9), text_color="#c4b5fd").pack(anchor="w", padx=6, pady=(4,0))
        ctk.CTkEntry(self.moment_cld_row, textvariable=self.moment_claude_key,
                     placeholder_text="sk-ant-...", show="•", height=26,
                     font=("Inter", 10)).pack(fill="x", padx=6, pady=(0,4))

        # Sembunyikan key frame awal
        self._toggle_moment_provider()
        self.groq_status = ctk.CTkLabel(groq_frame, text="",
                                         font=("Inter", 8), text_color="#6b7280")
        self.groq_status.pack(anchor="w", padx=8, pady=(0, 4))

        # ── AI Full Context Highlight Finder ────────────────────────
        ai_hl_frame = ctk.CTkFrame(self.ai_panel, fg_color="#0a001a", corner_radius=6)
        ai_hl_frame.pack(fill="x", padx=12, pady=(4, 8))

        ai_hl_hdr = ctk.CTkFrame(ai_hl_frame, fg_color="transparent")
        ai_hl_hdr.pack(fill="x", padx=8, pady=(6,2))
        ctk.CTkLabel(ai_hl_hdr, text="🧠 AI Full Context — Pilih Momen Terbaik",
                     font=("Inter", 11, "bold"), text_color="#a78bfa").pack(side="left")

        ctk.CTkLabel(ai_hl_frame,
                     text="AI baca seluruh transcript → pilih momen paling viral sendiri",
                     font=("Inter", 9), text_color="#6b7280").pack(anchor="w", padx=8, pady=(0,4))

        # Toggle
        ctk.CTkCheckBox(ai_hl_frame, text="✨ Aktifkan AI Full Context",
                        variable=self.use_ai_highlight, font=("Inter", 10),
                        text_color="#c4b5fd", fg_color="#7c3aed",
                        checkmark_color="#0a0014",
                        command=self._toggle_ai_highlight
                        ).pack(anchor="w", padx=8, pady=(0,4))

        # Provider selector — vertikal agar tidak terpotong
        ctk.CTkLabel(ai_hl_frame, text="Provider AI:",
                     font=("Inter", 10), text_color="#94a3b8").pack(anchor="w", padx=8, pady=(0,2))
        self.ai_hl_provider_frame = ctk.CTkFrame(ai_hl_frame, fg_color="transparent")
        self.ai_hl_provider_frame.pack(fill="x", padx=12, pady=(0,4))
        for val, label, color in [
            ("groq",    "🟢 Groq (Gratis — pakai Groq Key di atas)",  "#4ade80"),
            ("openai",  "🔵 OpenAI (GPT-4)",                           "#60a5fa"),
            ("claude",  "🟣 Claude (Anthropic)",                        "#a78bfa"),
        ]:
            ctk.CTkRadioButton(self.ai_hl_provider_frame, text=label,
                               variable=self.ai_hl_provider, value=val,
                               font=("Inter", 10), text_color=color, fg_color=color,
                               command=self._toggle_ai_highlight
                               ).pack(anchor="w", pady=2)

        # OpenAI key row
        self.ai_openai_row = ctk.CTkFrame(ai_hl_frame, fg_color="#0d1117", corner_radius=6)
        self.ai_openai_row.pack(fill="x", padx=8, pady=(0,4))
        ctk.CTkLabel(self.ai_openai_row, text="🔵 OpenAI Key",
                     font=("Inter", 9, "bold"), text_color="#60a5fa").pack(anchor="w", padx=8, pady=(4,1))
        ctk.CTkEntry(self.ai_openai_row, textvariable=self.openai_key_var,
                     show="•", height=28, font=("Inter", 9),
                     placeholder_text="sk-..."
                     ).pack(fill="x", padx=8, pady=(0,6))

        # Claude key row
        self.ai_claude_row = ctk.CTkFrame(ai_hl_frame, fg_color="#0d1117", corner_radius=6)
        self.ai_claude_row.pack(fill="x", padx=8, pady=(0,6))
        ctk.CTkLabel(self.ai_claude_row, text="🟣 Claude Key (Anthropic)",
                     font=("Inter", 9, "bold"), text_color="#a78bfa").pack(anchor="w", padx=8, pady=(4,1))
        ctk.CTkEntry(self.ai_claude_row, textvariable=self.claude_key_var,
                     show="•", height=28, font=("Inter", 9),
                     placeholder_text="sk-ant-..."
                     ).pack(fill="x", padx=8, pady=(0,6))

        # Init visibility
        self.after(150, self._toggle_ai_highlight)

        if not self.ai_mode_var.get():
            self.ai_panel.pack_forget()

        # ════════════════════════════════════════
        # 7. RUN / STOP BUTTONS (selalu di bawah)
        # ════════════════════════════════════════
        ctk.CTkLabel(parent, text="").pack(pady=4)
        self.run_btn = ctk.CTkButton(
            parent, text="▶  PROSES SEKARANG",
            font=("Inter", 14, "bold"), height=44,
            fg_color=["#7c3aed", "#6d28d9"],
            hover_color="#5b21b6",
            command=self._start_pipeline
        )
        self.run_btn.pack(fill="x", padx=16, pady=8)

        self.stop_btn = ctk.CTkButton(
            parent, text="⏹  STOP",
            font=("Inter", 13), height=36,
            fg_color="#7f1d1d", hover_color="#991b1b",
            command=self._stop_pipeline, state="disabled"
        )
        self.stop_btn.pack(fill="x", padx=16, pady=(0, 16))

    def _build_right(self, parent):
        # Tab view
        self.tabs = ctk.CTkTabview(parent, fg_color=COLORS["surface2"],
                                   segmented_button_fg_color=COLORS["surface"],
                                   segmented_button_selected_color="#7c3aed",
                                   segmented_button_selected_hover_color="#6d28d9")
        self.tabs.pack(fill="both", expand=True, padx=8, pady=8)

        log_tab    = self.tabs.add("📋  Log")
        review_tab = self.tabs.add("🔍  Review Kandidat")
        result_tab = self.tabs.add("🎬  Hasil Clips")

        # ── LOG TAB ──────────────────────────────────────────────
        log_outer = ctk.CTkFrame(log_tab, fg_color="transparent")
        log_outer.pack(fill="both", expand=True)

        # Step tracker bar (top) — lebih tinggi biar semua keliatan
        self.step_bar = ctk.CTkFrame(log_outer, fg_color="#0a0a1a", corner_radius=10)
        self.step_bar.pack(fill="x", padx=6, pady=(6, 4))
        self._build_step_bar(self.step_bar)

        # Scrollable log area
        self.log_scroll = ctk.CTkScrollableFrame(log_outer, fg_color="#080812",
                                                   corner_radius=10)
        self.log_scroll.pack(fill="both", expand=True, padx=6, pady=2)

        # Progress footer
        prog_frame = ctk.CTkFrame(log_outer, fg_color="#0d0d1f", height=48, corner_radius=10)
        prog_frame.pack(fill="x", padx=6, pady=(2, 6))
        prog_frame.pack_propagate(False)

        prog_inner = ctk.CTkFrame(prog_frame, fg_color="transparent")
        prog_inner.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.progress_bar = ctk.CTkProgressBar(prog_inner, height=10,
                                                progress_color="#7c3aed",
                                                fg_color="#1e1e3a",
                                                corner_radius=5)
        self.progress_bar.pack(fill="x", padx=12, pady=(8, 2))
        self.progress_bar.set(0)

        self.progress_label = ctk.CTkLabel(prog_inner, text="Siap memproses...",
                                           font=("Inter", 10), text_color="#64748b")
        self.progress_label.pack()

        # ── RESULTS TAB ──────────────────────────────────────────
        self.results_scroll = ctk.CTkScrollableFrame(result_tab, fg_color="transparent")
        self.results_scroll.pack(fill="both", expand=True, padx=6, pady=6)

        self.no_result_label = ctk.CTkLabel(
            self.results_scroll,
            text="Belum ada hasil.\nJalankan pipeline dulu! 👆",
            font=("Inter", 14), text_color="#2d2d4e"
        )
        self.no_result_label.pack(pady=80)

        # ── REVIEW TAB ────────────────────────────────────────────
        review_outer = ctk.CTkFrame(review_tab, fg_color="transparent")
        review_outer.pack(fill="both", expand=True)

        # Toolbar
        review_toolbar = ctk.CTkFrame(review_outer, fg_color="#0f0f1a", height=48, corner_radius=8)
        review_toolbar.pack(fill="x", padx=6, pady=(6, 2))
        review_toolbar.pack_propagate(False)

        self.review_count_label = ctk.CTkLabel(
            review_toolbar, text="Belum ada kandidat — jalankan pipeline dulu",
            font=("Inter", 11), text_color="#64748b"
        )
        self.review_count_label.pack(side="left", padx=12)

        # Tombol Select All / Deselect All + filter
        btn_row = ctk.CTkFrame(review_toolbar, fg_color="transparent")
        btn_row.pack(side="right", padx=8)

        # Quick select: Top N
        ctk.CTkButton(btn_row, text="⭐ Top 5", width=72, height=30,
                      font=("Inter", 10), fg_color="#1a1a3a", hover_color="#2d1a4a",
                      text_color="#a78bfa",
                      command=lambda: self._review_select_top(5)).pack(side="left", padx=2)
        ctk.CTkButton(btn_row, text="✅ Semua", width=72, height=30,
                      font=("Inter", 10), fg_color="#1e3a2e", hover_color="#14532d",
                      text_color="#34d399",
                      command=lambda: self._review_select_all(True)).pack(side="left", padx=2)
        ctk.CTkButton(btn_row, text="⬜ Reset", width=72, height=30,
                      font=("Inter", 10), fg_color="#2e1a1a", hover_color="#450a0a",
                      text_color="#f87171",
                      command=lambda: self._review_select_all(False)).pack(side="left", padx=2)

        # Sort dropdown
        self.review_sort_var = tk.StringVar(value="score")
        ctk.CTkOptionMenu(btn_row, variable=self.review_sort_var,
                          values=["score", "timestamp", "durasi", "AI dulu"],
                          width=110, height=30, font=("Inter", 10),
                          command=self._review_sort).pack(side="left", padx=(8, 2))

        # Scrollable list kandidat
        self.review_scroll = ctk.CTkScrollableFrame(review_outer, fg_color="transparent")
        self.review_scroll.pack(fill="both", expand=True, padx=6, pady=2)

        # Export button + progress (bottom)
        review_footer = ctk.CTkFrame(review_outer, fg_color="#0d0d1f", corner_radius=8)
        review_footer.pack(fill="x", padx=6, pady=(2, 6))

        self.review_export_btn = ctk.CTkButton(
            review_footer,
            text="✂️  Export Clip Yang Dipilih (0)",
            font=("Inter", 13, "bold"), height=40,
            fg_color="#7c3aed", hover_color="#6d28d9",
            command=self._export_selected_candidates
        )
        self.review_export_btn.pack(fill="x", padx=12, pady=(8, 4))

        # Progress bar (tersembunyi saat idle)
        self.review_progress_bar = ctk.CTkProgressBar(
            review_footer, height=8, corner_radius=4,
            fg_color="#1e293b", progress_color="#7c3aed"
        )
        self.review_progress_bar.set(0)
        # Tidak di-pack dulu — akan muncul saat export mulai

        self.review_progress_label = ctk.CTkLabel(
            review_footer, text="",
            font=("Inter", 10), text_color="#94a3b8"
        )
        # Tidak di-pack dulu

        # Internal state
        self._review_candidates = []      # semua kandidat tersimpan
        self._review_vars       = []      # BooleanVar per kandidat
        self._pending_video_path = None   # untuk export nanti
        self._pending_srt_path   = None
        self._pending_output_dir = None

    def _build_step_bar(self, parent):
        """
        Step indicator cards — setiap step punya card sendiri
        Status: pending (abu) → active (kuning, spinning) → done (hijau ✅) → error (merah ❌)
        """
        self._step_widgets  = {}   # {step_num: {frame, icon, label, status_label}}
        self._spinner_chars = ["⠋","⠙","⠹","⠸","⠼","⠴","⠦","⠧","⠇","⠏"]
        self._spinner_idx   = 0
        self._active_step   = None
        self._spinner_job   = None

        steps = [
            (1, "🎤", "Transkripsi"),
            (2, "📄", "Parse SRT"),
            (3, "🔍", "Deteksi"),
            (4, "📊", "Scoring"),
            (5, "🎯", "Filter"),
            (6, "✂️",  "Export"),
        ]

        # Header
        ctk.CTkLabel(parent, text="PIPELINE PROGRESS",
                     font=("Inter", 8, "bold"), text_color="#2d2d5e").pack(
                         anchor="w", padx=12, pady=(8, 4))

        # Cards grid
        cards_frame = ctk.CTkFrame(parent, fg_color="transparent")
        cards_frame.pack(fill="x", padx=8, pady=(0, 8))

        for i, (num, emoji, name) in enumerate(steps):
            card = ctk.CTkFrame(cards_frame, fg_color="#111128",
                                corner_radius=8, border_width=1,
                                border_color="#1e1e40")
            card.grid(row=0, column=i, padx=3, pady=4, sticky="nsew")
            cards_frame.columnconfigure(i, weight=1)

            # Emoji
            icon_lbl = ctk.CTkLabel(card, text=emoji,
                                    font=("Segoe UI Emoji", 16),
                                    fg_color="transparent")
            icon_lbl.pack(pady=(8, 2))

            # Step name
            name_lbl = ctk.CTkLabel(card, text=name,
                                    font=("Inter", 9, "bold"),
                                    text_color="#2d2d5e")
            name_lbl.pack(pady=(0, 2))

            # Status text
            status_lbl = ctk.CTkLabel(card, text="waiting",
                                      font=("Inter", 8),
                                      text_color="#1e1e40")
            status_lbl.pack(pady=(0, 6))

            self._step_widgets[num] = {
                "card":   card,
                "icon":   icon_lbl,
                "name":   name_lbl,
                "status": status_lbl,
                "emoji":  emoji,
            }

    def _step_set_active(self, num: int):
        """Set step jadi ACTIVE (kuning + spinner)"""
        self._active_step = num
        w = self._step_widgets.get(num)
        if not w: return
        # Reset semua step sebelumnya ke done kalau belum
        for n in range(1, num):
            self._step_set_done(n)
        # Style active
        w["card"].configure(fg_color="#1a1400", border_color="#f59e0b")
        w["name"].configure(text_color="#fbbf24")
        w["status"].configure(text="running...", text_color="#f59e0b")
        # Start spinner di icon
        self._spin_step(num)

    def _spin_step(self, num: int):
        """Animasi spinner di step yang aktif"""
        if self._active_step != num:
            return
        w = self._step_widgets.get(num)
        if not w: return
        char = self._spinner_chars[self._spinner_idx % len(self._spinner_chars)]
        w["icon"].configure(text=char)
        self._spinner_idx += 1
        self._spinner_job = self.after(120, lambda: self._spin_step(num))

    def _step_set_done(self, num: int):
        """Set step jadi DONE (hijau ✅)"""
        w = self._step_widgets.get(num)
        if not w: return
        if self._active_step == num:
            self._active_step = None
        w["card"].configure(fg_color="#0a1a0a", border_color="#059669")
        w["icon"].configure(text="✅")
        w["name"].configure(text_color="#10b981")
        w["status"].configure(text="done", text_color="#059669")

    def _step_set_error(self, num: int):
        """Set step jadi ERROR (merah ❌)"""
        w = self._step_widgets.get(num)
        if not w: return
        self._active_step = None
        w["card"].configure(fg_color="#1a0000", border_color="#ef4444")
        w["icon"].configure(text="❌")
        w["name"].configure(text_color="#f87171")
        w["status"].configure(text="error", text_color="#ef4444")

    def _step_set_skip(self, num: int, reason: str = "skip"):
        """Set step jadi SKIPPED (abu-abu)"""
        w = self._step_widgets.get(num)
        if not w: return
        w["card"].configure(fg_color="#111128", border_color="#374151")
        w["icon"].configure(text="⏭️")
        w["name"].configure(text_color="#4b5563")
        w["status"].configure(text=reason, text_color="#374151")

    def _reset_step_bar(self):
        """Reset semua step ke waiting"""
        if self._spinner_job:
            self.after_cancel(self._spinner_job)
            self._spinner_job = None
        self._active_step = None
        for num, w in self._step_widgets.items():
            w["card"].configure(fg_color="#111128", border_color="#1e1e40")
            w["icon"].configure(text=w["emoji"])
            w["name"].configure(text_color="#2d2d5e")
            w["status"].configure(text="waiting", text_color="#1e1e40")

    def _section_title(self, parent, text: str):
        frame = ctk.CTkFrame(parent, fg_color="#0f172a", height=30, corner_radius=6)
        frame.pack(fill="x", padx=12, pady=(12, 4))
        frame.pack_propagate(False)
        # Accent line kiri
        accent = ctk.CTkFrame(frame, fg_color="#7c3aed", width=3, corner_radius=0)
        accent.pack(side="left", fill="y", padx=(4, 0))
        ctk.CTkLabel(frame, text=text, font=("Inter", 10, "bold"),
                     text_color="#a78bfa").pack(side="left", padx=8)

    # ═══════════════════════════════════════════════════════════
    # ACTIONS
    # ═══════════════════════════════════════════════════════════

    def _toggle_batch_mode(self):
        if self.batch_mode_var.get():
            # Pack di dalam wrapper — posisi tetap di tempatnya
            self.batch_frame.pack(fill="x", padx=16, pady=(0,8))
        else:
            self.batch_frame.pack_forget()
    def _batch_add(self):
        paths = filedialog.askopenfilenames(
            title="Pilih Video (bisa multiple)",
            filetypes=[("Video", "*.mp4 *.mkv *.mov *.avi *.webm"), ("All", "*.*")]
        )
        for p in paths:
            if p not in self._batch_queue:
                self._batch_queue.append(p)
        self._refresh_batch_list()

    def _batch_add_folder(self):
        folder = filedialog.askdirectory(title="Pilih Folder Video")
        if folder:
            exts = {".mp4", ".mkv", ".mov", ".avi", ".webm"}
            for f in sorted(Path(folder).iterdir()):
                if f.suffix.lower() in exts and str(f) not in self._batch_queue:
                    self._batch_queue.append(str(f))
            self._refresh_batch_list()

    def _batch_clear(self):
        self._batch_queue = []
        self._refresh_batch_list()

    def _refresh_batch_list(self):
        for lbl in self._batch_labels:
            lbl.destroy()
        self._batch_labels = []
        for i, p in enumerate(self._batch_queue):
            name = Path(p).name
            lbl = ctk.CTkLabel(self.batch_listbox_frame,
                               text=f"{i+1}. {name}",
                               font=("Inter", 9), text_color="#cbd5e1",
                               anchor="w")
            lbl.pack(fill="x", padx=4, pady=1)
            self._batch_labels.append(lbl)
        count = len(self._batch_queue)
        color = "#22d3ee" if count > 0 else "#64748b"
        self.batch_list_label.configure(
            text=f"{count} video dipilih — siap batch process",
            text_color=color
        )

    def _browse_video(self):
        path = filedialog.askopenfilename(
            title="Pilih Video",
            filetypes=[("Video files", "*.mp4 *.mkv *.mov *.avi *.webm"), ("All", "*.*")]
        )
        if path:
            self.video_path.set(path)
            # Auto set output
            video_stem = Path(path).stem
            import unicodedata as _ucd, re as _rec
            video_stem = _ucd.normalize("NFKD", video_stem).encode("ascii","ignore").decode("ascii")
            video_stem = _rec.sub(r'[^a-zA-Z0-9._-]', "_", video_stem).strip("_.")[:60] or "video"

    def _browse_srt(self):
        path = filedialog.askopenfilename(
            title="Pilih SRT",
            filetypes=[("SRT files", "*.srt"), ("All", "*.*")]
        )
        if path:
            self.srt_path.set(path)

    def _browse_output(self):
        path = filedialog.askdirectory(title="Pilih Output Folder")
        if path:
            self.output_path.set(path)

    def _toggle_mode(self):
        mode = self.transcription_mode.get()
        self.use_existing_srt.set(mode == "srt")
        self.srt_frame.pack_forget()
        self.yt_frame.pack_forget()
        self.whisper_frame.pack_forget()
        if mode == "youtube":
            self.yt_frame.pack(fill="x", padx=8, pady=(0, 4))
        elif mode == "srt":
            self.srt_frame.pack(fill="x", padx=8, pady=(0, 4))
        else:
            self.whisper_frame.pack(fill="x")

    def _toggle_srt(self):
        self._toggle_mode()

    def _whisper_load_with_progress(self, model_name: str):
        """
        Intercept tqdm progress dari Whisper model download
        dan tampilkan di GUI log + progress bar.
        Kalau model sudah ada di cache, langsung skip.
        """
        import os, sys, io, re as _re

        # Cek apakah model sudah ada di cache
        _cache = os.path.join(os.path.expanduser("~"), ".cache", "whisper")
        _model_files = {
            "tiny":   "tiny.pt",
            "base":   "base.pt",
            "small":  "small.pt",
            "medium": "medium.pt",
            "large":  "large.pt",
            "large-v2": "large-v2.pt",
            "large-v3": "large-v3.pt",
        }
        _fname = _model_files.get(model_name, f"{model_name}.pt")
        if os.path.exists(os.path.join(_cache, _fname)):
            self._log(f"  ✅ Model '{model_name}' sudah ada di cache", kind="info")
            return

        # Model belum ada — intercept tqdm output untuk tampilkan progress
        self._log(f"  📥 Download model Whisper '{model_name}'...", kind="warning")
        self._log(f"  ⏳ Ini hanya sekali — model disimpan di cache", kind="info")

        class _TqdmInterceptor(io.StringIO):
            def __init__(inner_self):
                super().__init__()
                inner_self._last_pct = -1

            def write(inner_self, s):
                if not s.strip():
                    return
                # Parse persentase dari tqdm output: "100%|████| 2.88G/2.88G"
                m = _re.search(r'(\d+)%\|', s)
                if m:
                    pct = int(m.group(1))
                    if pct != inner_self._last_pct:
                        inner_self._last_pct = pct

                        # Parse size info: "2.88G/2.88G [15:33<00:00, 3.31MiB/s]"
                        size_m = _re.search(r'([\d.]+\w+)/([\d.]+\w+)\s*\[([^\]]+)\]', s)
                        if size_m:
                            downloaded = size_m.group(1)
                            total      = size_m.group(2)
                            time_info  = size_m.group(3)
                            # Parse speed dari time_info
                            speed_m = _re.search(r'([\d.]+\w+/s)', time_info)
                            speed   = speed_m.group(1) if speed_m else ""
                            eta_m   = _re.search(r'<([\d:]+)', time_info)
                            eta     = f"ETA: {eta_m.group(1)}" if eta_m else ""
                            label   = f"📥 {pct}% | {downloaded}/{total} | {speed} {eta}"
                        else:
                            label = f"📥 Downloading model... {pct}%"

                        # Update GUI dari thread ini (sudah di background thread)
                        self.after(0, lambda p=pct/100, l=label: self._set_progress(0.42 + p*0.08, l))
                        if pct % 10 == 0 or pct == 100:
                            self.after(0, lambda l=label: self._log(f"  {l}", kind="info"))
                super().write(s)

            def flush(inner_self):
                pass

        _interceptor = _TqdmInterceptor()
        _old_stderr  = sys.stderr
        sys.stderr   = _interceptor
        try:
            import whisper as _whisper
            _whisper.load_model(model_name)
        except Exception:
            pass  # Kalau gagal, transcriber akan coba lagi nanti
        finally:
            sys.stderr = _old_stderr

    def _check_yt_info(self):
        """Check video info: title, duration, resolusi tersedia, subtitle"""
        url = self.yt_url.get().strip()
        if not url:
            self.yt_status.configure(text="⚠️ Masukkan URL dulu", text_color="#f59e0b")
            return
        self.yt_status.configure(text="🔍 Checking...", text_color="#64748b")
        self.yt_info_label.configure(text="")
        self.update()

        import threading
        def _check():
            try:
                from src.yt_downloader import YTDownloader, yt_dlp_available, install_yt_dlp
                if not yt_dlp_available():
                    self.after(0, lambda: self.yt_status.configure(
                        text="📦 Installing yt-dlp...", text_color="#f59e0b"))
                    install_yt_dlp(self._log)

                # Pass cookies saat get_info juga!
                dl   = YTDownloader(log_fn=self._log)
                _ck_src_preview  = self.yt_cookie_src.get()
                _ck_file_preview = self.yt_cookie_file.get().strip()
                info = dl.get_info(url,
                    cookie_source=_ck_src_preview,
                    cookie_file=_ck_file_preview)

                if not info:
                    # Cek apakah bot detection
                    cookie_src = self.yt_cookie_src.get()
                    if cookie_src == "none":
                        msg = ("🤖 YouTube detect bot! Pilih Cookies di bawah ↓", "#ef4444")
                        # Auto-highlight hint
                        self.after(0, lambda: self.yt_info_label.configure(
                            text="💡 Pilih: Chrome / Firefox / Edge / Brave\nlalu klik 🔍 lagi",
                            text_color="#f59e0b"))
                    else:
                        msg = ("❌ Gagal ambil info video", "#ef4444")
                    self.after(0, lambda: self.yt_status.configure(
                        text=msg[0], text_color=msg[1]))
                    return

                # Format info
                title   = info.get('title', '')[:45]
                dur     = info.get('duration', 0)
                dur_str = f"{dur//3600}j {(dur%3600)//60}m" if dur >= 3600 else f"{dur//60}m {dur%60}s"
                heights = info.get('heights', [])
                res_str = " / ".join(f"{h}p" for h in heights[:4])
                has_4k  = info.get('has_4k', False)
                has_2k  = info.get('has_2k', False)

                # Quality badge
                if has_4k:
                    q_badge, q_color = "✨ 4K tersedia!", "#a78bfa"
                elif has_2k:
                    q_badge, q_color = "🔵 2K tersedia", "#22d3ee"
                else:
                    q_badge, q_color = "📺 Max 1080p", "#6ee7b7"

                # Auto-set quality ke max
                if has_4k:
                    self.after(0, lambda: self.yt_quality.set("4k"))
                elif has_2k:
                    self.after(0, lambda: self.yt_quality.set("2k"))
                else:
                    self.after(0, lambda: self.yt_quality.set("1080p"))

                info_text = f"📹 {title}\n⏱ {dur_str}  |  {res_str}"
                self.after(0, lambda: self.yt_info_label.configure(
                    text=info_text, text_color="#94a3b8"))
                self.after(0, lambda: self.yt_status.configure(
                    text=q_badge, text_color=q_color))

            except Exception as e:
                err = str(e)
                if "Sign in" in err or "bot" in err.lower() or "cookies" in err.lower():
                    self.after(0, lambda: self.yt_status.configure(
                        text="🤖 YouTube detect bot! Aktifkan Cookies ↓",
                        text_color="#ef4444"))
                    self.after(0, lambda: self.yt_info_label.configure(
                        text="💡 Pilih Chrome/Firefox di bagian Cookies\nlalu klik 🔍 lagi",
                        text_color="#f59e0b"))
                else:
                    self.after(0, lambda: self.yt_status.configure(
                        text=f"❌ {err[:60]}", text_color="#ef4444"))

        threading.Thread(target=_check, daemon=True).start()

    def _check_yt_subtitle(self):
        self._check_yt_info()

    def _toggle_cookie_file(self):
        if self.yt_cookie_src.get() == "file":
            self.ck_file_frame.pack(fill="x")
        else:
            self.ck_file_frame.pack_forget()

    def _browse_cookie_file(self):
        path = filedialog.askopenfilename(
            title="Pilih file cookies.txt",
            filetypes=[("Cookies file", "*.txt"), ("All files", "*.*")]
        )
        if path:
            self.yt_cookie_file.set(path)

    def _export_cookies(self):
        src = self.yt_cookie_src.get()
        if src in ("none", "file"):
            self.ck_export_status.configure(
                text="⚠️ Pilih browser dulu", text_color="#f59e0b")
            return
        save_path = filedialog.asksaveasfilename(
            title="Simpan cookies sebagai...",
            defaultextension=".txt",
            initialfile=f"youtube_cookies_{src}.txt",
            filetypes=[("Text file", "*.txt")]
        )
        if not save_path:
            return
        self.ck_export_status.configure(text="⏳ Exporting...", text_color="#64748b")
        self.update()
        import threading
        def _do():
            try:
                # Coba copy Chrome DB ke temp dulu (bypass lock)
                # karena Chrome lock file-nya selama terbuka
                import shutil, tempfile, platform
                browser_db_copied = False
                temp_dir = None

                if src == "chrome" and platform.system() == "Windows":
                    chrome_db = Path.home() / "AppData/Local/Google/Chrome/User Data/Default/Cookies"
                    if chrome_db.exists():
                        temp_dir = Path(tempfile.mkdtemp())
                        temp_db  = temp_dir / "Cookies"
                        try:
                            shutil.copy2(chrome_db, temp_db)
                            browser_db_copied = True
                            self._log("  📋 Chrome DB di-copy ke temp folder")
                        except:
                            pass  # fallback ke cara biasa

                import yt_dlp
                opts = {
                    'quiet':         True,
                    'no_warnings':   True,
                    'skip_download': True,
                    'cookiefile':    save_path,
                }

                if browser_db_copied and temp_dir:
                    # Pakai temp copy — Chrome tidak perlu ditutup
                    opts['cookiesfrombrowser'] = (src, str(temp_dir), None, None)
                else:
                    opts['cookiesfrombrowser'] = (src, None, None, None)

                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        ydl.extract_info(
                            "https://www.youtube.com/watch?v=jNQXAC9IVRw",
                            download=False
                        )
                finally:
                    # Cleanup temp
                    if temp_dir and temp_dir.exists():
                        shutil.rmtree(temp_dir, ignore_errors=True)

                ok  = Path(save_path).exists() and Path(save_path).stat().st_size > 0
                if ok:
                    # Auto-set ke file mode pakai cookies yang baru di-export
                    self.after(0, lambda: self.yt_cookie_src.set("file"))
                    self.after(0, lambda: self.yt_cookie_file.set(save_path))
                    self.after(0, self._toggle_cookie_file)
                    msg = ("✅ Tersimpan! Otomatis dipakai.", "#22d3ee")
                else:
                    msg = ("❌ File kosong", "#ef4444")

            except Exception as e:
                err = str(e)
                if "Could not copy" in err or "lock" in err.lower():
                    msg = ("❌ Tutup Chrome dulu, lalu coba lagi", "#f59e0b")
                else:
                    self._log(f"Export cookies error: {err}")
                    msg = (f"❌ {err[:45]}", "#ef4444")
            self.after(0, lambda: self.ck_export_status.configure(
                text=msg[0], text_color=msg[1]))
        threading.Thread(target=_do, daemon=True).start()

    def _show_cookie_guide(self):
        """Tampilkan popup panduan lengkap cara ambil cookies"""
        import tkinter as tk_pure
        win = ctk.CTkToplevel(self)
        win.title("🍪 Panduan Cookies YouTube")
        win.geometry("600x580")
        win.configure(fg_color="#0d0d1a")
        win.grab_set()

        ctk.CTkLabel(win, text="🍪 Cara Pakai Cookies — Anti Rate-Limit",
                     font=("Inter", 14, "bold"),
                     text_color="#f59e0b").pack(pady=(16, 4))
        ctk.CTkLabel(win,
                     text="Cookies = bukti lo sudah login YouTube di browser.\n"
                          "YouTube tidak akan anggap lo sebagai bot.",
                     font=("Inter", 11), text_color="#94a3b8").pack(pady=(0, 12))

        scroll = ctk.CTkScrollableFrame(win, fg_color="#0d0d1a")
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        sections = [
            ("⚡ CARA TERMUDAH — Langsung dari Browser",
             "#f59e0b", "#1a1000",
             """1. Buka app Podcast Clipper Pro
2. Di panel YouTube, pilih cookies:
   ● Chrome  /  ● Firefox  /  ● Edge  /  ● Brave
3. Klik Proses — selesai! Cookies otomatis dibaca."""),

            ("📄 CARA MANUAL — Export ke File .txt",
             "#22d3ee", "#001a1a",
             """Pakai ini kalau cara otomatis tidak jalan:

1. Install ekstensi browser:
   Chrome/Edge/Brave → "EditThisCookie" atau "Cookie-Editor"
   Firefox → "Cookie Quick Manager"

2. Buka youtube.com dan pastikan sudah LOGIN

3. Klik ikon ekstensi → Export → pilih format "Netscape"

4. Simpan sebagai cookies.txt

5. Di app: pilih "📄 File" → pilih file cookies.txt tadi"""),

            ("🛠️ CARA ALTERNATIF — Pakai yt-dlp di Terminal",
             "#a78bfa", "#0a001a",
             """Buka Command Prompt / Terminal:

# Chrome:
yt-dlp --cookies-from-browser chrome --cookies cookies.txt https://youtube.com/watch?v=VIDEO_ID

# Firefox:
yt-dlp --cookies-from-browser firefox --cookies cookies.txt https://youtube.com/watch?v=VIDEO_ID

Simpan cookies.txt → pilih di app via "📄 File" """),

            ("⚠️ KAPAN PERLU COOKIES?",
             "#ef4444", "#1a0000",
             """Pakai cookies kalau muncul error:
• "429 Too Many Requests"
• "Sign in to confirm you're not a bot"
• Download tiba-tiba sangat lambat
• Error "This video is not available"

Untuk pemakaian normal (1-5 video/hari) biasanya
TIDAK perlu cookies. Aktifkan hanya kalau perlu."""),

            ("🔒 KEAMANAN",
             "#6ee7b7", "#001a0a",
             """• File cookies.txt berisi sesi login lo
• JANGAN bagikan ke orang lain
• Simpan di folder privat
• Cookies otomatis expired setelah beberapa minggu
• Lo bisa logout YouTube di browser untuk invalidate"""),
        ]

        for title, title_color, bg_color, content in sections:
            frame = ctk.CTkFrame(scroll, fg_color=bg_color, corner_radius=8)
            frame.pack(fill="x", pady=6)
            ctk.CTkLabel(frame, text=title,
                         font=("Inter", 11, "bold"),
                         text_color=title_color).pack(anchor="w", padx=12, pady=(10, 4))
            ctk.CTkLabel(frame, text=content,
                         font=("Courier", 10), text_color="#94a3b8",
                         justify="left", anchor="w",
                         wraplength=520).pack(fill="x", padx=12, pady=(0, 10))

        ctk.CTkButton(win, text="✅ Mengerti",
                      fg_color="#2d1b69", hover_color="#4c1d95",
                      command=win.destroy).pack(pady=(0, 16))

    def _toggle_ai_panel(self):
        if self.ai_mode_var.get():
            self.ai_panel.pack(fill="x", padx=16, pady=4)
        else:
            self.ai_panel.pack_forget()
        self._save_config()

    def _toggle_key_visibility(self):
        cur = self.api_key_entry.cget("show")
        self.api_key_entry.configure(show="" if cur == "•" else "•")

    def _test_api(self):
        self.api_status.configure(text="⏳ Testing...", text_color="#fbbf24")
        self.test_btn.configure(state="disabled")
        def _do():
            from src.ai_enhancer import AIEnhancer
            ai = AIEnhancer(self.api_key_var.get(),
                            provider=self.api_provider_var.get())
            ok, msg = ai.test_connection()
            color = "#10b981" if ok else "#ef4444"
            self.after(0, lambda: self.api_status.configure(text=msg, text_color=color))
            self.after(0, lambda: self.test_btn.configure(state="normal"))
            if ok:
                self._save_config()
        threading.Thread(target=_do, daemon=True).start()

    def _test_groq(self):
        self.groq_status.configure(text="Testing...", text_color="#fbbf24")
        def _do():
            from src.ai_scorer import AIScorer
            scorer = AIScorer(self.groq_key_var.get(), log_fn=self._log)
            ok, msg = scorer.test_connection()
            color = "#84cc16" if ok else "#ef4444"
            self.after(0, lambda: self.groq_status.configure(text=msg, text_color=color))
            if ok: self._save_config()
        import threading
        threading.Thread(target=_do, daemon=True).start()

    def _save_config(self):
        from src.config import save as cfg_save
        cfg_save({
            "ai_mode":            self.ai_mode_var.get(),
            "api_key":            self.api_key_var.get(),
            "api_provider":       self.api_provider_var.get(),
            "audio_analysis":     self.use_audio_analysis.get(),
            "auto_reframe":       self.use_auto_reframe.get(),
            "burn_subtitles":     self.use_burn_subtitles.get(),
            "sub_highlight":      self.sub_highlight_var.get(),
            "sub_speaker_color":  self.sub_speaker_color.get(),
            "use_karaoke_mode":       self.use_karaoke_mode.get(),
            "karaoke_style":          self.karaoke_style_var.get(),
            "karaoke_y_pct":          self.karaoke_y_var.get(),
            "karaoke_fontsize":       self.karaoke_fontsize_var.get(),
            "karaoke_margin":         self.karaoke_margin_var.get(),
            "karaoke_emoji_cooldown": self.karaoke_emoji_cooldown.get(),
            "generate_thumbnail": self.use_thumbnail.get(),
            "ai_hook_rewriter":   self.use_ai_hook.get(),
            "ai_scoring_boost":   self.use_ai_scoring.get(),
            "whisper_model":      self.model_var.get(),
            "language":           self.lang_var.get(),
            "max_clips":          self.clips_var.get(),
            "min_clip_duration":  self.min_dur_var.get(),
            "max_clip_duration":  self.max_dur_var.get(),
            "mode":               self.mode_var.get(),
            "groq_api_key":       self.groq_key_var.get(),
            "use_groq_scoring":   self.use_groq_scoring.get(),
            "use_groq_whisper":   self.use_groq_whisper.get(),
            "skip_intro_seconds": self.skip_intro_var.get(),
            "use_groq_moments":   self.use_groq_moments.get(),
            "moment_provider":    self.moment_provider.get(),
            "moment_openai_key":  self.moment_openai_key.get(),
            "moment_claude_key":  self.moment_claude_key.get(),
            "use_ai_highlight":   self.use_ai_highlight.get(),
            "ai_hl_provider":     self.ai_hl_provider.get(),
            "openai_api_key":     self.openai_key_var.get(),
            "claude_api_key":     self.claude_key_var.get(),
            "use_ai_highlight":   self.use_ai_highlight.get(),
            "ai_hl_provider":     self.ai_hl_provider.get(),
            "openai_api_key":     self.openai_key_var.get(),
            "claude_api_key":     self.claude_key_var.get(),
        })

    def _update_clips_label(self, v):
        self.clips_label.configure(text=f"{int(float(v))} clips")

    def _toggle_ai_highlight(self):
        """Show/hide key fields berdasarkan provider yang dipilih."""
        try:
            provider = self.ai_hl_provider.get()
            enabled  = self.use_ai_highlight.get()
            # Groq pakai groq_key_var yang sudah ada
            # OpenAI / Claude tampilkan field masing-masing
            if not enabled or provider == "groq":
                self.ai_openai_row.pack_forget()
                self.ai_claude_row.pack_forget()
            elif provider == "openai":
                self.ai_openai_row.pack(fill="x", padx=8, pady=(0,3))
                self.ai_claude_row.pack_forget()
            elif provider == "claude":
                self.ai_openai_row.pack_forget()
                self.ai_claude_row.pack(fill="x", padx=8, pady=(0,6))
        except Exception:
            pass


    def _toggle_moment_provider(self, *_):
        """Tampilkan key field yang relevan berdasarkan provider moment."""
        try:
            prov    = self.moment_provider.get()
            enabled = self.use_groq_moments.get()

            # Sembunyikan semua dulu
            self.moment_key_frame.pack_forget()
            self.moment_oai_row.pack_forget()
            self.moment_cld_row.pack_forget()

            if not enabled or prov == "groq":
                return  # Groq pakai key yang sudah ada di atas

            self.moment_key_frame.pack(fill="x", pady=(2, 4))
            if prov == "openai":
                self.moment_oai_row.pack(fill="x")
            elif prov == "claude":
                self.moment_cld_row.pack(fill="x")
        except Exception:
            pass

    def _toggle_moment_provider(self, *_):
        """Tampilkan key field yang relevan berdasarkan provider moment."""
        try:
            prov    = self.moment_provider.get()
            enabled = self.use_groq_moments.get()
            self.moment_key_frame.pack_forget()
            self.moment_oai_row.pack_forget()
            self.moment_cld_row.pack_forget()
            if not enabled or prov == "groq":
                return
            self.moment_key_frame.pack(fill="x", pady=(2, 4))
            if prov == "openai":
                self.moment_oai_row.pack(fill="x")
            elif prov == "claude":
                self.moment_cld_row.pack(fill="x")
        except Exception:
            pass

    def _toggle_karaoke_controls(self):
        if self.use_karaoke_mode.get():
            self.karaoke_controls.pack(fill="x", padx=4, pady=(0, 4))
        else:
            self.karaoke_controls.pack_forget()

    def _on_language_change(self, val: str):
        """Update badge & switch emoji/hook database sesuai bahasa."""
        badges = {"id": "🇮🇩 Indo", "en": "🇺🇸 EN", "auto": "🌐 Auto"}
        if hasattr(self, "lang_badge"):
            self.lang_badge.configure(text=badges.get(val, val))
        # Update info label di transkripsi
        if val == "en":
            self._log("🇺🇸 English mode: menggunakan hook database & emoji triggers EN (geopolitik)", kind="info")
        elif val == "id":
            self._log("🇮🇩 Indo mode: menggunakan hook database & emoji triggers ID", kind="info")

    def _update_karaoke_preview(self, *_):
        """Render preview teks karaoke di canvas kecil."""
        if not hasattr(self, 'kar_preview'):
            return
        c = self.kar_preview
        c.delete("all")
        style = self.karaoke_style_var.get()

        # Background
        c.create_rectangle(0, 0, 280, 56, fill="#0a0a0f", outline="")

        # Style config
        styles = {
            "default":  {"active": "#FFFF00", "spoken": "#C8C8C8", "upcoming": "#787878", "size": 15, "bold": True},
            "bold_pop": {"active": "#FFEE00", "spoken": "#FFFFFF", "upcoming": "#969696", "size": 18, "bold": True},
            "minimal":  {"active": "#FFFF00", "spoken": "#DCDCDC", "upcoming": "#646464", "size": 13, "bold": False},
        }
        s = styles.get(style, styles["default"])
        weight = "bold" if s["bold"] else "normal"
        font_s = ("Arial", s["size"] - 3, weight)
        font_a = ("Arial", s["size"],     weight)

        # Contoh kalimat
        words = [("Ini", "spoken"), ("kata", "spoken"), ("yang", "active"),
                 ("aktif", "active"), ("sekarang", "upcoming")]

        x = 10
        y = 28
        for word, state in words:
            color = s[{"active":"active","spoken":"spoken","upcoming":"upcoming"}[state]]
            font  = font_a if state == "active" else font_s
            c.create_text(x, y, text=word, fill=color, font=font, anchor="w")
            x += len(word) * (s["size"] * 0.65 if state == "active" else s["size"] * 0.58) + 4

        # Label style
        c.create_text(275, 50, text=style, fill="#334155", font=("Arial", 8), anchor="se")

    def _on_skip_slider(self, _val=None):
        sec = int(self.skip_intro_var.get())
        mins = sec // 60
        secs = sec % 60
        if sec == 0:
            label = "OFF"
            color = "#6b7280"
        elif mins > 0:
            label = f"{mins}m {secs}s"
            color = "#fb923c"
        else:
            label = f"{sec}s"
            color = "#fb923c"
        try:
            self.skip_intro_label.configure(text=label, text_color=color)
        except Exception:
            pass

    def _on_dur_slider(self, _val=None):
        """Update label + pastikan min <= max."""
        mn = int(self.min_dur_var.get())
        mx = int(self.max_dur_var.get())
        # Paksa min <= max - 5
        if mn >= mx:
            mx = mn + 5
            self.max_dur_var.set(mx)
            try: self.slider_max.set(mx)
            except: pass
        try:
            self.dur_range_label.configure(text=f"{mn}s – {mx}s")
        except:
            try: self.dur_label.configure(text=f"{mn}s – {mx}s")
            except: pass

    def _set_platform(self, platform: str):
        """Set platform target → auto durasi"""
        self.platform_var.set(platform)
        TIKTOK_COLOR  = "#ff2d55"
        YTSHORT_COLOR = "#ff0000"
        DIM = "#1e293b"

        if platform == "tiktok":
            # TikTok: 15s - 180s (sampai 3 menit)
            self.min_dur_var.set(60)
            self.max_dur_var.set(180)
            self._on_dur_slider()
            try:
                self.btn_tiktok.configure(fg_color=TIKTOK_COLOR, hover_color="#cc1a3a")
                self.btn_ytshort.configure(fg_color=DIM, hover_color="#334155")
                self.plat_info.configure(
                    text="🎵 TikTok: 60s – 3 menit",
                    text_color="#ff2d55")
            except: pass

        elif platform == "ytshort":
            # YT Short: max 58 detik
            self.min_dur_var.set(15)
            self.max_dur_var.set(58)
            self._on_dur_slider()
            try:
                self.btn_ytshort.configure(fg_color=YTSHORT_COLOR, hover_color="#cc0000")
                self.btn_tiktok.configure(fg_color=DIM, hover_color="#334155")
                self.plat_info.configure(
                    text="▶ YouTube Shorts: maks 58 detik",
                    text_color="#ff0000")
            except: pass

    def _update_dur_labels(self):
        self.dur_label.configure(
            text=f"{self.min_dur_var.get()}s – {self.max_dur_var.get()}s"
        )

    # ═══════════════════════════════════════════════════════════
    # PIPELINE
    # ═══════════════════════════════════════════════════════════

    def _start_pipeline(self):
        if self._running:
            self._running = False
            self._log("⏹ Pipeline dihentikan, memulai ulang...", kind="warning")
            self.after(500, self._start_pipeline)
            return

        # ── BATCH MODE ─────────────────────────────
        if self.batch_mode_var.get():
            if not self._batch_queue:
                messagebox.showerror("Batch Mode", "Tambah video dulu ke batch list!")
                return
            self._batch_current = 0
            self._batch_total   = len(self._batch_queue)
            self._clear_results()
            self._clear_log()
            self._running = True
            self.run_btn.configure(state="disabled", text="⏳ Batch Processing...")
            self.stop_btn.configure(state="normal")
            self._log(f"⚡ BATCH MODE: {self._batch_total} video antri", kind="success")
            thread = threading.Thread(target=self._run_batch_thread, daemon=True)
            thread.start()
            return

        # ── SINGLE MODE ────────────────────────────
        mode = self.transcription_mode.get()
        if mode != "youtube":
            if not self.video_path.get():
                messagebox.showerror("Error", "Pilih file video dulu!")
                return
            if not Path(self.video_path.get()).exists():
                messagebox.showerror("Error", "File video tidak ditemukan!")
                return
        else:
            if not self.yt_url.get().strip():
                messagebox.showerror("Error", "Masukkan URL YouTube dulu!")
                return

        if mode == "srt":
            srt = self.srt_path.get()
            if not srt:
                messagebox.showerror("SRT Belum Dipilih", "Klik tombol 📂 untuk pilih file .srt!")
                return
            if not Path(srt).exists():
                messagebox.showerror("Error", f"File SRT tidak ditemukan:\n{srt}")
                return
            if not srt.lower().endswith(".srt"):
                messagebox.showerror("Error", "File harus berformat .srt")
                return

        self._clear_results()
        self._clear_log()
        self._active_step = None
        if self._spinner_job:
            self.after_cancel(self._spinner_job)
            self._spinner_job = None

        self._running = True
        self.run_btn.configure(state="disabled", text="⏳ Processing...")
        self.stop_btn.configure(state="normal")
        self.progress_bar.set(0)
        self.progress_label.configure(text="Memulai pipeline...")

        thread = threading.Thread(target=self._run_pipeline_thread, daemon=True)
        thread.start()

    def _run_batch_thread(self):
        """Proses satu per satu video dari batch queue"""
        import traceback
        total = self._batch_total
        all_done = []

        for idx, video_path in enumerate(self._batch_queue):
            if not self._running:
                self._log("⏹ Batch dihentikan", kind="warning")
                break

            self._batch_current = idx + 1
            self.after(0, lambda i=idx, p=video_path: (
                self._clear_log(),
                self._log(f"⚡ BATCH [{i+1}/{total}]: {Path(p).name}", kind="success"),
                self.progress_label.configure(
                    text=f"Batch {i+1}/{total}: {Path(p).name[:40]}..."
                ),
                self.progress_bar.set((i) / total)
            ))

            # Set video path untuk pipeline
            self.after(0, lambda p=video_path: self.video_path.set(p))
            import time; time.sleep(0.1)  # biarkan Tk update

            # Set output dir per video
            base_output = self.output_path.get()
            import unicodedata as _ud, re as _re2
            import unicodedata as _ud
            _vstem = Path(video_path).stem
            _vstem = _ud.normalize("NFKD", _vstem).encode("ascii","ignore").decode("ascii")
            _vstem = __import__("re").sub(r'[^a-zA-Z0-9._-]', "_", _vstem).strip("_.")[:60] or "video"
            video_output = str(Path(base_output) / _vstem)
            self.after(0, lambda o=video_output: self.output_path.set(o))
            time.sleep(0.05)

            try:
                self._run_pipeline_logic()
                all_done.append((video_path, True))
                self._log(f"  ✅ Selesai: {Path(video_path).name}", kind="success")
            except Exception as e:
                tb = traceback.format_exc()
                all_done.append((video_path, False))
                self._log(f"  ❌ Error [{Path(video_path).name}]: {e}", kind="error")
                try:
                    crash = Path(__file__).parent / f"crash_{Path(video_path).stem}.txt"
                    crash.write_text(tb, encoding="utf-8")
                except:
                    pass

        # Restore output path ke base
        self.after(0, lambda: self.output_path.set(base_output if "base_output" in dir() else str(Path.home() / "podcast_clips")))

        self._running = False
        success = sum(1 for _, ok in all_done if ok)
        fail    = len(all_done) - success

        self.after(0, lambda: (
            self.run_btn.configure(state="normal", text="▶ Proses Video"),
            self.stop_btn.configure(state="disabled"),
            self.progress_bar.set(1.0),
            self.progress_label.configure(
                text=f"✅ Batch selesai: {success}/{len(all_done)} sukses"
                     + (f" | {fail} gagal" if fail else "")
            ),
            self._log("─" * 40, kind="divider"),
            self._log(f"BATCH SELESAI — {success}/{len(all_done)} video berhasil", kind="success"),
            messagebox.showinfo(
                "Batch Selesai",
                f"✅ {success} video berhasil diproses\n"
                + (f"❌ {fail} video gagal\n" if fail else "")
                + f"\nOutput: {base_output if 'base_output' in dir() else ''}"
            ) if success > 0 else None,
        ))

    def _run_pipeline_thread(self):
        import traceback
        try:
            self._run_pipeline_logic()
        except Exception as e:
            full_error = traceback.format_exc()
            self._log(f"ERROR:\n{full_error}", kind="error")
            # Mark active step as error
            if self._active_step:
                self.after(0, lambda: self._step_set_error(self._active_step))
            try:
                with open(Path(__file__).parent / "crash_log.txt", "w") as f:
                    f.write(full_error)
            except:
                pass
            self.after(0, lambda err=str(e): messagebox.showerror(
                "Pipeline Error",
                f"❌ Terjadi error:\n\n{err}\n\nDetail lengkap ada di tab Log."
            ))
        finally:
            self._running = False
            self.after(0, self._pipeline_done)

    def _run_pipeline_logic(self):
        import sys
        sys.path.insert(0, str(Path(__file__).parent))

        from src.srt_parser    import SRTParser
        from src.clip_selector import ClipSelector
        from src.scoring_engine import ScoringEngine
        from src.quality_gates import QualityGates
        from src.exporter      import Exporter

        mode       = self.transcription_mode.get()
        _base_output = Path(self.output_path.get())
        _base_output.mkdir(parents=True, exist_ok=True)

        # video_path: bisa kosong kalau mode youtube + tidak ada file lokal
        video_path = Path(self.video_path.get()) if self.video_path.get() else None

        # Buat subfolder dari judul konten
        # Mode YouTube: subfolder dibuat setelah download (judul dari metadata)
        import unicodedata as _udn, re as _ren

        def _make_safe_stem(raw: str, fallback="video") -> str:
            s = _udn.normalize("NFKD", raw).encode("ascii","ignore").decode("ascii")
            s = _ren.sub(r'[^a-zA-Z0-9._-]', "_", s).strip("_.")
            s = _ren.sub(r'_+', "_", s)[:80]
            return s or fallback

        if mode == "youtube":
            output_dir = _base_output  # subfolder dibuat setelah download
        elif video_path:
            # Mode local / srt dengan video → pakai nama file video
            output_dir = _base_output / _make_safe_stem(video_path.stem)
            output_dir.mkdir(parents=True, exist_ok=True)
            self._log(f"📁 Folder: {output_dir.name}", kind="success")
        elif mode == "srt" and self.srt_path.get():
            # Mode SRT tanpa video → pakai nama file SRT
            _srt_stem = Path(self.srt_path.get()).stem
            output_dir = _base_output / _make_safe_stem(_srt_stem)
            output_dir.mkdir(parents=True, exist_ok=True)
            self._log(f"📁 Folder: {output_dir.name}", kind="success")
        else:
            output_dir = _base_output

        self._save_config()

        # ── STEP 1: Transcribe / Fetch Subtitle ────────────────
        srt_path = None

        if mode == "youtube":
            # ── Mode YouTube: download video + subtitle sekaligus ──
            yt_url = self.yt_url.get().strip()
            quality = self.yt_quality.get()
            self._log_step(1, f"Download dari YouTube [{quality.upper()}]")
            self._log(f"URL: {yt_url}", kind="info")
            self._set_progress(0.03, "Menyiapkan download...")

            # Install yt-dlp kalau belum ada
            from src.yt_downloader import YTDownloader, yt_dlp_available, install_yt_dlp
            if not yt_dlp_available():
                self._log("📦 Installing yt-dlp...", kind="warning")
                if not install_yt_dlp(self._log):
                    self._log("❌ Gagal install yt-dlp. Coba manual: pip install yt-dlp", kind="error")
                    self.after(0, self._pipeline_done)
                    return

            # Progress callback → update progress bar
            def dl_progress(pct, speed, eta):
                # Download = 0-40% dari total pipeline
                bar_val = (pct / 100) * 0.40
                label   = f"⬇️  {pct:.0f}% | {speed} | ETA: {eta}"
                self._set_progress(bar_val, label)
                # Update yt progress bar juga
                self.after(0, lambda: self.yt_progress_bar.set(pct / 100))

            # Download langsung via yt_dlp — tidak bergantung versi yt_downloader.py
            import yt_dlp as _yt_dlp

            _ck_file = self.yt_cookie_file.get().strip()
            _ck_src  = self.yt_cookie_src.get()

            # format_sort_map: kontrol kualitas lewat sorting, bukan filter string
            # Ini jauh lebih kompatibel — yt-dlp pilih format terbaik yg tersedia
            _height_map = {"720p": 720, "1080p": 1080, "2k": 1440, "4k": 2160, "best": 9999}
            _max_h      = _height_map.get(quality, 1080)
            _quality_map = {"__dummy__": "best"}  # tidak dipakai

            # Hanya download VIDEO — subtitle di-fetch terpisah via yt_fetcher
            # (subtitle via yt-dlp sering kena 429 karena request ke CDN berbeda)
            _opts = {
                "format":              "bestvideo+bestaudio/best",
                "format_sort":         [f"res:{_max_h}", "ext:mp4:m4a", "codec:h264:aac"],
                "outtmpl":             str(_base_output / "%(title).60B.%(ext)s"),
                "merge_output_format": "mp4",
                "prefer_ffmpeg":       True,
                "quiet":               True,
                "no_warnings":         True,
                "noplaylist":          True,
                "writesubtitles":      False,
                "writeautomaticsub":   False,
            }

            # Apply cookies — prioritas: file > browser
            if _ck_file and Path(_ck_file).exists():
                _opts["cookiefile"] = _ck_file
                _ck_size_kb = Path(_ck_file).stat().st_size // 1024
                if _ck_size_kb < 5:
                    self._log(f"  ⚠️  Cookies: {Path(_ck_file).name} ({_ck_size_kb}KB) — terlalu kecil! Export ulang dari browser", kind="warning")
                else:
                    self._log(f"  🍪 Cookies: {Path(_ck_file).name} ({_ck_size_kb}KB)", kind="success")
            elif _ck_src not in ("none", "file", ""):
                _opts["cookiesfrombrowser"] = (_ck_src, None, None, None)
                self._log(f"  🍪 Pakai cookies dari {_ck_src}", kind="info")
            else:
                self._log("  ⚠️  Tanpa cookies — mungkin kena rate limit", kind="warning")

            # Log versi yt-dlp
            try:
                from src.yt_downloader import get_yt_dlp_version
                _ver = get_yt_dlp_version()
                self._log(f"  🔧 yt-dlp v{_ver}", kind="info")
            except: pass

            def _dl_hook(d):
                if d["status"] == "downloading":
                    pct   = d.get("_percent_str", "0%").strip().replace("%","")
                    speed = d.get("_speed_str", "").strip()
                    eta   = d.get("_eta_str", "").strip()
                    try:
                        pct_f = float(pct)
                        dl_progress(pct_f, speed, eta)
                    except: pass
                elif d["status"] == "finished":
                    self._log("  ✅ Download selesai!", kind="success")

            _opts["progress_hooks"] = [_dl_hook]

            # Download video — cascade retry jika format tidak tersedia
            self._log("  ⬇️  Downloading video...", kind="info")
            _yt_title_raw = ""
            import time as _time
            _dl_start_ts  = _time.time() - 2

            _base_fmt    = _opts["format"]
            _fmt_cascade = [
                _base_fmt,
                "bestvideo+bestaudio/best",
                "bestvideo[height<=1080]+bestaudio",
                "best[height<=1080]/best",
                "best",
            ]
            _info_dl = None
            for _fi, _fmt_try in enumerate(_fmt_cascade):
                if _fi > 0:
                    self._log(f"  🔄 Retry format #{_fi+1}: {_fmt_try}", kind="info")
                _opts["format"] = _fmt_try
                try:
                    with _yt_dlp.YoutubeDL(_opts) as _ydl:
                        _info_dl = _ydl.extract_info(yt_url, download=True)
                        if _info_dl:
                            _yt_title_raw = _info_dl.get("title", "")
                    break  # sukses
                except Exception as _dl_err:
                    _es = str(_dl_err)
                    if ("Requested format" in _es or "not available" in _es):
                        if _fi < len(_fmt_cascade) - 1:
                            continue
                        # Semua format habis — auto-update yt-dlp lalu retry
                        self._log("  🔄 Semua format gagal — update yt-dlp...", kind="warning")
                        from src.yt_downloader import update_yt_dlp
                        if update_yt_dlp(self._log):
                            _opts["format"] = "best"
                            try:
                                with _yt_dlp.YoutubeDL(_opts) as _ydl_u:
                                    _info_dl = _ydl_u.extract_info(yt_url, download=True)
                                    if _info_dl:
                                        _yt_title_raw = _info_dl.get("title", "")
                                break  # sukses!
                            except Exception as _ue:
                                self._log(f"  ❌ Masih gagal setelah update: {str(_ue)[:150]}", kind="error")
                                self._log("  💡 Cookies mungkin expired/terlalu kecil, atau video di-restrict", kind="warning")
                        else:
                            self._log("  💡 Update gagal — coba manual: pip install -U yt-dlp", kind="warning")
                        self.after(0, self._pipeline_done)
                        return
                    self._log(f"  ❌ Download error: {_es[:200]}", kind="error")
                    self.after(0, self._pipeline_done)
                    return

            # Cari video hasil download — HANYA file yang dibuat setelah download dimulai
            video_path_dl = None
            _candidates = sorted(
                [f for f in _base_output.glob("*.mp4")
                 if f.stat().st_mtime > _dl_start_ts],
                key=lambda x: x.stat().st_mtime, reverse=True
            )
            if not _candidates:
                # Fallback: ambil mp4 terbaru
                _candidates = sorted(_base_output.glob("*.mp4"),
                                     key=lambda x: x.stat().st_mtime, reverse=True)
            if _candidates:
                video_path_dl = _candidates[0]

            if not video_path_dl:
                self._log("❌ Download video gagal!", kind="error")
                self.after(0, self._pipeline_done)
                return

            video_path = video_path_dl

            # Buat subfolder dari judul asli video (dari metadata, bukan filename)
            import unicodedata as _ud2, re as _re2
            _title_raw  = _yt_title_raw or video_path.stem  # prefer metadata title
            _title_safe = _ud2.normalize("NFKD", _title_raw).encode("ascii","ignore").decode("ascii")
            _title_safe = _re2.sub(r'[^a-zA-Z0-9._-]', "_", _title_safe).strip("_.")
            _title_safe = _re2.sub(r'_+', "_", _title_safe)[:80] or "video"
            output_dir  = output_dir / _title_safe
            output_dir.mkdir(parents=True, exist_ok=True)
            # Pindahkan video ke subfolder
            new_video_path = output_dir / video_path.name
            video_path.rename(new_video_path)
            video_path = new_video_path
            self._log(f"📁 Folder: {output_dir.name}", kind="success")
            self._log(f"📹 Video: {video_path.name}", kind="success")
            self.after(0, lambda: self.yt_progress_bar.set(1.0))

            # Transkripsi: Groq Whisper (fast) atau Local Whisper (fallback)
            _groq_key = self.groq_key_var.get().strip()
            if self.use_groq_whisper.get() and _groq_key:
                self._log_step(1, "🚀 Groq Whisper (cloud — 10x lebih cepat)")
                self._set_progress(0.42, "🚀 Groq Whisper...")
                from src.groq_transcriber import GroqTranscriber
                _gt = GroqTranscriber(_groq_key, language=self.lang_var.get(), log_fn=self._log)
                srt_path = _gt.transcribe(video_path, output_dir)
                if not srt_path:
                    self._log("  ⚠️  Groq Whisper gagal, fallback ke local Whisper...", kind="warning")
                    self._set_progress(0.42, "Loading local Whisper model...")
                    self._whisper_load_with_progress(self.model_var.get())
                    from src.transcriber import Transcriber
                    transcriber = Transcriber(model=self.model_var.get(), language=self.lang_var.get())
                    srt_path    = transcriber.transcribe(video_path, output_dir, log_fn=self._log)
                    self._log(f"✅ SRT: {srt_path.name}", kind="success")
            else:
                self._log_step(1, "Transcribing dengan Whisper AI")
                self._log(f"Model: {self.model_var.get()} | Bahasa: {self.lang_var.get()}")
                self._set_progress(0.42, "Loading Whisper model...")
                self._whisper_load_with_progress(self.model_var.get())
                from src.transcriber import Transcriber
                transcriber = Transcriber(model=self.model_var.get(), language=self.lang_var.get())
                srt_path    = transcriber.transcribe(video_path, output_dir, log_fn=self._log)
                self._log(f"✅ SRT: {srt_path.name}", kind="success")

        elif mode == "srt":
            # ── Mode SRT: pakai file lokal ──
            srt_path = Path(self.srt_path.get())
            self._log_step(1, f"Menggunakan SRT: {srt_path.name}")

        else:
            # ── Mode Whisper: Groq cloud atau local ──
            _groq_key = self.groq_key_var.get().strip()
            if self.use_groq_whisper.get() and _groq_key:
                self._log_step(1, "🚀 Groq Whisper (cloud — 10x lebih cepat)")
                self._set_progress(0.08, "🚀 Groq Whisper...")
                from src.groq_transcriber import GroqTranscriber
                _gt = GroqTranscriber(_groq_key, language=self.lang_var.get(), log_fn=self._log)
                srt_path = _gt.transcribe(video_path, output_dir)
                if not srt_path:
                    self._log("  ⚠️  Groq Whisper gagal, fallback ke local...", kind="warning")
                    self._set_progress(0.08, "Loading local Whisper...")
                    self._whisper_load_with_progress(self.model_var.get())
                    from src.transcriber import Transcriber
                    transcriber = Transcriber(model=self.model_var.get(), language=self.lang_var.get())
                    srt_path    = transcriber.transcribe(video_path, output_dir, log_fn=self._log)
                    self._log(f"SRT saved: {srt_path.name}", kind="success")
            else:
                self._log_step(1, "Transcribing dengan Local Whisper AI")
                self._log(f"Model: {self.model_var.get()} | Bahasa: {self.lang_var.get()}")
                self._log("Jika model belum ada, akan download dulu dari internet.", kind="warning")
                self._set_progress(0.08, "Downloading/Loading model...")
                self._whisper_load_with_progress(self.model_var.get())
                from src.transcriber import Transcriber
                transcriber = Transcriber(model=self.model_var.get(), language=self.lang_var.get())
                srt_path    = transcriber.transcribe(video_path, output_dir, log_fn=self._log)
                self._log(f"SRT saved: {srt_path.name}", kind="success")
        if not self._running: return

        # ── STEP 2: Parse SRT ──────────────────────────────────
        self._log_step(2, "Parsing SRT file")
        self._set_progress(0.18, "Parsing SRT...")
        _parser  = SRTParser()
        segments = _parser.parse(srt_path)
        # Enrich segments dengan gap info dan estimasi audio signals
        # (penting untuk mode SRT yang tidak punya audio asli)
        segments = _parser.enrich_gaps(segments)
        self._log(f"{len(segments)} segments ditemukan", kind="success")

        if not self._running: return

        # ── STEP 2.5: Audio Analysis (opsional) ─────────────────
        punchline_starts = []
        if self.use_audio_analysis.get() and video_path and video_path.exists():
            self._log("🎵 Audio energy analysis...", kind="info")
            self._set_progress(0.25, "Analyzing audio...")
            from src.audio_analyzer import AudioAnalyzer
            analyzer         = AudioAnalyzer(log_fn=self._log)
            segments         = analyzer.analyze(video_path, segments)
            punchline_starts = analyzer.get_punchline_starts(video_path)
            if punchline_starts:
                self._log(f"  🎯 {len(punchline_starts)} punchline moments ditemukan", kind="success")

        if not self._running: return

        # ── STEP 3: Detect Candidates ───────────────────────────
        self._log_step(3, "Mendeteksi candidate clips")
        self._set_progress(0.35, "Detecting moments...")

        # ── Skip Opening/Intro ───────────────────────────────────
        skip_sec = int(self.skip_intro_var.get())
        if skip_sec > 0:
            orig_count = len(segments)
            segments = [s for s in segments if s['start'] >= skip_sec]
            skipped  = orig_count - len(segments)
            self._log(
                f"  ⏭ Skip {skip_sec}s pertama ({skipped} segments dilewati)",
                kind="info"
            )
            if not segments:
                self._log("  ⚠️  Semua segment ter-skip, nonaktifkan Skip Opening", kind="warning")
                return

        # ─── AI Full Context Mode ─────────────────────────────
        ai_candidates = []
        if self.use_ai_highlight.get():
            self._log("  🧠 AI Full Context aktif — AI pilih momen terbaik...", kind="info")
            try:
                ai_candidates = self._run_ai_full_context(segments, srt_path)
                if ai_candidates:
                    self._log(f"  ✅ AI memilih {len(ai_candidates)} momen terbaik", kind="success")
                else:
                    self._log("  ⚠️ AI tidak menghasilkan kandidat, fallback ke algoritma", kind="warning")
            except Exception as _ai_err:
                self._log(f"  ❌ AI Full Context error: {_ai_err}", kind="error")
                self._log("  ↩️ Fallback ke algoritma sliding window", kind="warning")

        # Gabungkan: AI candidates (prioritas) + algoritma (pelengkap)
        algo_candidates = ClipSelector(
            min_duration=self.min_dur_var.get(),
            max_duration=self.max_dur_var.get()
        ).find_candidates(segments, punchline_starts=punchline_starts)

        if ai_candidates:
            # AI jadi kandidat utama, tambahkan algo jika masih butuh lebih
            candidates = ai_candidates + [c for c in algo_candidates
                                          if not any(abs(c['start'] - a['start']) < 30
                                                     for a in ai_candidates)]
        else:
            candidates = algo_candidates

        # Log boundary type breakdown
        btypes = {}
        for c in candidates:
            bt = c.get('boundary_type', 'window')
            btypes[bt] = btypes.get(bt, 0) + 1
        btype_str = " | ".join(f"{k}:{v}" for k, v in btypes.items())
        self._log(f"{len(candidates)} kandidat [{btype_str}]", kind="success")

        if not self._running: return

        # ── STEP 4: Scoring — Opus-style Multimodal ─────────────
        self._log_step(4, "Scoring clips")
        self._set_progress(0.50, "Scoring...")

        # 4a: Keyword/rule-based scoring
        scored = ScoringEngine().score_all(candidates)

        # 4b: Opus-style multimodal enrichment
        # Gabungkan audio energy + excitement + punchline + virality patterns
        from src.opus_analyzer import OpusAnalyzer
        from src.virality_db   import ViralityDB
        _opus = OpusAnalyzer(log_fn=self._log)
        _vdb  = ViralityDB()

        scored = _opus.enrich_segments(scored, video_path)
        for c in scored:
            # Audio blend: energy + excitement + punchline
            audio_s    = c.get('audio_score', 0)
            excitement = c.get('excitement', 0)
            is_punch   = c.get('is_punchline', False)
            virality_v = c.get('virality_signal', 0) / 100.0
            punch_bonus = 0.08 if is_punch else 0

            # Virality DB pattern boost
            vdb_boost, vdb_type, _ = _vdb.score_text(c.get('text', ''))
            vdb_score = max(0, min(vdb_boost / 100.0, 0.3))
            if vdb_type != 'Generic' and not c.get('dominant_type', '').startswith('🤖'):
                c['dominant_type'] = f"📊 {vdb_type}"

            # Opus-style blend:
            # 40% text/keyword + 25% audio + 15% excitement + 10% virality + 10% punchline/vdb
            c['score'] = round(
                c['score']  * 0.40 +
                audio_s     * 0.25 +
                excitement  * 0.15 +
                virality_v  * 0.10 +
                punch_bonus +
                vdb_score   * 0.10,
                3
            )

        scored.sort(key=lambda x: x['score'], reverse=True)

        _vdb_stats = _vdb.get_stats()
        if _vdb_stats["total_rated"] > 0:
            self._log(
                f"  📊 Virality DB: {_vdb_stats['total_rated']} rated, "
                f"{_vdb_stats['learned_patterns']} patterns learned",
                kind="info"
            )

        # 4c: Groq AI Scoring (re-rank dengan context LLM)
        if self.use_groq_scoring.get() and self.groq_key_var.get().strip():
            self._log_step(4, "🤖 Groq AI Scoring")
            self._set_progress(0.52, "🤖 Groq AI analyzing clips...")
            from src.ai_scorer import AIScorer
            ai_scorer = AIScorer(self.groq_key_var.get(), log_fn=self._log)
            # Proteksi AI Full Context clips dari pre_filter
            _ai_fc = [c for c in scored if c.get("boundary_type") == "ai_full_context"]
            _rest  = [c for c in scored if c.get("boundary_type") != "ai_full_context"]
            _rest_scored = ai_scorer.score_clips(_rest, pre_filter_ratio=0.7)
            scored = _ai_fc + _rest_scored  # AI clips selalu masuk
            scored.sort(key=lambda x: x["score"], reverse=True)

        # 4d: Groq Moment Detection — scan full transkrip dengan audio context
        if self.use_groq_moments.get():
            _mprov    = self.moment_provider.get()
            _mkey     = {
                "groq":   self.groq_key_var.get().strip(),
                "openai": self.moment_openai_key.get().strip(),
                "claude": self.moment_claude_key.get().strip(),
            }.get(_mprov, "")

            if not _mkey:
                self._log(f"⚠️ Moment Detection: key untuk {_mprov} belum diisi", kind="warning")
            else:
                _prov_label = {"groq":"Groq 🟢","openai":"OpenAI 🔵","claude":"Claude 🟣"}.get(_mprov, _mprov)
                self._log_step(4, f"🎯 Moment Detection via {_prov_label}")
                self._set_progress(0.53, f"🎯 AI ({_prov_label}) scanning transkrip + audio signals...")
                from src.groq_moment_detector import GroqMomentDetector
                _gmd = GroqMomentDetector(_mkey, provider=_mprov, log_fn=self._log)
                _gmd._language = self.lang_var.get()
                ai_moments = _gmd.detect_moments(
                    srt_path,
                    max_clips         = min(self.clips_var.get() * 3, 20),  # 3x untuk Review pool
                    min_dur           = float(self.min_dur_var.get()),
                    max_dur           = float(self.max_dur_var.get()),
                    enriched_segments = scored,
                    skip_seconds      = float(self.skip_intro_var.get()),
                )
            if ai_moments:
                ai_starts = {round(m["start"], 1) for m in ai_moments}
                scored_filtered = [
                    c for c in scored
                    if not any(abs(c.get("start", 0) - s) < 15 for s in ai_starts)
                ]
                scored = ai_moments + scored_filtered
                scored.sort(key=lambda x: x.get("score", 0), reverse=True)
                self._log(
                    f"  🎯 {len(ai_moments)} momen AI + {len(scored_filtered)} kandidat lain",
                    kind="success"
                )

        # ── Apply Feedback Calibration ───────────────────────────
        from src.feedback_loop import FeedbackLoop
        fb     = FeedbackLoop(log_fn=self._log)
        stats  = fb.get_stats()
        if stats['total'] >= 5:
            scored = fb.apply_calibration(scored)
            self._log(f"  🎓 Feedback calibration applied ({stats['total']} ratings, {stats['accuracy']} accuracy)", kind="info")

        self._log(f"Top score: {scored[0]['score']:.2f} | Hook: {scored[0].get('hook_score',0):.2f} | Arc: {scored[0].get('arc_score',0):.2f}", kind="success")

        if not self._running: return

        # ── STEP 4.5: AI Scoring Boost (opsional) ───────────────
        _openai_key = self.api_key_var.get().strip()
        if self.ai_mode_var.get() and self.use_ai_scoring.get() and _openai_key:
            self._log("🤖 AI scoring boost...", kind="info")
            self._set_progress(0.55, "AI scoring...")
            from src.ai_enhancer import AIEnhancer
            ai = AIEnhancer(_openai_key, self.api_provider_var.get(), self._log)
            top_n = scored[:self.clips_var.get() * 2]  # hanya score top N*2 untuk hemat API
            top_n = ai.boost_scores(top_n)
            scored = top_n + scored[self.clips_var.get() * 2:]
            scored.sort(key=lambda x: x['score'], reverse=True)
        elif self.ai_mode_var.get() and self.use_ai_scoring.get() and not _openai_key:
            self._log("  ⏭️  AI Scoring skip — pakai Groq saja (OpenAI key kosong)", kind="info")

        if not self._running: return

        # ── STEP 5: Quality Gates ───────────────────────────────
        self._log_step(5, "Quality gates filtering")
        self._set_progress(0.65, "Quality filtering...")
        # Semua clip yang dipilih AI (baik Groq Moment maupun AI Full Context)
        # BYPASS quality gates — AI sudah seleksi sendiri, jangan dibuang
        AI_TYPES = {"ai_detected", "ai_full_context"}
        ai_moments    = [c for c in scored if c.get("boundary_type") in AI_TYPES]
        keyword_clips = [c for c in scored if c.get("boundary_type") not in AI_TYPES]
        max_clips     = self.clips_var.get()

        # AI clips: ambil SEMUA (lebih banyak untuk review)
        ai_approved_all = ai_moments[:max_clips * 3]
        self._log(f"  🧠 {len(ai_approved_all)} kandidat dari AI", kind="info")

        # Algo clips: quality gate tapi ambil lebih banyak untuk pool review
        kw_all = QualityGates(
            ruthless_mode=self.mode_var.get() == "ruthless",
            max_clips=max_clips * 2,
            min_duration=float(self.min_dur_var.get()),
            max_duration=float(self.max_dur_var.get()),
        ).filter(keyword_clips) if keyword_clips else []
        self._log(f"  📊 {len(kw_all)} kandidat dari algoritma", kind="info")

        # Gabungkan SEMUA kandidat (tidak dibatasi max_clips dulu!)
        # User yang akan pilih di tab Review
        REVIEW_MULTIPLIER = 3   # tampilkan 3x lebih banyak dari yang diminta
        review_pool = (ai_approved_all + kw_all)[:max_clips * REVIEW_MULTIPLIER]
        review_pool.sort(key=lambda x: x.get("score", 0), reverse=True)

        self._log(f"Total: {len(review_pool)} kandidat ditemukan (user pilih di tab Review)", kind="success")

        if not review_pool:
            self._log("Tidak ada kandidat! Coba kurangi min score atau ganti mode.", kind="warning")
            return

        if not self._running: return

        # ── STEP 5.5: AI Hook Rewriter + Metadata (opsional) — jalankan di SEMUA kandidat ────
        _has_openai_key = bool(self.api_key_var.get().strip()) and self.ai_mode_var.get()
        _has_groq_key   = bool(self.groq_key_var.get().strip())
        if _has_openai_key or (_has_groq_key and (self.use_ai_hook.get() or self.use_ai_metadata.get())):
            self._set_progress(0.70, "AI enhancing...")
            if _has_openai_key:
                from src.ai_enhancer import AIEnhancer
                ai = AIEnhancer(self.api_key_var.get(), self.api_provider_var.get(), self._log)
                if self.use_ai_hook.get():
                    self._log("🤖 AI rewriting hooks...", kind="info")
                    review_pool = ai.rewrite_hooks(review_pool)
                if self.use_ai_metadata.get():
                    self._log("🤖 Generating titles & hashtags...", kind="info")
                    review_pool = ai.generate_metadata(review_pool)
            elif _has_groq_key:
                # Pakai Groq sebagai fallback untuk hook rewriting
                if self.use_ai_hook.get():
                    self._log("🤖 Groq rewriting hooks...", kind="info")
                    from src.groq_moment_detector import GroqMomentDetector
                    _g = GroqMomentDetector(self.groq_key_var.get(), log_fn=self._log)
                    _g._language = self.lang_var.get()
                    for clip in review_pool:
                        if clip.get("text"):
                            new_hook = _g._rewrite_hook(clip["text"][:400])
                            if new_hook:
                                clip["hook_rewritten"] = new_hook
                if self.use_ai_metadata.get():
                    self._log("🤖 Groq generating metadata...", kind="info")
                    from src.groq_moment_detector import GroqMomentDetector
                    _g = GroqMomentDetector(self.groq_key_var.get(), log_fn=self._log)
                    for clip in review_pool:
                        if clip.get("text"):
                            meta = _g._generate_metadata(clip["text"][:400])
                            if meta:
                                clip.update(meta)

        if not self._running: return

        # ── STEP 6: Tampilkan di Review Tab (user pilih dulu) ──────
        self._log_step(6, "Siap — pilih clip di tab Review")
        self._set_progress(0.90, "Menampilkan kandidat untuk review...")

        # Simpan state untuk export nanti
        self._pending_video_path = video_path
        self._pending_srt_path   = srt_path
        self._pending_output_dir = output_dir

        # Tampilkan di review tab
        self.after(0, lambda pool=review_pool: self._show_review_candidates(pool))
        self.after(200, lambda: self.tabs.set("🔍  Review Kandidat"))

        self._set_progress(1.0, "✅ Kandidat siap direview!")
        self.after(0, lambda: self._step_set_done(6))

        self._log("─" * 40, kind="divider")
        self._log(f"🔍 {len(review_pool)} kandidat siap! Pilih di tab Review Kandidat lalu klik Export.", kind="success")
        return

        # ── STEP 6.5 & 7 pindah ke _export_selected_candidates() ──
        # (kode di bawah tidak dieksekusi, tapi disimpan untuk referensi export)
        reframed_results = list([])
        for i, (clip, path) in enumerate(zip([], [])):
            if not path or not self._running: continue
            p = Path(path)

            # Auto Reframe dihapus (tidak akurat)
            if False and self.use_auto_reframe.get():
                self._set_progress(0.82, f"Reframing clip {i+1} (face tracking)...")
                self._log(f"📐 Auto-reframe clip {i+1} — tracking pembicara...", kind="info")
                from src.face_detector import FaceTracker
                ft      = FaceTracker(log_fn=self._log)
                rf_path = p.parent / f"{p.stem}_9x16{p.suffix}"
                if ft.reframe(p, rf_path):
                    clip['reframed_file'] = str(rf_path)

            # Burn Subtitles — skip kalau Karaoke Mode aktif (avoid double subtitle)
            if self.use_burn_subtitles.get() and not self.use_karaoke_mode.get():
                self._set_progress(0.86, f"Burning subtitles clip {i+1}...")
                srt_clip = p.parent / f"{p.stem}.srt"
                if srt_clip.exists():
                    from src.subtitle_renderer import SubtitleRenderer
                    sr       = SubtitleRenderer(log_fn=self._log)
                    style    = getattr(self, 'sub_style_var', None)
                    style    = style.get() if style else "tiktok_bold"
                    # Ambil nilai dari slider
                    try:
                        _fontsize = int(self._fs_entry.get())
                    except:
                        _fontsize = self.sub_fontsize_var.get()
                    try:
                        _margin_v = int(self._mv_entry.get())
                    except:
                        _margin_v = self.sub_margin_var.get()
                    sub_path = p.parent / f"{p.stem}_captioned{p.suffix}"
                    sr.burn(p, srt_clip, sub_path, style=style,
                        highlight_mode=self.sub_highlight_var.get(),
                        speaker_colors=self.sub_speaker_color.get(),
                        fontsize_override=_fontsize,
                        margin_v_override=_margin_v)
                    if sub_path.exists():
                        clip['captioned_file'] = str(sub_path)

            # Karaoke Mode — gantikan subtitle biasa kalau aktif
            if self.use_karaoke_mode.get():
                self._set_progress(0.88, f"Karaoke render clip {i+1}...")
                srt_clip = p.parent / f"{p.stem}.srt"
                if srt_clip.exists():
                    try:
                        from src.karaoke_renderer import KaraokeRenderer
                        kr = KaraokeRenderer(log_fn=self._log)
                        if kr.available():
                            kar_out = p.parent / f"{p.stem}_karaoke{p.suffix}"
                            video_src = Path(clip.get('captioned_file', str(p)))
                            # Pakai slider posisi yang sama dengan burn subtitle
                            try:
                                _kar_margin = int(self._mv_entry.get())
                            except:
                                _kar_margin = self.sub_margin_var.get()
                            try:
                                _kar_fontsize = int(self._fs_entry.get())
                            except:
                                _kar_fontsize = self.sub_fontsize_var.get()
                            ok = kr.render(
                                video_path    = video_src,
                                srt_path      = srt_clip,
                                output_path   = kar_out,
                                style_name    = self.karaoke_style_var.get(),
                                margin_v_px   = _kar_margin,
                                font_size_px  = _kar_fontsize,
                                language      = self.lang_var.get(),
                            )
                            if ok and kar_out.exists():
                                clip['karaoke_file'] = str(kar_out)
                                self._log(f"  🎤 Karaoke: {kar_out.name}", kind="success")
                        else:
                            self._log("  ⚠️  Pillow tidak ada — pip install Pillow", kind="warning")
                    except Exception as _ke:
                        self._log(f"  ❌ Karaoke error: {_ke}", kind="error")
                else:
                    self._log("  ⚠️  SRT clip tidak ditemukan, skip karaoke", kind="warning")

            # Auto Thumbnail
            if self.use_thumbnail.get():
                self._set_progress(0.90, f"Generating thumbnail {i+1}...")
                from src.thumbnail_generator import ThumbnailGenerator
                tg = ThumbnailGenerator(log_fn=self._log)
                hook_text = (clip.get('ai_hooks', [None])[0]
                             or clip.get('hook_preview', clip['text'][:60]))
                thumb_path = p.parent / f"{p.stem}_thumb.jpg"
                tg.generate(p, hook_text, thumb_path)
                clip['thumbnail_file'] = str(thumb_path)

        self._set_progress(1.0, "✅ Selesai!")
        self.after(0, lambda: self._step_set_done(6))
        self.after(0, lambda: self._show_results(approved))

        self._log("─" * 40, kind="divider")
        self._log(f"SELESAI! {len(approved)} clips dibuat di {output_dir}", kind="success")
        ai_note = " + AI enhanced" if self.ai_mode_var.get() else ""
        self._log(f"Mode: {'Ruthless' if self.mode_var.get()=='ruthless' else 'Normal'}{ai_note}", kind="detail")

        self.after(800, lambda: self.tabs.set("🎬  Hasil Clips"))

    def _stop_pipeline(self):
        self._running = False
        self._log("Pipeline dihentikan.", kind="warning")

    def _run_ai_full_context(self, segments: list, srt_path) -> list:
        """
        Arsitektur 2-fase:
        FASE 1 — AI (Llama 3.3): baca seluruh transcript, identifikasi TOPIK/AREA momen terbaik
                  dengan konteks naratif. Output: area_start, area_end (approximate), alasan.
        FASE 2 — Algoritma: di dalam setiap area yang AI tunjuk, cari boundary presisi
                  (kalimat lengkap, jeda alami, audio spike) supaya timestamp akurat.
        """
        import json, re as _re, sys
        sys.path.insert(0, '/home/claude/podcast-clipper') if '/home/claude/podcast-clipper' not in sys.path else None
        from src.srt_parser import SRTParser

        provider  = self.ai_hl_provider.get()
        min_dur   = int(self.min_dur_var.get())
        max_dur   = int(self.max_dur_var.get())
        num_clips = int(self.clips_var.get()) * 2  # minta 2x lebih banyak — user yang filter di Review

        # ── Bangun transcript dengan format timestamp presisi ────────
        # Format: [MM:SS] teks — supaya AI bisa baca waktu dengan mudah
        lines = []
        for seg in segments:
            m = int(seg['start'] // 60)
            s = int(seg['start'] % 60)
            lines.append(f"[{m:02d}:{s:02d}] {seg['text'].strip()}")
        transcript_full = "\n".join(lines)

        # Potong transcript kalau terlalu panjang — ambil awal + tengah + akhir
        # supaya AI punya gambaran keseluruhan konten
        MAX_CHARS = 20000  # Dinaikkan — Groq bisa handle 128k context
        if len(transcript_full) > MAX_CHARS:
            # Sampling lebih merata: bagi transcript jadi 5 bagian equal
            part = MAX_CHARS // 5
            total_len = len(transcript_full)
            q1 = total_len // 4
            q2 = total_len // 2
            q3 = total_len * 3 // 4
            transcript = (
                transcript_full[:part]
                + f"\n\n... [25% VIDEO] ...\n\n"
                + transcript_full[q1 - part//2 : q1 + part//2]
                + f"\n\n... [50% VIDEO] ...\n\n"
                + transcript_full[q2 - part//2 : q2 + part//2]
                + f"\n\n... [75% VIDEO] ...\n\n"
                + transcript_full[q3 - part//2 : q3 + part//2]
                + f"\n\n... [AKHIR VIDEO] ...\n\n"
                + transcript_full[-part:]
            )
        else:
            transcript = transcript_full

        total_dur_min = int(segments[-1]['end'] // 60) if segments else 0

        # ── FASE 1: PROMPT AI ─────────────────────────────────────────
        # Prompt dirancang untuk:
        # 1. Paksa AI baca timestamp dari transcript (bukan mengarang)
        # 2. Output area yang LEBIH LEBAR dari kebutuhan (algoritma yang presisikan)
        # 3. Kriteria viral Indonesia yang spesifik
        system_prompt = """Kamu adalah SENIOR VIDEO EDITOR podcast viral Indonesia dengan pengalaman 10 tahun.
Keahlianmu: menemukan momen-momen yang akan membuat penonton berhenti scroll di TikTok/Reels.

CARA KERJAMU:
- Kamu HANYA membaca timestamp yang ada di transcript. DILARANG mengarang timestamp.
- Kamu menandai AREA momen (lebih lebar dari yang dibutuhkan — editor video yang akan presisikan).
- Kamu berpikir seperti penonton awam, bukan akademisi."""

        user_prompt = f"""TRANSCRIPT PODCAST (total ~{total_dur_min} menit):
{transcript}

---
TUGASMU: Temukan {num_clips} area momen TERBAIK untuk dijadikan short video TikTok/Reels. Sengaja lebih banyak — user akan pilih sendiri yang terbaik.

KRITERIA WAJIB (urutkan dari yang paling penting):
① KONFLIK & KETEGANGAN — perdebatan, argumen, perbedaan pendapat tajam
② PENGAKUAN & VULNERABILITY — cerita personal, confess, momen jujur
③ PLOT TWIST — fakta mengejutkan, kebalikan ekspektasi, "ternyata..."
④ STATEMENT BERANI — opini kontroversial, kritik, prediksi berani  
⑤ PUNCHLINE & HUMOR — momen lucu yang build-up dengan baik
⑥ INSIGHT VIRAL — fakta/cara pandang baru yang bikin orang "ohh!"

WAJIB DIHINDARI:
✗ Basa-basi & salam pembuka
✗ Promosi produk / iklan
✗ Transisi topik tanpa payoff
✗ Penjelasan teknis membosankan tanpa emosi
✗ Momen yang belum ada setup-nya

WAJIB: Scan SELURUH durasi video — momen terbaik sering di TENGAH atau AKHIR.
WAJIB sebar pilihan secara MERATA di seluruh video — awal, tengah, akhir. Jangan cluster di satu bagian.

CARA TENTUKAN AREA:
- Lihat timestamp di transcript: format [MM:SS]
- Ambil MENIT dari timestamp yang kamu lihat langsung di teks
- area_start: MUNDUR 30-60 detik dari inti momen (untuk dapat setup)
- area_end: MAJU 30-60 detik dari akhir momen (untuk dapat payoff)
- Target durasi area: {min_dur + 60}–{max_dur + 60} detik (sengaja lebih lebar, editor yang potong)

PENTING:
- Pilih area yang TIDAK OVERLAP satu sama lain
- Setiap area harus bisa berdiri sendiri sebagai cerita lengkap
- Prioritaskan momen yang penonton BELUM bisa skip

OUTPUT — JSON array saja, tidak ada teks lain:
[
  {{
    "area_start_seconds": 245,
    "area_end_seconds": 420,
    "core_moment_seconds": 310,
    "moment_type": "konflik|pengakuan|twist|statement|punchline|insight",
    "why_viral": "Penjelasan singkat kenapa momen ini akan viral (max 100 karakter)",
    "hook_idea": "Ide hook untuk caption TikTok (max 15 kata, bahasa gaul Indonesia)"
  }}
]"""

        # ── Panggil API ────────────────────────────────────────────────
        self._log("  📡 Mengirim transcript ke AI...", kind="info")
        raw = ""

        if provider == "groq":
            import urllib.request as _ur, json as _json2
            key = self.groq_key_var.get().strip()
            if not key:
                raise ValueError("Groq API key belum diisi di panel Groq")
            _payload = json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt}
                ],
                "temperature": 0.4,
                "max_tokens": 3000,
            }).encode("utf-8")
            _req = _ur.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=_payload,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type":  "application/json",
                    "User-Agent":    "curl/8.5.0",
                    "Accept":        "*/*",
                },
                method="POST"
            )
            with _ur.urlopen(_req, timeout=60) as _resp:
                _data = _json2.loads(_resp.read().decode("utf-8"))
            raw = _data["choices"][0]["message"]["content"]
            tok_in  = _data.get("usage", {}).get("prompt_tokens", 0)
            tok_out = _data.get("usage", {}).get("completion_tokens", 0)
            self._log(f"  📊 Token: {tok_in} in / {tok_out} out", kind="detail")

        elif provider == "openai":
            import urllib.request as _ur, json as _json2
            key = self.openai_key_var.get().strip()
            if not key:
                raise ValueError("OpenAI key belum diisi")
            _payload2 = json.dumps({
                "model": "gpt-4o",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt}
                ],
                "temperature": 0.4, "max_tokens": 3000,
            }).encode("utf-8")
            _req2 = _ur.Request(
                "https://api.openai.com/v1/chat/completions",
                data=_payload2,
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type":  "application/json",
                    "User-Agent":    "curl/8.5.0",
                },
                method="POST"
            )
            with _ur.urlopen(_req2, timeout=60) as _r2:
                _d2 = _json2.loads(_r2.read().decode("utf-8"))
            raw = _d2["choices"][0]["message"]["content"]
            tok_in  = _d2.get("usage", {}).get("prompt_tokens", 0)
            tok_out = _d2.get("usage", {}).get("completion_tokens", 0)
            self._log(f"  📊 OpenAI token: {tok_in} in / {tok_out} out", kind="detail")

        elif provider == "claude":
            import urllib.request as _ur, json as _json2
            key = self.claude_key_var.get().strip()
            if not key:
                raise ValueError("Claude key belum diisi")
            _payload3 = json.dumps({
                "model":      "claude-sonnet-4-6",
                "max_tokens": 3000,
                "system":     system_prompt,
                "messages":   [{"role": "user", "content": user_prompt}],
            }).encode("utf-8")
            _req3 = _ur.Request(
                "https://api.anthropic.com/v1/messages",
                data=_payload3,
                headers={
                    "x-api-key":         key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type":      "application/json",
                    "User-Agent":        "curl/8.5.0",
                },
                method="POST"
            )
            with _ur.urlopen(_req3, timeout=60) as _r3:
                _d3 = _json2.loads(_r3.read().decode("utf-8"))
            raw = _d3["content"][0]["text"]
            tok_in  = _d3.get("usage", {}).get("input_tokens", 0)
            tok_out = _d3.get("usage", {}).get("output_tokens", 0)
            self._log(f"  📊 Claude token: {tok_in} in / {tok_out} out", kind="detail")
        else:
            raise ValueError(f"Provider tidak dikenal: {provider}")

        # ── Parse response AI ─────────────────────────────────────────
        self._log("  🔍 Parsing hasil AI...", kind="info")
        raw_clean = _re.sub(r"```json|```", "", raw).strip()

        # Handle kalau AI wrap dalam object {"clips": [...]}
        parsed = json.loads(raw_clean)
        if isinstance(parsed, dict):
            # Ambil array pertama yang ditemukan
            for v in parsed.values():
                if isinstance(v, list):
                    picks = v
                    break
            else:
                picks = [parsed]
        else:
            picks = parsed

        self._log(f"  🧠 AI mengidentifikasi {len(picks)} area momen", kind="success")
        for i, p in enumerate(picks):
            self._log(
                f"  #{i+1} [{int(p.get('area_start_seconds',0))//60:02d}:"
                f"{int(p.get('area_start_seconds',0))%60:02d}] "
                f"{p.get('moment_type','?')} — {p.get('why_viral','')[:60]}",
                kind="detail"
            )

        # ── FASE 2: ALGORITMA PRESISIKAN TIMESTAMP ───────────────────
        # Untuk setiap area yang AI tunjuk:
        # 1. Ambil segments dalam area tersebut (+buffer)
        # 2. Jalankan ClipSelector hanya di area itu
        # 3. Ambil kandidat terbaik dari area itu
        self._log("  📐 Algoritma mencari boundary presisi...", kind="info")
        from src.clip_selector import ClipSelector
        from src.srt_parser import SRTParser

        parser     = SRTParser()
        candidates = []
        used_areas = []  # cegah overlap

        for pick in picks:
            area_start  = float(pick.get("area_start_seconds", 0))
            area_end    = float(pick.get("area_end_seconds", area_start + max_dur + 60))
            core_moment = float(pick.get("core_moment_seconds", (area_start + area_end) / 2))
            why_viral   = pick.get("why_viral", "")
            hook_idea   = pick.get("hook_idea", "")
            mtype       = pick.get("moment_type", "statement")

            # Cek overlap dengan area sebelumnya
            overlap = False
            for used_s, used_e in used_areas:
                if area_start < used_e and area_end > used_s:
                    overlap = True
                    break
            if overlap:
                self._log(f"  ⚠️ Area [{int(area_start//60):02d}:{int(area_start%60):02d}] overlap, skip", kind="warning")
                continue

            # Ambil segments dalam area + buffer
            buffer   = 30
            area_segs = [s for s in segments
                         if s['end'] >= area_start - buffer
                         and s['start'] <= area_end + buffer]

            if not area_segs:
                self._log(f"  ⚠️ Tidak ada segment di area [{int(area_start//60):02d}:{int(area_start%60):02d}]", kind="warning")
                continue

            # Jalankan ClipSelector di area ini
            cs = ClipSelector(min_duration=min_dur, max_duration=max_dur)
            area_candidates = cs.find_candidates(area_segs)

            if area_candidates:
                # Pilih kandidat yang paling dekat core_moment
                best = min(area_candidates,
                           key=lambda c: abs((c['start'] + c['end']) / 2 - core_moment))
                
                # Inject info dari AI
                best['why_viral']    = why_viral
                best['hook_text']    = hook_idea
                best['moment_type']  = mtype
                best['ai_pick']      = True
                best['boundary_type'] = "ai_full_context"
                best['dominant_type'] = f"🧠 AI·{mtype[:8]}"
                best['score']        = best.get('score', 0.5) + 0.3  # boost skor

                # Validasi durasi
                if min_dur <= best['duration'] <= max_dur * 1.15:
                    candidates.append(best)
                    used_areas.append((best['start'], best['end']))
                    self._log(
                        f"  ✅ #{len(candidates)} [{best['start_time']} → {best['end_time']}]"
                        f" {best['duration']:.0f}s — {why_viral[:50]}",
                        kind="success"
                    )
                else:
                    self._log(
                        f"  ⚠️ Kandidat {best['duration']:.0f}s di luar range {min_dur}-{max_dur}s",
                        kind="warning"
                    )
            else:
                # Fallback: kalau ClipSelector tidak dapat kandidat, buat dari area_segs langsung
                if area_segs:
                    # Cari kalimat lengkap di sekitar core_moment
                    # Start: cari awal kalimat sebelum core_moment - min_dur
                    target_start = max(area_segs[0]['start'], core_moment - min_dur * 0.7)
                    target_end   = target_start + min_dur + (max_dur - min_dur) * 0.5

                    clip_segs = [s for s in area_segs
                                 if s['start'] >= target_start - 5
                                 and s['end'] <= target_end + 5]

                    if clip_segs and len(clip_segs) >= 3:
                        actual_start = clip_segs[0]['start']
                        actual_end   = clip_segs[-1]['end']
                        dur          = actual_end - actual_start
                        text         = " ".join(s['text'].strip() for s in clip_segs)

                        if min_dur <= dur <= max_dur * 1.2:
                            fb_cand = {
                                'start':            actual_start,
                                'end':              actual_end,
                                'start_time':       parser._seconds_to_time(actual_start),
                                'end_time':         parser._seconds_to_time(actual_end),
                                'duration':         dur,
                                'duration_seconds': int(dur),
                                'text':             text,
                                'word_count':       len(text.split()),
                                'audio_score':      0.6,
                                'excitement':       0.6,
                                'score':            0.65,
                                'virality_pct':     0.7,
                                'hook_score':       0.7,
                                'arc_score':        0.7,
                                'is_punchline':     False,
                                'has_hook':         True,
                                'has_conclusion':   True,
                                'hook_text':        hook_idea,
                                'why_viral':        why_viral,
                                'moment_type':      mtype,
                                'ai_pick':          True,
                                'boundary_type':    "ai_full_context",
                                'dominant_type':    f"🧠 AI·{mtype[:8]}",
                                'segment_start_idx': 0,
                                'segment_end_idx':   0,
                            }
                            candidates.append(fb_cand)
                            used_areas.append((actual_start, actual_end))
                            self._log(
                                f"  ✅ #{len(candidates)} [fallback] {dur:.0f}s — {why_viral[:50]}",
                                kind="success"
                            )

        return candidates

    def _stop_pipeline(self):
        self._running = False
        self._log("Pipeline dihentikan.", kind="warning")

    def _pipeline_done(self):
        self._running = False
        self._active_step = None
        if self._spinner_job:
            self.after_cancel(self._spinner_job)
            self._spinner_job = None
        self.run_btn.configure(state="normal", text="▶  PROSES SEKARANG")
        self.stop_btn.configure(state="disabled")
        # Reset YT progress bar
        try:
            self.yt_progress_bar.set(0)
        except:
            pass
        # Tampilkan tombol "Proses Video Baru" di log area
        self.after(0, self._show_new_video_button)

    def _show_new_video_button(self):
        """Tampilkan banner + tombol reset untuk proses video berikutnya."""
        try:
            banner = ctk.CTkFrame(self.log_scroll, fg_color="#0f172a", corner_radius=10)
            banner.pack(fill="x", padx=4, pady=(12, 4))
            ctk.CTkLabel(banner, text="✅  Selesai! Mau proses video lain?",
                         font=("Inter", 12, "bold"), text_color="#34d399").pack(pady=(10, 4))
            btn_row = ctk.CTkFrame(banner, fg_color="transparent")
            btn_row.pack(pady=(0, 10))
            ctk.CTkButton(btn_row, text="🎬  Proses Video Baru",
                          font=("Inter", 12, "bold"),
                          fg_color="#7c3aed", hover_color="#6d28d9",
                          width=180, height=36,
                          command=self._reset_for_new_video).pack(side="left", padx=6)
            ctk.CTkButton(btn_row, text="📂  Buka Folder Output",
                          font=("Inter", 11),
                          fg_color="#1e3a5f", hover_color="#1e40af",
                          width=160, height=36,
                          command=self._open_output_folder).pack(side="left", padx=6)
            # Scroll ke bawah supaya tombol terlihat
            self.log_scroll._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def _open_output_folder(self):
        import os, sys
        folder = self.output_path.get()
        if folder and Path(folder).exists():
            if sys.platform == "win32":
                os.startfile(folder)
            elif sys.platform == "darwin":
                import subprocess; subprocess.run(["open", folder])
            else:
                import subprocess; subprocess.run(["xdg-open", folder])

    def _reset_for_new_video(self):
        """Reset UI untuk memproses video berikutnya tanpa restart."""
        # Clear log & results
        self._clear_log()
        self._clear_results()
        # Reset step bar
        self._reset_step_bar()
        # Reset progress
        self.progress_bar.set(0)
        self.progress_label.configure(text="Siap memproses...")
        # Reset video path kalau mode file
        if self.transcription_mode.get() != "youtube":
            self.video_path.set("")
            try: self.video_label.configure(text="Belum ada file dipilih")
            except: pass
        # Reset YT URL kalau mode youtube
        if self.transcription_mode.get() == "youtube":
            self.yt_url.set("")
            try:
                self.yt_status.configure(text="", text_color="#94a3b8")
                self.yt_info_label.configure(text="")
                self.yt_progress_bar.set(0)
            except: pass
        # Switch ke tab Log
        try: self.tab_view.set("📋 Log")
        except: pass
        self._log("🎬 Siap proses video baru!", kind="success")
        self._log("Pilih file / masukkan URL YouTube, lalu klik ▶ PROSES SEKARANG", kind="info")

    # ═══════════════════════════════════════════════════════════
    # LOG & RESULTS
    # ═══════════════════════════════════════════════════════════

    def _log(self, text: str, kind: str = "info"):
        """
        kind: 'step' | 'success' | 'warning' | 'error' | 'info' | 'detail' | 'divider'
        Auto-detect kind dari prefix teks jika tidak disebutkan.
        """
        # Bersihkan ANSI escape codes dari yt-dlp / ffmpeg
        import re as _re
        text = _re.sub(r'\x1b\[[0-9;]*[mK]', '', str(text)).strip()
        if not text:
            return
        # Auto-detect dari prefix
        if kind == "info":
            t = text.strip()
            if t.startswith("✅") or "berhasil" in t.lower() or "loaded" in t.lower() or "OK" in t:
                kind = "success"
            elif t.startswith("❌") or "error" in t.lower() or "gagal" in t.lower():
                kind = "error"
            elif t.startswith("⚠️") or "warning" in t.lower() or "tunggu" in t.lower():
                kind = "warning"
            elif t.startswith("[STEP") or ("STEP" in t and "]" in t):
                kind = "step"
            elif t.startswith("🎉") or t.startswith("─"):
                kind = "divider"
            elif t.startswith("  ") or t.startswith("    "):
                kind = "detail"

        STYLE = {
            "step":    {"fg": "#1a1040", "text": "#c4b5fd", "icon": "▶", "bold": True,  "pad": 8,  "size": 12},
            "success": {"fg": "#0a2e1a", "text": "#34d399", "icon": "✓", "bold": True,  "pad": 6,  "size": 11},
            "error":   {"fg": "#2e0a0a", "text": "#f87171", "icon": "✗", "bold": True,  "pad": 6,  "size": 11},
            "warning": {"fg": "#2e1f0a", "text": "#fbbf24", "icon": "!", "bold": False, "pad": 6,  "size": 11},
            "info":    {"fg": "transparent","text":"#94a3b8","icon": "·", "bold": False, "pad": 4,  "size": 11},
            "detail":  {"fg": "transparent","text":"#4a5568","icon": " ", "bold": False, "pad": 2,  "size": 10},
            "divider": {"fg": "#0f0f2e",  "text": "#7c3aed", "icon": "─", "bold": True,  "pad": 6,  "size": 11},
        }
        s = STYLE.get(kind, STYLE["info"])

        def _do():
            row = ctk.CTkFrame(self.log_scroll,
                               fg_color=s["fg"],
                               corner_radius=6)
            row.pack(fill="x", padx=4, pady=1)

            # Icon badge
            ctk.CTkLabel(row, text=s["icon"],
                         font=("Inter", s["size"], "bold" if s["bold"] else "normal"),
                         text_color=s["text"],
                         width=20, fg_color="transparent").pack(side="left", padx=(8, 4), pady=s["pad"])

            # Text
            display = text.strip().lstrip("✅❌⚠️🎤🎙️📝🔍📊🚪✂️🎉📁⏳💡🌐·▶✓✗!")
            ctk.CTkLabel(row, text=display.strip(),
                         font=("Inter", s["size"], "bold" if s["bold"] else "normal"),
                         text_color=s["text"],
                         anchor="w", justify="left",
                         wraplength=480).pack(side="left", fill="x", expand=True,
                                              padx=(0, 8), pady=s["pad"])

            # Scroll ke bawah
            self.log_scroll._parent_canvas.yview_moveto(1.0)

        self.after(0, _do)

    def _log_step(self, num: int, text: str):
        """Log step header + update step card ke active"""
        self._log(f"[STEP {num}] {text}", kind="step")
        self.after(0, lambda: self._step_set_active(num))

    def _clear_log(self):
        for w in self.log_scroll.winfo_children():
            w.destroy()
        self.after(0, self._reset_step_bar)

    def _set_progress(self, value: float, label: str = ""):
        def _do():
            self.progress_bar.set(value)
            self.progress_label.configure(text=label)
        self.after(0, _do)

    # ══════════════════════════════════════════════════════════════
    # REVIEW KANDIDAT
    # ══════════════════════════════════════════════════════════════

    def _show_review_candidates(self, candidates: list):
        """Tampilkan semua kandidat di tab Review untuk dipilih user."""
        self._review_candidates = candidates
        self._review_vars = []

        # Bersihkan scroll
        for w in self.review_scroll.winfo_children():
            w.destroy()

        if not candidates:
            ctk.CTkLabel(self.review_scroll, text="Tidak ada kandidat ditemukan.",
                         font=("Inter", 13), text_color="#64748b").pack(pady=40)
            return

        # Update label
        self.review_count_label.configure(
            text=f"{len(candidates)} kandidat ditemukan — pilih yang ingin di-export",
            text_color="#94a3b8"
        )

        # Render kartu per kandidat
        for i, clip in enumerate(candidates):
            var = tk.BooleanVar(value=True)  # default: semua tercentang
            self._review_vars.append(var)
            self._build_candidate_card(self.review_scroll, clip, i, var)

        self._update_export_btn_count()

    def _build_candidate_card(self, parent, clip: dict, idx: int, var: tk.BooleanVar):
        """Kartu kandidat — enhanced dengan score breakdown, color coding, expand text."""
        score     = clip.get("score", 0)
        is_ai     = clip.get("boundary_type") in {"ai_detected", "ai_full_context"}
        mtype     = clip.get("moment_type") or clip.get("dominant_type") or clip.get("type", "")
        why       = clip.get("why_viral", "") or clip.get("hook_text", "")
        dur       = int(clip.get("duration", clip.get("duration_seconds", 0)))
        t_start   = clip.get("start_time", "")[:8]
        t_end     = clip.get("end_time", "")[:8]
        full_text = clip.get("text", "").strip()
        text_prev = full_text[:200] + ("..." if len(full_text) > 200 else "")
        score_pct = min(int(score * 100), 100)
        audio_pct = min(int(clip.get("audio_score", 0.5) * 100), 100)
        hook_pct  = min(int(clip.get("hook_score",  0.5) * 100), 100)
        ai_title  = clip.get("ai_title", "")
        hook_rw   = clip.get("hook_rewritten", "")

        # Warna kartu berdasarkan skor
        if score_pct >= 80:
            card_color, border_color = "#0d1f12", "#14532d"
        elif score_pct >= 60:
            card_color, border_color = "#0d1a2e", "#1e3a5f"
        elif is_ai:
            card_color, border_color = "#0d1520", "#1a2a40"
        else:
            card_color, border_color = "#0d0d1a", "#1e1e3a"

        card = ctk.CTkFrame(parent, fg_color=card_color, corner_radius=10,
                            border_width=1, border_color=border_color)
        card.pack(fill="x", padx=4, pady=4)

        # ── Row 1: checkbox + rank + badge + type + timestamp ──
        row1 = ctk.CTkFrame(card, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=(8, 4))

        cb = ctk.CTkCheckBox(row1, text="", variable=var, width=24,
                             fg_color="#7c3aed", checkmark_color="white",
                             command=self._update_export_btn_count)
        cb.pack(side="left", padx=(0, 6))

        rank_color = "#fbbf24" if idx < 3 else "#475569"
        ctk.CTkLabel(row1, text=f"#{idx+1}", font=("Inter", 12, "bold"),
                     text_color=rank_color, width=30).pack(side="left")

        badge_text  = "🧠 AI" if is_ai else "⚙️ Algo"
        badge_bg    = "#0f2a40" if is_ai else "#1a0d2e"
        badge_tc    = "#38bdf8" if is_ai else "#a78bfa"
        ctk.CTkLabel(row1, text=badge_text, font=("Inter", 9, "bold"),
                     fg_color=badge_bg, text_color=badge_tc,
                     corner_radius=4, width=54).pack(side="left", padx=4)

        if mtype:
            mt_clean = str(mtype).replace("🧠 AI·","").replace("ai_","").replace("_"," ")[:16]
            ctk.CTkLabel(row1, text=mt_clean, font=("Inter", 9),
                         fg_color="#1e293b", text_color="#94a3b8",
                         corner_radius=4, padx=5).pack(side="left", padx=2)

        dur_color = "#34d399" if 45 <= dur <= 90 else "#fbbf24" if dur <= 120 else "#f87171"
        ctk.CTkLabel(row1, text=f"⏱ {t_start}→{t_end}",
                     font=("Inter", 9), text_color="#475569").pack(side="right")
        ctk.CTkLabel(row1, text=f"{dur}s",
                     font=("Inter", 10, "bold"), text_color=dur_color,
                     width=34).pack(side="right", padx=2)

        # ── Row 2: Score breakdown ──
        row2 = ctk.CTkFrame(card, fg_color="transparent")
        row2.pack(fill="x", padx=14, pady=(0, 4))

        for lbl, pct, col in [("Viral", score_pct, "#22d3ee" if is_ai else "#a78bfa"),
                               ("Audio", audio_pct, "#4ade80"),
                               ("Hook",  hook_pct,  "#fbbf24")]:
            grp = ctk.CTkFrame(row2, fg_color="transparent")
            grp.pack(side="left", padx=(0, 14))
            ctk.CTkLabel(grp, text=lbl, font=("Inter", 8), text_color="#475569").pack(side="left", padx=(0,3))
            bar_bg = ctk.CTkFrame(grp, fg_color="#1e293b", width=48, height=6, corner_radius=3)
            bar_bg.pack(side="left")
            bar_bg.pack_propagate(False)
            ctk.CTkFrame(bar_bg, fg_color=col, width=max(3, int(48*pct/100)),
                         height=6, corner_radius=3).place(x=0, y=0)
            ctk.CTkLabel(grp, text=f"{pct}%", font=("Inter", 8, "bold"),
                         text_color=col, width=28).pack(side="left")

        # ── Row 3: why_viral / ai_title ──
        display_why = ai_title or why
        if display_why:
            ctk.CTkLabel(card, text=f"  \U0001f4a1 {display_why[:120]}",
                         font=("Inter", 10, "bold"), text_color="#fbbf24",
                         anchor="w", justify="left").pack(fill="x", padx=10, pady=(0, 2))

        if hook_rw:
            ctk.CTkLabel(card, text=f"  \U0001f3a3 {hook_rw[:100]}",
                         font=("Inter", 10, "italic"), text_color="#818cf8",
                         anchor="w", justify="left").pack(fill="x", padx=10, pady=(0, 2))

        # ── Row 4: teks preview + expand ──
        if full_text:
            preview_expanded = tk.BooleanVar(value=False)
            preview_lbl = ctk.CTkLabel(card,
                             text='  "' + text_prev + '"',
                             font=("Inter", 9), text_color="#475569",
                             anchor="w", justify="left", wraplength=500)
            preview_lbl.pack(fill="x", padx=10, pady=(0, 2))

            def _do_toggle(v=preview_expanded, lbl=preview_lbl,
                           ft=full_text, prev=text_prev):
                v.set(not v.get())
                if v.get():
                    lbl.configure(text='  "' + ft + '"', text_color="#64748b")
                else:
                    lbl.configure(text='  "' + prev + '"', text_color="#475569")

            ctk.CTkButton(card, text="lihat semua \u25bc", font=("Inter", 8), height=18,
                          fg_color="transparent", hover_color="#1e293b",
                          text_color="#334155", command=_do_toggle
                          ).pack(anchor="e", padx=10, pady=(0, 8))


    def _review_select_all(self, value: bool):
        for var in self._review_vars:
            var.set(value)
        self._update_export_btn_count()

    def _review_select_top(self, n: int):
        """Centang hanya N kandidat teratas (berdasarkan urutan tampil = sudah sorted by score)."""
        for i, var in enumerate(self._review_vars):
            var.set(i < n)
        self._update_export_btn_count()

    def _review_set_progress(self, value: float, label: str = ""):
        """Update progress bar di Review tab (0.0 – 1.0). Panggil dari main thread via after()."""
        try:
            if value <= 0:
                # Sembunyikan
                self.review_progress_bar.pack_forget()
                self.review_progress_label.pack_forget()
                self.review_export_btn.configure(state="normal",
                    fg_color="#7c3aed", hover_color="#6d28d9")
            elif value >= 1.0:
                # Selesai — hijau sebentar lalu sembunyikan
                self.review_progress_bar.set(1.0)
                self.review_progress_bar.configure(progress_color="#22c55e")
                self.review_progress_label.configure(
                    text="✅ " + label, text_color="#22c55e")
                self.after(2500, lambda: self._review_set_progress(0))
            else:
                # Update nilai
                if not self.review_progress_bar.winfo_ismapped():
                    self.review_progress_bar.pack(fill="x", padx=12, pady=(0, 2))
                    self.review_progress_label.pack(anchor="center", pady=(0, 6))
                self.review_progress_bar.set(value)
                self.review_progress_bar.configure(progress_color="#7c3aed")
                self.review_progress_label.configure(
                    text=label, text_color="#94a3b8")
        except Exception:
            pass

    def _review_sort(self, sort_by: str):
        if not self._review_candidates:
            return
        if sort_by == "score":
            self._review_candidates.sort(key=lambda c: c.get("score", 0), reverse=True)
        elif sort_by == "timestamp":
            self._review_candidates.sort(key=lambda c: c.get("start", 0))
        elif sort_by == "durasi":
            self._review_candidates.sort(key=lambda c: c.get("duration", 0), reverse=True)
        elif sort_by == "AI dulu":
            self._review_candidates.sort(
                key=lambda c: (0 if c.get("boundary_type") in {"ai_detected","ai_full_context"} else 1,
                               -c.get("score", 0)))
        # Re-render
        selected_indices = {i for i, v in enumerate(self._review_vars) if v.get()}
        self._show_review_candidates(self._review_candidates)
        # Restore selections after re-render (by index mapping — reset to all-on after sort)
        # Simple: keep all checked after sort
        for v in self._review_vars:
            v.set(True)
        self._update_export_btn_count()

    def _update_export_btn_count(self):
        count = sum(1 for v in self._review_vars if v.get())
        self.review_export_btn.configure(
            text=f"✂️  Export {count} Clip Yang Dipilih",
            fg_color="#7c3aed" if count > 0 else "#374151",
            hover_color="#6d28d9" if count > 0 else "#374151",
        )

    def _export_selected_candidates(self):
        """Export hanya kandidat yang dicentang user."""
        if not self._review_candidates or not self._review_vars:
            self._log("Tidak ada kandidat — jalankan pipeline dulu.", kind="warning")
            return

        selected = [c for c, v in zip(self._review_candidates, self._review_vars) if v.get()]
        if not selected:
            self._log("Tidak ada clip yang dipilih!", kind="warning")
            return

        if not self._pending_video_path or not Path(self._pending_video_path).exists():
            self._log("❌ Video path tidak valid — jalankan pipeline ulang.", kind="error")
            return

        self._log(f"✂️ Export {len(selected)} clip yang dipilih...", kind="info")
        n_total = len(selected)

        # Tampilkan progress di Review tab — tidak pindah ke Log
        self.review_export_btn.configure(state="disabled",
            fg_color="#374151", hover_color="#374151",
            text=f"⏳  Mengexport {n_total} clip...")
        self.after(0, lambda: self._review_set_progress(0.02, f"Memulai export {n_total} clip..."))

        def _do_export():
            try:
                from src.exporter import Exporter
                exporter = Exporter(output_dir=self._pending_output_dir)

                # Patch exporter biar bisa update progress per clip
                done_count = [0]
                orig_cut = exporter._cut_clip.__func__ if hasattr(exporter._cut_clip, '__func__') else None

                results  = exporter.export_all(
                    self._pending_video_path, selected,
                    source_srt=self._pending_srt_path
                )
                for i, (clip, path) in enumerate(zip(selected, results)):
                    if path:
                        clip["output_file"]  = path
                        clip["text_preview"] = clip.get("text", "")[:200]
                        self._log(Path(path).name, kind="success")
                    pct = 0.05 + 0.55 * (i + 1) / n_total
                    self.after(0, lambda p=pct, ii=i: self._review_set_progress(
                        p, f"Cut clip {ii+1}/{n_total}..."))

                # Post-processing (subtitle, karaoke, thumbnail)
                self._set_progress(0.80, "Post-processing...")
                for i, (clip, path) in enumerate(zip(selected, results)):
                    if not path or not self._running:
                        continue
                    p = Path(path)
                    video_src = p

                    # ── Burn Subtitle ──
                    if self.use_burn_subtitles.get() and not self.use_karaoke_mode.get():
                        try:
                            srt_clip = p.with_suffix(".srt")
                            if srt_clip.exists():
                                from src.subtitle_renderer import SubtitleRenderer
                                sr = SubtitleRenderer(log_fn=self._log)
                                try:
                                    _fontsize = int(self._fs_entry.get())
                                except:
                                    _fontsize = self.sub_fontsize_var.get()
                                try:
                                    _margin_v = int(self._mv_entry.get())
                                except:
                                    _margin_v = self.sub_margin_var.get()
                                cap_out = p.parent / (p.stem + "_captioned.mp4")
                                ok = sr.burn(
                                    video_path  = p,
                                    srt_path    = srt_clip,
                                    output_path = cap_out,
                                    style       = self.sub_style_var.get(),
                                    highlight   = self.sub_highlight_var.get(),
                                    margin_v    = _margin_v,
                                    font_size   = _fontsize,
                                )
                                if ok and cap_out.exists():
                                    clip["captioned_file"] = str(cap_out)
                                    video_src = cap_out
                                    self._log(f"  💬 Subtitle: {cap_out.name}", kind="success")
                        except Exception as _se:
                            self._log(f"  ❌ Subtitle error: {_se}", kind="error")

                    # ── Karaoke Mode ──
                    if self.use_karaoke_mode.get():
                        try:
                            srt_clip = p.with_suffix(".srt")
                            if srt_clip.exists():
                                from src.karaoke_renderer import KaraokeRenderer
                                kr = KaraokeRenderer(log_fn=self._log)
                                if kr.available():
                                    kar_out = p.parent / (p.stem + "_karaoke.mp4")
                                    try:
                                        _kar_margin  = int(self._mv_entry.get())
                                    except:
                                        _kar_margin  = self.sub_margin_var.get()
                                    try:
                                        _kar_fontsize = int(self._fs_entry.get())
                                    except:
                                        _kar_fontsize = self.sub_fontsize_var.get()
                                    ok = kr.render(
                                        video_path    = video_src,
                                        srt_path      = srt_clip,
                                        output_path   = kar_out,
                                        style_name    = self.karaoke_style_var.get(),
                                        margin_v_px   = _kar_margin,
                                        font_size_px  = _kar_fontsize,
                                        language      = self.lang_var.get(),
                                    )
                                    if ok and kar_out.exists():
                                        clip["karaoke_file"] = str(kar_out)
                                        self._log(f"  🎤 Karaoke: {kar_out.name}", kind="success")
                        except Exception as _ke:
                            self._log(f"  ❌ Karaoke error: {_ke}", kind="error")

                    # ── Thumbnail ──
                    if self.use_thumbnail.get():
                        try:
                            from src.thumbnail_generator import ThumbnailGenerator
                            tg = ThumbnailGenerator(log_fn=self._log)
                            hook_text  = clip.get("hook_rewritten") or clip.get("hook_text", "")
                            thumb_path = p.parent / (p.stem + "_thumb.jpg")
                            tg.generate(p, hook_text, thumb_path)
                            clip["thumbnail_file"] = str(thumb_path)
                        except Exception as _te:
                            self._log(f"  ❌ Thumbnail error: {_te}", kind="error")

                    _pp_pct = 0.60 + 0.35 * (i + 1) / len(selected)
                    self._set_progress(0.80 + 0.18 * (i + 1) / len(selected),
                                       f"Post-processing {i+1}/{len(selected)}...")
                    self.after(0, lambda p=_pp_pct, ii=i, n=len(selected):
                               self._review_set_progress(p, f"Subtitle/Karaoke {ii+1}/{n}..."))

                self._set_progress(1.0, "✅ Export selesai!")
                self._log(f"✅ {len(selected)} clip berhasil di-export!", kind="success")
                self._log(f"📁 Lokasi: {self._pending_output_dir}", kind="detail")
                # Update Review tab — progress selesai, re-enable btn
                self.after(0, lambda n=len(selected): self._review_set_progress(
                    1.0, f"{n} clip selesai di-export!"))
                self.after(0, lambda n=len(selected): self.review_export_btn.configure(
                    state="normal", fg_color="#7c3aed", hover_color="#6d28d9",
                    text=f"✅  {n} Clip Berhasil Di-Export"))
                self.after(0, lambda: self._show_results(selected))
                self.after(600, lambda: self.tabs.set("🎬  Hasil Clips"))

            except Exception as e:
                import traceback
                self._log(f"❌ Export error: {e}", kind="error")
                self._log(traceback.format_exc()[:300], kind="detail")
                self.after(0, lambda: self._review_set_progress(0))
                self.after(0, lambda n=len(selected): self.review_export_btn.configure(
                    state="normal", fg_color="#7c3aed", hover_color="#6d28d9",
                    text=f"✂️  Export Clip Yang Dipilih"))

        import threading
        threading.Thread(target=_do_export, daemon=True).start()

    def _show_results(self, clips: list):
        self._clear_results()

        if not clips:
            self.no_result_label = ctk.CTkLabel(
                self.results_scroll,
                text="Tidak ada clip yang lolos quality gate.",
                font=("Inter", 13), text_color="#64748b"
            )
            self.no_result_label.pack(pady=40)
            return

        # Header
        ctk.CTkLabel(self.results_scroll,
                     text=f"🎬  {len(clips)} Clips Berhasil Dibuat",
                     font=("Inter", 15, "bold"),
                     text_color="#22d3ee").pack(anchor="w", padx=8, pady=(8, 12))

        for i, clip in enumerate(clips, 1):
            card = ClipCard(self.results_scroll, clip, i)
            card.pack(fill="x", padx=4, pady=6)

    def _clear_results(self):
        for widget in self.results_scroll.winfo_children():
            widget.destroy()


# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import traceback
    try:
        app = PodcastClipperApp()
        app.mainloop()
    except Exception as e:
        # Kalau GUI crash, tampilkan error di window kecil & simpan ke file
        error_msg = traceback.format_exc()
        
        # Simpan ke log file biar bisa dibaca
        log_file = Path(__file__).parent / "crash_log.txt"
        with open(log_file, "w") as f:
            f.write(error_msg)

        # Coba tampilkan via tkinter fallback
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Podcast Clipper - ERROR",
                f"App crash!\n\n{str(e)}\n\nDetail tersimpan di:\n{log_file}"
            )
            root.destroy()
        except:
            # Last resort: print ke console
            print("\n" + "="*60)
            print("CRASH LOG:")
            print(error_msg)
            print(f"\nLog saved to: {log_file}")
            print("="*60)
            input("\nTekan Enter untuk keluar...")