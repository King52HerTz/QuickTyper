import pyperclip


class ClipboardService:
    def get_text_or_empty(self) -> str:
        return pyperclip.paste() or ""

    def read_text(self) -> str:
        clipboard_text = self.get_text_or_empty()

        if not clipboard_text:
            raise ValueError("剪贴板为空，没有可输入的内容。")

        return clipboard_text

    def write_text(self, text: str) -> None:
        pyperclip.copy(text)
