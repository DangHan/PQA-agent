"""
Zip password check: verify zip is encrypted with password.
"""
from pathlib import Path

import zipfile


def is_zip_password_protected(path: Path) -> bool:
    """
    Return True if zip requires a password to open.
    Tries to read first file without password; if RuntimeError (encrypted/bad password), return True.
    """
    path = Path(path)
    if not path.exists():
        return False
    try:
        with zipfile.ZipFile(path, "r") as z:
            names = z.namelist()
            if not names:
                return False
            try:
                z.read(names[0])
            except RuntimeError as e:
                msg = str(e).lower()
                if "encrypted" in msg or "password" in msg or "bad password" in msg:
                    return True
                raise
        return False
    except zipfile.BadZipFile:
        return False
