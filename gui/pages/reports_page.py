from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from tkinter import ttk, messagebox, filedialog

import customtkinter as ctk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core import services
from utils.csv_export import export_report, default_report_filename
from utils.formatting import format_money


class ReportsPage(ctk.CTkFrame):
    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app

        self._date_from_var = ctk.StringVar(value=(date.today() - timedelta(days=29)).isoformat())
        self._date_to_var = ctk.StringVar(value=date.today().isoformat())
        self._type_var = ctk.StringVar(value="expense")

        # Ссылки на canvas'ы, чтобы при refresh() заменить их содержимое
        self._pie_canvas: FigureCanvasTkAgg | None = None
        self._line_canvas: FigureCanvasTkAgg | None = None

        self._build_ui()
        self._apply_tree_style()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))
        ctk.CTkLabel(
            header, text="Аналитика",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        # Фильтры
        filters = ctk.CTkFrame(self, corner_radius=14, fg_color="#ffffff")
        filters.pack(fill="x", pady=(0, 12))
        inner = ctk.CTkFrame(filters, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=12)

        ctk.CTkLabel(inner, text="С:", text_color="#64748b").pack(side="left")
        ctk.CTkEntry(
            inner, textvariable=self._date_from_var,
            width=110, height=34, corner_radius=8,
        ).pack(side="left", padx=(4, 12))
        ctk.CTkLabel(inner, text="По:", text_color="#64748b").pack(side="left")
        ctk.CTkEntry(
            inner, textvariable=self._date_to_var,
            width=110, height=34, corner_radius=8,
        ).pack(side="left", padx=(4, 12))

        ctk.CTkRadioButton(
            inner, text="Доходы",
            variable=self._type_var, value="income",
            command=self.refresh,
            fg_color="#10b981", hover_color="#059669",
            text_color="#0f172a",
        ).pack(side="left", padx=(0, 12))
        ctk.CTkRadioButton(
            inner, text="Расходы",
            variable=self._type_var, value="expense",
            command=self.refresh,
            fg_color="#10b981", hover_color="#059669",
            text_color="#0f172a",
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            inner, text="Применить", width=110, height=34, corner_radius=8,
            fg_color="#10b981", hover_color="#059669",
            command=self.refresh,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            inner, text="Экспорт", width=110, height=34, corner_radius=8,
            fg_color="#eff6ff", hover_color="#dbeafe",
            text_color="#3b82f6",
            command=self._on_export,
        ).pack(side="right")

        # Основная область: слева таблица, справа круговая
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True)
        content.grid_columnconfigure(0, weight=3)
        content.grid_columnconfigure(1, weight=2)
        content.grid_rowconfigure(0, weight=1)

        # Левая колонка — таблица + итог
        left = ctk.CTkFrame(content, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))

        table_frame = ctk.CTkFrame(left, corner_radius=14, fg_color="#ffffff")
        table_frame.pack(fill="both", expand=True)
        inner_table = ctk.CTkFrame(table_frame, fg_color="transparent")
        inner_table.pack(fill="both", expand=True, padx=6, pady=6)

        columns = ("category", "total", "share")
        headings = {"category": "Категория", "total": "Сумма", "share": "Доля"}
        widths = {"category": 260, "total": 150, "share": 100}

        self._tree = ttk.Treeview(
            inner_table, columns=columns, show="headings", selectmode="none",
        )
        for col in columns:
            self._tree.heading(col, text=headings[col])
            self._tree.column(col, width=widths[col], anchor="w")
        self._tree.column("total", anchor="e")
        self._tree.column("share", anchor="e")

        scroll = ttk.Scrollbar(inner_table, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scroll.set)
        self._tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self._total_label = ctk.CTkLabel(
            left, text="",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color="#0f172a",
        )
        self._total_label.pack(anchor="e", pady=(8, 0))

        # Правая колонка — круговая диаграмма
        right = ctk.CTkFrame(content, corner_radius=14, fg_color="#ffffff")
        right.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        ctk.CTkLabel(
            right, text="Распределение по категориям",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        ).pack(anchor="w", padx=18, pady=(16, 4))

        self._pie_frame = ctk.CTkFrame(right, fg_color="transparent")
        self._pie_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # Нижняя полоса — линейный график на всю ширину
        line_holder = ctk.CTkFrame(self, corner_radius=14, fg_color="#ffffff", height=260)
        line_holder.pack(fill="x", pady=(12, 0))
        line_holder.pack_propagate(False)

        ctk.CTkLabel(
            line_holder, text="Динамика за 12 месяцев",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        ).pack(anchor="w", padx=18, pady=(12, 4))

        self._line_frame = ctk.CTkFrame(line_holder, fg_color="transparent")
        self._line_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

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

    # ---------- Данные и графики ----------

    def refresh(self) -> None:
        try:
            d_from = date.fromisoformat(self._date_from_var.get().strip())
            d_to = date.fromisoformat(self._date_to_var.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка", "Дата должна быть в формате ГГГГ-ММ-ДД")
            return
        if d_from > d_to:
            messagebox.showerror("Ошибка", "Дата «С» не может быть позже «По»")
            return

        op_type = self._type_var.get()
        rows = services.get_report_by_category(d_from, d_to, op_type)

        # --- Таблица ---
        for row in self._tree.get_children():
            self._tree.delete(row)

        total = Decimal("0")
        for row in rows:
            total += row["total"]

        for row in rows:
            share = (row["total"] / total * 100) if total > 0 else Decimal("0")
            self._tree.insert(
                "", "end",
                values=(
                    row["category_name"],
                    format_money(row["total"]),
                    f"{share:.1f} %".replace(".", ","),
                ),
            )

        type_label = "доходов" if op_type == "income" else "расходов"
        self._total_label.configure(text=f"Итого {type_label}: {format_money(total)}")

        # --- Круговая диаграмма ---
        self._render_pie(rows, op_type)

        # --- Линейный график за 12 месяцев ---
        today = date.today()
        twelve_months_ago = today.replace(day=1)
        for _ in range(11):
            twelve_months_ago = (twelve_months_ago - timedelta(days=1)).replace(day=1)
        monthly = services.get_monthly_totals(twelve_months_ago, today)
        self._render_line(monthly)

    def _render_pie(self, rows: list[dict], op_type: str) -> None:
        for w in self._pie_frame.winfo_children():
            w.destroy()

        if not rows:
            ctk.CTkLabel(
                self._pie_frame, text="Нет данных за период",
                text_color="#94a3b8",
            ).pack(expand=True)
            return

        # Ограничиваем топ-8 категорий, остальные в "Прочее"
        top = rows[:8]
        rest = rows[8:]
        labels = [r["category_name"] for r in top]
        values = [float(r["total"]) for r in top]
        if rest:
            labels.append("Прочее")
            values.append(float(sum((r["total"] for r in rest), Decimal("0"))))

        fig = Figure(figsize=(4, 3.2), dpi=100, facecolor="#ffffff")
        ax = fig.add_subplot(111)
        palette = ["#10b981", "#3b82f6", "#f59e0b", "#ef4444", "#8b5cf6",
                   "#06b6d4", "#ec4899", "#84cc16", "#94a3b8"]

        wedges, _ = ax.pie(
            values, startangle=90, colors=palette[:len(values)],
            wedgeprops={"width": 0.42, "edgecolor": "#ffffff", "linewidth": 2},
        )
        # Легенда с процентами
        total_value = sum(values)
        legend_labels = [
            f"{label} — {val / total_value * 100:.1f}%"
            for label, val in zip(labels, values)
        ]
        ax.legend(
            wedges, legend_labels, loc="center left",
            bbox_to_anchor=(1.0, 0.5), frameon=False, fontsize=8,
        )
        # Центральная цифра
        ax.text(0, 0, format_money(Decimal(str(total_value))),
                ha="center", va="center",
                fontsize=12, fontweight="bold", color="#0f172a")
        ax.set_title(
            "Доходы" if op_type == "income" else "Расходы",
            fontsize=11, color="#475569", pad=8,
        )
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self._pie_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._pie_canvas = canvas

    def _render_line(self, monthly: list[dict]) -> None:
        for w in self._line_frame.winfo_children():
            w.destroy()

        if not monthly:
            return

        labels = [m["month"] for m in monthly]
        incomes = [float(m["income"]) for m in monthly]
        expenses = [float(m["expense"]) for m in monthly]

        fig = Figure(figsize=(10, 2.4), dpi=100, facecolor="#ffffff")
        ax = fig.add_subplot(111)

        ax.plot(labels, incomes, marker="o", color="#10b981", linewidth=2, label="Доходы")
        ax.plot(labels, expenses, marker="o", color="#ef4444", linewidth=2, label="Расходы")

        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#e2e8f0")
        ax.spines["bottom"].set_color("#e2e8f0")
        ax.tick_params(colors="#64748b", labelsize=8)
        ax.grid(axis="y", color="#e2e8f0", linestyle="--", alpha=0.6)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        ax.set_ylim(bottom=0)
        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self._line_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._line_canvas = canvas

    # ---------- Экспорт ----------

    def _on_export(self) -> None:
        try:
            d_from = date.fromisoformat(self._date_from_var.get().strip())
            d_to = date.fromisoformat(self._date_to_var.get().strip())
        except ValueError:
            messagebox.showerror("Ошибка", "Дата должна быть в формате ГГГГ-ММ-ДД")
            return
        if d_from > d_to:
            messagebox.showerror("Ошибка", "Дата «С» не может быть позже «По»")
            return

        op_type = self._type_var.get()
        rows = services.get_report_by_category(d_from, d_to, op_type)
        if not rows:
            messagebox.showinfo("Экспорт", "Нет данных за выбранный период")
            return

        filepath = filedialog.asksaveasfilename(
            title="Сохранить отчёт в CSV",
            defaultextension=".csv",
            initialfile=default_report_filename(d_from, d_to, op_type),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not filepath:
            return

        try:
            export_report(rows, Path(filepath),
                          date_from=d_from, date_to=d_to, operation_type=op_type)
        except OSError as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{e}")
            return

        messagebox.showinfo("Экспорт", f"Отчёт сохранён:\n{filepath}")