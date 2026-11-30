import os
from pathlib import Path
from typing import Final

APP_DIR_NAME: Final[str] = 'FinanceApp'
DB_FILE_NAME: Final[str] = 'data.db'

def get_app_data_dir() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("Переменная окружения LOCALAPPDATA не задана")

    app_dir = Path(local_app_data) / APP_DIR_NAME

    try:
        app_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise RuntimeError(f"Не удалось создать папку данных: {app_dir}") from e

    return app_dir

def get_db_path() -> Path:
    return get_app_data_dir() / DB_FILE_NAME