# Radioplan - bestammer NAR ingenjoren pratar och VAD som ar viktigast.
#   * Reagerar pa handelser (safety car, skador, omkorningar ...)
#   * Pratar minst en gang per minut under aktiv korning, men valjer det
#     mest relevanta amnet i stallet for en slumpad replik.

import os
import random
import re
import time

from rapporter import gap as gap_text, gap_rund, tiondelar
from rapporter import langt_kvar, varvtid, vinge_lonar
from berattelse import Berattelse
from coach import Coach
from dack import Dack
from energi import Energi
from fokus import Fokus
from minne import Minne
from rivaler import Rivaler
from setupjamfor import SetupJamfor
from stallorder import Stallorder
from strategi import Strategi
from taktik import Taktik
from traning import Traning
from tavling import Tavling
from telemetri import DACK_EN, VADER_EN

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

AMNE_PAUS = 120     # sekunder innan samma amne ar lika intressant igen
VINGE_SESSION_VANTA = 20   # sek: ingen vingfraga for skada som fanns nar sessionen borjade
TAPP_GRANS = 3      # sa manga placeringar inom TAPP_FONSTER = "stort tapp" (t.ex. spinn)
TAPP_FONSTER = 25   # sekunder
INLEDNING_ANDEL = 0.3    # hur ofta rutinradion borjar med "Okay." / "Right." ...
AVSLUTNING_ANDEL = 0.15  # hur ofta den slutar med "Keep pushing." ...
BEKRAFTA_SEK = 4    # sa lange en ny placering maste halla innan omkorningen raknas
VADER_FRAGA_PAUS = 300   # sek innan samma vader/dack-fraga far stallas igen
VADER_STABIL = {"slicks_lattregn": 45, "slicks_tungt": 8, "slicks_storm": 5,
                "inters_storm": 20, "vatt_torrt": 90}   # sek ett lage maste halla innan vi fragar
SISTA_ATTACK_GAP = 1.0   # version ap: sek till bilen framfor pa sista varvet = ga for det
FRAGAT_AMNE = 120        # version ap: sek efter din fraga om ett amne tar rutinradion inte upp det
VADER_BYTE_STABIL = 8    # sek nytt vader maste halla innan han sager att det andrats
GUL_VANTA = 1.0     # sek innan gul flagga sags: hinner se om det ar du sjalv som ar av
EGEN_PAUS = 30      # sek mellan "you okay?" efter egna incidenter
INCIDENT_VANTA = 3.5  # version av: sek innan skadan / "you okay?" sags (hinner du spola
                      # tillbaka stryks den, loggen 2026-12-17: alla 8 foljdes av en flashback)
SLUT_ANDEL = 0.75   # sista varvet: ingen rutinradio efter sa stor del av varvet
TRAFIK_M = 250      # meter: bil sa nara bakom vid depautfarten = varning
FRAGANDE = re.compile(r"\?|feel|let us know|tell us|report|talk to us|how does|how's", re.I)
VARVTID_VANTA = 1.5  # sek efter mallinjen (traning/kval/time trial): spelets PB hinner komma
START_IGEN = 5       # sek innan en avbruten genomgang (t.ex. av PTT) far koas igen
START_FORSOK = 3     # hogst sa manga forsok med genomgangen
SNABBAST_SAMMA = 15  # sek: "fastest lap" och "personbasta" galler samma varv, bara en
FB_DATA_PAUS = 3.0      # version aq: sek efter en flashback utan skaderapporter (gammal data)
FLASHBACK_MINNE = 150   # sek: skada som sagts fore en flashback sags inte igen (version ak)
TEMP_PAMINN = 2       # version an: samma dacktemperatur hogst sa manga ganger ...
TEMP_SAMRE = 5        # ... sedan bara om den blivit sa manga grader samre
DEL_ORD = {"framvinge": "front wing", "bakvinge": "rear wing", "golv": "floor",
           "diffusor": "diffuser", "sidokapa": "sidepod", "vaxellada": "gearbox",
           "motor": "engine"}
INCIDENT_BEROM = 30   # version ao: sek efter en avakning: inget berom, inget "clean"
BEROM_ORD = re.compile(r"\b(clean|steady|smooth|tidy|solid|good|nice|great|well|strong"
                       r"|rhythm|groove|that's the way|keep it up)\b", re.I)
UPPTAGEN_BROMS = 0.5   # version an: bromsar hardare an sa = radion vantar med vanlig info
UPPTAGEN_STYR = 0.25   # ratten mer an sa (over 80 km/h) = mitt i en kurva
TT_SB_VANTA = 4.0    # sek: "basta i passet" vantar, PB for samma varv kan komma (version ak)
SNABBAST_IGEN = 1.5  # varv: nytt snabbaste varv inom sa manga varv sags inte (version ak)
DUELL_GAP = 1.0      # sek: bil sa nara framfor/bakom = duell
DUELL_FAKTOR = 1.8   # tystnaden mellan rutinanropen i en duell
DUELL_AMNEN = {"fram", "bak", "forsvar", "ikapp", "strategi", "virtuell", "rival_dack", "vader",
               "varv_kvar", "bransle"}   # i en duell: bara det som ror kampen och det viktiga
LUGNT_GAP = 3.0      # sek: ingen bil narmare an sa = lugn strakka, han pratar lite oftare
LUGNT_FAKTOR = 0.75  # tystnaden mellan rutinanropen pa lugna strakkor
SLUT_FAKTOR = 1.6    # tystnaden de sista SLUT_VARV varven
SLUT_VARV = 3
TYST_FAKTOR = 1.3    # efter att du sagt "quiet" tva ganger i racet
BERATTELSE_VANTA = 5 # sek efter malgangsrepliken
REGN_PAMINN = 5      # minuter: ny paminnelse nar regnet ar sa nara
TEMPO_FARSK = 0.35  # version aw: "that lap went sideways" bara sa har langt in pa nasta varv
GUL_BEROM = 10      # version aw: sek efter en gul flagga utan berom for omkorningar
REGN_FRAGA_KVAR = 2 # version aw: sa fa varv kvar: ingen fraga om slicks i latt regn
SKADA_LUGN = 30     # % skada: under detta en lugn skadereplik (loggen 2026-11-07)
SKADA_STOR = 50     # % framvinge: kraftig skada, ingen "manage it" (version aj)
FORTSATT = r"manage|for now|nurse|keep pushing|keep an eye|bring it|carry on|push on|keep going"
SKADA_ORD = ((20, "lightly damaged"), (50, "damaged"), (90, "badly damaged"))


def skada_grad(procent):
    """Version aj: skadan i ord i stallet for procent."""
    for grans, ord_ in SKADA_ORD:
        if procent < grans:
            return ord_
    return "pretty much gone"
BEROM = {"fastest_lap", "position_gained"}
BEROM_PAUS = 15     # sek: bara ett berom at gangen (loggen 2026-11-07 20:29)
FRAGAR_I_REPLIK = r"\?|\bfeel|talk to me"   # skaderepliker som fragar: bilfragan kommer senare
BILFRAGA_VANTA = 30 # sek efter krock/skada innan "how's the car" (du maste hinna kanna)
BILFRAGA_MAX = 150  # sek: sedan ar fragan inaktuell
STOR_KONTAKT = 8    # sek: placeringstapp sa nara en stor kontakt sags i lagesrapporten
DRAMATISK = r"broken|been hurt|still drivable|didn't look good|lost some downforce"
KONTAKT_ORD = r"\bknock\b|\bcontact\b|\bhit\b"   # version at: bara nar kontakten var nyss
KONTAKT_NYSS = 10.0  # sek: sa lange efter en kontakt far skadan kallas "that knock"
VARV_MISSTANKT = 0.5   # varv som klarats pa mindre an halva varvtiden (sessionstid) = fel data
INCIDENT_LUGN = 6   # sek utan ny incident innan laget efter spinn/krock sags
INCIDENT_FORE = 30  # sek fore en incident som placeringen raknas fran (version ai)
INCIDENT_FART = 120 # km/h: du ar igang igen
GARAGE_VANTA = 3    # sek efter garaget innan kalla dack namns
SPELETS_BESKED = 4  # sek: varvtiden vantar sa lange pa spelets besked om varvet var giltigt
LAGE_VIKT = {"push": {"fram": 1.6, "bak": 1.6, "tempo": 1.3, "ikapp": 1.3},
             "spara": {"dack": 1.8, "strategi": 1.3}}


