from datetime import date
from decimal import Decimal, InvalidOperation

import customtkinter as ctk

from core import services
from core.models import Item


class TransactionForm(ctk.CTkToplevel):
    NO_ITEM = "— Без товара —"

    def __init__(self, master, transaction=None, on_saved=None) -> None:
        super().__init__(master)
        self.on_saved = on_saved
        self._transaction = transaction

        self.title("Редактировать операцию" if transaction else "Новая операция")
        self.geometry("480x800")
        self.resizable(False, False)

        self._accounts_map: dict[str, int] = {}
        self._categories_map: dict[str, int] = {}
        self._counterparties_map: dict[str, int] = {}
        self._items_map: dict[str, int] = {}

        self._build_ui()
        self._load_reference_data()
        if self._transaction is not None:
            self._prefill()

        self.update_idletasks()
        self._center_on_parent(master)
        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(50, lambda: self.attributes("-topmost", False))
        self.focus_force()
        self.transient(master)
        self.after(100, self._activate_modal)

    def _center_on_parent(self, master) -> None:
        self.update_idletasks()
        w = self.winfo_width() or 480
        h = self.winfo_height() or 800
        px, py = master.winfo_rootx(), master.winfo_rooty()
        pw, ph = master.winfo_width(), master.winfo_height()
        self.geometry(f"{w}x{h}+{px + (pw - w) // 2}+{py + (ph - h) // 2}")

    def _activate_modal(self) -> None:
        try:
            self.grab_set()
        except Exception:
            pass

    # ---------- UI ----------

    def _build_ui(self) -> None:
        pad = {"padx": 20, "pady": (0, 10)}

        # Кнопки — первыми, side="bottom", чтобы не обрезались
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=20, pady=(8, 16))
        ctk.CTkButton(buttons, text="Отмена", fg_color="gray60", hover_color="gray50",
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(buttons, text="Сохранить", fg_color="#10b981", hover_color="#059669",
                      command=self._on_save).pack(side="right")

        self._error_label = ctk.CTkLabel(self, text="", text_color="#ef4444")
        self._error_label.pack(side="bottom", anchor="w", padx=20)

        ctk.CTkLabel(self, text="Дата (ГГГГ-ММ-ДД):").pack(anchor="w", padx=20, pady=(16, 4))
        self._date_var = ctk.StringVar(value=date.today().isoformat())
        ctk.CTkEntry(self, textvariable=self._date_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Тип:").pack(anchor="w", padx=20, pady=(0, 4))
        self._type_var = ctk.StringVar(value="expense")
        type_frame = ctk.CTkFrame(self, fg_color="transparent")
        type_frame.pack(fill="x", **pad)
        ctk.CTkRadioButton(type_frame, text="Продажа", variable=self._type_var,
                           value="income", fg_color="#10b981", hover_color="#059669",
                           command=self._on_type_changed).pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(type_frame, text="Закупка", variable=self._type_var,
                           value="expense", fg_color="#10b981", hover_color="#059669",
                           command=self._on_type_changed).pack(side="left")

        ctk.CTkLabel(self, text="Товар / Услуга:").pack(anchor="w", padx=20, pady=(0, 4))
        self._item_menu = ctk.CTkOptionMenu(
            self, values=[self.NO_ITEM], height=36,
            command=lambda _label: self._on_item_changed(),
        )
        self._item_menu.pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Количество:").pack(anchor="w", padx=20, pady=(0, 4))
        self._qty_var = ctk.StringVar(value="1")
        self._qty_var.trace_add("write", lambda *a: self._recalc_amount())
        self._qty_entry = ctk.CTkEntry(self, textvariable=self._qty_var, height=36)
        self._qty_entry.pack(fill="x", **pad)
        self._qty_entry.configure(state="disabled")

        ctk.CTkLabel(self, text="Сумма:").pack(anchor="w", padx=20, pady=(0, 4))
        self._amount_var = ctk.StringVar(value="")
        ctk.CTkEntry(self, textvariable=self._amount_var,
                     placeholder_text="0.00", height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Счёт:").pack(anchor="w", padx=20, pady=(0, 4))
        self._account_menu = ctk.CTkOptionMenu(self, values=["—"], height=36)
        self._account_menu.pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Категория:").pack(anchor="w", padx=20, pady=(0, 4))
        self._category_menu = ctk.CTkOptionMenu(self, values=["—"], height=36)
        self._category_menu.pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Контрагент (необязательно):").pack(anchor="w", padx=20, pady=(0, 4))
        self._counterparty_menu = ctk.CTkOptionMenu(self, values=["—"], height=36)
        self._counterparty_menu.pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Комментарий:").pack(anchor="w", padx=20, pady=(0, 4))
        self._comment_box = ctk.CTkTextbox(self, height=60)
        self._comment_box.pack(fill="x", **pad)

    # ---------- Данные ----------

    def _load_reference_data(self) -> None:
        accounts = services.list_accounts(only_active=True)
        if not accounts:
            self._error_label.configure(text="Нет активных счетов — создайте в Настройках")
            return
        self._accounts_map = {f"{a.name} ({a.type})": a.id for a in accounts}
        self._account_menu.configure(values=list(self._accounts_map.keys()))
        self._account_menu.set(next(iter(self._accounts_map)))

        counterparties = services.list_counterparties(only_active=True)
        self._counterparties_map = {c.name: c.id for c in counterparties}
        self._counterparty_menu.configure(values=["—"] + list(self._counterparties_map.keys()))
        self._counterparty_menu.set("—")

        items = services.list_items(only_active=True)
        self._items_map = {
            f"{it.name} ({it.kind and 'товар' or 'услуга'})": it.id for it in items
        }
        self._item_menu.configure(values=[self.NO_ITEM] + list(self._items_map.keys()))
        self._item_menu.set(self.NO_ITEM)

        self._on_type_changed()

    def _on_type_changed(self) -> None:
        op_type = self._type_var.get()
        categories = services.list_categories(operation_type=op_type, only_active=True)
        self._categories_map = {c.name: c.id for c in categories}
        if self._categories_map:
            self._category_menu.configure(values=list(self._categories_map.keys()))
            self._category_menu.set(next(iter(self._categories_map)))
        else:
            self._category_menu.configure(values=["—"])
            self._category_menu.set("—")
        self._recalc_amount()

    def _on_item_changed(self) -> None:
        label = self._item_menu.get()
        if label == self.NO_ITEM:
            self._qty_entry.configure(state="disabled")
        else:
            self._qty_entry.configure(state="normal")
        self._recalc_amount()

    def _recalc_amount(self) -> None:
        label = self._item_menu.get()
        if label == self.NO_ITEM:
            return
        item_id = self._items_map.get(label)
        if item_id is None:
            return
        try:
            qty = Decimal(self._qty_var.get().replace(",", ".").strip() or "0")
        except Exception:
            return
        if qty <= 0:
            return
        item = Item.get_by_id(item_id)
        price = item.retail_price if self._type_var.get() == "income" else item.cost_price
        self._amount_var.set(str(qty * price))

    def _prefill(self) -> None:
        tx = self._transaction
        self._date_var.set(tx.operation_date.isoformat())
        self._amount_var.set(str(tx.amount))
        self._type_var.set(tx.operation_type)
        self._on_type_changed()

        for label, acc_id in self._accounts_map.items():
            if acc_id == tx.account_id:
                self._account_menu.set(label)
                break
        for label, cat_id in self._categories_map.items():
            if cat_id == tx.category_id:
                self._category_menu.set(label)
                break
        if tx.counterparty_id is not None:
            for label, cp_id in self._counterparties_map.items():
                if cp_id == tx.counterparty_id:
                    self._counterparty_menu.set(label)
                    break
        if tx.item_id is not None:
            for label, it_id in self._items_map.items():
                if it_id == tx.item_id:
                    self._item_menu.set(label)
                    self._qty_entry.configure(state="normal")
                    break
        if tx.quantity is not None:
            self._qty_var.set(str(tx.quantity))
        if tx.comment:
            self._comment_box.insert("1.0", tx.comment)

    # ---------- Сохранение ----------

    def _on_save(self) -> None:
        self._error_label.configure(text="")

        try:
            op_date = date.fromisoformat(self._date_var.get().strip())
        except ValueError:
            self._error_label.configure(text="Дата в формате ГГГГ-ММ-ДД")
            return

        try:
            amount = Decimal(self._amount_var.get().replace(",", ".").strip())
        except (InvalidOperation, ValueError):
            self._error_label.configure(text="Некорректная сумма")
            return

        account_id = self._accounts_map.get(self._account_menu.get())
        if account_id is None:
            self._error_label.configure(text="Выберите счёт")
            return
        category_id = self._categories_map.get(self._category_menu.get())
        if category_id is None:
            self._error_label.configure(text="Выберите категорию")
            return

        cp_label = self._counterparty_menu.get()
        counterparty_id = None if cp_label == "—" else self._counterparties_map.get(cp_label)

        item_label = self._item_menu.get()
        item_id = None if item_label == self.NO_ITEM else self._items_map.get(item_label)
        quantity = None
        if item_id is not None:
            try:
                quantity = Decimal(self._qty_var.get().replace(",", ".").strip())
            except (InvalidOperation, ValueError):
                self._error_label.configure(text="Некорректное количество")
                return

        comment = self._comment_box.get("1.0", "end").strip() or None

        try:
            if self._transaction is None:
                services.create_transaction(
                    operation_date=op_date, amount=amount,
                    operation_type=self._type_var.get(),
                    account_id=account_id, category_id=category_id,
                    counterparty_id=counterparty_id,
                    item_id=item_id, quantity=quantity,
                    comment=comment,
                )
            else:
                services.update_transaction(
                    self._transaction,
                    operation_date=op_date, amount=amount,
                    operation_type=self._type_var.get(),
                    account_id=account_id, category_id=category_id,
                    counterparty_id=counterparty_id,
                    item_id=item_id, quantity=quantity,
                    comment=comment,
                )
        except ValueError as e:
            self._error_label.configure(text=str(e))
            return

        if self.on_saved:
            self.on_saved()
        self.destroy()