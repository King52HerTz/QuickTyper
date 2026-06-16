import unittest

from pynput.keyboard import Key

from core.windows_unicode_input import ENGLISH_LANGUAGE_ID, WindowsUnicodeInput
from services.input_service import (
    CODE_SPEED_BALANCED,
    CODE_SPEED_TURBO,
    InputService,
    _should_use_existing_code_closer_on_newline,
    looks_like_code,
)


class FakeWindowsUnicodeInput:
    def __init__(self) -> None:
        self.typed_chars = []
        self.virtual_key_chars = []
        self.prepare_calls = 0
        self.prepare_needs_english = []
        self.prepare_result = "not_needed"

    def prepare_for_typing(self, needs_english_layout: bool = False) -> str:
        self.prepare_calls += 1
        self.prepare_needs_english.append(needs_english_layout)
        return self.prepare_result

    def type_char(self, char: str) -> None:
        self.typed_chars.append(char)

    def type_ascii_char(self, char: str) -> None:
        self.virtual_key_chars.append(char)


class FakeKeyboard:
    def __init__(self) -> None:
        self.events = []

    def press(self, key) -> None:
        self.events.append(("press", key))

    def release(self, key) -> None:
        self.events.append(("release", key))

    def type(self, char: str) -> None:
        self.events.append(("type", char))


class FakeImm32:
    def __init__(self, open_status: bool = False, context: int = 1) -> None:
        self.open_status = open_status
        self.context = context
        self.release_calls = []

    def ImmGetContext(self, foreground_window: int) -> int:
        return self.context

    def ImmGetOpenStatus(self, input_context: int) -> int:
        return int(self.open_status)

    def ImmReleaseContext(self, foreground_window: int, input_context: int) -> int:
        self.release_calls.append((foreground_window, input_context))
        return 1


class InputServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = InputService(keyboard=None)

    def test_detects_java_code_text(self) -> None:
        java_code = (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        System.out.println(\"hello\");\n"
            "    }\n"
            "}\n"
        )

        self.assertTrue(looks_like_code(java_code))

    def test_does_not_treat_plain_text_as_code(self) -> None:
        plain_text = "今天下雨了。\n记得带伞。\n晚点一起吃饭。"

        self.assertFalse(looks_like_code(plain_text))

    def test_detects_python_code_text(self) -> None:
        python_code = (
            "def greet(name):\n"
            "    if name:\n"
            "        print(name)\n"
            "    return True\n"
        )

        self.assertTrue(looks_like_code(python_code))

    def test_code_mode_adds_longer_pause_after_newline_with_indentation(self) -> None:
        text = "if (ok) {\n    run();\n}\n"

        pause_seconds = self.service._get_pause_duration(text, text.index("\n"), 0.01, True)

        self.assertGreaterEqual(pause_seconds, 0.022)

    def test_code_mode_adds_longer_pause_before_blank_line(self) -> None:
        text = "value = 1;\n\nnext();"

        pause_seconds = self.service._get_pause_duration(text, text.index("\n"), 0.01, True)

        self.assertGreaterEqual(pause_seconds, 0.03)

    def test_code_mode_adds_longer_pause_before_closing_brace(self) -> None:
        text = "run();\n}\n"

        pause_seconds = self.service._get_pause_duration(text, text.index("\n"), 0.01, True)

        self.assertGreaterEqual(pause_seconds, 0.028)

    def test_code_mode_adds_pause_after_semicolon(self) -> None:
        text = "value = call();"

        pause_seconds = self.service._get_pause_duration(text, len(text) - 1, 0.01, True)

        self.assertGreaterEqual(pause_seconds, 0.01)

    def test_code_mode_adds_pause_on_last_indent_space(self) -> None:
        text = "if (ok) {\n    run();\n"

        pause_seconds = self.service._get_pause_duration(text, text.index("r") - 1, 0.01, True)

        self.assertGreaterEqual(pause_seconds, 0.002)

    def test_balanced_code_mode_is_slower_than_turbo_on_newline(self) -> None:
        text = "if (ok) {\n    run();\n}\n"
        newline_index = text.index("\n")

        balanced_pause = self.service._get_pause_duration(
            text,
            newline_index,
            0.01,
            True,
            CODE_SPEED_BALANCED,
        )
        turbo_pause = self.service._get_pause_duration(
            text,
            newline_index,
            0.01,
            True,
            CODE_SPEED_TURBO,
        )

        self.assertGreater(balanced_pause, turbo_pause)

    def test_windows_path_uses_unicode_typing_for_ascii_char(self) -> None:
        fake_windows_input = FakeWindowsUnicodeInput()
        self.service.windows_unicode_input = fake_windows_input

        self.service._type_char("A")

        self.assertEqual(fake_windows_input.typed_chars, ["A"])

    def test_code_mode_prefers_virtual_key_typing_for_plain_ascii_char(self) -> None:
        fake_windows_input = FakeWindowsUnicodeInput()
        self.service.windows_unicode_input = fake_windows_input

        self.service._type_char("a", prefer_ascii_virtual_key=True)

        self.assertEqual(fake_windows_input.virtual_key_chars, ["a"])
        self.assertEqual(fake_windows_input.typed_chars, [])

    def test_code_mode_uses_unicode_typing_for_brace_char(self) -> None:
        fake_windows_input = FakeWindowsUnicodeInput()
        self.service.windows_unicode_input = fake_windows_input

        self.service._type_char("{", prefer_ascii_virtual_key=True)

        self.assertEqual(fake_windows_input.virtual_key_chars, [])
        self.assertEqual(fake_windows_input.typed_chars, ["{"])

    def test_code_mode_accepts_existing_closing_brace_on_newline_before_standalone_line(self) -> None:
        keyboard = FakeKeyboard()
        service = InputService(keyboard=keyboard)
        fake_windows_input = FakeWindowsUnicodeInput()
        service.windows_unicode_input = fake_windows_input

        service.type_text("public class Main {\n    run();\n}\n", interval=0)

        self.assertNotIn("}", fake_windows_input.typed_chars)
        self.assertEqual(
            keyboard.events,
            [
                ("press", Key.down),
                ("release", Key.down),
                ("press", Key.end),
                ("release", Key.end),
            ],
        )

    def test_code_mode_keeps_typing_inline_closing_brace(self) -> None:
        keyboard = FakeKeyboard()
        service = InputService(keyboard=keyboard)
        fake_windows_input = FakeWindowsUnicodeInput()
        service.windows_unicode_input = fake_windows_input

        service.type_text("if (ok) {\n} else {\n    run();\n}\n", interval=0)

        self.assertEqual(fake_windows_input.typed_chars.count("}"), 1)
        self.assertEqual(
            keyboard.events,
            [
                ("press", Key.down),
                ("release", Key.down),
                ("press", Key.end),
                ("release", Key.end),
            ],
        )

    def test_detects_newline_before_standalone_closer(self) -> None:
        text = "if (ok) {\n    run();\n}\n"

        newline_index = text.index("\n", text.index("run();"))

        self.assertTrue(_should_use_existing_code_closer_on_newline(text, newline_index))

    def test_does_not_detect_newline_before_inline_closer(self) -> None:
        text = "if (ok) {\n} else {\n    run();\n}\n"

        newline_index = text.index("\n")

        self.assertFalse(_should_use_existing_code_closer_on_newline(text, newline_index))

    def test_mixed_text_requires_switch_to_english_layout(self) -> None:
        self.assertTrue(self.service.should_switch_to_english_layout("你好 abc"))

    def test_pure_chinese_text_does_not_require_switch_to_english_layout(self) -> None:
        self.assertFalse(self.service.should_switch_to_english_layout("你好，今天天气不错。"))

    def test_prepare_for_typing_passes_switch_decision_to_windows_layer(self) -> None:
        fake_windows_input = FakeWindowsUnicodeInput()
        self.service.windows_unicode_input = fake_windows_input

        needs_english, status = self.service.prepare_for_typing("中文 abc")

        self.assertEqual(fake_windows_input.prepare_calls, 1)
        self.assertEqual(fake_windows_input.prepare_needs_english, [True])
        self.assertTrue(needs_english)
        self.assertEqual(status, "not_needed")

    def test_paste_current_clipboard_uses_ctrl_v(self) -> None:
        keyboard = FakeKeyboard()
        service = InputService(keyboard=keyboard)

        service.paste_current_clipboard()

        self.assertEqual(
            keyboard.events,
            [
                ("press", Key.ctrl),
                ("press", "v"),
                ("release", "v"),
                ("release", Key.ctrl),
            ],
        )

    def test_code_mode_builds_skip_indices_for_expected_indentation(self) -> None:
        text = (
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        run();\n"
            "    }\n"
            "}\n"
        )

        skip_indices = self.service._build_code_skip_indices(text)
        second_line_indent_index = text.index("    public")
        third_line_indent_index = text.index("        run")

        self.assertTrue(all(second_line_indent_index + offset in skip_indices for offset in range(4)))
        self.assertTrue(all(third_line_indent_index + offset in skip_indices for offset in range(8)))

    def test_stabilize_code_text_normalizes_tabs_and_trailing_spaces(self) -> None:
        text = "def main():\n\tprint('ok') \n    \n"

        stabilized = self.service.stabilize_code_text(text)

        self.assertEqual(stabilized, "def main():\n    print('ok')\n\n")

    def test_plain_text_mode_does_not_skip_indentation(self) -> None:
        fake_windows_input = FakeWindowsUnicodeInput()
        self.service.windows_unicode_input = fake_windows_input

        self.service.type_text("第一行\n    第二行", interval=0)

        self.assertIn(" ", fake_windows_input.typed_chars)


class WindowsUnicodeInputTests(unittest.TestCase):
    def test_recognizes_english_keyboard_layout(self) -> None:
        windows_input = WindowsUnicodeInput.__new__(WindowsUnicodeInput)

        self.assertTrue(windows_input._is_english_layout(ENGLISH_LANGUAGE_ID))

    def test_recognizes_chinese_ime_english_mode(self) -> None:
        windows_input = WindowsUnicodeInput.__new__(WindowsUnicodeInput)
        windows_input.imm32 = FakeImm32(open_status=False, context=123)

        self.assertTrue(windows_input._is_ime_in_english_mode(456))
        self.assertEqual(windows_input.imm32.release_calls, [(456, 123)])

    def test_treats_open_ime_as_non_english_mode(self) -> None:
        windows_input = WindowsUnicodeInput.__new__(WindowsUnicodeInput)
        windows_input.imm32 = FakeImm32(open_status=True, context=123)

        self.assertFalse(windows_input._is_ime_in_english_mode(456))

    def test_returns_false_when_ime_context_is_unavailable(self) -> None:
        windows_input = WindowsUnicodeInput.__new__(WindowsUnicodeInput)
        windows_input.imm32 = FakeImm32(open_status=False, context=0)

        self.assertFalse(windows_input._is_ime_in_english_mode(456))


if __name__ == "__main__":
    unittest.main()
