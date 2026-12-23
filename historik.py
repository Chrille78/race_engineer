# Historik - kommer ihag varv for varv under sessionen (bara i RAM).
# Allt har ar BERAKNAT av programmet utifran spelets varden.

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt


UTLIGGARE = 2.5     # sek over basta: varvet raknas inte i snittet (snurr, trafik ...)


def _snitt(x):
    return sum(x) / len(x)


class Historik:
    def __init__(self):
        self.varv = []

    def nollstall(self):
        self.varv = []

    def lagg_till(self, v):
        if v["tid"] <= 0:
            return
        self.varv = [x for x in self.varv if x["nr"] < v["nr"]]
        self.varv.append(v)

    def spelets_giltighet(self, dina):
        """Spelets Session History ar facit for om ett varv var giltigt. Programmets egen
        bedomning (m_currentLapInvalid under varvet) ratas, och skillnader loggas.
        dina: varvnummer -> (ms, giltigt). Bara varv dar tiden stammer andras."""
        for v in self.varv:
            spel = dina.get(v["nr"])
            if not spel or abs(spel[0] / 1000 - v["tid"]) > 0.01:
                continue
            ogiltig = not spel[1]
            if ogiltig != bool(v["ogiltig"]):
                print(f"  [varv] varv {v['nr']} ({v['tid']:.3f}): spelet sager "
                      f"{'ogiltigt' if ogiltig else 'giltigt'}, programmet hade "
                      f"{'ogiltigt' if v['ogiltig'] else 'giltigt'}")
                v["ogiltig"] = ogiltig

    def tillbaka(self, aktuellt_varv):
        """Flashback: glom varv som inte langre har hant."""
        self.varv = [x for x in self.varv if x["nr"] < aktuellt_varv]

    def tillbaka_tid(self, sessionstid):
        """Flashback (FLBK-handelsen): glom varv som avslutades efter den tidpunkten."""
        self.varv = [x for x in self.varv
                     if x.get("sessionstid") is None or x["sessionstid"] <= sessionstid]

    @staticmethod
    def ren(v):
        return not (v["ogiltig"] or v["pit"] or v["sc"]) and v["nr"] > 1

    def stintar(self):
        """Delar upp varven i stintar (ny stint efter varje depavarv)."""
        stintar, nu, forra_pit = [], [], False
        for v in self.varv:
            if v["pit"] and not forra_pit and nu:
                stintar.append(nu)
                nu = []
            nu.append(v)
            forra_pit = v["pit"]
        if nu:
            stintar.append(nu)
        return stintar

    def stint(self):
        s = self.stintar()
        return s[-1] if s else []

    def basta(self):
        rena = [v["tid"] for v in self.varv if self.ren(v)]
        return min(rena) if rena else None

    def tempo(self):
        """Senaste varvtid och jamforelse mot snittet av de tre rena varven innan."""
        if not self.varv:
            return None
        sista = self.varv[-1]
        basta = self.basta()
        ut = {"tid": sista["tid"], "diff": None, "stint_diff": None, "basta": basta,
              "ren": self.ren(sista), "ogiltig": bool(sista["ogiltig"]),
              "incident": bool(sista.get("incident"))}
        # Jamforbara varv: rena, utan incident och inte mer an UTLIGGARE s over basta
        # (ett snurr ska inte gora snittet sa langsamt att nasta varv ser fantastiskt ut)
        rena = [v["tid"] for v in self.stint() if self.ren(v) and not v.get("incident")
                and (basta is None or v["tid"] <= basta + UTLIGGARE)]
        if ut["incident"] or (basta is not None and sista["tid"] > basta + UTLIGGARE):
            return ut                       # inget snitt for ett varv med ett snurr
        if ut["ren"] and len(rena) >= 4:
            ut["diff"] = rena[-1] - _snitt(rena[-4:-1])
        s = self.stintar()
        if len(s) >= 2:
            a = [v["tid"] for v in s[-2] if self.ren(v)]
            b = [v["tid"] for v in s[-1] if self.ren(v)]
            if len(a) >= 3 and len(b) >= 3:
                ut["stint_diff"] = _snitt(b) - _snitt(a)
        return ut

    def slitage_takt(self):
        """Procent slitage per varv i nuvarande stint (minst tva varv data)."""
        s = [v for v in self.stint() if v["slitage"] is not None and not v["pit"]]
        if len(s) < 2:
            return None
        takt = (s[-1]["slitage"] - s[0]["slitage"]) / (s[-1]["nr"] - s[0]["nr"])
        return takt if takt > 0 else None

    def gap_trend(self, sida, idx):
        """Sekunder per varv som avstandet andras mot samma bil. + = avstandet okar."""
        punkter, stopp = [], None
        for v in reversed(self.varv[-4:]):
            g = v[sida]
            if not g or g[0] != idx or v["pit"] or v["sc"]:
                break
            # Version aw: hans eget depastopp ar ingen trend (loggen 2026-12-22 20:33:44:
            # "growing, 5.8 seconds a lap")
            hans = v.get(f"{sida}_stopp")
            if hans is not None:
                if hans[1] or (stopp is not None and hans[0] != stopp):
                    break
                stopp = hans[0]
            punkter.append((v["nr"], g[1]))
        if len(punkter) < 3:
            return None
        punkter.reverse()
        return (punkter[-1][1] - punkter[0][1]) / (punkter[-1][0] - punkter[0][0])
