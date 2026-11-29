# Konsolloggen sparas ocksa som textfil: en fil per start i mappen loggar.
# Bara de senaste MAX_LOGGAR sparas, aldre tas bort automatiskt.

import glob
import os
import sys
import time

VERSION = "2026-11-15 am"   # visas vid start, sa att man ser om filen ar bytt


class Tee:
    """Skriver bade till konsolen och till filen."""
    def __init__(self, konsol, fil):
        self.konsol, self.fil = konsol, fil

    def write(self, text):
        self.konsol.write(text)
        try:
            self.fil.write(text)
            self.fil.flush()
        except (OSError, ValueError):
            pass                       # loggfilen far aldrig stoppa programmet
        return len(text)

    def flush(self):
        self.konsol.flush()

    def __getattr__(self, namn):
        return getattr(self.konsol, namn)


def rensa(mapp, max_antal):
    """Ta bort de aldsta loggarna sa att hogst max_antal finns kvar."""
    filer = sorted(glob.glob(os.path.join(mapp, "*.txt")))
    for gammal in filer[:max(0, len(filer) - max_antal)]:
        try:
            os.remove(gammal)
        except OSError:
            pass


def starta(mapp, max_antal=20, nu=None):
    """Borja logga till mapp/AAAAMMDD-HHMMSS.txt. Returnerar filens sokvag eller None."""
    if not mapp:
        return None
    try:
        os.makedirs(mapp, exist_ok=True)
        rensa(mapp, max_antal - 1)
        fil = os.path.join(mapp, time.strftime("%Y%m%d-%H%M%S", time.localtime(nu)) + ".txt")
        strom = open(fil, "a", encoding="utf-8")
        sys.stdout = Tee(sys.stdout, strom)
        # Version am: felmeddelanden (traceback) gar till stderr. Forut kom de inte med i
        # loggfilen, bara i fonstret.
        sys.stderr = Tee(sys.stderr, strom)
        return fil
    except OSError as fel:
        print(f"  [logg] kunde inte starta loggfilen: {fel}")
        return None
