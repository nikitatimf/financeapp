from tkinter import ttk, messagebox

import customtkinter as ctk

from core import services
from core.models import Item, ItemGroup
from gui.widgets.reference_form import ItemForm, ItemGroupForm
from utils.formatting import format_money, format_quantity


class CatalogPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app

        self._selected_group_id: int | None = None

        self._build_ui()
        self._apply_tree_style()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            header, text="Каталог",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True)
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=3)
        content.grid_rowconfigure(0, weight=1)

        # ---- Левая колонка: группы ----
        left = ctk.CTkFrame(content, corner_radius=14, fg_color="#ffffff")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        ctk.CTkLabel(
            left, text="Группы",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        ).pack(anchor="w", padx=16, pady=(14, 6))

        group_btns = ctk.CTkFrame(left, fg_color="transparent")
        group_btns.pack(fill="x", padx=12, pady=(0, 8))
        ctk.CTkButton(
            group_btns, text="+ Добавить", height=30, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._add_group,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            group_btns, text="Изменить", height=30, corner_radius=8,
            fg_color="#f1f5f9", hover_color="#e2e8f0", text_color="#475569",
            font=ctk.CTkFont(size=12),
            command=self._edit_group,
        ).pack(side="left")

        self._groups_list = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self._groups_list.pack(fill="both", expand=True, padx=8, pady=(0, 12))

        # ---- Правая колонка: товары/услуги ----
        right = ctk.CTkFrame(content, corner_radius=14, fg_color="#ffffff")
        right.grid(row=0, column=1, sticky="nsew")

        right_header = ctk.CTkFrame(right, fg_color="transparent")
        right_header.pack(fill="x", padx=16, pady=(14, 6))
        self._items_title = ctk.CTkLabel(
            right_header, text="Товары и услуги",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        )
        self._items_title.pack(side="left")

        ctk.CTkButton(
            right_header, text="+ Добавить", height=32, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._add_item,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            right_header, text="Изменить", height=32, corner_radius=8,
            fg_color="#f1f5f9", hover_color="#e2e8f0", text_color="#475569",
            font=ctk.CTkFont(size=12),
            command=self._edit_item,
        ).pack(side="right")

        table_frame = ctk.CTkFrame(right, fg_color="transparent")
        table_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        columns = ("name", "kind", "group", "cost", "retail", "qty", "status")
        headings = {
            "name": ("Название", 220), "kind": ("Тип", 90),
            "group": ("Группа", 140), "cost": ("Закупка", 100),
            "retail": ("Цена", 110), "qty": ("Остаток", 100),
            "status": ("Статус", 100),
        }
        self._items_tree = ttk.Treeview(
            table_frame, columns=columns, show="headings", selectmode="browse",
        )
        for col in columns:
            label, width = headings[col]
            self._items_tree.heading(col, text=label)
            self._items_tree.column(col, width=width, anchor="w")
        self._items_tree.column("cost", anchor="e")
        self._items_tree.column("retail", anchor="e")
        self._items_tree.column("qty", anchor="e")
        self._items_tree.tag_configure("inactive", foreground="#94a3b8")
        self._items_tree.bind("<Double-1>", lambda e: self._edit_item())

        scroll = ttk.Scrollbar(table_frame, orient="vertical",
                               command=self._items_tree.yview)
        self._items_tree.configure(yscrollcommand=scroll.set)
        self._items_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _apply_tree_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#ffffff", foreground="#0f172a",
            fieldbackground="#ffffff", rowheight=32, borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Treeview.Heading",
            background="#f1f5f9", foreground="#475569",
            relief="flat", padding=(10, 8),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", "#d1fae5")],
            foreground=[("selected", "#065f46")],
        )

    # ---------- Группы ----------

    def _add_group(self) -> None:
        ItemGroupForm(self.winfo_toplevel(), on_saved=self.refresh)

    def _edit_group(self) -> None:
        if self._selected_group_id is None:
            messagebox.showinfo("Группа", "Выберите группу слева")
            return
        try:
            group = ItemGroup.get_by_id(self._selected_group_id)
        except ItemGroup.DoesNotExist:
            return
        ItemGroupForm(self.winfo_toplevel(), group=group, on_saved=self.refresh)

    def _on_group_selected(self, group_id: int | None) -> None:
        self._selected_group_id = group_id
        self._refresh_groups()
        self._refresh_items()

    # ---------- Товары / услуги ----------

    def _add_item(self) -> None:
        ItemForm(
            self.winfo_toplevel(),
            default_group_id=self._selected_group_id,
            on_saved=self.refresh,
        )

    def _edit_item(self) -> None:
        sel = self._items_tree.selection()
        if not sel:
            return
        try:
            item = Item.get_by_id(int(sel[0]))
        except Item.DoesNotExist:
            return
        ItemForm(self.winfo_toplevel(), item=item, on_saved=self.refresh)

    # ---------- Данные ----------

    def refresh(self) -> None:
        self._refresh_groups()
        self._refresh_items()

    def _refresh_groups(self) -> None:
        for w in self._groups_list.winfo_children():
            w.destroy()

        # Кнопка «Все»
        is_all = self._selected_group_id is None
        all_btn = ctk.CTkButton(
            self._groups_list,
            text=f"Все товары и услуги",
            anchor="w",
            fg_color="#d1fae5" if is_all else "transparent",
            text_color="#065f46" if is_all else "#475569",
            hover_color="#e2e8f0",
            height=34, corner_radius=8,
            command=lambda: self._on_group_selected(None),
        )
        all_btn.pack(fill="x", pady=2)

        for group in services.list_item_groups(only_active=False):
            is_active = group.id == self._selected_group_id
            text = group.name if group.is_active else f"{group.name} (неактивна)"
            btn = ctk.CTkButton(
                self._groups_list,
                text=text,
                anchor="w",
                fg_color="#d1fae5" if is_active else "transparent",
                text_color="#065f46" if is_active else (
                    "#475569" if group.is_active else "#94a3b8"
                ),
                hover_color="#e2e8f0",
                height=34, corner_radius=8,
                command=lambda gid=group.id: self._on_group_selected(gid),
            )
            btn.pack(fill="x", pady=2)

    def _refresh_items(self) -> None:
        for row in self._items_tree.get_children():
            self._items_tree.delete(row)

        if self._selected_group_id is None:
            self._items_title.configure(text="Все товары и услуги")
            items = services.list_items(only_active=False)
        else:
            try:
                group = ItemGroup.get_by_id(self._selected_group_id)
                self._items_title.configure(text=f"Группа: {group.name}")
            except ItemGroup.DoesNotExist:
                self._items_title.configure(text="Товары и услуги")
            items = services.list_items(
                group_id=self._selected_group_id, only_active=False,
            )

        for it in items:
            kind_label = "Товар" if it.kind == "product" else "Услуга"
            qty_str = format_quantity(it.quantity) if it.kind == "product" else "—"
            status = "активен" if it.is_active else "неактивен"
            tags = () if it.is_active else ("inactive",)
            self._items_tree.insert(
                "", "end", iid=str(it.id),
                values=(
                    it.name,
                    kind_label,
                    it.group.name if it.group else "—",
                    format_money(it.retail_price),
                    format_money(it.cost_price),
                    qty_str,
                    status,
                ),
                tags=tags,
            )