"""Dove il programma tiene i suoi dati su questo PC: registro, copie automatiche, icona, stato degli aggiornamenti.

Di solito %LOCALAPPDATA%\\Anonimizzatore_personale. Con il Python del Microsoft Store i file .bat scelgono un'altra cartella e la
passano in ANON_DATI, perche' Windows sposta di nascosto quello che quel Python scrive in AppData.
"""
import os
import tempfile
from pathlib import Path


def cartella():
    return Path(os.environ.get("ANON_DATI") or Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "Anonimizzatore_personale")
