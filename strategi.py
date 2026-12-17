# Strategimotor (fas 2 steg 6), forsta versionen: hur manga stopp till och ungefar nar.
# Allt har ar BERAKNAT och sags som uppskattning ("by our numbers"):
#   * slitagetakten i den har stinten (minst tva varv, historik.slitage_takt)
#   * dacken raknas som slut vid LIVSLANG % (samma grans som "klarar vi malet")
#   * nasta set antas slitas lika fort som det nuvarande
# Spelets eget depafonster (m_pitStopWindowIdealLap/LatestLap) sags som fakta bredvid.
# Regnar det, eller passar dacken inte vadret, sager motorn inget: da styr vadret.
#
# Version ah: spelets depafonster AR din strategi (du valjer den i menyn fore racet).
# Finns ett fonster planerar han alltid stoppet: aldrig "we can make it on these", aldrig
# avrada i fonstret. I fonstret bedomer han varje varv "in nu" eller "ett varv till":
#   * undercut: en bil nara dig har just stannat -> in och tacka
#   * trafik: du skulle komma ut precis bakom en bil (depaforlusten mot avstanden bakom)
#   * tempo: du ar fortfarande snabb pa de gamla dacken
#   * sista varvet i fonstret: in, det ar planen
# Allt ar uppskattningar och kan bli fel ibland, som for en riktig ingenjor.
# Utan fonster (sprint, korta race) galler slitaget som forut.

import math

from dack import LIVSLANG

VERSION = "2026-12-17 av"   # visas vid start, sa att man ser om filen ar bytt

ORD = {1: "one", 2: "two", 3: "three", 4: "four"}
SISTA_VARV = 3      # varv kvar: dar ar planen ointressant i rutinradion


UNDERCUT_PLATSER = 2     # en bil sa har nara i placering som just stannat: tacka
TRAFIK = (-1.5, 0.8)     # s runt depaforlusten: du kommer ut precis bakom den bilen
TEMPO_KVAR = 0.25        # s: senaste varvet sa nara stintens basta = dacken haller fortfarande


