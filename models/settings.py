from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass
class AppSettings:
    countdown_seconds: int = 3
    char_interval: float = 0.01
    preserve_newlines: bool = True
    hotkey_enabled: bool = True
    code_speed_mode: str = "turbo"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppSettings":
        return cls(
            countdown_seconds=int(data.get("countdown_seconds", 3)),
            char_interval=float(data.get("char_interval", 0.01)),
            preserve_newlines=bool(data.get("preserve_newlines", True)),
            hotkey_enabled=bool(data.get("hotkey_enabled", True)),
            code_speed_mode=str(data.get("code_speed_mode", "turbo")),
        )
