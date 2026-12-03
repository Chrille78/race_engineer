# Dackanalys (fas 2 steg 3): temperaturer, blasor, dackskador, hur lange dacken racker
# och balansrad nar du sager vad bilen gor. Bara spelets varden. Grans- och fonstervarden
# ar programmets bedomning och sags aldrig som spelets.

import math
import re
import time

from rapporter import tiondelar

from telemetri import HJUL_EN, TORRA

VERSION = "2026-12-03 as"   # visas vid start, sa att man ser om filen ar bytt

LIVSLANG = 75        # % slitage da dacken raknas som slut (samma som "klara till malet")
VARM = 110           # C stomme (m_tyresInnerTemperature): over = for varmt (slicks)
KALL = 80            # C stomme: under = for kallt (slicks)
TEMP_HALL = 20       # sek utanfor fonstret innan han sager det
SC_HALL = 10         # sek kalla dack under SC/VSC innan han sager det
TAU = 6.0            # sek utjamning av temperaturerna (de svanger mycket i varje kurva)
BLASOR_STEG = (10, 30, 50)   # % blasor: sags nar ett nytt steg nas
PUNKTERING = 95     # version aq: % dackskada som ar en punktering
SKADA_OKNING = 25    # % dackskada som okat sa mycket sedan sist = sags direkt
SLITNA = 40          # % slitage: namns som en del av forklaringen i balansradet
BROMS_VARM = 1000    # C: bromsar over detta en stund = for varma (programmets bedomning)
BROMS_HALL = 10      # sek over BROMS_VARM innan han sager det

AXEL = {"fram": (2, 3), "bak": (0, 1)}       # spelets ordning: BV, BH, FV, FH
AXEL_EN = {"fram": "fronts", "bak": "rears"}

# Vad du beskriver. Ordningen spelar roll: forsta traffen vinner.
BALANS = [
    # Version aq: "front tires are locking" (loggen 2026-11-28 19:19:24)
    ("lock_fram", r"lock\w*( up)?( the)? fronts?|front lock|\bfronts?\b( \w+){0,3} lock"),
    ("lock_bak", r"lock\w*( up)?( the)? rears?|rear lock|\brears?\b( \w+){0,3} lock"),
    ("lock", r"lock(ing)? ?ups?|locking"),
    ("spinn", r"wheel ?spin|traction"),
    ("under", r"understeer|won'?t turn|no front( end)? grip|front (end )?(is )?(washing|pushing)"),
    ("over", r"oversteer|rear('?s| is)? (loose|snapping|stepping out|sliding|nervous)"
             r"|loose rear|no rear grip|\bsnap|rear end|(lost|losing) the (rear|back)"
             r"|(lost|losing) grip (in|at) the (rear|back)"
             # version aj: 'a spin wing out of the corner' (loggen 20:59:20)
             r"|spin(ning|s)?\b( \w+)? out of (the )?corners?|spin(ning)? (on|at) (the )?"
             r"(exit|throttle|power)"),
]
BALANS = [(namn, re.compile(m)) for namn, m in BALANS]
# Var i kurvan
FAS = [
    ("in", r"\b(entry|braking|brakes|turn[ -]?in|into the corner|going in)\b"),
    ("mitt", r"\b(mid|apex|middle)\b"),
    ("ut", r"\b(exit|throttle|out of|on power|power|traction|coming out)\b"),
]
FAS = [(namn, re.compile(m)) for namn, m in FAS]
BEHOVER_FAS = {"under", "over"}


# Garaget (traning och time trial): setupandringar for nasta run. (falt, riktning)
GARAGE = {1, 2, 3, 4, 18}     # session types dar du kan andra hela setupen
STEG = {"framvinge": (2, 0, 50), "bakvinge": (2, 0, 50), "fram_arb": (2, 1, 21),
        "bak_arb": (2, 1, 21), "bak_fjader": (2, 1, 41), "diff_pa": (5, 10, 100),
        "diff_av": (5, 10, 100), "bias": (1, 50, 70), "bromstryck": (5, 80, 100),
        # Version an: resten av setupen (granserna ar ungefarliga, spelet stoppar sjalv)
        "fram_fjader": (2, 1, 41), "fram_camber": (0.1, -3.5, -2.5),
        "bak_camber": (0.1, -2.0, -1.0), "fram_toe": (0.02, 0.0, 0.5),
        "bak_toe": (0.02, 0.0, 0.5), "fram_hojd": (1, 0, 100), "bak_hojd": (1, 0, 100),
        "motorbroms": (10, 0, 100), "tryck_fram": (0.4, 22.5, 29.5),
        "tryck_bak": (0.4, 20.5, 26.5)}
