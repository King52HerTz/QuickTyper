import unittest

from models.input_task import TaskStatus
from models.settings import AppSettings
from services.task_service import TaskService


class FakeInputService:
    def __init__(self) -> None:
        self.typed_text = ""
        self.prepare_text = ""
        self.prepare_status = "already_english"
        self.paste_calls = 0
        self.stabilized_text = ""
        self.code_speed_mode = ""

    def looks_like_code(self, text: str) -> bool:
        return "class " in text or "def " in text

    def prepare_for_typing(self, text: str = "") -> tuple[bool, str]:
        self.prepare_text = text
        needs_english_layout = any(
            char.isascii() and char not in (" ", "\t", "\n", "\r")
            for char in text
        )
        return needs_english_layout, (
            self.prepare_status if needs_english_layout else "not_needed"
        )

    def type_text(
        self,
        text: str,
        interval: float,
        should_stop=None,
        progress_callback=None,
        code_speed_mode="turbo",
    ) -> None:
        self.typed_text = text
        self.code_speed_mode = code_speed_mode
        if progress_callback:
            progress_callback(len(text), len(text))

    def stabilize_code_text(self, text: str) -> str:
        self.stabilized_text = text.replace("\t", "    ").replace(" \n", "\n")
        return self.stabilized_text

    def paste_current_clipboard(self) -> None:
        self.paste_calls += 1


class FakeClipboardService:
    def __init__(self) -> None:
        self.current_text = ""
        self.written_texts = []

    def get_text_or_empty(self) -> str:
        return self.current_text

    def write_text(self, text: str) -> None:
        self.written_texts.append(text)
        self.current_text = text


class TaskServiceTests(unittest.TestCase):
    def test_code_input_auto_preserves_newlines_when_setting_is_disabled(self) -> None:
        input_service = FakeInputService()
        service = TaskService(input_service=input_service)
        service._wait_for_target_click = lambda: None
        updates = []

        service._run_task(
            lambda: "public class Main {\n    public static void main(String[] args) {\n    }\n}",
            AppSettings(preserve_newlines=False),
            lambda task, message: updates.append((task, message)),
        )

        self.assertIn("\n", input_service.typed_text)
        self.assertIn("public class Main", input_service.prepare_text)
        self.assertIn("public class Main", input_service.stabilized_text)
        self.assertEqual(updates[0][0].status, TaskStatus.WAITING_TARGET)
        self.assertIn("自动保留换行", updates[0][1])
        self.assertEqual(updates[-1][0].status, TaskStatus.COMPLETED)

    def test_code_mode_stabilizes_indentation_before_typing(self) -> None:
        input_service = FakeInputService()
        service = TaskService(input_service=input_service)
        service._wait_for_target_click = lambda: None

        service._run_task(
            lambda: "def main():\n\tprint('ok') \n",
            AppSettings(countdown_seconds=0),
            lambda task, message: None,
        )

        self.assertEqual(input_service.stabilized_text, "def main():\n    print('ok')\n")
        self.assertEqual(input_service.typed_text, "def main():\n    print('ok')\n")

    def test_passes_code_speed_mode_to_input_service(self) -> None:
        input_service = FakeInputService()
        service = TaskService(input_service=input_service)
        service._wait_for_target_click = lambda: None

        service._run_task(
            lambda: "def main():\n    print('ok')\n",
            AppSettings(countdown_seconds=0, code_speed_mode="balanced"),
            lambda task, message: None,
        )

        self.assertEqual(input_service.code_speed_mode, "balanced")

    def test_code_mode_uses_keyboard_typing_instead_of_clipboard_paste(self) -> None:
        input_service = FakeInputService()
        clipboard_service = FakeClipboardService()
        clipboard_service.current_text = "old clipboard"
        service = TaskService(input_service=input_service, clipboard_service=clipboard_service)
        service._wait_for_target_click = lambda: None

        service._run_task(
            lambda: "public class Main {\n    public static void main(String[] args) {\n    }\n}",
            AppSettings(countdown_seconds=0),
            lambda task, message: None,
        )

        self.assertIn("public class Main", input_service.typed_text)
        self.assertEqual(input_service.paste_calls, 0)
        self.assertEqual(clipboard_service.current_text, "old clipboard")
        self.assertEqual(clipboard_service.written_texts, [])

    def test_continues_mixed_text_when_english_layout_is_not_ready(self) -> None:
        input_service = FakeInputService()
        input_service.prepare_status = "failed"
        service = TaskService(input_service=input_service)
        service._wait_for_target_click = lambda: None
        updates = []

        service._run_task(
            lambda: "中文 abc",
            AppSettings(countdown_seconds=0),
            lambda task, message: updates.append((task, message)),
        )

        self.assertEqual(updates[-1][0].status, TaskStatus.COMPLETED)
        self.assertEqual(input_service.typed_text, "中文 abc")
        self.assertIn("中文 abc", input_service.prepare_text)

    def test_continues_code_text_when_english_layout_is_not_ready(self) -> None:
        input_service = FakeInputService()
        input_service.prepare_status = "failed"
        service = TaskService(input_service=input_service)
        service._wait_for_target_click = lambda: None
        updates = []

        service._run_task(
            lambda: "public class Main {\n    public static void main(String[] args) {\n    }\n}",
            AppSettings(countdown_seconds=0),
            lambda task, message: updates.append((task, message)),
        )

        self.assertEqual(updates[-1][0].status, TaskStatus.COMPLETED)
        self.assertIn("public class Main", input_service.typed_text)
        self.assertIn("public class Main", input_service.prepare_text)


if __name__ == "__main__":
    unittest.main()
