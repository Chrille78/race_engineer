# Berattelsen efter racet: 3-4 meningar byggda bara av det som hant (spelets varden):
# starten (startplats mot placering efter varv 1), det avgorande ogonblicket (depastopp
# eller varv dar du vann flest platser), en incident (kontakt), och malgangen (placering
# mot startplats, snabbaste varv, straff). Sags pa inrullningsvarvet ca 5 s efter
# malgangsrepliken, och igen nar du fragar ("debrief").

from rapporter import MALGANG_TAPP, varvtid

VERSION = "2026-12-17 av"   # visas vid start, sa att man ser om filen ar bytt

STOPP_SATTA = 2      # varv efter utfarten innan placeringen efter stoppet raknas
MAX_MENINGAR = 4
TAPP_MINST = 3       # version as: platser tappade pa en gang som namns i berattelsen


class Berattelse:
    def __init__(self, plan):
        self.p, self.t, self.h, self.b = plan, plan.t, plan.h, plan.b
        self.senaste_text = None       # overlever ny session (sa "debrief" funkar i menyn)
        self.nollstall()

    def nollstall(self):
        self.kontakter = []            # (varv, namn, sessionstid, grad)
        self.tappen = []               # version as: (varv, platser, sessionstid)
        self.snabbast = False
        self.depa_vinster = []         # version av: (varv, platser, sessionstid) fran andras stopp

    def depa_vinst(self, varv, platser):
        """Version av: platser du fick for att bilar framfor gick i depan. De ar ingen
        hojdpunkt (loggen 2026-12-17 21:06:05: "The big gains came on lap 10, 3 places")."""
        if self.t.ar_race() and varv and platser > 0:
            self.depa_vinster.append((varv, platser, self.t.sessionstid))

    def kontakt(self, namn, grad=1):
        jag = self.t.jag()
        if namn and jag and self.t.ar_race():
            self.kontakter.append((jag.varv, namn, self.t.sessionstid, grad))

    def tapp(self, varv, platser):
        """Version as: stort tapp (fran radioplanen, samma som "Okay, that hurt")."""
        if self.t.ar_race() and varv and platser >= TAPP_MINST:
            self.tappen.append((varv, platser, self.t.sessionstid))

    def flashback(self, sessionstid):
        """Version aq: kontakter som spolats bort finns inte i berattelsen (loggen
        2026-11-28 19:40:59: Leclerc fore en flashback)."""
        self.kontakter = [k for k in self.kontakter if len(k) < 3 or k[2] <= sessionstid]
        self.tappen = [k for k in self.tappen if k[2] <= sessionstid]
        self.depa_vinster = [k for k in self.depa_vinster if k[2] <= sessionstid]

    def snabbaste_varv(self):
        self.snabbast = True

    # ---------- Delarna ----------
    def _start(self, grid):
        v1 = next((v for v in self.h.varv if v["nr"] == 1), None)
        if not v1 or not grid or not v1.get("pos"):
            return None
        d = grid - v1["pos"]
        if d >= 2:
            return self.b.mall("berattelse_start_bra", pos=v1["pos"], grid=grid)
        if d <= -2:
            return self.b.mall("berattelse_start_dalig", pos=v1["pos"], grid=grid)
        if any(k[0] <= 1 for k in self.kontakter):
            # Version ai: inget "clean start" om det blev kontakt pa varv 1 (loggen 18:45:00)
            return self.b.mall("berattelse_start_kontakt", grid=grid)
        return self.b.mall("berattelse_start_lugn", grid=grid)

    def _stopp(self):
        """Basta depastoppet: placering fore inlarvet mot STOPP_SATTA varv efter utvarvet."""
        varv, basta = self.h.varv, None
        for k, v in enumerate(varv):
            if not v["pit"] or (k > 0 and varv[k - 1]["pit"]):
                continue
            fore = varv[k - 1]["pos"] if k > 0 else None
            efter = None
            j = k
            while j < len(varv) and varv[j]["pit"]:
                j += 1
            if j + STOPP_SATTA - 1 < len(varv):
                efter = varv[j + STOPP_SATTA - 1]["pos"]
            if fore and efter and fore - efter >= 1 and (not basta or fore - efter > basta[1]):
                basta = (v["nr"], fore - efter)
        if not basta:
            return None
        nr, vinst = basta
        return self.b.mall("berattelse_stopp", varv=nr,
                           platser="a place" if vinst == 1 else f"{vinst} places")

    def _varv_vinst(self):
        varv, basta = self.h.varv, None
        for k in range(1, len(varv)):
            a, b = varv[k - 1], varv[k]
            if a["pit"] or b["pit"] or not a.get("pos") or not b.get("pos"):
                continue
            vinst = a["pos"] - b["pos"] - sum(n for v, n, _ in self.depa_vinster
                                              if v == b["nr"])
            if vinst >= 2 and (not basta or vinst > basta[1]):
                basta = (b["nr"], vinst)
        if not basta:
            return None
        return self.b.mall("berattelse_varv", varv=basta[0], platser=basta[1])

    def _kontakt(self):
        """Version as: den hardaste kontakten (forsta vid lika), inte den forsta. Loggen
        2026-12-03 18:50:34: en latt beroring pa varv 1 "cost us", fast den harda var varv 2."""
        if not self.kontakter:
            return None
        k = max(self.kontakter, key=lambda x: (x[3] if len(x) > 3 else 1, -x[0]))
        return self.b.mall("berattelse_kontakt", namn=k[1], varv=k[0])

    def _tapp(self):
        """Version as: det storsta tappet pa en gang (loggen 2026-12-03: 16 platser pa sista
        varvet namndes inte). Kontakt pa samma varv namns i samma mening."""
        if not self.tappen:
            return None
        varv, platser, _ = max(self.tappen, key=lambda x: x[1])
        kontakt = [k for k in self.kontakter if k[0] == varv]
        if kontakt:
            return self.b.mall("berattelse_tapp_kontakt", varv=varv, platser=platser,
                               namn=kontakt[-1][1])
        return self.b.mall("berattelse_tapp", varv=varv, platser=platser)

    def _mal(self, pos, grid):
        if not pos:
            return None
        if grid and grid - pos >= 1:
            text = self.b.mall("berattelse_mal_upp", pos=pos,
                               platser="one place" if grid - pos == 1 else f"{grid - pos} places")
        elif grid and pos - grid >= MALGANG_TAPP:
            text = self.b.mall("berattelse_mal_ner", pos=pos, grid=grid)
        elif grid and pos - grid >= 1:
            # Version av: en plats ner ar lugnt, som malgangsrepliken ("good points")
            text = self.b.mall("berattelse_mal_ner_lite", pos=pos, grid=grid)
        else:
            text = self.b.mall("berattelse_mal_samma", pos=pos)
        return text

    def _basta_varv(self):
        rena = [v for v in self.h.varv if self.h.ren(v)]
        if not rena:
            return None
        v = min(rena, key=lambda x: x["tid"])
        return self.b.mall("genomgang_basta", tid=varvtid(v["tid"]), varv=v["nr"])

    # ---------- Hela berattelsen ----------
    def text(self):
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or len(self.h.varv) < 2:
            return None
        grid = jag.grid or None
        delar = [self._start(grid)]
        stopp = self._stopp()
        delar.append(stopp or self._varv_vinst())
        tapp = self._tapp()
        delar.append(tapp or self._kontakt())    # version as: tappet forst, det kostade mest
        delar = [d for d in delar if d][:MAX_MENINGAR - 1]
        if len(delar) < 2:
            delar.append(self._basta_varv())
        v1 = next((v for v in self.h.varv if v["nr"] == 1), None)
        if grid and v1 and v1.get("pos") == jag.pos and jag.pos - grid >= 2:
            # Version aq: starten sa redan "P3 down to P22", malet ar samma (loggen
            # 2026-11-28 19:21:25: samma placeringar tva ganger)
            mal = [self.b.mall("berattelse_mal_ingen_vag")]
        else:
            mal = [self._mal(jag.pos, grid)]
        if jag.stopp and not stopp:
            antal = "one stop" if jag.stopp == 1 else f"{jag.stopp} stops"
            mal.append(self.b.mall("genomgang_stopp", stopp=antal))
        if self.snabbast:
            # Version ao: efter ett daligt race fore avslutningen och som trost (loggen
            # 20:50:12: "We'll find more next time. And the fastest lap on top." efter P14)
            dalig = jag.pos > 10 or (grid and jag.pos >= grid + 3)
            if dalig:
                delar.append(self.b.mall("berattelse_snabbast_trost"))
            else:
                mal.append(self.b.mall("berattelse_snabbast"))
        if jag.straff_sek:
            mal.append(self.b.mall("genomgang_straff", sek=jag.straff_sek))
        text = " ".join(d for d in delar + mal if d)
        if text:
            self.senaste_text = text
        return text or None
