# Rapporter - gor om telemetri och historik till repliker.
# Returnerar None nar data saknas eller ar gammal, sa att ingenjoren aldrig hittar pa.
#
# Varden fran spelet sags som fakta ("Tyres are at 34 percent").
# Varden som programmet raknar ut (slitagetakt, prognos vid malgang, trender)
# sags alltid som uppskattningar ("about", "at this rate", "by our numbers").

import random
import re
import time

from telemetri import DACK_EN, HJUL_EN, MAX_ALDER, TORRA, VADER_EN, VATA

# Repliker om "long race" / "plenty of time" bara nar sa manga varv aterstar (programmets
# bedomning). Loggen 2026-11-04: "it's a long race" pa varv 1 av 5.
LANGT_KVAR = 10


def langt_kvar(varv):
    """True om varv (aterstaende eller totalt) racker for en 'long race'-replik."""
    return bool(varv) and varv >= LANGT_KVAR

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

ORD = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
       9: "nine"}

P_SESSION, P_LAP, P_STATUS, P_SKADA = 1, 2, 7, 10


def tiondelar(x):
    """0.23 -> 'two tenths', 1.4 -> '1.4 seconds'. Under 0.05 -> None."""
    x = abs(x)
    if x < 0.05:
        return None
    if x < 0.15:
        return "a tenth"
    if x < 0.95:
        return f"{ORD[round(x * 10)]} tenths"
    return f"{x:.1f} seconds"


def gap(x):
    if x < 0.95:
        return tiondelar(max(x, 0.1))
    if x >= 60:
        return "over a minute"
    return f"{x:.1f} seconds"


ORD_SEK = {1: "a second", 2: "two seconds", 3: "three seconds", 4: "four seconds",
           5: "five seconds", 6: "six seconds", 7: "seven seconds", 8: "eight seconds",
           9: "nine seconds"}


def gap_rund(x):
    """Version aj: avstand nar ingen fragat (du kor): tiondelar i ord under en sekund,
    annars avrundat. 2.2 -> 'about two seconds', 18.1 -> 'about 18 seconds'."""
    if x < 0.95:
        return tiondelar(max(x, 0.1))
    if x >= 60:
        return "over a minute"
    n = int(x + 0.5)
    return f"about {ORD_SEK.get(n, f'{n} seconds')}"


