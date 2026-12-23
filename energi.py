# ERS och overtake (fas 2 steg 7). Bara spelets varden (spec v1.2):
#   CarStatus:     m_ersStoreEnergy, m_ersDeployMode, m_ersHarvestedThisLapMGUK/MGUH,
#                  m_ersHarvestedLimitPerLap, m_ersDeployedThisLap
#   CarDamage:     m_ersFault
#   CarTelemetry2: m_overtakeAvailable, m_overtakeActive, m_overtakeActivationDistance
#                  (m_overtakeActive aven for de andra bilarna)
#   Handelser:     OVEN / OVDI (race control slar pa / av overtake mode)
# Batteriet tomms pa varje raksträcka och laddas i varje inbromsning (2026-reglerna), sa
# ett ogonblicksvarde sager inget. Han mater darfor energin vid mallinjen varje varv
# (spelets varde) och kommenterar trenden over tre varv (beraknat). "Hogt" och "lagt"
# jamfors med den hogsta energin i sessionen, eftersom spelet inte anger batteriets storlek.

import time

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

LAGE_EN = {0: "none", 1: "medium", 2: "hotlap", 3: "boost"}   # m_ersDeployMode
OVERTAKE_GAP = 1.2     # sek till bilen framfor: da ar "overtake available" vard att saga
FORSVAR_GAP = 1.0      # sek till bilen bakom: hans overtake = forsvara
FORSVAR_PAUS = 30      # sek mellan forsvarsanropen
TREND_VARV = 3          # varv vid linjen som trenden raknas over
TREND_GRANS = 0.3e6     # J per varv: sa mycket nedat = "trending down"
TREND_PAUS = 300        # sek mellan trendanropen
HOG_ANDEL = 0.70        # vid linjen: over denna andel av sessionens hogsta = friskt batteri
LAG_ANDEL = 0.30        # under denna andel = lagt
LAG_MIN_MAX = 1e6       # Joule: hogsta energin maste vara minst sa har (annars vet vi for lite)
NARA_GAP = 1.0          # sek: bilen framfor/bakom sa nara = attack/forsvar
ERS_GEMENSAM = 30       # version ar: sek mellan batteriraderna, framat och bakat tillsammans
NARA_PAUS = 180         # sek mellan attack-/forsvarsraderna (per sida)


def mj(joule):
    """Joule -> '2.4' (megajoule, en decimal)."""
    return f"{joule / 1e6:.1f}"


