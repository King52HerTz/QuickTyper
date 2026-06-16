import platform
import time
from collections.abc import Callable
from typing import Optional

from pynput.keyboard import Controller, Key

from core.exceptions import InputCancelledError
from core.windows_unicode_input import WindowsUnicodeInput

CODE_HINT_TOKENS = (
    "class ",
    "public ",
    "private ",
    "protected ",
    "static ",
    "void ",
    "import ",
    "return ",
    "System.out",
    "def ",
    "function ",
    "const ",
    "let ",
    "var ",
    "if (",
    "for (",
    "while (",
    "else {",
    "try {",
    "catch (",
    "elif ",
    "else:",
    "try:",
    "except ",
    "finally:",
    "from ",
    "package ",
    "#include",
    "using ",
    "console.log(",
    "printf(",
    "=>",
)

CODE_LINE_PREFIXES = (
    "@",
    "class ",
    "public ",
    "private ",
    "protected ",
    "static ",
    "void ",
    "if ",
    "if(",
    "elif ",
    "else:",
    "for ",
    "for(",
    "while ",
    "while(",
    "switch ",
    "case ",
    "default:",
    "try:",
    "except ",
    "finally:",
    "return ",
    "import ",
    "from ",
    "#include",
    "using ",
    "package ",
    "const ",
    "let ",
    "var ",
    "function ",
    "interface ",
    "enum ",
)

CODE_OPERATOR_TOKENS = ("==", "!=", ">=", "<=", "&&", "||", "=>", "::")
IME_PREPARE_NOT_NEEDED = "not_needed"
IME_PREPARE_ALREADY_ENGLISH = "already_english"
IME_PREPARE_SWITCHED = "switched"
IME_PREPARE_FAILED = "failed"
CODE_SPEED_BALANCED = "balanced"
CODE_SPEED_TURBO = "turbo"