class Strategi:
    def __init__(self, tele, hist, bank, rapp):
        self.t, self.h, self.b, self.r = tele, hist, bank, rapp
        self.taktik = None                 # depaforlusten (satts av radioplanen)
        self.nollstall()

    def nollstall(self):
        self._stopp = {}                   # bil -> antal stopp (spelets m_numPitStops)
        self.senast_stopp = {}             # bil -> ditt varv nar han stannade

    def tick(self):
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag:
            return
        for i, b in enumerate(t.bilar):
            if i == t.spelare or not b or not b.pos:
                continue
            if i in self._stopp and b.stopp > self._stopp[i]:
                self.senast_stopp[i] = jag.varv
            self._stopp[i] = b.stopp

    # ---------- Depafonstret = din plan ----------
    def fonster(self):
        """(ideal, senast) om spelet har ett depafonster som inte passerats, annars None."""
        t, jag = self.t, self.t.jag()
        if (not t.ar_race() or not jag or not t.pit_ideal or t.pit_senast < t.pit_ideal
                or jag.varv > t.pit_senast or not t.farsk(1)):
            return None
        return t.pit_ideal, t.pit_senast

    def i_fonstret(self):
        f, jag = self.fonster(), self.t.jag()
        return bool(f and jag and f[0] <= jag.varv <= f[1])

    def _forlust(self):
        return self.taktik.depaforlust() if self.taktik else None

    def _bakom(self):
        """[(bil, avstand s)] for bilar bakom dig pa samma varv (spelets m_deltaToRaceLeader)."""
        t, jag = self.t, self.t.jag()
        ut = []
        for i, b in enumerate(t.bilar):
            if (i == t.spelare or not b or not b.pos or b.pos <= jag.pos or b.resultat != 2
                    or b.varv != jag.varv or b.pit):
                continue
            gap = (b.delta_ledare_ms - (0 if jag.pos == 1 else jag.delta_ledare_ms)) / 1000
            if gap > 0:
                ut.append((i, gap))
        return sorted(ut, key=lambda x: x[1])

    def ateranslut(self):
        """Beraknat: placeringen efter ett stopp nu (depaforlusten mot avstanden bakom)."""
        forlust, jag = self._forlust(), self.t.jag()
        if not forlust or not jag or not jag.pos:
            return None
        return jag.pos + sum(1 for _, g in self._bakom() if g < forlust)

    def beslut(self):
        """I fonstret: ('in'|'ute', mallkod, varden) eller None."""
        f, t, jag = self.fonster(), self.t, self.t.jag()
        if not f or not jag or not self.i_fonstret():
            return None
        ideal, senast = f
        for i, varv in self.senast_stopp.items():
            b = t.bilar[i]
            if jag.varv - varv <= 1 and b.pos and abs(b.pos - jag.pos) <= UNDERCUT_PLATSER:
                return "in", "strategi_box_tacka", {"namn": self.r.namn(i, "bak")}
        if jag.varv >= senast:
            return "in", "strategi_box_planen", {}
        forlust = self._forlust()
        if forlust:
            for i, gap in self._bakom():
                if forlust + TRAFIK[0] <= gap <= forlust + TRAFIK[1]:
                    return "ute", "strategi_ett_varv_till", {"namn": self.r.namn(i, "bak")}
        stint = [v["tid"] for v in self.h.stint() if not v["pit"] and not v["ogiltig"]]
        if len(stint) >= 3 and stint[-1] - min(stint) <= TEMPO_KVAR:
            return "ute", "strategi_ett_varv_till_tempo", {}
        return "in", "strategi_box_planen", {}

    def box_svar(self):
        """Svar pa 'should I box' nar spelet har ett fonster. Version av: ja_planen = True
        nar svaret ar "box this lap", sa att samtalet bestammer stoppet."""
        self.ja_planen = False
        f, jag = self.fonster(), self.t.jag()
        if not f or not jag:
            return None
        if jag.varv < f[0]:
            return self.b.mall("svar_box_fonster_snart", varv=f[0])
        b = self.beslut()
        if not b:
            return None
        if b[0] == "in":
            self.ja_planen = True
            return self.b.mall("svar_box_ja_planen")
        return self.b.mall(b[1], **b[2])

    def for_tidigt(self, slitage=0):
        """Du vill boxa langt fore fonstret med dack som haller: en invandning (din call)."""
        f, jag = self.fonster(), self.t.jag()
        if f and jag and f[0] - jag.varv > 2 and slitage < 50:
            return self.b.mall("svar_box_fore_fonstret", varv=f[0])
        return None

    def berakna(self):
        """Beraknat: {"stopp": antal stopp till, "varv": varvet dacken nar LIVSLANG %,
        "slut": slitage vid malgang om inga stopp}. None om underlaget saknas."""
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or not jag.varv or jag.resultat != 2:
            return None
        s, takt, kvar = self.r._slitage(), self.h.slitage_takt(), t.varv_kvar()
        if not s or not takt or takt < 0.05 or kvar is None or kvar < 1:
            return None
        if self.r.vader_dack_lage() or (t.vader or 0) >= 3:
            return None                     # regn: vadret bestammer, inte slitaget
        andel = jag.distans / t.banlangd if t.banlangd and jag.distans > 0 else 0.0
        kvar = max(kvar - andel, 0.0)       # varv kvar till flaggan, fran dar vi ar nu
        w = max(s)
        pa_dessa = max(0.0, (LIVSLANG - w) / takt)
        if pa_dessa >= kvar:
            return {"stopp": 0, "varv": None, "slut": round(w + takt * kvar)}
        livslangd = LIVSLANG / takt         # antagande: nasta set slits lika fort
        stopp = math.ceil((kvar - pa_dessa) / livslangd)
        return {"stopp": stopp, "varv": jag.varv + int(andel + pa_dessa), "slut": None}

    def text(self, plan=None):
        f = self.fonster()
        if f:
            return self.b.mall("strategi_fonster", ideal=f[0], senast=f[1])   # din plan
        plan = plan or self.berakna()
        if not plan:
            return None
        if plan["stopp"] == 0:
            return self.b.mall("strategi_inga_stopp", slut=plan["slut"])
        if plan["stopp"] == 1:
            return self.b.mall("strategi_ett_stopp", varv=plan["varv"])
        return self.b.mall("strategi_flera_stopp", stopp=ORD.get(plan["stopp"], plan["stopp"]),
                           varv=plan["varv"])

    def kandidat(self, box_bestamd):
        """For rutinradion: (poang, nyckel, text) eller None. Ny plan = hog poang."""
        kvar = self.t.varv_kvar()
        if box_bestamd or (kvar is not None and kvar <= SISTA_VARV):
            return None
        plan = self.berakna()
        if not plan or len([v for v in self.h.stint() if not v["pit"]]) < 3:
            return None
        text = self.text(plan)
        f = self.fonster()
        nyckel = ("fonster",) + f if f else (plan["stopp"], plan["varv"])
        return (50, nyckel, text) if text else None
