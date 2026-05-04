import re
from . import config


def is_no_text(blocks: list[dict]) -> bool:
    """Return True if OCR output contains no useful text worth indexing."""

    # 1. Nothing detected at all
    if not blocks:
        return True

    full_text = " ".join(b["text"] for b in blocks)

    # 2. Too short to be meaningful
    if len(full_text.strip()) < config.MIN_TEXT_LENGTH:
        return True

    # 3. Too few tokens that contain actual letters (filters out codes like "KR7A23")
    letter_tokens = [
        t for t in full_text.split()
        if re.search(r"[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", t)
    ]
    if len(letter_tokens) < config.MIN_LETTER_TOKENS:
        return True

    # 4. Average OCR confidence too low (likely garbage / noise)
    avg_conf = sum(b["confidence"] for b in blocks) / len(blocks)
    if avg_conf < config.MIN_AVG_CONFIDENCE:
        return True

    return False