class InputService:
    def __init__(self, keyboard: Optional[Controller] = None) -> None:
        self.keyboard = keyboard or Controller()
        self.windows_unicode_input = None
        self._skip_next_existing_closer = False

        if platform.system() == "Windows":
            try:
                self.windows_unicode_input = WindowsUnicodeInput()
            except Exception:
                self.windows_unicode_input = None

    def type_text(
        self,
        text: str,
        interval: float,
        should_stop: Optional[Callable[[], bool]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        code_speed_mode: str = CODE_SPEED_TURBO,
    ) -> None:
        total = len(text)
        code_mode = self.looks_like_code(text)
        skip_indices = self._build_code_skip_indices(text) if code_mode else set()

        for current, char in enumerate(text, start=1):
            if should_stop and should_stop():
                raise InputCancelledError("输入已停止。")

            if current - 1 in skip_indices:
                pass
            else:
                if code_mode and _should_use_existing_code_closer_on_newline(
                    text, current - 1
                ):
                    self._accept_existing_code_closer()
                    self._skip_next_existing_closer = True
                elif code_mode and self._skip_next_existing_closer and _is_standalone_code_closer(
                    text, current - 1
                ):
                    self._skip_next_existing_closer = False
                else:
                    self._type_char(char, prefer_ascii_virtual_key=code_mode)

            if progress_callback:
                progress_callback(current, total)

            pause_seconds = self._get_pause_duration(
                text,
                current - 1,
                interval,
                code_mode,
                code_speed_mode,
            )
            if pause_seconds > 0:
                time.sleep(pause_seconds)

    def stabilize_code_text(self, text: str) -> str:
        if not text:
            return text
        if not self.looks_like_code(text):
            return text
        return _normalize_code_text(text)

    def prepare_for_typing(self, text: str = "") -> tuple[bool, str]:
        needs_english_layout = self.should_switch_to_english_layout(text)
        if self.windows_unicode_input is None:
            return needs_english_layout, (
                IME_PREPARE_FAILED if needs_english_layout else IME_PREPARE_NOT_NEEDED
            )

        status = self.windows_unicode_input.prepare_for_typing(
            needs_english_layout=needs_english_layout
        )
        time.sleep(0.05)
        return needs_english_layout, status

    def looks_like_code(self, text: str) -> bool:
        return looks_like_code(text)

    def should_switch_to_english_layout(self, text: str) -> bool:
        return any(_is_ascii_typing_char(char) for char in text)

    def _type_char(self, char: str, prefer_ascii_virtual_key: bool = False) -> None:
        if self.windows_unicode_input is not None:
            try:
                if prefer_ascii_virtual_key and _is_ascii_direct_key_char(char):
                    self.windows_unicode_input.type_ascii_char(char)
                    return
                self.windows_unicode_input.type_char(char)
                return
            except Exception:
                pass

        self.keyboard.type(char)

    def paste_current_clipboard(self) -> None:
        self.keyboard.press(Key.ctrl)
        self.keyboard.press("v")
        self.keyboard.release("v")
        self.keyboard.release(Key.ctrl)

    def _accept_existing_code_closer(self) -> None:
        self.keyboard.press(Key.down)
        self.keyboard.release(Key.down)
        self.keyboard.press(Key.end)
        self.keyboard.release(Key.end)

    def _build_code_skip_indices(self, text: str) -> set[int]:
        skip_indices: set[int] = set()
        indent_unit = _detect_indent_unit(text)
        previous_non_empty_line: Optional[str] = None
        position = 0

        for line in text.splitlines(keepends=True):
            line_text = line.rstrip("\r\n")
            skip_prefix = _get_code_indent_prefix_to_skip(
                previous_non_empty_line,
                line_text,
                indent_unit,
            )
            for offset in range(len(skip_prefix)):
                skip_indices.add(position + offset)

            if line_text.strip():
                previous_non_empty_line = line_text

            position += len(line)

        return skip_indices

    def _get_pause_duration(
        self,
        text: str,
        index: int,
        base_interval: float,
        code_mode: bool,
        code_speed_mode: str = CODE_SPEED_TURBO,
    ) -> float:
        char = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""
        previous_char = text[index - 1] if index > 0 else ""
        current_line = _get_current_line(text, index)
        next_line = _get_next_line(text, index)
        stripped_current_line = current_line.strip()
        stripped_next_line = next_line.strip()
        next_significant_char = _find_next_significant_char(text, index)

        if not code_mode:
            if char == "\n":
                return max(base_interval, 0.04)
            return max(base_interval, 0)

        if code_speed_mode == CODE_SPEED_BALANCED:
            return self._get_balanced_code_pause(
                base_interval,
                char,
                next_char,
                previous_char,
                stripped_current_line,
                stripped_next_line,
                next_significant_char,
                text,
                index,
            )

        if char == "\n":
            pause = max(base_interval, 0.018)
            if next_char in (" ", "\t"):
                pause = max(pause, 0.024)
            if stripped_next_line == "":
                pause = max(pause, 0.03)
            elif stripped_next_line.startswith(("}", "]", ")")):
                pause = max(pause, 0.028)
            elif stripped_current_line.endswith(("{", ":", "(", "[", ",")):
                pause = max(pause, 0.022)
            if previous_char == "\n":
                pause = max(pause, 0.035)
            return pause

        if char in "{}":
            pause = max(base_interval, 0.006)
            if next_char == "\n" or previous_char == "\n":
                pause = max(pause, 0.01)
            return pause

        if char in "[]()":
            pause = max(base_interval, 0.004)
            if next_char == "\n" or previous_char == "\n":
                pause = max(pause, 0.006)
            return pause

        if char == ";":
            pause = max(base_interval, 0.004)
            if next_char == "\n":
                pause = max(pause, 0.008)
            return pause

        if char == "," and next_significant_char not in ("", "\n", "}", "]", ")"):
            return max(base_interval, 0.003)

        if char == ":" and next_char == "\n":
            return max(base_interval, 0.008)

        if char in (")", "]") and next_significant_char in ("{", ":"):
            return max(base_interval, 0.006)

        if char in (" ", "\t") and _is_leading_code_whitespace(text, index):
            if next_char in (" ", "\t"):
                return max(base_interval * 0.25, 0.001)
            return max(base_interval, 0.002)

        return max(base_interval, 0)

    def _get_balanced_code_pause(
        self,
        base_interval: float,
        char: str,
        next_char: str,
        previous_char: str,
        stripped_current_line: str,
        stripped_next_line: str,
        next_significant_char: str,
        text: str,
        index: int,
    ) -> float:
        if char == "\n":
            pause = max(base_interval, 0.045)
            if next_char in (" ", "\t"):
                pause = max(pause, 0.06)
            if stripped_next_line == "":
                pause = max(pause, 0.08)
            elif stripped_next_line.startswith(("}", "]", ")")):
                pause = max(pause, 0.065)
            elif stripped_current_line.endswith(("{", ":", "(", "[", ",")):
                pause = max(pause, 0.055)
            if previous_char == "\n":
                pause = max(pause, 0.09)
            return pause

        if char in "{}":
            pause = max(base_interval, 0.022)
            if next_char == "\n" or previous_char == "\n":
                pause = max(pause, 0.03)
            return pause

        if char in "[]()":
            pause = max(base_interval, 0.012)
            if next_char == "\n" or previous_char == "\n":
                pause = max(pause, 0.02)
            return pause

        if char == ";":
            pause = max(base_interval, 0.015)
            if next_char == "\n":
                pause = max(pause, 0.025)
            return pause

        if char == "," and next_significant_char not in ("", "\n", "}", "]", ")"):
            return max(base_interval, 0.008)

        if char == ":" and next_char == "\n":
            return max(base_interval, 0.025)

        if char in (")", "]") and next_significant_char in ("{", ":"):
            return max(base_interval, 0.02)

        if char in (" ", "\t") and _is_leading_code_whitespace(text, index):
            if next_char in (" ", "\t"):
                return max(base_interval * 0.5, 0.004)
            return max(base_interval, 0.008)

        return max(base_interval, 0)


def looks_like_code(text: str) -> bool:
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line for line in normalized_text.split("\n") if line.strip()]
    if len(lines) < 2:
        return False

    token_hits = sum(1 for token in CODE_HINT_TOKENS if token in normalized_text)
    structural_hits = normalized_text.count("{") + normalized_text.count("}") + normalized_text.count(";")
    indented_lines = sum(1 for line in lines if line.startswith(("    ", "\t")))
    operator_hits = sum(normalized_text.count(token) for token in CODE_OPERATOR_TOKENS)
    code_like_lines = sum(1 for line in lines if _is_code_like_line(line))
    paired_symbol_hits = sum(
        1
        for left, right in (("{", "}"), ("(", ")"), ("[", "]"))
        if left in normalized_text and right in normalized_text
    )

    score = 0
    if token_hits >= 1:
        score += 2
    if structural_hits >= 3:
        score += 2
    elif structural_hits >= 1:
        score += 1
    if indented_lines >= 2:
        score += 1
    if operator_hits >= 2:
        score += 1
    if code_like_lines >= 2:
        score += 2
    elif code_like_lines == 1:
        score += 1
    if paired_symbol_hits >= 2:
        score += 1

    return score >= 3


