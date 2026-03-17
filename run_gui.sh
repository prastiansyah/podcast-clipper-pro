#!/bin/bash
echo "======================================="
echo "  🎙️  Podcast Clipper - Loading..."
echo "======================================="

# Install jika belum ada
pip install customtkinter openai-whisper -q

# Run
python3 gui.py
