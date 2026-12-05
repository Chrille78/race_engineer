# Minne per bana: en liten JSON-fil per bana (spelets m_trackId) i mappen minne.
# Bara spelets varden sparas: tider, sektorer, placering, setup. Inget ljud.
#   race: basta racevarv har, basta sektorer, senaste placering och startplats, vilken
#         sektor som varit svagast (raknas per race), uppmatt depaforlust (beraknad)
#   tt:   basta sektorer nagonsin (spelets PB-sektorer och dina basta sektorer i passen),
#         setupen nar du satte ditt PB

import json
import os
import time

VERSION = "2026-12-05 at"   # visas vid start, sa att man ser om filen ar bytt

SVAG_TAPP = 0.15     # sek i snitt mot egen basta sektor: da raknas sektorn som svag i racet
SVAG_ANTAL = 2       # sa manga race med samma svaga sektor innan han namner det
MIN_RACEVARV = 3     # rena varv som kravs for att racet ska sparas


class Minne:
    def __init__(self, mapp):
        self.mapp = mapp
        self._cache = {}
        self.nollstall()

    def nollstall(self):
        """Nytt pass: det som samlas under passet."""
        self.sektor_summa = [0.0, 0.0, 0.0]
        self.sektor_antal = 0
        self.sparat_race = False
        self.basta_nagonsin_sagt = False
        self._pass_nu = set()           # version at: (bana, lage) som har en rad for passet

    # ---------- Filer ----------
    def _fil(self, bana):
        return os.path.join(self.mapp, f"bana_{bana}.json")

    def hamta(self, bana):
        if bana is None or bana < 0:
            return None
        if bana not in self._cache:
            data = {"bana": bana, "race": {}, "tt": {}}
            try:
                with open(self._fil(bana), encoding="utf-8") as f:
                    data.update(json.load(f))
            except (OSError, ValueError):
                pass
            self._cache[bana] = data
        return self._cache[bana]

    def spara(self, bana):
        data = self._cache.get(bana)
        if not data or not self.mapp:
            return
        try:
            os.makedirs(self.mapp, exist_ok=True)
            tmp = self._fil(bana) + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            os.replace(tmp, self._fil(bana))
        except OSError as fel:
            print(f"  [minne] kunde inte spara: {fel}")

    # ---------- Kurvor (version al: interna skamt) ----------
    def kurva_av(self, bana, kurva):
        """Track limits i kurvan: raknas upp och sparas. Returnerar antalet (alla pass)."""
        data = self.hamta(bana)
        if data is None or not kurva:
            return 0
        k = data.setdefault("kurvor_av", {})
        k[kurva] = k.get(kurva, 0) + 1
        self.spara(bana)
        return k[kurva]

    # ---------- Race ----------
    def race_sektorer(self, diff):
        """Ett rent varv: skillnad mot egna basta sektorer i passet (spelets sektortider)."""
        for k in range(3):
            self.sektor_summa[k] += diff[k]
        self.sektor_antal += 1

    def svagast_nu(self):
        if self.sektor_antal < MIN_RACEVARV:
            return None
        snitt = [x / self.sektor_antal for x in self.sektor_summa]
        k = max(range(3), key=lambda i: snitt[i])
        return k + 1 if snitt[k] >= SVAG_TAPP else None

    def basta_racevarv(self, bana):
        d = self.hamta(bana)
        return d["race"].get("basta_varv") if d else None

    def spara_race(self, bana, rena_tider, pos, grid, varv_totalt, depaforlust=None):
        """Vid malgang. rena_tider: dina rena varvtider (s)."""
        d = self.hamta(bana)
        if not d or self.sparat_race or len(rena_tider) < MIN_RACEVARV:
            return
        self.sparat_race = True
        r = d["race"]
        r["antal"] = r.get("antal", 0) + 1
        basta = min(rena_tider)
        if not r.get("basta_varv") or basta < r["basta_varv"]:
            r["basta_varv"] = round(basta, 3)
        r["senaste"] = {"pos": pos, "grid": grid, "varv": varv_totalt,
                        "datum": time.strftime("%Y-%m-%d")}
        r.setdefault("historik", []).append(pos)     # version an: svit (de 10 senaste)
        del r["historik"][:-10]
        svag = self.svagast_nu()
        r.setdefault("svag", {})
        if svag:
            r["svag"][str(svag)] = r["svag"].get(str(svag), 0) + 1
        if depaforlust:
            r["depaforlust"] = round(depaforlust, 1)
        self.spara(bana)

    def svag_sektor(self, bana):
        """Sektorn som varit svagast i flest race har (minst SVAG_ANTAL), annars None."""
        d = self.hamta(bana)
        svag = (d or {}).get("race", {}).get("svag", {})
        if not svag:
            return None
        k, n = max(svag.items(), key=lambda x: x[1])
        return int(k) if n >= SVAG_ANTAL else None

    def depaforlust(self, bana):
        d = self.hamta(bana)
        return (d or {}).get("race", {}).get("depaforlust")

    def senaste_race(self, bana):
        d = self.hamta(bana)
        return (d or {}).get("race", {}).get("senaste")

    # ---------- Utveckling per bana (version at) ----------
    def spara_pass(self, bana, lage, tid):
        """Passets basta varv (sek) for race eller tt. True om det blev nytt passbasta."""
        d = self.hamta(bana)
        if not d or not tid or tid <= 0:
            return False
        p = d.setdefault(lage, {}).setdefault("pass", [])
        if (bana, lage) not in self._pass_nu or not p:
            self._pass_nu.add((bana, lage))
            p.append([time.strftime("%Y-%m-%d"), round(tid, 3)])
            del p[:-12]
        elif tid < p[-1][1] - 0.0005:
            p[-1][1] = round(tid, 3)
        else:
            return False
        self.spara(bana)
        return True

    def pass_jamfor(self, bana, lage):
        """(det har passets basta eller senaste passets, [tidigare pass, aldst forst])."""
        p = ((self.hamta(bana) or {}).get(lage) or {}).get("pass") or []
        if not p:
            return None, []
        return p[-1][1], [x[1] for x in p[:-1]]

    # ---------- Red mist (version at) ----------
    def red_mist(self, bana, lage):
        """Vanliga antalet rattkorrigeringar per varv har (medianen av de senaste), None."""
        v = ((self.hamta(bana) or {}).get(lage) or {}).get("styr") or []
        if len(v) < 3:
            return None
        v = sorted(v)
        return v[len(v) // 2]

    def spara_red_mist(self, bana, lage, n):
        d = self.hamta(bana)
        if not d or n is None:
            return
        v = d.setdefault(lage, {}).setdefault("styr", [])
        v.append(int(n))
        del v[:-30]
        self.spara(bana)

    # ---------- Time trial ----------
    def tt_sektorer(self, bana, sektorer):
        """Spara basta sektorer nagonsin (sek). sektorer: (s1, s2, s3), None = okant."""
        d = self.hamta(bana)
        if not d or not sektorer or not all(sektorer):
            return False
        gamla = d["tt"].get("basta_sektorer") or [None, None, None]
        nya = [round(min(x for x in (g, n) if x), 3) for g, n in zip(gamla, sektorer)]
        if nya != gamla:
            d["tt"]["basta_sektorer"] = nya
            self.spara(bana)
            return True
        return False

    def tt_basta_sektorer(self, bana):
        d = self.hamta(bana)
        s = (d or {}).get("tt", {}).get("basta_sektorer")
        return tuple(s) if s and all(s) else None

    def tt_pb_setup(self, bana, pb_ms, setup):
        d = self.hamta(bana)
        if not d or not setup:
            return
        d["tt"]["pb_ms"] = pb_ms
        d["tt"]["setup"] = dict(setup)      # version am: hela setupen, inte bara vingar och bias
        # Version an: PB-utvecklingen per bana (datum, ms), de 10 senaste
        h = d["tt"].setdefault("historik", [])
        h.append([time.strftime("%Y-%m-%d"), pb_ms])
        del h[:-10]
        self.spara(bana)

    def tt_historik(self, bana):
        return ((self.hamta(bana) or {}).get("tt") or {}).get("historik", [])

    def svit(self, bana):
        """Version an: antal vinster i rad pa banan (senaste racen)."""
        n = 0
        for pos in reversed(((self.hamta(bana) or {}).get("race") or {}).get("historik", [])):
            if pos != 1:
                break
            n += 1
        return n

    def tt_setup(self, bana):
        d = self.hamta(bana)
        return (d or {}).get("tt", {}).get("setup")
