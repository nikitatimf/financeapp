import logging
import logging.handlers

from utils.paths import get_app_data_dir

LOG_FILE_NAME = "app.log"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_BYTES = 1_000_000  # ~1 МБ на файл
BACKUP_COUNT = 3       # app.log.1, app.log.2, app.log.3


def setup_logging(level: int = logging.INFO) -> None:
    """Настраивает корневой логгер. Идемпотентно: повторный вызов не дублирует хендлеры."""
    root = logging.getLogger()
    if root.handlers:
        return  # уже настроен — не дублируем

    root.setLevel(level)

    log_path = get_app_data_dir() / LOG_FILE_NAME

    # Ротирующийся файловый хендлер: пишет в app.log, при переполнении
    # сдвигает старые в app.log.1, app.log.2, ...
    file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))
    root.addHandler(file_handler)

    # Консольный хендлер — полезен при запуске из терминала
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT))
    root.addHandler(console_handler)