import unittest

from core.text_processor import process_text
from models.settings import AppSettings


class TextProcessorTests(unittest.TestCase):
    def test_preserves_spaces_by_default(self) -> None:
        settings = AppSettings()

        result = process_text("a  b", settings)

        self.assertEqual(result, "a  b")

    def test_normalizes_windows_newlines(self) -> None:
        settings = AppSettings()

        result = process_text("line1\r\nline2\rline3", settings)

        self.assertEqual(result, "line1\nline2\nline3")

    def test_can_remove_newlines_when_disabled(self) -> None:
        settings = AppSettings(preserve_newlines=False)

        result = process_text("line1\r\nline2", settings)

        self.assertEqual(result, "line1 line2")

    def test_keeps_spaces_in_original_text(self) -> None:
        settings = AppSettings()

        result = process_text("a    b\t\tc", settings)

        self.assertEqual(result, "a    b\t\tc")


if __name__ == "__main__":
    unittest.main()
