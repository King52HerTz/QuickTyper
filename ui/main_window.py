import tkinter as tk
from tkinter import messagebox, ttk

from models.input_task import InputTask, TaskStatus
from services.hotkey_service import HotkeyService
from services.settings_service import SettingsService
from services.task_service import TaskService
from ui.settings_dialog import SettingsDialog


class MainWindow:
    def __init__(self, root: tk.Tk, settings_service: SettingsService) -> None:
        self.root = root
        self.settings_service = settings_service
        self.settings = self.settings_service.load()
        self.task_service = TaskService()
        self.hotkey_service = HotkeyService(self._on_hotkey_trigger)

        self.bg_color = "#f4f7fb"
        self.card_color = "#ffffff"
        self.border_color = "#dbe4f0"
        self.primary_color = "#3b82f6"
        self.primary_dark = "#2563eb"
        self.primary_soft = "#eff6ff"
        self.success_color = "#16a34a"
        self.danger_color = "#dc2626"
        self.text_color = "#1f2937"
        self.subtle_text_color = "#6b7280"
        self.last_task_status = TaskStatus.IDLE
        self.toast_window: tk.Toplevel | None = None
        self.toast_after_id: str | None = None
        self.waiting_overlay: tk.Toplevel | None = None

        self.root.title("自动输入助手")
        self.root.geometry("700x650")
        self.root.minsize(560, 520)
        self.root.config(bg=self.bg_color)

        self._build_styles()
        self._build_widgets()

        if self.settings.hotkey_enabled:
            self.hotkey_service.start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.bind("<Configure>", self._on_root_configure)

    def _build_styles(self) -> None:
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure(
            "Primary.TButton",
            font=("Microsoft YaHei UI", 10, "bold"),
            foreground="white",
            background=self.primary_color,
            borderwidth=0,
            padding=(10, 8),
        )
        self.style.map(
            "Primary.TButton",
            background=[("active", self.primary_dark), ("disabled", "#9ca3af")],
            foreground=[("disabled", "#eef2ff")],
        )
        self.style.configure(
            "Secondary.TButton",
            font=("Microsoft YaHei UI", 10),
            foreground=self.text_color,
            background=self.primary_soft,
            borderwidth=0,
            padding=(10, 8),
        )
        self.style.map(
            "Secondary.TButton",
            background=[("active", "#dbeafe"), ("disabled", "#e5e7eb")],
            foreground=[("disabled", "#9ca3af")],
        )
        self.style.configure(
            "Ghost.TButton",
            font=("Microsoft YaHei UI", 9),
            foreground="#334155",
            background="#f8fafc",
            borderwidth=0,
            padding=(8, 6),
        )
        self.style.map(
            "Ghost.TButton",
            background=[("active", "#e2e8f0"), ("disabled", "#f1f5f9")],
            foreground=[("disabled", "#9ca3af")],
        )
        self.style.configure(
            "Danger.TButton",
            font=("Microsoft YaHei UI", 10, "bold"),
            foreground="white",
            background=self.danger_color,
            borderwidth=0,
            padding=(10, 8),
        )
        self.style.map(
            "Danger.TButton",
            background=[("active", "#b91c1c"), ("disabled", "#fca5a5")],
            foreground=[("disabled", "#fff1f2")],
        )
        self.style.configure(
            "App.Horizontal.TProgressbar",
            troughcolor="#e5edf8",
            background=self.success_color,
            bordercolor="#e5edf8",
            lightcolor=self.success_color,
            darkcolor=self.success_color,
            thickness=10,
        )

    def _build_widgets(self) -> None:
        container = tk.Frame(self.root, bg=self.bg_color, padx=18, pady=16)
        container.pack(fill="both", expand=True)

        header = tk.Frame(container, bg=self.bg_color)
        header.pack(fill="x")

        tk.Label(
            header,
            text="自动输入助手",
            font=("Microsoft YaHei UI", 22, "bold"),
            bg=self.bg_color,
            fg=self.text_color,
        ).pack(anchor="w")
        tk.Label(
            header,
            text="把内容粘贴到输入框，点击开始输入，然后用鼠标点一下需要输入内容的文本框。",
            font=("Microsoft YaHei UI", 10),
            bg=self.bg_color,
            fg=self.subtle_text_color,
        ).pack(anchor="w", pady=(6, 0))
        tk.Label(
            header,
            text="提示：输入英文内容或代码前，请先手动切换为英文输入法。",
            font=("Microsoft YaHei UI", 10, "bold"),
            bg="#fef2f2",
            fg=self.danger_color,
            anchor="w",
            justify="left",
            padx=10,
            pady=8,
        ).pack(anchor="w", fill="x", pady=(10, 0))

        editor_card = tk.Frame(
            container,
            bg=self.card_color,
            highlightbackground=self.border_color,
            highlightthickness=1,
            bd=0,
        )
        editor_card.pack(fill="both", expand=True, pady=(14, 10))

        editor_header = tk.Frame(editor_card, bg=self.card_color, padx=14, pady=12)
        editor_header.pack(fill="x")
        tk.Label(
            editor_header,
            text="输入内容",
            font=("Microsoft YaHei UI", 13, "bold"),
            bg=self.card_color,
            fg=self.text_color,
        ).pack(side="left")

        editor_tools = tk.Frame(editor_header, bg=self.card_color)
        editor_tools.pack(side="right")

        self.import_editor_button = ttk.Button(
            editor_tools,
            text="导入剪贴板",
            style="Secondary.TButton",
            command=self.import_clipboard_to_textbox,
        )
        self.import_editor_button.pack(side="right")

        self.clear_button = ttk.Button(
            editor_tools,
            text="清空",
            style="Ghost.TButton",
            command=self.clear_textbox,
        )
        self.clear_button.pack(side="right", padx=(0, 8))

        text_frame = tk.Frame(
            editor_card,
            bg="#eef4ff",
            highlightbackground="#bfdbfe",
            highlightthickness=1,
            padx=2,
            pady=2,
        )
        text_frame.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        self.textbox = tk.Text(
            text_frame,
            height=10,
            font=("Consolas", 12),
            wrap="word",
            bg="#ffffff",
            fg=self.text_color,
            bd=0,
            insertbackground=self.primary_dark,
            padx=14,
            pady=14,
            undo=True,
        )
        self.textbox.pack(fill="both", expand=True, side="left")

        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=self.textbox.yview)
        scrollbar.pack(fill="y", side="right")
        self.textbox.configure(yscrollcommand=scrollbar.set)

        action_card = tk.Frame(
            container,
            bg=self.card_color,
            highlightbackground=self.border_color,
            highlightthickness=1,
            bd=0,
            padx=14,
            pady=12,
        )
        action_card.pack(fill="x")

        button_row = tk.Frame(action_card, bg=self.card_color)
        button_row.pack(fill="x")
        button_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.input_button = ttk.Button(
            button_row,
            text="开始输入",
            style="Primary.TButton",
            command=self.start_input,
        )
        self.input_button.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        self.settings_button = ttk.Button(
            button_row,
            text="设置",
            style="Secondary.TButton",
            command=self.open_settings,
        )
        self.settings_button.grid(row=0, column=1, padx=6, sticky="ew")

        self.stop_button = ttk.Button(
            button_row,
            text="停止输入",
            style="Danger.TButton",
            command=self.stop_input,
            state=tk.DISABLED,
        )
        self.stop_button.grid(row=0, column=2, padx=(6, 0), sticky="ew")

        progress_wrap = tk.Frame(action_card, bg=self.card_color)
        progress_wrap.pack(fill="x", pady=(12, 6))

        self.progress_label = tk.Label(
            progress_wrap,
            text="当前进度：0/0",
            font=("Microsoft YaHei UI", 10),
            bg=self.card_color,
            fg=self.subtle_text_color,
        )
        self.progress_label.pack(anchor="w")

        self.progress_bar = ttk.Progressbar(
            progress_wrap,
            style="App.Horizontal.TProgressbar",
            maximum=100,
            value=0,
        )
        self.progress_bar.pack(fill="x", pady=(8, 0))

        self.bottom_label = tk.Label(
            action_card,
            text="准备就绪：先粘贴内容，点开始输入，再点目标文本框。",
            font=("Microsoft YaHei UI", 10),
            bg="#f8fafc",
            fg="#475569",
            justify="left",
            anchor="w",
            padx=12,
            pady=10,
            wraplength=560,
        )
        self.bottom_label.pack(fill="x", pady=(8, 0))

    def import_clipboard_to_textbox(self) -> None:
        try:
            clipboard_text = self.task_service.clipboard_service.read_text()
        except Exception as exc:
            messagebox.showerror("读取失败", f"读取剪贴板失败：{exc}", parent=self.root)
            self.bottom_label.config(text=f"读取剪贴板失败：{exc}")
            return

        if not clipboard_text.strip():
            self._show_toast("剪贴板里暂时没有可导入的内容。")
            self.bottom_label.config(text="剪贴板是空的，暂时没有导入内容。")
            return

        self.textbox.delete("1.0", tk.END)
        self.textbox.insert("1.0", clipboard_text)
        self.textbox.focus_set()
        self.bottom_label.config(text="已把剪贴板内容导入文本框，可以直接开始输入。")
        self._show_toast("已导入剪贴板内容。", level="success")

    def clear_textbox(self) -> None:
        text = self.textbox.get("1.0", "end-1c")
        if not text:
            self._show_toast("文本框已经是空的，不需要再清空。")
            self.bottom_label.config(text="文本框已经是空的，不需要再清空。")
            return

        confirmed = messagebox.askyesno(
            "确认清空",
            "确定要清空当前文本框内容吗？",
            parent=self.root,
        )
        if not confirmed:
            self.bottom_label.config(text="已取消清空，当前内容保持不变。")
            self._show_toast("已取消清空。")
            return

        self.textbox.delete("1.0", tk.END)
        self.textbox.focus_set()
        self.progress_bar.configure(value=0)
        self.progress_label.config(text="当前进度：0/0")
        self.bottom_label.config(text="已清空文本框。")
        self._show_toast("已清空文本框。", level="success")

    def start_input(self) -> None:
        text = self.textbox.get("1.0", "end-1c")
        if not text.strip():
            messagebox.showwarning("提示", "请先输入或导入要自动输入的内容。", parent=self.root)
            self.textbox.focus_set()
            self.bottom_label.config(text="请先准备好要输入的内容。")
            return

        confirmed = messagebox.askokcancel(
            "开始输入",
            "关闭这个提示后，程序会进入等待状态。\n请立即用鼠标点一下目标输入框。",
            parent=self.root,
        )
        if not confirmed:
            self.bottom_label.config(text="已取消开始输入。")
            self._show_toast("已取消开始输入。")
            return

        self._submit_task(
            lambda: self.task_service.start_manual_input(
                text,
                self.settings,
                self._schedule_task_update,
            )
        )

    def stop_input(self) -> None:
        if not self.task_service.is_running():
            self._show_toast("当前没有正在执行的输入任务。")
            self.bottom_label.config(text="当前没有正在执行的输入任务。")
            return

        confirmed = messagebox.askyesno(
            "确认停止",
            "确定要停止当前输入任务吗？",
            parent=self.root,
        )
        if not confirmed:
            self.bottom_label.config(text="继续执行当前输入任务。")
            self._show_toast("继续执行当前输入任务。")
            return

        self.task_service.cancel_current_task()
        self.bottom_label.config(text="正在停止输入，请稍等...")

    def open_settings(self) -> None:
        if self.task_service.is_running():
            self.bottom_label.config(text="请等待当前输入任务结束后，再修改设置。")
            return

        dialog = SettingsDialog(self.root, self.settings)
        updated_settings = dialog.show()
        if updated_settings is None:
            return

        self.settings = updated_settings
        self.settings_service.save(self.settings)
        success_message = (
            f"设置已保存：倒计时 {self.settings.countdown_seconds} 秒，"
            f"输入间隔 {self.settings.char_interval} 秒，"
            f"{'保留换行已开启' if self.settings.preserve_newlines else '保留换行已关闭'}，"
            f"代码速度 {self._get_code_speed_mode_text()}。"
        )
        self.bottom_label.config(text=success_message)
        self._show_toast("设置已保存。", level="success")

    def on_closing(self) -> None:
        if self.task_service.is_running():
            confirmed = messagebox.askyesno(
                "确认退出",
                "当前还有输入任务正在执行，确定要退出程序吗？",
                parent=self.root,
            )
            if not confirmed:
                self.bottom_label.config(text="已取消退出，当前输入任务继续执行。")
                self._show_toast("已取消退出。")
                return
        else:
            current_text = self.textbox.get("1.0", "end-1c")
            if current_text.strip():
                confirmed = messagebox.askyesno(
                    "确认退出",
                    "文本框里还有内容，确定要直接退出程序吗？",
                    parent=self.root,
                )
                if not confirmed:
                    self.bottom_label.config(text="已取消退出，当前内容仍然保留。")
                    self._show_toast("已取消退出，当前内容仍然保留。")
                    return

        self._hide_toast()
        self._hide_waiting_overlay()
        self.task_service.cancel_current_task()
        self.hotkey_service.stop()
        self.root.destroy()

    def _on_hotkey_trigger(self) -> None:
        self.root.after(
            0,
            lambda: self._submit_task(
                lambda: self.task_service.start_clipboard_input(
                    self.settings,
                    self._schedule_task_update,
                )
            ),
        )

    def _submit_task(self, starter) -> None:
        try:
            starter()
        except RuntimeError as exc:
            self.bottom_label.config(text=str(exc))
        except Exception as exc:
            self.bottom_label.config(text=f"任务启动失败：{exc}")

    def _schedule_task_update(self, task: InputTask, message: str) -> None:
        self.root.after(0, lambda: self._apply_task_update(task, message))

    def _apply_task_update(self, task: InputTask, message: str) -> None:
        previous_status = self.last_task_status
        self.last_task_status = task.status
        self.bottom_label.config(text=message)

        if task.total > 0:
            progress_value = (task.progress / task.total) * 100
            self.progress_label.config(text=f"当前进度：{task.progress}/{task.total}")
        else:
            progress_value = 0
            self.progress_label.config(text="当前进度：0/0")

        self.progress_bar.configure(value=progress_value)

        if task.status in (TaskStatus.WAITING_TARGET, TaskStatus.COUNTDOWN, TaskStatus.RUNNING):
            self.input_button.config(state=tk.DISABLED)
            self.settings_button.config(state=tk.DISABLED)
            self.import_editor_button.config(state=tk.DISABLED)
            self.clear_button.config(state=tk.DISABLED)
            self.stop_button.config(state=tk.NORMAL)
        else:
            self.input_button.config(state=tk.NORMAL)
            self.settings_button.config(state=tk.NORMAL)
            self.import_editor_button.config(state=tk.NORMAL)
            self.clear_button.config(state=tk.NORMAL)
            self.stop_button.config(state=tk.DISABLED)

        if task.status == TaskStatus.WAITING_TARGET:
            self._show_waiting_overlay()
        else:
            self._hide_waiting_overlay()

        if task.status == TaskStatus.COMPLETED and previous_status != TaskStatus.COMPLETED:
            self._show_toast("内容已经输入完成。", level="success", duration_ms=2200)
        elif task.status == TaskStatus.FAILED and previous_status != TaskStatus.FAILED:
            messagebox.showerror("输入失败", task.error_message or "输入任务执行失败。", parent=self.root)

    def _get_code_speed_mode_text(self) -> str:
        if self.settings.code_speed_mode == "balanced":
            return "普通"
        return "极速"

    def _show_toast(self, message: str, level: str = "info", duration_ms: int = 1800) -> None:
        self._hide_toast()
        self.root.update_idletasks()

        icon_text = "i"
        title_text = "提示"
        bg_color = "#eef2ff"
        fg_color = self.text_color
        border_color = "#bfdbfe"
        if level == "success":
            icon_text = "OK"
            title_text = "成功"
            bg_color = "#ecfdf5"
            fg_color = "#166534"
            border_color = "#86efac"
        elif level == "warning":
            icon_text = "!"
            title_text = "注意"
            bg_color = "#fffbeb"
            fg_color = "#92400e"
            border_color = "#fcd34d"

        toast = tk.Toplevel(self.root)
        toast.overrideredirect(True)
        toast.attributes("-topmost", True)
        toast.configure(bg=border_color)

        content = tk.Frame(toast, bg=bg_color, padx=12, pady=10)
        content.pack(padx=1, pady=1)

        header = tk.Frame(content, bg=bg_color)
        header.pack(anchor="w", fill="x")

        tk.Label(
            header,
            text=icon_text,
            bg=border_color,
            fg=fg_color,
            font=("Microsoft YaHei UI", 8, "bold"),
            width=3,
            padx=4,
            pady=2,
        ).pack(side="left")

        tk.Label(
            header,
            text=title_text,
            bg=bg_color,
            fg=fg_color,
            font=("Microsoft YaHei UI", 10, "bold"),
            padx=8,
        ).pack(side="left")

        tk.Label(
            content,
            text=message,
            bg=bg_color,
            fg=fg_color,
            font=("Microsoft YaHei UI", 10),
            justify="left",
            wraplength=220,
            anchor="w",
        ).pack(anchor="w", pady=(8, 0))

        toast.update_idletasks()

        self.toast_window = toast
        self._position_toast()
        self.toast_after_id = self.root.after(duration_ms, self._hide_toast)

    def _hide_toast(self) -> None:
        if self.toast_after_id is not None:
            self.root.after_cancel(self.toast_after_id)
            self.toast_after_id = None
        if self.toast_window is not None:
            try:
                self.toast_window.destroy()
            except tk.TclError:
                pass
            self.toast_window = None

    def _show_waiting_overlay(self) -> None:
        if self.waiting_overlay is not None:
            self._position_waiting_overlay()
            return

        overlay = tk.Toplevel(self.root)
        overlay.overrideredirect(True)
        overlay.attributes("-topmost", True)
        overlay.configure(bg="#2563eb")

        content = tk.Frame(overlay, bg="#eff6ff", padx=18, pady=14)
        content.pack(padx=2, pady=2)

        tk.Label(
            content,
            text="下一步",
            bg="#eff6ff",
            fg="#1d4ed8",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).pack(anchor="w")

        tk.Label(
            content,
            text="请立即用鼠标点一下目标输入框",
            bg="#eff6ff",
            fg=self.text_color,
            font=("Microsoft YaHei UI", 12, "bold"),
        ).pack(anchor="w", pady=(8, 0))

        tk.Label(
            content,
            text="点完后程序会自动继续。",
            bg="#eff6ff",
            fg=self.subtle_text_color,
            font=("Microsoft YaHei UI", 10),
        ).pack(anchor="w", pady=(6, 0))

        self.waiting_overlay = overlay
        self._position_waiting_overlay()

    def _hide_waiting_overlay(self) -> None:
        if self.waiting_overlay is not None:
            try:
                self.waiting_overlay.destroy()
            except tk.TclError:
                pass
            self.waiting_overlay = None

    def _position_toast(self) -> None:
        if self.toast_window is None:
            return
        self.root.update_idletasks()
        self.toast_window.update_idletasks()
        x = self.root.winfo_rootx() + self.root.winfo_width() - self.toast_window.winfo_width() - 20
        y = self.root.winfo_rooty() + self.root.winfo_height() - self.toast_window.winfo_height() - 20
        self.toast_window.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _position_waiting_overlay(self) -> None:
        if self.waiting_overlay is None:
            return
        self.root.update_idletasks()
        self.waiting_overlay.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - self.waiting_overlay.winfo_width()) // 2
        y = self.root.winfo_rooty() + 90
        self.waiting_overlay.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _on_root_configure(self, _event=None) -> None:
        self._position_toast()
        self._position_waiting_overlay()
