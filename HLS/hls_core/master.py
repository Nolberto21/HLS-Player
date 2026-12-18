"""Construcción de master.m3u8 con URLs absolutas a ToDus."""
import urllib.parse

from .profiles import BASE_QUALITIES


def build_master_text(media: dict, proxy_base: str = None) -> str | None:
    info = (media or {}).get("todus_hls") or {}
    if not info.get("base_url") or not info.get("qualities"):
        return None

    base = info["base_url"]
    carpeta_video = info.get("carpeta_video", "")
    lines = ["#EXTM3U", "#EXT-X-VERSION:4"]
    for q in info["qualities"]:
        bw = next((x["bandwidth"] for x in BASE_QUALITIES if x["name"] == q), 800000)
        height = int(str(q).rstrip("p"))
        cc = urllib.parse.quote(f"{carpeta_video}_{q}")
        playlist_url = f"{base}/{cc}/playlist.m3u8"

        if proxy_base:
            safe_url = urllib.parse.quote(playlist_url, safe="")
            playlist_url = f"{proxy_base}/proxy?url={safe_url}"

        lines.append(
            f'#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION=0x{height},'
            f'CODECS="avc1.42E01E,mp4a.40.2"'
        )
        lines.append(playlist_url)
    return "\n".join(lines) + "\n"