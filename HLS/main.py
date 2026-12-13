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

def enviar_url_telegram(url):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_OWNER_ID:
        print("[WARN] Faltan HLS_BOT_TOKEN o HLS_OWNER_ID.", flush=True)
        return

    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    texto = (
        "🚀 **Servidor HLS Iniciado**\n\n"
        f"🔗 [Abrir Reproductor]({url}/player)\n\n"
        f"🌐 URL Base: `{url}`"
    )
    
    payload = {
        "chat_id": TELEGRAM_OWNER_ID, 
        "text": texto, 
        "parse_mode": "Markdown",
        "disable_web_page_preview": True
    }
    try:
        response = requests.post(api_url, json=payload, timeout=10)
        response.raise_for_status()
        print("[TELEGRAM] [OK] URL enviada exitosamente.", flush=True)
    except Exception as e:
        print(f"[TELEGRAM] [ERROR] Error al enviar: {e}", flush=True)

def esperar_servidor(server_process, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if server_process.poll() is not None:
            raise RuntimeError("El servidor web termino inesperadamente.")
        try:
            if requests.get(f"{SERVER_URL}/ping", timeout=2).ok:
                print(f"[HLS] [OK] Servidor local listo en el puerto {PORT}.", flush=True)
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    raise RuntimeError("El servidor web no respondio a tiempo.")

# ✅ FUNCIÓN CORREGIDA CON REINTENTOS Y MAYOR TIMEOUT
def iniciar_flaregui():
    max_intentos = 3
    timeout_por_intento = 60  # Aumentado de 45 a 60 segundos por intento
    log_file = "flaregui_output.log"

    for intento in range(1, max_intentos + 1):
        print(f"[FlareGUI] Iniciando túnel (Intento {intento}/{max_intentos})...", flush=True)
        
        # Limpiar el log anterior para no leer basura de intentos pasados
        with open(log_file, "w") as f:
            pass
        
        # Mantenemos el archivo abierto para que el proceso hijo escriba en él
        f_out = open(log_file, "a")
        process = subprocess.Popen(
            f"npx -y flaregui --port {PORT}", 
            shell=True, 
            stdout=f_out, 
            stderr=subprocess.STDOUT, 
            text=True
        )
        
        url = None
        for segundo in range(timeout_por_intento):
            time.sleep(1)
            
            # Si el proceso muere prematuramente, salimos del bucle
            if process.poll() is not None:
                print(f"[FlareGUI] [WARN] El proceso terminó prematuramente en el segundo {segundo}.", flush=True)
                break
            
            # Leer el log para buscar la URL de Cloudflare
            try:
                with open(log_file, "r") as f_read:
                    content = f_read.read()
                    match = re.search(r'https://[a-zA-Z0-9-]+\.trycloudflare\.com', content)
                    if match:
                        url = match.group(0)
                        break
            except Exception:
                pass
        
        if url:
            print(f"[FlareGUI] [OK] URL detectada: {url}", flush=True)
            return process, url
        else:
            print(f"[FlareGUI] [WARN] No se detectó la URL en el intento {intento}.", flush=True)
            # Matar el proceso si falló
            try:
                process.terminate()
            except Exception:
                pass
            finally:
                f_out.close()
            
            # Imprimir las últimas líneas del log para depurar por qué falló
            try:
                with open(log_file, "r") as f_read:
                    lines = f_read.readlines()
                    print("[FlareGUI] Últimas líneas del log:")
                    for line in lines[-10:]:
                        print("  ", line.strip())
            except Exception:
                pass
            
            time.sleep(3)  # Esperar un poco antes de reintentar

    print(f"[FlareGUI] [ERROR] No se pudo obtener la URL tras {max_intentos} intentos.", flush=True)
    return None, None

if __name__ == "__main__":
    print("[HLS] Iniciando servidor web...", flush=True)
    
    # 1. Iniciar el servidor web (FastAPI)
    server_process = subprocess.Popen([
        sys.executable, "-u", "-m", "uvicorn", "hls_server:app", 
        "--host", "0.0.0.0", "--port", str(PORT)
    ])
    esperar_servidor(server_process)

    # 2. Iniciar el tunel de Cloudflare (Ahora con reintentos)
    flaregui_process, url_publica = iniciar_flaregui()

    # 3. Iniciar el Bot de Telegram
    print("[HLS] Iniciando Bot de Telegram...", flush=True)
    bot_process = subprocess.Popen([sys.executable, "-u", "hls_telegram.py"])

    # 4. Enviar la URL a Telegram
    if url_publica:
        enviar_url_telegram(url_publica)

    # 5. Mantener los procesos vivos y monitorear
    try:
        while True:
            time.sleep(60)
            if server_process.poll() is not None:
                print("[HLS] [ERROR] El servidor web ha caido.", flush=True)
                break
            if bot_process.poll() is not None:
                print("[HLS] [ERROR] El bot de Telegram ha caido.", flush=True)
                break
            # Si el túnel cae, avisamos pero no matamos el bot
            if flaregui_process is not None and flaregui_process.poll() is not None:
                print("[HLS] [WARN] El túnel de Cloudflare ha caido, pero el bot sigue procesando videos.", flush=True)
                # Opcional: Podrías intentar reiniciar el túnel aquí en un bucle
                # flaregui_process, url_publica = iniciar_flaregui()
                # if url_publica:
                #     enviar_url_telegram(url_publica)
    except KeyboardInterrupt:
        print("\n[HLS] Deteniendo procesos...", flush=True)
        if flaregui_process:
            flaregui_process.terminate()
        bot_process.terminate()
        server_process.terminate()
