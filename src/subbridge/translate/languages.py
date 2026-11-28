"""Target languages: display names, ISO 639-2 codes for video metadata, direction."""
LANGS = {
    # code: (English name, native name, iso639-2, rtl)
    "fa": ("Persian", "فارسی", "per", True),
    "en": ("English", "English", "eng", False),
    "ar": ("Arabic", "العربية", "ara", True),
    "ur": ("Urdu", "اردو", "urd", True),
    "tr": ("Turkish", "Türkçe", "tur", False),
    "de": ("German", "Deutsch", "ger", False),
    "fr": ("French", "Français", "fre", False),
    "es": ("Spanish", "Español", "spa", False),
    "it": ("Italian", "Italiano", "ita", False),
    "ru": ("Russian", "Русский", "rus", False),
    "zh": ("Chinese", "中文", "chi", False),
    "id": ("Indonesian", "Bahasa Indonesia", "ind", False),
    "hi": ("Hindi", "हिन्दी", "hin", False),
}
SPOKEN = ["", "en", "ar", "fa", "fr", "de", "es", "tr", "ur", "ru", "zh", "hi", "id", "it"]


def name(code: str) -> str:
    return LANGS.get(code, (code,))[0]


def iso3(code: str) -> str:
    return LANGS.get(code, (None, None, "und"))[2]


def rtl(code: str) -> bool:
    return LANGS.get(code, (None, None, None, False))[3]
