from collections.abc import Callable
from typing import Optional

from pynput.keyboard import Key, Listener


class HotkeyService:
    def __init__(self, on_trigger: Callable[[], None]) -> None:
        self.on_trigger = on_trigger
        self.ctrl_pressed = False
        self.shift_pressed = False
        self.trigger_armed = True
        self.listener: Optional[Listener] = None

    def start(self) -> None:
        if self.listener is not None:
            return

        self.listener = Listener(on_press=self._on_press, on_release=self._on_release)
        self.listener.start()

    def stop(self) -> None:
        if self.listener is None:
            return

        self.listener.stop()
        self.listener = None

    def _on_press(self, key: Key) -> None:
        if key in (Key.ctrl_l, Key.ctrl_r):
            self.ctrl_pressed = True
            return

        if key in (Key.shift_l, Key.shift_r):
            self.shift_pressed = True
            return

        key_char = getattr(key, "char", None)
        if key_char is None:
            return

        if key_char.lower() == "v" and self.ctrl_pressed and self.shift_pressed and self.trigger_armed:
            self.trigger_armed = False
            self.on_trigger()

    def _on_release(self, key: Key) -> None:
        if key in (Key.ctrl_l, Key.ctrl_r):
            self.ctrl_pressed = False
            return

        if key in (Key.shift_l, Key.shift_r):
            self.shift_pressed = False
            return

        key_char = getattr(key, "char", None)
        if key_char and key_char.lower() == "v":
            self.trigger_armed = True
