import ctypes
import json
from ctypes import wintypes
from pathlib import Path
from urllib import request


INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_RETURN = 0x0D
VK_TAB = 0x09
VK_BACK = 0x08
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12

WM_INPUTLANGCHANGEREQUEST = 0x0050
KLF_ACTIVATE = 0x00000001
ENGLISH_LAYOUT_ID = "00000409"
ENGLISH_LANGUAGE_ID = 0x0409
IME_PREPARE_NOT_NEEDED = "not_needed"
IME_PREPARE_ALREADY_ENGLISH = "already_english"
IME_PREPARE_FAILED = "failed"

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("value",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("value", INPUT_UNION),
    ]


class WindowsUnicodeInput:
    def __init__(self) -> None:
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.imm32 = ctypes.WinDLL("imm32", use_last_error=True)
        self.english_layout = self.user32.LoadKeyboardLayoutW(ENGLISH_LAYOUT_ID, KLF_ACTIVATE)

    def prepare_for_typing(self, needs_english_layout: bool = False) -> str:
        if not needs_english_layout or not self.english_layout:
            return IME_PREPARE_NOT_NEEDED

        foreground_window = self.user32.GetForegroundWindow()
        if not foreground_window:
            return IME_PREPARE_FAILED

        thread_id = self.user32.GetWindowThreadProcessId(foreground_window, None)
        current_layout = self.user32.GetKeyboardLayout(thread_id)
        ime_english_mode = self._is_ime_in_english_mode(foreground_window)
        if self._is_english_layout(current_layout):
            return IME_PREPARE_ALREADY_ENGLISH

        if ime_english_mode:
            return IME_PREPARE_ALREADY_ENGLISH

        return IME_PREPARE_FAILED

    def type_char(self, char: str) -> None:
        # #region debug-point D:type-char-entry
        if char in ("{", "}", "\n"):
            _report_debug_event("D", "core/windows_unicode_input.py:78", "[DEBUG] windows unicode input type_char entry", {"char": repr(char)})
        # #endregion
        if char == "\n":
            self._send_virtual_key(VK_RETURN)
            return

        if char == "\t":
            self._send_virtual_key(VK_TAB)
            return

        if char == "\b":
            self._send_virtual_key(VK_BACK)
            return

        utf16_bytes = char.encode("utf-16-le")
        for index in range(0, len(utf16_bytes), 2):
            code_unit = int.from_bytes(utf16_bytes[index:index + 2], "little")
            self._send_unicode_unit(code_unit)

    def type_ascii_char(self, char: str) -> None:
        # #region debug-point C:type-ascii-entry
        if char in ("{", "}", "(", ")", "[", "]"):
            _report_debug_event("C", "core/windows_unicode_input.py:99", "[DEBUG] windows unicode input type_ascii_char entry", {"char": repr(char)})
        # #endregion
        if not char or not char.isascii():
            raise ValueError("只支持 ASCII 字符。")

        key_state = self.user32.VkKeyScanExW(ord(char), self.english_layout)
        if key_state == -1:
            raise ValueError("当前字符无法映射到英文键盘布局。")

        virtual_key = key_state & 0xFF
        modifier_state = (key_state >> 8) & 0xFF
        modifier_keys = []

        if modifier_state & 1:
            modifier_keys.append(VK_SHIFT)
        if modifier_state & 2:
            modifier_keys.append(VK_CONTROL)
        if modifier_state & 4:
            modifier_keys.append(VK_MENU)

        for modifier in modifier_keys:
            self._send_virtual_key_down(modifier)

        self._send_virtual_key(virtual_key)

        for modifier in reversed(modifier_keys):
            self._send_virtual_key_up(modifier)

    def _send_unicode_unit(self, code_unit: int) -> None:
        press_input = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(wVk=0, wScan=code_unit, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0),
        )
        release_input = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(
                wVk=0,
                wScan=code_unit,
                dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
                time=0,
                dwExtraInfo=0,
            ),
        )
        self._send_inputs(press_input, release_input)

    def _send_virtual_key(self, virtual_key: int) -> None:
        self._send_virtual_key_down(virtual_key)
        self._send_virtual_key_up(virtual_key)

    def _send_virtual_key_down(self, virtual_key: int) -> None:
        press_input = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(wVk=virtual_key, wScan=0, dwFlags=0, time=0, dwExtraInfo=0),
        )
        self._send_inputs(press_input)

    def _send_virtual_key_up(self, virtual_key: int) -> None:
        release_input = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(wVk=virtual_key, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0),
        )
        self._send_inputs(release_input)

    def _send_inputs(self, *inputs_to_send: INPUT) -> None:
        array_type = INPUT * len(inputs_to_send)
        sent = self.user32.SendInput(
            len(inputs_to_send),
            array_type(*inputs_to_send),
            ctypes.sizeof(INPUT),
        )
        if sent != len(inputs_to_send):
            raise ctypes.WinError(ctypes.get_last_error())

    def _is_english_layout(self, keyboard_layout: int) -> bool:
        return (keyboard_layout & 0xFFFF) == ENGLISH_LANGUAGE_ID

    def _is_ime_in_english_mode(self, foreground_window: int) -> bool:
        if not foreground_window:
            return False

        input_context = self.imm32.ImmGetContext(foreground_window)
        if not input_context:
            return False

        try:
            return not bool(self.imm32.ImmGetOpenStatus(input_context))
        finally:
            self.imm32.ImmReleaseContext(foreground_window, input_context)


def _report_debug_event(hypothesis_id: str, location: str, message: str, data: dict) -> None:
    _env_path = Path(".dbg/pta-brace-echo.env")
    _url = "http://127.0.0.1:7777/event"
    _session_id = "pta-brace-echo"
    try:
        if _env_path.exists():
            for _line in _env_path.read_text(encoding="utf-8").splitlines():
                if _line.startswith("DEBUG_SERVER_URL="):
                    _url = _line.split("=", 1)[1].strip() or _url
                elif _line.startswith("DEBUG_SESSION_ID="):
                    _session_id = _line.split("=", 1)[1].strip() or _session_id
        request.urlopen(
            request.Request(
                _url,
                data=json.dumps(
                    {
                        "sessionId": _session_id,
                        "runId": "post-fix",
                        "hypothesisId": hypothesis_id,
                        "location": location,
                        "msg": message,
                        "data": data,
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            ),
            timeout=0.2,
        ).read()
    except Exception:
        pass
