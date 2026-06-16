import threading
from collections.abc import Callable
from dataclasses import replace
from typing import Optional

from pynput.mouse import Button, Listener as MouseListener

from core.exceptions import InputCancelledError
from core.text_processor import process_text
from models.input_task import InputTask, TaskStatus
from models.settings import AppSettings
from services.clipboard_service import ClipboardService
from services.input_service import InputService

TaskCallback = Callable[[InputTask, str], None]


class TaskService:
    def __init__(
        self,
        input_service: Optional[InputService] = None,
        clipboard_service: Optional[ClipboardService] = None,
    ) -> None:
        self.input_service = input_service or InputService()
        self.clipboard_service = clipboard_service or ClipboardService()
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()
        self._worker: Optional[threading.Thread] = None

    def is_running(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def start_manual_input(
        self,
        text: str,
        settings: AppSettings,
        on_update: TaskCallback,
    ) -> None:
        self._start_task(lambda: text, settings, on_update)

    def start_clipboard_input(
        self,
        settings: AppSettings,
        on_update: TaskCallback,
    ) -> None:
        self._start_task(self.clipboard_service.read_text, settings, on_update)

    def cancel_current_task(self) -> None:
        self._cancel_event.set()

    def _start_task(
        self,
        text_provider: Callable[[], str],
        settings: AppSettings,
        on_update: TaskCallback,
    ) -> None:
        with self._lock:
            if self.is_running():
                raise RuntimeError("已有输入任务正在执行，请先停止当前任务。")

            self._cancel_event = threading.Event()
            self._worker = threading.Thread(
                target=self._run_task,
                args=(text_provider, settings, on_update),
                daemon=True,
            )
            self._worker.start()

    def _run_task(
        self,
        text_provider: Callable[[], str],
        settings: AppSettings,
        on_update: TaskCallback,
    ) -> None:
        task = InputTask()

        try:
            task.source_text = text_provider()
            if not task.source_text:
                raise ValueError("没有可输入的内容。")

            code_mode = self.input_service.looks_like_code(task.source_text)
            effective_settings = settings
            auto_preserved_newlines = False
            if code_mode and not settings.preserve_newlines:
                effective_settings = replace(settings, preserve_newlines=True)
                auto_preserved_newlines = True

            task.processed_text = process_text(task.source_text, effective_settings)
            if code_mode:
                task.processed_text = self.input_service.stabilize_code_text(task.processed_text)
            if not task.processed_text:
                raise ValueError("处理后的文本为空，没有可输入的内容。")

            task.total = len(task.processed_text)
            task.status = TaskStatus.WAITING_TARGET
            if code_mode and auto_preserved_newlines:
                waiting_message = "已检测到代码内容，本次已自动保留换行。请先点击目标输入框，程序会用更稳的代码输入模式开始。"
            elif code_mode:
                waiting_message = "已检测到代码内容，请先点击目标输入框，程序会用更稳的代码输入模式开始。"
            else:
                waiting_message = "请先点击目标输入框，程序会在你点击后开始。"
            self._notify(on_update, task, waiting_message)
            self._wait_for_target_click()

            self.input_service.prepare_for_typing(task.processed_text)

            task.status = TaskStatus.COUNTDOWN
            countdown = max(settings.countdown_seconds, 0)
            if countdown > 0:
                for remaining in range(countdown, 0, -1):
                    self._raise_if_cancelled()
                    if code_mode:
                        message = f"代码输入模式已启用，{remaining} 秒后开始输入"
                    else:
                        message = f"已选中目标输入框，{remaining} 秒后开始输入"
                    self._notify(on_update, task, message)
                    if self._cancel_event.wait(1):
                        raise InputCancelledError("输入已停止。")

            task.status = TaskStatus.RUNNING
            running_prefix = "正在输入代码..." if code_mode else "正在输入..."
            self._notify(on_update, task, running_prefix)

            def handle_progress(current: int, total: int) -> None:
                task.progress = current
                if current == total or current % 10 == 0:
                    self._notify(on_update, task, f"{running_prefix}{current}/{total}")

            self.input_service.type_text(
                task.processed_text,
                interval=settings.char_interval,
                should_stop=self._cancel_event.is_set,
                progress_callback=handle_progress,
                code_speed_mode=settings.code_speed_mode,
            )

            task.progress = task.total
            task.status = TaskStatus.COMPLETED
            self._notify(on_update, task, "输入完成!")
        except InputCancelledError as exc:
            task.status = TaskStatus.CANCELLED
            task.error_message = str(exc)
            self._notify(on_update, task, "输入已停止。")
        except Exception as exc:
            task.status = TaskStatus.FAILED
            task.error_message = str(exc)
            self._notify(on_update, task, f"输入失败: {exc}")
        finally:
            with self._lock:
                self._worker = None

    def _notify(self, on_update: TaskCallback, task: InputTask, message: str) -> None:
        on_update(replace(task), message)

    def _raise_if_cancelled(self) -> None:
        if self._cancel_event.is_set():
            raise InputCancelledError("输入已停止。")

    def _wait_for_target_click(self) -> None:
        clicked_event = threading.Event()

        def on_click(_x: int, _y: int, button: Button, pressed: bool) -> Optional[bool]:
            if pressed and button == Button.left:
                clicked_event.set()
                return False
            return None

        listener = MouseListener(on_click=on_click)
        listener.start()
        try:
            while not clicked_event.wait(0.1):
                self._raise_if_cancelled()
        finally:
            listener.stop()
