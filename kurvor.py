# Kurvor - riktiga kurvnummer och kanda kurvnamn for coachningen.
#
# kurvor.json skapas EN gang av hamta_kurvor.py pa din dator (kraver internet och FastF1).
# Den innehaller, per bana (spelets m_trackId), banans langd och var varje kurva ligger
# (meter fran mallinjen) enligt F1:s data via FastF1. FastF1 skriver sjalv att kurvdatan
# ar ungefarlig, darfor kopplas en plats bara till en kurva som ligger nara (KURVA_NARA m).
# Spelets banlangd kan skilja lite fran den riktiga, sa avstandet skalas om.
#
# Kurvnamnen nedan ar kontrollerade mot flera kallor (F1, Mercedes-AMG F1, Autosport m.fl.,
# 2026-11-07). Banor som saknas har far bara nummer: "Turn 4".

import json
import os

VERSION = "2026-12-05 at"   # visas vid start, sa att man ser om filen ar bytt

KURVA_NARA = 150    # meter: narmare an sa = den kurvan (beraknat)

# m_trackId -> {kurvnummer: namn}. Bara namn som kallorna ar overens om.
NAMN = {
    7: {"1": "Abbey", "2": "Farm", "3": "Village", "4": "The Loop", "5": "Aintree",
        "6": "Brooklands", "7": "Luffield", "8": "Woodcote", "9": "Copse",
        "10": "Maggotts", "11": "Maggotts", "12": "Becketts", "13": "Becketts",
        "14": "Chapel", "15": "Stowe", "16": "Vale", "17": "Club", "18": "Club"},   # Silverstone
    10: {"1": "La Source", "2": "Eau Rouge", "3": "Eau Rouge", "4": "Raidillon",
         "5": "Les Combes", "6": "Les Combes", "7": "Malmedy", "8": "Bruxelles",
         "10": "Pouhon", "11": "Pouhon", "18": "the Bus Stop", "19": "the Bus Stop"},  # Spa
    11: {"1": "the first chicane", "2": "the first chicane", "3": "Biassono",
         "4": "the Roggia", "5": "the Roggia", "6": "Lesmo 1", "7": "Lesmo 2",
         "8": "Ascari", "9": "Ascari", "10": "Ascari", "11": "Parabolica"},       # Monza
    5: {"1": "Sainte Devote", "3": "Massenet", "4": "Casino", "5": "Mirabeau",
        "6": "the hairpin", "7": "Mirabeau", "8": "Portier", "10": "the chicane",
        "11": "the chicane", "12": "Tabac", "13": "the Swimming Pool",
        "14": "the Swimming Pool", "15": "the Swimming Pool", "16": "the Swimming Pool",
        "18": "Rascasse", "19": "Antony Noghes"},                                   # Monaco
    13: {"3": "the Esses", "4": "the Esses", "5": "the Esses", "6": "the Esses",
         "7": "Dunlop", "8": "Degner 1", "9": "Degner 2", "11": "the hairpin",
         "13": "Spoon", "14": "Spoon", "15": "130R", "16": "the chicane",
         "17": "the chicane"},                                                       # Suzuka
    16: {"1": "the Senna S", "2": "the Senna S", "3": "Curva do Sol",
         "4": "Descida do Lago", "5": "Descida do Lago", "6": "Ferradura", "7": "Ferradura",
         "8": "Laranjinha", "9": "Pinheirinho", "10": "Bico de Pato", "11": "Mergulho",
         "12": "Juncao"},                                                           # Interlagos
}


class Kurvor:
    def __init__(self, fil):
        self.data = {}
        if fil and os.path.exists(fil):
            try:
                with open(fil, encoding="utf-8") as f:
                    self.data = {int(k): v for k, v in json.load(f).items()}
            except (OSError, ValueError) as fel:
                print(f"  [kurvor] {os.path.basename(fil)} gick inte att lasa: {fel}")

    def har(self, bana):
        return bana in self.data and bool(self.data[bana].get("kurvor"))

    def kurva(self, bana, distans, banlangd):
        """(nummer, namn eller None) for kurvan narmast distans (spelets meter), eller None."""
        b = self.data.get(bana)
        if not b or not banlangd or distans is None:
            return None
        langd = b.get("langd") or banlangd
        d = distans * langd / banlangd                 # beraknat: spelets meter -> filens enhet
        # Version at: kurvor.json ar i tiondels meter (MultiViewer), sa gransen skalas ocksa.
        # Forut blev den ca 15 m och nastan inga kurvor hittades (loggen 2026-12-05 19:33).
        nara = KURVA_NARA * langd / banlangd
        basta = None
        for dist, nr, bokstav in b.get("kurvor", []):
            avst = min(abs(dist - d), langd - abs(dist - d))
            if avst <= nara and (basta is None or avst < basta[0]):
                basta = (avst, f"{nr}{bokstav or ''}")
        if not basta:
            return None
        nr = basta[1]
        namn = NAMN.get(bana, {})
        return nr, namn.get(nr) or namn.get(nr.rstrip("ABCDEFGH"))

    def etikett(self, bana, distans, banlangd):
        """'Copse' / 'Turn 4' / None."""
        k = self.kurva(bana, distans, banlangd)
        if not k:
            return None
        return k[1] or f"Turn {k[0]}"
