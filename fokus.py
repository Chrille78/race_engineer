# Fokus (version al): time trial utan tilt, avgorande lagen i racet och stallchefens order.
#   Time trial: tre ogiltiga varv i rad, lugn paminnelse efter krasch/omstart, stallchefen
#     vid manga krascher, jamnhet i sektorerna och en kort sammanfattning i garaget.
#   Race: track limits pa slutet (stallchefen), sista varvet med pallen inom rackhall.
#   Bada: "red mist" (sagande ratt) skrivs bara i loggen tills granserna ar provade.
# Allt bygger pa spelets varden. Granserna ar programmets bedomning.

import statistics
import time

from rapporter import tiondelar, varvtid

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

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
RED_MIST_MARGINAL = 6  # version at: och minst sa manga fler an vantat (inte bara faktorn)
RED_MIST_FB_ANDEL = 0.4  # version at: andel av varvet efter en flashback som racker for att rakna
RED_MIST_SEKTOR = 0.3  # version at: kontroll under varvet fran sa stor del av varvet
RED_MIST_PAUS = 3      # version at: varv mellan red mist-raderna
RED_MIST_MAX = 3       # version at: hogst sa manga per pass
GAS_BROMS_MAX = 3      # version at: hogst sa manga gas+broms-rader per pass (en per kurva)
GAS_BROMS_VARV = 1.5   # version ao: sek per varv med gas och broms samtidigt
GAS_BROMS_STALLE = 0.5 # sek pa ett stalle
VAXEL_TIDIG = 0.80     # uppvaxling under sa stor del av hogsta varvtalet = tidig
VAXEL_TIDIG_MIN = 4    # version aw: sa manga tidiga uppvaxlingar pa varvet, och minst
VAXEL_TIDIG_ANDEL = 0.25   # sa stor del av dem (en enda efter en spinn racker inte)
BEGRANSARE_SEK = 1.0   # sek pa begransaren per varv
MOTOR_VARM = 130       # C
SAMMA_HANDELSE = 10    # sek: krasch + omstart inom sa lang tid = en handelse
KRASCH_FART = 60       # version am: km/h. En avakning raknas som krasch bara om farten
KRASCH_IGANG = 100     # version aw: km/h. Forst da ar kraschen over och en ny kan raknas
KRASCH_VANTA = 4.0     # sjunker under detta inom sa manga sek (spinn, stopp), annars inte
PB_LANGT = 2.0         # sek: basta varvet i runnen langre an sa fran PB = ingen jamforelse
# Version au: hjalplage i time trial (loggen 2026-12-09, Baku: sju krascher i slottet, "breathe"
# sex ganger, skamt och berom, men aldrig var det gick fel)
KAMP_FONSTER = 300     # sek
KAMP_ANTAL = 3         # incidenter (krasch, omstart, struket varv) inom fonstret = hjalplage
KAMP_SLUT = 600        # sek utan incident: hjalplaget slutar aven utan rent varv
HJALP_PAUS = 45        # sek mellan hjalpraderna
HJALP_EFTER_CHEF = 7   # sek: hjalpraden efter stallchefens order, inte samtidigt
GANGER_EN = {2: "twice", 3: "three times", 4: "four times", 5: "five times"}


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
        self.styr_hist = []           # rattkorrigeringar per varv (red mist)
        self._fb_varv = False         # version am: flashback under varvet
        self._fb_dist = None          # version at: varvdistansen efter flashbacken ("vanta")
        self._fb_klocka = -1e9        # version at: nar flashbacken kom
        self._rm_sagt = []            # version at: varv dar red mist sades
        self._rm_kollat = None        # version at: (varv, sektor) som kontrollerats
        self._gb_sagt = []            # version at: (varv, kurva) for gas+broms
        self._kanske = None           # avakning: blir det en krasch (farten sjunker)?
        self._krasch_pagar = False    # version aw: tills du ar uppe i fart igen
        self._krasch_over = -1e9      # version aw: nar du kom upp i fart
        self._utvarv = False          # version aw: ut- eller invarv, raknas inte som red mist
        self._matstart = 0.0          # version aw: varvdistansen dar matningen borjade
        self._forra_run_basta = None  # version an: basta rena varvet i forra runnen
        self._run_temp = {"fram": [], "bak": []}   # dacktemperatur under runnen
        self._plan_sagd = False
        self.kamp = []                # version au: (tid, zon) for incidenterna i time trial
        self.kamp_sedan = None        # version au: nar hjalplaget borjade
        self._zoner = {}              # zonnyckel -> antal incidenter i passet
        self._tips_sagda = set()      # tipskoder (och "allman:zon") som sagts i passet
        self._hjalp_sagt = -1e9
        self._hjalp_vantar = None     # (nar, text)

    def flashback(self):
        self._vantar = None
        self._kanske = None
        self._fb_varv = True          # version am: matningarna for varvet borjar om
        self._fb_dist = "vanta"       # version at: distansen tas nar korningen ar igang igen
        self._fb_klocka = time.time()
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
        if not v["ogiltig"] and not v.get("incident") and self.kamp_sedan is not None:
            print("  [fokus] hjalplaget slut: rent varv")
            self.kamp_sedan = None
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
        if self._krasch_pagar or nu - self._krasch_over < 5:
            # Version aw: krasch, lange stilla och sedan omstart ar en handelse
            self._krasch_pagar, self._krasch_over = False, -1e9
            self._kanske = None
            print("  [fokus] omstart (samma handelse)")
            return
        self._handelse(nu, "omstart")

    def _handelse(self, nu, vad, distans=None):
        if self.krascher and nu - self.krascher[-1] < SAMMA_HANDELSE:
            # Version ao: krasch och omstarten direkt efter ar en handelse (loggen 20:05)
            print(f"  [fokus] {vad} (samma handelse)")
            return
        self.krascher = [k for k in self.krascher if nu - k < KRASCH_FONSTER] + [nu]
        if distans is None and self.t.jag():
            distans = self.t.jag().distans
        hjalp = self._kamp_incident(nu, distans, banan=False)
        if len(self.krascher) >= KRASCH_ANTAL and not self.p.chef_order_sagd:
            print(f"  [fokus] {len(self.krascher)} krascher/omstarter pa "
                  f"{KRASCH_FONSTER // 60} min: stallchefen")
            self._vantar = (nu + LUGN_VANTA, "chef")
            self.krascher = []
            if hjalp:
                self._hjalp_vantar = (nu + LUGN_VANTA + HJALP_EFTER_CHEF, hjalp)
        elif hjalp:
            self._hjalp_vantar = (nu + LUGN_VANTA, hjalp)
        elif (nu - self._lugn_sagt > LUGN_PAUS and not self._vantar
              and self.kamp_sedan is None and not self._hjalp_vantar):
            self._vantar = (nu + LUGN_VANTA, "lugn")   # version au: inte i hjalplaget
        print(f"  [fokus] {vad}")

    # ---------- Version au: hjalplaget (time trial) ----------
    def kampar(self):
        """True nar det gar trogt i time trial: inga skamt, inget berom, ingen ny "breathe"."""
        if self.kamp_sedan is None:
            return False
        senast = self.kamp[-1][0] if self.kamp else self.kamp_sedan
        if time.time() - senast > KAMP_SLUT:
            print("  [fokus] hjalplaget slut: ingen incident pa 10 min")
            self.kamp_sedan = None
            return False
        return True

    def struket(self, distans, brott):
        """Ett struket varv i time trial (fran tavling). Track limits och vaggen raknas."""
        if not self.t.ar_tidskorning() or self._krasch_pagar:
            return                            # version aw: hor till kraschen som redan raknats
        nu = time.time()
        hjalp = self._kamp_incident(nu, distans, banan=brott != 30)
        if hjalp and not self._hjalp_vantar:
            self._hjalp_vantar = (nu + LUGN_VANTA, hjalp)

    def _kamp_incident(self, nu, distans, banan):
        """Registrerar en incident. Returnerar hjalpradens text nar samma stalle kommit igen."""
        if not self.t.ar_tidskorning():
            return None
        if self.kamp and nu - self.kamp[-1][0] < SAMMA_HANDELSE:
            return None                       # krasch + struket varv + omstart = en handelse
        from bantips import zon
        coach = getattr(self.p, "coach", None)
        z = zon(getattr(coach, "kurvor", None), self.t.bana, distans, self.t.banlangd, banan)
        self.kamp = [k for k in self.kamp if nu - k[0] < KAMP_FONSTER] + [(nu, z)]
        if len(self.kamp) >= KAMP_ANTAL and self.kamp_sedan is None:
            self.kamp_sedan = nu
            print(f"  [fokus] hjalplage: {len(self.kamp)} incidenter pa {KAMP_FONSTER // 60} min")
        if not z:
            return None
        nyckel, namn, tips = z
        n = self._zoner.get(nyckel, 0) + 1
        self._zoner[nyckel] = n
        print(f"  [fokus] incident vid {namn} ({n}:e gangen i passet)")
        if n < 2 or nu - self._hjalp_sagt < HJALP_PAUS:
            return None
        rad = None
        if tips and tips not in self._tips_sagda:
            rad, sagd = self.b.mall(tips), tips
        elif f"allman:{nyckel}" not in self._tips_sagda:
            rad, sagd = self.b.mall("kamp_tips_allman"), f"allman:{nyckel}"
        else:
            rad, sagd = self.b.mall("kamp_marginal"), None
        if not rad:
            return None
        if sagd:
            self._tips_sagda.add(sagd)
        self._hjalp_sagt = nu
        ganger = GANGER_EN.get(n, f"{n} times")
        forst = self.b.mall("kamp_samma_stalle", kurva=namn, ganger=ganger)
        return " ".join(x for x in (forst, rad) if x)

    def garage(self, inne, nu=None):
        """In i garaget (time trial): kort sammanfattning av runnen, annars None."""
        nu = nu or time.time()
        self._garage_tid = nu
        self._krasch_pagar = False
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
        t = self.t
        utvarv, self._utvarv, self._matstart = self._utvarv, False, 0.0
        if utvarv:
            # Version aw: dacken varms med rattrorelser (loggen 2026-12-23 19:47:12, utvarvet)
            self._fb_varv, self._fb_dist = False, None
            return
        if self._fb_varv:
            # Version am: varvet hade en flashback. Version at: delen efter flashbacken
            # raknas om den ar minst RED_MIST_FB_ANDEL av varvet (loggen 2026-12-05: en
            # flashback varje varv, red mist raknades aldrig)
            self._fb_varv = False
            fb = self._fb_dist if isinstance(self._fb_dist, (int, float)) else None
            self._fb_dist = None
            andel = ((t.banlangd - fb) / t.banlangd) if fb is not None and t.banlangd else None
            if (n is None or andel is None or andel < RED_MIST_FB_ANDEL or v.get("pit")
                    or t.incident_tid > self._fb_klocka):
                print(f"  [red mist] varv {v['nr']}: flashback under varvet, raknas inte")
                return
            hel = round(n / min(andel, 1.0))
            print(f"  [red mist] varv {v['nr']}: {n} rattkorrigeringar efter flashbacken "
                  f"({andel:.0%} av varvet, som helt varv {hel})")
            n = hel
        elif v.get("pit") or v.get("incident"):
            return
        if n is not None:
            snitt = self._red_mist_bas()
            hog = (snitt is not None and n > RED_MIST_FAKTOR * snitt
                   and n - snitt >= RED_MIST_MARGINAL)
            if v["nr"] > 1:                    # forsta varvet (starten) ingar inte i snittet
                self.styr_hist = (self.styr_hist + [n])[-20:]
                self._red_mist_minne(n)
            print(f"  [red mist] varv {v['nr']}: {n} rattkorrigeringar"
                  + (f" (snitt {snitt:.0f})" if snitt is not None else "")
                  + (" HOGT" if hog else ""))
            if hog and v["nr"] > 1:
                self._red_mist_sag(v["nr"], "varvet")
        if ks:
            self._logga_korstil(v["nr"], ks)
            self._korstil_varv += 1
            self._korstil_rad(n, ks, v)

    def _korstil_rad(self, n, ks, v=None):
        """Version ao: ingenjoren sager till nar en matning sticker ut tydligt (granserna
        fran dina loggar 2026-11-20), hogst en gang per pass och sak."""
        sagt = self.__dict__.setdefault("_korstil_sagt", set())
        fynd = []
        # Version at: red mist sags fran varv_klart och under varvet (_red_mist_sag)
        if ks["overlapp"] > GAS_BROMS_VARV or any(s > GAS_BROMS_STALLE
                                                  for _, s in ks["overlapp_platser"]):
            if self._gas_broms_rad(ks, v):
                return
        # Version ap: inte starten (varv 1) och inte forsta, halva varvet efter att
        # ingenjoren kom in (loggarna 2026-11-27: 2,8 s pa begransaren pa varv 1 och 2,5 s
        # pa varv 44). Och han sager vilket det ar: begransaren eller tidiga uppvaxlingar.
        hel = bool(v and v.get("nr", 0) > 1 and self._korstil_varv > 1)
        if hel and ks["begr"] > BEGRANSARE_SEK:
            fynd.append("korstil_begransare")
        elif hel and self._tidiga_vaxlingar(ks):
            fynd.append("korstil_tidig")
        if ks["motor"] > MOTOR_VARM:
            fynd.append("korstil_motor")
        for kod in fynd:
            if kod not in sagt:
                sagt.add(kod)
                print(f"  [korstil] {kod}")
                self.p.mall(kod, prio=3, amne="korstil")
                return

    @staticmethod
    def _tidiga_vaxlingar(ks):
        """Version aw: flera tidiga uppvaxlingar, inte en enda (loggen 2026-12-23 19:15:53:
        en vaxling vid 3983 rpm, snittet var 11688)."""
        if not ks["uppv"] or not ks["rpm_max"]:
            return False
        n = sum(1 for x in ks["uppv"] if x < VAXEL_TIDIG * ks["rpm_max"])
        return n >= VAXEL_TIDIG_MIN and n >= VAXEL_TIDIG_ANDEL * len(ks["uppv"])

    def _utvarv_koll(self, jag):
        """Version aw: in- och utvarv raknas inte. I traning kan ut- och snabbvarvet ha samma
        varvnummer, sa matningen borjar om nar snabbvarvet startar."""
        if jag.forarstatus in (2, 3):
            self._utvarv = True
        elif self._utvarv and self.t.banlangd and 0 <= jag.distans < 0.5 * self.t.banlangd:
            self._utvarv = False
            self._matstart = jag.distans
            self._rm_kollat = None
            nollstall = getattr(self.t, "nollstall_varvmatning", None)
            if nollstall:
                nollstall()

    # ---------- Red mist och gas+broms (version at: ingenjoren sager till) ----------
    def _lage(self):
        return "tt" if self.t.ar_tidskorning() else "race"

    def _red_mist_bas(self):
        """Vanliga antalet rattkorrigeringar per varv: passets snitt nar det finns minst
        RED_MIST_MIN_VARV varv, annars banans minne fran tidigare pass (version at, korta race)."""
        if len(self.styr_hist) >= RED_MIST_MIN_VARV:
            return statistics.mean(self.styr_hist)
        minne = getattr(self.p, "minne", None)
        bas = minne.red_mist(self.t.bana, self._lage()) if minne else None
        if bas:
            return bas
        return statistics.mean(self.styr_hist) if len(self.styr_hist) >= 2 else None

    def _red_mist_minne(self, n):
        minne = getattr(self.p, "minne", None)
        if minne:
            minne.spara_red_mist(self.t.bana, self._lage(), n)

    def _red_mist_sag(self, varv, var):
        nu = time.time()
        if len(self._rm_sagt) >= RED_MIST_MAX:
            return False
        if self._rm_sagt and varv - self._rm_sagt[-1] < RED_MIST_PAUS:
            return False
        if self.t.egen_incident(nu) or self.t.i_depan():
            return False                      # efter en spinn styr alla mycket
        print(f"  [red mist] sags ({var}, varv {varv})")
        if self.p.mall("korstil_red_mist", prio=3, amne="korstil"):
            self._rm_sagt.append(varv)
            return True
        return False

    def _red_mist_under_varvet(self, jag):
        """Version at: vid sektorgranserna, rattkorrigeringarna hittills mot det vanliga."""
        t = self.t
        sektor = getattr(t, "sektor", 0) or 0
        if (not t.banlangd or sektor == 0 or jag.varv <= 1 or self._fb_dist == "vanta"
                or self._utvarv):
            return
        if (jag.varv, sektor) == self._rm_kollat:
            return
        self._rm_kollat = (jag.varv, sektor)
        start = self._fb_dist if (self._fb_varv and isinstance(self._fb_dist, (int, float))) else self._matstart
        andel = (jag.distans - start) / t.banlangd
        bas = self._red_mist_bas()
        if not bas or andel < RED_MIST_SEKTOR:
            return
        n, vantat = getattr(t, "styr_vandningar", 0) or 0, bas * andel
        if n > RED_MIST_FAKTOR * vantat and n - vantat >= RED_MIST_MARGINAL:
            print(f"  [red mist] varv {jag.varv} sektor {sektor + 1}: {n} korrigeringar "
                  f"(vanligt {vantat:.0f})")
            self._red_mist_sag(jag.varv, f"sektor {sektor + 1}")

    def _gas_broms_rad(self, ks, v):
        """Version at: gas och broms samtidigt med kurvans namn, hogst en gang per kurva
        och GAS_BROMS_MAX per pass, minst RED_MIST_PAUS varv emellan."""
        nr = (v or {}).get("nr", 0)
        if len(self._gb_sagt) >= GAS_BROMS_MAX:
            return False
        if self._gb_sagt and nr - self._gb_sagt[-1][0] < RED_MIST_PAUS:
            return False
        t, kurvor = self.t, getattr(self.p.coach, "kurvor", None)
        kurva = None
        if ks["overlapp_platser"] and kurvor and t.banlangd:
            d = max(ks["overlapp_platser"], key=lambda x: x[1])[0]
            kurva = kurvor.etikett(t.bana, d, t.banlangd)
        if kurva and any(k == kurva for _, k in self._gb_sagt):
            return False                      # samma kurva igen: redan sagt
        if not kurva and self._gb_sagt:
            return False                      # utan kurva bara en gang
        print(f"  [korstil] korstil_gas_broms ({kurva or 'ingen kurva'})")
        ok = (self.p.mall("korstil_gas_broms_kurva", prio=3, amne="korstil", kurva=kurva)
              if kurva else self.p.mall("korstil_gas_broms", prio=3, amne="korstil"))
        if ok:
            self._gb_sagt.append((nr, kurva))
        return ok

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
        if self._fb_dist == "vanta":
            self._fb_dist = jag.distans       # version at: korningen ar igang efter flashbacken
        self._utvarv_koll(jag)
        self._red_mist_under_varvet(jag)
        if t.ar_tidskorning():
            if self._krasch_pagar:
                # Version aw: samma krasch tills du ar uppe i fart (loggen 2026-12-22 21:02:
                # stilla i over 10 s raknades som en ny krasch, "Turn 2 has caught you twice")
                self._incident_sedd = max(self._incident_sedd, t.incident_tid or 0.0)
                if (t.fart or 0) >= KRASCH_IGANG:
                    self._krasch_pagar, self._krasch_over = False, nu
            elif t.incident_tid and t.incident_tid - self._incident_sedd > INCIDENT_NY:
                self._incident_sedd = t.incident_tid
                if nu - t.incident_tid < 5:
                    self._kanske = nu         # version am: krasch bara om farten sjunker
            if self._kanske is not None:
                if t.fart is not None and t.fart < KRASCH_FART:
                    self._kanske = None
                    self._krasch_pagar = True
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
            if self._hjalp_vantar and nu >= self._hjalp_vantar[0] and not self._vantar:
                _, text = self._hjalp_vantar
                self._hjalp_vantar = None
                self.p.radio.sag(text, 3, amne="tt_fokus", livstid=30)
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
                if nu - getattr(self.p, "attack_tid", -1e9) < 20:
                    # Version au: "empty the battery" sades nyss (loggen 2026-12-09 18:31:44/51)
                    kod = "sista_varvet_pall_igen"
                if self.p.mall(kod, prio=2, amne="sista_pall", namn=self.r.namn(f["idx"], "fram")):
                    self.p.attack_tid = time.time()