def _is_code_like_line(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False

    if stripped.startswith(CODE_LINE_PREFIXES):
        return True

    if stripped.startswith(("}", "]", ")", "//", "/*", "* ")):
        return True

    if stripped.endswith(("{", "}", ";", ":")):
        return True

    if "=" in stripped and any(token in stripped for token in ("(", ")", "[", "]", "{", "}")):
        return True

    return False


def _get_current_line(text: str, index: int) -> str:
    line_start = text.rfind("\n", 0, index) + 1
    line_end = text.find("\n", index)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end]


def _get_next_line(text: str, index: int) -> str:
    next_newline_index = text.find("\n", index)
    if next_newline_index == -1:
        return ""

    line_start = next_newline_index + 1
    line_end = text.find("\n", line_start)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end]


def _get_previous_non_empty_line(text: str, line_start: int) -> Optional[str]:
    if line_start <= 0:
        return None

    previous_lines = text[: max(line_start - 1, 0)].split("\n")
    for line in reversed(previous_lines):
        if line.strip():
            return line
    return None


def _find_next_significant_char(text: str, index: int) -> str:
    for current in text[index + 1:]:
        if current not in (" ", "\t"):
            return current
    return ""


def _find_previous_significant_char(text: str, index: int) -> str:
    for current in reversed(text[:index]):
        if current not in (" ", "\t"):
            return current
    return ""


