from models.settings import AppSettings


def process_text(text: str, settings: AppSettings) -> str:
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")

    if not settings.preserve_newlines:
        normalized_text = normalized_text.replace("\n", " ")

    return normalized_text
