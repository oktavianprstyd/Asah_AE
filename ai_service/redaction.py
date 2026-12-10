"""Keep supplier phone numbers and emails out of LLM payloads.

Addresses and prices may be sent to Gemini as grounding context, but contact
details are shown only through the local structured path. This keeps the
project rule "jangan kirim kontak supplier ke LLM" testable.
"""

import re


PHONE = re.compile(
    r"(?:\+?62|0)8\d{1,3}[\s-]?\d{3,4}[\s-]?\d{3,4}"      # mobile / WhatsApp
    r"|\(0\d{2,3}\)\s?\d{3,4}[\s-]?\d{3,4}"                  # landline
    r"|\b62\d{8,12}\b"
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")
REPLACEMENT = "[kontak hanya lewat data terstruktur]"


def redact(text: str) -> str:
    """Mask phone numbers and emails while leaving prices, quantities, and dates alone."""
    return EMAIL.sub(REPLACEMENT, PHONE.sub(REPLACEMENT, text))


def contains_contact(text: str) -> bool:
    return bool(PHONE.search(text) or EMAIL.search(text))
