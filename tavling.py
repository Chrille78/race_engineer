# Tavlingshandelser - straff, track limits, varningar och kollisioner (fas 2, steg 1).
#
# Kallor (EA:s spec v1.2 for 2026 Season Pack):
#   PENA        penaltyType, infringementType, vehicleIdx ... (vad som hant och varfor)
#   COLL        vehicle1Idx, vehicle2Idx, severity (0 lag, 1 medel, 2 hog)
#   DTSV / SGSV drive-through / stop-go avtjanat
#   LapData     m_penalties, m_totalWarnings, m_cornerCuttingWarnings, obetalda DT/SG
#
# Ingenjoren hittar aldrig pa: sekunder och antal kommer fran LapData-raknarna, aldrig
# fran PENA:s 'time' (oklart definierat i specen). Saknas raknaren sags inget tal.
# Spelmekanik (flashback, aterstallning till banan, retry) namns aldrig.
#
# Allt kors i huvudtraden (anropas fran Motor och Radioplan).

import time

VERSION = "2026-12-09 au"   # visas vid start, sa att man ser om filen ar bytt

PAR_SEK = 2.0          # sa lange en straffhandelse vantar pa sin raknare i LapData
KONTAKT_VANTA = 1.5    # sek innan en kontakt sags (skadeanropet hinner komma forst)
KONTAKT_PAUS = 20      # sek mellan kontaktrepliker
KONTAKT_MAX = 5        # aldre kontakt ar inaktuell
DOMAR_VANTA = 20       # sek efter en kontakt: inget straff for dig -> "we'll ask the stewards"
DOMAR_GRAD = 2         # bara harda kontakter tas till domarna, en gang per forare (version ah)
KOLLISION = (3, 4)     # brott: causing a collision
MAX_VANTA = 90         # straff som skjutits upp (start, depa) langre an sa har slangs
RIVAL_MAX = 20         # straff for bilen framfor/bakom ar inaktuellt efter sa har lange
AVTJANAT_MAX = 60
STRUKET_BEKRAFTA = 2.5 # sek: traning/time trial, spelets flagga for pagaende varv maste bekrafta
MOT_MIG_VANTA = 2.0    # sek: "not your fault" vantar, du kan ha fatt ett eget straff for samma
SAMMA_STALLE = 150     # meter: track limits sa nara en tidigare = samma stalle (beraknat)
EGEN_LIVSTID = 40      # version as: sek ett eget straff/varning far vanta i kon (fragor och svar fore)
EGEN_SKULD_SEK = 60    # version as: eget kollisionsstraff med samma bil sa nyss -> inga "stewards"
ANDRAS_MAX = 300       # version as: sek, "does he get a penalty?" galler kontakter och straff sa nyss
VAGG = 30              # infringement 30: lap invalidated wall riding (inte track limits)

# Infringement types (appendix i specen) -> orsak i repliken
ORSAK_EN = {
    0: "blocking", 1: "driving the wrong way", 2: "reversing off the start line",
    3: "causing a collision", 4: "causing a collision",
    5: "not giving the place back", 6: "not giving the places back",
    7: "gaining an advantage off track", 8: "overtaking off track", 9: "overtaking off track",
    10: "crossing the pit exit line", 11: "ignoring blue flags", 12: "ignoring yellow flags",
    17: "speeding in the pit lane", 20: "too many penalties", 21: "repeated warnings",
    25: "track limits", 26: "track limits", 27: "track limits", 28: "track limits",
    29: "track limits", 33: "blocking the pit lane", 34: "a jump start",
    35: "hitting the safety car", 36: "overtaking under the safety car",
    37: "going too fast behind the safety car",
    38: "going too fast under the virtual safety car",
    39: "going too slow on the formation lap", 43: "falling too far behind the safety car",
    45: "an unserved stop-go", 46: "an unserved drive-through", 52: "gaining an advantage",
}
BANAN = {7, 25, 26, 27, 28, 29}        # track limits / corner cutting
# Spelmekanik som aldrig namns: flashback, aterstallning, liga, retry, "attribute"
TYSTA_BROTT = {31, 32, 50, 51, 54}
STRUKET = {10: "varv_struket", 11: "varv_struket_nasta", 14: "varv_struket_forra",
           12: "varv_struket", 13: "varv_struket_nasta", 15: "varv_struket_forra"}  # "without reason"
