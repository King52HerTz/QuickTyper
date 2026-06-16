from dataclasses import dataclass
from enum import Enum
from typing import Optional


class TaskStatus(str, Enum):
    IDLE = "idle"
    WAITING_TARGET = "waiting_target"
    COUNTDOWN = "countdown"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class InputTask:
    source_text: str = ""
    processed_text: str = ""
    status: TaskStatus = TaskStatus.IDLE
    progress: int = 0
    total: int = 0
    error_message: Optional[str] = None
