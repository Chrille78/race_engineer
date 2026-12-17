# Rivalerna (fas 2 steg 4): bilen framfor och bakom. Depastopp, vilka dack de kommer ut
# pa, var de hamnar och undercut-hot. Bara spelets varden (LapData och CarStatus).

from telemetri import DACK_EN

VERSION = "2026-12-17 av"   # visas vid start, sa att man ser om filen ar bytt

UT_VANTA = 3.0        # sek efter rivalens utfart innan placeringen sags (faltet satter sig)
UNDERCUT_SEK = 0.8    # sek/varv snabbare pa nya dack = undercut-hot
NYA_DACK = 1          # m_tyresAgeLaps hogst sa har efter utfarten = nya dack
TAKTIK_VARV = 5       # version al: sa manga varv aldre dack (samma blandning) = taktik
MJUKARE = {16: 0, 17: 1, 18: 2}   # spelets visuella blandning: soft, medium, hard
TAPPAR_SEK = 0.15     # version am: senaste varvet sa mycket langsammare an de tva innan = tappar


def alder_text(varv):
    """0 -> 'brand new', 1 -> '1 lap old', 7 -> '7 laps old' (m_tyresAgeLaps)."""
    if varv == 0:
        return "brand new"
    return f"{varv} lap old" if varv == 1 else f"{varv} laps old"


