from datetime import date, timedelta
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

import customtkinter as ctk

from core import services
from core.models import Transaction
from gui.widgets.transaction_form import TransactionForm
from utils.csv_export import export_transactions, default_transactions_filename
from utils.formatting import format_money


class TransactionsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app

        self._date_from_var = ctk.StringVar(value=(date.today() - timedelta(days=29)).isoformat())
        self._date_to_var = ctk.StringVar(value=date.today().isoformat())
        self._type_var = ctk.StringVar(value="all")
        self._comment_search_var = ctk.StringVar(value="")

        # {label: id | None}. None = "не фильтровать" (Все)
        self._accounts_filter_map: dict[str, int | None] = {"Все счета": None}
        self._counterparties_filter_map: dict[str, int | None] = {"Все": None}

        self._build_ui()
        self._apply_tree_style()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            header, text="Операции",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        ctk.CTkButton(
            header, text="+ Новая операция",
            height=38, corner_radius=19,
            fg_color="#10b981", hover_color="#059669",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._open_form,
        ).pack(side="right")

        # ---- Панель фильтров (два ряда) ----
        filters = ctk.CTkFrame(self, corner_radius=14, fg_color="#ffffff")
        filters.pack(fill="x", pady=(0, 12))

        row1 = ctk.CTkFrame(filters, fg_color="transparent")
        row1.pack(fill="x", padx=16, pady=(12, 6))

        ctk.CTkLabel(row1, text="С:", text_color="#64748b").pack(side="left")
        ctk.CTkEntry(
            row1, textvariable=self._date_from_var,
            width=110, height=34, corner_radius=8,
        ).pack(side="left", padx=(4, 12))

        ctk.CTkLabel(row1, text="По:", text_color="#64748b").pack(side="left")
        ctk.CTkEntry(
            row1, textvariable=self._date_to_var,
            width=110, height=34, corner_radius=8,
        ).pack(side="left", padx=(4, 12))

        ctk.CTkLabel(row1, text="Тип:", text_color="#64748b").pack(side="left")
        self._type_menu = ctk.CTkOptionMenu(
            row1, values=["Все", "Доходы", "Расходы"],
            width=130, height=34, corner_radius=8,
            fg_color="#ffffff", button_color="#e2e8f0",
            button_hover_color="#cbd5e1", text_color="#0f172a",
            dropdown_fg_color="#ffffff", dropdown_hover_color="#f1f5f9",
            dropdown_text_color="#0f172a",
            command=self._on_type_filter_changed,
        )
        self._type_menu.set("Все")
        self._type_menu.pack(side="left", padx=(4, 12))

        ctk.CTkLabel(row1, text="Счёт:", text_color="#64748b").pack(side="left")
        self._account_menu = ctk.CTkOptionMenu(
            row1, values=["Все счета"],
            width=170, height=34, corner_radius=8,
            fg_color="#ffffff", button_color="#e2e8f0",
            button_hover_color="#cbd5e1", text_color="#0f172a",
            dropdown_fg_color="#ffffff", dropdown_hover_color="#f1f5f9",
            dropdown_text_color="#0f172a",
            command=lambda _label: self.refresh(),
        )
        self._account_menu.pack(side="left", padx=(4, 12))

        ctk.CTkLabel(row1, text="Контрагент:", text_color="#64748b").pack(side="left")
        self._counterparty_menu = ctk.CTkOptionMenu(
            row1, values=["Все"],
            width=170, height=34, corner_radius=8,
            fg_color="#ffffff", button_color="#e2e8f0",
            button_hover_color="#cbd5e1", text_color="#0f172a",
            dropdown_fg_color="#ffffff", dropdown_hover_color="#f1f5f9",
            dropdown_text_color="#0f172a",
            command=lambda _label: self.refresh(),
        )
        self._counterparty_menu.pack(side="left", padx=(4, 0))

        row2 = ctk.CTkFrame(filters, fg_color="transparent")
        row2.pack(fill="x", padx=16, pady=(0, 12))

        ctk.CTkLabel(row2, text="Поиск:", text_color="#64748b").pack(side="left")
        ctk.CTkEntry(
            row2, textvariable=self._comment_search_var,
            width=280, height=34, corner_radius=8,
            placeholder_text="по комментарию...",
        ).pack(side="left", padx=(4, 12))

        ctk.CTkButton(
            row2, text="Применить", width=110, height=34, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            command=self.refresh,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            row2, text="Сброс", width=90, height=34, corner_radius=8,
            fg_color="#f1f5f9", hover_color="#e2e8f0", text_color="#475569",
            command=self._reset_filters,
        ).pack(side="left")

        ctk.CTkButton(
            row2, text="Удалить", width=100, height=34, corner_radius=8,
            fg_color="#fef2f2", hover_color="#fee2e2", text_color="#ef4444",
            command=self._on_delete,
        ).pack(side="right")

        ctk.CTkButton(
            row2, text="Экспорт", width=100, height=34, corner_radius=8,
            fg_color="#eff6ff", hover_color="#dbeafe", text_color="#3b82f6",
            command=self._on_export,
        ).pack(side="right", padx=(0, 8))

        # ---- Таблица ----
        table_frame = ctk.CTkFrame(self, corner_radius=14, fg_color="#ffffff")
        table_frame.pack(fill="both", expand=True)
        inner_table = ctk.CTkFrame(table_frame, fg_color="transparent")
        inner_table.pack(fill="both", expand=True, padx=6, pady=6)

        columns = ("date", "type", "item", "qty", "amount", "account", "category", "counterparty", "comment")
        headings = {
            "date": "Дата", "type": "Тип", "amount": "Сумма",
            "account": "Счёт", "category": "Категория",
            "counterparty": "Контрагент", "comment": "Комментарий",
            "item": "Товар", "qty": "Кол-во",
        }
        widths = {
            "date": 90, "type": 80, "amount": 120, "account": 130,
            "category": 150, "counterparty": 150, "comment": 240,
            "item": 160, "qty": 70,
        }

        self._tree = ttk.Treeview(
            inner_table, columns=columns, show="headings", selectmode="browse",
        )
        for col in columns:
            self._tree.heading(col, text=headings[col])
            self._tree.column(col, width=widths[col], anchor="w")
        self._tree.column("amount", anchor="e")

        scroll = ttk.Scrollbar(inner_table, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self._tree.bind("<Double-1>", self._on_double_click)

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

    # ---------- Справочники для фильтров ----------

    def _reload_filter_options(self) -> None:
        """Перезагружает содержимое выпадающих списков, сохраняя выбор пользователя."""
        # Счета
        current_acc = self._account_menu.get()
        accounts = services.list_accounts(only_active=True)
        self._accounts_filter_map = {"Все счета": None}
        for acc in accounts:
            self._accounts_filter_map[acc.name] = acc.id
        values = list(self._accounts_filter_map.keys())
        self._account_menu.configure(values=values)
        self._account_menu.set(current_acc if current_acc in values else "Все счета")

        # Контрагенты
        current_cp = self._counterparty_menu.get()
        counterparties = services.list_counterparties(only_active=True)
        self._counterparties_filter_map = {"Все": None}
        for cp in counterparties:
            self._counterparties_filter_map[cp.name] = cp.id
        values = list(self._counterparties_filter_map.keys())
        self._counterparty_menu.configure(values=values)
        self._counterparty_menu.set(current_cp if current_cp in values else "Все")

    # ---------- Обработчики ----------

    def _on_type_filter_changed(self, label: str) -> None:
        self._type_var.set({"Все": "all", "Доходы": "income", "Расходы": "expense"}[label])
        self.refresh()

    def _reset_filters(self) -> None:
        self._date_from_var.set((date.today() - timedelta(days=29)).isoformat())
        self._date_to_var.set(date.today().isoformat())
        self._type_var.set("all")
        self._type_menu.set("Все")
        self._account_menu.set("Все счета")
        self._counterparty_menu.set("Все")
        self._comment_search_var.set("")
        self.refresh()

    def _open_form(self) -> None:
        TransactionForm(self.winfo_toplevel(), on_saved=self.refresh)

    def _on_double_click(self, event) -> None:
        row_id = self._tree.identify_row(event.y)
        if not row_id:
            return
        try:
            tx = Transaction.get_by_id(int(row_id))
        except Transaction.DoesNotExist:
            return
        TransactionForm(self.winfo_toplevel(), transaction=tx, on_saved=self.refresh)

    def _on_delete(self) -> None:
        selection = self._tree.selection()
        if not selection:
            messagebox.showinfo("Удаление", "Выберите операцию в таблице")
            return
        if not messagebox.askyesno("Удаление", "Удалить выбранную операцию?"):
            return
        try:
            transaction = Transaction.get_by_id(int(selection[0]))
        except Transaction.DoesNotExist:
            messagebox.showerror("Ошибка", "Операция не найдена")
            self.refresh()
            return
        services.delete_transaction(transaction)
        self.refresh()

    def _on_export(self) -> None:
        try:
            d_from = date.fromisoformat(self._date_from_var.get().strip())
            d_to = date.fromisoformat(self._date_to_var.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка", "Дата должна быть в формате ГГГГ-ММ-ДД")
            return

        transactions = self._fetch_filtered()
        if not transactions:
            messagebox.showinfo("Экспорт", "Нет операций за выбранный период")
            return

        filepath = filedialog.asksaveasfilename(
            title="Сохранить операции в CSV",
            defaultextension=".csv",
            initialfile=default_transactions_filename(),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filepath:
            return

        try:
            export_transactions(transactions, Path(filepath))
        except OSError as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{e}")
            return

        messagebox.showinfo("Экспорт", f"Сохранено {len(transactions)} операций в\n{filepath}")

    # ---------- Данные ----------

    def _fetch_filtered(self) -> list[Transaction]:
        """Возвращает операции с учётом всех текущих фильтров. Пустой список при ошибке дат."""
        try:
            d_from = date.fromisoformat(self._date_from_var.get().strip())
            d_to = date.fromisoformat(self._date_to_var.get().strip())
        except ValueError:
            raise ValueError("Дата должна быть в формате ГГГГ-ММ-ДД")
        if d_from > d_to:
            raise ValueError("Дата «С» не может быть позже «По»")

        op_type = self._type_var.get()
        account_id = self._accounts_filter_map.get(self._account_menu.get())
        counterparty_id = self._counterparties_filter_map.get(self._counterparty_menu.get())
        comment_search = self._comment_search_var.get().strip() or None

        return services.list_transactions(
            date_from=d_from,
            date_to=d_to,
            operation_type=None if op_type == "all" else op_type,
            account_id=account_id,
            counterparty_id=counterparty_id,
            comment_search=comment_search,
        )

    def refresh(self) -> None:
        self._reload_filter_options()
        try:
            transactions = self._fetch_filtered()
        except ValueError as e:
            messagebox.showerror("Ошибка", str(e))
            return

        for row in self._tree.get_children():
            self._tree.delete(row)

        for tx in transactions:
            type_label = "Доход" if tx.operation_type == "income" else "Расход"
            amount_str = format_money(tx.amount)
            if tx.operation_type == "expense":
                amount_str = "-" + amount_str
            self._tree.insert(
                "", "end", iid=str(tx.id),
                values=(
                    tx.operation_date.strftime("%d.%m.%Y"),
                    type_label,
                    tx.item.name if tx.item else "—",
                    str(tx.quantity) if tx.quantity is not None else "",
                    amount_str,
                    tx.account.name,
                    tx.category.name,
                    tx.counterparty.name if tx.counterparty else "—",
                    tx.comment or "",
                ),
            )