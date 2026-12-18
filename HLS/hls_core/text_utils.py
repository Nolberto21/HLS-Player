"""Utilidades de texto: sanitización, emojis, nombres de carpeta."""
import re
import unicodedata

_EMOJI_PATTERN = re.compile(
    "["
    "\U0001F1E0-\U0001F1FF"  # flags (iOS)
    "\U0001F300-\U0001F5FF"  # symbols & pictographs
    "\U0001F600-\U0001F64F"  # emoticons
    "\U0001F680-\U0001F6FF"  # transport & map symbols
    "\U0001F700-\U0001F77F"  # alchemical symbols
    "\U0001F780-\U0001F7FF"  # Geometric Shapes Extended
    "\U0001F800-\U0001F8FF"  # Supplemental Arrows-C
    "\U0001F900-\U0001F9FF"  # Supplemental Symbols and Pictographs
    "\U0001FA00-\U0001FA6F"  # Chess Symbols
    "\U0001FA70-\U0001FAFF"  # Symbols and Pictographs Extended-A
    "\U00002700-\U000027BF"  # Dingbats
    "\U00002600-\U000026FF"  # Miscellaneous Symbols
    "\U00002B00-\U00002BFF"  # Miscellaneous Symbols and Arrows
    "\U0000FE00-\U0000FE0F"  # Variation Selectors
    "\U0001F000-\U0001F02F"  # Mahjong
    "\U0001F0A0-\U0001F0FF"  # Playing Cards
    "\U00002300-\U000023FF"  # Misc Technical (⏰ ⏳ ⏩ etc.)
    "\U0000200D"             # Zero Width Joiner
    "\U0000FE0F"             # Variation Selector-16
    "\U000020E3"             # Combining Enclosing Keycap
    "\U00002000-\U0000206F"  # General Punctuation (— – … etc.)
    "\U00002190-\U000021FF"  # Arrows
    "\U000025A0-\U000025FF"  # Geometric Shapes
    "\U00002500-\U0000257F"  # Box Drawing
    "\U00002600-\U000027BF"  # Misc symbols + Dingbats
    "\U00002900-\U0000297F"  # Supplemental Arrows-B
    "\U00002B00-\U00002BFF"  # Misc Symbols and Arrows
    "\U00003030"             # Wavy Dash
    "\U0000303D"             # Part Alternation Mark
    "\U00003297"             # Circled Ideograph Congratulation
    "\U00003299"             # Circled Ideograph Secret
    "\U0001F004"             # Mahjong Red Dragon
    "\U0001F0CF"             # Playing Card Black Joker
    "]+",
    flags=re.UNICODE,
)


def _limpiar_emoji_y_simbolos(texto: str) -> str:
    if not texto:
        return ""
    texto = _EMOJI_PATTERN.sub(" ", texto)
    texto = re.sub(r"[\uFE00-\uFE0F\u200B-\u200F\u202A-\u202E]", "", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def _sanitize(name: str, max_len: int = 120) -> str:
    if not name:
        return ""
    name = name.replace("/", "-")
    name = re.sub(r'\b(?:https?|ftp)://\S+', ' ', name, flags=re.IGNORECASE)
    name = re.sub(r'\b(?:t\.me|www\.)\S+', ' ', name, flags=re.IGNORECASE)
    name = re.sub(r'(?<!\w)@[\w]+', ' ', name)
    name = re.sub(r'(?<!\w)#[\w]+', ' ', name)
    name = re.sub(r'\b\S+@\S+\.\S+\b', ' ', name)
    name = _limpiar_emoji_y_simbolos(name)
    name = unicodedata.normalize('NFKD', name)
    out = []
    for c in name:
        if unicodedata.category(c).startswith('M'):
            continue
        if c.isascii() and (c.isalnum() or c in (' ', '-', '_', '.')):
            out.append(c)
    name = ''.join(out)
    name = re.sub(r'\s+', ' ', name).strip().strip('. ')
    name = re.sub(r'[.\-]{2,}', lambda m: m.group(0)[0], name)
    return name[:max_len].strip()


def _safe_folder(name: str, max_len: int = 80) -> str:
    n = _sanitize(name, max_len=max_len) or "video"
    n = n.replace(" ", "_")
    n = n.strip("._-") or "video"
    n = re.sub(r'_+', '_', n)
    return n[:max_len] or "video"