import tkinter as tk
from tkinter import messagebox
from typing import Optional

from models.settings import AppSettings


class SettingsDialog:
    def __init__(self, parent: tk.Tk, settings: AppSettings) -> None:
        self.result: Optional[AppSettings] = None
        self.bg_color = "#f4f7fb"
        self.card_color = "#ffffff"
        self.border_color = "#dbe4f0"
        self.primary_color = "#3b82f6"
        self.primary_dark = "#2563eb"
        self.primary_soft = "#eff6ff"
        self.text_color = "#1f2937"
        self.subtle_text_color = "#6b7280"

        self.window = tk.Toplevel(parent)
        self.window.title("简单设置")
        self.window.geometry("520x660")
        self.window.minsize(440, 620)
        self.window.resizable(True, True)
        self.window.transient(parent)
        self.window.grab_set()
        self.window.configure(bg=self.bg_color)
        self.window.protocol("WM_DELETE_WINDOW", self._close)

        self.countdown_var = tk.StringVar(value=str(settings.countdown_seconds))
        self.interval_var = tk.StringVar(value=str(settings.char_interval))
        self.preserve_newlines_var = tk.BooleanVar(value=settings.preserve_newlines)
        self.code_speed_mode_var = tk.StringVar(value=settings.code_speed_mode)

        self._build_widgets()
        self._center_on_parent(parent)
        self.window.bind("<Escape>", lambda _event: self._close())
        self.window.bind("<Return>", lambda _event: self._save())

    def show(self) -> Optional[AppSettings]:
        self.window.wait_window()
        return self.result

    def _build_widgets(self) -> None:
        container = tk.Frame(self.window, bg=self.bg_color, padx=18, pady=18)
        container.pack(fill="both", expand=True)

        header = tk.Frame(container, bg=self.bg_color)
        header.pack(fill="x")

        tk.Label(
            header,
            text="简单设置",
            font=("Microsoft YaHei UI", 18, "bold"),
            bg=self.bg_color,
            fg=self.text_color,
        ).pack(anchor="w")
        tk.Label(
            header,
            text="这里保留最常用的设置，尽量简单直接。",
            font=("Microsoft YaHei UI", 10),
            bg=self.bg_color,
            fg=self.subtle_text_color,
            justify="left",
        ).pack(anchor="w", pady=(6, 0))

        card = tk.Frame(
            container,
            bg=self.card_color,
            highlightbackground=self.border_color,
            highlightthickness=1,
            bd=0,
            padx=16,
            pady=16,
        )
        card.pack(fill="both", expand=True, pady=(14, 12))
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=0)

        self._build_field(
            card,
            title_row=0,
            description_row=1,
            title="倒计时（秒）",
            description="开始输入前留一点切换窗口的时间，推荐 2 到 3 秒。",
            variable=self.countdown_var,
        )
        self._build_field(
            card,
            title_row=2,
            description_row=3,
            title="输入间隔（秒）",
            description="普通文字建议 0.01，目标输入框卡顿时可以稍微调大。",
            variable=self.interval_var,
        )

        options_row = tk.Frame(card, bg=self.primary_soft, padx=12, pady=10)
        options_row.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(14, 8))
        options_row.grid_columnconfigure(0, weight=1)

        tk.Checkbutton(
            options_row,
            text="保留换行（适合代码、分段文本）",
            variable=self.preserve_newlines_var,
            bg=self.primary_soft,
            fg=self.text_color,
            activebackground=self.primary_soft,
            activeforeground=self.text_color,
            selectcolor="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).grid(row=0, column=0, sticky="w")

        speed_row = tk.Frame(card, bg=self.primary_soft, padx=12, pady=10)
        speed_row.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(6, 8))
        speed_row.grid_columnconfigure(0, weight=1)

        tk.Label(
            speed_row,
            text="代码速度档位",
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=self.primary_soft,
            fg=self.text_color,
        ).grid(row=0, column=0, sticky="w")

        tk.Radiobutton(
            speed_row,
            text="普通",
            value="balanced",
            variable=self.code_speed_mode_var,
            bg=self.primary_soft,
            fg=self.text_color,
            activebackground=self.primary_soft,
            activeforeground=self.text_color,
            selectcolor="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).grid(row=1, column=0, sticky="w", pady=(8, 0))

        tk.Radiobutton(
            speed_row,
            text="极速",
            value="turbo",
            variable=self.code_speed_mode_var,
            bg=self.primary_soft,
            fg=self.text_color,
            activebackground=self.primary_soft,
            activeforeground=self.text_color,
            selectcolor="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).grid(row=2, column=0, sticky="w", pady=(6, 0))

        tk.Label(
            card,
            text=(
                "小提示：如果主要输入代码或多段文本，建议保持“保留换行”开启。"
                "如果 PTA 输入框偶尔跟不上，用“普通”；想尽量快就选“极速”。"
            ),
            font=("Microsoft YaHei UI", 9),
            bg=self.card_color,
            fg=self.subtle_text_color,
            justify="left",
            wraplength=400,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(14, 0))

        button_frame = tk.Frame(container, bg=self.bg_color)
        button_frame.pack(fill="x")

        cancel_button = tk.Button(
            button_frame,
            text="取消",
            width=10,
            command=self._close,
            font=("Microsoft YaHei UI", 10),
            bg="#f8fafc",
            fg="#334155",
            activebackground="#e2e8f0",
            activeforeground="#334155",
            bd=0,
            relief="flat",
            padx=12,
            pady=8,
        )
        cancel_button.pack(side="right")

        save_button = tk.Button(
            button_frame,
            text="保存",
            width=10,
            command=self._save,
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=self.primary_color,
            fg="white",
            activebackground=self.primary_dark,
            activeforeground="white",
            bd=0,
            relief="flat",
            padx=12,
            pady=8,
        )
        save_button.pack(side="right", padx=(0, 10))

    def _build_field(
        self,
        parent: tk.Frame,
        title_row: int,
        description_row: int,
        title: str,
        description: str,
        variable: tk.StringVar,
    ) -> None:
        tk.Label(
            parent,
            text=title,
            font=("Microsoft YaHei UI", 10, "bold"),
            bg=self.card_color,
            fg=self.text_color,
        ).grid(row=title_row, column=0, sticky="w", pady=(0 if title_row == 0 else 12, 4))

        tk.Entry(
            parent,
            textvariable=variable,
            width=12,
            font=("Microsoft YaHei UI", 10),
            bd=0,
            relief="flat",
            bg="#f8fafc",
            fg=self.text_color,
            insertbackground=self.primary_dark,
            highlightthickness=1,
            highlightbackground="#bfdbfe",
            highlightcolor=self.primary_color,
        ).grid(row=title_row, column=1, sticky="e", pady=(0 if title_row == 0 else 12, 4))

        tk.Label(
            parent,
            text=description,
            font=("Microsoft YaHei UI", 9),
            bg=self.card_color,
            fg=self.subtle_text_color,
            justify="left",
            wraplength=260,
        ).grid(row=description_row, column=0, columnspan=2, sticky="w")

    def _center_on_parent(self, parent: tk.Tk) -> None:
        self.window.update_idletasks()
        parent.update_idletasks()

        parent_x = parent.winfo_rootx()
        parent_y = parent.winfo_rooty()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        width = self.window.winfo_width()
        height = self.window.winfo_height()

        x = parent_x + max((parent_width - width) // 2, 0)
        y = parent_y + max((parent_height - height) // 2, 0)
        self.window.geometry("+%d+%d" % (x, y))

    def _close(self) -> None:
        self.window.destroy()

    def _save(self) -> None:
        try:
            countdown_seconds = int(self.countdown_var.get().strip())
            char_interval = float(self.interval_var.get().strip())
        except ValueError:
            messagebox.showerror("设置错误", "倒计时和输入间隔必须是数字。", parent=self.window)
            return

        if countdown_seconds < 0 or countdown_seconds > 10:
            messagebox.showerror("设置错误", "倒计时请设置在 0 到 10 秒之间。", parent=self.window)
            return

        if char_interval < 0 or char_interval > 1:
            messagebox.showerror("设置错误", "输入间隔请设置在 0 到 1 秒之间。", parent=self.window)
            return

        self.result = AppSettings(
            countdown_seconds=countdown_seconds,
            char_interval=char_interval,
            preserve_newlines=self.preserve_newlines_var.get(),
            hotkey_enabled=True,
            code_speed_mode=self.code_speed_mode_var.get(),
        )
        self._close()