def varvtid(s):
    s = round(s, 1)
    m, r = int(s // 60), s - 60 * int(s // 60)
    if m == 0:
        return f"{r:.1f}"
    return f"{m} oh {r:.1f}" if r < 10 else f"{m} {r:.1f}"


MALGANG_TAPP = 2    # platser ner fran start = ingen "good points" (version ap: 3, version av: 2,
                    # loggen 2026-12-17 21:05:58: "Good points today" och sedan "Not our day")
STORT_TAPP = 3.0    # sek over basta utan kand orsak: han fragar vad som hande


def varvtid_exakt(ms):
    """Tusendelar, som spelet visar i time trial: 71689 -> '1 11.689', 211 -> '0.211'."""
    s = ms / 1000
    m, r = int(s // 60), s - 60 * int(s // 60)
    if m == 0:
        return f"{r:.3f}"
    return f"{m} oh {r:.3f}" if r < 10 else f"{m} {r:.3f}"


def mening(*delar):
    return " ".join(d for d in delar if d) or None


# Version au: delar man kan fraga om. "wing" utan "rear" ar framvingen.
SKADA_GRUPPER = {"front wing": ("front left wing", "front right wing"),
                 "rear wing": ("rear wing",), "floor": ("floor",), "diffuser": ("diffuser",),
                 "sidepod": ("sidepod",), "engine": ("engine",), "gearbox": ("gearbox",)}
SKADA_DEL_ORD = [("rear wing", r"\brear wing\b"), ("front wing", r"\b(front )?wing\b"),
                 ("floor", r"\bfloor\b"), ("diffuser", r"\bdiffuser\b"),
                 ("sidepod", r"\bside ?pods?\b"), ("engine", r"\b(engine|power unit)\b"),
                 ("gearbox", r"\bgear ?box\b")]
DACK_PROGNOS_MIN = 4   # varv kvar: farre an sa sags ingen prognos for dacken (loggen 2026-11-07)
VINGE_SENT_KVAR = 3    # varv kvar (inkl. pagaende): ingen ny framvinge sa sent (version ak)
VINGE_EXTREM = 75      # % framvingeskada: ny vinge lonar sig anda (utom sista varvet)
KVAL_DELAR = {5, 6, 10, 11}          # version aw: Q1, Q2 och Sprint Shootout 1, 2
KVAL_SLUT = {7, 8, 9, 12, 13, 14}    # Q3, kort kval, ett varv, och samma for sprinten
TREND_STILLA = 0.05    # sek per varv: mindre an sa = avstandet ar stilla (version ak)
TREND_LITE = 0.1       # sek sedan mallinjen: mindre an sa = stilla


# Version al: banans namn som ingenjoren sager det (m_trackId, EA:s spec)
BANA_EN = {0: "Melbourne", 2: "Shanghai", 3: "Bahrain", 4: "Barcelona", 5: "Monaco",
           6: "Montreal", 7: "Silverstone", 9: "Hungary", 10: "Spa", 11: "Monza",
           12: "Singapore", 13: "Suzuka", 14: "Abu Dhabi", 15: "Austin", 16: "Interlagos",
           17: "Austria", 19: "Mexico", 20: "Baku", 26: "Zandvoort", 27: "Imola",
           29: "Jeddah", 30: "Miami", 31: "Vegas", 32: "Qatar", 42: "Madrid"}


def vinge_lonar(vinge, kvar):
    """Version ak: lonar sig ett stopp for ny framvinge med kvar varv kvar (inklusive det
    pagaende)? Inte pa sista varvet, och med VINGE_SENT_KVAR eller farre bara vid extrem
    skada. Loggen 10:57:05: \"box for a new front wing?\" med 2-3 varv kvar."""
    if kvar is None:
        return True
    if kvar <= 1:
        return False
    return kvar > VINGE_SENT_KVAR or vinge >= VINGE_EXTREM


class Rapporter:
    def __init__(self, tele, hist, bank):
        self.t, self.h, self.b = tele, hist, bank
        self._namnt = {}       # rutinradion: basta tid och PB som senast namndes (per session)
        self.tapp_fraga = False   # version ap: senaste rutinvarvet fragade "What happened?"

    def namn(self, idx, sida):
        return self.t.namn[idx] or ("the car ahead" if sida == "fram" else "the car behind")

    # ---------- Farsk data ----------
    def _slitage(self):
        return self.t.slitage if self.t.slitage and self.t.farsk(P_SKADA) else None

    def _skador(self):
        return self.t.skador if self.t.skador is not None and self.t.farsk(P_SKADA) else None

    def _status_ok(self):
        return self.t.farsk(P_STATUS)

    def _session_ok(self):
        return self.t.farsk(P_SESSION)

    # ---------- Position och varv ----------
    def position(self):
        jag = self.t.jag()
        if not jag or not jag.pos or not self.t.farsk(P_LAP):
            return None
        varv = None
        if self.t.ar_race() and self.t.varv_totalt and jag.varv:
            varv = self.b.mall("svar_varv", varv=jag.varv, totalt=self.t.varv_totalt)
        return mening(self.b.mall("svar_position", pos=jag.pos), varv)

    def varv(self):
        """Vilket varv: spelets varvnummer och totalt antal."""
        jag = self.t.jag()
        if not jag or not jag.varv or not self.t.varv_totalt or not self.t.farsk(P_LAP):
            return None
        return self.b.mall("svar_varv", varv=jag.varv, totalt=self.t.varv_totalt)

    def varv_kvar(self):
        kvar = self.t.varv_kvar()
        if kvar is None:
            return None
        if kvar <= 1:
            return self.b.mall("svar_sista_varvet")
        return self.b.mall("svar_varv_kvar", kvar=kvar)

    def tid_kvar(self):
        if self.t.ar_race() or not self.t.tid_kvar or not self._session_ok():
            return None
        return self.b.mall("svar_tid_kvar", minuter=max(1, round(self.t.tid_kvar / 60)))

    # ---------- Tidsavstand ----------
    def fram_info(self):
        f = self.t.fram()
        if not f:
            return None
        return {"idx": f[0], "gap": f[1], "trend": self.h.gap_trend("fram", f[0])}

    def bak_info(self):
        b = self.t.bak()
        if not b:
            return None
        return {"idx": b[0], "gap": b[1], "trend": self.h.gap_trend("bak", b[0])}

    def fram(self, info=None, rutin=False):
        jag = self.t.jag()
        if jag and jag.pos == 1 and self.t.farsk(P_LAP):
            return self.b.mall("svar_fram_ledare")
        f = info or self.fram_info()
        if not f:
            return None
        text = self.b.mall(self._gapkod("svar_fram", f["gap"]), namn=self.namn(f["idx"], "fram"),
                           gap=(gap_rund if rutin else gap)(f["gap"]))
        trend = None
        if f["trend"] is not None and tiondelar(f["trend"]):
            kod = "svar_fram_narmar" if f["trend"] < 0 else "svar_fram_tappar"
            trend = self.b.mall(kod, tid=tiondelar(f["trend"]))
        return mening(text, trend)

    def bak(self, info=None, rutin=False):
        b = info or self.bak_info()
        if not b:
            jag = self.t.jag()
            if (jag and jag.pos and self.t.farsk(P_LAP)
                    and self.t.bil_pa_position(jag.pos + 1) is None):
                return self.b.mall("svar_bak_sist")
            return None
        kod = self._gapkod("svar_bak", b["gap"])
        if kod == "svar_bak_nara" and b.get("skyddad"):
            kod = "svar_bak"        # version aw: inget "defend" mot stallkamraten efter ordern
        if kod == "svar_bak_nara" and b["trend"] is not None and b["trend"] > 0 \
                and tiondelar(b["trend"]):
            # Version am: du drar ifran, da inte "defend" (loggen 15:32:38: "He's close,
            # defend if you need to. Gap behind is growing")
            return self.b.mall("svar_bak_nara_tappar", namn=self.namn(b["idx"], "bak"),
                               gap=(gap_rund if rutin else gap)(b["gap"]),
                               tid=tiondelar(b["trend"]))
        text = self.b.mall(kod, namn=self.namn(b["idx"], "bak"),
                           gap=(gap_rund if rutin else gap)(b["gap"]))
        trend = None
        if b["trend"] is not None and tiondelar(b["trend"]):
            kod = "svar_bak_narmar" if b["trend"] < 0 else "svar_bak_tappar"
            trend = self.b.mall(kod, tid=tiondelar(b["trend"]))
        return mening(text, trend)

    def trend(self, sida):
        """Version ak: \"Is he gaining?\" / \"Am I catching him?\". Trenden per varv vid
        mallinjen (spelets avstand), annars skillnaden sedan mallinjen. Loggen 11:44:30 och
        11:44:55: fragan forstods inte eller gav bara avstandet."""
        if sida == "fram":
            jag = self.t.jag()
            if jag and jag.pos == 1 and self.t.farsk(P_LAP):
                return self.b.mall("svar_fram_ledare")
        info = self.fram_info() if sida == "fram" else self.bak_info()
        if not info:
            return self.bak() if sida == "bak" else None
        namn = self.namn(info["idx"], sida)
        tr = info["trend"]
        if tr is not None:
            if abs(tr) < TREND_STILLA:
                return self.b.mall(f"svar_trend_{sida}_stilla", namn=namn, gap=gap(info["gap"]))
            kod = "narmar" if tr < 0 else "tappar"
            return self.b.mall(f"svar_trend_{sida}_{kod}", namn=namn, tid=tiondelar(tr))
        forra = self.h.varv[-1].get(sida) if self.h.varv else None
        if forra and forra[0] == info["idx"]:
            skillnad = info["gap"] - forra[1]
            if abs(skillnad) >= TREND_LITE:
                kod = "narmar" if skillnad < 0 else "tappar"
                return self.b.mall(f"svar_trend_{sida}_{kod}_lite", namn=namn)
        return self.b.mall(f"svar_trend_{sida}_stilla", namn=namn, gap=gap(info["gap"]))

    @staticmethod
    def _gapkod(kod, sek):
        """Olika formuleringar for nara (under 1 s), vanligt och langt bort (10 s eller mer)."""
        if sek < 1.0:
            return kod + "_nara"
        if sek >= 10:
            return kod + "_langt"
        return kod

    def ledare(self):
        jag = self.t.jag()
        if not jag or not jag.pos or not self.t.farsk(P_LAP):
            return None
        if jag.pos == 1:
            return self.b.mall("svar_fram_ledare")
        if jag.delta_ledare_ms <= 0:
            return None
        return self.b.mall("svar_ledare", gap=gap(jag.delta_ledare_ms / 1000))

    def forare(self, idx):
        """'Where is Norris?' / 'gap to Norris': spelets placering och, i race, avstandet
        (skillnaden i m_deltaToRaceLeader, beraknat)."""
        t, jag = self.t, self.t.jag()
        if not jag or idx is None or not t.farsk(P_LAP) or idx >= len(t.bilar):
            return None
        b, namn = t.bilar[idx], t.namn[idx] or "He"
        if b.resultat not in (2, 3):
            return self.b.mall("svar_forare_ute", namn=namn)
        if not b.pos:
            return None
        if not t.ar_race() or not jag.pos:
            return self.b.mall("svar_forare_pos", namn=namn, pos=b.pos)
        if abs(b.varv - jag.varv) >= 1 and abs(b.pos - jag.pos) > 1:
            kod = "svar_forare_varv_fram" if b.pos < jag.pos else "svar_forare_varv_bak"
            return self.b.mall(kod, namn=namn, pos=b.pos)
        diff = (jag.delta_ledare_ms - b.delta_ledare_ms) / 1000
        if b.pos == 1:
            diff = jag.delta_ledare_ms / 1000
        elif jag.pos == 1:
            diff = -b.delta_ledare_ms / 1000
        if diff == 0 or (b.pos < jag.pos) != (diff > 0):
            return self.b.mall("svar_forare_pos", namn=namn, pos=b.pos)
        kod = "svar_forare_fram" if diff > 0 else "svar_forare_bak"
        return self.b.mall(kod, namn=namn, pos=b.pos, gap=gap(abs(diff)))

    # ---------- Dack ----------
    def dack(self, rutin=False):
        if rutin:
            return self.dack_rutin()
        s = self._slitage()
        if not s or self.t.dacktyp is None or not self._status_ok():
            return None
        varst = max(range(4), key=lambda i: s[i])
        dack = DACK_EN.get(self.t.dacktyp, "tyre")
        if self.t.dackalder is None:          # okand alder: sag inget om den
            text = self.b.mall("svar_dack_utan_alder", slitage=round(s[varst]), dack=dack)
        elif self.t.dackalder == 0:           # nya dack
            text = self.b.mall("svar_dack_nya", slitage=round(s[varst]), dack=dack)
        else:
            text = self.b.mall("svar_dack", slitage=round(s[varst]), dack=dack,
                               alder=self.t.dackalder)
        hjul = None
        if s[varst] - min(s) >= 3:
            hjul = self.b.mall("svar_dack_varst", hjul=HJUL_EN[varst])
        takt = self.h.slitage_takt()
        if takt and not self._takt_trovardig(takt, max(s)):
            takt = None
        tt = self.b.mall("svar_dack_takt", takt=f"{takt:.1f}") if takt else None
        kvar = self.dack_varv_kvar()
        kv = None
        lopp_kvar = self.t.varv_kvar()
        if lopp_kvar is not None and lopp_kvar < DACK_PROGNOS_MIN:
            kvar = None                       # slutet av racet: ingen framskrivning
        if (kvar is not None and lopp_kvar is not None and kvar >= lopp_kvar + 1
                and not self.stopp_kvar()):
            # Version au: racker till mal, sag det i ord (loggen 2026-12-09 17:51:53:
            # "about 21 laps left in them" med 5 varv kvar)
            kv = self.b.mall("svar_dack_racet_ut")
        elif kvar is not None:
            kv = (self.b.mall("svar_dack_kvar", varv=max(1, round(kvar))) if kvar >= 0.5
                  else self.b.mall("svar_dack_slut"))
        if kv:
            tt = None       # version au: takten behovs inte nar prognosen sags (farre siffror,
                            # och inte "by our numbers" tva ganger i samma svar)
        return mening(text, hjul, tt, kv)

    def stopp_kvar(self):
        """Version av: race med spelets depafonster (din plan) och du har inte stannat an.
        Da sags inte att dacken racker till malet (loggen 2026-12-17 20:50:04: "Tyres will
        make the end" ett varv efter "box next lap")."""
        jag = self.t.jag()
        return bool(self.t.ar_race() and jag and self.t.pit_ideal and not jag.stopp)

    def _takt_trovardig(self, takt, slitage):
        """Version av: slitaget per varv sags bara om det ar matt over minst halva dackets
        alder, eller stammer med snittet (slitaget / aldern, spelets varden). Loggen
        2026-12-17 19:19:09: "44 laps old, 24 percent worn ... 2.6 percent per lap", matt
        over de fa varv programmet sett (racet fortsattes mitt i)."""
        alder = self.t.dackalder
        if not alder or alder < 4:
            return True
        sedda = len([v for v in self.h.stint() if v.get("slitage") is not None and not v["pit"]])
        if sedda >= alder / 2:
            return True
        snitt = slitage / alder
        return abs(takt - snitt) <= max(1.0, snitt)

    def dack_rutin(self):
        """Version ak: dacken nar ingen fragat (du kor). I ord, hogst en avrundad siffra
        (loggen 11:46:13: \"Tyres are at 11 percent, 3 laps on the softs. Wear rate is around
        2.8 percent a lap.\" med tva varv kvar). Fragar du far du alla siffror (dack())."""
        s = self._slitage()
        if not s or self.t.dacktyp is None or not self._status_ok():
            return None
        w = max(s)
        dack = DACK_EN.get(self.t.dacktyp, "tyre")
        kvar_dack = self.dack_varv_kvar()
        lopp_kvar = self.t.varv_kvar()
        if lopp_kvar is not None and (lopp_kvar < DACK_PROGNOS_MIN or (
                kvar_dack is not None and kvar_dack >= lopp_kvar + 1)):
            if w < 70 and not self.stopp_kvar():
                return self.b.mall("rutin_dack_racker", dack=dack)
        lage = ("rutin_dack_fina" if w < 25 else "rutin_dack_bra" if w < 50
                else "rutin_dack_slitna" if w < 70 else "rutin_dack_mycket_slitna")
        text = self.b.mall(lage, dack=dack)
        if (kvar_dack is not None and lopp_kvar is not None and lopp_kvar >= DACK_PROGNOS_MIN
                and kvar_dack < lopp_kvar):
            text = mening(text, self.b.mall("rutin_dack_kvar", varv=max(1, round(kvar_dack))))
        return text

    def dack_varv_kvar(self):
        """Beraknat: varv tills det mest slitna dacket nar LIVSLANG % (linjart, din takt
        i den har stinten). None utan minst tva varv data."""
        from dack import LIVSLANG
        s, takt = self._slitage(), self.h.slitage_takt()
        if not s or not takt or takt < 0.05:
            return None
        return max(0.0, (LIVSLANG - max(s)) / takt)

    # ---------- Tempo ----------
    def _ny_namning(self, nyckel, varde, rutin):
        """Rutinradion namner basta tid / PB bara nar den andrats sedan sist (version ag,
        loggen 2026-11-07). Fragar du sjalv sags den alltid."""
        if not rutin:
            return True
        uid = self.t.session_uid
        if self._namnt.get("uid") != uid:
            self._namnt = {"uid": uid}
        if self._namnt.get(nyckel) == varde:
            return False
        self._namnt[nyckel] = varde
        return True

    def tempo(self, rutin=False):
        t = self.h.tempo()
        if not t:
            return None
        if rutin:
            return self._tempo_rutin(t)
        delar = [self.b.mall("svar_tempo", tid=varvtid(t["tid"]))]
        fraga = None                # en fraga kommer alltid sist i repliken
        basta = (self.t.tt_session / 1000 if self.t.ar_tidskorning() and self.t.tt_session
                 else t["basta"])
        if t["ogiltig"]:
            delar.append(self.b.mall("svar_tempo_ogiltig"))     # spelet strok varvet
        elif t["incident"]:
            delar.append(self.b.mall("svar_tempo_incident"))    # av banan / snurr pa varvet
        elif t["ren"] and basta and t["tid"] - basta >= STORT_TAPP:
            # Fragan sist, med basta tiden i samma mening (loggen 2026-11-02 21:17)
            tid_basta = (varvtid_exakt(self.t.tt_session) if self.t.ar_tidskorning()
                         and self.t.tt_session else varvtid(basta))
            fraga = self.b.mall("svar_tempo_stort_tapp", diff=f"{t['tid'] - basta:.1f}",
                                basta=tid_basta)
        if t["diff"] is not None:
            d = tiondelar(t["diff"])
            if d is None:
                delar.append(self.b.mall("svar_tempo_jamnt"))
            else:
                delar.append(self.b.mall("svar_tempo_battre" if t["diff"] < 0
                                         else "svar_tempo_samre", diff=d))
        if t["stint_diff"] is not None and tiondelar(t["stint_diff"]):
            delar.append(self.b.mall("svar_stint_samre" if t["stint_diff"] > 0
                                     else "svar_stint_battre",
                                     diff=tiondelar(t["stint_diff"])))
        if self.t.ar_tidskorning() and self.t.tt_session:
            basta = self.t.tt_session / 1000          # spelets basta i sessionen
            if (basta < t["tid"] - 0.0005 and not fraga
                    and self._ny_namning("basta", self.t.tt_session, rutin)):
                delar.append(self.b.mall("svar_tempo_basta", tid=varvtid_exakt(self.t.tt_session)))
            if (self.t.tt_pb and self.t.tt_pb < self.t.tt_session
                    and self._ny_namning("pb", self.t.tt_pb, rutin)):
                delar.append(self.b.mall("svar_tempo_pb", tid=varvtid_exakt(self.t.tt_pb)))
        elif (t["basta"] and t["basta"] < t["tid"] - 0.05 and not fraga
              and self._ny_namning("basta", round(t["basta"], 3), rutin)):
            delar.append(self.b.mall("svar_tempo_basta", tid=varvtid(t["basta"])))
        return mening(*delar, fraga)

    def _stor_skada(self):
        sk = self.t.skador or {}
        return max(sk.values(), default=0) >= 40

    def _tempo_rutin(self, t):
        """Version aj: varvet nar ingen fragat (du kor). Ingen varvtid, inget basta, hogst
        en siffra i ord (loggen 2026-11-12: \"Lap time 1 18.6 ... Your personal best is
        1 18.236\"). Exakta tider far du nar du fragar."""
        b = self.b
        self.tapp_fraga = False
        if t["ogiltig"]:
            return b.mall("svar_tempo_ogiltig_kort")
        if t["incident"]:
            # Version ao: inte varje gang ("That one had a moment in it" om och om igen)
            self._incident_n = getattr(self, "_incident_n", 0) + 1
            return b.mall("svar_tempo_incident") if self._incident_n % 2 == 1 else None
        basta = (self.t.tt_session / 1000 if self.t.ar_tidskorning() and self.t.tt_session
                 else t["basta"])
        if t["ren"] and basta and t["tid"] - basta >= STORT_TAPP:
            if self._stor_skada():
                # Version an: vi vet varfor (loggen 19:40:43: "Did something happen?" med
                # framvingen 100 % skadad)
                return b.mall("svar_tempo_stort_tapp_skada")
            self.tapp_fraga = True            # version ap: svaret ar ett svar pa fragan
            return b.mall("svar_tempo_stort_tapp_kort")
        if t["diff"] is not None:
            d = tiondelar(t["diff"])
            if d is None:
                return b.mall("svar_tempo_jamnt")
            return b.mall("svar_tempo_battre" if t["diff"] < 0 else "svar_tempo_samre", diff=d)
        return None

    # ---------- Vader och bana ----------
    def vader_info(self):
        """Beraknat: forsta forandringen i spelets prognos inom 30 minuter."""
        if self.t.vader is None or not self._session_ok():
            return None
        nu = self.t.vader
        prov = [p for p in self.t.prognos if 0 < p[0] <= 30]
        vatt = nu >= 3
        andring = next(((m, v) for m, v, r in prov if (v >= 3) != vatt), None)   # torrt/blott
        if not andring:
            andring = next(((m, v) for m, v, r in prov if v != nu), None)
        regn = max(((r, m) for m, v, r in prov), default=(0, 0)) if nu < 3 else (0, 0)
        horisont = max((p[0] for p in prov), default=0)
        return {"nu": nu, "andring": andring, "regn": regn, "horisont": horisont}

    def vader(self, info=None):
        v = info or self.vader_info()
        if not v:
            return None
        delar = [self.b.mall("svar_vader_nu", vader=VADER_EN.get(v["nu"], "unclear"))]
        if v["andring"]:
            m, ny = v["andring"]
            delar.append(self.b.mall("svar_vader_andring", vader=VADER_EN.get(ny, "a change"),
                                     minuter=m))
        if v["regn"][0] >= 30 and not (v["andring"] and v["andring"][1] >= 3):
            delar.append(self.b.mall("svar_vader_regn", procent=v["regn"][0],
                                     minuter=v["regn"][1]))
        if len(delar) == 1 and v["horisont"]:
            delar.append(self.b.mall("svar_vader_stabilt", minuter=v["horisont"]))
        return mening(*delar)

    def bana(self):
        """Ban- och lufttemperatur och vader just nu, rakt fran spelets sessionspaket.
        Spelet skickar ingen matning av hur blot banan ar, sa det paststar vi inget om."""
        if self.t.bantemp is None or not self._session_ok():
            return None
        if self.t.lufttemp is None:
            temp = self.b.mall("svar_bana_utan_luft", bantemp=self.t.bantemp)
        else:
            temp = self.b.mall("svar_bana", bantemp=self.t.bantemp, lufttemp=self.t.lufttemp)
        vader = None
        if self.t.vader is not None:
            vader = self.b.mall("svar_vader_nu", vader=VADER_EN.get(self.t.vader, "unclear"))
        return mening(temp, vader)

    # ---------- Bransle och slutet ----------
    def bransle(self):
        v = self.t.bransle_varv
        if v is None or not self.t.ar_race() or not self._status_ok():
            return None
        if v >= 0.2:
            return self.b.mall("svar_bransle_ok", varv=f"{v:.1f}")
        if v > -0.2:
            return self.b.mall("svar_bransle_jamnt")
        return self.b.mall("svar_bransle_kort", varv=f"{-v:.1f}")

    def klara_slut(self):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        jag, kvar, s = self.t.jag(), self.t.varv_kvar(), self._slitage()
        if kvar is None or not s:
            return None
        if self.t.banlangd and jag.distans > 0:
            kvar = max(kvar - jag.distans / self.t.banlangd, 0)
        takt = self.h.slitage_takt()
        if takt:
            slut = round(max(s) + takt * kvar)   # beraknat: linjar framskrivning
            dack = self.b.mall("svar_dack_klarar" if slut < 75 else "svar_dack_klarar_inte",
                               slut=slut)
        else:
            dack = self.b.mall("svar_dack_for_tidigt")
        return mening(self.bransle(), dack)

    def skada_del(self, text):
        """Version au: fragan galler en viss del ("damage the wing"). Svara om den delen,
        inte om det som ar mest skadat (loggen 2026-12-09 17:57:01: motor och vaxellada)."""
        s = self._skador()
        if s is None:
            return None
        grupp = next((g for g, m in SKADA_DEL_ORD if re.search(m, text)), None)
        if grupp is None:
            return self.skada()
        delar = SKADA_GRUPPER[grupp]
        p, d = max((s.get(d, 0), d) for d in delar)
        if p < 5:
            return self.b.mall("svar_skada_del_ok", **{"del": grupp})
        from dack import skada_effekt
        if grupp == "front wing" and all(s.get(x, 0) >= 5 for x in delar):
            text = self.b.mall("svar_skada_framvinge", procent=p)
        else:
            text = self.b.mall("svar_skada", **{"del": d, "procent": p})
        return mening(text, skada_effekt(self.b, d, p))

    def skada(self):
        s = self._skador()
        if s is None:
            return None
        delar = {d: p for d, p in s.items() if p >= 5}
        vinge = None
        if "front left wing" in delar and "front right wing" in delar:
            # Version ai: bada sidor i en mening (loggen 2026-11-09 18:44:14)
            vinge = max(delar.pop("front left wing"), delar.pop("front right wing"))
            delar["front wing"] = vinge
        varst = sorted(((p, d) for d, p in delar.items()), reverse=True)[:2]
        if not varst:
            return self.b.mall("svar_skada_ingen")
        from dack import skada_effekt
        p0, d0 = varst[0]
        effekt = skada_effekt(self.b, "front left wing" if d0 == "front wing" else d0, p0)
        meningar = [self.b.mall("svar_skada_framvinge", procent=p) if d == "front wing"
                    else self.b.mall("svar_skada", **{"del": d, "procent": p}) for p, d in varst]
        return mening(*meningar, effekt)

    # ---------- Straff och varningar (spelets raknare i LapData) ----------
    def straff_kvar(self):
        """Obetalt straff: 'drive-through', 'stop-go' eller None (aven om data ar gammal)."""
        jag = self.t.jag()
        if not jag or not self.t.farsk(P_LAP):
            return None
        return "drive-through" if jag.dt else ("stop-go" if jag.sg else None)

    def straff(self):
        jag = self.t.jag()
        if not jag or not self.t.farsk(P_LAP):
            return None
        delar = []
        if jag.straff_sek:
            delar.append(self.b.mall("svar_straff_tid", sek=jag.straff_sek))
        if jag.dt:
            delar.append(self.b.mall("svar_straff_dt"))
        if jag.sg:
            delar.append(self.b.mall("svar_straff_sg"))
        if not delar and (jag.cc_varningar or jag.varningar):
            delar.append(self.b.mall("svar_straff_inga_straff"))
        if jag.cc_varningar:
            delar.append(self.b.mall("svar_varningar_banan", n=jag.cc_varningar))
        if jag.varningar:
            delar.append(self.b.mall("svar_varningar", n=jag.varningar))
        if not delar and self.t.sen_start():
            # Version ap: vi kom in mitt i racet, det som hant fore det vet vi inte
            # (loggen 2026-11-27 19:56: "all clear" fast du hade ett straff)
            return self.b.mall("svar_straff_inga_sen")
        return mening(*delar) or self.b.mall("svar_straff_inga")

    def straff_varfor(self):
        """Version ap: "Why do I have a penalty?" Orsaken fran spelets senaste straff (PENA)."""
        from tavling import ORSAK_EN
        orsak = ORSAK_EN.get(self.t.eget_brott)
        if orsak:
            return self.b.mall("svar_straff_varfor", orsak=orsak)
        return self.b.mall("svar_straff_varfor_okand")

    # ---------- Sektorer (spelets tider fran Session History) ----------
    SEKTOR_TAPP = 0.2      # sek: mindre an sa har mot basta ar inget att prata om
    SEKTOR_RIVAL = 0.1
    SEKTOR_MAX = 2.0       # sek: mer an sa har i en sektor ar ett misstag, inte tempo

    def _sektor(self, idx):
        s = self.t.sektorer.get(idx)
        if not s or time.time() - s["nu"] > MAX_ALDER or not s["giltig"]:
            return None
        return s

    def sektor_info(self):
        """Senaste rena varvet mot egna basta sektorer. None om inget sakert finns."""
        jag, s = self.t.jag(), self._sektor(self.t.spelare)
        if not jag or not s or not s["basta"] or s["varv"] != jag.varv - 1:
            return None                     # bara vart senaste varv, inget gammalt
        h = next((v for v in self.h.varv if v["nr"] == s["varv"]), None)
        if h is not None and (h["pit"] or h["sc"] or h.get("incident")):
            return None                     # version aj: snurr/avakning (loggen 20:44:04)
        if max(a - b for a, b in zip(s["s"], s["basta"])) > self.SEKTOR_MAX:
            return None                     # misstag, inte tempo: "lost 15.3 seconds"
        return {"varv": s["varv"], "s": s["s"], "basta": s["basta"],
                "diff": tuple(a - b for a, b in zip(s["s"], s["basta"])),
                "ny_basta": [k + 1 for k in range(3) if s["basta_varv"][k] == s["varv"]],
                "basta_varv": s["basta_hela"] == s["varv"]}

    def sektor_text(self, info):
        if not info:
            return None
        diff = info["diff"]
        n = max(range(3), key=lambda k: diff[k])
        if diff[n] >= self.SEKTOR_TAPP:
            return self.b.mall("sektor_tapp", n=n + 1, tid=tiondelar(diff[n]))
        if info["ny_basta"] and not info["basta_varv"]:
            return self.b.mall("sektor_basta", n=info["ny_basta"][0])
        return None

    def sektor_rival(self, idx, sida):
        """Vart senaste varv mot bilens senaste varv, sektor for sektor."""
        mina, deras = self._sektor(self.t.spelare), self._sektor(idx)
        if not mina or not deras or abs(mina["varv"] - deras["varv"]) > 1:
            return None
        d = [a - b for a, b in zip(mina["s"], deras["s"])]   # + = de ar snabbare
        delar = []
        k = max(range(3), key=lambda i: d[i])
        if d[k] >= self.SEKTOR_RIVAL:
            delar.append(self.b.mall("sektor_rival_snabbare", namn=self.namn(idx, sida),
                                     n=k + 1, tid=tiondelar(d[k])))
        k = min(range(3), key=lambda i: d[i])
        if d[k] <= -self.SEKTOR_RIVAL:
            delar.append(self.b.mall("sektor_rival_vi", n=k + 1, tid=tiondelar(d[k])))
        return mening(*delar)

    FORSVAR_SEK = 0.15     # version al: bilen bakom ar minst sa mycket snabbare i en sektor

    def forsvar_info(self, idx):
        """Version al: sektorn (0-2) dar bilen bakom var snabbast mot dig senaste varvet,
        och hur mycket. None om ingen sektor ar FORSVAR_SEK snabbare."""
        mina, deras = self._sektor(self.t.spelare), self._sektor(idx)
        if not mina or not deras or abs(mina["varv"] - deras["varv"]) > 1:
            return None
        d = [a - b for a, b in zip(mina["s"], deras["s"])]   # + = han ar snabbare
        k = max(range(3), key=lambda i: d[i])
        return (k, d[k]) if d[k] >= self.FORSVAR_SEK else None

    def sektorer(self):
        """Svar pa 'where am I losing time'."""
        info = self.sektor_info()
        if not info:
            return None
        delar = [self.sektor_text(info)]
        f = self.fram_info() if self.t.ar_race() else None
        if f:
            delar.append(self.sektor_rival(f["idx"], "fram"))
        return mening(*delar) or self.b.mall("svar_sektor_jamnt")

    def lagesrapport(self):
        """Kort lage mitt i racet: placering, varv och avstandet framat."""
        delar = [self.position()]
        jag = self.t.jag()
        f = self.fram_info()
        if jag and jag.pos == 1:
            delar.append(self.b.mall("svar_fram_ledare"))
        elif f:
            delar.append(self.b.mall("svar_fram", namn=self.namn(f["idx"], "fram"),
                                     gap=gap(f["gap"])))
        return mening(*delar)

    # ---------- Start och malgang ----------
    @staticmethod
    def _kategori(pos):
        if pos == 1:
            return "vinst"
        if pos <= 3:
            return "podium"
        if pos <= 10:
            return "poang"
        return "utanfor"

    def forstart(self, kort=False, minne=None):
        """Genomgang fore starten. Bara det spelet faktiskt skickat tas med."""
        jag = self.t.jag()
        pos = (jag.grid or jag.pos) if jag else 0
        if not pos:
            return None
        if kort:
            return mening(self.b.mall("start_grid", pos=pos), self.b.mall("start_lycka"))
        delar = [self.b.mall("start_inledning"), self.b.mall("start_grid", pos=pos)]
        if self.t.varv_totalt:
            delar.append(self.b.mall("start_varv", varv=self.t.varv_totalt))
        if self.t.dacktyp in DACK_EN and self._status_ok():
            delar.append(self.b.mall("start_dack", dack=DACK_EN[self.t.dacktyp]))
        if self.t.bantemp is not None and self.t.vader is not None and self._session_ok():
            delar.append(self.b.mall("start_bana", bantemp=self.t.bantemp,
                                     vader=VADER_EN.get(self.t.vader, "unclear")))
            regn = max(((r, m) for m, v, r in self.t.prognos if 0 < m <= 60),
                       default=(0, 0))
            if self.t.vader < 3 and regn[0] >= 40:
                delar.append(self.b.mall("start_regn", procent=regn[0], minuter=regn[1]))
        if minne:
            delar.append(minne)             # senaste racet har (minnet per bana)
        kat = {"vinst": "pole", "podium": "topp", "poang": "poang", "utanfor": "bak"}
        k = kat[self._kategori(pos)]
        if k == "bak" and langt_kvar(self.t.varv_totalt) and random.random() < 0.5:
            delar.append(self.b.mall("start_mal_bak_langt"))     # bara i langa race
        else:
            delar.append(self.b.mall("start_mal_" + k))
        delar.append(self.b.mall("start_varv1"))     # version al: overlev forsta varvet
        delar.append(self.b.mall("start_lycka"))
        return mening(*delar)

    def pass_slut(self):
        """Version aw: slutet pa traning och kval. Pole bara i passet som avgor griden, och
        \"as it stands\" sa lange nagon annan fortfarande kor."""
        jag, t = self.t.jag(), self.t
        if not jag or not jag.pos or t.ar_tidskorning():
            return None
        pos = jag.pos
        if t.sessionstyp in KVAL_DELAR:
            return self.b.mall("kval_del_slut", pos=pos)
        if t.sessionstyp not in KVAL_SLUT:
            return self.b.mall("traning_slut", pos=pos)
        if any(b.resultat == 2 and b.pos for i, b in enumerate(t.bilar) if i != t.spelare):
            return self.b.mall("kval_preliminart", pos=pos)
        if pos == 1:
            return self.b.mall("kval_pole")
        return self.b.mall("kval_bra" if pos <= 10 else "kval_bak", pos=pos)

    def basta_racevarv(self):
        """Version aw: (tid, varv) for racets basta varv, eller None om programmet inte vet.
        Startade programmet mitt i racet fylls varven i fran spelets Session History (loggen
        2026-12-22 20:34:48: "best lap on lap 54", men bara varv 54-57 var sedda)."""
        if not self.h.varv:
            return None
        forsta, sista = self.h.varv[0]["nr"], self.h.varv[-1]["nr"]
        dina = {nr: v for nr, v in (self.t._spelar_varv or {}).items() if nr <= sista}
        if forsta > 2 and not all(nr in dina for nr in range(2, forsta)):
            return None
        tider = {nr: ms / 1000 for nr, (ms, giltigt) in dina.items() if giltigt and 1 < nr < forsta}
        tider.update({v["nr"]: v["tid"] for v in self.h.varv if self.h.ren(v)})
        if not tider:
            return None
        nr = min(tider, key=tider.get)
        return tider[nr], nr

    def malgang(self):
        """Efter malgang: tonen beror pa placeringen. Glad pa podiet, mycket glad vid vinst."""
        jag = self.t.jag()
        if not jag or not jag.pos:
            return None
        kat = self._kategori(jag.pos)
        if kat == "poang" and jag.grid and jag.pos - jag.grid >= MALGANG_TAPP:
            kat = "poang_tapp"                # version ap: inte "nice job" efter P2 -> P5
        delar = [self.b.mall("malgang_" + kat, pos=jag.pos)]
        if jag.grid and jag.grid - jag.pos >= 2:
            delar.append(self.b.mall("malgang_upp", n=jag.grid - jag.pos))
        return mening(*delar) or self.b.mall("malgang", pos=jag.pos)

    def genomgang(self):
        """Kort genomgang efter racet: basta varv, depastopp och straff (spelets varden).
        Placering och vunna platser sags redan i malgangsrepliken."""
        jag = self.t.jag()
        if not self.t.ar_race() or not jag:
            return None
        delar = []
        basta = self.basta_racevarv()
        if basta:
            delar.append(self.b.mall("genomgang_basta", tid=varvtid(basta[0]), varv=basta[1]))
        if jag.stopp:
            stopp = "one stop" if jag.stopp == 1 else f"{jag.stopp} stops"
            delar.append(self.b.mall("genomgang_stopp", stopp=stopp))
        if jag.straff_sek:
            delar.append(self.b.mall("genomgang_straff", sek=jag.straff_sek))
        if not delar:
            return None
        return mening(self.b.mall("genomgang_intro"), *delar)

    # ---------- Depa ----------
    def pit_fonster(self):
        """Spelets eget depafonster (bara om det finns och inte passerats)."""
        jag = self.t.jag()
        if (self.t.ar_race() and self.t.pit_ideal and jag and self._session_ok()
                and self.t.pit_senast >= jag.varv):
            return self.b.mall("svar_pit_fonster", ideal=self.t.pit_ideal,
                               senast=self.t.pit_senast)
        return None

    def pit_nar(self):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        delar = [self.pit_fonster()]
        takt, s = self.h.slitage_takt(), self._slitage()
        if takt and s and max(s) < 70 and self._takt_trovardig(takt, max(s)):
            varv = max(1, round((70 - max(s)) / takt))
            delar.append(self.b.mall("svar_pit_uppskattning", varv=varv))
        return mening(*delar) or self.b.mall("svar_pit_for_tidigt")

    def vader_dack_lage(self):
        """Beraknat: hur dacken passar vadret just nu. None = inget att saga / okant.
        Obs: spelet anger vadret (himlen), inte hur blot banan ar. Darfor ar bara
        tydliga fall (kraftigt regn/storm pa slicks) en rekommendation. Latt regn
        och upptorkning ar fragor till foraren, inte beslut."""
        d, v = self.t.dacktyp, self.t.vader
        if d is None or v is None or not self._status_ok() or not self._session_ok():
            return None
        if d in TORRA:
            return {3: "slicks_lattregn", 4: "slicks_tungt", 5: "slicks_storm"}.get(v)
        if d == 7 and v == 5:
            return "inters_storm"           # fraga om greppet, han ser inte hur blot banan ar
        if d in VATA and v <= 1:
            regn_snart = any(0 < m <= 10 and (vv >= 3 or r >= 40)
                             for m, vv, r in self.t.prognos)
            if not regn_snart:
                return "vatt_torrt"
        return None

    def box_invandning(self):
        """Regelbaserat rad. Returnerar en invandning, eller None om stoppet ar rimligt."""
        s = self._slitage()
        if not self.t.ar_race() or not s:
            return None
        kvar = self.t.varv_kvar()
        if kvar is not None and kvar <= 1:
            return self.b.mall("svar_box_avrad_sista")
        if self.straff_kvar():
            return None                     # vi maste in for straffet anda
        skada = max((self._skador() or {}).values(), default=0)
        if self.t.sc_status in (1, 2) or self.vader_dack_lage() or skada >= 20:
            return None
        strategi = getattr(self, "strategi", None)
        if strategi and strategi.fonster():
            return strategi.for_tidigt(max(s))   # spelets fonster = din plan (version ah)
        w = max(s)
        if w >= 35:
            return None
        ater = None
        spelet = self.t.pit_ateranslut if self._session_ok() else 0
        egen = self.strategi.ateranslut() if getattr(self, "strategi", None) else None
        if egen is not None:
            # Version ah: spelets placering kontrolleras mot avstanden bakom (loggen
            # 2026-11-07: "P16", du kom ut P4). Skiljer de mycket galler var egen.
            pos = spelet if spelet and abs(spelet - egen) <= 3 else egen
            ater = self.b.mall("svar_ateranslut", pos=pos)
        return mening(self.b.mall("svar_box_avrad", slitage=round(w)), ater)

    def box_fraga(self):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        s = self._slitage()
        if not s:
            return None
        w = round(max(s))
        kvar = self.t.varv_kvar()
        if kvar is not None and kvar <= 1:
            return self.b.mall("svar_box_avrad_sista")
        straff = self.straff_kvar()
        if straff:
            return self.b.mall("svar_box_fraga_straff", straff=straff)
        lage = self.vader_dack_lage()
        if lage in ("slicks_tungt", "slicks_storm"):
            return self.b.mall("svar_box_fraga_vader")
        if lage == "slicks_lattregn":
            return self.b.mall("svar_box_fraga_lattregn")
        if lage == "inters_storm":
            return self.b.mall("svar_box_fraga_inters_storm")
        if lage == "vatt_torrt":
            return self.b.mall("svar_box_fraga_torkar")
        skador = self._skador() or {}
        vinge = max(skador.get("front left wing", 0), skador.get("front right wing", 0))
        if vinge >= 20 and not vinge_lonar(vinge, kvar):
            return self.b.mall("svar_box_fraga_vinge_sent", kvar=kvar)    # version ak
        if vinge >= 20:
            return self.b.mall("svar_box_fraga_vinge", procent=vinge)
        ovrigt = max(((skador.get(d, 0), d) for d in ("floor", "diffuser", "sidepod")),
                     default=(0, None))
        if ovrigt[0] >= 20 and w < 65 and self.t.sc_status not in (1, 2):
            return self.b.mall("svar_box_fraga_ej_fixbar", **{"del": ovrigt[1],
                                                              "procent": ovrigt[0]})
        strategi = getattr(self, "strategi", None)
        if strategi and strategi.fonster() and self.t.sc_status not in (1, 2):
            svar = strategi.box_svar()        # spelets fonster = din plan (version ah)
            if svar:
                return svar
        if self.box_invandning():
            return self.b.mall("svar_box_fraga_nej", slitage=w)
        if self.t.sc_status in (1, 2) and w >= 25:
            return self.b.mall("svar_box_fraga_sc", slitage=w)
        if w >= 65:
            return self.b.mall("svar_box_fraga_ja", slitage=w)
        return self.b.mall("svar_box_fraga_kanske", slitage=w)
