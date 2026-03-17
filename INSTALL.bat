@echo off
echo ============================================
echo   Podcast Clipper Pro - Install Dependencies
echo ============================================
echo.

echo [1/3] Install CORE (WAJIB)...
py -3.11 -m pip install openai-whisper customtkinter numpy
echo.

echo [2/3] Install FITUR TAMBAHAN (Opsional)...
echo   - Pillow untuk Auto Thumbnail
echo   - librosa + soundfile untuk Audio Analysis  
echo   - mediapipe + opencv-python untuk Auto Reframe 9:16
py -3.11 -m pip install Pillow librosa soundfile mediapipe opencv-python
echo.

echo [3/3] Selesai! Semua fitur aktif.
echo Jalankan: py -3.11 gui.py
echo.
pause