class Rivaler:
    def __init__(self, plan):
        self.p, self.t, self.r, self.b, self.radio = plan, plan.t, plan.r, plan.b, plan.radio
        self.nollstall()

    def nollstall(self):
        self.grannar = {}          # bil -> "fram"/"bak" (senaste tick)
        self.pit_forra = {}        # bil -> pit-status senaste tick
        self.bevakar = {}          # bil -> stoppet vi foljer

    def flashback(self):
        self.bevakar = {}
        self.pit_forra = {}

    # ---------- Varje tick (race, inte under starten eller nar du sjalv ar i depan) ----------
    def tick(self, nu):
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or not jag.pos or not t.farsk(2):
            return
        for i, b in enumerate(t.bilar):
            if i == t.spelare or b.resultat != 2:
                continue
            forra = self.pit_forra.get(i)
            self.pit_forra[i] = b.pit
            if forra == 0 and b.pit:
                self._in(i, nu)
            elif forra and not b.pit and i in self.bevakar:
                w = self.bevakar[i]
                w["ut_tid"], w["varv_ut"] = nu, b.varv
        self._utfart(nu)
        self._undercut()
        self.grannar = {}
        for sida, pos in (("fram", jag.pos - 1), ("bak", jag.pos + 1)):
            i = t.bil_pa_position(pos) if pos >= 1 else None
            if i is not None and not t.bilar[i].pit:
                self.grannar[i] = sida

    def _in(self, i, nu):
        sida = self.grannar.get(i)
        if not sida:
            return
        jag = self.t.jag()
        self.bevakar[i] = {"sida": sida, "ut_tid": None, "ut_sagt": False, "varv_ut": None,
                           "bakom": None, "jag_stopp": jag.stopp, "klar": False}
        namn = self.r.namn(i, sida)
        if sida == "fram":
            text = self.b.mall("rival_in_fram", namn=namn)
            if self.p.samtal.box_varv is None and not self.t.i_depan():
                text = f"{text} {self.b.mall('rival_in_fram_push')}"
        else:
            text = self.b.mall("rival_in_bak", namn=namn)
        efter = None
        if sida == "bak" and self.p.taktik.ska_tacka(i):     # foljdfraga: tacka honom?
            efter = self.p.samtal.bunden(lambda spelad: spelad and self.p.taktik.fraga_tacka(i))
        self.radio.sag(text, 3, amne="rival_depa", livstid=10, efter=efter)

    def _utfart(self, nu):
        t, jag = self.t, self.t.jag()
        for i, w in self.bevakar.items():
            if w["ut_sagt"] or w["ut_tid"] is None or nu - w["ut_tid"] < UT_VANTA:
                continue
            w["ut_sagt"] = True
            b = t.bilar[i]
            if not b.pos or b.resultat != 2:
                continue
            w["bakom"] = b.pos > jag.pos
            namn = self.r.namn(i, w["sida"])
            dack = (DACK_EN.get(b.dacktyp) if b.dackalder is not None and b.dackalder <= NYA_DACK
                    and self.r._status_ok() else None)
            kod = "rival_ut_bakom" if w["bakom"] else "rival_ut_framfor"
            if dack:
                text = self.b.mall(kod + "_dack", namn=namn, dack=dack, pos=b.pos)
            else:
                text = self.b.mall(kod, namn=namn, pos=b.pos)
            w["dack"] = dack
            self.radio.sag(text, 3, amne="rival_depa", livstid=10)

    def _undercut(self):
        """Rivalen kom ut bakom dig och ar efter sitt utvarv klart snabbare: undercut-hot.
        Avgors en gang per stopp, pa rivalens forsta hela varv efter utvarvet."""
        t, jag = self.t, self.t.jag()
        for i, w in list(self.bevakar.items()):
            if w["klar"] or not w["ut_sagt"]:
                continue
            b = t.bilar[i]
            if w["varv_ut"] is None or b.varv < w["varv_ut"] + 2:
                continue                        # utvarvet ar inte ett rattvist varv
            w["klar"] = True
            if not w["bakom"] or jag.stopp != w["jag_stopp"] or b.pit:
                continue                        # du har ocksa stannat, eller han ar framfor
            if not b.sista_ms or not jag.sista_ms or jag.ogiltig:
                continue
            diff = (jag.sista_ms - b.sista_ms) / 1000
            if diff < UNDERCUT_SEK:
                continue
            namn = self.r.namn(i, "bak")
            kod = "rival_undercut_dack" if w.get("dack") else "rival_undercut"
            text = self.b.mall(kod, namn=namn, tid=f"{diff:.1f}", dack=w.get("dack"))
            self.radio.sag(text, 3, amne="rival_undercut", livstid=15)

    # ---------- Fragor och rutin ----------
    def dack_text(self, idx, sida, bara_notabelt=False):
        """'Norris is on 14-lap-old mediums, ours have done 5.' Bara spelets varden.
        bara_notabelt: bara om dacken skiljer sig (annan blandning eller 5+ varv)."""
        t = self.t
        if idx is None or not self.r._status_ok():
            return None
        b = t.bilar[idx]
        dack = DACK_EN.get(b.dacktyp)
        if not dack or b.dackalder is None:
            return None
        egen = t.dackalder
        if bara_notabelt:
            if egen is None or t.dacktyp is None:
                return None
            if b.dacktyp == t.dacktyp and abs(b.dackalder - egen) < 5:
                return None
        namn = self.r.namn(idx, sida)
        if egen is None or t.dacktyp not in DACK_EN:
            return self.b.mall("rival_dack", namn=namn, dack=dack, alder=alder_text(b.dackalder))
        return self.b.mall("rival_dack_jamfor", namn=namn, dack=dack,
                           alder=alder_text(b.dackalder), egen=alder_text(egen),
                           egen_dack=DACK_EN[t.dacktyp])

    def svar_dack(self, sida):
        f = self.t.fram() if sida == "fram" else self.t.bak()
        return self.dack_text(f[0] if f else None, sida)

    def _varvtider(self, idx):
        """Version am: bilens senaste varvtider (spelets tid per varv), sparade efter hand."""
        minne = self.__dict__.setdefault("_tider", {})
        s = self.t.sektorer.get(idx) if hasattr(self.t, "sektorer") else None
        lista = minne.setdefault(idx, [])
        if s and s.get("tid") and (not lista or lista[-1][0] != s["varv"]):
            lista.append((s["varv"], s["tid"]))
            del lista[:-4]
        return [t for _, t in lista]

    def tappar(self, idx):
        """True om bilen tappar fart (senaste varvet minst TAPPAR_SEK langsammare an
        snittet av de tva fore), False om inte, None om for fa varv."""
        tider = self._varvtider(idx)
        if len(tider) < 3:
            return None
        return tider[-1] - (tider[-2] + tider[-3]) / 2 >= TAPPAR_SEK

    def taktik_text(self, idx, sida):
        """Version al: dackskillnaden som taktik, utan siffror (du kor). 'He's on older
        tyres, he'll fade. Be patient.' None om dacken inte skiljer sig nog."""
        t = self.t
        if idx is None or not self.r._status_ok() or t.dacktyp is None or t.dackalder is None:
            return None
        b = t.bilar[idx]
        if b.dacktyp not in DACK_EN or b.dackalder is None:
            return None
        namn = self.r.namn(idx, sida)
        if b.dacktyp == t.dacktyp:
            skillnad = b.dackalder - t.dackalder        # + = hans dack ar aldre
            if abs(skillnad) < TAKTIK_VARV:
                return None
            kod = f"rival_taktik_{sida}_{'aldre' if skillnad > 0 else 'nyare'}"
            if skillnad > 0 and not self.tappar(idx):
                # Version am: "he'll fade" bara om hans varvtider faktiskt sjunker
                return self.b.mall(f"rival_taktik_{sida}_aldre_haller", namn=namn)
            return self.b.mall(kod, namn=namn)
        han, vi = MJUKARE.get(b.dacktyp), MJUKARE.get(t.dacktyp)
        if han is None or vi is None:
            return None
        kod = f"rival_taktik_{sida}_{'mjukare' if han < vi else 'hardare'}"
        if han < vi and not self.tappar(idx):
            kod = f"rival_taktik_{sida}_blandning"      # version am: ingen gissning
        return self.b.mall(kod, namn=namn, dack=DACK_EN[b.dacktyp])

    def kandidat(self):
        """Rutinradion: dackskillnad mot bilen framfor/bakom (inom 3 s) som taktik i ord
        (version al). Fragar du far du varven (dack_text). (poang, nyckel, text)"""
        for sida, info in (("fram", self.r.fram_info()), ("bak", self.r.bak_info())):
            if not info or info["gap"] > 3.0:
                continue
            so = getattr(self.p, "stallorder", None)
            if sida == "fram" and so and so.skyddad(info["idx"]):
                continue    # version av: ingen "attack early" efter "hold positions" (21:00:17)
            text = self.taktik_text(info["idx"], sida)
            if text:
                b = self.t.bilar[info["idx"]]
                return 60, (info["idx"], b.dacktyp, b.dackalder // 5), text
        return None
