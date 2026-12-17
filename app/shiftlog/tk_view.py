"""Tkinter GUI app (the view).


This view contains no operational business logic, it strictly forwards user actions to the presenter and then displays results accordingly.
"""
from __future__ import annotations

import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

from worktime import ExporterFactory, RuleSetFactory

from .presenter import EntryRow, MainPresenter, SummaryView

ROUNDING_CHOICES = ["none", "nearest:5", "nearest:15", "up:15", "down:15"]


class EntryDialog(tk.Toplevel):
    """Modal dialog for adding or editing an entry."""

    def __init__(self, parent: tk.Misc, title: str, values: dict[str, str],
                 clients: list[str]) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result: dict[str, str] | None = None

        self.vars = {key: tk.StringVar(value=values.get(key, "")) for key in
                     ("day", "start", "end", "client", "note")}
        labels = [("day", "Date (DD.MM.YYYY)"), ("start", "Start (HH:MM)"),
                  ("end", "End (HH:MM)"), ("client", "Client / project"), ("note", "Note")]
        frame = ttk.Frame(self, padding=12)
        frame.grid()
        for row, (key, label) in enumerate(labels):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            if key == "client":
                widget = ttk.Combobox(frame, textvariable=self.vars[key], values=clients, width=28)
            else:
                widget = ttk.Entry(frame, textvariable=self.vars[key], width=30)
            widget.grid(row=row, column=1, pady=3)
            if row == 0:
                widget.focus_set()
        ttk.Label(frame, text="An end time before the start means the next day.",
                  foreground="gray").grid(row=5, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(frame)
        buttons.grid(row=6, column=0, columnspan=2, pady=(10, 0), sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=4)
        ttk.Button(buttons, text="Save", command=self._save).pack(side="right")
        self.bind("<Return>", lambda _: self._save())
        self.bind("<Escape>", lambda _: self.destroy())
        self.grab_set()

    def _save(self) -> None:
        self.result = {key: var.get() for key, var in self.vars.items()}
        self.destroy()


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, presenter: MainPresenter) -> None:
        super().__init__(parent)
        self.title("Settings")
        self.resizable(False, False)
        self.transient(parent)
        self.presenter = presenter
        s = presenter.settings

        self.rounding = tk.StringVar(value=s.rounding)
        self.target = tk.StringVar(value=str(s.weekly_target_hours))
        self.rule_set = tk.StringVar(value=s.rule_set)
        self.deduct = tk.BooleanVar(value=s.deduct_breaks)

        frame = ttk.Frame(self, padding=12)
        frame.grid()
        ttk.Label(frame, text="Rounding").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Combobox(frame, textvariable=self.rounding, values=ROUNDING_CHOICES,
                     width=18).grid(row=0, column=1, pady=3)
        ttk.Label(frame, text="Weekly target (hours)").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self.target, width=20).grid(row=1, column=1, pady=3)
        ttk.Label(frame, text="Work rules").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Combobox(frame, textvariable=self.rule_set, values=RuleSetFactory.available(),
                     state="readonly", width=18).grid(row=2, column=1, pady=3)
        ttk.Checkbutton(frame, text="Subtract missing breaks",
                        variable=self.deduct).grid(row=3, column=0, columnspan=2, sticky="w")
        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=2, pady=(10, 0), sticky="e")
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=4)
        ttk.Button(buttons, text="Save", command=self._save).pack(side="right")
        self.grab_set()

    def _save(self) -> None:
        if self.presenter.save_settings(self.rounding.get(), self.target.get(),
                                        self.rule_set.get(), self.deduct.get()):
            self.destroy()