class Energi:
    def __init__(self, plan):
        self.p, self.t, self.r, self.b, self.radio = plan, plan.t, plan.r, plan.b, plan.radio
        self.nollstall()

    def nollstall(self):
        self.tillganglig_varv = None   # varvet da "overtake available" senast sades
        self.pa_tid = -1e9             # version au: nar "overtake mode is enabled" sades
        self.forsvar_tid = 0.0
        self.bak_forra = (None, 0)     # (bil, m_overtakeActive) for bilen bakom
        self.linjen = []               # (varv, energi vid mallinjen) for rena varv
        self.trend_sagt = 0.0
        self.nara = {"fram": (None, False), "bak": (None, False)}   # (bil, var nara)
        self.nara_sagt = {"fram": 0.0, "bak": 0.0}
        self.lagt_sagt = 0.0       # senast "battery's low" (bada sidor delar pausen, version ai)

    def flashback(self):
        self.bak_forra = (None, 0)
        self.linjen = []

    def _kan_prata(self):
        t, jag = self.t, self.t.jag()
        return (t.ar_race() and jag is not None and jag.resultat == 2 and not t.i_depan()
                and not self.p.startfas() and not self.p._sista_biten())

    # ---------- Handelser ----------
    def handelse(self, typ, d):
        if typ == "overtake_lage":
            if self.t.ar_race() and self.t.start_gjord():
                if d:
                    if self.p.mall("overtake_pa", prio=3, amne="overtake"):
                        self.pa_tid = time.time()
                else:
                    self.p.mall("overtake_av", prio=3, amne="overtake")
        elif typ == "overtake":
            forra, ny = d
            if ny == "available" and forra is None:
                self._tillganglig()
        elif typ == "ers_fel":
            self.p.mall("ers_fel", prio=1, amne="ers_fel")

    def _tillganglig(self):
        """Overtake har blivit tillgangligt (spelet). Sags nar bilen framfor ar nara,
        hogst en gang per varv."""
        t, jag = self.t, self.t.jag()
        if not self._kan_prata() or not t.farsk(2):
            return
        fram = t.fram()
        if not fram or fram[1] > OVERTAKE_GAP or jag.varv == self.tillganglig_varv:
            return
        # Version au: "Overtake mode is enabled" sades nyss, sag inte "overtake" igen
        # (loggen 2026-12-09 18:25:06/08)
        kod = ("overtake_tillganglig_efter_pa" if time.time() - self.pa_tid < 20
               else "overtake_tillganglig")
        if self.radio.sag(self.b.mall(kod, namn=self.r.namn(fram[0], "fram")),
                          2, amne="overtake", livstid=4,
                          villkor=lambda: self.t.overtake == "available"):
            self.tillganglig_varv = jag.varv

    # ---------- Varje tick ----------
    def tick(self, nu):
        if not self._kan_prata():
            return
        self._forsvar(nu)
        self._nara(nu)

    def varv_klart(self, v):
        """Mallinjen: spara energin (spelets varde) och sag trenden om den sjunker."""
        t = self.t
        if not t.ar_race() or t.ers_energi is None or not t.farsk(7):
            return
        if v.get("pit") or v.get("sc") or t.i_depan():
            self.linjen = []               # depa och SC bryter jamforelsen
            return
        self.linjen.append((v["nr"], t.ers_energi))
        self.linjen = self.linjen[-(TREND_VARV + 1):]
        trend = self.trend()
        nu = time.time()
        if (trend is not None and trend <= -TREND_GRANS and self._kan_prata()
                and nu - self.trend_sagt > TREND_PAUS
                and t.ers_max >= LAG_MIN_MAX and t.ers_energi < HOG_ANDEL * t.ers_max):
            if self.p.mall("ers_trend_ner", prio=3, amne="ers", andring=mj(-trend)):
                self.trend_sagt = nu

    def trend(self):
        """Beraknat: andring i energi vid linjen per varv over de senaste TREND_VARV varven
        (Joule per varv). None om det inte finns tillrackligt."""
        if len(self.linjen) < TREND_VARV + 1:
            return None
        (n0, e0), (n1, e1) = self.linjen[0], self.linjen[-1]
        if n1 - n0 != TREND_VARV:
            return None                    # varv saknas (flashback o.d.)
        return (e1 - e0) / TREND_VARV

    def _linjen_andel(self):
        t = self.t
        if not self.linjen or t.ers_max < LAG_MIN_MAX:
            return None
        return self.linjen[-1][1] / t.ers_max

    def _nara(self, nu):
        """Bilen framfor eller bakom kommer inom NARA_GAP s: friskt eller lagt batteri
        (energin vid linjen forra varvet)."""
        t = self.t
        andel = self._linjen_andel()
        for sida, info in (("fram", t.fram()), ("bak", t.bak())):
            bil, var_nara = self.nara[sida]
            nara = bool(info and info[1] <= NARA_GAP)
            idx = info[0] if info else None
            self.nara[sida] = (idx, nara)
            if not nara or (var_nara and bil == idx) or andel is None:
                continue
            if nu - self.nara_sagt[sida] < NARA_PAUS:
                continue
            if nu - max(self.nara_sagt.values()) < ERS_GEMENSAM:
                continue                    # version ar: en batterirad at gangen (11:16:14/22)
            so = getattr(self.p, "stallorder", None)
            if so and so.skyddad(idx):
                continue                    # version ar: "hold positions" galler (aw: aven forsvar)
            if t.varv_kvar() == 1:
                # Version ap: sista varvet, aldrig "harvest" (loggen 21:09:34)
                kod = "ers_attack_sista" if sida == "fram" else "ers_forsvar_sista"
                if kod == "ers_attack_sista" and nu - getattr(self.p, "_tidy_tid", -1e9) < 30:
                    # Version au: "nice and tidy" sades nyss (loggen 2026-12-09 18:31:41/44)
                    kod = "ers_attack_sista_andrat"
            elif andel >= HOG_ANDEL:
                kod = "ers_attack" if sida == "fram" else "ers_forsvar"
            elif andel <= LAG_ANDEL:
                if nu - self.lagt_sagt < NARA_PAUS:
                    continue            # loggen 2026-11-09 20:14:19 och 20:14:24
                kod = "ers_attack_lagt" if sida == "fram" else "ers_forsvar_lagt"
            else:
                continue
            villkor = None
            if so:
                # Version av: aven en rad som redan ligger i kon stryks om "hold positions"
                # hinner fore (loggen 2026-12-17 20:58:58 och 20:59:02)
                villkor = lambda so=so, idx=idx: not so.skyddad(idx)
            if self.p.mall(kod, prio=3, amne="ers", villkor=villkor,
                           namn=self.r.namn(idx, sida)):
                self.nara_sagt[sida] = nu
                if kod.startswith("ers_attack_sista"):
                    self.p.attack_tid = nu      # version au: pallrepliken vet om det
                if kod.endswith("_lagt"):
                    self.lagt_sagt = nu

    def _forsvar(self, nu):
        """Bilen bakom (inom FORSVAR_GAP s) slar pa overtake: forsvara."""
        t = self.t
        bak = t.bak()
        if not bak:
            self.bak_forra = (None, 0)
            return
        i, gap = bak
        aktiv = t.bilar[i].overtake_aktiv or 0
        forra_bil, forra = self.bak_forra
        self.bak_forra = (i, aktiv)
        so = getattr(self.p, "stallorder", None)
        if so and so.skyddad(i):
            return                          # version aw: inget "defend" mot stallkamraten
        if (forra_bil == i and not forra and aktiv and gap <= FORSVAR_GAP
                and nu - self.forsvar_tid > FORSVAR_PAUS and t.farsk(16)):
            if self.radio.sag(self.b.mall("forsvara_overtake", namn=self.r.namn(i, "bak")),
                              2, amne="overtake", livstid=4,
                              villkor=lambda: self.t.bak() is not None
                              and not (so and so.skyddad(i))):
                self.forsvar_tid = nu

    # ---------- Svar ----------
    def svar_batteri(self):
        t = self.t
        if t.ers_energi is None or not t.farsk(7):
            return None
        delar = [self.b.mall("svar_ers", energi=mj(t.ers_energi))]
        if t.ers_lage in LAGE_EN and t.ers_lage != 0:     # "none" sager inget
            delar.append(self.b.mall("svar_ers_lage", lage=LAGE_EN[t.ers_lage]))
        if t.ers_anvant:
            delar.append(self.b.mall("svar_ers_anvant", anvant=mj(t.ers_anvant)))
        if t.ers_skordat is not None and t.ers_grans:
            delar.append(self.b.mall("svar_ers_skordat", skordat=mj(t.ers_skordat),
                                     grans=mj(t.ers_grans)))
        trend = self.trend()
        if trend is not None and abs(trend) >= 0.2e6:
            delar.append(self.b.mall("svar_ers_trend_ner" if trend < 0 else "svar_ers_trend_upp",
                                     andring=mj(abs(trend))))
        if t.ers_fel:
            delar.append(self.b.mall("svar_ers_fel"))
        return " ".join(d for d in delar if d)

    def svar_overtake(self):
        t = self.t
        farsk = t.farsk(16)
        if farsk and t.overtake == "active":          # spelets bil gar fore en gammal OVDI
            return self.b.mall("svar_overtake_aktiv")
        if farsk and t.overtake == "available":
            return self.b.mall("svar_overtake_tillganglig")
        if t.overtake_tillatet is False:
            return self.b.mall("svar_overtake_avstangt")
        if not farsk:
            return None
        if t.overtake_avstand:
            return self.b.mall("svar_overtake_avstand", meter=t.overtake_avstand)
        return self.b.mall("svar_overtake_nej")
