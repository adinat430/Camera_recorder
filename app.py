import os
import subprocess
import threading
import time
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

# ================= НАСТРОЙКИ =================
CAMERA_IP = "192.168.0.229"
CAMERA_USER = "admin"
CAMERA_PASS = "Nano123@@"  # Safety Code с наклейки камеры
RTSP_URL = f"rtsp://{CAMERA_USER}:{CAMERA_PASS}@{CAMERA_IP}:554/cam/realmonitor?channel=1&subtype=0"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FFMPEG_PATH = os.path.join(BASE_DIR, "ffmpeg.exe")
CLIPS_DIR = r"C:\camera_clips"
os.makedirs(CLIPS_DIR, exist_ok=True)
# =============================================

app = FastAPI()

state = {
    "process": None,
    "file_path": None,
    "file_name": None,
    "started_at_str": None,
    "started_ts": None,
}
lock = threading.Lock()


@app.post("/start")
def start_recording():
    with lock:
        if state["process"] is not None and state["process"].poll() is None:
            raise HTTPException(status_code=400, detail="Запись уже идёт")

        now = datetime.now()
        timestamp = now.strftime("%Y-%m-%d_%H-%M-%S")
        file_name = f"record_{timestamp}.mp4"
        file_path = os.path.join(CLIPS_DIR, file_name)

        cmd = [
            FFMPEG_PATH,
            "-hide_banner",
            "-loglevel", "error",
            "-rtsp_transport", "tcp",
            "-i", RTSP_URL,
            "-c", "copy",
            file_path,
        ]

        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        time.sleep(1.5)
        if proc.poll() is not None:
            err_msg = proc.stderr.read().decode("utf-8", errors="ignore").strip()
            raise HTTPException(
                status_code=500,
                detail=f"Не удалось подключиться к камере: {err_msg or 'ошибка FFmpeg'}"
            )

        state["process"] = proc
        state["file_path"] = file_path
        state["file_name"] = file_name
        state["started_at_str"] = now.strftime("%H:%M:%S")
        state["started_ts"] = time.time()

    return {
        "status": "recording",
        "file": file_name,
        "started_at": state["started_at_str"],
        "started_ts": state["started_ts"],
    }


@app.post("/stop")
def stop_recording():
    with lock:
        proc = state["process"]
        file_path = state["file_path"]
        file_name = state["file_name"]
        started_ts = state["started_ts"]

        if proc is None:
            raise HTTPException(status_code=400, detail="Активная запись не найдена")

        if proc.poll() is None:
            try:
                if proc.stdin:
                    proc.stdin.write(b"q\n")
                    proc.stdin.flush()
                proc.wait(timeout=8)
            except Exception:
                proc.kill()
                proc.wait()

        elapsed_sec = int(time.time() - started_ts) if started_ts else 0

        state["process"] = None
        state["file_path"] = None
        state["file_name"] = None
        state["started_at_str"] = None
        state["started_ts"] = None

    if not file_path or not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        raise HTTPException(status_code=500, detail="Файл записи пуст или не был создан")

    return {
        "status": "stopped",
        "file": file_name,
        "duration_sec": elapsed_sec,
        "download_url": f"/download/{file_name}",
    }