STRUKET_BROTT = BANAN | {30}             # track limits, corner cutting och wall riding
STRAFF_NAMN = {"dt": "drive-through", "sg": "stop-go"}


class Tavling:
    def __init__(self, plan):
        self.p = plan
        self.t, self.b, self.r = plan.t, plan.b, plan.r
        self.radio, self.samtal = plan.radio, plan.samtal
        self.nollstall()

    def nollstall(self):
        self.straff = []           # PENA att saga: {"tid", "d", "sida"}
        self.eget_kollstraff = self.annans_kollstraff = 0.0
        self.eget_koll_annan = None   # bilen i ditt senaste kollisionsstraff
        self.eget_koll_typ = None     # version as: 5 = varning, annars straff
        self.andras_straff = {}       # version as: bil -> (tid, typ, brott), spelets PENA
        self.senaste_kontakt_annan = None   # version as: (tid, bil) for "does he get a penalty?"
        self.vagg_tid = -1e9          # version as: senaste varv som strukits for vaggen
        self.struket_brott = {}       # version as: varv -> brott (30 = vaggen)
        self.banan_platser = []       # m pa varvet for dina track limits i passet
        self.struket_varv = {}        # traning/time trial: varv -> tidigare track limits dar
        self.domare_namnda = set()    # forare vars kontakt redan tagits till domarna
        self.stor_kontakt = None      # {"tid", "pos"}: senaste harda kontakt (lagesrapporten)
        self.stor_kontakt_tid = -1e9
        self.senaste_kontakt_tid = -1e9   # version aj: alla kontakter, aven latta
        self.domar_koll = None     # kontakt som kanske ska till domarna
        self.raknare = []          # okade raknare i LapData: {"tid", "bil", "falt", "fran", "till"}
        self.kontakt = None        # {"tid", "annan", "grad"}
        self.kontakt_sagd = 0.0
        self.avtjanat = None       # (dt/sg, tid)
        self._skamt_sagt = False   # version al: ett internt skamt om en kurva per pass
        self._struket_skamt = {}   # varv -> skamtet (time trial, sags med varvtiden)

    def flashback(self):
        """Allt vantande kan vara ogjort efter en flashback."""
        self.straff, self.raknare, self.kontakt, self.avtjanat = [], [], None, None
        self.domar_koll = None

    # ---------- In (fran Motor) ----------
    def handelse(self, typ, d):
        nu = time.time()
        if typ == "straff_raknare":
            self.raknare.append(dict(d, tid=nu))
        elif typ == "straff":
            self._straff(d, nu)
        elif typ == "kollision":
            self._kollision(d, nu)
        elif typ == "straff_avtjanat":
            self.avtjanat = (d, nu)

    def _straff(self, d, nu):
        t, jag = self.t, self.t.jag()
        if d["brott"] in TYSTA_BROTT or not jag:
            return
        if d["bil"] != t.spelare and d["typ"] in (0, 1, 4, 5):
            self.andras_straff[d["bil"]] = (nu, d["typ"], d["brott"])
        if d["bil"] == t.spelare:
            if d["brott"] in KOLLISION:
                self.eget_kollstraff = nu
                self.eget_koll_annan = d["annan"]
                self.eget_koll_typ = d["typ"]
            if d["typ"] in STRUKET and d["brott"] == VAGG:
                self.vagg_tid = nu
            if d["typ"] in STRUKET and t.ar_tidskorning():
                fokus = getattr(self.p, "fokus", None)    # version au: hjalplaget
                if fokus:
                    fokus.struket(d.get("distans"), d["brott"])
            post = {"tid": nu, "d": d, "sida": None}
            if self._raknas_som_banan(d) and d["brott"] != VAGG:
                # Version as: vaggen ar inte track limits och inte "samma kurva igen"
                post["samma"] = self._samma_stalle(d.get("distans"))
                post["skamt"] = self._kurv_skamt(d.get("distans"))
            self.straff.append(post)
            return
        if d["annan"] == t.spelare and d["brott"] in KOLLISION and t.stallkamrat(d["bil"]):
            return                            # stallkamraten: tas internt efter racet
        if (t.ar_race() and d["annan"] == t.spelare and d["brott"] in KOLLISION
                and d["typ"] in (0, 1, 4, 5) and d["bil"] < len(t.bilar)):
            self.annans_kollstraff = nu       # den andra foraren fick skulden
            self.straff.append({"tid": nu, "d": d, "sida": "mot_mig"})
            return
        if not t.ar_race() or d["typ"] not in (0, 1, 4) or d["bil"] >= len(t.bilar):
            return
        pos = t.bilar[d["bil"]].pos
        sida = "fram" if pos == jag.pos - 1 else ("bak" if pos == jag.pos + 1 else None)
        if pos and jag.pos and sida:
            self.straff.append({"tid": nu, "d": d, "sida": sida})

    def _kollision(self, d, nu):
        self.senaste_kontakt_tid = nu         # version aj: bilfragan vantar efter denna
        self.senaste_kontakt_annan = (nu, d["annan"])
        if d["grad"] < 1 or nu - self.kontakt_sagd < KONTAKT_PAUS:
            return
        if self.p.startfas(nu) or self.t.i_depan():
            return                          # inaktuellt nar starten/stoppet ar over
        self.kontakt = {"tid": nu, "annan": d["annan"], "grad": d["grad"]}
        jag = self.t.jag()
        if d["grad"] >= 2 and jag and jag.pos:
            pos = self.p.stabil_pos or jag.pos
            if self.stor_kontakt and nu - self.stor_kontakt["tid"] < 10:
                pos = self.stor_kontakt["pos"]       # samma incident
            self.stor_kontakt, self.stor_kontakt_tid = {"tid": nu, "pos": pos}, nu

    # ---------- Ut (fran Radioplan.tick, inte under starten eller i depan) ----------
    def tick(self, nu):
        if self.p.depa_ut_tid is not None:
            return                          # "Good stop ..." forst
        self._kontakt_koll(nu)
        self._domar_koll(nu)
        self._avtjanat_koll(nu)
        klara, prio = [], 4
        par = self._parning()
        if any(self._behover(s) and id(s) not in par and nu - s["tid"] < PAR_SEK
               for s in self.straff):
            return                          # allt pa en gang nar raknarna kommit
        if any(s["sida"] == "mot_mig" and nu - s["tid"] < MOT_MIG_VANTA for s in self.straff):
            return                          # kanske fick du ocksa ett straff for samma kontakt
        for s in list(self.straff):
            v = self._struket_vantar(s, nu)
            if v == "vanta":
                return
            if v == "slang":
                self.straff.remove(s)
        rivaler = []                        # version am: andras straff efter dina
        banan = []                          # track limits-varningar: en rad for alla
        egna = False                        # version as: ditt eget straff finns med
        self._banan_samma = [0]
        for s in list(self.straff):
            gammal = nu - s["tid"] > (RIVAL_MAX if s["sida"] else MAX_VANTA)
            r = par.get(id(s))
            self.straff.remove(s)
            if r:
                self.raknare.remove(r)
            if gammal:
                continue
            if self._behover(s) == "cc_varningar":
                banan.append(r)
                self._banan_samma.append(s.get("samma", 0))
                continue
            text, p = self._text(s, r)
            if text:
                egna = egna or not s["sida"]
                if s["sida"] == "mot_mig":
                    rivaler.append(text)        # version am: din egen forst, "as well" efter
                else:
                    klara.append(text)
                prio = min(prio, p)
        if banan:
            kanda = [r for r in banan if r]
            r = max(kanda, key=lambda x: x["till"]) if kanda else None
            # Version aq: varningen forst, sedan straffet den gav (loggen 2026-11-28 19:21:03:
            # "2 second penalty ... That's warning number 3")
            klara[:0] = [self.b.mall("varning_banan", n=r["till"]) if r
                         else self.b.mall("varning_banan_utan_antal"),
                         self._samma_text(max(self._banan_samma))]
            prio = min(prio, 3)
        egna = egna or bool(banan)
        klara += rivaler
        self.raknare = [r for r in self.raknare if nu - r["tid"] <= MAX_VANTA]
        if klara:
            # Version as: egna straff och varningar kastas inte av radioknappen och far vanta
            # langre (loggen 2026-12-03 18:45:07: varningen hordes aldrig)
            self.radio.sag(" ".join(k for k in klara if k), prio, amne="straff",
                           livstid=EGEN_LIVSTID if egna else 20, ptt_kvar=egna)

    def _parning(self):
        """Varje straffhandelse far en egen okning i raknaren (i tur och ordning).
        Tva varningar i samma sekund ska inte dela pa samma okning."""
        par, tagna = {}, set()
        for s in self.straff:
            falt = self._behover(s)
            if not falt:
                continue
            for r in self.raknare:
                if (id(r) not in tagna and r["bil"] == s["d"]["bil"] and r["falt"] == falt
                        and abs(r["tid"] - s["tid"]) <= PAR_SEK):
                    par[id(s)] = r
                    tagna.add(id(r))
                    break
        return par

    def _behover(self, s):
        """Vilken raknare i LapData som ger talet till repliken (None = inget tal)."""
        d = s["d"]
        if d["typ"] == 4:
            return "straff_sek"
        if d["typ"] == 5 and d["brott"] in BANAN and not s["sida"]:
            return "cc_varningar"
        return None

    def _text(self, s, r):
        """(text, prio) for en straffhandelse. None om inget ska sagas."""
        d, m = s["d"], self.b.mall
        typ, brott = d["typ"], d["brott"]
        orsak = ORSAK_EN.get(brott)
        if s["sida"] == "mot_mig":            # han korde pa dig och fick skulden
            namn = self.r.namn(d["bil"], "fram")
            if (self.eget_koll_annan == d["bil"]
                    and abs(self.eget_kollstraff - s["tid"]) <= 10):
                # Loggen 2026-11-07: ni fick bada en varning. Da ar det inte "not your fault".
                kod = "domare_ocksa_varning" if typ == 5 else "domare_ocksa_straff"
                return m(kod, namn=namn), 3
            kod = {0: "domare_mot_dig_dt", 1: "domare_mot_dig_sg", 4: "domare_mot_dig_tid",
                   5: "domare_mot_dig_varning"}[typ]
            return m(kod, namn=namn), 3
        if s["sida"]:
            namn = self.r.namn(d["bil"], s["sida"])
            if typ == 4:
                if r:
                    return m("rival_straff_tid", namn=namn, sek=r["till"] - r["fran"]), 3
                return m("rival_straff_tid_utan_sek", namn=namn), 3
            return m("rival_straff_dt" if typ == 0 else "rival_straff_sg", namn=namn), 3
        if typ == 4:
            if r:
                sek = r["till"] - r["fran"]
                text = (m("straff_tid", sek=sek, orsak=orsak) if orsak
                        else m("straff_tid_utan_orsak", sek=sek))
                if r["till"] > sek:
                    text = f"{text} {m('straff_tid_totalt', totalt=r['till'])}"
                return text, 2
            return (m("straff_tid_utan_sek", orsak=orsak) if orsak
                    else m("straff_tid_okand")), 2
        if typ in (0, 1):
            kod = "straff_dt" if typ == 0 else "straff_sg"
            return (m(kod, orsak=orsak) if orsak else m(kod + "_utan_orsak")), 2
        if typ == 3:
            if brott not in (15, 16):
                return None, 3
            straff = self.r.straff_kvar() or "penalty"
            return m("straff_paminnelse_nu" if brott == 16 else "straff_paminnelse",
                     straff=straff), 2
        if typ == 5:
            if brott == 22:
                return m("varning_dsq"), 2
            if brott in BANAN:
                text = (m("varning_banan", n=r["till"]) if r else m("varning_banan_utan_antal"))
                return self._med_samma(text, s), 3
            return (m("varning", orsak=orsak) if orsak else m("varning_utan_orsak")), 3
        if typ == 6:
            return m("straff_dsq"), 1
        if typ in STRUKET and not self.t.ar_race() and brott in STRUKET_BROTT:
            return self._med_samma(m(STRUKET[typ]), s), 3
        return None, 3

    # ---------- Track limits: bekraftelse och samma stalle ----------
    def _struket_vantar(self, s, nu):
        """Traning och time trial: 'lap deleted' sags forst nar spelets flagga for pagaende
        varv (m_currentLapInvalid) visar ogiltigt. Loggen 2026-11-07: straffet kom 5-7 s
        efter mallinjen och raknades pa det nya varvet, som spelet sedan sa var giltigt.
        Returnerar None (sag), "vanta" eller "slang"."""
        d = s["d"]
        if s["sida"] or self.t.ar_race() or d["typ"] not in STRUKET \
                or d["brott"] not in STRUKET_BROTT:
            return None
        # Version ah: inget direkt. Varvtiden vid mallinjen sager det, enligt spelets
        # slutgiltiga besked (loggen 2026-11-07: "Lap deleted" och sedan PB pa samma varv).
        # Version ai: varvet enligt handelsen (lapNum), inte programmets varv nar den hanteras
        jag = self.t.jag()
        varv = jag.varv if jag else None
        if jag and d.get("varv") == jag.varv - 1:
            varv = d["varv"]                  # handelsen gallde varvet som just tog slut
        if varv:
            self.struket_varv[varv] = s.get("samma", 0)
            self.struket_brott[varv] = d["brott"]
            if s.get("skamt"):
                self._struket_skamt[varv] = s["skamt"]
        return "slang"

    def varv_omstart(self, varv):
        """Time trial: varvet startades om. Track limits fran det avbrutna forsoket galler
        inte langre (version ai)."""
        self.struket_varv.pop(varv, None)
        self.struket_brott.pop(varv, None)

    def struket_tillagg(self, varv):
        """Till varvtiden nar spelet strok varvet: 'Track limits. Same corner again.'"""
        if varv not in self.struket_varv:
            return None
        n = self.struket_varv.pop(varv)
        if self.struket_brott.pop(varv, None) == VAGG:
            # Version as: brott 30 ar vaggen, inte track limits (loggen 2026-12-03 20:27:23)
            return self.b.mall("varv_struket_vagg")
        return " ".join(x for x in (self.b.mall("varv_struket_banan"), self._samma_text(n),
                                    self._struket_skamt.pop(varv, None)) if x)

    @staticmethod
    def _raknas_som_banan(d):
        return d["brott"] in BANAN or (d["typ"] in STRUKET and d["brott"] in STRUKET_BROTT)

    def _samma_stalle(self, distans):
        """Beraknat: hur manga tidigare track limits i passet som var inom SAMMA_STALLE m."""
        lang = self.t.banlangd
        if distans is None or distans < 0 or not lang:
            return 0
        n = sum(1 for p in self.banan_platser
                if min(abs(p - distans), lang - abs(p - distans)) <= SAMMA_STALLE)
        self.banan_platser.append(distans)
        return n

    def _glom_plats(self, distans):
        if distans is not None and distans in self.banan_platser:
            self.banan_platser.remove(distans)

    def _samma_text(self, n):
        if n <= 0:
            return None
        if n == 1:
            return self.b.mall("banan_samma_stalle")
        return self.b.mall("banan_samma_stalle_flera", n=n + 1)

    def _med_samma(self, text, s):
        tillagg = " ".join(x for x in (self._samma_text(s.get("samma", 0)), s.get("skamt")) if x)
        return f"{text} {tillagg}" if text and tillagg else text

    SKAMT_MIN = 4          # version al: track limits i samma kurva sa manga ganger (alla pass)

    def _kurv_skamt(self, distans):
        """Version al: internt skamt nar en kurva du ofta gar utanfor i (minnet per bana,
        alla pass) slar till igen. Hogst ett per pass. Kurvnamnet fran kurvlistan."""
        t, coach = self.t, getattr(self.p, "coach", None)
        minne = getattr(self.p, "minne", None)
        if distans is None or distans < 0 or not t.banlangd or not coach or not minne:
            return None
        kurva = coach.kurvor.etikett(t.bana, distans, t.banlangd)
        if not kurva:
            return None
        antal = minne.kurva_av(t.bana, kurva)
        if antal < self.SKAMT_MIN or self._skamt_sagt:
            return None
        self._skamt_sagt = True
        print(f"  [skamt] {kurva}: {antal} ganger utanfor (alla pass)")
        return self.b.mall("skamt_kurva", kurva=kurva)

    def _kontakt_koll(self, nu):
        k = self.kontakt
        if not k or nu - k["tid"] < KONTAKT_VANTA:
            return
        self.kontakt = None
        if nu - k["tid"] > KONTAKT_MAX or self.p.skada_tid >= k["tid"] - 1:
            return                          # gammalt, eller skadeanropet tar hand om det
        namn = self.t.namn[k["annan"]] if k["annan"] < len(self.t.namn) else None
        hard = k["grad"] >= 2
        self.p.berattelse.kontakt(namn, k["grad"])   # till berattelsen efter racet
        # Version ah: ingen "how's the car" direkt efter krocken. Den kommer nar du hunnit
        # kanna pa bilen i nagra kurvor (radioplan.planera_bilfraga).
        efter = None
        if hard:
            efter = self.samtal.bunden(lambda spelad: spelad and self.p._fraga_skada(False))
        if self.t.stallkamrat(k["annan"]):
            # Kontakt med stallkamraten: ingen domare, ingen skuld. Tas internt efteråt.
            text = self.b.mall("stallkamrat_kontakt", namn=namn) if namn else \
                self.b.mall("stallkamrat_kontakt_utan_namn")
            if text and self.radio.sag(text, 2, amne="kontakt", livstid=8, efter=efter):
                self.kontakt_sagd = nu
            return
        kod = ("kontakt_stor" if hard else "kontakt") + ("" if namn else "_utan_namn")
        text = self.b.mall(kod, namn=namn) if namn else self.b.mall(kod)
        if text and self.radio.sag(text, 2, amne="kontakt", livstid=8, efter=efter):
            self.kontakt_sagd = nu
            if k["grad"] >= DOMAR_GRAD and namn not in self.domare_namnda:
                self.domar_koll = {"tid": k["tid"], "namn": namn, "bil": k["annan"]}

    def _domar_koll(self, nu):
        """Kontakten sades och du fick inget straff for den: teamet tar det till domarna.
        Far den andra foraren skulden sags det nar spelet meddelar straffet."""
        k = self.domar_koll
        if not k or nu - k["tid"] < DOMAR_VANTA:
            return
        self.domar_koll = None
        if self.eget_kollstraff >= k["tid"] - 1 or self.annans_kollstraff >= k["tid"] - 1:
            return
        if (k.get("bil") is not None and self.eget_koll_annan == k["bil"]
                and k["tid"] - self.eget_kollstraff <= EGEN_SKULD_SEK):
            # Version as: du fick nyss skulden for en kontakt med samma bil (loggen
            # 2026-12-03 18:45:07 varning, 18:45:45 "We'll ask the stewards ... Hamilton")
            return
        kod = "kontakt_domare" if k["namn"] else "kontakt_domare_utan_namn"
        text = self.b.mall(kod, namn=k["namn"]) if k["namn"] else self.b.mall(kod)
        if text and self.radio.sag(text, 3, amne="kontakt_domare", livstid=15):
            self.domare_namnda.add(k["namn"])

    def svar_andras_straff(self, bil=None):
        """Version as: "Does Verstappen get a penalty?" Bilen du namner, annars den du
        senast hade kontakt med. Bara spelets PENA och det teamet sjalvt gjort."""
        t, m, nu = self.t, self.b.mall, time.time()
        if bil is None and self.senaste_kontakt_annan:
            tid, annan = self.senaste_kontakt_annan
            if nu - tid <= ANDRAS_MAX:
                bil = annan
        namn = t.namn[bil] if bil is not None and bil < len(t.namn) else None
        if not namn:
            return m("svar_annan_inget_utan_namn")
        straff = self.andras_straff.get(bil)
        if straff and nu - straff[0] <= ANDRAS_MAX:
            _, typ, brott = straff
            orsak = ORSAK_EN.get(brott)
            if typ == 5:
                return (m("svar_annan_varning", namn=namn, orsak=orsak) if orsak
                        else m("svar_annan_varning_utan_orsak", namn=namn))
            return (m("svar_annan_straff", namn=namn, orsak=orsak) if orsak
                    else m("svar_annan_straff_utan_orsak", namn=namn))
        if self.eget_koll_annan == bil and nu - self.eget_kollstraff <= ANDRAS_MAX:
            return m("svar_annan_vi", namn=namn)
        if namn in self.domare_namnda:
            return m("svar_annan_domare", namn=namn)
        return m("svar_annan_inget", namn=namn)

    def ta_avtjanat(self, nu):
        """For depa-utfarten: avtjanat straff ('drive-through'/'stop-go') eller None."""
        a, self.avtjanat = self.avtjanat, None
        if a and nu - a[1] <= AVTJANAT_MAX:
            return STRAFF_NAMN[a[0]]
        return None

    def _avtjanat_koll(self, nu):
        """Avtjanat utan att depautfarten tagit hand om det (t.ex. sen handelse)."""
        if not self.avtjanat or self.t.i_depan() or nu - self.avtjanat[1] < 1:
            return
        straff = self.ta_avtjanat(nu)
        if straff:
            self.radio.sag(self.b.mall("straff_avtjanat", straff=straff), 3, amne="straff_klar")
