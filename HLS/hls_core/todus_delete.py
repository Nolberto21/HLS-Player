"""Borrado de archivos HLS en el bucket de ToDus."""
from concurrent.futures import ThreadPoolExecutor, as_completed

from .todus_client import get_todus


def borrar_hls_de_todus(media: dict, max_workers: int = 8) -> int:
    todus = get_todus()
    info = (media or {}).get("todus_hls") or {}
    prefix = info.get("prefix")
    if not prefix:
        return 0

    p = prefix.strip("/")
    for junk in ("public/hls/", "hls/"):
        if p.startswith(junk):
            p = p[len(junk):]
            break

    hosts_a_probar = [info.get("host") or todus.default_host]
    for h in ("stickers", "stream"):
        if h not in hosts_a_probar:
            hosts_a_probar.append(h)

    total_borrados = 0
    for host in hosts_a_probar:
        full_prefix = f"{todus.hls_prefix}/{p}/"
        try:
            files = todus.list_prefix(full_prefix, host=host)
            keys = [f.get("Key") for f in files if f.get("Key")]
            if not keys:
                continue

            borrados = 0

            def _del(k: str, _h=host) -> bool:
                try:
                    return bool(todus._client_for(_h).delete(k))
                except Exception as e:
                    print(f"[TODUS-HLS] ⚠️ delete({k}) [{_h}]: {e}")
                    return False

            with ThreadPoolExecutor(max_workers=max_workers) as ex:
                futures = [ex.submit(_del, k) for k in keys]
                for fut in as_completed(futures):
                    if fut.result():
                        borrados += 1

            print(f"[TODUS-HLS] 🗑️ [{host}] {full_prefix}: "
                  f"{borrados}/{len(keys)} archivos borrados")
            total_borrados += borrados

            if borrados > 0 and host == hosts_a_probar[0]:
                break
        except Exception as e:
            print(f"[TODUS-HLS] ⚠️ borrar_hls_de_todus({full_prefix}) [{host}]: {e}")

    return total_borrados