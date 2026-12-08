import os
import subprocess
import time
from datetime import datetime, time as dt_time

# 1. Настройки камеры
CAMERA_IP = "192.168.0.229"
CAMERA_USER = "admin"
CAMERA_PASS = "Nano123@@"  # Safety Code с нижней наклейки камеры
RTSP_URL = f"rtsp://{CAMERA_USER}:{CAMERA_PASS}@{CAMERA_IP}:554/cam/realmonitor?channel=1&subtype=0"

# 2. Рабочее расписание (с 08:00 до 20:00)
WORK_START = dt_time(8, 0)
WORK_END = dt_time(20, 0)

# 3. Настройки архива
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FFMPEG_PATH = os.path.join(BASE_DIR, "ffmpeg.exe")
ARCHIVE_DIR = r"C:\camera_archive"
SEGMENT_SECONDS = 3600  # 1 час = 3600 секунд


def is_work_time() -> bool:
    now = datetime.now().time()
    return WORK_START <= now < WORK_END


def run_recorder():
    while True:
        if not is_work_time():
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Нерабочее время (ожидание 08:00–20:00)...")
            time.sleep(60)
            continue

        # Считаем, сколько секунд осталось до 20:00, чтобы ровно в 20:00 завершить файл
        now = datetime.now()
        end_dt = now.replace(hour=WORK_END.hour, minute=WORK_END.minute, second=0, microsecond=0)
        seconds_left = int((end_dt - now).total_seconds())
        if seconds_left <= 0:
            continue

        today_folder = os.path.join(ARCHIVE_DIR, now.strftime("%Y-%m-%d"))
        os.makedirs(today_folder, exist_ok=True)
        output_pattern = os.path.join(today_folder, "%Y-%m-%d_%H-%M-%S.mp4")

        cmd = [
            FFMPEG_PATH,
            "-hide_banner",
            "-loglevel", "warning",
            "-rtsp_transport", "tcp",
            "-timeout", "5000000",
            "-t", str(seconds_left),       # Автоматическая остановка ровно в 20:00
            "-i", RTSP_URL,
            "-c", "copy",
            "-f", "segment",
            "-segment_time", str(SEGMENT_SECONDS),
            "-segment_atclocktime", "1",    # Резать по ровным часам (08:00, 09:00, 10:00...)
            "-reset_timestamps", "1",
            "-strftime", "1",
            output_pattern,
        ]

        print(f"[{now.strftime('%H:%M:%S')}] Идёт запись в {today_folder} (файлы по 1 часу)...")
        subprocess.run(cmd)
        time.sleep(5)


if __name__ == "__main__":
    run_recorder()