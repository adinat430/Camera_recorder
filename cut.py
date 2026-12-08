import os
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FFMPEG_PATH = os.path.join(BASE_DIR, "ffmpeg.exe")

# Укажите исходный часовой файл, время начала внутри этого файла и длительность
INPUT_FILE = r"C:\camera_archive\2026-12-08\2026-12-08_14-00-00.mp4"
START_OFFSET = "00:15:30"   # Через сколько от начала часа начался этап (например, 14:15:30 -> 00:15:30)
DURATION = "00:05:00"       # Сколько длился этап (например, 5 минут)
OUTPUT_FILE = r"C:\camera_clips\etap_1.mp4"

os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

cmd = [
    FFMPEG_PATH, "-y",
    "-ss", START_OFFSET,
    "-i", INPUT_FILE,
    "-t", DURATION,
    "-c", "copy",
    OUTPUT_FILE,
]

subprocess.run(cmd, check=True)
print("Готово! Файл сохранён:", OUTPUT_FILE)