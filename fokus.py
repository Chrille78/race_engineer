# Fokus (version al): time trial utan tilt, avgorande lagen i racet och stallchefens order.
#   Time trial: tre ogiltiga varv i rad, lugn paminnelse efter krasch/omstart, stallchefen
#     vid manga krascher, jamnhet i sektorerna och en kort sammanfattning i garaget.
#   Race: track limits pa slutet (stallchefen), sista varvet med pallen inom rackhall.
#   Bada: "red mist" (sagande ratt) skrivs bara i loggen tills granserna ar provade.
# Allt bygger pa spelets varden. Granserna ar programmets bedomning.

import statistics
import time

from rapporter import tiondelar, varvtid

VERSION = "2026-12-03 as"   # visas vid start, sa att man ser om filen ar bytt

OGILTIGA_I_RAD = 3     # sa manga ogiltiga varv i rad -> "slapp till 90 %, ett rent varv"
LUGN_VANTA = 4.0       # sek efter krasch/omstart innan han sager nagot
LUGN_PAUS = 240        # sek mellan de lugna paminnelserna (inte varje gang)
INCIDENT_NY = 10       # sek: en ny avakning raknas forst efter sa lang tid
KRASCH_FONSTER = 180   # sek
KRASCH_ANTAL = 3       # sa manga krascher/omstarter inom KRASCH_FONSTER -> stallchefen
GARAGE_SKYDD = 3.0     # sek: omstart nar du kor in i garaget raknas inte
JAMN_VARV = 5          # rena varv som jamfors (time trial)
JAMN_GRANS = 0.25      # sek standardavvikelse i en sektor = ojamnt
JAMN_PAUS = 5          # varv mellan jamnhetsanropen
TL_ORDER_KVAR = 2      # varv kvar (inkl. pagaende): track limits-order fran stallchefen
TL_ORDER_VARNINGAR = 2 # sa manga varningar for track limits
PALL_GAP = 1.5         # sek till bilen framfor pa sista varvet, du ar fyra
RED_MIST_FAKTOR = 1.5  # rattkorrigeringar over snittet x detta = "hog" i loggen
RED_MIST_MIN_VARV = 3
GAS_BROMS_VARV = 1.5   # version ao: sek per varv med gas och broms samtidigt
GAS_BROMS_STALLE = 0.5 # sek pa ett stalle
VAXEL_TIDIG = 0.80     # uppvaxling under sa stor del av hogsta varvtalet = tidig
BEGRANSARE_SEK = 1.0   # sek pa begransaren per varv
MOTOR_VARM = 130       # C
SAMMA_HANDELSE = 10    # sek: krasch + omstart inom sa lang tid = en handelse
KRASCH_FART = 60       # version am: km/h. En avakning raknas som krasch bara om farten
KRASCH_VANTA = 4.0     # sjunker under detta inom sa manga sek (spinn, stopp), annars inte
PB_LANGT = 2.0         # sek: basta varvet i runnen langre an sa fran PB = ingen jamforelse


