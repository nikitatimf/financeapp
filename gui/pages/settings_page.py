from tkinter import ttk, messagebox

import customtkinter as ctk

from core import services
from gui.widgets.reference_form import AccountForm, CategoryForm, CounterpartyForm
import os
import sys
import subprocess
from datetime import datetime
from core.models import Account, Category, Counterparty
from utils.formatting import format_money, format_quantity

from core import backup as backup_service


class SettingsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app

        self._build_ui()
        self._apply_tree_style()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(
            header, text="Настройки",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        tabs = ctk.CTkTabview(
            self, corner_radius=14, fg_color="#ffffff",
            segmented_button_fg_color="#f1f5f9",
            segmented_button_selected_color="#10b981",
            segmented_button_selected_hover_color="#059669",
            segmented_button_unselected_color="#f1f5f9",
            segmented_button_unselected_hover_color="#e2e8f0",
            text_color="#0f172a",
        )
        tabs.pack(fill="both", expand=True)
        tabs.add("Счета")
        tabs.add("Категории")
        tabs.add("Контрагенты")
        tabs.add("Бэкапы")

        # ---------- Счета ----------
        acc_tab = tabs.tab("Счета")
        self._accounts_tree = self._make_tab(
            acc_tab,
            columns=("name", "type", "status"),
            headers={"name": ("Название", 260), "type": ("Тип", 160), "status": ("Статус", 120)},
            on_add=self._add_account,
            on_edit=self._edit_account,
            on_toggle=self._toggle_account,
            toggle_text="Активировать / Деактивировать",
        )

        # ---------- Категории ----------
        cat_tab = tabs.tab("Категории")
        self._categories_tree = self._make_tab(
            cat_tab,
            columns=("name", "type", "status"),
            headers={"name": ("Название", 260), "type": ("Тип", 160), "status": ("Статус", 120)},
            on_add=self._add_category,
            on_edit=self._edit_category,
            on_toggle=self._toggle_category,
            toggle_text="Активировать / Деактивировать",
        )

        # ---------- Контрагенты ----------
        cp_tab = tabs.tab("Контрагенты")
        self._counterparties_tree = self._make_tab(
            cp_tab,
            columns=("name", "inn", "status"),
            headers={"name": ("Название", 260), "inn": ("ИНН", 160), "status": ("Статус", 120)},
            on_add=self._add_counterparty,
            on_edit=self._edit_counterparty,
            on_toggle=self._toggle_counterparty,
            toggle_text="Активировать / Деактивировать",
        )

        # ---------- Бэкапы ----------
        backup_tab = tabs.tab("Бэкапы")
        self._build_backup_tab(backup_tab)

    def _make_tab(self, parent, columns, headers, on_add, on_edit, on_toggle,
                  toggle_text: str) -> ttk.Treeview:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkButton(
            toolbar, text="+ Добавить", height=34, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=on_add,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar, text="Редактировать", height=34, corner_radius=8,
            fg_color="#e2e8f0", hover_color="#cbd5e1", text_color="#0f172a",
            command=on_edit,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar, text=toggle_text, height=34, corner_radius=8,
            fg_color="#f1f5f9", hover_color="#e2e8f0", text_color="#475569",
            command=on_toggle,
        ).pack(side="left")

        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        for col in columns:
            label, width = headers[col]
            tree.heading(col, text=label)
            tree.column(col, width=width, anchor="w")
        tree.tag_configure("inactive", foreground="#94a3b8")

        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        tree.bind("<Double-1>", lambda e: on_edit())
        return tree

    def _apply_tree_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#ffffff", foreground="#0f172a",
            fieldbackground="#ffffff", rowheight=34, borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background="#f1f5f9", foreground="#475569",
            relief="flat", padding=(10, 10),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", "#d1fae5")],
            foreground=[("selected", "#065f46")],
        )

    # ---------- Счета ----------

    def _add_account(self) -> None:
        AccountForm(self.winfo_toplevel(), on_saved=self.refresh)

    def _edit_account(self) -> None:
        sel = self._accounts_tree.selection()
        if not sel:
            return
        try:
            acc = Account.get_by_id(int(sel[0]))
        except Account.DoesNotExist:
            return
        AccountForm(self.winfo_toplevel(), account=acc, on_saved=self.refresh)

    def _toggle_account(self) -> None:
        sel = self._accounts_tree.selection()
        if not sel:
            return
        try:
            acc = Account.get_by_id(int(sel[0]))
        except Account.DoesNotExist:
            return
        try:
            services.update_account(acc, is_active=not acc.is_active)
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.refresh()

    # ---------- Категории ----------

    def _add_category(self) -> None:
        CategoryForm(self.winfo_toplevel(), on_saved=self.refresh)

    def _edit_category(self) -> None:
        sel = self._categories_tree.selection()
        if not sel:
            return
        try:
            cat = Category.get_by_id(int(sel[0]))
        except Category.DoesNotExist:
            return
        CategoryForm(self.winfo_toplevel(), category=cat, on_saved=self.refresh)

    def _toggle_category(self) -> None:
        sel = self._categories_tree.selection()
        if not sel:
            return
        try:
            cat = Category.get_by_id(int(sel[0]))
        except Category.DoesNotExist:
            return
        try:
            services.update_category(cat, is_active=not cat.is_active)
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return
        self.refresh()

    # ---------- Контрагенты ----------

    def _add_counterparty(self) -> None:
        CounterpartyForm(self.winfo_toplevel(), on_saved=self.refresh)

    def _edit_counterparty(self) -> None:
        sel = self._counterparties_tree.selection()
        if not sel:
            return
        try:
            cp = Counterparty.get_by_id(int(sel[0]))
        except Counterparty.DoesNotExist:
            return
        CounterpartyForm(self.winfo_toplevel(), counterparty=cp, on_saved=self.refresh)

    def _toggle_counterparty(self) -> None:
        sel = self._counterparties_tree.selection()
        if not sel:
            return
        try:
            cp = Counterparty.get_by_id(int(sel[0]))
        except Counterparty.DoesNotExist:
            return
        services.update_counterparty(cp, is_active=not cp.is_active)
        self.refresh()

    # ---------- Данные ----------

    def refresh(self) -> None:
        # Счета
        for row in self._accounts_tree.get_children():
            self._accounts_tree.delete(row)
        for acc in services.list_accounts(only_active=False):
            type_label = "Наличные" if acc.type == "cash" else "Безналичные"
            status = "активен" if acc.is_active else "неактивен"
            tags = () if acc.is_active else ("inactive",)
            self._accounts_tree.insert(
                "", "end", iid=str(acc.id),
                values=(acc.name, type_label, status), tags=tags,
            )

        # Категории
        for row in self._categories_tree.get_children():
            self._categories_tree.delete(row)
        for cat in services.list_categories(only_active=False):
            type_label = "Доход" if cat.operation_type == "income" else "Расход"
            status = "активна" if cat.is_active else "неактивна"
            tags = () if cat.is_active else ("inactive",)
            self._categories_tree.insert(
                "", "end", iid=str(cat.id),
                values=(cat.name, type_label, status), tags=tags,
            )

        # Контрагенты
        for row in self._counterparties_tree.get_children():
            self._counterparties_tree.delete(row)
        for cp in services.list_counterparties(only_active=False):
            status = "активен" if cp.is_active else "неактивен"
            tags = () if cp.is_active else ("inactive",)
            self._counterparties_tree.insert(
                "", "end", iid=str(cp.id),
                values=(cp.name, cp.inn or "—", status), tags=tags,
            )

        self._refresh_backups()
    # ---------- Бэкапы ----------

    def _build_backup_tab(self, parent) -> None:
        toolbar = ctk.CTkFrame(parent, fg_color="transparent")
        toolbar.pack(fill="x", padx=12, pady=(12, 8))

        ctk.CTkButton(
            toolbar, text="+ Создать бэкап сейчас", height=34, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._create_backup_now,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar, text="Восстановить", height=34, corner_radius=8,
            fg_color="#fef2f2", hover_color="#fee2e2", text_color="#ef4444",
            command=self._restore_backup,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            toolbar, text="Открыть папку", height=34, corner_radius=8,
            fg_color="#f1f5f9", hover_color="#e2e8f0", text_color="#475569",
            command=self._open_backup_folder,
        ).pack(side="left")

        ctk.CTkLabel(
            parent,
            text="Хранится до 10 последних копий. При восстановлении автоматически "
                 "создаётся страховочный бэкап текущей базы.",
            text_color="#64748b", font=ctk.CTkFont(size=11),
        ).pack(anchor="w", padx=12, pady=(0, 8))

        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        columns = ("name", "date", "size")
        tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="browse")
        tree.heading("name", text="Файл")
        tree.heading("date", text="Дата")
        tree.heading("size", text="Размер")
        tree.column("name", width=320, anchor="w")
        tree.column("date", width=180, anchor="w")
        tree.column("size", width=120, anchor="e")

        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self._backups_tree = tree

    def _refresh_backups(self) -> None:
        for row in self._backups_tree.get_children():
            self._backups_tree.delete(row)

        backups = backup_service.list_backups()
        if not backups:
            self._backups_tree.insert("", "end", values=("— нет бэкапов —", "", ""))
            return

        for path in backups:
            info = backup_service.backup_info(path)
            tag = "safety" if "pre_restore" in info["name"] else ""
            self._backups_tree.insert(
                "", "end",
                iid=str(path),
                values=(
                    info["name"],
                    info["mtime"].strftime("%d.%m.%Y %H:%M:%S"),
                    f"{info['size_kb']:.1f} КБ",
                ),
                tags=(tag,) if tag else (),
            )
        self._backups_tree.tag_configure("safety", foreground="#f59e0b")

    def _create_backup_now(self) -> None:
        try:
            path = backup_service.create_backup()
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось создать бэкап:\n{e}")
            return
        if path is None:
            messagebox.showinfo(
                "Бэкап", "База данных ещё не создана — нечего бэкапить.",
            )
            return
        messagebox.showinfo("Бэкап", f"Бэкап создан:\n{path.name}")
        self._refresh_backups()

    def _restore_backup(self) -> None:
        selection = self._backups_tree.selection()
        if not selection:
            messagebox.showinfo("Восстановление", "Выберите бэкап в списке")
            return

        backup_path = Path(selection[0])
        if not backup_path.exists():
            messagebox.showerror("Ошибка", "Файл бэкапа не найден")
            self._refresh_backups()
            return

        if not messagebox.askyesno(
            "Восстановление",
            f"Восстановить базу из:\n{backup_path.name}?\n\n"
            "Текущая база будет сохранена как страховочный бэкап "
            "(data_pre_restore_*.db).\n\n"
            "После восстановления приложение будет закрыто. "
            "Запустите его заново, чтобы увидеть данные.",
        ):
            return

        # Закрываем соединение с БД — критично для Windows
        from core.database import close_database
        try:
            close_database()
        except Exception:
            messagebox.showerror(
                "Ошибка", "Не удалось закрыть соединение с БД. "
                          "Закройте приложение и попробуйте снова.",
            )
            return

        ok = backup_service.restore_backup(backup_path)
        if not ok:
            messagebox.showerror(
                "Ошибка",
                "Не удалось восстановить базу. Подробности в app.log.",
            )
            return

        messagebox.showinfo(
            "Готово",
            "База восстановлена. Приложение сейчас закроется — "
            "запустите его заново.",
        )

        # Закрываем приложение штатно
        top = self.winfo_toplevel()
        top.after(100, top.destroy)

    def _open_backup_folder(self) -> None:
        try:
            path = backup_service._backup_dir()
        except Exception:
            return
        if sys.platform.startswith("win"):
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])