# Version an: 3-4 andringar per problem, minsta ingreppet forst (din setupguide). En i taget.
ANDRING = {("under", "in"): [("bias", -1), ("diff_av", -1), ("framvinge", 1), ("fram_toe", 1)],
           ("under", "mitt"): [("fram_arb", -1), ("framvinge", 1), ("fram_fjader", -1),
                               ("fram_camber", -1)],
           ("under", "ut"): [("diff_pa", -1), ("framvinge", 1), ("fram_fjader", -1)],
           ("over", "in"): [("bias", 1), ("diff_av", 1), ("motorbroms", -1), ("bak_toe", 1)],
           ("over", "mitt"): [("bak_arb", -1), ("bakvinge", 1), ("bak_hojd", -1)],
           ("over", "ut"): [("bak_fjader", -1), ("diff_pa", -1), ("bakvinge", 1),
                            ("bak_arb", -1)],
           ("lock_fram", None): [("bromstryck", -1), ("bias", -1)],
           ("lock_bak", None): [("bromstryck", -1), ("bias", 1)],
           ("lock", None): [("bromstryck", -1)],
           ("spinn", None): [("diff_pa", -1), ("bak_fjader", -1)],   # mer oppen diff (guiden)
           ("varm_fram", None): [("tryck_fram", 1), ("fram_toe", -1)],
           ("varm_bak", None): [("tryck_bak", 1), ("bak_toe", -1)],
           ("kall_fram", None): [("tryck_fram", -1)],
           ("kall_bak", None): [("tryck_bak", -1)],
           # Version ai: "I don't know" pa "entry or exit?": en allman andring
           ("under", "okand"): [("framvinge", 1)],
           ("over", "okand"): [("bakvinge", 1)]}
PROBLEM_EN = {("under", "in"): "understeer on entry", ("under", "mitt"): "mid-corner understeer",
              ("under", "ut"): "understeer on exit", ("over", "in"): "oversteer on entry",
              ("over", "mitt"): "mid-corner oversteer", ("over", "ut"): "oversteer on exit",
              ("lock_fram", None): "front lock-ups", ("lock_bak", None): "rear lock-ups",
              ("lock", None): "lock-ups", ("spinn", None): "wheelspin",
              ("under", "okand"): "understeer", ("over", "okand"): "oversteer",
              ("varm_fram", None): "hot front tyres", ("varm_bak", None): "hot rear tyres",
              ("kall_fram", None): "cold front tyres", ("kall_bak", None): "cold rear tyres"}
# Version an: skillnader mot din PB-setup i ord (stora/sma varden)
FALT_ORD = {"framvinge": ("more front wing", "less front wing"),
            "bakvinge": ("more rear wing", "less rear wing"),
            "diff_pa": ("a more locked on-throttle diff", "a more open on-throttle diff"),
            "diff_av": ("a more locked off-throttle diff", "a more open off-throttle diff"),
            "fram_fjader": ("a stiffer front", "a softer front"),
            "bak_fjader": ("a stiffer rear", "a softer rear"),
            "fram_arb": ("a stiffer front anti-roll bar", "a softer front anti-roll bar"),
            "bak_arb": ("a stiffer rear anti-roll bar", "a softer rear anti-roll bar"),
            "bias": ("more front brake bias", "more rear brake bias"),
            "bromstryck": ("more brake pressure", "less brake pressure"),
            "fram_hojd": ("a higher front", "a lower front"),
            "bak_hojd": ("a higher rear", "a lower rear"),
            "motorbroms": ("more engine braking", "less engine braking")}

# Skador: vad de brukar gora med bilen (allman F1-kunskap, inte spelets siffror)
DEL_NYCKEL = {"front left wing": "framvinge", "front right wing": "framvinge",
              "rear wing": "bakvinge", "floor": "golv", "diffuser": "diffusor",
              "sidepod": "sidokapa", "gearbox": "vaxellada", "engine": "motor"}
