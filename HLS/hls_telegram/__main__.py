"""Permite ejecutar el paquete con: python -m hls_telegram"""

import asyncio
from .procesar_video.main import main

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[EXIT] Interrumpido por el usuario.")