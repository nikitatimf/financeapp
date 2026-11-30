import customtkinter as ctk

from gui.pages.settings_page import SettingsPage
from gui.pages.dashboard_page import DashboardPage
from gui.pages.reports_page import ReportsPage
from gui.pages.transactions_page import TransactionsPage
from gui.pages.catalog_page import CatalogPage


class MainWindow(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("FinTrack")
        self.geometry("1280x760")
        self.minsize(1024, 640)
        self.configure(fg_color="#f5f6f8")

        self._pages: dict[str, ctk.CTkFrame] = {}
        self._current_page: ctk.CTkFrame | None = None
        self._nav_buttons: dict[str, ctk.CTkButton] = {}

        self._build_layout()
        self._show_page("dashboard")

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---------- Верхняя панель ----------
        topbar = ctk.CTkFrame(self, height=72, corner_radius=0, fg_color="#ffffff")
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)

        # Логотип слева
        logo_frame = ctk.CTkFrame(topbar, fg_color="transparent")
        logo_frame.pack(side="left", padx=28, pady=16)
        ctk.CTkLabel(
            logo_frame, text="◆",
            font=ctk.CTkFont(size=22),
            text_color="#10b981",
        ).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            logo_frame, text="FinTrack",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="#0f172a",
        ).pack(side="left")

        # Навигация по центру
        nav_frame = ctk.CTkFrame(topbar, fg_color="transparent")
        nav_frame.pack(side="left", padx=40)

        nav_items = [
            ("dashboard", "Обзор"),
            ("transactions", "Операции"),
            ("catalog", "Каталог"),
            ("reports", "Аналитика"),
            ("settings", "Настройки"),
        ]

        for key, label in nav_items:
            btn = ctk.CTkButton(
                nav_frame,
                text=label,
                width=120, height=38,
                corner_radius=19,
                fg_color="#ffffff",
                hover_color="#f1f5f9",
                text_color="#64748b",
                font=ctk.CTkFont(size=14, weight="bold"),
                command=lambda k=key: self._show_page(k),
            )
            btn.pack(side="left", padx=4)
            self._nav_buttons[key] = btn

        # ---------- Контентная зона ----------
        self._content = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self._content.grid(row=1, column=0, sticky="nsew", padx=24, pady=20)
        self._content.grid_rowconfigure(0, weight=1)
        self._content.grid_columnconfigure(0, weight=1)

        self._pages["dashboard"] = DashboardPage(self._content, app=self)
        self._pages["transactions"] = TransactionsPage(self._content, app=self)
        self._pages["catalog"] = CatalogPage(self._content, app=self)
        self._pages["reports"] = ReportsPage(self._content, app=self)
        self._pages["settings"] = SettingsPage(self._content, app=self)

        for page in self._pages.values():
            page.grid(row=0, column=0, sticky="nsew")
            page.grid_remove()

    def _show_page(self, key: str) -> None:
        if self._current_page is not None:
            self._current_page.grid_remove()

        page = self._pages[key]
        page.grid()
        self._current_page = page

        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(fg_color="#10b981", text_color="#ffffff", hover_color="#059669")
            else:
                btn.configure(fg_color="#ffffff", text_color="#64748b", hover_color="#f1f5f9")

        refresh = getattr(page, "refresh", None)
        if callable(refresh):
            refresh()