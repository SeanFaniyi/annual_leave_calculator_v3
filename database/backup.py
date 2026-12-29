import sqlite3
from datetime import datetime
from pathlib import Path

from database.month_handler import get_database_path


def backup_database(reason, db_path=None):
    """
    Copy the database into a "backups" folder beside it.

    Returns the path of the copy, or None if there is no database yet.
    To restore one, close the app and copy it over the database file.
    """

    db_path = Path(db_path or get_database_path())

    if not db_path.exists():
        return None

    backup_folder = db_path.parent / "backups"
    backup_folder.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
    backup_path = backup_folder / f"{db_path.stem}_{timestamp}_{reason}.db"

    source = sqlite3.connect(db_path)
    target = sqlite3.connect(backup_path)

    try:
        source.backup(target)
    finally:
        target.close()
        source.close()

    return backup_path