class Radioplan:
    def __init__(self, tele, hist, bank, rapp, radio, samtal, inst):
        self.t, self.h, self.b, self.r = tele, hist, bank, rapp
        self.radio, self.samtal, self.inst = radio, samtal, inst
        self.tavling = Tavling(self)    # straff, varningar, kollisioner
        self.dack = Dack(tele, bank, rapp)  # temperaturer, blasor, balansrad
        self.dack.kor_fn = lambda: not self.radio.blockerad   # version aj: siffror i garaget
        self.rivaler = Rivaler(self)    # bilen framfor och bakom: depastopp, dack, undercut
        self.energi = Energi(self)      # ERS och overtake
        self.strategi = Strategi(tele, hist, bank, rapp)   # stopp till (beraknat)
        self.stallorder = Stallorder(self, inst)
        mapp = getattr(inst, "MINNE", "minne")
        if mapp and not os.path.isabs(mapp):
            mapp = os.path.join(os.path.dirname(os.path.abspath(__file__)), mapp)
        self.minne = Minne(mapp)        # per bana: basta tider, sektorer, setup
        self.dack.minne = self.minne    # version an: vad som provats i setupen per bana
        self.coach = Coach(self, inst)  # korcoachning och time trial-delta
        self.taktik = Taktik(self, self.minne)   # trafik, virtuell placering, ikapp, tacka
        self.berattelse = Berattelse(self)
        self.setupjamfor = SetupJamfor(self)   # traning/time trial: run mot run
        self.fokus = Fokus(self)        # version al: tilt i time trial, avgorande lagen
        self.traning = Traning(self)    # version at: traningsprogram och utveckling per bana
        samtal.traning = self.traning
        # Version an: radiotiming. Vanlig info vantar under hard inbromsning och i kurvor.
        self.radio.upptagen_fn = self._forare_upptagen
        self.korlage = "normal"         # "push" / "spara" (via rosten)
        self.tyst_antal = 0             # "be quiet" i racet (adaptiv radio)
        samtal.dack, samtal.rivaler = self.dack, self.rivaler
        samtal.energi, samtal.strategi = self.energi, self.strategi
        self.strategi.taktik = self.taktik
        rapp.strategi = self.strategi
        samtal.stallorder = self.stallorder
        samtal.radioplan = self
        self.nollstall()

    def nollstall(self):
        self.dack.nollstall()
        self.rivaler.nollstall()
        self.energi.nollstall()
        self.stallorder.nollstall()
        self._ideal = {}            # (idealvarv, typ) som sagts/fragats
        self._ideal_stopp = None    # dina stopp nar spelets fonster forst sags
        self._sc_kall_sagd = False
        self.senast_sit = {}
        self.amne_tid = {}
        self.amne_nyckel = {}
        self.dack_band = 0
        self.stabil_pos = None      # placering som hallit i minst BEKRAFTA_SEK
        self.ny_pos, self.ny_pos_tid = None, 0.0
        self.ovtk_tid = 0.0         # senaste omkorningshandelse med oss inblandade
        self.position_sagd = 0.0    # senaste placeringsreplik (gemensam paus)
        self.pos_hist = []          # (tid, placering) senaste halvminuten
        self.tapp = None            # pagaende stort positionstapp (spinn o.d.)
        self._pos_logg = []         # (tid, stabil placering): placeringen fore en incident
        self._incident_tapp_tid = self._tapp_sagd_tid = -1e9
        self.depa_sedan = 0.0       # senaste depaaktivitet (placeringar byts da naturligt)
        self.gul_tid = self.gul_start = self.gron_tid = self.bla_tid = 0.0
        self._gul_beslut = None     # tid da vi avgor om den gula flaggan ar din egen
        self.gul_sagd = False       # en gul flagga har sagts (da far gron sagas efterat)
        self.egen_sagd = 0.0        # senaste "you okay?" efter egen incident
        self.vader_sagt = None      # vadret ingenjoren senast utgick fran (byten sags)
        self._vader_kand = (None, 0.0)
        self._depa = None           # pagaende depastopp: vad bilen hade nar du korde in
        self._varvtid = None        # (nar, varv): varvtiden ska sagas (inte race)
        self._pb_tid = 0.0          # senaste PB/sessionsbasta (time trial)
        self._trafik = None         # bil som varnats for vid utfarten
        self.senaste_inledning = None
        self.vader_fragad = {}      # lage -> tid
        self.vader_lage, self.vader_lage_sedan = None, 0.0
        self.dack_fragad = False
        self.bil_fragad = time.time()
        self.sista_sagt = False
        self.sista_attack = False      # version ap: "go for it" pa sista varvet
        self.attack_tid = -1e9         # version ap: senaste "ga for det" (ingen stallorder strax efter)
        self._tidy_tid = -1e9          # version au: nar "last lap, nice and tidy" sades
        self.vinge_fragad = 0       # skadeniva (%) nar vi senast fragade om ny vinge
        self.start_sagt = False     # genomgangen fore starten har hörts
        self._uppskjutna = []       # icke-kritiska handelser under starten/depan
        self.depa_ut_tid = None
        self._start_koad = False
        self._start_forsok = 0      # antal gangar genomgangen koats
        self._start_igen = 0.0      # tidigast nar en avbruten genomgang far koas igen
        self.aktiv_sedan = None
        self.skada_tid = 0.0        # senaste skadeanrop (da sköter skadeflodet fragorna)
        self._box_koad = False      # en boxpaminnelse ligger i radiokon
        self.tavling.nollstall()
        self.minne.nollstall()
        self.coach.nollstall()
        self.taktik.nollstall()
        self.berattelse.nollstall()
        self.traning.nollstall()
        self.korlage = "normal"
        self.tyst_antal = 0
        self._minne_sagt = set()    # minnesrader som sagts i passet
        self._regn_sagt = None      # (minuter) senaste regnankomsten som sagts
        self.setupjamfor.nollstall()
        self._varv_st = None        # sessionstid vid senaste varv_klart (misstankta varv)
        self._incident = None       # pagaende spinn/krock: {"start", "pos"}
        self._broms_sagt = 0.0
        self._garage_ut = None      # nar du korde ut ur garaget (traning/time trial)
        self._berom_tid = -1e9
        self._bilfraga = None       # "how's the car" efter krock/skada, se planera_bilfraga
        self._kvar_sagda = set()    # varv kvar som sagts (glomms inte vid flashback)
        self._depa_sedd = {}        # bil -> senast sedd i depan (for "he pitted")
        self._fb_tid = -1e9         # senaste flashback (version ak)
        self.chef_order_sagd = False   # version al: stallchefens skarpa order (en per pass)
        self._forsvar_sagt = {}     # bil -> tid (version al: forsvar med sektor/kurva)
        self._temp_paminn = {}      # version an: (kall/varm, axel) -> (antal, temp)
        self._depa_namngiven = set()   # version ao: bilar som redan namnts som "pitted"
        self._depa_berattelse = set()  # version av: bilar vars stopp gav dig en plats (berattelsen)
        self._depa_forra = {}       # version au: bil -> pit-status forra paketet
        self._session_start = time.time()   # version au: vingfragan vantar efter sessionsbyte
        self._skada_stor = {}       # version ao: del -> tid da den sades "badly damaged"
        if hasattr(self, "fokus"):
            self.fokus.nollstall()
        self._fb_skada = {}         # del -> (tid, procent) senast sagd skada
        self._varvberom_tid = None  # senaste berom av ett varv (fastest lap / PB)
        self._snabbast = None       # (tid, antal) senaste \"fastest lap\" i racet
        self._tt_sb = None          # (nar, ny_ms, text-funktion) vantande \"basta i passet\"
        self.strategi.nollstall()
        self._ny_tystnad()

    def flashback(self, till=None):
        """Allt som bygger pa den senaste minuten kan vara fel efter en flashback.
        till: sessionstiden flashbacken gick tillbaka till (spelets FLBK)."""
        self.pos_hist, self.tapp = [], None
        self._pos_logg = []         # (tid, stabil placering): placeringen fore en incident
        self._incident_tapp_tid = self._tapp_sagd_tid = -1e9
        self.stabil_pos = None
        self.ny_pos, self.ny_pos_tid = None, 0.0
        self.ovtk_tid = 0.0
        self._box_koad = False
        self.vader_lage, self.vader_lage_sedan = None, 0.0
        self._gul_beslut = None
        self.gul_sagd = False       # en gul fore flashbacken ar ogjord: ingen gron efterat
        self.t.incident_tid = 0.0
        self.tavling.flashback()
        self.rivaler.flashback()
        self.energi.flashback()
        self.stallorder.flashback()
        self.coach.flashback()
        self.taktik.flashback()
        self.dack.utanfor = {}
        self._varv_st = None
        self._incident = None
        self._fb_tid = time.time()  # version ak: skada och berom fore flashbacken minns
        self._tt_sb = None
        # Version an: placeringen borjar om tyst (loggen 18:24:11: "dropped us to P8" nar
        # flashbacken bara tog tillbaka dig till placeringen fore)
        self.stabil_pos = self.ny_pos = None
        self._pos_logg = []
        self.pos_hist, self.tapp = [], None    # version ao: tappraknaren borjar ocksa om
        self.fokus.flashback()
        # Version at: tiden flashbacken gick TILL, inte tiden nu (loggen 2026-12-05 19:22:27:
        # "cost us 3 places" fast tappet var bortspolat)
        self.berattelse.flashback(self.t.sessionstid if till is None else till)

    def _nyss_incident(self):
        t = self.t
        if t.incident_tid and time.time() - t.incident_tid < INCIDENT_BEROM:
            return True
        egna = [x["tid"] for x in getattr(self.tavling, "straff", []) if x.get("sida") is None]
        if egna and time.time() - max(egna) < INCIDENT_BEROM:
            return True                       # version au: eget straff eller struket varv nyss
        varv = self.h.varv[-1] if self.h.varv else None
        jag = t.jag()
        return bool(varv and varv.get("incident") and jag and jag.varv - varv["nr"] <= 1) or \
            bool(getattr(t, "_varv_incident", False))

    def _forare_upptagen(self):
        t = self.t
        if not t.ar_race() and not t.ar_tidskorning():
            return False
        broms = getattr(t, "broms", 0) or 0
        styr = abs(getattr(t, "_styr_ref", 0) or 0) if (t.fart or 0) > 80 else 0
        return broms > UPPTAGEN_BROMS or styr > UPPTAGEN_STYR

    def _forsvar(self, idx):
        """Version al: 'He's quicker in sector 2. Cover the inside into Turn 4.' Spelets
        sektortider for bada bilarnas senaste varv. Kurvan: forsta kurvan i sektorn."""
        info = self.r.forsvar_info(idx)
        if not info:
            return None
        k, _ = info
        namn = self.r.namn(idx, "bak")
        kurva = self._forsta_kurva(k)
        if kurva:
            return self.b.mall("forsvar_kurva", namn=namn, n=k + 1, kurva=kurva)
        return self.b.mall("forsvar_sektor", namn=namn, n=k + 1)

    def _forsta_kurva(self, k):
        """Namnet pa forsta kurvan i sektor k (0-2), fran kurvlistan och dina sektorgranser."""
        ref = self.coach.basta[0] if self.coach.basta else None
        t = self.t
        if ref is None or not t.banlangd or k not in ref.sektorstart:
            return None
        start = ref.sektorstart[k]
        slut = ref.sektorstart.get(k + 1, t.banlangd)
        d = start
        while d < slut:
            namn = self.coach.kurvor.etikett(t.bana, d, t.banlangd)
            if namn:
                return namn
            d += 50
        return None

    def _forsvar_text(self, idx, text):
        self._forsvar_sagt[idx] = time.time()
        return text

    def _ny_tystnad(self):
        self.tystnad = random.uniform(self.inst.TYSTNAD_MIN, min(self.inst.TYSTNAD_MAX, 57))

    def duell(self):
        """Bil inom DUELL_GAP s framfor eller bakom (spelets avstand)."""
        t = self.t
        if not t.ar_race():
            return False
        f, b = t.fram(), t.bak()
        return bool((f and f[1] < DUELL_GAP) or (b and b[1] < DUELL_GAP))

    def _tystnad_nu(self):
        """Adaptiv radio: langre tystnad de sista varven och efter "quiet", kortare
        pa lugna strakkor (ingen bil inom LUGNT_GAP s). Aldrig over TYSTNAD_MAX: han
        pratar minst en gang per minut, aven i en duell (dar valjer han bara det viktiga)."""
        t, faktor = self.t, 1.0
        if t.ar_race():
            kvar = t.varv_kvar()
            if kvar is not None and kvar <= SLUT_VARV:
                faktor *= SLUT_FAKTOR
            elif self.duell():
                faktor *= DUELL_FAKTOR
            else:
                f, b = t.fram(), t.bak()
                if (not f or f[1] > LUGNT_GAP) and (not b or b[1] > LUGNT_GAP):
                    faktor *= LUGNT_FAKTOR
        if self.tyst_antal >= 2:
            faktor *= TYST_FAKTOR
        return min(min(57.0, self.inst.TYSTNAD_MAX), self.tystnad * faktor)

    def tyst_begard(self):
        """Du sa "quiet" / "leave me alone" (raknas for den adaptiva radion)."""
        self.tyst_antal += 1

    # ---------- Handelser ----------
    def startfas(self, nu=None):
        """Pa griden, under ljusen och de forsta 20 s: bara kritiskt far sagas."""
        t = self.t
        if not t.ar_race():
            return False
        if not t.start_gjord():
            return True
        return t.lampor_ute and (nu or time.time()) - t.lampor_ute_tid < 20

    def situation(self, sit, prio=None):
        nu = time.time()
        if sit in ("position_gained", "position_lost"):
            if not self.t.ar_race():
                return              # version aw: ingen kamp om platser i traning och kval
            self.ovtk_tid = nu      # vanta tills placeringen hallit (se _position_koll)
            return
        if sit == "fastest_lap" and self.t.ar_tidskorning():
            return                  # time trial: PB/sessionsbasta sags fran spelets tider
        if sit == "fastest_lap" and self._samma_varv(self._varvberom_tid, nu):
            # Version ak: samma varv har redan fatt berom, aven efter en flashback
            # (loggen 10:58:35 "benchmark", flashback, 10:58:50 "That's a personal best")
            print("  [varv] samma varv har redan fatt berom")
            return
        if (self.startfas(nu) or self.t.i_depan()) and (prio or self.b.prio.get(sit, 3)) > 1:
            if sit == "tyre_wear":
                return                      # nya dack pa vag: inaktuellt
            if sit not in self._uppskjutna:
                self._uppskjutna.append(sit)   # sags nar starten ar overstanden
            return
        if sit == "fastest_lap" and self.t.ar_race():
            self._snabbaste_varv(nu, prio)
            return
        self._sag_situation(sit, prio)

    def _varvtid_nu(self):
        v = self.h.varv[-1]["tid"] if self.h.varv else None
        return v if v and v > 20 else 90.0

    def _samma_varv(self, tid_sagt, nu):
        """Version ak: galler ett berom vid tid_sagt samma varv som nu? Inom SNABBAST_SAMMA
        s, eller en flashback sedan dess och mindre an ett varv emellan."""
        if tid_sagt is None:
            return False
        if nu - tid_sagt < SNABBAST_SAMMA:
            return True
        return self._fb_tid > tid_sagt and nu - tid_sagt < self._varvtid_nu()

    def _snabbaste_varv(self, nu, prio=None):
        """Version ak: forsta snabbaste varvet i racet med en hel replik, sedan en kort rad.
        Varvet efter ett snabbaste varv sags inget (racet 11:41: tre ganger pa fem varv)."""
        forra = self._snabbast
        self._varvberom_tid = nu
        if forra is None:
            self._snabbast = (nu, 1)
            self._sag_situation("fastest_lap", prio)
            return
        self.berattelse.snabbaste_varv()
        if nu - forra[0] < SNABBAST_IGEN * self._varvtid_nu():
            print("  [varv] snabbaste varvet igen, varvet efter: inget sags")
            return
        self._snabbast = (nu, forra[1] + 1)
        self.mall("snabbast_igen", amne="snabbt_varv")

    def _skada_upprepas(self, nu):
        """Version ak: samma skada som sades fore en flashback (inom FLASHBACK_MINNE s och
        inte minst 10 % storre) sags inte igen. Loggen 10:54-10:58: fem skaderapporter."""
        ny = self.t.ny_skada
        if not ny:
            return False
        del_, procent = ny
        forra = self._fb_skada.get(del_)
        if (forra and forra[0] < self._fb_tid and nu - forra[0] < FLASHBACK_MINNE
                and procent < forra[1] + 10):
            print(f"  [flashback] {del_} {procent} % sades fore flashbacken, inte igen")
            return True
        return False

    def _skada_igen(self, nu):
        """Version ao: en del som redan ar svart skadad (sagd over SKADA_STOR %) far en kort
        rad vid nasta small, inte hela beskrivningen (loggen 21:06-21:11: fyra ganger)."""
        from dack import DEL_NYCKEL, SKADA_STOR
        ny = self.t.ny_skada
        if not ny:
            return False
        del_, procent = ny
        grupp = DEL_NYCKEL.get(del_, del_)
        if grupp in self._skada_stor and self._skada_stor[grupp] > self._fb_tid:
            self.mall("skada_igen", prio=2, amne="damage", del_=DEL_ORD.get(grupp, "car"))
            self.senast_sit["damage"] = nu
            return True
        if procent >= SKADA_STOR:
            self._skada_stor[grupp] = nu
        return False

    def _sag_situation(self, sit, prio=None):
        nu = time.time()
        if nu - self.senast_sit.get(sit, 0) < self.inst.PAUS.get(sit, 20):
            return
        if sit in BEROM and nu - self._berom_tid < BEROM_PAUS:
            return                          # ett berom racker
        if sit == "position_gained" and self._gult(nu):
            return                          # version aw (loggen 2026-12-22 20:43:33)
        if (sit == "damage" and self.t.ar_race() and self.t.varv_kvar() == 1
                and self.t.ny_skada and self.t.ny_skada[1] < SKADA_LUGN):
            # Version aw: latt skada strax fore mal (loggen 2026-12-23 19:22:48)
            print(f"  [skada] {self.t.ny_skada[0]} {self.t.ny_skada[1]} %, sista varvet: sags inte")
            return
        if (sit == "position_lost"
                and nu - getattr(self.tavling, "stor_kontakt_tid", -1e9) < STOR_KONTAKT):
            return                          # lagesrapporten efter krocken tar det
        if sit == "position_lost" and self._incident is not None:
            return                          # version at: lagesrapporten efter spinnen tar det
        utan = None
        if sit == "damage" and nu - self._fb_tid < FB_DATA_PAUS:
            # Version aq: direkt efter en flashback kan skadan vara gammal data (loggen
            # 2026-11-28 19:29:58). Den kontrolleras igen nar pausen gatt.
            self._skada_efter_fb = (self.t.ny_skada, prio)
            return
        if sit == "damage" and self._skada_upprepas(nu):
            return
        if sit == "damage" and self._skada_igen(nu):
            return
        if sit == "damage":
            utan = FRAGAR_I_REPLIK          # bilfragan kommer efter nagra kurvor (version ah)
            if self.t.ny_skada and self.t.ny_skada[1] < SKADA_LUGN:
                utan = f"{DRAMATISK}|{FRAGAR_I_REPLIK}"   # liten skada: ingen dramatik
            elif self._vinge_box_lage():
                # Version aj: framvingen ar trasig och det finns varv kvar: ingen
                # "manage it for now" (loggen 20:10:41), vingfragan kommer direkt efter
                utan = f"{FORTSATT}|{FRAGAR_I_REPLIK}"
            if nu - getattr(self.tavling, "senaste_kontakt_tid", -1e9) > KONTAKT_NYSS:
                # Version at: ingen kontakt nyss, ingen "that knock" (loggen 2026-12-05
                # 19:37:08: 49 s efter kontakten)
                utan = f"{utan}|{KONTAKT_ORD}"
        text = self.b.replik(sit, utan=utan)
        if not text:
            return
        prio = prio or self.b.prio.get(sit, 3)
        villkor = efter = None
        fordrojning = 0.0
        if sit in ("position_gained", "position_lost"):
            jag = self.t.jag()
            pos = jag.pos if jag else None
            villkor = lambda: (self.t.jag() is not None and self.t.jag().pos == pos
                               and not (sit == "position_gained" and self._gult(time.time())))
        if sit == "damage":
            self.skada_tid = nu
            ny = self.t.ny_skada
            redan = False                   # version ah: skaderepliken fragar aldrig sjalv
            text = self._skada_med_effekt(text)
            fraga = self.samtal.bunden(lambda: self._fraga_skada(redan))
            fordrojning = INCIDENT_VANTA

            def efter(spelad, ny=ny, nu=nu):
                # Version av: skadan raknas som sagd forst nar den horts. Stryks den (paus,
                # flashback) far nasta krasch sagas direkt, inte "sades fore flashbacken".
                if spelad:
                    if ny:
                        self._fb_skada[ny[0]] = (nu, ny[1])
                    fraga()
                elif self.senast_sit.get("damage") == nu:
                    self.senast_sit.pop("damage", None)
        amne = "position" if sit.startswith("position") else sit
        if sit == "fastest_lap" and self.t.ar_race():
            self.berattelse.snabbaste_varv()
        if sit == "rain_coming" and self._regn_info():
            return                          # regnets ankomst i minuter sags i _regn_koll
        if self.radio.sag(text, prio, amne=amne, villkor=villkor, efter=efter,
                          fordrojning=fordrojning):
            self.senast_sit[sit] = nu
            if sit in BEROM:
                self._berom_tid = nu
            if sit.startswith("position"):
                self.position_sagd = nu

    def _gult(self, nu):
        """Version aw: gul flagga nu, eller nyss (den blinkar)."""
        return self.t.fia_flagga == 3 or nu - self.gul_tid < GUL_BEROM

    def _vinge_box_lage(self):
        """Race, framvingen kraftigt skadad och mer an ett varv kvar."""
        if not self.t.ar_race() or self.samtal.box_varv is not None:
            return False
        sk = self.t.skador or {}
        vinge = max(sk.get("front left wing", 0), sk.get("front right wing", 0))
        return vinge >= SKADA_STOR and vinge_lonar(vinge, self.t.varv_kvar())

    def _skada_med_effekt(self, text):
        """Skaderepliken + vilken del och vad den gor ('Front left wing at 25 percent.
        You'll probably feel some understeer.'), fore en avslutande fraga."""
        from dack import skada_effekt
        ny = self.t.ny_skada
        if not ny:
            return text
        del_, procent = ny
        # Version aj: skadan i ord, inte procent (du kor). Procenten far du om du fragar.
        effekt = skada_effekt(self.b, del_, procent)
        if effekt and procent >= SKADA_STOR:
            tillagg = effekt                    # "That front wing is badly damaged ..."
        else:
            tillagg = " ".join(x for x in (self.b.mall("skada_del_ord", **{"del": del_,
                                                                          "grad": skada_grad(procent)}),
                                           effekt) if x)
        if not tillagg:
            return text
        meningar = re.split(r"(?<=[.!?])\s+", text.strip())
        if len(meningar) > 1 and FRAGANDE.search(meningar[-1]):
            return " ".join(meningar[:-1] + [tillagg, meningar[-1]])
        return f"{text} {tillagg}"

    def _position_koll(self, nu):
        """Spelet rapporterar en omkorning sa fort nosen ar fore, aven sida vid sida.
        Vi raknar den forst nar den nya placeringen hallit i BEKRAFTA_SEK sekunder."""
        jag = self.t.jag()
        if not jag or not jag.pos:
            return
        for i, b in enumerate(self.t.bilar):
            if not b or i == self.t.spelare:
                continue
            # Version au: bara nar en aktiv bil just svanger in. En bil som brutit star i
            # garaget med pit-status hela tiden och fick aran for varje omkorning
            # (loggen 2026-12-09 17:47-17:50: "Hulkenberg has pitted" sex ganger).
            if b.pit and not self._depa_forra.get(i, 0) and b.resultat == 2:
                self._depa_sedd[i] = nu
                self._depa_namngiven.discard(i)      # ett nytt stopp far namnas igen
                self._depa_berattelse.discard(i)
            self._depa_forra[i] = b.pit
        if jag.pos != self.ny_pos:
            self.ny_pos, self.ny_pos_tid = jag.pos, nu
            return
        if nu - self.ny_pos_tid < BEKRAFTA_SEK or jag.pos == self.stabil_pos:
            return
        forra, self.stabil_pos = self.stabil_pos, jag.pos
        self._pos_logg = [x for x in self._pos_logg if nu - x[0] < 120] + [(nu, jag.pos)]
        if forra is not None and jag.pos < forra and self.t.ar_race():
            # Loggen 2026-11-07: "Well done, up one" nar Russell gick i depan
            # Version an: bilen som just hamnat narmast bakom dig, inte den forsta
            # som syntes i depan (loggen 18:23-18:26: "Norris has pitted" sex ganger)
            # Version au: en bil som redan namnts far inte aran igen (ingen reserv)
            depa = [i for i, sedd in self._depa_sedd.items()
                    if nu - sedd < 20 and self.t.bilar[i].pos > jag.pos
                    and i not in self._depa_berattelse]
            if depa:
                # Version av: berattelsen vet att platserna kom fran andras stopp
                self._depa_berattelse.update(depa)
                self.berattelse.depa_vinst(jag.varv, min(len(depa), forra - jag.pos))
            nya = [i for i, sedd in self._depa_sedd.items()
                   if nu - sedd < 20 and self.t.bilar[i].pos > jag.pos
                   and i not in self._depa_namngiven]
            if nya:
                vem = min(nya, key=lambda i: (self.t.bilar[i].pos, -self._depa_sedd[i]))
                self._depa_namngiven.add(vem)
                self.ovtk_tid = 0.0
                self.mall("depa_forbi", prio=3, amne="position",
                          namn=self.r.namn(vem, "fram"), pos=jag.pos)
                self.position_sagd = nu
                return
        if forra is None or self.ovtk_tid < self.ny_pos_tid - 10:
            return      # ingen omkorning pa banan (t.ex. nagon annan gick i depan)
        self.ovtk_tid = 0.0
        if nu - self.position_sagd < getattr(self.inst, "POSITION_PAUS", 25):
            return      # dueller fram och tillbaka: inte varje byte
        if self._tapp_storlek(nu) >= TAPP_GRANS:
            return      # stort tapp: _tapp_koll sager en replik for hela handelsen
        sit = "position_gained" if jag.pos < forra else "position_lost"
        self.senast_sit.pop(sit, None)
        self._sag_situation(sit)

    # ---------- Fragor till foraren ----------
    def _fraga_skada(self, redan_fragat):
        """Kors forst nar skaderepliken faktiskt hörts."""
        s, b = self.samtal, self.b

        def vinge_nu():
            return max((self.t.skador or {}).get(k, 0) for k in ("front left wing", "front right wing"))

        def kan_byta(vinge):
            # Version ak: inte med 3 varv kvar eller farre, utom vid extrem skada
            # (loggen 10:57:05: "box for a new front wing?" med 2-3 varv kvar)
            return (self.t.ar_race() and s.box_varv is None
                    and vinge_lonar(vinge, self.t.varv_kvar()))

        def dalig():                        # skadan kan ha vuxit sedan repliken
            if s.box_varv is not None:
                return b.mall("svar_skada_dalig_box")   # stoppet ar redan bestamt
            vinge = vinge_nu()
            if vinge >= 20 and kan_byta(vinge):
                self.vinge_fragad = vinge
                return s.foljdfraga("fraga_vinge", {
                    "ja": s.planera_box, "nej": lambda: b.mall("svar_stanna_ute")})
            return b.mall("svar_skada_dalig")
        svar = {"bra": lambda: b.mall("svar_skada_bra"), "dalig": dalig}
        if redan_fragat:
            s.vanta_svar("fraga_bil", svar)         # repliken fragade sjalv (bara i tester)
        elif vinge_nu() >= 30 and kan_byta(vinge_nu()):
            self._vinge_fraga(efter_skada=True)     # tydlig vingskada: fraga om vingen direkt
        else:
            self.planera_bilfraga(svar)            # "how's the car" efter nagra kurvor

    def planera_bilfraga(self, svar):
        """Version ah: efter krock eller skada fragar han om bilen forst nar du hunnit kanna:
        BILFRAGA_VANTA s, minst en sektorgrans, inte i en duell och inte om du redan sagt
        nagot om bilen."""
        self._bilfraga = {"tid": time.time(), "svar": svar, "sektor": self.t.sektor,
                          "passerat": False}

    def _bilfraga_koll(self, nu):
        f, s = self._bilfraga, self.samtal
        if not f:
            return
        if nu - f["tid"] > BILFRAGA_MAX or s.bil_kommentar_tid > f["tid"]:
            self._bilfraga = None
            return
        # Version aj: vantan raknas fran det SENASTE som hant (kontakt, avakning, skada).
        # Loggen 20:10:57: fragan kom 14 s efter den senaste kontakten.
        senast = max(f["tid"], getattr(self.tavling, "senaste_kontakt_tid", -1e9),
                     self.t.incident_tid or -1e9, self.skada_tid or -1e9)
        if senast > f["tid"]:
            f["tid"], f["sektor"], f["passerat"] = senast, self.t.sektor, False
        if self.t.sektor != f["sektor"]:
            f["passerat"] = True
        if (nu - f["tid"] < BILFRAGA_VANTA or not f["passerat"] or self.duell_nara()
                or self._ingen_bilfraga()):
            return
        if s.stall_fraga("fraga_bil", f["svar"], prio=3):
            self._bilfraga = None

    def _depa_varv(self):
        """Version aq: in- eller utvarv, eller i depan. Ingen "how's the car?" da (loggen
        2026-11-28 19:13:19: 12 s efter stoppet, "I'm not even out of the pit")."""
        jag = self.t.jag()
        return bool(jag and (jag.pit or jag.forarstatus in (2, 3)))

    def _ingen_bilfraga(self):
        """Version ar: inte pa in-/utvarvet och inte pa sista varvet i ett race (loggen
        2026-11-29 11:25:23: "How does the car feel?" sekunder fore malgang).
        Version as: inte heller strax efter en avakning, kontakt eller vaggtraff, du maste
        hinna kanna pa bilen (loggen 2026-12-03 19:08:21, 20:21:18, 20:30:00)."""
        kvar = self.t.varv_kvar() if self.t.ar_race() else None
        if self._depa_varv() or (kvar is not None and kvar <= 1):
            return True
        senast = max(self.t.incident_tid or -1e9,
                     getattr(self.tavling, "senaste_kontakt_tid", -1e9),
                     getattr(self.tavling, "vagg_tid", -1e9))
        return time.time() - senast < BILFRAGA_VANTA

    def duell_nara(self):
        """Bil inom en sekund framfor eller bakom (spelets avstand)."""
        fr, ba = self.t.fram(), self.t.bak()
        return bool((fr and fr[1] < 1.0) or (ba and ba[1] < 1.0))

    def _vader_fraga(self, lage, hord=None):
        s, b = self.samtal, self.b

        def box(svarskod):
            def ja():
                s.planera_box()
                return b.mall(svarskod)
            return ja
        stanna = lambda: b.mall("svar_stanna_ute")
        if lage == "slicks_lattregn":
            inters = {"ja": box("svar_box_inters"), "nej": stanna}
            return s.stall_fraga("fraga_regn_latt", {
                "bra": lambda: b.mall("svar_stanna_ute_latt"),
                "dalig": lambda: s.foljdfraga("fraga_regn", inters)}, prio=2, vid_hord=hord)
        if lage == "slicks_tungt":
            return s.stall_fraga("fraga_regn", {"ja": box("svar_box_inters"), "nej": stanna},
                                 prio=2, vid_hord=hord)
        if lage == "slicks_storm":
            return s.stall_fraga("fraga_storm", {"ja": box("svar_box_wets"), "nej": stanna},
                                 prio=2, vid_hord=hord)
        if lage == "inters_storm":
            wets = {"ja": box("svar_box_wets"), "nej": lambda: b.mall("svar_stanna_ute_inters")}
            return s.stall_fraga("fraga_inters_storm", {
                "bra": lambda: b.mall("svar_stanna_ute_inters"),
                "dalig": lambda: s.foljdfraga("fraga_wets", wets)}, prio=2, vid_hord=hord)
        if lage == "vatt_torrt":
            return s.stall_fraga("fraga_torkar", {"ja": box("svar_box_slicks"), "nej": stanna},
                                 prio=3, vid_hord=hord)
        return False

    def _regn_for_sent(self, lage):
        """Version aw: latt regn och hogst tva varv kvar, ett stopp lonar sig inte (loggen
        2026-12-23 20:14:30). Kraftigt regn fragar han om anda."""
        kvar = self.t.varv_kvar()
        return lage == "slicks_lattregn" and kvar is not None and kvar <= REGN_FRAGA_KVAR

    def _fragor(self, nu):
        s, t = self.samtal, self.t
        lage = self.r.vader_dack_lage()
        if lage != self.vader_lage:
            self.vader_lage, self.vader_lage_sedan = lage, nu
        if not t.ar_race() or s.box_varv is not None or s.upptagen_av_fraga():
            return
        if (lage and nu - self.vader_lage_sedan >= VADER_STABIL[lage]
                and nu - self.vader_fragad.get(lage, -1e9) > VADER_FRAGA_PAUS
                and not self._regn_for_sent(lage)):
            self._vader_fraga(lage, lambda: self.vader_fragad.__setitem__(lage, time.time()))
            return
        if self._vinge_fraga():
            return
        slitage = self.r._slitage()
        if slitage:
            w = max(slitage)
            if w < 20:
                self.dack_fragad = False
            elif w >= 60 and not self.dack_fragad and self.radio.ledig():
                b = self.b

                def dalig():
                    return s.foljdfraga("fraga_box", {
                        "ja": s.planera_box, "nej": lambda: b.mall("svar_stanna_ute")})
                s.stall_fraga("fraga_dack", {"bra": lambda: b.mall("svar_dack_bra"),
                                             "dalig": dalig}, slitage=round(w),
                              vid_hord=lambda: setattr(self, "dack_fragad", True))

    def _punktering_med_vinge(self, v):
        """Version at: punkteringen kraver stopp. En vingfraga som vantar pa svar eller
        ligger i kon slangs, och ordern sager att vingen byts ocksa (loggen 2026-12-05
        19:15:15 "Do you want to box for a new front wing?" och 19:15:17 "Puncture ...")."""
        s = self.samtal
        skador = self.r._skador() or self.t.skador or {}
        vinge = max(skador.get("front left wing", 0), skador.get("front right wing", 0))
        fragad = (s.fraga and s.fraga.get("kod") == "fraga_vinge") or s.fraga_koad == "fraga_vinge"
        if fragad:
            if s.fraga_koad == "fraga_vinge":
                self.radio.kasta_amne("fraga")
                s.fraga_koad = None
            if s.fraga and s.fraga.get("kod") == "fraga_vinge":
                s.fraga = None
        if not fragad and vinge < 30:
            return False
        text = " ".join(x for x in (self.b.mall("dack_punktering", hjul=v.get("hjul")),
                                    self.b.mall("punktering_vinge_ocksa")) if x)
        self.vinge_fragad = max(self.vinge_fragad, vinge)   # ingen ny vingfraga direkt efter
        self.radio.sag(text, 1, amne="dack_skada")
        self.senast_sit["dack_punktering"] = time.time()
        return True

    def _vinge_fraga(self, efter_skada=False):
        """Tydlig framvingeskada: fraga om ny vinge (en gang per +15 % skada)."""
        s, b = self.samtal, self.b
        nu = time.time()
        if not efter_skada and nu - self.skada_tid < 15:
            return False                    # skadeanropet staller sina egna fragor
        if (not efter_skada and nu - self._session_start < VINGE_SESSION_VANTA
                and self.skada_tid < self._session_start):
            # Version au: skadan fanns redan nar sessionen borjade, ingen ny skada (loggen
            # 2026-12-09 18:22:51: "Shall we change the front wing?" direkt efter omstarten)
            return False
        skador = self.r._skador()
        if not skador:
            return False
        vinge = max(skador.get("front left wing", 0), skador.get("front right wing", 0))
        if vinge < 10:
            self.vinge_fragad = 0
        if (vinge < 30 or vinge < self.vinge_fragad + 15
                or not vinge_lonar(vinge, self.t.varv_kvar())):
            return False
        return s.stall_fraga("fraga_vinge", {"ja": s.planera_box,
                                             "nej": lambda: b.mall("svar_stanna_ute")}, prio=2,
                             vid_hord=lambda: setattr(self, "vinge_fragad", vinge))

    def stallchef(self, kod, prio=2, order=False, behall=False, livstid=None, **v):
        """Version al: stallchefen (vctk-talare i samma rostmodell, se installningar.py).
        Han hors sallan: vinst, pall och hogst en skarp order per race eller pass."""
        if order and self.chef_order_sagd:
            return False
        text = self.b.mall(kod, **v)
        if not text or not self.radio.sag(text, prio, amne=kod, behall=behall, livstid=livstid,
                                          roll="stallchef"):
            return False
        if order:
            self.chef_order_sagd = True
        return True

    def mall(self, kod, prio=3, amne=None, behall=False, villkor=None, **v):
        nu = time.time()
        if nu - self.senast_sit.get(kod, 0) < self.inst.PAUS.get(kod, 0):
            return False
        text = self.b.mall(kod, **v)
        if text and self.radio.sag(text, prio, amne=amne or kod, behall=behall,
                                   villkor=villkor):
            self.senast_sit[kod] = nu
            return True
        return False

    def sag_hort(self, kod, prio=3, amne=None, vid_hord=None, vid_tappad=None, villkor=None,
                 **v):
        """Som mall(), men vid_hord kors forst nar repliken faktiskt spelats, och
        vid_tappad om den slangdes (PTT, for gammal, tystad). Returnerar True om koad."""
        text = self.b.mall(kod, **v)
        if not text:
            return False

        def efter(spelad):
            if spelad and vid_hord:
                vid_hord()
            elif not spelad and vid_tappad:
                vid_tappad()
        return self.radio.sag(text, prio, amne=amne or kod, villkor=villkor,
                              efter=self.samtal.bunden(efter))

    def varv_klart(self, v):
        self.fokus.varv_klart(v)            # version al: red mist (bara loggen)
        self.energi.varv_klart(v)
        self.coach.varv_klart(v)
        self.taktik.varv_klart(v)
        self._minne_varv(v)
        if self.t.ar_race():
            self.traning.spara_varv(v, "race")    # version at: utveckling per bana
        st, forra_st = v.get("sessionstid"), self._varv_st
        self._varv_st = st
        misstankt = bool(st is not None and forra_st is not None and v["tid"] > 0
                         and 0 <= st - forra_st < VARV_MISSTANKT * v["tid"])
        if misstankt:
            # Loggen 2026-11-07: tva varvtider med 11 s mellanrum. Bara en per varv.
            print(f"  [varv] varv {v['nr']} ({v['tid']:.3f}) klart {st - forra_st:.1f} s efter "
                  f"forra, misstankt (varvtiden sags inte)")
        depa = self.t.i_depan()             # mallinjen ligger ofta i depan: bara sista varvet
        if self.t.ar_race() and self.t.varv_totalt:
            kvar = self.t.varv_totalt - v["nr"]
            if kvar == 1 and not self.sista_sagt:
                self.sista_sagt = self._sista_varvet()
            elif kvar in (2, 3, 5, 10) and not depa and kvar not in self._kvar_sagda:
                if self.mall("varv_kvar", amne="varv_kvar", kvar=kvar):
                    self._kvar_sagda.add(kvar)      # inte igen efter en flashback
                self.amne_tid["varv_kvar"] = time.time()
        if not self.t.ar_race() and not depa and not v["pit"] and v["tid"] > 0 and not misstankt:
            self._varvtid = (time.time() + VARVTID_VANTA, v["nr"])   # sags strax, se tick
        basta = [x["tid"] for x in self.h.varv[:-1] if self.h.ren(x)]
        if self.t.ar_tidskorning():
            return              # time trial: spelets egna basta tider (paket 14), se tt_basta
        # Version ak: ett berom per varv, aven efter en flashback (se _samma_varv)
        snabbast_nyss = self._samma_varv(self._varvberom_tid, time.time())
        if (not depa and self.h.ren(v) and v["tid"] > 0 and self.h.varv and self.h.varv[-1] is v
                and len(basta) >= 2 and v["tid"] < min(basta) and not snabbast_nyss):
            self._varvberom_tid = time.time()
            rekord = self.minne.basta_racevarv(self.t.bana)
            if rekord and v["tid"] < rekord and "basta_nagonsin" not in self._minne_sagt:
                self._minne_sagt.add("basta_nagonsin")      # basta racevarvet har nagonsin
                if self.mall("minne_basta_nagonsin_kort", amne="snabbt_varv"):
                    self._berom_tid = time.time()   # version aw: raknas som ett berom
            else:
                self.mall("nytt_basta_kort", amne="snabbt_varv")   # version aj: utan tid
            self.amne_tid["tempo"] = time.time()

    def tt_basta(self, typ, forra_ms, ny_ms):
        """Time trial: nytt personbasta eller basta i sessionen, enligt spelet (paket 14)."""
        if not self.t.ar_tidskorning():
            return
        self._pb_tid = time.time()
        if typ == "nytt_pb":
            self.minne.tt_pb_setup(self.t.bana, ny_ms, self.t.setup)
            self._pb_sagt = ny_ms
            self._tt_sb = None              # version ak: PB:t sager det, inte "basta i passet"
            # Version aj: bara skillnaden i ord (loggen 19:51:59 \"1 30.037, 0.184 quicker\")
            d = tiondelar((forra_ms - ny_ms) / 1000) if forra_ms else None
            if d:
                self.mall("tt_nytt_pb_kort", prio=2, amne="snabbt_varv", diff=d)
            else:
                self.mall("tt_nytt_pb_liten", prio=2, amne="snabbt_varv")
        elif ny_ms != getattr(self, "_pb_sagt", None):
            # Version ak: vantar TT_SB_VANTA s. Kommer PB for samma varv sags bara det
            # (loggen 11:35:56 "Quickest this session" och 11:35:59 "That's a PB!")
            d = tiondelar((forra_ms - ny_ms) / 1000) if forra_ms else None
            self._tt_sb = (time.time() + TT_SB_VANTA, ny_ms, d)
        self.amne_tid["tempo"] = time.time()

    def _tt_sb_koll(self, nu):
        if not self._tt_sb or nu < self._tt_sb[0]:
            return
        _, ny_ms, d = self._tt_sb
        self._tt_sb = None
        if ny_ms == getattr(self, "_pb_sagt", None):
            return
        if d:
            self.mall("tt_nytt_sessionsbasta_kort", prio=2, amne="snabbt_varv", diff=d)
        else:
            self.mall("tt_nytt_sessionsbasta_liten", prio=2, amne="snabbt_varv")

    def _sista_varvet(self):
        """Version ap: bilen framfor inom en sekund pa sista varvet -> ga for det, inte
        "nice and steady" (loggen 21:08:54, 0,9 s bakom ledaren)."""
        f, jag = self.r.fram_info(), self.t.jag()
        pall = jag and jag.pos == 4             # P4: pallrepliken (fokus) tar det i stallet
        skyddad = bool(f and self.stallorder.skyddad(f["idx"]))      # version ar
        if f and 0 < f["gap"] <= SISTA_ATTACK_GAP and not pall and not skyddad:
            if self.mall("sista_varvet_attack", prio=2, amne="varv_kvar",
                         namn=self.r.namn(f["idx"], "fram")):
                self.sista_attack = True
                self.attack_tid = time.time()
                return True
        text = self.mall("sista_varvet", prio=2, amne="varv_kvar")
        if text:
            self._tidy_tid = time.time()
        return text

    def flagga(self):
        """Ledaren har tagit flaggan: vi ar pa sista varvet (om vi inte redan gatt i mal)."""
        jag = self.t.jag()
        if self.t.ar_race() and jag and jag.resultat == 2 and not self.sista_sagt:
            self.sista_sagt = self._sista_varvet()

    def malgang(self):
        """Vi har sjalva gatt i mal. Tonen beror pa placeringen (se rapporter.malgang)."""
        self.radio.rensa_rutin()            # inget gammalt avstand efter mallinjen
        if not self.t.ar_race():
            # Version aw: traning och kval ar inget race. Ingen vinst, ingen stallchef
            # (loggen 2026-12-23 19:57:58 "You've won it" efter en traning)
            text = self.r.pass_slut()
            if text:
                self.radio.sag(text, 2, amne="malgang", behall=True, livstid=20)
            return
        text = self.r.malgang()
        self._spara_race()
        story = self.berattelse.text()
        if not story:                       # for lite hande: den korta genomgangen som forut
            genomgang = self.r.genomgang()
            if text and genomgang:
                text = f"{text} {genomgang}"
        if text:
            self.radio.sag(text, 2, amne="malgang", behall=True, livstid=20)
        jag = self.t.jag()
        if jag and jag.pos and jag.pos <= 3:
            # Version al: stallchefen efter vinst eller pall
            self.stallchef("stallchef_vinst" if jag.pos == 1 else "stallchef_pall",
                           behall=True, livstid=30, pos=jag.pos)
        if story:
            self.radio.sag(f"{self.b.mall('berattelse_intro')} {story}", 2, amne="berattelse",
                           behall=True, livstid=60, fordrojning=BERATTELSE_VANTA)

    def _spara_race(self):
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag:
            return
        rena = [v["tid"] for v in self.h.varv if self.h.ren(v)]
        self.minne.spara_race(t.bana, rena, jag.pos, jag.grid, t.varv_totalt,
                              self.taktik.forlust)

    def _forstart(self, nu):
        """Fore starten, bara med formationsvarv: hela genomgangen, aldrig under startljusen.
        Utan formationsvarv ar griden bara ca 1 s i F1 25, sa da ar han tyst till starten."""
        t = self.t
        if self.start_sagt or self._start_koad or not t.ar_race() or t.start_gjord():
            return
        if not (t.sc_status == 3 or t.formationsvarv) or t.startljus:
            return
        if (self._start_forsok >= START_FORSOK or nu < self._start_igen
                or self.aktiv_sedan is None or nu - self.aktiv_sedan < 1):
            return
        text = self.r.forstart(minne=self._minne_forstart())
        if not text:
            return
        self._start_forsok += 1
        print(f"  {time.strftime('%H:%M:%S')} [start] genomgangen koas")

        def efter(spelad):
            self._start_koad = False
            if spelad:
                self.start_sagt = True
            else:
                self._start_igen = time.time() + START_IGEN   # t.ex. avbruten av PTT: igen strax
                print(f"  {time.strftime('%H:%M:%S')} [start] hann inte sagas")
        if self.radio.sag(text, 2, amne="start", livstid=30, efter=self.samtal.bunden(efter),
                          villkor=lambda: not t.start_gjord() and not t.startljus):
            self._start_koad = True

    def utgang(self):
        """Du har brutit loppet (spelet: retired / did not finish)."""
        if time.time() - getattr(self.samtal, "retire_tid", 0) < 180:
            return                          # han har redan svarat pa ditt "retire"
        if self.t.ar_race():
            text = self.b.mall("utgang")
            if text:
                self.radio.sag(text, 2, amne="malgang", behall=True, livstid=20)

    # ---------- Flaggor (spelets flagga for var bil) ----------
    def fia_flagga(self, data):
        forra, ny = data
        nu, t = time.time(), self.t
        if t.ar_race() and not t.start_gjord():
            return                                          # griden/formationsvarvet
        if ny == 3:                                         # gul: avgors efter GUL_VANTA s
            if forra != 3:
                self.gul_start = nu
            if nu - self.gul_tid > 10 and self._gul_beslut is None:
                self._gul_beslut = nu + GUL_VANTA
            self.gul_tid = nu                               # blinkande gul: inte om och om igen
        elif forra == 3 and ny in (0, 1):                   # gron efter en gul som sagts
            if self.gul_sagd and nu - self.gul_start >= 3 and nu - self.gron_tid > 20:
                self.gul_sagd = False
                self.gron_tid = nu
                self.radio.sag(self.b.mall("gron_flagga"), 3, amne="fia_flagga",
                               villkor=lambda: t.fia_flagga in (0, 1))
        elif ny == 2 and nu - self.bla_tid > 20:            # bla: blir varvad
            self.bla_tid = nu
            self.radio.sag(self.b.mall("bla_flagga"), 2, amne="fia_flagga",
                           villkor=lambda: t.fia_flagga == 2)

    def _gul_koll(self, nu):
        """Gul flagga: ar det du sjalv som ar av banan eller star still? Da ingen gul
        flagga (och ingen gron efterat), bara ett lugnt \"you okay?\"."""
        if self._gul_beslut is None or nu < self._gul_beslut:
            return
        t = self.t
        if t.fia_flagga != 3:
            if nu - self.gul_tid > 10:
                self._gul_beslut = None             # den gula ar over
            return                                  # blinkar: vanta pa nasta gula
        self._gul_beslut = None
        if t.egen_incident(nu):
            self.gul_sagd = False
            if (nu - self.egen_sagd > EGEN_PAUS and nu - self.skada_tid > 10
                    and nu - self.tavling.kontakt_sagd > 10):
                def efter(spelad, nu=nu):
                    if not spelad and self.egen_sagd == nu:
                        self.egen_sagd = -1e9     # version av: struken, far sagas igen
                if self.radio.sag(self.b.mall("egen_incident"), 2, amne="egen_incident",
                                  livstid=6, fordrojning=INCIDENT_VANTA, efter=efter):
                    self.egen_sagd = nu
            return
        if self.radio.sag(self.b.mall("gul_flagga"), 1, amne="fia_flagga",
                          villkor=lambda: t.fia_flagga == 3 and not t.egen_incident()):
            self.gul_sagd = True

    # ---------- Spinn / stort positionstapp ----------
    def _logga_placering(self, nu):
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or not jag.pos or t.i_depan():
            return
        if not self.pos_hist and t.lampor_ute and jag.grid and nu - t.lampor_ute_tid < TAPP_FONSTER:
            self.pos_hist.append((t.lampor_ute_tid, jag.grid))   # startplatsen raknas
        if not self.pos_hist or self.pos_hist[-1][1] != jag.pos:
            self.pos_hist.append((nu, jag.pos))
        while len(self.pos_hist) > 1 and nu - self.pos_hist[1][0] > TAPP_FONSTER:
            self.pos_hist.pop(0)

    def _tapp_storlek(self, nu):
        jag = self.t.jag()
        fore = [p for tid, p in self.pos_hist if nu - tid > TAPP_FONSTER]
        # placeringen vid fonstrets borjan (senaste fore) + alla byten inuti fonstret
        fonster = fore[-1:] + [p for tid, p in self.pos_hist if nu - tid <= TAPP_FONSTER]
        if not jag or not jag.pos or not fonster or nu - self.depa_sedan < 30:
            return 0
        return jag.pos - min(fonster)

    def _pos_fore(self, start):
        """Basta stabila placeringen fran INCIDENT_FORE s fore incidenten fram till den
        (version ai). Loggen 2026-11-09 18:43:58: placeringarna rann ivag med trasig vinge
        fore avakningen, och lagesbeskedet sa "Still P20, nothing lost"."""
        fore = [p for tid, p in self._pos_logg if tid <= start - INCIDENT_FORE]
        inne = [p for tid, p in self._pos_logg if start - INCIDENT_FORE < tid <= start]
        kand = fore[-1:] + inne
        return min(kand) if kand else None

    def _tapp_koll(self, nu):
        """Ett lugnande ord efter ett stort tapp, sedan beröm nar placeringarna kommer tillbaka."""
        jag = self.t.jag()
        if not self.t.ar_race() or not jag or not jag.pos or self.t.i_depan():
            return
        stabil = self.ny_pos == jag.pos and nu - self.ny_pos_tid >= 3
        n = self._tapp_storlek(nu)
        if n >= TAPP_GRANS and stabil and (self.tapp is None or nu - self.tapp["tid"] > 60):
            fran = jag.pos - n
            self.tapp = {"fran": fran, "botten": jag.pos, "tid": nu, "upp": 0}
            self.berattelse.tapp(jag.varv, n)      # version as: till berattelsen efter racet
            self.position_sagd = nu
            if nu - self._incident_tapp_tid < 20:
                return                      # lagesbeskedet efter incidenten sa det redan
            self._tapp_sagd_tid = nu
            efter = self.samtal.bunden(lambda spelad: spelad and self._fraga_skada(False))
            if langt_kvar(self.t.varv_kvar()) and random.random() < 0.5:
                text = self.b.mall("stort_tapp_langt", n=n)       # "long race": bara om det stammer
            else:
                text = self.b.mall("stort_tapp", n=n)
            self.radio.sag(text, 2, amne="position", efter=efter)
            return
        if self.tapp and stabil:
            self.tapp["botten"] = max(self.tapp["botten"], jag.pos)
            tillbaka = self.tapp["botten"] - jag.pos
            if tillbaka >= self.tapp["upp"] + TAPP_GRANS:
                self.tapp["upp"] = tillbaka
                self.position_sagd = nu
                self.radio.sag(self.b.mall("aterhamtning", n=tillbaka), 3, amne="position")
            if jag.pos <= self.tapp["fran"]:
                self.tapp = None            # helt tillbaka

    # ---------- Varje kvarts sekund ----------
    def tick(self, nu):
        if self.aktiv_sedan is None:
            self.aktiv_sedan = nu
        self.coach.prov(nu)                 # korcoachning: prover var 10:e meter
        if self.t.ar_race() and not self.t.start_gjord():
            self._forstart(nu)
            return                          # pa griden: bara genomgangen, sedan tyst
        self._gul_koll(nu)
        self.dack.matning(nu)
        self._logga_placering(nu)
        if self.startfas(nu):
            return                          # forsta kurvorna: ingen rutinradio
        self.setupjamfor.tick()
        self._garage_koll(nu)
        self._tt_sb_koll(nu)
        if self.t.i_depan():
            self._depa_koll(nu)
            return                          # i depan: bara depaanrop, kritiskt och svar till dig
        while self._uppskjutna:
            self._sag_situation(self._uppskjutna.pop(0))
        self._efter_depan(nu)
        self.tavling.tick(nu)
        self._tapp_koll(nu)
        self._box_koll()
        self._position_koll(nu)
        self._fragor(nu)
        self._varvtid_koll(nu)
        self._vader_byte(nu)
        self.rivaler.tick(nu)
        self.energi.tick(nu)
        self.stallorder.tick(nu)
        self._ideal_koll(nu)
        self.taktik.tick(nu)
        self._regn_koll(nu)
        self._minne_koll(nu)
        self._dack_koll(nu)
        self._incident_koll(nu)
        self.strategi.tick()
        self._bilfraga_koll(nu)
        self.fokus.tick(nu)
        self.samtal.senare_koll()
        self.samtal.kann_efter_koll()
        if nu < self.radio.tyst_till:
            return
        if (nu - self.radio.senaste_kommunikation >= self._tystnad_nu() and self.radio.ledig()
                and not self._sista_biten()):
            self._prata(nu)

    def _dack_koll(self, nu):
        """Dackskada direkt, blasor och temperaturer nar de hallit en stund (inte i depan,
        inte under starten). Temperaturfonstret galler bara slicks."""
        t, d = self.t, self.dack
        if nu - self._fb_tid < FB_DATA_PAUS:
            return                          # version aq: gammal data, jamfors efter pausen
        fb = getattr(self, "_skada_efter_fb", None)
        if fb:
            self._skada_efter_fb = None
            ny, s = fb[0], self.r._skador()
            if ny and s and s.get(ny[0], 0) >= ny[1]:
                self._sag_situation("damage", fb[1])
        larm = d.skada_larm()
        if larm:
            punktering = larm[0] == "dack_punktering"    # version aq: 100 % = punktering
            if not (punktering and self._punktering_med_vinge(larm[1])):
                self.mall(larm[0], prio=1 if punktering else 2, amne="dack_skada", **larm[1])
        larm = d.blasor_larm()
        if larm:
            self.mall(larm[0], prio=3, amne="dack_blasor", **larm[1])
        sc = t.sc_status in (1, 2)
        larm = d.sc_larm(nu, sc)
        if not sc:
            self._sc_kall_sagd = False
        elif larm and not self._sc_kall_sagd:
            self._sc_kall_sagd = self.mall(larm[0], prio=3, amne="dack_temp", **larm[1])
        larm = d.broms_larm(nu, not sc and not self._sista_biten())
        if larm and nu - self._broms_sagt > 240:
            if self.mall(larm[0], prio=3, amne="broms_temp", **larm[1]):
                self._broms_sagt = nu
        kan = not sc and t.dackalder is not None and t.dackalder >= 1 and not self._sista_biten()
        larm = d.temp_larm(nu, kan)
        if larm:
            kod, v = larm
            nyckel = v.pop("nyckel")
            ny = nyckel != self.amne_nyckel.get("dack_temp")
            # Version an: samma lage hogst TEMP_PAMINN ganger, sedan bara om det blivit
            # minst TEMP_SAMRE grader samre (loggen 18:20-18:32: "the fronts are cold" fyra ganger)
            antal, temp_forut = self._temp_paminn.get(nyckel, (0, None))
            samre = temp_forut is not None and abs(v["temp"] - temp_forut) >= TEMP_SAMRE and (
                (nyckel[0] == "kall" and v["temp"] < temp_forut)
                or (nyckel[0] == "varm" and v["temp"] > temp_forut))
            far = antal < TEMP_PAMINN or samre
            if far and (ny or nu - self.amne_tid.get("dack_temp", 0) > 240) and \
                    nu - self.amne_tid.get("dack_temp", 0) > 60:
                if self.mall(kod, prio=3, amne="dack_temp", **v):
                    self.amne_tid["dack_temp"] = nu
                    self.amne_nyckel["dack_temp"] = nyckel
                    self._temp_paminn[nyckel] = (0 if samre else antal + 1, v["temp"])

    def garage(self, inne):
        """Spelets forarstatus: in i (True) eller ut ur (False) garaget. Kommer aven nar
        radion ar tyst (i garaget raknas du inte som aktiv)."""
        self.coach.garage(inne)
        self.setupjamfor.garage(inne)
        self._garage_ut = None if inne else time.time()
        sammanfattning = self.fokus.garage(inne)   # version al: kort om runnen
        if inne:
            # Version aj: setupradet med siffror nar du star i garaget (pa banan bara
            # riktningen, du ska inte behova hålla siffror i huvudet medan du kor)
            text = " ".join(x for x in (self.traning.garage(), sammanfattning,
                                        self.dack.ta_garage_rad()) if x)
            if text:
                self.radio.sag(text, 3, amne="setup_garage", behall=True, livstid=20)

    def _garage_koll(self, nu):
        """Traning och time trial: kalla dack nar du kort ut ur garaget (spelets temperatur)."""
        t = self.t
        if t.ar_race():
            return
        if self._garage_ut is None or nu - self._garage_ut < GARAGE_VANTA or t.i_depan():
            return
        self._garage_ut = None
        larm = self.dack.kalla_ut_ur_garaget()
        if larm:
            self.mall(larm[0], prio=3, amne="dack_temp", **larm[1])

    def _incident_koll(self, nu):
        """Race: nar du ar igang igen efter en spinn eller krock sags placeringen och
        avstanden fram och bak (spelets varden). Version ag."""
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or not jag.pos or t.i_depan():
            self._incident = None
            return
        kontakt = getattr(self.tavling, "stor_kontakt", None)
        if kontakt and (self._incident is None or self._incident["start"] < kontakt["tid"]):
            self._incident = {"start": kontakt["tid"], "pos": kontakt["pos"], "kontakt": True}
        if t.egen_incident(nu):
            if self._incident is None:
                self._incident = {"start": t.incident_tid,
                                  "pos": self._pos_fore(t.incident_tid) or self.stabil_pos
                                  or jag.pos}
            return
        inc = self._incident
        senast = max(t.incident_tid, inc["start"]) if inc else 0
        if inc is None or nu - senast < INCIDENT_LUGN or t.fart < INCIDENT_FART:
            return
        self._incident = None
        if self.tavling.stor_kontakt is not None and inc.get("kontakt"):
            self.tavling.stor_kontakt = None
        tappat = jag.pos - inc["pos"]
        if inc.get("kontakt") and tappat <= 0:
            return                          # krock utan tappad placering: inget lagesbesked
        if tappat <= 0 and self.egen_sagd < inc["start"] - 2:
            return                          # kort ute pa grus utan att nagot hande
        delar, med_tapp = [], False
        if self.tapp is None or nu - self.tapp["tid"] > 20:     # tappet sags inte redan
            med_tapp = True
            delar.append(self.b.mall("efter_incident_tapp", pos=jag.pos, n=tappat) if tappat > 0
                         else self.b.mall("efter_incident_samma", pos=jag.pos))
        f, b = self.r.fram_info(), self.r.bak_info()
        # Version aj: bara den narmaste bilen, avrundat (loggen 20:11:12: tre tal i en replik)
        if f and (not b or f["gap"] <= b["gap"]):
            delar.append(self.b.mall("efter_incident_fram", namn=self.r.namn(f["idx"], "fram"),
                                     gap=gap_rund(f["gap"])))
        elif b:
            delar.append(self.b.mall("efter_incident_bak", namn=self.r.namn(b["idx"], "bak"),
                                     gap=gap_rund(b["gap"])))
        text = " ".join(x for x in delar if x)
        # Version ai: kom "Lost 3 there" efter att den har repliken koades sags den inte
        # (loggen 2026-11-09 18:41:17 "Lost 3" och 18:41:21 "4 down")
        villkor = (lambda skapad=nu: self._tapp_sagd_tid < skapad) if med_tapp else None

        def hord(spelad, nu=nu):
            if spelad and med_tapp:
                self._incident_tapp_tid = nu    # "Lost 3 there" behovs inte efter detta
        if text and self.radio.sag(text, 3, amne="efter_incident", livstid=8, villkor=villkor,
                                   efter=self.samtal.bunden(hord)):
            self.position_sagd = nu
            self.amne_tid["fram"] = self.amne_tid["bak"] = nu

    def _varvtid_koll(self, nu):
        """Traning, kval och time trial: varvtiden direkt efter mallinjen, som en riktig
        ingenjor. Har spelet just sagt PB/sessionsbasta racker det."""
        if not self._varvtid or nu < self._varvtid[0]:
            return
        tid, nr = self._varvtid
        if nr not in (self.t._spelar_varv or {}) and nu < tid + SPELETS_BESKED:
            return                          # vanta pa spelets besked om varvet (paket 11)
        self._varvtid = None
        i_rad = None
        if self.h.varv and self.h.varv[-1]["nr"] == nr:
            # version al: ogiltiga i rad, jamnhet. Version as: "three in a row" sags efter
            # "lap deleted", i samma meddelande (loggen 2026-12-03 20:30:56 och 20:31:02)
            i_rad = self.fokus.tt_varv(self.h.varv[-1], sag=False)
            # Version at: traningsprogrammet och utvecklingen per bana, efter varvtiden
            for extra in (self.traning.varv(self.h.varv[-1]),
                          self.traning.spara_varv(self.h.varv[-1], "tt")):
                if extra:
                    self.radio.sag(extra, 3, amne="traning", fordrojning=3, livstid=25)
        if nu - self._pb_tid < 5 or not self.h.varv or self.h.varv[-1]["nr"] != nr:
            if i_rad:
                self.radio.sag(i_rad, 3, amne="tt_fokus")
            return
        text = self.r.tempo(rutin=True)
        if text and self.h.varv[-1]["ogiltig"]:
            tillagg = self.tavling.struket_tillagg(nr)   # track limits, samma kurva igen
            text = f"{text} {tillagg}" if tillagg else text
        if i_rad:
            text = f"{text} {i_rad}" if text else i_rad
        if text and self.radio.sag(text, 3, amne="varvtid", livstid=10):
            self.amne_tid["tempo"] = nu
            self.amne_nyckel["tempo"] = round(self.h.varv[-1]["tid"], 1)

    def _ideal_koll(self, nu):
        """Spelets strategi (m_pitStopWindowIdealLap / LatestLap): pamin infor idealvarvet,
        fraga pa idealvarvet och saga till pa sista varvet i fonstret. Spelet skickar inte
        om du valt box i menyn, darfor fragar han. Inte i regn, inte om strategimotorn
        raknar med att dacken racker, inte om box redan ar bestamd."""
        t, s, jag = self.t, self.samtal, self.t.jag()
        if not t.ar_race() or not jag or not t.banlangd or not self.r._session_ok():
            return
        ideal, senast = t.pit_ideal, t.pit_senast
        if not ideal or s.box_varv is not None or self.r.vader_dack_lage() or (t.vader or 0) >= 3:
            return
        if self._ideal_stopp is None or self._ideal.get("fonster") != (ideal, senast):
            self._ideal = {"fonster": (ideal, senast)}
            self._ideal_stopp = jag.stopp
        if jag.stopp > self._ideal_stopp:
            return                          # du har redan stannat i det har fonstret
        # Version ah: spelets fonster ar din plan (loggen 2026-11-07: "we can make it on
        # these" gjorde att fonstret aldrig namndes). Ingen genvag via slitaget har.
        andel = jag.distans / t.banlangd if jag.distans > 0 else 0.0
        if jag.varv == ideal - 1 and andel >= 0.3 and "nasta" not in self._ideal:
            self._ideal["nasta"] = "koad"
            if not self.sag_hort("pit_ideal_nasta", 3, "pit_ideal",
                                 vid_tappad=lambda: self._ideal.pop("nasta", None)):
                self._ideal.pop("nasta", None)
        elif (ideal <= jag.varv < senast and 0.15 <= andel < 0.55
              and self._ideal.get("beslut") != jag.varv and not s.upptagen_av_fraga()):
            # Varje varv i fonstret: in nu eller ett varv till (version ah, uppskattning)
            beslut = self.strategi.beslut()
            if not beslut:
                return
            riktning, kod, varden = beslut
            if self._ideal.get("loggat") != (jag.varv, riktning, kod):
                # Version av: bara nar beslutet andras (loggen 2026-12-17 19:55: ca 80 rader)
                self._ideal["loggat"] = (jag.varv, riktning, kod)
                print(f"  [strategi] varv {jag.varv}: {riktning} ({kod})")
            b, varv = self.b, jag.varv
            if riktning == "ute":
                if self.mall(kod, prio=3, amne="pit_ideal", **varden):
                    self._ideal["beslut"] = varv
                return
            fraga = "fraga_ideal_box" if kod == "strategi_box_planen" else kod
            if s.stall_fraga(fraga, {"ja": s.planera_box,
                                     "nej": lambda: b.mall("svar_stanna_ute")},
                             prio=2, vid_hord=lambda: self._ideal.__setitem__("beslut", varv),
                             **varden):
                self._ideal["fraga_koad"] = True
        elif (jag.varv == senast and senast > ideal and andel >= 0.15
              and "sista" not in self._ideal):
            self._ideal["sista"] = "koad"
            if not self.sag_hort("pit_sista_fonster", 2, "pit_ideal",
                                 vid_tappad=lambda: self._ideal.pop("sista", None)):
                self._ideal.pop("sista", None)

    # ---------- Minne per bana ----------
    def _minne_forstart(self):
        """Fore starten: senaste racet har (spelets varden fran forra gangen)."""
        senast = self.minne.senaste_race(self.t.bana)
        if not senast or not senast.get("pos"):
            return None
        rekord = self.minne.basta_racevarv(self.t.bana)
        if senast.get("grid") and senast["grid"] != senast["pos"]:
            text = self.b.mall("minne_senast_fran", pos=senast["pos"], grid=senast["grid"])
        else:
            text = self.b.mall("minne_senast", pos=senast["pos"])
        if rekord:
            text = f"{text} {self.b.mall('minne_basta_racevarv', tid=varvtid(rekord))}"
        svit = self.minne.svit(self.t.bana)
        if svit >= 2:
            text = f"{text} {self.b.mall('minne_svit', n=svit)}"    # version an
        # Version al: ett mal for dagens race utifran forra gangen
        mal = (self.b.mall("minne_mal_igen") if senast["pos"] == 1
               else self.b.mall("minne_mal_battre", pos=senast["pos"]))
        return f"{text} {mal}" if mal else text

    def _minne_varv(self, v):
        t = self.t
        if t.ar_tidskorning() and not v["ogiltig"]:
            s = t.sektorer.get(t.spelare)
            kand = []
            if s and s.get("basta"):
                kand.append(s["basta"])
            if t.tt_pb_sektorer:
                kand.append(tuple(x / 1000 for x in t.tt_pb_sektorer))
            for k in kand:
                self.minne.tt_sektorer(t.bana, k)

    def _minne_koll(self, nu):
        t, jag = self.t, self.t.jag()
        if not jag:
            return
        if t.ar_race():
            si = self.r.sektor_info()
            if si and ("sektor", si["varv"]) not in self._minne_sagt:
                self._minne_sagt.add(("sektor", si["varv"]))
                self.minne.race_sektorer(si["diff"])
            svag = self.minne.svag_sektor(t.bana)
            if (svag and "svag" not in self._minne_sagt and jag.varv >= 3
                    and not self.duell() and self.radio.ledig()):
                self._minne_sagt.add("svag")
                if not self.sag_hort("minne_svag_sektor", 3, "minne", n=svag,
                                     vid_tappad=lambda: self._minne_sagt.discard("svag")):
                    self._minne_sagt.discard("svag")
        elif t.ar_tidskorning() and "tt_setup" not in self._minne_sagt and t.setup:
            gammal = self.minne.tt_setup(t.bana)
            self._minne_sagt.add("tt_setup")
            trend = self._pb_trend()
            skillnad = self.dack.pb_skillnad(gammal) if gammal else []
            if trend:
                self.mall("minne_pb_trend", prio=4, amne="minne", tid=trend["tid"], n=trend["n"])
            if skillnad:
                # Version an: din basta setup har, i ord (hela setupen sparas med PB)
                self.sag_hort("minne_tt_setup_skillnad", 3, "minne",
                              lista=" and ".join(skillnad),
                              vid_tappad=lambda: self._minne_sagt.discard("tt_setup"))
            elif gammal and (gammal.get("framvinge"), gammal.get("bakvinge")) != (
                    t.setup["framvinge"], t.setup["bakvinge"]):
                self.sag_hort("minne_tt_setup", 3, "minne", fram=gammal["framvinge"],
                              bak=gammal["bakvinge"],
                              vid_tappad=lambda: self._minne_sagt.discard("tt_setup"))

    def _pb_trend(self):
        """Version an: PB:t pa banan over flera dagar. {'tid': 'four tenths', 'n': 3}."""
        h = self.minne.tt_historik(self.t.bana)
        dagar = sorted({d for d, _ in h})
        if len(dagar) < 2:
            return None
        forsta = min(ms for d, ms in h if d == dagar[0])
        sista = min(ms for _, ms in h)
        tid = tiondelar((forsta - sista) / 1000)
        return {"tid": tid, "n": len(dagar)} if tid and forsta - sista >= 100 else None

    # ---------- Regnets ankomst ----------
    def _regn_info(self):
        """Spelets prognos: forsta tidpunkten (minuter) med regn, om det ar torrt nu."""
        t = self.t
        if t.vader is None or t.vader >= 3 or not t.prognos:
            return None
        for m, v, r in t.prognos:
            if 0 < m <= 30 and v >= 3:
                return {"min": m, "tungt": v >= 4}
        return None

    def _regn_koll(self, nu):
        info = self._regn_info()
        if not info:
            self._regn_sagt = None
            return
        m = info["min"]
        if m > 15 or (self._regn_sagt is not None and
                      (self._regn_sagt <= REGN_PAMINN or m > REGN_PAMINN)):
            return
        kod = "regn_om_tungt" if info["tungt"] else "regn_om"
        varv = self._varv_om(m)
        if varv:
            text = self.b.mall(kod + "_varv", min=m, varv=varv)
        else:
            text = self.b.mall(kod, min=m)
        forra = self._regn_sagt

        def efter(spelad):
            if not spelad and self._regn_sagt == m:
                self._regn_sagt = forra           # tystad: far sagas igen
        if self.radio.sag(text, 2, amne="regn_om", livstid=20, efter=self.samtal.bunden(efter)):
            self._regn_sagt = m

    def _varv_om(self, minuter):
        """Beraknat: vilket varv du ar pa om sa manga minuter (snittet av rena varv)."""
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag:
            return None
        rena = sorted(v["tid"] for v in self.h.varv if self.h.ren(v))[-5:]
        if len(rena) < 2:
            return None
        snitt = rena[len(rena) // 2]
        varv = jag.varv + int(minuter * 60 / snitt)
        return varv if not t.varv_totalt or varv <= t.varv_totalt else None

    def _sista_biten(self):
        """Slutet av sista varvet: en riktig ingenjor ar tyst tills du gatt i mal."""
        t, jag = self.t, self.t.jag()
        if not t.ar_race() or not jag or jag.resultat != 2 or not t.banlangd:
            return False
        sista = (t.varv_totalt and jag.varv >= t.varv_totalt) or t._flagga
        return bool(sista and jag.distans >= SLUT_ANDEL * t.banlangd)

    def _vader_byte(self, nu):
        """Sager nar regnet borjar, okar, minskar eller slutar (spelets vader, stabilt en stund).
        Vadret nar ingenjoren borjar lyssna sags inte som ett byte."""
        v, t = self.t.vader, self.t
        if v is None or not t.ar_race() or not self.r._session_ok():
            return
        if v != self._vader_kand[0]:
            self._vader_kand = (v, nu)
        if nu - self._vader_kand[1] < VADER_BYTE_STABIL:
            return
        if self.vader_sagt is None or v == self.vader_sagt:
            self.vader_sagt = v
            return
        forra, self.vader_sagt = self.vader_sagt, v
        if forra < 3 <= v:
            kod = "vader_regn_borjar"
        elif v < 3 <= forra:
            kod = "vader_regn_slutar"
        elif forra >= 3 and v > forra:
            kod = "vader_regn_okar"
        elif forra >= 3 and v < forra:
            kod = "vader_regn_minskar"
        else:
            return                          # torrt till torrt (t.ex. moln): inget att saga
        if self.mall(kod, prio=3, amne="vader_byte", vader=VADER_EN.get(v, "rain")):
            self.amne_tid["vader"] = nu

    def _box_koll(self):
        s, jag = self.samtal, self.t.jag()
        if s.box_varv is None or not jag:
            return
        lang = self.t.banlangd     # 0 = okand: da paminner vi direkt pa boxvarvet
        if (jag.varv == s.box_varv and not s.box_paminnt and not self._box_koad
                and not s.box_bekraftas and jag.pit == 0 and (not lang or jag.distans >= 0.6 * lang)):
            varv = s.box_varv

            def villkor():
                j = self.t.jag()
                return (s.box_varv == varv and not s.box_paminnt and j is not None
                        and j.varv == varv and j.pit == 0)

            def efter(spelad):
                self._box_koad = False
                if spelad and s.box_varv == varv:
                    s.box_paminnt = True        # forst nu vet vi att du hort den
            if self.radio.sag(self.b.mall("box_paminnelse"), 2, amne="box", villkor=villkor,
                              efter=s.bunden(efter)):
                self._box_koad = True
        elif (jag.varv > s.box_varv and jag.pit == 0
              and jag.distans > (0.2 * lang if lang else 1000)):
            s.box_varv = None
            s._minns("missade boxen")
            self.radio.sag(self.b.mall("box_missad"), 2, amne="box")

    def _vinge(self):
        skador = self.r._skador() or {}
        return max(skador.get("front left wing", 0), skador.get("front right wing", 0))

    def _prognos_logg(self):
        """Version an: dackprognosen mot verkligheten i loggen (strategins traffsakerhet)."""
        t = self.t
        kvar = self.r.dack_varv_kvar()
        if t.dackalder is not None:
            print(f"  [prognos] depa nu: dacken {t.dackalder} varv gamla, prognos "
                  + (f"{kvar:.0f} varv kvar" if kvar is not None else "saknas")
                  + f", spelets fonster {getattr(t, 'depa_fonster', None)}")

    def depa_in(self):
        if self.t.ar_race():
            self._prognos_logg()            # version an
        self.radio.rensa_rutin()            # avstand och rutin stammer inte i depan
        self.pos_hist, self.tapp = [], None
        self._pos_logg = []         # (tid, stabil placering): placeringen fore en incident
        self._incident_tapp_tid = self._tapp_sagd_tid = -1e9
        self.depa_sedan = time.time()
        self.depa_ut_tid = None
        if self.samtal.box_varv is not None:
            self.samtal.box_varv = None
            self.samtal._minns("depastopp")
        t, jag = self.t, self.t.jag()
        self._trafik = None
        self._depa = {"typ": t.dacktyp, "alder": t.dackalder, "vinge": self._vinge(),
                      "stopp_fore": jag.stopp_ms if jag else 0, "rullar": None,
                      "sg": jag.sg if jag else 0, "straff_sek": jag.straff_sek if jag else 0,
                      "sagt": False, "nya_dack": False, "in_tid": time.time(),
                      "tidsstraff": 0}
        if t.ar_race():
            fart = t.depa_fart if self.r._session_ok() else 0
            text = (self.b.mall("depa_in_fart", fart=fart) if fart and random.random() < 0.5
                    else self.b.mall("depa_in"))
            self.radio.sag(text, 2, amne="depa_in", livstid=6)

    def _depa_koll(self, nu):
        """I depan: nar stoppet ar klart och bilen rullar igen sags vad som bytts och
        stopptiden (spelets m_pitStopTimerInMS). Avtjanades ett straff vid stoppet sags inget
        (tavling sager det vid utfarten). Ett straff som bara vantar avgor inte."""
        d, t, jag = self._depa, self.t, self.t.jag()
        if not d or d["sagt"] or not jag or not t.ar_race():
            return
        if not jag.stopp_ms or jag.stopp_ms == d["stopp_fore"]:
            return                          # inget stopp an
        d["stopp_sedd"] = jag.stopp_ms      # spelet kan nollstalla den vid utfarten
        if t.fart < 15:
            d["rullar"] = None              # star fortfarande i boxen
            return
        if d["rullar"] is None:
            d["rullar"] = nu
            return
        if nu - d["rullar"] < 1.0:
            return                          # dackdata hinner komma efter stoppet
        self._depa_stopp_klart(d, jag)

    def _depa_stopp_klart(self, d, jag):
        """Stoppet ar klart: vad som bytts (for utfarten) och stopptiden, en gang."""
        t = self.t
        d["sagt"] = True
        nya = (self.r._status_ok() and t.dackalder == 0 and t.dacktyp in DACK_EN
               and (d["alder"] != 0 or d["typ"] != t.dacktyp))
        vinge = d["vinge"] >= 10 and self.r._skador() is not None and \
            self._vinge() <= d["vinge"] - 10
        d["nya_dack"] = nya
        a = self.tavling.avtjanat
        if jag.straff_sek < d["straff_sek"]:
            d["tidsstraff"] = d["straff_sek"] - jag.straff_sek   # sags vid utfarten
        if (a and a[1] >= d["in_tid"]) or jag.sg < d["sg"] or d["tidsstraff"]:
            return                          # straffet avtjanades vid stoppet
        tid = f"{d.get('stopp_sedd', jag.stopp_ms) / 1000:.1f}"
        if nya and vinge:
            text = self.b.mall("depa_stopp_dack_vinge", dack=DACK_EN[t.dacktyp], tid=tid)
        elif nya:
            text = self.b.mall("depa_stopp_dack", dack=DACK_EN[t.dacktyp], tid=tid)
        elif vinge:
            text = self.b.mall("depa_stopp_vinge", tid=tid)
        else:
            text = self.b.mall("depa_stopp", tid=tid)
        self.radio.sag(text, 2, amne="depa_stopp", livstid=8)

    def depa_ut(self):
        self.depa_sedan = time.time()
        if self._depa is None:
            # Loggen 2026-11-07: sessionen borjade i depan (ingen infart sedd). Da finns
            # inget stopp att beratta om ("Clean stop. Out in P5." var fel).
            print("  [depa] ut ur depan utan infart i passet, inget depabesked")
            return
        self.depa_ut_tid = self.depa_sedan  # sag placeringen nar faltet hunnit satta sig
        t, jag = self.t, self.t.jag()
        d = self._depa                      # kort depafil: stoppet hann inte sagas an
        if d and not d["sagt"] and jag and t.ar_race() and d.get("stopp_sedd"):
            self._depa_stopp_klart(d, jag)
        if not t.ar_race() or not jag or not t.banlangd or not t.farsk(2):
            return
        narmast = None                      # bil pa banan strax bakom utfarten
        for i, b in enumerate(t.bilar):
            if i == t.spelare or b.resultat != 2 or b.pit:
                continue
            avst = (jag.distans - b.distans) % t.banlangd
            if 0 < avst <= TRAFIK_M and (narmast is None or avst < narmast[0]):
                narmast = (avst, i)
        if narmast:
            self._trafik = narmast[1]
            self.radio.sag(self.b.mall("depa_ut_trafik", namn=self.r.namn(narmast[1], "bak")),
                           2, amne="depa_trafik", livstid=4)

    def _efter_depan(self, nu):
        if self.depa_ut_tid is None or nu - self.depa_ut_tid < 4:
            return
        self.depa_ut_tid = None
        jag = self.t.jag()
        if not self.t.ar_race() or not jag or not jag.pos:
            return
        straff = self.tavling.ta_avtjanat(nu)      # drive-through/stop-go, inget vanligt stopp
        tidsstraff = self._depa.get("tidsstraff") if self._depa else 0
        if straff:
            delar = [self.b.mall("straff_avtjanat_ut", straff=straff, pos=jag.pos)]
        elif tidsstraff:
            delar = [self.b.mall("depa_ut_tidsstraff", sek=tidsstraff, pos=jag.pos)]
        else:
            delar = [self.b.mall("depa_ut", pos=jag.pos)]
        bak = self.r.bak_info()
        if bak and bak["gap"] < 2.0 and bak["idx"] != self._trafik:
            delar.append(self.b.mall("depa_ut_bak", namn=self.r.namn(bak["idx"], "bak"),
                                     gap=gap_text(bak["gap"])))
        if self._depa and self._depa.get("nya_dack"):
            regn = (self.t.vader or 0) >= 3
            delar.append(self.b.mall("depa_ut_kalla_regn" if regn else "depa_ut_kalla"))
        self._depa = None
        text = " ".join(d for d in delar if d)
        if text and self.radio.sag(text, 2, amne="depa_ut"):
            self.amne_tid["fram"] = self.amne_tid["bak"] = nu

    # ---------- Regelbunden radio ----------
    def _kandidater(self):
        k = []          # (poang, prio, amne, nyckel, funktion)
        race = self.t.ar_race()
        if race:
            f = self.r.fram_info()
            if f:
                p = 35
                if f["trend"] is not None and abs(f["trend"]) >= 0.15:
                    p = 85 if f["trend"] < 0 and f["gap"] < 2.5 else 60
                k.append((p, 3, "fram", (f["idx"], round(f["gap"], 1)),
                          lambda f=f: self.r.fram(f, rutin=True)))
            b = self.r.bak_info()
            skyddad = bool(b and self.stallorder.skyddad(b["idx"]))   # version aw
            if b:
                b["skyddad"] = skyddad
            if b and b["gap"] < 1.0 and not skyddad:
                # Version al: forsvar med sektorn (och kurvan) dar han ar snabbare
                ft = self._forsvar(b["idx"])
                forra = self._forsvar_sagt.get(b["idx"], -1e9)
                if ft and time.time() - forra > 120:
                    k.append((75, 3, "forsvar", b["idx"],
                              lambda ft=ft, i=b["idx"]: self._forsvar_text(i, ft)))
            if b:
                p = 33
                if b["trend"] is not None and abs(b["trend"]) >= 0.15:
                    p = 90 if b["trend"] < 0 and b["gap"] < 2.0 else 55
                k.append((p, 3, "bak", (b["idx"], round(b["gap"], 1)),
                          lambda b=b: self.r.bak(b, rutin=True)))
            kvar = self.t.varv_kvar()
            if kvar and kvar not in self._kvar_sagda:
                k.append((28, 3, "varv_kvar", kvar, self.r.varv_kvar))
            v = self.t.bransle_varv
            if v is not None and self.r._status_ok():
                k.append((65 if v < -0.2 else 15, 3, "bransle", round(v, 1), self.r.bransle))
        elif self.t.tid_kvar:
            k.append((28, 3, "tid_kvar", round(self.t.tid_kvar / 60), self.r.tid_kvar))
        si = self.r.sektor_info()
        text = self.r.sektor_text(si)
        if text:
            tapp = max(si["diff"])
            p = 65 if tapp >= 0.5 else (55 if tapp >= 0.3 else 35)
            k.append((p, 3, "sektor", si["varv"], lambda text=text: text))
        if race and si:
            f = self.r.fram_info()
            text = self.r.sektor_rival(f["idx"], "fram") if f and f["gap"] < 3.0 else None
            if text:
                k.append((45, 3, "sektor_fram", (f["idx"], si["varv"]), lambda text=text: text))
        slitage = self.r._slitage()
        kvar_nu = self.t.varv_kvar()
        if (slitage and not self.t.ar_tidskorning()      # time trial: inget slitage
                and not (kvar_nu is not None and kvar_nu <= 1)):   # sista varvet: inte nu
            band = int(max(slitage) // 10)
            k.append((55 if band > self.dack_band else 20, 3, "dack", band,
                      lambda: self.r.dack(rutin=True)))    # version ak: i ord
        # Version ai: utanfor race sags varvtiden bara vid mallinjen (_varvtid_koll / PB).
        # Rutinradion upprepade den annars 1-2 minuter senare (loggen 2026-11-09).
        t = self.h.tempo() if race else None
        if t:
            stort = t["diff"] is not None and abs(t["diff"]) >= 0.3
            p = 60 if stort else 30
            sarskilt = t["ogiltig"] or t["incident"] or (t["ren"] and t["basta"]
                                                         and t["tid"] - t["basta"] >= 3.0)
            if sarskilt:
                p = 75              # struket varv, snurr eller stort tapp: sag det snart
            # Version aw: sent pa nasta varv (eller pa sista varvet) ar "that lap" fel varv
            # (loggen 2026-12-22 20:49:23, 52 s in pa sista varvet)
            jag = self.t.jag()
            sent = bool(sarskilt and (self.t.varv_kvar() == 1 or (
                jag and self.t.banlangd and jag.distans > TEMPO_FARSK * self.t.banlangd)))
            if not sent:
                k.append((p, 3, "tempo", round(t["tid"], 1), lambda: self.r.tempo(rutin=True)))
        vi = self.r.vader_info()
        # Version aw: bara regn. Inte sol och moln, och i time trial bara nar du fragar eller
        # nar vadret andras (loggen 2026-12-22: "clear skies" nio ganger pa 12 minuter)
        if vi and not self.t.ar_tidskorning() and (
                vi["nu"] >= 3 or vi["regn"][0] >= 30 or (vi["andring"] and vi["andring"][1] >= 3)):
            nyckel = (vi["nu"], vi["andring"], vi["regn"][0] // 20)
            ny = nyckel != self.amne_nyckel.get("vader")
            p = 70 if ny and (vi["andring"] or vi["regn"][0] >= 30) else 8
            if vi["nu"] >= 3:
                p = max(p, 30)              # det regnar: vadret namns da och da
            k.append((p, 3, "vader", nyckel, lambda vi=vi: self.r.vader(vi)))
        if race:
            sk = self.strategi.kandidat(self.samtal.box_varv is not None)
            if sk:
                p, nyckel, text = sk
                k.append((p, 3, "strategi", nyckel, lambda text=text: text))
            rk = self.rivaler.kandidat()
            if rk:
                p, nyckel, text = rk
                k.append((p, 3, "rival_dack", nyckel, lambda text=text: text))
        sk = self.setupjamfor.kandidat()
        if sk:
            p, nyckel, text = sk
            k.append((p, 3, "setup_jamfor", nyckel, lambda text=text: text))
        ck = self.coach.kandidat()
        if ck:
            p, nyckel, text = ck
            k.append((p, 3, "coach", nyckel, lambda text=text: text))
        if self.t.ar_tidskorning():
            mk = self.coach.malvarv_kandidat(self.minne.tt_basta_sektorer(self.t.bana))
            if mk:
                p, nyckel, text = mk
                k.append((p, 3, "malvarv", nyckel, lambda text=text: text))
        if race:
            nu = time.time()
            vk = self.taktik.virtuell_kandidat(nu)
            if vk:
                p, nyckel, text = vk
                k.append((p, 3, "virtuell", nyckel, lambda text=text: text))
            ik = self.taktik.ikapp_kandidat(nu)
            if ik:
                p, nyckel, text = ik
                k.append((p, 3, "ikapp", nyckel, lambda text=text: text))
        kamp = self.fokus.kampar()            # version au: hjalplaget, inga skamt eller berom
        if not kamp:
            k.append((20, 4, "uppmuntran", None, lambda: self.b.mall("uppmuntran")))
        s = self.samtal
        if time.time() - self.bil_fragad > 480 and not s.upptagen_av_fraga() \
                and not self._ingen_bilfraga():
            k.append((32, 3, "fraga", None, None))
        if not kamp and random.random() < self.inst.SKAMT_ANDEL:
            k.append((random.uniform(15, 28), 4, "skamt", None,
                      lambda: self.b.replik("idle_joke")))
        return k

    def _variera(self, text, prio):
        """Ibland en inledning ("Okay.") och/eller avslutning ("Keep pushing."), aldrig
        samma inledning tva ganger i rad, aldrig pa skamt och uppmuntran."""
        if not text or prio != 3:
            return text
        if random.random() < INLEDNING_ANDEL:
            for _ in range(3):
                inl = self.b.mall("inledning")
                if inl and inl != self.senaste_inledning:
                    self.senaste_inledning = inl
                    text = f"{inl} {text}"
                    break
        else:
            self.senaste_inledning = None
        if random.random() < AVSLUTNING_ANDEL and text.rstrip().endswith((".", "?")):
            avs = self.b.mall("avslutning")
            if avs and avs.rstrip(".").lower() not in text.lower():
                text = f"{text} {avs}"
        return text

    def _prata(self, nu):
        basta = None
        duell = self.duell()
        for p, prio, amne, nyckel, f in self._kandidater():
            if duell and amne not in DUELL_AMNEN:
                continue                      # adaptiv radio: inget smaprat mitt i en kamp
            fragat = getattr(self.samtal, "_senast_svar", None)
            if fragat and fragat[1] == amne and nu - fragat[0] < FRAGAT_AMNE:
                continue                      # version ap: du fragade nyss (loggen 19:54:39)
            if nyckel is not None and nyckel == self.amne_nyckel.get(amne):
                p *= 0.2                      # exakt samma sak som sist
            sedan = nu - self.amne_tid.get(amne, 0)
            p *= LAGE_VIKT.get(self.korlage, {}).get(amne, 1.0)    # push / spara
            p = p * min(1.0, sedan / AMNE_PAUS) + random.uniform(0, 5)
            if not basta or p > basta[0]:
                basta = (p, prio, amne, nyckel, f)
        self._ny_tystnad()
        if not basta:
            return
        _, prio, amne, nyckel, f = basta
        if amne == "fraga":
            b = self.b
            if self.samtal.stall_fraga("fraga_bil", {
                    "bra": lambda: b.mall("svar_noterat_bra"),
                    "dalig": self.samtal.dalig_svar}, prio=prio):
                self.bil_fragad = nu
                self.amne_tid[amne] = nu
            return
        text = f()
        if not text and amne != "uppmuntran":
            if self.fokus.kampar():
                return                        # version au: tystnad hellre an berom
            prio, amne, text = 4, "uppmuntran", self.b.mall("uppmuntran")
        if text and amne in ("uppmuntran", "skamt") and self._nyss_incident():
            # Version ao: inget "Clean so far" efter en spinn (loggen 22:24:21, 22:27:58)
            # Version au: inga skamt heller ("we're just enjoying the show" samma sekund som
            # ett struket varv, loggen 2026-12-09 18:55:07)
            if amne == "skamt" or BEROM_ORD.search(text):
                return
        text = self._variera(text, prio)
        efter = None
        if amne == "tempo" and getattr(self.r, "tapp_fraga", False):
            # Version ap: "What happened?" ar en fraga, ditt svar ar ett svar (loggen 19:53:49)
            fraga = text
            efter = lambda spelad: spelad and self.samtal.vanta_svar("fraga_tapp", {}, text=fraga)
        if self.radio.sag(text, prio, amne="rutin", efter=efter):
            self.amne_tid[amne] = nu
            self.amne_nyckel[amne] = nyckel
            if amne == "dack":
                self.dack_band = nyckel
            elif amne == "malvarv":
                self.coach.malvarv_sagt = (nyckel, nu)
            elif amne == "setup_jamfor":
                self.setupjamfor.sagd(nyckel)
                self.setupjamfor.rad = None
            elif amne == "varv_kvar":
                self._kvar_sagda.add(nyckel)  # inte igen efter en flashback (version ah)
            elif amne == "virtuell":
                self.taktik.sagt_virtuell(nyckel, nu)
            elif amne == "ikapp":
                self.taktik.sagt_ikapp(nyckel, nu)