AERO = ("front left wing", "front right wing", "rear wing", "floor", "diffuser", "sidepod")
AXEL_DELAR = {"fram": ("front left wing", "front right wing"),
              "bak": ("rear wing", "floor", "diffuser")}       # version ar
UTVARDERA_SEK = 0.15  # version an: sa mycket langsammare/snabbare = andringen raknas
SKADA_EFFEKT = 10    # % skada innan han sager vad den gor
SKADA_STOR = 50      # % skada: kraftigare effekt (finns mallen *_stor anvands den)
SKADA_ORSAK = 20     # % aero-skada som raknas som forklaring till "no grip"


def skada_effekt(bank, del_, procent):
    """'You'll probably feel some understeer.' for en skadad del (minst SKADA_EFFEKT %)."""
    nyckel = DEL_NYCKEL.get(del_)
    if not nyckel or procent < SKADA_EFFEKT:
        return None
    if procent >= SKADA_STOR and bank.mallar.get(f"skada_effekt_{nyckel}_stor"):
        return bank.mall(f"skada_effekt_{nyckel}_stor")
    return bank.mall("skada_effekt_" + nyckel)


def balans_typ(text):
    for namn, m in BALANS:
        if m.search(text):
            return namn
    return None


def fas_typ(text):
    for namn, m in FAS:
        if m.search(text):
            return namn
    return None


