# Taktik i racet. Bara spelets varden (LapData), beraknade varden sags som uppskattning.
#   * Trafik framfor: varvade bilar som ligger nagra sekunder framfor dig pa banan.
#   * Depaforlust (beraknad): in- och utvarvet mot dina rena varv fore stoppet.
#   * Virtuell placering (beraknad): bilar framfor som inte stannat och vars forsprang
#     ar mindre an depaforlusten hamnar bakom dig nar de stannar.
#   * Vi hinner ikapp (beraknat): avstandet och hur fort det minskar per varv.
#   * Tack bilen bakom: den stannar och du har inte, fraga om box nasta varv.

import math
import time

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

TRAFIK_FRAN, TRAFIK_TILL = 2.0, 6.0   # sek framfor dig pa banan
TRAFIK_NARA = 0.5         # version au: narmare an TRAFIK_FRAN (men inte bredvid) = "right in front"
TRAFIK_PAUS = 10          # sek mellan trafikanropen (version au: 45 -> 10)
TRAFIK_GLOM = 20.0        # version av: sek framfor (eller inte langre varvad): bilen far namnas igen
TRAFIK_TAG = 3            # version aw: sa manga varvade bilar inom TRAFIK_GLOM = ett tag
VIRTUELL_PAUS = 180       # sek mellan anropen om virtuell placering
IKAPP_MIN_TAKT = 0.1      # sek per varv: minsta narmande som raknas
IKAPP_PAUS = 240          # sek mellan prognoserna (om inget andrats)
TACK_GAP = 3.0            # sek: bilen bakom sa nara nar den stannar = tack
TACK_MIN_KVAR = 5         # varv kvar: farre an sa = ingen tackning
FORLUST_MIN, FORLUST_MAX = 10.0, 45.0   # rimlig depaforlust (sek), annars kastas matningen


