import customtkinter as ctk

from core import services


class _BaseForm(ctk.CTkToplevel):
    """Общий каркас для модальных форм справочников."""

    title_text = "Форма"

    def __init__(self, master, on_saved=None) -> None:
        super().__init__(master)
        self.on_saved = on_saved
        self.title(self.title_text)
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.focus_force()

    def _add_error_and_buttons(self) -> None:
        self._error = ctk.CTkLabel(self, text="", text_color="#ef4444")
        self._error.pack(anchor="w", padx=20)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=20, pady=(8, 16))
        ctk.CTkButton(
            btns, text="Отмена", fg_color="gray60", hover_color="gray50",
            command=self.destroy,
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(
            btns, text="Сохранить", fg_color="#10b981", hover_color="#059669",
            command=self._on_save,
        ).pack(side="right")

    def _on_save(self) -> None:  # override
        raise NotImplementedError


class AccountForm(_BaseForm):
    title_text = "Счёт"

    def __init__(self, master, account=None, on_saved=None) -> None:
        self._account = account
        super().__init__(master, on_saved=on_saved)
        self.title("Редактировать счёт" if account else "Новый счёт")
        self.geometry("420x320")
        self._build()

    def _build(self) -> None:
        pad = {"padx": 20, "pady": (0, 10)}

        ctk.CTkLabel(self, text="Название:").pack(anchor="w", padx=20, pady=(16, 4))
        self._name_var = ctk.StringVar(value=self._account.name if self._account else "")
        ctk.CTkEntry(self, textvariable=self._name_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Тип:").pack(anchor="w", padx=20, pady=(0, 4))
        self._type_menu = ctk.CTkOptionMenu(self, values=["Наличные", "Безналичные"], height=36)
        default_type = "Наличные"
        if self._account and self._account.type == "bank":
            default_type = "Безналичные"
        self._type_menu.set(default_type)
        self._type_menu.pack(fill="x", **pad)

        self._active_var = ctk.BooleanVar(
            value=self._account.is_active if self._account else True,
        )
        ctk.CTkCheckBox(self, text="Активный", variable=self._active_var).pack(
            anchor="w", padx=20, pady=(0, 10),
        )

        self._add_error_and_buttons()

    def _on_save(self) -> None:
        self._error.configure(text="")
        name = self._name_var.get().strip()
        if not name:
            self._error.configure(text="Название не может быть пустым")
            return
        account_type = "cash" if self._type_menu.get() == "Наличные" else "bank"
        try:
            if self._account is None:
                services.create_account(name, account_type)
            else:
                services.update_account(
                    self._account, name=name, account_type=account_type,
                    is_active=self._active_var.get(),
                )
        except Exception as e:
            self._error.configure(text=str(e))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class CategoryForm(_BaseForm):
    title_text = "Категория"

    def __init__(self, master, category=None, on_saved=None) -> None:
        self._category = category
        super().__init__(master, on_saved=on_saved)
        self.title("Редактировать категорию" if category else "Новая категория")
        self.geometry("420x320")
        self._build()

    def _build(self) -> None:
        pad = {"padx": 20, "pady": (0, 10)}

        ctk.CTkLabel(self, text="Название:").pack(anchor="w", padx=20, pady=(16, 4))
        self._name_var = ctk.StringVar(value=self._category.name if self._category else "")
        ctk.CTkEntry(self, textvariable=self._name_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Тип операции:").pack(anchor="w", padx=20, pady=(0, 4))
        self._type_menu = ctk.CTkOptionMenu(self, values=["Доход", "Расход"], height=36)
        default = "Доход"
        if self._category and self._category.operation_type == "expense":
            default = "Расход"
        self._type_menu.set(default)
        self._type_menu.pack(fill="x", **pad)

        self._active_var = ctk.BooleanVar(
            value=self._category.is_active if self._category else True,
        )
        ctk.CTkCheckBox(self, text="Активная", variable=self._active_var).pack(
            anchor="w", padx=20, pady=(0, 10),
        )

        self._add_error_and_buttons()

    def _on_save(self) -> None:
        self._error.configure(text="")
        name = self._name_var.get().strip()
        if not name:
            self._error.configure(text="Название не может быть пустым")
            return
        op_type = "income" if self._type_menu.get() == "Доход" else "expense"
        try:
            if self._category is None:
                services.create_category(name, op_type)
            else:
                services.update_category(
                    self._category, name=name, operation_type=op_type,
                    is_active=self._active_var.get(),
                )
        except Exception as e:
            self._error.configure(text=str(e))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class CounterpartyForm(_BaseForm):
    title_text = "Контрагент"

    def __init__(self, master, on_saved=None) -> None:
        super().__init__(master)
        self.on_saved = on_saved
        self.title(self.title_text)
        self.resizable(False, False)

        # Показ и модальность — после того, как наследник построит UI
        # (наследники вызывают super().__init__ до своего _build,
        # поэтому делаем это через after)
        self.after(50, self._show_modal)

    def _show_modal(self) -> None:
        self.update_idletasks()
        try:
            master = self.master
            width = self.winfo_width() or 420
            height = self.winfo_height() or 320
            px = master.winfo_rootx()
            py = master.winfo_rooty()
            pw = master.winfo_width()
            ph = master.winfo_height()
            x = px + (pw - width) // 2
            y = py + (ph - height) // 2
            self.geometry(f"{width}x{height}+{x}+{y}")
        except Exception:
            pass

        self.deiconify()
        self.lift()
        self.attributes("-topmost", True)
        self.after(50, lambda: self.attributes("-topmost", False))
        self.focus_force()
        self.transient(self.master)
        self.after(100, self._grab)

    def _grab(self) -> None:
        try:
            self.grab_set()
        except Exception:
            pass

    def _build(self) -> None:
        pad = {"padx": 20, "pady": (0, 10)}

        ctk.CTkLabel(self, text="Название:").pack(anchor="w", padx=20, pady=(16, 4))
        self._name_var = ctk.StringVar(value=self._counterparty.name if self._counterparty else "")
        ctk.CTkEntry(self, textvariable=self._name_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="ИНН (необязательно):").pack(anchor="w", padx=20, pady=(0, 4))
        self._inn_var = ctk.StringVar(
            value=(self._counterparty.inn or "") if self._counterparty else "",
        )
        ctk.CTkEntry(self, textvariable=self._inn_var, height=36).pack(fill="x", **pad)

        self._active_var = ctk.BooleanVar(
            value=self._counterparty.is_active if self._counterparty else True,
        )
        ctk.CTkCheckBox(self, text="Активный", variable=self._active_var).pack(
            anchor="w", padx=20, pady=(0, 10),
        )

        self._add_error_and_buttons()

    def _on_save(self) -> None:
        self._error.configure(text="")
        name = self._name_var.get().strip()
        if not name:
            self._error.configure(text="Название не может быть пустым")
            return
        inn = self._inn_var.get().strip() or None
        try:
            if self._counterparty is None:
                services.create_counterparty(name, inn)
            else:
                services.update_counterparty(
                    self._counterparty, name=name, inn=inn,
                    is_active=self._active_var.get(),
                )
        except Exception as e:
            self._error.configure(text=str(e))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()

class ItemGroupForm(_BaseForm):
    title_text = "Группа"

    def __init__(self, master, group=None, on_saved=None) -> None:
        self._group = group
        super().__init__(master, on_saved=on_saved)
        self.title("Редактировать группу" if group else "Новая группа")
        self.geometry("420x260")
        self._build()

    def _build(self) -> None:
        ctk.CTkLabel(self, text="Название группы:").pack(
            anchor="w", padx=20, pady=(16, 4),
        )
        self._name_var = ctk.StringVar(value=self._group.name if self._group else "")
        ctk.CTkEntry(self, textvariable=self._name_var, height=36).pack(
            fill="x", padx=20, pady=(0, 10),
        )
        self._active_var = ctk.BooleanVar(
            value=self._group.is_active if self._group else True,
        )
        ctk.CTkCheckBox(self, text="Активная", variable=self._active_var).pack(
            anchor="w", padx=20, pady=(0, 10),
        )
        self._add_error_and_buttons()

    def _on_save(self) -> None:
        self._error.configure(text="")
        name = self._name_var.get().strip()
        if not name:
            self._error.configure(text="Название не может быть пустым")
            return
        try:
            if self._group is None:
                services.create_item_group(name)
            else:
                services.update_item_group(
                    self._group, name=name, is_active=self._active_var.get(),
                )
        except Exception as e:
            self._error.configure(text=str(e))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class ItemForm(_BaseForm):
    title_text = "Товар / услуга"

    NO_GROUP = "— Без папки —"

    def __init__(self, master, item=None, default_group_id: int | None = None,
                 on_saved=None) -> None:
        self._item = item
        self._default_group_id = default_group_id
        super().__init__(master, on_saved=on_saved)
        self.title("Редактировать" if item else "Новый товар / услуга")
        self.geometry("460x560")
        self._groups_map: dict[str, int] = {}
        self._build()

    def _build(self) -> None:
        pad = {"padx": 20, "pady": (0, 10)}

        ctk.CTkLabel(self, text="Наименование:").pack(anchor="w", padx=20, pady=(16, 4))
        self._name_var = ctk.StringVar(value=self._item.name if self._item else "")
        ctk.CTkEntry(self, textvariable=self._name_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Папка:").pack(anchor="w", padx=20, pady=(0, 4))
        self._group_menu = ctk.CTkOptionMenu(self, values=[self.NO_GROUP], height=36)
        self._group_menu.pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Тип:").pack(anchor="w", padx=20, pady=(0, 4))
        self._kind_var = ctk.StringVar(
            value=self._item.kind if self._item else "product",
        )
        kind_frame = ctk.CTkFrame(self, fg_color="transparent")
        kind_frame.pack(fill="x", **pad)
        ctk.CTkRadioButton(
            kind_frame, text="Товар", variable=self._kind_var, value="product",
            fg_color="#10b981", hover_color="#059669",
            command=self._on_kind_changed,
        ).pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(
            kind_frame, text="Услуга", variable=self._kind_var, value="service",
            fg_color="#10b981", hover_color="#059669",
            command=self._on_kind_changed,
        ).pack(side="left")

        ctk.CTkLabel(self, text="Цена, ₽:").pack(anchor="w", padx=20, pady=(0, 4))
        self._retail_var = ctk.StringVar(
            value=str(self._item.retail_price) if self._item else "0",
        )
        ctk.CTkEntry(self, textvariable=self._retail_var, height=36).pack(fill="x", **pad)

        ctk.CTkLabel(self, text="Цена закупки, ₽:").pack(anchor="w", padx=20, pady=(0, 4))
        self._cost_var = ctk.StringVar(
            value=str(self._item.cost_price) if self._item else "0",
        )
        ctk.CTkEntry(self, textvariable=self._cost_var, height=36).pack(fill="x", **pad)

        self._qty_label = ctk.CTkLabel(self, text="Количество на складе:")
        self._qty_label.pack(anchor="w", padx=20, pady=(0, 4))
        self._qty_var = ctk.StringVar(
            value=str(self._item.quantity) if self._item else "0",
        )
        ctk.CTkEntry(self, textvariable=self._qty_var, height=36).pack(fill="x", **pad)

        self._active_var = ctk.BooleanVar(
            value=self._item.is_active if self._item else True,
        )
        ctk.CTkCheckBox(self, text="Активный", variable=self._active_var).pack(
            anchor="w", padx=20, pady=(0, 10),
        )

        self._add_error_and_buttons()
        self._load_groups()
        self._on_kind_changed()

    def _load_groups(self) -> None:
        groups = services.list_item_groups(only_active=True)
        self._groups_map = {g.name: g.id for g in groups}
        values = [self.NO_GROUP] + list(self._groups_map.keys())
        self._group_menu.configure(values=values)

        # Определяем, что выбрать по умолчанию
        target_id = None
        if self._item is not None:
            target_id = self._item.group_id
        elif self._default_group_id is not None:
            target_id = self._default_group_id

        chosen = self.NO_GROUP
        if target_id is not None:
            for name, gid in self._groups_map.items():
                if gid == target_id:
                    chosen = name
                    break
        self._group_menu.set(chosen)

    def _on_kind_changed(self) -> None:
        if self._kind_var.get() == "service":
            self._qty_label.configure(text_color="#94a3b8")
        else:
            self._qty_label.configure(text_color="#0f172a")

    def _on_save(self) -> None:
        self._error.configure(text="")
        name = self._name_var.get().strip()
        if not name:
            self._error.configure(text="Наименование не может быть пустым")
            return

        group_label = self._group_menu.get()
        group_id = (
            None if group_label == self.NO_GROUP
            else self._groups_map.get(group_label)
        )

        try:
            retail = float(self._retail_var.get().replace(",", ".").strip() or "0")
            cost = float(self._cost_var.get().replace(",", ".").strip() or "0")
            qty = float(self._qty_var.get().replace(",", ".").strip() or "0")
        except ValueError:
            self._error.configure(text="Проверьте числовые поля")
            return

        kind = self._kind_var.get()
        if kind == "service":
            qty = 0

        try:
            if self._item is None:
                services.create_item(name, group_id, kind, cost, retail, qty)
            else:
                services.update_item(
                    self._item, name=name, group_id=group_id, kind=kind,
                    cost_price=cost, retail_price=retail, quantity=qty,
                    is_active=self._active_var.get(),
                )
        except Exception as e:
            self._error.configure(text=str(e))
            return
        if self.on_saved:
            self.on_saved()
        self.destroy()