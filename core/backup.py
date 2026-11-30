import logging
import shutil
from datetime import datetime
from pathlib import Path

from utils.paths import get_app_data_dir, get_db_path

logger = logging.getLogger(__name__)

BACKUP_DIR_NAME = "backups"
MAX_BACKUPS = 10


def _backup_dir() -> Path:
    path = get_app_data_dir() / BACKUP_DIR_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def create_backup() -> Path | None:
    db_path = get_db_path()
    if not db_path.exists():
        return None

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = _backup_dir() / f"data_{timestamp}.db"

    try:
        shutil.copy2(db_path, backup_path)
    except OSError:
        logger.exception("Не удалось создать бэкап")
        return None

    _rotate_backups()
    return backup_path


def _rotate_backups() -> None:
    backups = sorted(
        _backup_dir().glob("data_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in backups[MAX_BACKUPS:]:
        try:
            old.unlink()
            logger.debug("Удалён старый бэкап: %s", old.name)
        except OSError:
            logger.exception("Не удалось удалить бэкап %s", old.name)


def list_backups() -> list[Path]:
    if not _backup_dir().exists():
        return []
    return sorted(
        _backup_dir().glob("data_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
def restore_backup(backup_path: Path) -> bool:
    """Восстанавливает data.db из бэкапа.

    ВАЖНО: перед вызовом соединение с БД должно быть закрыто.
    Перед восстановлением создаёт страховочный бэкап текущей БД.
    Возвращает True при успехе, False — при ошибке.
    """
    if not backup_path.exists():
        logger.error("Бэкап не найден: %s", backup_path)
        return False

    db_path = get_db_path()

    # Страховочный бэкап текущей БД — на случай, если восстановили не тот файл
    if db_path.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safety = _backup_dir() / f"data_pre_restore_{timestamp}.db"
        try:
            shutil.copy2(db_path, safety)
            logger.info("Создан страховочный бэкап: %s", safety.name)
        except OSError:
            logger.exception("Не удалось создать страховочный бэкап — отмена восстановления")
            return False

    try:
        shutil.copy2(backup_path, db_path)
        logger.info("БД восстановлена из %s", backup_path.name)
        return True
    except OSError:
        logger.exception("Не удалось восстановить БД из %s", backup_path.name)
        return False


def backup_info(path: Path) -> dict:
    """Метаданные бэкапа для отображения в UI."""
    stat = path.stat()
    return {
        "path": path,
        "name": path.name,
        "size_kb": stat.st_size / 1024,
        "mtime": datetime.fromtimestamp(stat.st_mtime),
    }