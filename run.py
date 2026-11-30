import logging
import os
import sys

import customtkinter as ctk

# setup_logging ВАЖНО вызвать до других импортов проекта,
# чтобы ошибки в импортах core/gui тоже попали в лог.
from utils.logger import setup_logging

setup_logging()

from core.backup import create_backup
from core.database import close_database, init_database
from gui.main_window import MainWindow

logger = logging.getLogger(__name__)


def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def _install_tk_exception_handler(app: ctk.CTk) -> None:
    """Глобальный обработчик исключений в Tkinter.

    По умолчанию Tkinter пишет трейсбек в stderr и продолжает работу.
    В --windowed сборке stderr нет — ошибка исчезает. Здесь мы
    логируем её и показываем пользователю диалог.
    """
    from tkinter import messagebox

    def handler(exc_type, exc_value, exc_tb):
        logger.exception(
            "Необработанное исключение в GUI",
            exc_info=(exc_type, exc_value, exc_tb),
        )
        try:
            messagebox.showerror(
                "Ошибка",
                f"Произошла ошибка:\n{exc_type.__name__}: {exc_value}\n\n"
                f"Подробности записаны в лог.",
            )
        except Exception:
            pass

    app.report_callback_exception = handler


def main() -> None:
    logger.info("=== Запуск приложения ===")

    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("green")

    try:
        backup_path = create_backup()
        if backup_path:
            logger.info("Создан бэкап: %s", backup_path)
        else:
            logger.info("Бэкап не создан (первый запуск или ошибка)")
    except Exception:
        logger.exception("Не удалось создать бэкап")

    init_database()
    logger.info("База данных инициализирована")

    app: ctk.CTk | None = None
    try:
        app = MainWindow()
        _install_tk_exception_handler(app)

        if sys.platform.startswith("win"):
            try:
                app.iconbitmap(resource_path("app.ico"))
            except Exception:
                logger.warning("Не удалось установить иконку окна", exc_info=True)

        app.mainloop()
    except Exception:
        logger.exception("Критическая ошибка в mainloop")
        raise
    finally:
        try:
            close_database()
            logger.info("=== Приложение закрыто штатно ===")
        except Exception:
            logger.exception("Ошибка при закрытии БД")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.exception("Фатальная ошибка приложения")
        sys.exit(1)