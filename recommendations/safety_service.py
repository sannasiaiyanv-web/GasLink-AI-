"""Malaysian LPG safety responses, including immediate emergency guidance.

Emergency messages are answered locally so they never wait on Groq.
Routine tips are used as a fallback if the language model is unavailable.
"""

import re


# Based on Malaysian LPG safety advice from Suruhanjaya Tenaga, PETROS and
# Petron. Keep this text factual; do not let the model improvise repairs.
SAFETY_REFERENCE_TEXT = """
LPG safety guidance for customers in Malaysia:
- Keep cylinders upright, secured and in a well-ventilated area, away from
  heat, flames, and enclosed low spaces. Never lay cylinders on their sides.
- Use appropriate SIRIM-approved hoses and regulators; check regularly for
  damage, wear and loose connections. Ask a qualified supplier/technician
  to inspect or replace faulty equipment. Never test for leaks with a flame.
- Keep the kitchen ventilated, never leave lit burners unattended, and turn
  off the appliance and cylinder/regulator valve after use.
- For routine checks when there is no immediate suspected leak, soapy water
  at connections can reveal bubbles. Never test for leaks with a flame.
  If bubbles appear, stop use and contact an appropriate professional.
- If a leak is suspected NOW: do not operate electrical switches, plugs,
  fans or the cooker hood; do not smoke or use flames. If safe, close the
  gas supply, ventilate without using electric fans, and leave the area.
  Call Malaysia's emergency number 999 from OUTSIDE if there is danger or
  an ongoing leak. Do not use your phone in the suspected gas-filled area.
  Do not re-enter or reuse equipment until checked by a competent person.
- If a cylinder/fire emergency is occurring, evacuate and call 999 from
  a safe place. Never attempt a risky cylinder repair or move a burning one.
""".strip()


EMERGENCY_PATTERN = re.compile(
    r"(?:\b(?:i\s+smell\s+gas|smell(?:ing)?\s+(?:of\s+)?gas|"
    r"gas\s+(?:leak|leaking|smell)|leak(?:ing)?\s+gas|"
    r"(?:gas|lpg)\s+(?:is\s+)?leaking|hissing\s+(?:noise|sound)|"
    r"strong\s+gas\s+smell|gas\s+on\s+fire|cylinder\s+on\s+fire|"
    r"fire\s+near\s+(?:my\s+)?(?:gas|cylinder)|"
    r"smell\s+rotten\s+eggs\s+near\s+(?:my\s+)?(?:gas|stove))\b"
    r"|\b(?:bau\s+gas|terbau\s+gas|gas\s+bocor|"
    r"bocor\s+gas|kebocoran\s+gas|tong\s+gas\s+terbakar)\b)",
    re.IGNORECASE,
)

FIRE_PATTERN = re.compile(
    r"\b(?:on\s+fire|fire\s+near|terbakar|kebakaran)\b", re.IGNORECASE
)

GENERAL_SAFETY_PATTERN = re.compile(
    r"\b(?:safety|safe(?:ty)?\s+tips?|store|storage|ventilat(?:ion|e)|"
    r"regulator|hose|pipe|hos|selamat|keselamatan|simpan|"
    r"cara\s+(?:guna|simpan)|check\s+for\s+leak|leak\s+test)\b",
    re.IGNORECASE,
)


def get_safety_reply(user_message, urgent_only=False):
    """Return emergency advice immediately, or routine tips for fallback.

    None means this message should continue through the normal Groq pipeline.
    """
    if not isinstance(user_message, str):
        return None
    message = user_message.strip()
    if not message:
        return None
    malay = bool(re.search(
        r"\b(?:bau|bocor|kebocoran|selamat|keselamatan|simpan|"
        r"tong\s+gas|terbakar)\b", message, re.IGNORECASE
    ))

    hazard = bool(EMERGENCY_PATTERN.search(message))
    # Capture natural phrasings such as "my regulator is leaking" and
    # "I hear hissing near the LPG cylinder".
    hazard = hazard or bool(re.search(
        r"\b(?:gas|lpg|regulator|hose|cylinder|stove|tong)\b.{0,45}"
        r"\b(?:leak(?:ing)?|hiss(?:ing)?|on\s+fire|bocor)\b|"
        r"\b(?:leak(?:ing)?|hiss(?:ing)?|bocor)\b.{0,45}"
        r"\b(?:gas|lpg|regulator|hose|cylinder|tong)\b",
        message, re.IGNORECASE
    ))
    if hazard:
        if FIRE_PATTERN.search(message):
            if malay:
                return (
                    "Jika tong gas terbakar atau ada kebakaran berhampiran, "
                    "jauhkan diri dan orang lain segera. Jangan cuba membaiki "
                    "atau mengalihkan tong yang terbakar. Hubungi 999 dari "
                    "tempat selamat dan tunggu pihak bomba."
                )
            return (
                "If there's a fire involving an LPG cylinder, evacuate the "
                "area immediately. Don't try to move or repair the burning "
                "cylinder. Call 999 from a safe location and wait for "
                "emergency services."
            )
        if malay:
            return (
                "Jika anda mengesyaki gas bocor sekarang, jangan hidupkan "
                "atau matikan suis elektrik, kipas atau peralatan lain. "
                "Jauhi api dan rokok. Tutup bekalan gas hanya jika selamat, "
                "buka pintu atau tingkap jika boleh dilakukan dengan selamat, "
                "dan keluar dari kawasan itu. Hubungi 999 dari luar jika "
                "terdapat bahaya atau kebocoran berterusan. Jangan gunakan "
                "peralatan gas sehingga diperiksa oleh orang yang kompeten."
            )
        return (
            "If you suspect a gas leak right now, don't use flames or "
            "operate electrical switches, fans or plugs. Close the gas "
            "supply only if it's safe, ventilate naturally if you can do "
            "so safely, and leave the area. Call 999 from outside if "
            "there's danger or the leak continues. Don't use the LPG "
            "equipment again until a qualified person has checked it."
        )

    if urgent_only or not GENERAL_SAFETY_PATTERN.search(message):
        return None

    if malay:
        return (
            "Simpan tong gas secara tegak di tempat yang mempunyai "
            "pengudaraan baik dan jauh daripada haba. Gunakan hos dan "
            "pengawal tekanan yang diluluskan SIRIM, periksa kerosakan "
            "secara berkala, dan tutup bekalan gas selepas digunakan. "
            "Jangan sekali-kali gunakan api untuk menguji kebocoran."
        )
    return (
        "Keep your LPG cylinder upright in a well-ventilated area away "
        "from heat. Use suitable SIRIM-approved hoses and regulators, "
        "check them for damage regularly, and turn off the gas after "
        "cooking. Never use a flame to check for leaks."
    )