@app.get("/download/{file_name}")
def download_file(file_name: str):
    safe_name = os.path.basename(file_name)
    file_path = os.path.join(CLIPS_DIR, safe_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(
        path=file_path,
        filename=safe_name,
        media_type="video/mp4",
    )


@app.get("/status")
def get_status():
    with lock:
        proc = state["process"]
        is_recording = proc is not None and proc.poll() is None
        return {
            "is_recording": is_recording,
            "file": state["file_name"] if is_recording else None,
            "started_at": state["started_at_str"] if is_recording else None,
            "elapsed_sec": int(time.time() - state["started_ts"]) if is_recording and state["started_ts"] else 0,
        }


@app.get("/", response_class=HTMLResponse)
def index():
    return """
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Управление записью камеры</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 480px; margin: 60px auto; text-align: center; background: #f5f6fa; }
            .card { background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
            button { font-size: 18px; padding: 14px 28px; margin: 8px; border: none; border-radius: 8px; cursor: pointer; color: white; }
            .main-btn { width: 175px; font-size: 20px; }
            #btnStart { background: #2ecc71; }
            #btnStart:disabled { background: #95a5a6; cursor: not-allowed; }
            #btnStop { background: #e74c3c; }
            #btnStop:disabled { background: #95a5a6; cursor: not-allowed; }
            #status { font-size: 18px; margin: 16px 0 8px; font-weight: bold; }
            #timer { font-size: 28px; font-weight: bold; font-variant-numeric: tabular-nums; color: #2c3e50; margin-bottom: 18px; }
            #result { margin-top: 20px; font-size: 15px; line-height: 1.5; }

            /* Модальное окно */
            .modal-overlay {
                display: none;
                position: fixed;
                inset: 0;
                background: rgba(0, 0, 0, 0.5);
                align-items: center;
                justify-content: center;
                z-index: 1000;
            }
            .modal-box {
                background: white;
                padding: 24px 28px;
                border-radius: 12px;
                max-width: 360px;
                width: 90%;
                box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
                text-align: center;
            }
            .modal-box h3 { margin-top: 0; color: #2c3e50; }
            .modal-info { font-size: 14px; color: #555; margin-bottom: 20px; }
            .btn-yes { background: #3498db; }
            .btn-no { background: #95a5a6; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Видеофиксация этапа</h2>
            <div id="status">Проверка статуса...</div>
            <div id="timer">00:00:00</div>
            <button id="btnStart" class="main-btn" onclick="startRec()">СТАРТ</button>
            <button id="btnStop" class="main-btn" onclick="stopRec()" disabled>СТОП</button>
            <div id="result"></div>
        </div>

        <!-- Всплывающее окно подтверждения скачивания -->
        <div id="downloadModal" class="modal-overlay">
            <div class="modal-box">
                <h3>Скачать запись?</h3>
                <div id="modalInfo" class="modal-info"></div>
                <button class="btn-yes" onclick="confirmDownload()">Скачать</button>
                <button class="btn-no" onclick="closeModal()">Закрыть</button>
            </div>
        </div>

        <script>
            let timerInterval = null;
            let elapsedSeconds = 0;
            let lastDownloadUrl = "";
            let lastFileName = "";

            function formatDuration(sec) {
                const hrs = String(Math.floor(sec / 3600)).padStart(2, '0');
                const mins = String(Math.floor((sec % 3600) / 60)).padStart(2, '0');
                const secs = String(sec % 60).padStart(2, '0');
                return `${hrs}:${mins}:${secs}`;
            }

            function startClientTimer(initialSeconds) {
                stopClientTimer();
                elapsedSeconds = initialSeconds;
                document.getElementById('timer').innerText = formatDuration(elapsedSeconds);
                timerInterval = setInterval(() => {
                    elapsedSeconds += 1;
                    document.getElementById('timer').innerText = formatDuration(elapsedSeconds);
                }, 1000);
            }

            function stopClientTimer() {
                if (timerInterval) {
                    clearInterval(timerInterval);
                    timerInterval = null;
                }
            }

            function openModal(fileName, durationStr, downloadUrl) {
                lastFileName = fileName;
                lastDownloadUrl = downloadUrl;
                document.getElementById('modalInfo').innerHTML =
                    `Файл: <b>${fileName}</b><br>Длительность: <b>${durationStr}</b>`;
                document.getElementById('downloadModal').style.display = 'flex';
            }

            function closeModal() {
                document.getElementById('downloadModal').style.display = 'none';
            }

            function confirmDownload() {
                if (lastDownloadUrl) {
                    const link = document.createElement('a');
                    link.href = lastDownloadUrl;
                    link.download = lastFileName;
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                }
                closeModal();
            }

            async function updateStatus() {
                const res = await fetch('/status');
                const data = await res.json();
                const statusDiv = document.getElementById('status');
                const btnStart = document.getElementById('btnStart');
                const btnStop = document.getElementById('btnStop');

                if (data.is_recording) {
                    statusDiv.innerText = '🔴 Идёт запись (начало: ' + data.started_at + ')';
                    statusDiv.style.color = '#e74c3c';
                    btnStart.disabled = true;
                    btnStop.disabled = false;
                    startClientTimer(data.elapsed_sec);
                } else {
                    statusDiv.innerText = '⚪ Ожидание запуска';
                    statusDiv.style.color = '#2c3e50';
                    btnStart.disabled = false;
                    btnStop.disabled = true;
                    stopClientTimer();
                }
            }

            async function startRec() {
                document.getElementById('result').innerText = '';
                document.getElementById('status').innerText = '⏳ Подключение к камере...';
                const res = await fetch('/start', { method: 'POST' });
                const data = await res.json();
                if (!res.ok) {
                    alert('Ошибка запуска: ' + (data.detail || 'неизвестная ошибка'));
                }
                await updateStatus();
            }

            async function stopRec() {
                stopClientTimer();
                document.getElementById('status').innerText = '⏳ Сохранение записи...';
                const res = await fetch('/stop', { method: 'POST' });
                const data = await res.json();
                await updateStatus();
                if (res.ok) {
                    const dur = formatDuration(data.duration_sec);
                    document.getElementById('result').innerHTML =
                        `✅ Последний файл: <a href="${data.download_url}">${data.file}</a> (${dur})`;
                    openModal(data.file, dur, data.download_url);
                } else {
                    alert('Ошибка остановки: ' + (data.detail || 'неизвестная ошибка'));
                }
            }

            updateStatus();
        </script>
    </body>
    </html>
    """