class Taktik:
    def __init__(self, plan, minne):
        self.p, self.t, self.h, self.b, self.r = plan, plan.t, plan.h, plan.b, plan.r
        self.radio, self.samtal, self.minne = plan.radio, plan.samtal, minne
        self.nollstall()

    def nollstall(self):
        self.trafik_sagt = 0.0
        self.trafik_bilar = {}         # version av: bil -> {"langt", "nara"} som redan sagts
        self.trafik_tag = False        # version aw: taget ar namnt, bara "right in front" nu
        self.forlust = None            # beraknad depaforlust detta race (s)
        self.virtuell_sagt = (None, 0.0)
        self.ikapp_sagt = {}           # bil -> (varv kvar nar vi nar honom, tid)
        self.tackt = set()             # bilar vi fragat om att tacka

    def flashback(self):
        pass

    def _kor(self):
        t, jag = self.t, self.t.jag()
        return (t.ar_race() and jag is not None and jag.resultat == 2 and t.farsk(2)
                and not t.i_depan() and t.sc_status == 0)

    # ---------- Varje tick ----------
    def tick(self, nu):
        if not self._kor():
            return
        self._trafik(nu)

    def _trafik(self, nu):
        t, jag = self.t, self.t.jag()
        if nu - self.trafik_sagt < TRAFIK_PAUS or not t.banlangd or t.fart < 80:
            return
        fart = t.fart / 3.6
        bilar, bort, rad = [], [], 0
        for i, b in enumerate(t.bilar):
            if i == t.spelare or b.resultat != 2 or not b.pos or b.pos <= jag.pos:
                continue
            framfor = (b.distans - jag.distans) % t.banlangd      # meter framfor pa banan
            if jag.total - b.total < t.banlangd * 0.5:
                self.trafik_bilar.pop(i, None)
                continue                         # inte ett varv efter: inte varvad
            sek = framfor / fart
            if sek > TRAFIK_GLOM:
                self.trafik_bilar.pop(i, None)   # forbi eller langt bort: far namnas igen
            elif not b.pit:
                rad += 1                         # version aw: varvade bilar pa rad framfor
            if sek > TRAFIK_TILL + 2:
                continue
            # Version av: varje bil en gang ("traffic coming"), och en gang till nar han ar
            # precis framfor. Forut en gang per varv: Hulkenberg fem ganger pa 5 min nar
            # avstandet stod still kring 6 s (loggen 2026-12-17 19:16-19:21).
            sort = "nara" if sek < TRAFIK_FRAN else "langt"
            if b.pit:
                bort.append(f"{self.r.namn(i, 'fram')} {sek:.1f} s i depan")
            elif sort in self.trafik_bilar.get(i, ()):
                bort.append(f"{self.r.namn(i, 'fram')} {sek:.1f} s redan sagd")
            elif sort == "langt" and self.trafik_tag:
                bort.append(f"{self.r.namn(i, 'fram')} {sek:.1f} s i taget")
            elif TRAFIK_NARA <= sek <= TRAFIK_TILL:
                bilar.append((sek, i))
        if not rad:
            self.trafik_tag = False              # taget ar passerat
        if not bilar:
            return
        bilar.sort()
        namn = [self.r.namn(i, "fram") for _, i in bilar[:2]]
        sek, tag = round(bilar[0][0]), False
        if bilar[0][0] < TRAFIK_FRAN:
            # Version au: en varvad bil som redan ar nara och inte varnats (loggen 2026-12-09
            # 17:55:29: "you didn't warn me about Hadjar")
            bilar = bilar[:1]
            text = self.b.mall("trafik_nara", namn=namn[0])
        elif rad >= TRAFIK_TAG:
            # Version aw: manga pa rad: taget en gang, sedan bara "right in front" (loggen
            # 2026-12-22 20:26-20:34: 16 anrop pa 8 minuter)
            tag, namn = True, namn[:1]
            text = self.b.mall("trafik_tag", namn=namn[0], sek=sek)
        elif len(namn) == 1:
            text = self.b.mall("trafik_en", namn=namn[0], sek=sek)
        else:
            text = self.b.mall("trafik_tva", namn=namn[0], namn2=namn[1], sek=sek)
        if bort:
            print(f"  [trafik] valde {', '.join(namn[:len(bilar[:2])])}, inte: {'; '.join(bort)}")
        nycklar = [(i, "nara" if s < TRAFIK_FRAN else "langt") for s, i in bilar[:2]]

        def efter(spelad):
            if not spelad:                    # tystad (PTT, paus): far sagas igen
                self.trafik_sagt = 0.0
                if tag:
                    self.trafik_tag = False
                for i, sort in nycklar:
                    self.trafik_bilar.get(i, set()).discard(sort)
        if self.radio.sag(text, 3, amne="trafik", livstid=4, efter=self.samtal.bunden(efter)):
            self.trafik_sagt = nu
            self.trafik_tag = self.trafik_tag or tag
            for i, sort in nycklar:
                self.trafik_bilar.setdefault(i, set()).add(sort)

    def ska_tacka(self, i):
        """Bilen bakom (bil i, nara) har just svangt in: ar det lage att fraga om tackning?
        Torrt, tillrackligt manga varv kvar, ingen box bestamd, samma antal stopp."""
        t, jag, s = self.t, self.t.jag(), self.samtal
        bak = t.bak()
        if not self._kor() or i in self.tackt or not bak or bak[0] != i or bak[1] > TACK_GAP:
            return False
        kvar = t.varv_kvar()
        return not (kvar is None or kvar < TACK_MIN_KVAR or s.box_varv is not None
                    or t.bilar[i].stopp != jag.stopp or self.r.vader_dack_lage()
                    or (t.vader or 0) >= 3)

    def fraga_tacka(self, i):
        """Foljdfragan efter "Russell is in": box nasta varv for att tacka?"""
        s = self.samtal
        if i in self.tackt or s.box_varv is not None:
            return
        self.tackt.add(i)
        s.stall_fraga("fraga_tacka", {"ja": s.planera_box,
                                      "nej": lambda: self.b.mall("svar_stanna_ute")}, prio=2)

    # ---------- Varvet klart ----------
    def varv_klart(self, v):
        """Mat depaforlusten (beraknat) nar forsta varvet efter ett stopp ar klart:
        varven med depa (in- och utvarv) mot snittet av dina rena varv fore stoppet."""
        if not self.t.ar_race() or v["pit"] or v["sc"]:
            return
        varv = self.h.varv
        if not varv or varv[-1] is not v:
            return
        run = []
        for x in reversed(varv[:-1]):
            if not x["pit"]:
                break
            run.append(x)
        if not run or any(x["sc"] for x in run):
            return
        fore = [x["tid"] for x in varv[:len(varv) - 1 - len(run)] if self.h.ren(x)][-5:]
        if len(fore) < 3:
            return
        median = sorted(fore)[len(fore) // 2]
        forlust = sum(x["tid"] for x in run) - len(run) * median
        if FORLUST_MIN <= forlust <= FORLUST_MAX:
            self.forlust = forlust
            print(f"  [taktik] depaforlust (beraknad) {forlust:.1f} s")

    def depaforlust(self):
        if self.forlust:
            return self.forlust
        return self.minne.depaforlust(self.t.bana) if self.minne else None

    # ---------- Virtuell placering ----------
    def virtuell(self):
        """Beraknat: din placering nar alla har gjort lika manga stopp som du.
        None om det inte skiljer eller om underlaget saknas."""
        t, jag = self.t, self.t.jag()
        if not self._kor() or not jag.stopp or self.r.vader_dack_lage() or (t.vader or 0) >= 3:
            return None
        forlust = self.depaforlust()
        if not forlust:
            return None
        hamnar_bakom = 0
        for i, b in enumerate(t.bilar):
            if i == t.spelare or b.resultat != 2 or not b.pos or b.pos >= jag.pos:
                continue
            if b.stopp >= jag.stopp or b.pit:
                continue
            forsprang = (jag.delta_ledare_ms - b.delta_ledare_ms) / 1000
            if 0 < forsprang < forlust:
                hamnar_bakom += 1
        return jag.pos - hamnar_bakom if hamnar_bakom else None

    def virtuell_kandidat(self, nu):
        v = self.virtuell()
        forra, tid = self.virtuell_sagt
        if not v or (v == forra and nu - tid < VIRTUELL_PAUS * 2) or nu - tid < VIRTUELL_PAUS:
            return None
        text = self.b.mall("virtuell_placering", pos=v)
        return (55, v, text) if text else None

    def sagt_virtuell(self, v, nu):
        self.virtuell_sagt = (v, nu)

    def svar_virtuell(self):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        v = self.virtuell()
        if v:
            return self.b.mall("virtuell_placering", pos=v)
        jag = self.t.jag()
        if jag and not jag.stopp:
            return self.b.mall("svar_virtuell_inget_stopp")
        return self.b.mall("svar_virtuell_samma", pos=jag.pos if jag else 0)

    # ---------- Vi hinner ikapp ----------
    def ikapp(self):
        """Beraknat: {'idx','gap','takt','varv_kvar_da'} for bilen framfor, eller None.
        varv_kvar_da: hur manga varv som ar kvar nar vi ar ikapp (negativt = vi hinner inte,
        'kort' i sek = hur mycket vi ligger efter vid flaggan)."""
        t = self.t
        f = self.r.fram_info()
        kvar = t.varv_kvar()
        if not f or f["trend"] is None or kvar is None or kvar < 2:
            return None
        takt = -f["trend"]
        if takt < IKAPP_MIN_TAKT:
            return None
        varv_till = f["gap"] / takt
        andel = self.t.jag().distans / t.banlangd if t.banlangd else 0
        kvar_nu = kvar - andel
        if varv_till <= kvar_nu:
            return {"idx": f["idx"], "gap": f["gap"], "takt": takt,
                    "varv_kvar_da": max(0, math.floor(kvar_nu - varv_till)), "kort": None}
        return {"idx": f["idx"], "gap": f["gap"], "takt": takt, "varv_kvar_da": None,
                "kort": round(f["gap"] - takt * kvar_nu, 1)}

    def ikapp_text(self, info=None, fraga=False):
        info = info or self.ikapp()
        if not info:
            return self.b.mall("svar_ikapp_inget") if fraga else None
        namn = self.r.namn(info["idx"], "fram")
        if info["varv_kvar_da"] is not None:
            if info["varv_kvar_da"] == 0:
                return self.b.mall("ikapp_sista_varvet", namn=namn)
            n = info["varv_kvar_da"]
            return self.b.mall("ikapp_hinner", namn=namn, varv="one lap" if n == 1 else f"{n} laps")
        return self.b.mall("ikapp_inte", namn=namn, sek=f"{info['kort']:.1f}")

    def ikapp_kandidat(self, nu):
        info = self.ikapp()
        if not info or info["varv_kvar_da"] is None:
            return None
        forra = self.ikapp_sagt.get(info["idx"])
        nyckel = (info["idx"], info["varv_kvar_da"])
        if forra and abs(forra[0] - info["varv_kvar_da"]) < 2 and nu - forra[1] < IKAPP_PAUS:
            return None
        text = self.ikapp_text(info)
        return (65, nyckel, text) if text else None

    def sagt_ikapp(self, nyckel, nu):
        self.ikapp_sagt[nyckel[0]] = (nyckel[1], nu)