class Fokus:
    def __init__(self, plan):
        self.p, self.t, self.h, self.b, self.r = plan, plan.t, plan.h, plan.b, plan.r
        self.nollstall()

    def nollstall(self):
        self.ogiltiga = 0
        self._ogiltig_sagd = False
        self.krascher = []
        self._vantar = None           # (nar, "lugn"/"chef")
        self._lugn_sagt = -1e9
        self._incident_sedd = 0.0
        self._garage_tid = -1e9
        self.run_varv = []            # time trial: varven sedan du korde ut ur garaget
        self.sektor_hist = []         # time trial: rena varvens sektortider
        self._jamn_sedan = JAMN_PAUS
        self._tl_order = False
        self._pall_sagd = False
        self._korstil_varv = 0        # version ap: matta varv i passet (det forsta ar halvt)
        self.styr_hist = []           # rattkorrigeringar per varv (red mist, bara loggen)
        self._fb_varv = False         # version am: flashback under varvet, varvet raknas inte
        self._kanske = None           # avakning: blir det en krasch (farten sjunker)?
        self._forra_run_basta = None  # version an: basta rena varvet i forra runnen
        self._run_temp = {"fram": [], "bak": []}   # dacktemperatur under runnen
        self._plan_sagd = False

    def flashback(self):
        self._vantar = None
        self._kanske = None
        self._fb_varv = True          # version am: matningarna for varvet stryks
        nollstall = getattr(self.t, "nollstall_varvmatning", None)
        if nollstall:
            nollstall()

    # ---------- Time trial ----------
    def tt_varv(self, v, sag=True):
        """Ett avslutat varv med spelets slutgiltiga besked (traning/time trial).
        Version as: sag=False ger texten om ogiltiga i rad i stallet (sags med varvtiden)."""
        if not self.t.ar_tidskorning():
            return None
        self.run_varv.append(v)
        text = None
        if v["ogiltig"]:
            self.ogiltiga += 1
        else:
            self.ogiltiga, self._ogiltig_sagd = 0, False
        if self.ogiltiga >= OGILTIGA_I_RAD and not self._ogiltig_sagd:
            self._ogiltig_sagd = True
            print(f"  [fokus] {self.ogiltiga} ogiltiga varv i rad")
            if sag:
                self.p.mall("tt_ogiltiga_i_rad", prio=3, amne="tt_fokus")
            else:
                text = self.b.mall("tt_ogiltiga_i_rad")
        self._jamnhet(v)
        return text

    def _jamnhet(self, v):
        if v["ogiltig"] or v.get("incident") or v.get("pit"):
            return
        s = self.r._sektor(self.t.spelare)
        if not s or s.get("varv") != v["nr"]:
            return
        self.sektor_hist = (self.sektor_hist + [tuple(s["s"])])[-JAMN_VARV:]
        self._jamn_sedan += 1
        if len(self.sektor_hist) < JAMN_VARV or self._jamn_sedan < JAMN_PAUS:
            return
        sprid = [statistics.pstdev(x[k] for x in self.sektor_hist) for k in range(3)]
        k = max(range(3), key=lambda i: sprid[i])
        if sprid[k] >= JAMN_GRANS and sprid[k] >= 2 * sorted(sprid)[1]:
            print(f"  [fokus] sektor {k + 1} ojamn ({sprid[k]:.2f} s spridning, "
                  f"{JAMN_VARV} varv)")
            if self.p.mall("tt_jamnhet", prio=3, amne="tt_fokus", n=k + 1):
                self._jamn_sedan = 0

    def omstart(self, nu=None):
        """Varvet startades om (time trial). Inte nar du kor in i garaget."""
        nu = nu or time.time()
        jag = self.t.jag()
        if (not self.t.ar_tidskorning() or nu - self._garage_tid < GARAGE_SKYDD
                or (jag and jag.forarstatus == 0)):
            return
        self._handelse(nu, "omstart")

    def _handelse(self, nu, vad):
        if self.krascher and nu - self.krascher[-1] < SAMMA_HANDELSE:
            # Version ao: krasch och omstarten direkt efter ar en handelse (loggen 20:05)
            print(f"  [fokus] {vad} (samma handelse)")
            return
        self.krascher = [k for k in self.krascher if nu - k < KRASCH_FONSTER] + [nu]
        if len(self.krascher) >= KRASCH_ANTAL and not self.p.chef_order_sagd:
            print(f"  [fokus] {len(self.krascher)} krascher/omstarter pa "
                  f"{KRASCH_FONSTER // 60} min: stallchefen")
            self._vantar = (nu + LUGN_VANTA, "chef")
            self.krascher = []
        elif nu - self._lugn_sagt > LUGN_PAUS and not self._vantar:
            self._vantar = (nu + LUGN_VANTA, "lugn")
        print(f"  [fokus] {vad}")

    def garage(self, inne, nu=None):
        """In i garaget (time trial): kort sammanfattning av runnen, annars None."""
        nu = nu or time.time()
        self._garage_tid = nu
        run, self.run_varv = self.run_varv, []
        temp, self._run_temp = self._run_temp, {"fram": [], "bak": []}
        if not inne or not self.t.ar_tidskorning() or not run:
            return None
        # Version an: blev senaste setupandringen battre, och daek for varma/kalla?
        rena_tider = [v["tid"] for v in run if not v["ogiltig"] and not v.get("incident")
                      and v["tid"] > 0]
        basta_nu = min(rena_tider) if rena_tider else None
        utv = self.p.dack.utvardera(basta_nu, self._forra_run_basta)
        if basta_nu is not None:
            self._forra_run_basta = basta_nu
        temp_rad = self._temp_rad(temp)
        tillagg = " ".join(x for x in (utv, temp_rad) if x)
        text = self._run_text(run)
        return " ".join(x for x in (text, tillagg) if x) or None

    def _temp_rad(self, temp):
        """Version an: daecktemperaturen under runnen som setupråd (tryck, toe)."""
        from dack import KALL, VARM
        for axel in ("fram", "bak"):
            v = temp[axel]
            if len(v) < 50:
                continue
            snitt = statistics.mean(v)
            print(f"  [tryck] runnen: {axel} snitt {snitt:.0f} C")
            if snitt > VARM - 5:
                delar = self.p.dack._setup_rad(f"varm_{axel}", None)
            elif snitt < KALL:
                delar = self.p.dack._setup_rad(f"kall_{axel}", None)
            else:
                continue
            return " ".join(x for x in delar if x)
        return None

    def _run_text(self, run):
        # Version am: bara rena varv utan avakning (loggen 16:44:41: 1 41.9 med en krasch)
        rena = [v["tid"] for v in run if not v["ogiltig"] and not v.get("incident")
                and v["tid"] > 0]
        if not rena:
            return self.b.mall("garage_inga_rena")
        basta = min(rena)
        pb = (self.t.tt_pb or 0) / 1000
        if pb and basta - pb > PB_LANGT:
            return self.b.mall("garage_run_utan_pb", tid=varvtid(basta))
        if not pb:
            # Version ao: PB okant -> bara tiden (loggen 22:25:59: "new PB" fast det inte var)
            return self.b.mall("garage_run_utan_pb", tid=varvtid(basta))
        if basta <= pb + 0.0005:
            return self.b.mall("garage_run_pb", tid=varvtid(basta))
        diff = tiondelar(basta - pb)
        if not diff:
            return self.b.mall("garage_run_pb", tid=varvtid(basta))
        return self.b.mall("garage_run", tid=varvtid(basta), diff=diff)

    # ---------- Varje varv (race och time trial) ----------
    def varv_klart(self, v):
        """Red mist, gas och broms samtidigt, vaxling, motortemperatur och dacktryck per
        varv. Bara i loggen tills granserna ar provade (version al/am)."""
        n = self.t.ta_styr_vandningar()
        ks = self.t.ta_korstil() if hasattr(self.t, "ta_korstil") else None
        if self._fb_varv:
            # Version am: varvet hade en flashback, matningarna ar inte ett helt varv
            self._fb_varv = False
            print(f"  [red mist] varv {v['nr']}: flashback under varvet, raknas inte")
            return
        if v.get("pit") or v.get("incident"):
            return
        if n is not None:
            snitt = statistics.mean(self.styr_hist) if self.styr_hist else None
            hog = (snitt is not None and len(self.styr_hist) >= RED_MIST_MIN_VARV
                   and n > RED_MIST_FAKTOR * snitt)
            if v["nr"] > 1:                    # forsta varvet (starten) ingar inte i snittet
                self.styr_hist = (self.styr_hist + [n])[-20:]
            print(f"  [red mist] varv {v['nr']}: {n} rattkorrigeringar"
                  + (f" (snitt {snitt:.0f})" if snitt is not None else "")
                  + (" HOGT" if hog else ""))
        if ks:
            self._logga_korstil(v["nr"], ks)
            self._korstil_varv += 1
            self._korstil_rad(n, ks, v)

    def _korstil_rad(self, n, ks, v=None):
        """Version ao: ingenjoren sager till nar en matning sticker ut tydligt (granserna
        fran dina loggar 2026-11-20), hogst en gang per pass och sak."""
        sagt = self.__dict__.setdefault("_korstil_sagt", set())
        snitt = statistics.mean(self.styr_hist[:-1]) if len(self.styr_hist) > RED_MIST_MIN_VARV else None
        fynd = []
        if n is not None and snitt and n > RED_MIST_FAKTOR * snitt:
            fynd.append("korstil_red_mist")
        if ks["overlapp"] > GAS_BROMS_VARV or any(s > GAS_BROMS_STALLE
                                                  for _, s in ks["overlapp_platser"]):
            fynd.append("korstil_gas_broms")
        # Version ap: inte starten (varv 1) och inte forsta, halva varvet efter att
        # ingenjoren kom in (loggarna 2026-11-27: 2,8 s pa begransaren pa varv 1 och 2,5 s
        # pa varv 44). Och han sager vilket det ar: begransaren eller tidiga uppvaxlingar.
        hel = bool(v and v.get("nr", 0) > 1 and self._korstil_varv > 1)
        if hel and ks["begr"] > BEGRANSARE_SEK:
            fynd.append("korstil_begransare")
        elif hel and ks["uppv"] and ks["rpm_max"] and min(ks["uppv"]) < VAXEL_TIDIG * ks["rpm_max"]:
            fynd.append("korstil_tidig")
        if ks["motor"] > MOTOR_VARM:
            fynd.append("korstil_motor")
        for kod in fynd:
            if kod not in sagt:
                sagt.add(kod)
                print(f"  [korstil] {kod}")
                self.p.mall(kod, prio=3, amne="korstil")
                return

    def _logga_korstil(self, nr, ks):
        t, kurvor = self.t, getattr(self.p.coach, "kurvor", None)
        platser = sorted(ks["overlapp_platser"], key=lambda x: -x[1])[:3]
        namn = []
        for d, sek in platser:
            k = kurvor.etikett(t.bana, d, t.banlangd) if kurvor and t.banlangd else None
            namn.append(f"{k or f'{d:.0f} m'} {sek:.1f} s")
        print(f"  [gas+broms] varv {nr}: {ks['overlapp']:.1f} s samtidigt"
              + (f" ({', '.join(namn)})" if namn else ""))
        if ks["uppv"]:
            u = ks["uppv"]
            print(f"  [vaxling] varv {nr}: {len(u)} uppvaxlingar, snitt {statistics.mean(u):.0f} "
                  f"rpm, lagsta {min(u)}, hogsta sedda {ks['rpm_max']}, "
                  f"pa begransaren {ks['begr']:.1f} s")
        tr = ks["tryck"]
        fram = statistics.mean(x for p in tr for x in p[2:4])
        bak = statistics.mean(x for p in tr for x in p[0:2])
        print(f"  [motor] varv {nr}: hogst {ks['motor']} C   [tryck] fram {fram:.1f} / "
              f"bak {bak:.1f} psi")

    # ---------- Varje tick ----------
    def tick(self, nu):
        t, jag = self.t, self.t.jag()
        if not jag:
            return
        if t.ar_tidskorning():
            if t.incident_tid and t.incident_tid - self._incident_sedd > INCIDENT_NY:
                self._incident_sedd = t.incident_tid
                if nu - t.incident_tid < 5:
                    self._kanske = nu         # version am: krasch bara om farten sjunker
            if self._kanske is not None:
                if t.fart is not None and t.fart < KRASCH_FART:
                    self._kanske = None
                    self._handelse(nu, "krasch/spinn")
                elif nu - self._kanske > KRASCH_VANTA:
                    self._kanske = None
                    print("  [fokus] avakning utan krasch, raknas inte")
            d = self.p.dack
            if d.inner and (t.fart or 0) > 60:
                for axel in ("fram", "bak"):
                    self._run_temp[axel].append(d.axel_temp(axel))
                    del self._run_temp[axel][:-2000]
            if not self._plan_sagd and (t.fart or 0) > 30 and jag.forarstatus in (1, 2, 3):
                # Version an: plan for passet (en gang)
                self._plan_sagd = True
                self.p.mall("tt_plan", prio=4, amne="tt_fokus")
            if self._vantar and nu >= self._vantar[0]:
                _, vad = self._vantar
                self._vantar = None
                if vad == "chef":
                    self.p.stallchef("stallchef_lugnt_varv", order=True)
                elif self.p.mall("tt_lugn", prio=3, amne="tt_fokus"):
                    self._lugn_sagt = nu
            return
        if not t.ar_race() or jag.resultat != 2:
            return
        kvar = t.varv_kvar()
        if (not self._tl_order and kvar is not None and 0 < kvar <= TL_ORDER_KVAR
                and jag.cc_varningar >= TL_ORDER_VARNINGAR):
            self._tl_order = True
            print(f"  [fokus] {jag.cc_varningar} varningar for track limits, {kvar} varv kvar")
            self.p.stallchef("stallchef_banan", order=True)
        if (not self._pall_sagd and kvar == 1 and jag.pos == 4 and t.banlangd
                and jag.distans > 0.05 * t.banlangd):
            f = self.r.fram_info()
            if (f and f["gap"] < PALL_GAP and not self.p.sista_attack
                    and not self.p.stallorder.skyddad(f["idx"])):          # version ar
                self._pall_sagd = True
                # Version ap: "Last lap" har redan sagts (loggen 20:18:02 och 20:18:16)
                kod = "sista_varvet_pall_kort" if self.p.sista_sagt else "sista_varvet_pall"
                if self.p.mall(kod, prio=2, amne="sista_pall", namn=self.r.namn(f["idx"], "fram")):
                    self.p.attack_tid = time.time()