def _get_line_number(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def _get_column_number(text: str, index: int) -> int:
    line_start = text.rfind("\n", 0, index) + 1
    return index - line_start + 1


def _is_standalone_code_closer(text: str, index: int) -> bool:
    if index < 0 or index >= len(text) or text[index] not in ("}", "]", ")"):
        return False

    line_text = _get_current_line(text, index)
    if line_text.strip() != text[index]:
        return False

    return _get_column_number(text, index) == len(line_text)


def _should_use_existing_code_closer_on_newline(text: str, index: int) -> bool:
    if index < 0 or index >= len(text) or text[index] != "\n":
        return False

    next_line = _get_next_line(text, index)
    return next_line.strip() in ("}", "]", ")")


def _is_ascii_typing_char(char: str) -> bool:
    if not char or not char.isascii():
        return False

    return char not in (" ", "\t", "\n", "\r")


def _is_ascii_direct_key_char(char: str) -> bool:
    if not char or not char.isascii():
        return False

    return char not in ("\n", "\r", "\t", "\b", "{", "}", "(", ")", "[", "]")


def _get_code_indent_prefix_to_skip(
    previous_non_empty_line: Optional[str],
    current_line: str,
    indent_unit: str,
) -> str:
    if previous_non_empty_line is None or not current_line.strip():
        return ""

    current_indent = _get_leading_whitespace(current_line)
    if not current_indent:
        return ""

    expected_indent = _estimate_editor_indent(
        previous_non_empty_line,
        current_line,
        indent_unit,
    )
    if expected_indent and current_indent.startswith(expected_indent):
        return expected_indent

    return ""


def _normalize_code_text(text: str) -> str:
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized_lines = []

    for line in normalized_text.split("\n"):
        leading_whitespace = _get_leading_whitespace(line)
        content = line[len(leading_whitespace):]

        if not content.strip():
            normalized_lines.append("")
            continue

        normalized_indent = leading_whitespace.replace("\t", "    ")
        normalized_lines.append(normalized_indent + content.rstrip(" \t"))

    return "\n".join(normalized_lines)


def _estimate_editor_indent(previous_non_empty_line: str, current_line: str, indent_unit: str) -> str:
    previous_indent = _get_leading_whitespace(previous_non_empty_line)
    previous_stripped = previous_non_empty_line.strip()
    current_stripped = current_line.lstrip(" \t")

    expected_indent = previous_indent
    if previous_stripped.endswith(("{", "(", "[", ":")):
        expected_indent = previous_indent + indent_unit
    elif current_stripped.startswith(("}", "]", ")")) and previous_indent.endswith(indent_unit):
        expected_indent = previous_indent[: -len(indent_unit)]

    return expected_indent


def _detect_indent_unit(text: str) -> str:
    indents = []
    has_tab_indent = False

    for line in text.splitlines():
        if not line.strip():
            continue

        indent = _get_leading_whitespace(line)
        if not indent:
            continue

        if indent.startswith("\t"):
            has_tab_indent = True
            break

        if set(indent) == {" "}:
            indents.append(len(indent))

    if has_tab_indent:
        return "\t"

    if indents:
        return " " * min(indents)

    return "    "


def _get_leading_whitespace(line: str) -> str:
    return line[: len(line) - len(line.lstrip(" \t"))]


def _is_leading_code_whitespace(text: str, index: int) -> bool:
    if index < 0 or index >= len(text) or text[index] not in (" ", "\t"):
        return False

    line_start = text.rfind("\n", 0, index) + 1
    return all(char in (" ", "\t") for char in text[line_start : index + 1])
