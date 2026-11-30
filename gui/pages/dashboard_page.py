from datetime import date

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from core import services
from utils.formatting import format_money, format_quantity


class DashboardPage(ctk.CTkFrame):
    PERIOD_LABELS = {
        "День": "day",
        "Неделя": "week",
        "Месяц": "month",
        "Год": "year",
    }

    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self._current_period = "month"

        self._kpi_labels: dict[str, ctk.CTkLabel] = {}
        self._chart_title: ctk.CTkLabel | None = None
        self._chart_frame: ctk.CTkFrame | None = None
        self._chart_holder: ctk.CTkFrame | None = None
        self._kpi_frame: ctk.CTkFrame | None = None
        self._warehouse_labels: dict[str, ctk.CTkLabel] = {}
        self._warehouse_subtitle: ctk.CTkLabel | None = None
        self._chart_visible = True

        self._build_ui()

    # ---------- UI ----------

    def _build_ui(self) -> None:
        # 1. Заголовок + переключатель
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 16))

        ctk.CTkLabel(
            header, text="Обзор",
            font=ctk.CTkFont(size=26, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        self._period_switch = ctk.CTkSegmentedButton(
            header,
            values=list(self.PERIOD_LABELS.keys()),
            command=self._on_period_changed,
            height=38,
            corner_radius=19,
            font=ctk.CTkFont(size=13, weight="bold"),
            selected_color="#10b981",
            selected_hover_color="#059669",
            unselected_color="#ffffff",
            unselected_hover_color="#f1f5f9",
            text_color="#0f172a",
        )
        self._period_switch.set("Месяц")
        self._period_switch.pack(side="right")

        # 2. Контейнер графика
        self._chart_holder = ctk.CTkFrame(self, corner_radius=16, fg_color="#ffffff")
        self._chart_holder.pack(fill="both", expand=True, pady=(0, 16))

        self._chart_title = ctk.CTkLabel(
            self._chart_holder, text="",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        )
        self._chart_title.pack(anchor="w", padx=20, pady=(16, 4))

        self._chart_frame = ctk.CTkFrame(self._chart_holder, fg_color="transparent")
        self._chart_frame.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        # 3. KPI-карточки (4 шт. — выручка, себестоимость, прибыль, средний чек)
        self._kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._kpi_frame.pack(fill="x")
        for i in range(4):
            self._kpi_frame.grid_columnconfigure(i, weight=1, uniform="kpi")

        kpi_defs = [
            ("revenue", "Выручка", "#10b981", "#ecfdf5"),
            ("cost", "Себестоимость", "#ef4444", "#fef2f2"),
            ("profit", "Прибыль", "#3b82f6", "#eff6ff"),
            ("avg_check", "Средний чек", "#8b5cf6", "#f5f3ff"),
        ]
        for i, (key, title, accent, bg) in enumerate(kpi_defs):
            card = ctk.CTkFrame(self._kpi_frame, corner_radius=14, fg_color=bg)
            card.grid(
                row=0, column=i,
                padx=(0 if i == 0 else 6, 0 if i == 3 else 6),
                sticky="nsew",
            )
            ctk.CTkLabel(
                card, text=title.upper(),
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=accent,
            ).pack(anchor="w", padx=18, pady=(14, 2))
            value = ctk.CTkLabel(
                card, text="—",
                font=ctk.CTkFont(size=20, weight="bold"),
                text_color="#0f172a",
            )
            value.pack(anchor="w", padx=18, pady=(0, 14))
            self._kpi_labels[key] = value

        # 4. Блок «Оценка склада» — РОВНО ОДИН РАЗ
        warehouse_section = ctk.CTkFrame(self, corner_radius=16, fg_color="#ffffff")
        warehouse_section.pack(fill="x", pady=(16, 0))

        wh_header = ctk.CTkFrame(warehouse_section, fg_color="transparent")
        wh_header.pack(fill="x", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            wh_header, text="Оценка склада",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        self._warehouse_subtitle = ctk.CTkLabel(
            wh_header, text="",
            font=ctk.CTkFont(size=11),
            text_color="#94a3b8",
        )
        self._warehouse_subtitle.pack(side="right")

        wh_cards = ctk.CTkFrame(warehouse_section, fg_color="transparent")
        wh_cards.pack(fill="x", padx=14, pady=(0, 16))
        for i in range(3):
            wh_cards.grid_columnconfigure(i, weight=1, uniform="wh")

        wh_defs = [
            ("quantity", "Количество единиц", "#0ea5e9", "#f0f9ff"),
            ("cost", "По себестоимости", "#8b5cf6", "#f5f3ff"),
            ("retail", "В розничных ценах", "#10b981", "#ecfdf5"),
        ]
        for i, (key, title, accent, bg) in enumerate(wh_defs):
            card = ctk.CTkFrame(wh_cards, corner_radius=12, fg_color=bg)
            card.grid(
                row=0, column=i,
                padx=(0 if i == 0 else 6, 0 if i == 2 else 6),
                sticky="nsew",
            )
            ctk.CTkLabel(
                card, text=title.upper(),
                font=ctk.CTkFont(size=10, weight="bold"),
                text_color=accent,
            ).pack(anchor="w", padx=16, pady=(12, 2))
            value = ctk.CTkLabel(
                card, text="—",
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color="#0f172a",
            )
            value.pack(anchor="w", padx=16, pady=(0, 12))
            self._warehouse_labels[key] = value
    # ---------- Обработчики ----------

    def _on_period_changed(self, label: str) -> None:
        self._current_period = self.PERIOD_LABELS[label]
        self.refresh()

    # ---------- Данные ----------

    def refresh(self) -> None:
        kpi = services.get_dashboard_kpi(self._current_period)

        # KPI-карточки — всегда
        self._kpi_labels["revenue"].configure(text=format_money(kpi["revenue"]))
        self._kpi_labels["cost"].configure(text=format_money(kpi["cost"]))

        profit = kpi["profit"]
        profit_text = format_money(profit)
        if profit < 0:
            profit_text = "−" + format_money(-profit)
        self._kpi_labels["profit"].configure(text=profit_text)
        self._kpi_labels["avg_check"].configure(text=format_money(kpi["avg_check"]))

        # Склад — всегда, независимо от периода
        wh = services.get_warehouse_summary()
        self._warehouse_labels["quantity"].configure(text=format_quantity(wh["total_qty"]))
        self._warehouse_labels["retail"].configure(text=format_money(wh["total_retail"]))
        self._warehouse_labels["cost"].configure(text=format_money(wh["total_cost"]))
        if wh["products_count"] == 0:
            self._warehouse_subtitle.configure(text="Товаров нет — добавьте в Настройках → Товары")
        else:
            self._warehouse_subtitle.configure(
                text=f"{wh['products_count']} позиций на складе",
            )

        # График — только для недели/месяца/года
        if self._current_period == "day":
            if self._chart_visible:
                self._chart_holder.pack_forget()
                self._chart_visible = False
            return

        if not self._chart_visible:
            self._chart_holder.pack(
                fill="both", expand=True, pady=(0, 16), before=self._kpi_frame,
            )
            self._chart_visible = True

        chart = services.get_dashboard_chart(self._current_period)
        if chart is None:
            return
        self._chart_title.configure(text=chart["title"])
        self._render_chart(chart)

    def _render_chart(self, chart: dict) -> None:
        for w in self._chart_frame.winfo_children():
            w.destroy()

        labels = chart["labels"]
        incomes = chart["income"]
        expenses = chart["expense"]

        width_in = max(6.0, self._chart_frame.winfo_width() / 100) if self._chart_frame.winfo_width() > 10 else 10.0
        height_in = max(2.0, self._chart_frame.winfo_height() / 100) if self._chart_frame.winfo_height() > 10 else 3.0

        fig = Figure(figsize=(width_in, height_in), dpi=100, facecolor="#ffffff")
        ax = fig.add_subplot(111)

        x = list(range(len(labels)))
        width = 0.38
        ax.bar([i - width / 2 for i in x], incomes, width,
               color="#10b981", label="Выручка", zorder=3)
        ax.bar([i + width / 2 for i in x], expenses, width,
               color="#ef4444", label="Себестоимость", zorder=3)

        ax.set_xticks(x)
        rotation = 0
        fontsize = 9
        if len(labels) > 12:
            rotation = 45
            fontsize = 7
        ax.set_xticklabels(labels, rotation=rotation,
                           ha="right" if rotation else "center",
                           fontsize=fontsize, color="#64748b")

        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#e2e8f0")
        ax.spines["bottom"].set_color("#e2e8f0")
        ax.tick_params(axis="y", colors="#64748b", labelsize=8)
        ax.grid(axis="y", color="#e2e8f0", linestyle="--", alpha=0.6, zorder=0)
        ax.legend(frameon=False, fontsize=9, loc="upper right")

        if not any(incomes) and not any(expenses):
            ax.text(0.5, 0.5, "Нет операций за период",
                    ha="center", va="center", transform=ax.transAxes,
                    color="#94a3b8", fontsize=11)

        fig.tight_layout()

        canvas = FigureCanvasTkAgg(fig, master=self._chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)