class Dack:
    def __init__(self, tele, bank, rapp):
        self.t, self.b, self.r = tele, bank, rapp
        self.nollstall()

    def nollstall(self):
        self.inner = None          # utjamnad stomtemperatur per hjul
        self.broms = None          # utjamnad bromstemperatur per hjul
        self._senast = None
        self.utanfor = {}          # ("varm", hjul) / ("kall", axel) -> sedan
        self.sc_kall_sedan = None
        self.blasor_steg = [0, 0, 0, 0]
        self.skada_forra = None
        self.senaste_andringar = []   # andringsraderna i senaste setupradet ("one at a time")
        self.senaste_rad_info = None  # version as: (tid, med siffror, utan siffror)
        self._steg = {}               # (typ, fas) -> (index, falt, ny): en andring i taget
        self.garage_rad = None        # (tid, text med siffror): sags nar du kor in i garaget
        self.broms_varm_sedan = None

    # ---------- Matning (varje tick) ----------
    def matning(self, nu):
        t = self.t
        if t.innertemp is None or t.bromstemp is None or not t.farsk(6, nu):
            return
        if self._senast is None or self.inner is None or nu - self._senast > 5:
            self.inner, self.broms = list(t.innertemp), list(t.bromstemp)
            self._senast = nu
            return
        a = 1 - math.exp(-max(nu - self._senast, 0) / TAU)
        self._senast = nu
        self.inner = [x + a * (y - x) for x, y in zip(self.inner, t.innertemp)]
        self.broms = [x + a * (y - x) for x, y in zip(self.broms, t.bromstemp)]

    def axel_temp(self, axel, varden=None):
        v = varden or self.inner
        if not v:
            return None
        i, j = AXEL[axel]
        return (v[i] + v[j]) / 2

    def _slicks(self):
        return self.t.dacktyp in TORRA and self.r._status_ok()

    # ---------- Larm (radioplan fragar, sager och haller pausen) ----------
    def temp_larm(self, nu, kan_bedomas):
        """('dack_varm', {...}) / ('dack_kall', {...}) nar ett lage hallit TEMP_HALL s.
        kan_bedomas: racet pagar normalt (inte SC, inte utvarv, inte depan)."""
        if not kan_bedomas or not self.inner or not self._slicks():
            self.utanfor = {}
            return None
        nu_utanfor = set()
        varst = max(range(4), key=lambda i: self.inner[i])
        if self.inner[varst] > VARM:
            nu_utanfor.add(("varm", varst))
        for axel in AXEL:
            if self.axel_temp(axel) < KALL:
                nu_utanfor.add(("kall", axel))
        self.utanfor = {k: self.utanfor.get(k, nu) for k in nu_utanfor}
        for (typ, vad), sedan in sorted(self.utanfor.items(), key=lambda x: x[1]):
            if nu - sedan < TEMP_HALL:
                continue
            if typ == "varm":
                return "dack_varm", {"hjul": HJUL_EN[vad], "temp": round(self.inner[vad]),
                                     "nyckel": ("varm", vad)}
            return "dack_kall", {"axel": AXEL_EN[vad], "temp": round(self.axel_temp(vad)),
                                 "nyckel": ("kall", vad)}
        return None

    def temp_nu(self):
        """Som temp_larm men utan vantetid: for 'slow everywhere' (spelets temperaturer)."""
        if not self.inner or not self._slicks():
            return None
        varst = max(range(4), key=lambda i: self.inner[i])
        if self.inner[varst] > VARM:
            return "dack_varm", {"hjul": HJUL_EN[varst], "temp": round(self.inner[varst])}
        kall = min(AXEL, key=lambda a: self.axel_temp(a))
        if self.axel_temp(kall) < KALL:
            return "dack_kall", {"axel": AXEL_EN[kall], "temp": round(self.axel_temp(kall))}
        return None

    def sc_larm(self, nu, under_sc):
        """Kalla dack under safety car: en gang per SC-period (radioplan haller reda)."""
        if not under_sc or not self.inner or not self._slicks():
            self.sc_kall_sedan = None
            return None
        kallast = min(AXEL, key=lambda a: self.axel_temp(a))
        if self.axel_temp(kallast) >= KALL:
            self.sc_kall_sedan = None
            return None
        if self.sc_kall_sedan is None:
            self.sc_kall_sedan = nu
        if nu - self.sc_kall_sedan < SC_HALL:
            return None
        return "dack_sc_kall", {"axel": AXEL_EN[kallast], "temp": round(self.axel_temp(kallast))}

    def blasor_larm(self):
        """Nytt steg av blasor pa nagot hjul: ('dack_blasor', {...}) en gang per steg."""
        b = self.t.blasor
        if not b or not self.r._skador():
            return None
        for i in range(4):
            if b[i] < BLASOR_STEG[0]:
                self.blasor_steg[i] = 0          # nya dack
        for i in sorted(range(4), key=lambda i: -b[i]):
            steg = max([s for s in BLASOR_STEG if b[i] >= s], default=0)
            if steg > self.blasor_steg[i]:
                self.blasor_steg[i] = steg
                return "dack_blasor", {"hjul": HJUL_EN[i], "procent": b[i]}
        return None

    def skada_larm(self):
        """Dackskada som okat kraftigt sedan sist: ('dack_skada', {...})."""
        s = self.t.dackskada
        if not s or not self.r._skador():
            return None
        forra, self.skada_forra = self.skada_forra, list(s)
        if forra is None:
            return None
        varst = max(range(4), key=lambda i: s[i] - forra[i])
        if s[varst] - forra[varst] >= SKADA_OKNING:
            if s[varst] >= PUNKTERING:
                # Version aq: 100 % ar en punktering, inte "take it easy" (loggen 19:30:22)
                return "dack_punktering", {"hjul": HJUL_EN[varst]}
            return "dack_skada", {"hjul": HJUL_EN[varst], "procent": s[varst]}
        return None

    # ---------- Svar ----------
    def temperaturer(self):
        """Svar pa 'tyre temperatures': stomme per axel och bromsar (utjamnat)."""
        if not self.inner or not self.t.farsk(6):
            return None
        fram, bak = round(self.axel_temp("fram")), round(self.axel_temp("bak"))
        delar = [self.b.mall("svar_dacktemp", fram=fram, bak=bak)]
        if self._slicks():
            for axel, temp in (("fram", fram), ("bak", bak)):
                if temp > VARM:
                    delar.append(self.b.mall("svar_dacktemp_varm", axel=AXEL_EN[axel]))
                elif temp < KALL:
                    delar.append(self.b.mall("svar_dacktemp_kall", axel=AXEL_EN[axel]))
        if self.broms:
            delar.append(self.b.mall("svar_bromstemp",
                                     fram=round(self.axel_temp("fram", self.broms)),
                                     bak=round(self.axel_temp("bak", self.broms))))
        return " ".join(d for d in delar if d)

    def bias(self):
        if self.t.bromsbalans is None or not self.r._status_ok():
            return None
        return self.b.mall("svar_bias", bias=self.t.bromsbalans)

    def i_garaget(self):
        """Traning och time trial: hela setupen kan andras mellan runs."""
        return self.t.sessionstyp in GARAGE

    def kor_nu(self):
        """Kor du just nu (inte garaget, inte paus)? Da sags inga exakta varden.
        Satts av Radioplan (radion ar oppen = du kor aktivt)."""
        f = getattr(self, "kor_fn", None)
        return bool(f and f())

    def _setup_rad(self, typ, fas):
        """Setupandringar for nasta run, med dina nuvarande varden om spelet skickat dem.
        Version aj: EN andring i taget (loggen 19:47:21: tva andringar och \"change one
        thing at a time\" i samma mening). Sager du samma sak igen och har gjort andringen
        kommer nasta. Medan du kor bara riktningen, siffrorna nar du kor in i garaget."""
        b = self.b
        if typ in BEHOVER_FAS:
            fas = fas or "mitt"
        else:
            fas = None
        setup = self.t.setup if self.t.farsk(5) else None
        steglista = []                          # (falt, riktning, nu, ny)
        for falt, riktning in ANDRING[(typ, fas)]:
            if setup and falt in setup:
                steg, lag, hog = STEG[falt]
                nu = setup[falt]
                ny = max(lag, min(hog, nu + riktning * steg))
                if isinstance(steg, float):
                    ny = round(ny, 2)
                if ny == nu:
                    continue                    # redan vid gransen
                steglista.append((falt, riktning, nu, ny))
            else:
                steglista.append((falt, riktning, None, None))
        intro = b.mall("setup_intro", problem=PROBLEM_EN[(typ, fas)])
        if not steglista:
            self.senaste_andringar = []
            return [intro]
        minne = self._steg.setdefault((typ, fas), {"gjorda": set(), "senast": None})
        nasta = False
        val = None
        if minne["senast"]:
            falt0, ny0 = minne["senast"]
            if setup and ny0 is not None and setup.get(falt0) == ny0:
                minne["gjorda"].add(falt0)      # du gjorde andringen: nasta steg
                nasta = True
            else:
                val = next((x for x in steglista if x[0] == falt0), None)   # samma igen
        if val is None:
            # Version an: andringar som inte hjalpte pa den har banan hoppas over
            dalig = self._daliga(typ, fas)
            kvar = [x for x in steglista if x[0] not in minne["gjorda"]
                    and f"{x[0]}{x[1]:+d}" not in dalig] or \
                   [x for x in steglista if x[0] not in minne["gjorda"]]
            if not kvar:                        # alla steg provade: borja om
                minne["gjorda"].clear()
                kvar = steglista
            val = kvar[0]
        falt, riktning, nu, ny = val
        minne["senast"] = (falt, ny)
        self.provas = (typ, fas, falt, riktning, nu, ny)   # version an: utvarderas i garaget
        kod = f"setup_{falt}_{'upp' if riktning > 0 else 'ner'}"
        siffror = b.mall(kod, nu=nu, ny=ny) if nu is not None else None
        utan = b.mall(kod + "_utan")
        if self.kor_nu() and siffror:
            # Version ak: i garaget bara siffrorna, inte hela meningen igen (loggen
            # 11:09:15 och 11:09:49: "Understood, oversteer on exit. Try this ..." tva ganger)
            self.garage_rad = (time.time(), f"{b.mall('setup_garage_inledning')} {siffror}",
                               falt, ny)
            rad = utan
            delar = [intro, rad, b.mall("setup_siffror_garaget")]
        else:
            self.garage_rad = None
            rad = siffror or utan
            delar = [intro, rad]
        if nasta:
            delar.insert(1, b.mall("setup_nasta_steg"))
        self.senaste_andringar = [siffror or utan]
        self.senaste_rad_info = (time.time(), siffror, utan)    # version as
        return delar

    # ---------- Version an: vad som provats per bana ----------
    def _daliga(self, typ, fas):
        m = getattr(self, "minne", None)
        d = m.hamta(self.t.bana) if m else None
        return set((d or {}).get("setup_daliga", {}).get(f"{typ}|{fas}", []))

    def utvardera(self, basta_nu, basta_forra):
        """Efter en run i garaget: blev senaste andringen (som du gjorde) battre? Hjalpte
        den inte (minst UTVARDERA_SEK langsammare) sags det, med vardet att ga tillbaka till,
        och den hoppas over nasta gang pa den har banan."""
        p, setup = getattr(self, "provas", None), self.t.setup or {}
        if not p or basta_nu is None or basta_forra is None:
            return None
        typ, fas, falt, riktning, nu, ny = p
        if ny is None or setup.get(falt) != ny:
            return None                         # andringen ar inte gjord
        self.provas = None
        diff = basta_nu - basta_forra
        print(f"  [setup] {falt} {nu} -> {ny}: {diff:+.3f} s mot forra runnen")
        if diff >= UTVARDERA_SEK:
            m = getattr(self, "minne", None)
            d = m.hamta(self.t.bana) if m else None
            if d is not None:
                lista = d.setdefault("setup_daliga", {}).setdefault(f"{typ}|{fas}", [])
                if f"{falt}{riktning:+d}" not in lista:
                    lista.append(f"{falt}{riktning:+d}")
                m.spara(self.t.bana)
            return self.b.mall("setup_hjalpte_inte", tid=tiondelar(diff), nu=nu)
        if diff <= -UTVARDERA_SEK:
            return self.b.mall("setup_hjalpte", tid=tiondelar(-diff))
        return None

    def pb_skillnad(self, pb_setup):
        """Version an: de tva storsta skillnaderna mot din PB-setup, i ord."""
        setup = self.t.setup or {}
        skillnad = []
        for i, (falt, (upp, ner)) in enumerate(FALT_ORD.items()):
            if falt in setup and falt in pb_setup and falt in STEG:
                d = (pb_setup[falt] - setup[falt]) / STEG[falt][0]
                if abs(d) >= 1:
                    skillnad.append((-abs(d), i, upp if d > 0 else ner))   # vingar forst vid lika
        skillnad.sort()
        return [t for _, _, t in skillnad[:2]]

    def ta_garage_rad(self, max_alder=900):
        """Setupradet med siffror, nar du kor in i garaget (sagts utan siffror pa banan)."""
        g, self.garage_rad = self.garage_rad, None
        if not g or time.time() - g[0] >= max_alder:
            return None
        setup = self.t.setup if self.t.farsk(5) else None
        if len(g) >= 4 and setup and g[3] is not None and setup.get(g[2]) == g[3]:
            # Version ar: du har redan gjort andringen (loggen 2026-11-29 11:47:51: "rear
            # anti-roll bar 11 to 9", andrad 11:43:09)
            return self.b.mall("setup_redan_gjord")
        return g[1]

    def senaste_rad(self, siffror=True, max_alder=900):
        """Version as: senaste setupradet ("what should I change?"). Med siffror i garaget,
        utan medan du kor. None om inget rad getts nyligen."""
        info = getattr(self, "senaste_rad_info", None)
        if not info or time.time() - info[0] >= max_alder:
            return None
        _, med, utan = info
        if siffror and med:
            return f"{self.b.mall('setup_garage_inledning')} {med}"
        if utan:
            return " ".join(x for x in (utan, self.b.mall("setup_siffror_garaget") if med
                                        else None) if x)
        return med

    def forsta_andring(self):
        """Forsta andringen i senaste setupradet (du vill bara andra en sak i taget)."""
        return self.senaste_andringar[0] if self.senaste_andringar else None

    def mindre_vinge(self):
        """Langsam pa raksträckorna i garaget: ett steg mindre bakvinge (dina varden).
        En allman installningsrad, inte spelets. Medan du kor utan siffror (version aj)."""
        setup = self.t.setup if self.t.farsk(5) else None
        if not setup or "bakvinge" not in setup:
            return None
        steg, lag, hog = STEG["bakvinge"]
        nu = setup["bakvinge"]
        ny = max(lag, nu - steg)
        if ny == nu:
            return None
        text = self.b.mall("setup_langsam_raka", nu=nu, ny=ny)
        if self.kor_nu():
            self.garage_rad = (time.time(), f"{self.b.mall('setup_garage_inledning')} {text}",
                               "bakvinge", ny)
            return " ".join(x for x in (self.b.mall("setup_langsam_raka_utan"),
                                        self.b.mall("setup_siffror_garaget")) if x)
        return text

    def broms_larm(self, nu, kan_bedomas):
        """('bromsar_varma', {...}) nar bromsarna varit over BROMS_VARM i BROMS_HALL s
        (spelets m_brakesTemperature, utjamnat). Gransen ar programmets bedomning."""
        if not kan_bedomas or not self.broms:
            self.broms_varm_sedan = None
            return None
        varst = max(range(4), key=lambda i: self.broms[i])
        if self.broms[varst] <= BROMS_VARM:
            self.broms_varm_sedan = None
            return None
        if self.broms_varm_sedan is None:
            self.broms_varm_sedan = nu
        if nu - self.broms_varm_sedan < BROMS_HALL:
            return None
        return "bromsar_varma", {"hjul": HJUL_EN[varst], "temp": round(self.broms[varst])}

    def kalla_ut_ur_garaget(self):
        """Traning/time trial: kalla slicks precis nar du kort ut (spelets temperatur)."""
        if not self.inner or not self._slicks() or not self.t.farsk(6):
            return None
        kall = min(AXEL, key=lambda a: self.axel_temp(a))
        if self.axel_temp(kall) >= KALL:
            return None
        return "garage_kalla", {"temp": round(self.axel_temp(kall))}

    def dalig_orsak(self, axel=None):
        """'The car feels bad' / 'no grip': finns en forklaring i data? Skada pa aero,
        kalla eller for varma dack (slicks), eller slitna dack. Annars None."""
        b, t = self.b, self.t
        s = self.r._skador()
        if s:
            # Version ar: "the rear bad" -> bara delarna bak (loggen 2026-11-29 11:24:27)
            delar = AXEL_DELAR.get(axel, AERO)
            del_, procent = max(((d, p) for d, p in s.items() if d in delar),
                                key=lambda x: x[1], default=(None, 0))
            if procent >= SKADA_ORSAK:
                return " ".join(x for x in (b.mall("skada_del", **{"del": del_,
                                                                    "procent": procent}),
                                            skada_effekt(b, del_, procent)) if x)
        if self.inner and self._slicks() and t.farsk(6):
            kall = min(AXEL, key=lambda a: self.axel_temp(a))
            if self.axel_temp(kall) < KALL:
                return b.mall("dalig_kalla", axel=AXEL_EN[kall], temp=round(self.axel_temp(kall)))
            varst = max(range(4), key=lambda i: self.inner[i])
            if self.inner[varst] > VARM:
                return b.mall("dalig_varma", hjul=HJUL_EN[varst], temp=round(self.inner[varst]))
        slitage = self.r._slitage()
        if slitage and max(slitage) >= 50:
            return b.mall("dalig_slitna", slitage=round(max(slitage)))
        return None

    def balans(self, typ, fas=None):
        """Rad nar du beskriver bilen. Forklaringen bygger bara pa spelets data
        (slitage, temperatur, bromsbalans). Raden ar en allman installningsrad."""
        b = self.b
        kod = {"lock_fram": "balans_lock_fram", "lock_bak": "balans_lock_bak",
               "lock": "balans_lock", "spinn": "balans_spinn"}.get(typ)
        if not kod:
            kod = f"balans_{typ}_{fas or 'mitt'}"
        axel = "fram" if typ in ("under", "lock_fram") else "bak"
        if typ == "lock":
            axel = None
        garage = self.i_garaget()
        huvud = self._setup_rad(typ, fas) if garage else [b.mall(kod)]
        noter = []
        sk = self.r._skador()
        if sk and typ in ("under", "over"):
            aero = (("front left wing", "front right wing") if typ == "under"
                    else ("rear wing", "diffuser", "floor"))
            del_, procent = max(((d, sk.get(d, 0)) for d in aero), key=lambda x: x[1])
            if procent >= SKADA_ORSAK:
                noter.append(b.mall("skada_del", **{"del": del_, "procent": procent}))
                noter.append(b.mall("balans_skada"))
        s = self.r._slitage()
        if axel and s:
            slitage = max(s[i] for i in AXEL[axel])
            if slitage >= SLITNA:
                noter.append(b.mall("balans_slitna", axel=AXEL_EN[axel], slitage=round(slitage)))
        if axel and self.inner and self._slicks() and self.t.farsk(6):
            temp = self.axel_temp(axel)
            if temp > VARM:
                noter.append(b.mall("balans_varma", axel=AXEL_EN[axel], temp=round(temp)))
            elif temp < KALL:
                noter.append(b.mall("balans_kalla", axel=AXEL_EN[axel], temp=round(temp)))
        delar = huvud[:1] + noter + huvud[1:]          # forklaringen fore andringarna
        if not garage and (typ in ("lock_fram", "lock_bak", "lock")
                           or (typ in ("under", "over") and fas == "in")):
            delar.append(self.bias())
        return " ".join(d for d in delar if d)
