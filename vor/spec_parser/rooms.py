"""Извлечение помещений (room) из примечаний СО."""

import re

# Помещение (например, С.П1.01.036 / СП1.01.036)
_ROOM_RE = re.compile(r"^с\.?\s*п?\s*\d", re.IGNORECASE)
# Помещение в примечании: «в пом. С.П2.15.1», «С.П2.15.112»
_NOTE_ROOM_RE = re.compile(
    r"(?:в\s*)?пом\.?\s*([СC]\.?\s*[ПP]\.?\s*[\d.]+(?:[.\-]\d+)*)",
    re.IGNORECASE,
)
_ROOM_TOKEN_RE = re.compile(
    r"\b([СC]\.?\s*[ПP]\.?\s*\d+(?:[.\-]\d+)*)",
    re.IGNORECASE,
)


def _extract_room(text: str | None) -> str | None:
    """Извлечь помещение из примечания.

    Args:
        text: Примечание («в пом. С.П2.15.1», «С.П2.15.112»).

    Returns:
        Помещение или None.
    """
    if not text:
        return None
    match = _NOTE_ROOM_RE.search(text) or _ROOM_TOKEN_RE.search(text)
    if not match:
        return None
    return re.sub(r"\s+", "", match.group(1)).replace("C", "С").replace("P", "П")