class TkMainView:
    COLUMNS = [("date", "Date", 90), ("weekday", "Day", 45), ("start", "Start", 60),
               ("end", "End", 60), ("duration", "Duration", 70), ("client", "Client", 140),
               ("note", "Note", 220)]

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.presenter: MainPresenter | None = None
        self._clients: list[str] = []
        root.title("ShiftLog")
        root.geometry("900x600")
        root.minsize(760, 480)
        self._build_menu()
        self._build_timer_bar()
        self._build_month_bar()
        self._build_body()

    # --- layout -----------------------------------------------------------
    def _build_menu(self) -> None:
        menu = tk.Menu(self.root)
        file_menu = tk.Menu(menu, tearoff=False)
        for fmt in ExporterFactory.available():
            file_menu.add_command(label=f"Export month as {fmt.upper()}...",
                                  command=lambda f=fmt: self._export(f))
        file_menu.add_separator()
        file_menu.add_command(label="Settings...", command=self._open_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.root.destroy)
        menu.add_cascade(label="File", menu=file_menu)
        self.root.config(menu=menu)

    def _build_timer_bar(self) -> None:
        bar = ttk.Frame(self.root, padding=(10, 10, 10, 4))
        bar.pack(fill="x")
        ttk.Label(bar, text="Client").pack(side="left")
        self.timer_client = tk.StringVar()
        self.client_box = ttk.Combobox(bar, textvariable=self.timer_client, width=20)
        self.client_box.pack(side="left", padx=(4, 10))
        ttk.Label(bar, text="Note").pack(side="left")
        self.timer_note = tk.StringVar()
        ttk.Entry(bar, textvariable=self.timer_note, width=28).pack(side="left", padx=(4, 10))
        self.timer_button = ttk.Button(bar, text="Start", width=8, command=self._toggle_timer)
        self.timer_button.pack(side="left")
        self.timer_label = ttk.Label(bar, text="Timer stopped", font=("TkDefaultFont", 11, "bold"))
        self.timer_label.pack(side="left", padx=12)

    def _build_month_bar(self) -> None:
        bar = ttk.Frame(self.root, padding=(10, 4))
        bar.pack(fill="x")
        ttk.Button(bar, text="<", width=3, command=lambda: self.presenter.previous_month()).pack(side="left")
        self.month_label = ttk.Label(bar, text="", font=("TkDefaultFont", 12, "bold"), width=28,
                                     anchor="center")
        self.month_label.pack(side="left", padx=6)
        ttk.Button(bar, text=">", width=3, command=lambda: self.presenter.next_month()).pack(side="left")
        ttk.Button(bar, text="Delete", command=self._delete).pack(side="right")
        ttk.Button(bar, text="Edit", command=self._edit).pack(side="right", padx=4)
        ttk.Button(bar, text="Add entry", command=self._add).pack(side="right")

    def _build_body(self) -> None:
        body = ttk.Frame(self.root, padding=(10, 4, 10, 10))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        self.table = ttk.Treeview(body, columns=[c[0] for c in self.COLUMNS],
                                  show="headings", selectmode="browse")
        for key, title, width in self.COLUMNS:
            self.table.heading(key, text=title)
            self.table.column(key, width=width, anchor="w")
        scroll = ttk.Scrollbar(body, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.table.bind("<Double-1>", lambda _: self._edit())
        self.table.bind("<Delete>", lambda _: self._delete())

        side = ttk.LabelFrame(body, text="Summary", padding=10)
        side.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        self.total_label = ttk.Label(side, text="", font=("TkDefaultFont", 11))
        self.total_label.pack(anchor="w")
        self.overtime_label = ttk.Label(side, text="", font=("TkDefaultFont", 11))
        self.overtime_label.pack(anchor="w", pady=(2, 0))
        self.days_label = ttk.Label(side, text="")
        self.days_label.pack(anchor="w", pady=(2, 10))
        ttk.Label(side, text="Warnings", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        self.warnings = tk.Listbox(side, width=42, height=14, borderwidth=0, highlightthickness=0)
        self.warnings.pack(fill="both", expand=True, pady=(4, 0))

    # --- MainView protocol (called by the presenter) ------------------------
    def show_month(self, title: str) -> None:
        self.month_label.config(text=title)

    def show_entries(self, rows: list[EntryRow]) -> None:
        self.table.delete(*self.table.get_children())
        for r in rows:
            self.table.insert("", "end", iid=str(r.id), values=(
                r.date, r.weekday, r.start, r.end, r.duration, r.client, r.note))

    def show_summary(self, summary: SummaryView) -> None:
        self.total_label.config(text=f"This month:  {summary.month_total} h")
        self.overtime_label.config(text=f"Overtime balance:  {summary.overtime} h")
        self.days_label.config(text=f"Days worked:  {summary.days_worked}")
        self.warnings.delete(0, "end")
        for line in summary.warnings or ["No warnings"]:
            self.warnings.insert("end", line)

    def show_timer(self, running: bool, text: str) -> None:
        self.timer_button.config(text="Stop" if running else "Start")
        self.timer_label.config(text=text, foreground="#1a7f37" if running else "")

    def show_clients(self, clients: list[str]) -> None:
        self._clients = clients
        self.client_box.config(values=clients)

    def show_error(self, message: str) -> None:
        messagebox.showerror("ShiftLog", message, parent=self.root)

    def show_info(self, message: str) -> None:
        messagebox.showinfo("ShiftLog", message, parent=self.root)

    # --- event handlers -------------------------------------------------------
    def _selected_id(self) -> int | None:
        selection = self.table.selection()
        return int(selection[0]) if selection else None

    def _toggle_timer(self) -> None:
        self.presenter.toggle_timer(self.timer_client.get(), self.timer_note.get())

    def _add(self) -> None:
        values = {"day": date.today().strftime("%d.%m.%Y")}
        while True:   # reopen the dialog with the typed values until valid or cancelled
            dialog = EntryDialog(self.root, "Add entry", values, self._clients)
            self.root.wait_window(dialog)
            if dialog.result is None or self.presenter.add_entry(**dialog.result):
                return
            values = dialog.result

    def _edit(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            self.show_info("Select an entry first.")
            return
        values = self.presenter.entry_form(entry_id)
        while values is not None:
            dialog = EntryDialog(self.root, "Edit entry", values, self._clients)
            self.root.wait_window(dialog)
            if dialog.result is None or self.presenter.update_entry(entry_id, **dialog.result):
                return
            values = dialog.result

    def _delete(self) -> None:
        entry_id = self._selected_id()
        if entry_id is None:
            self.show_info("Select an entry first.")
            return
        if messagebox.askyesno("ShiftLog", "Delete the selected entry?", parent=self.root):
            self.presenter.delete_entry(entry_id)

    def _export(self, fmt: str) -> None:
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=f".{fmt}",
            initialfile=self.presenter.default_export_name(fmt),
            filetypes=[(fmt.upper(), f"*.{fmt}"), ("All files", "*.*")],
        )
        self.presenter.export(fmt, path)

    def _open_settings(self) -> None:
        SettingsDialog(self.root, self.presenter)

    def start_clock(self) -> None:
        """Update the running timer once per second."""
        self.presenter.tick()
        self.root.after(1000, self.start_clock)
