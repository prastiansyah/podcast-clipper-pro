"""
Diagnosa error Podcast Clipper
Jalankan: py -3.11 diagnose.py
"""
import os, sys
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

print(f"Python: {sys.version}")
print(f"Path:   {sys.executable}")
print()

errors = []

print("[1] Testing customtkinter...", end=" ", flush=True)
try:
    import customtkinter
    print(f"OK (v{customtkinter.__version__})")
except Exception as e:
    print(f"FAIL: {e}"); errors.append("customtkinter")

print("[2] Testing torch (PyTorch)...", end=" ", flush=True)
try:
    import torch
    print(f"OK (v{torch.__version__})")
except Exception as e:
    print(f"FAIL: {e}"); errors.append("torch")

print("[3] Testing openai-whisper...", end=" ", flush=True)
try:
    import whisper
    print("OK")
except Exception as e:
    print(f"FAIL: {e}"); errors.append("whisper")

print("[4] Loading whisper model 'tiny'...", end=" ", flush=True)
try:
    import whisper
    model = whisper.load_model("tiny")
    print("OK!")
except Exception as e:
    print(f"FAIL: {e}"); errors.append("model-load")

print("[5] Testing tkinter...", end=" ", flush=True)
try:
    import tkinter as tk
    r = tk.Tk(); r.withdraw(); r.destroy()
    print("OK")
except Exception as e:
    print(f"FAIL: {e}"); errors.append("tkinter")

print()
print("="*50)
if not errors:
    print("✅ Semua OK! Jalankan: RUN_GUI.bat")
else:
    print(f"❌ Gagal: {', '.join(errors)}")
    if "torch" in errors or "whisper" in errors:
        print("\nFIX — jalankan di CMD:")
        print("  py -3.11 -m pip install openai-whisper")
print("="*50)
input("\nTekan Enter untuk keluar...")
