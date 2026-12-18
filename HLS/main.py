# -*- coding: utf-8 -*-
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

PORT = 24716
SERVER_URL = f"http://127.0.0.1:{PORT}"
TELEGRAM_BOT_TOKEN = os.environ.get("HLS_BOT_TOKEN")
TELEGRAM_OWNER_ID = os.environ.get("HLS_OWNER_ID")


def enviar_url_telegram(url: str) -> None:
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_OWNER_ID:
        print("[WARN] Faltan HLS_BOT_TOKEN o HLS_OWNER_ID.", flush=True)
        return

    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    texto = (
        "🎬 **Servidor HLS Iniciado**\n\n"
        f"▶️ [Abrir Reproductor]({url}/player)\n"
        f"⚙️ [Abrir Configuración]({url}/settings)\n\n"
        f"🌐 URL Base: `{url}`"
    )
    payload = {
        "chat_id": TELEGRAM_OWNER_ID,
        "text": texto,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    try:
        response = requests.post(api_url, json=payload, timeout=10)
        response.raise_for_status()
        print("[TELEGRAM] [OK] URL enviada exitosamente.", flush=True)
    except Exception as e:
        print(f"[TELEGRAM] [ERROR] Error al enviar: {e}", flush=True)


def esperar_servidor(server_process, timeout: int = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server_process.poll() is not None:
            raise RuntimeError("El servidor web terminó inesperadamente.")
        try:
            if requests.get(f"{SERVER_URL}/ping", timeout=2).ok:
                print(f"[HLS] [OK] Servidor local listo en el puerto {PORT}.", flush=True)
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError("El servidor web no respondió a tiempo.")


def iniciar_flaregui():
    max_intentos = 3
    timeout_por_intento = 60
    log_file = BASE_DIR / "flaregui_output.log"

    for intento in range(1, max_intentos + 1):
        print(f"[FlareGUI] Iniciando túnel (Intento {intento}/{max_intentos})...", flush=True)
        log_file.write_text("", encoding="utf-8")

        f_out = open(log_file, "a", encoding="utf-8")
        process = subprocess.Popen(
            f"npx -y flaregui --port {PORT}",
            shell=True,
            stdout=f_out,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=str(BASE_DIR),
        )

        url = None
        for segundo in range(timeout_por_intento):
            time.sleep(1)
            if process.poll() is not None:
                print(
                    f"[FlareGUI] [WARN] El proceso terminó prematuramente en el segundo {segundo}.",
                    flush=True,
                )
                break
            try:
                content = log_file.read_text(encoding="utf-8", errors="ignore")
                match = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", content)
                if match:
                    url = match.group(0)
                    break
            except Exception:
                pass

        if url:
            print(f"[FlareGUI] [OK] URL detectada: {url}", flush=True)
            return process, url

        print(f"[FlareGUI] [WARN] No se detectó la URL en el intento {intento}.", flush=True)
        try:
            process.terminate()
        except Exception:
            pass
        finally:
            f_out.close()

        try:
            lines = log_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            print("[FlareGUI] Últimas líneas del log:")
            for line in lines[-10:]:
                print("  ", line.strip())
        except Exception:
            pass

        time.sleep(3)

    print(f"[FlareGUI] [ERROR] No se pudo obtener la URL tras {max_intentos} intentos.", flush=True)
    return None, None


if __name__ == "__main__":
    print("[HLS] Iniciando servidor web...", flush=True)

    # 1) Servidor FastAPI  →  hls_server/app.py define `app = FastAPI(...)`
    server_process = subprocess.Popen(
        [
            sys.executable, "-u", "-m", "uvicorn",
            "hls_server.app:app",
            "--host", "0.0.0.0",
            "--port", str(PORT),
        ],
        cwd=str(BASE_DIR),
    )
    esperar_servidor(server_process)

    # 2) Túnel Cloudflare
    flaregui_process, url_publica = iniciar_flaregui()

    # 3) Bot de Telegram  →  ahora es el paquete hls_telegram/
    print("[HLS] Iniciando Bot de Telegram...", flush=True)
    bot_process = subprocess.Popen(
        [sys.executable, "-u", "-m", "hls_telegram"],
        cwd=str(BASE_DIR),
    )

    # 4) Aviso por Telegram con la URL pública
    if url_publica:
        enviar_url_telegram(url_publica)

    # 5) Monitor
    try:
        while True:
            time.sleep(60)
            if server_process.poll() is not None:
                print("[HLS] [ERROR] El servidor web ha caído.", flush=True)
                break
            if bot_process.poll() is not None:
                print("[HLS] [ERROR] El bot de Telegram ha caído.", flush=True)
                break
            if flaregui_process is not None and flaregui_process.poll() is not None:
                print(
                    "[HLS] [WARN] El túnel de Cloudflare ha caído, "
                    "pero el bot sigue procesando videos.",
                    flush=True,
                )
    except KeyboardInterrupt:
        print("\n[HLS] Deteniendo procesos...", flush=True)
        if flaregui_process:
            flaregui_process.terminate()
        bot_process.terminate()
        server_process.terminate()