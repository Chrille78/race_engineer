# Race Engineer - F1 25 (UDP-format 2026)
# Lyssnar pa telemetrin, pratar regelbundet och svarar nar du pratar med honom.
# Installningar finns i installningar.py. Stang av med Ctrl+C.
#
#   python race_engineer.py               vanlig korning
#   python race_engineer.py --text        skriv fragor i stallet for att prata (test)
#   python race_engineer.py --mikrofoner  visa mikrofoner
#
# Tradar: ALL logik (telemetri, samtal, radioplan) kors i huvudtraden. Taligenkanning,
# tangentbord och textlage lamnar bara over det du sagt via en ko. Radion spelar
# upp i en egen trad och meddelar tillbaka via radio.kor_aterkopplingar().

import argparse
import importlib
import os
import queue
import re
import socket
import sys
import threading
import time
import traceback

import installningar as I
import loggfil
from historik import Historik
from ptt import PTT, Lyssnare, valj_modell
from radio import Radio, rensa_cache, stamning_av
from radioplan import Radioplan
from rapporter import Rapporter
from replikbank import Replikbank
import radio_effekt
from resurs import Resurs
from samtal import FRASER, GISSNINGSBARA, Samtal, forstar
from telemetri import Telemetri

MAPP = os.path.dirname(os.path.abspath(__file__))
VERSION = "2026-12-23 aw"
# Vilken version varje fil ska ha. Bara filer som andrats far ny version.
FORVANTAT = {"telemetri": "2026-12-23 aw", "samtal": "2026-12-23 aw", "radioplan": "2026-12-23 aw",
             "rapporter": "2026-12-23 aw", "radio": "2026-12-23 aw", "radio_effekt": "2026-11-27 ap",
             "ptt": "2026-12-23 aw", "replikbank": "2026-12-17 av", "historik": "2026-12-23 aw",
             "tavling": "2026-12-09 au", "dack": "2026-12-03 as", "rivaler": "2026-12-23 aw",
             "fokus": "2026-12-23 aw",
             "energi": "2026-12-23 aw", "strategi": "2026-12-17 av",
             "stallorder": "2026-12-17 av", "minne": "2026-12-05 at", "coach": "2026-11-15 am",
             "taktik": "2026-12-23 aw", "berattelse": "2026-12-23 aw", "loggfil": "2026-11-15 am",
             "kurvor": "2026-12-05 at", "setupjamfor": "2026-11-12 aj",
             "resurs": "2026-12-03 as", "traning": "2026-12-05 at",
             "bantips": "2026-12-09 au"}
UPPREPNING_MINST = 3   # "Avslutat": repliker som sagts minst sa manga ganger listas
AMNE_MINST = 6         # version aw: samma mall sa manga ganger, aven med olika ord
MENING_MIN_ORD = 4     # version at: kortare meningar ("Box, box.") raknas inte for sig
PAUS_EFTER = 3   # sek efter paus/flashback: ett tomt tryck far inget "say again"
MODULER = list(FORVANTAT)


def _modul(namn):
    """Version av: aven filer som laddas forst vid behov (bantips.py laddas inne i fokus.py)
    kontrolleras. Forut gav de alltid "VARNING, gamla filer" (loggarna 2026-12-17)."""
    if namn not in sys.modules:
        try:
            importlib.import_module(namn)
        except Exception:
            return None
    return sys.modules.get(namn)


def visa_versioner():
    gamla = [m for m, v in FORVANTAT.items()
             if getattr(_modul(m), "VERSION", None) != v]
    if gamla:
        print(f"  [version] VARNING, gamla filer: {', '.join(m + '.py' for m in gamla)}")
    else:
        print(f"  [version] alla filer stammer (race_engineer {VERSION})")


def upprepningar(radio, minst=UPPREPNING_MINST, max_rader=15):
    """Version aj: repliker som sagts ordagrant minst 'minst' ganger, flest forst. Visas
    nar programmet avslutas, sa att upprepningar syns direkt i loggen."""
    raknare = getattr(radio, "sagda", None) or {}
    par = sorted(((n, t) for t, n in raknare.items() if n >= minst), key=lambda x: (-x[0], x[1]))
    rader = [f"  [upprepning] {n}x '{t}'" for n, t in par[:max_rader]]
    # Version at: aven samma mening i olika repliker (loggen 2026-12-05: "That front wing is
    # badly damaged." tre ganger i tre olika skaderepliker)
    hela = {t for _, t in par}
    meningar = {}
    for text, n in raknare.items():
        if text in hela:
            continue
        for m in set(re.split(r"(?<=[.!?])\s+", text.strip())):
            if len(m.split()) >= MENING_MIN_ORD:
                meningar[m] = meningar.get(m, 0) + n
    mpar = sorted(((n, m) for m, n in meningar.items() if n >= minst),
                  key=lambda x: (-x[0], x[1]))
    rader += [f"  [upprepning] mening {n}x '{m}'" for n, m in mpar[:max_rader]]
    # Version au: samma replik med andra siffror (loggen 2026-12-09: "Hulkenberg has pitted,
    # you're up to P7" ... P2, sex ganger). Bara siffrorna far skilja, inte namnen.
    grupper = {}
    for text, n in raknare.items():
        nyckel = re.sub(r"\d+(\.\d+)?", "#", text)
        if nyckel != text and text not in hela:
            g = grupper.setdefault(nyckel, [0, set()])
            g[0] += n
            g[1].add(text)
    gpar = sorted(((g[0], k) for k, g in grupper.items() if g[0] >= minst and len(g[1]) > 1),
                  key=lambda x: (-x[0], x[1]))
    rader += [f"  [upprepning] med andra siffror {n}x '{k}'" for n, k in gpar[:max_rader]]
    return rader


def upprepade_amnen(radio, bank, minst=AMNE_MINST, max_rader=10):
    """Version aw: samma amne med olika ord (loggen 2026-12-22: vadret nio ganger, men kollen
    visade bara 3x eftersom orden varierade)."""
    raknare = getattr(radio, "sagda", None) or {}
    antal, exempel = {}, {}
    for kod, mallar in bank.mallar.items():
        if kod in ("inledning", "avslutning"):
            continue
        monster = "|".join(re.sub(r"\\\{\w+\\\}", ".{1,40}?", re.escape(m)) for m in mallar)
        m = re.compile(rf"(?:^|[.!?] )(?:{monster})", re.I)
        for text, n in raknare.items():
            if m.search(text):
                antal[kod] = antal.get(kod, 0) + n
                exempel.setdefault(kod, text)
    par = sorted(((n, k) for k, n in antal.items() if n >= minst), key=lambda x: (-x[0], x[1]))
    return [f"  [upprepning] amne {n}x {k} (t.ex. '{exempel[k]}')" for n, k in par[:max_rader]]


def lag_prioritet():
    """Spelet far alltid foretrade framfor ingenjoren."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL


class Motor:
    """Kopplar ihop delarna. Testbar utan natverk och mikrofon."""

    def __init__(self, tele, hist, rapp, radio, samtal, plan, ptt=None):
        self.t, self.hist, self.rapp, self.radio = tele, hist, rapp, radio
        self.samtal, self.plan, self.ptt = samtal, plan, ptt
        self._knapp_ignorerad = False     # version au: utskriften en gang per paus
        self.inkommande = queue.SimpleQueue()   # (text, sakerhet, sek, okanda)
        self.aktiv = False
        self.paus_tid = -1e9             # senaste byte mellan paus och korning
        self.nasta_tick = 0.0
        self.fel_visat = 0.0
        self._fel_tid = {}
        self._nollstall_vantar = False   # ny session vid mallinjen: nollstall efter malgangen
        self.lyssnare = None             # taligenkanningen (forarnamnen laggs till)
        self._namn_sedda = None

    def _skydda(self, namn, f, *a):
        """Ett fel i en del far aldrig stanga av hela programmet."""
        try:
            return f(*a)
        except Exception:
            nu = time.time()
            if nu - self._fel_tid.get(namn, 0) > 10:
                self._fel_tid[namn] = nu
                print(f"  [fel i {namn}] programmet fortsatter:")
                traceback.print_exc(limit=3)

    def paket(self, data):
        self._skydda("telemetri", self.t.hantera, data)
        self.handelser()

    def handelser(self):
        for typ, d in self.t.hamta_handelser():
            self._skydda(f"handelse {typ}", self._handelse, typ, d)

    def _handelse(self, typ, d):
        if typ == "knappar":
            if self.ptt:
                jag = self.t.jag()
                if (d and not self.aktiv and self.t.ar_race() and jag is not None
                        and jag.resultat == 2):
                    # Version au: spelet skickar knappen i paus och flashback mitt i racet
                    # utan att du trycker (loggen 2026-12-09 18:29-18:31, fem tryck). Efter
                    # malgangen (debrief i menyn) och med tangenten fungerar det som forut.
                    if not self._knapp_ignorerad:
                        print("  [ptt] radioknappen fran spelet ignoreras i pausen")
                        self._knapp_ignorerad = True
                    d = 0
                elif self.aktiv:
                    self._knapp_ignorerad = False
                self.ptt.udp_knappar(d)
        elif typ == "situation":
            if self.aktiv:
                self.plan.situation(d)
        elif typ == "mall":
            if self.aktiv:
                self.plan.mall(d, prio=1 if d.startswith("vsc") else 2)
        elif typ == "varv_klart":
            self.hist.lagg_till(d)
            self.plan.varv_klart(d)
        elif typ == "varv_giltighet":
            self.hist.spelets_giltighet(d)
        elif typ in ("nytt_pb", "nytt_sessionsbasta"):
            if self.aktiv:
                self.plan.tt_basta(typ, *d)
        elif typ == "tillbaka":                 # flashback over mallinjen
            self.hist.tillbaka(d)
            self._flashback(self.t.sessionstid)
        elif typ == "varv_omstart":             # time trial: varvet startades om
            self.plan.tavling.varv_omstart(d)
            self.plan.fokus.omstart()           # version al: lugn paminnelse / stallchefen
        elif typ == "flashback":
            self.hist.tillbaka_tid(d)
            self._flashback(d)
        elif typ == "startljus":
            self.radio.tysta()                  # tyst under startljusen
        elif typ == "garage":
            self.plan.garage(d)
        elif typ == "depa_in":
            self.plan.depa_in()
        elif typ == "depa_ut":
            self.plan.depa_ut()
        elif typ == "flagga":
            self.plan.flagga()
        elif typ == "malgang":
            self.plan.malgang()
        elif typ == "utgang":
            self.plan.utgang()
        elif typ in ("straff", "straff_raknare", "straff_avtjanat"):
            self.plan.tavling.handelse(typ, d)      # sparas aven i pausen, sags nar vi kor
        elif typ == "kollision":
            if self.aktiv:
                self.plan.tavling.handelse(typ, d)
        elif typ in ("overtake", "overtake_lage", "ers_fel"):
            if self.aktiv:
                self.plan.energi.handelse(typ, d)
        elif typ == "fia_flagga":
            if self.aktiv:
                self.plan.fia_flagga(d)
        elif typ == "ny_session":
            self.radio.tysta()
            if d == "vid_malgang":
                self._nollstall_vantar = True   # efter malgangen (berattelsen behover racet)
            else:
                self._nollstall()
            self.plan.b.spara_nyligen()     # version am: minns mellan passen
            print("Ny session.")
        elif typ == "session_klar":
            if self._nollstall_vantar:
                self._nollstall()

    def _nollstall(self):
        self._nollstall_vantar = False
        self.hist.nollstall()
        self.samtal.nollstall()
        self.plan.nollstall()

    def _flashback(self, sessionstid):
        self.paus_tid = time.time()
        self.radio.tysta()                      # inget gammalt far sagas efter en flashback
        self.samtal.flashback(sessionstid)
        self.plan.flashback(sessionstid)
        print(f"  Flashback till {sessionstid:.1f} s. Ko, fragor och nya beslut rensade.")

    def lyssna_av(self):
        """Det du sagt (fran taligenkanning eller textlage) hanteras har, i huvudtraden."""
        while True:
            try:
                rad = self.inkommande.get_nowait()   # (text, sakerhet, sek, okanda[, gissning, fri])
            except queue.Empty:
                return
            if not (rad[0] or "").strip() and (not self.aktiv
                                               or time.time() - self.paus_tid < PAUS_EFTER):
                # Loggen 2026-11-07 20:39: tryck under paus/flashback gav "say again"
                print("  [du] tryck under paus eller flashback, inget svar")
                self.radio.tolkning_klar()
                continue
            if self._paus_under_trycket():
                # Version at: paus eller flashback medan du holl knappen eller innan svaret
                # (loggen 2026-12-05 19:11:43 'does' och 19:15:36 'what's the debrief')
                print(f"  [du] '{rad[0]}': paus eller flashback under trycket, inget svar")
                self.radio.tolkning_klar()
                continue
            self._skydda("samtal", self.samtal.hantera, *rad)

    def _paus_under_trycket(self):
        """True om spelet pausades, startade igen eller gjorde en flashback efter att du
        tryckte pa radioknappen. Ett tryck som borjar i menyn (t.ex. "debrief") galler."""
        r = self.radio
        start, slappt = getattr(r, "_ptt_start", 0.0), getattr(r, "ptt_slappt", -1e9)
        return (0 < start < self.paus_tid and slappt >= start
                and time.time() - slappt < 15)

    def tick(self, nu):
        self._skydda("radio", self.radio.kor_aterkopplingar)
        self.lyssna_av()
        if nu < self.nasta_tick:
            return
        self.nasta_tick = nu + 0.25
        if self.t.fel_format and nu - self.fel_visat > 5:
            print(f"Fel format ({self.t.fel_format}). Satt UDP Format till 2026 i spelet.")
            self.fel_visat = nu
        ny_aktiv = self.t.aktiv_korning(nu)
        if ny_aktiv != self.aktiv:
            self.aktiv = ny_aktiv
            self.paus_tid = time.time()
            self.radio.satt_blockerad(not self.aktiv)
            if self.aktiv:
                self.radio.markera_kommunikation()
            else:
                self.plan.aktiv_sedan = None
            print(f"  {time.strftime('%H:%M:%S')} "
                  + ("Aktiv korning." if self.aktiv else "Paus/meny - radion ar tyst."))
        if self.ptt:
            self._skydda("ptt", self.ptt.tick)
        namn = tuple(self.t.namn)
        if self.lyssnare and namn != self._namn_sedda:
            self._namn_sedda = namn
            self._skydda("ptt", self.lyssnare.lagg_till_namn, [n for n in namn if n])
        if self.aktiv:
            self._skydda("radioplan", self.plan.tick, nu)


MARKERADE_DAGAR = 30


def rensa_markerade(mapp, dagar=MARKERADE_DAGAR, nu=None):
    """Version ap: ljudfiler fran "flag that" som ar aldre an dagar tas bort."""
    if not os.path.isdir(mapp):
        return 0
    grans, borta = (nu or time.time()) - dagar * 86400, 0
    for namn in os.listdir(mapp):
        fil = os.path.join(mapp, namn)
        try:
            if namn.endswith(".wav") and os.path.getmtime(fil) < grans:
                os.remove(fil)
                borta += 1
        except OSError:
            pass
    return borta


def skapa_radio(tradar=None):
    """Version ap: rosten med alla installningar. Anvands aven av forgenerera.py, sa att
    filerna den skapar har samma cachenyckel (forut saknades paus och +3 dB dar, och
    ingenjoren anvande aldrig de forgenererade filerna)."""
    radio_effekt.NIVA_DB = getattr(I, "NIVA_DB", radio_effekt.NIVA_DB)
    radio_effekt.JUBEL_DB = getattr(I, "JUBEL_DB", radio_effekt.JUBEL_DB)
    return Radio(MAPP, I.ROST, I.TEMPO, I.RADIO, I.VOLYM, tradar or I.TTS_TRADAR, I.LJUDCACHE,
                 paus=getattr(I, "PAUS_MENING", 0.0), talare=getattr(I, "TALARE", None),
                 chef_talare=getattr(I, "STALLCHEF_TALARE", None),
                 chef_tempo=getattr(I, "STALLCHEF_TEMPO", None),
                 chef_rost=getattr(I, "STALLCHEF_ROST", None))


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--text", action="store_true", help="skriv fragor i konsolen")
    arg.add_argument("--mikrofoner", action="store_true", help="lista mikrofoner")
    a = arg.parse_args()
    if a.mikrofoner:
        import sounddevice
        print(sounddevice.query_devices())
        return

    logg = getattr(I, "LOGGAR", "loggar")
    fil = loggfil.starta(os.path.join(MAPP, logg) if logg else "", getattr(I, "MAX_LOGGAR", 20))
    if fil:
        print(f"  [logg] sparas i {os.path.relpath(fil, MAPP)}")
    lag_prioritet()
    visa_versioner()
    bank = Replikbank(os.path.join(MAPP, I.REPLIKBANK))
    if getattr(I, "MINNE", ""):
        os.makedirs(os.path.join(MAPP, I.MINNE), exist_ok=True)
        bank.ladda_nyligen(os.path.join(MAPP, I.MINNE, "senaste_repliker.json"))
    borta = rensa_cache(os.path.join(MAPP, I.LJUDCACHE), getattr(I, "CACHE_DAGAR", 30))
    if borta:
        print(f"  [cache] {borta} gamla ljudfiler borttagna (oanvanda i "
              f"{getattr(I, 'CACHE_DAGAR', 30)} dagar)")
    radio = skapa_radio()
    if getattr(I, "STALLCHEF_TALARE", None) is not None:
        print("  [rost] stallchefen: " + (f"talare {I.STALLCHEF_TALARE}" if radio.har_stallchef
                                         else "rosten har bara en talare, ingenjoren tar hans repliker"))
    radio.uttal = bank.uttal
    # Version ak: rostens stamning efter vad repliken handlar om, jubel vid vinst/pall
    if not getattr(I, "STAMNING", True):
        radio.stamningar = {}
    elif getattr(I, "STAMNINGAR", None):
        radio.stamningar = dict(I.STAMNINGAR)
    if not getattr(I, "JUBEL", True):
        radio.jubelljud = []
    radio.stamning_for = lambda text: stamning_av(bank.koder_i(text))
    tele, hist = Telemetri(), Historik()
    rapp = Rapporter(tele, hist, bank)
    samtal = Samtal(tele, hist, bank, rapp, radio, I.TYST_LAGE_MIN)
    samtal.min_sakerhet = I.MIN_SAKERHET
    samtal.min_sakerhet_kommando = getattr(I, "MIN_SAKERHET_KOMMANDO", 0.70)
    if logg and getattr(I, "FELHORNINGAR", True):
        samtal.felhorningar = os.path.join(MAPP, logg, "felhorningar.txt")
    if logg:
        # Version ap: "flag that" sparar ljudet har. Aldre an MARKERADE_DAGAR tas bort.
        samtal.markerade = os.path.join(MAPP, logg, "markerade")
        rensa_markerade(samtal.markerade)
    plan = Radioplan(tele, hist, bank, rapp, radio, samtal, I)
    # Version am: syns direkt om kurvnamnen finns (annars numrerade bromszoner)
    antal = len(plan.coach.kurvor.data)
    print(f"  [kurvor] {antal} banor med kurvnummer" if antal else
          "  [kurvor] kurvor.json saknas: kurvnamn finns inte, bromszoner anvands "
          "(kor hamta_kurvor.py en gang)")
    resurs = Resurs(I.RESURS_LOGG_SEK)
    # Version ak: rosten raknas fram en gang och vanliga svar laggs i cachen, i bakgrunden.
    # (Forut "Radio check." fran cachen, som da inte varmde upp nagonting.)
    radio.forvarm([t for kod in ("svar_radio_check", "svar_radio_check_pepp", "svar_otydlig",
                                 "svar_okand", "svar_noterat_bra")
                   for t in bank.mallar.get(kod, [])])
    radio.forvarm_chef([t for kod, v in bank.mallar.items() if kod.startswith("stallchef_")
                        for t in v])            # version an: stallchefen i cachen

    # ----- Push-to-talk -----
    lyssnare = None
    motor = Motor(tele, hist, rapp, radio, samtal, plan)

    def ptt_start():
        radio.ptt_tryck()
        radio.markera_kommunikation()
        if lyssnare and lyssnare.oppen:
            lyssnare.starta()
            print("  [ptt] lyssnar ...")
        elif lyssnare:
            print("  [ptt] mikrofonen ar inte oppen an (forsoker igen var 10:e sekund)")
        else:
            print("  [ptt] knappen fungerar, men taligenkanningen ar AVSTANGD (se starten)")

    def ptt_stopp(sek):
        print(f"  [ptt] slappt efter {sek:.1f} s")
        radio.ptt_slapp(tolkar=bool(lyssnare and lyssnare.oppen))
        radio.markera_kommunikation()
        if lyssnare:
            lyssnare.stoppa(sek)

    def resultat(text, sakerhet, sek, okanda=0, gissning=None, fri=None, tyst=False):
        radio.markera_kommunikation()
        motor.inkommande.put((text, sakerhet, sek, okanda, gissning, fri, tyst))

    ptt = PTT(I.PTT_TANGENT, I.PTT_UDP_KNAPP, I.PTT_LAGE, I.MAX_TAL_SEK, ptt_start, ptt_stopp)
    motor.ptt = ptt
    modell = valj_modell(MAPP, I.VOSK_MODELL)
    if not os.path.isdir(modell):
        print(f"  [ptt] Hittar inte mappen {os.path.basename(modell)}. Rostkommandon ar avstangda.")
    else:
        print(f"  [ptt] taligenkanning: {os.path.basename(modell)}")
        try:
            mapp = getattr(I, "INSPELNINGAR", "")
            lyssnare = Lyssnare(modell, FRASER, I.MIKROFON, I.ANVAND_GRAMMATIK, resultat,
                                ptt.slut_pa_tal,
                                inspelningar=os.path.join(MAPP, mapp) if mapp else None,
                                max_inspelningar=getattr(I, "MAX_INSPELNINGAR", 100),
                                gissningsbara=GISSNINGSBARA,
                                forstar=forstar if getattr(I, "FRI_TOLKNING", True) else None)
            motor.lyssnare = lyssnare
            knappar = [f"UDP Action {I.PTT_UDP_KNAPP}" if I.PTT_UDP_KNAPP else "",
                       I.PTT_TANGENT or ""]
            if lyssnare.oppen:
                print(f"  [ptt] Klar. Hall nere {' eller '.join(k for k in knappar if k)}.")
        except Exception as fel:
            print(f"  [ptt] Taligenkanningen startade inte: {fel}")
            print("        Kontrollera mikrofonen (python race_engineer.py --mikrofoner)")
            print("        och att paketen finns: pip install vosk sounddevice")

    if a.text:
        def las_text():
            for rad in sys.stdin:
                radio.markera_kommunikation()
                motor.inkommande.put((rad, 1.0, 1.0, 0))
        threading.Thread(target=las_text, daemon=True).start()
        print("  [text] Skriv en fraga och tryck Enter, t.ex. how are my tyres")

    # ----- Telemetri -----
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)
    try:
        sock.bind(("0.0.0.0", I.PORT))
    except OSError as fel:
        print(f"Kan inte lyssna pa port {I.PORT}: {fel}")
        print("Ar ett annat program (t.ex. telemetri_live.py) redan igang?")
        return
    sock.settimeout(0.1)
    rep, mallar = bank.antal()
    print('  [ptt] Konstigt ljud? Sag "flag that" sa markeras det.')     # version ap
    print(f"Race engineer igang. {rep} repliker och {mallar} mallar laddade.")
    print("Kor ut pa banan ...")

    try:
        while True:
            try:
                data, _ = sock.recvfrom(2048)
                motor.paket(data)
                resurs.paket += 1
            except (socket.timeout, ConnectionResetError):
                pass
            nu = time.time()
            motor.tick(nu)
            resurs.tick(nu, radio, motor.aktiv)     # version as: sallan i pausen
    except KeyboardInterrupt:
        rader = upprepningar(radio) + upprepade_amnen(radio, bank)
        if rader:
            print(f"\n  [upprepning] sagt minst {UPPREPNING_MINST} ganger i den har korningen:")
            for rad in rader:
                print(rad)
        else:
            print(f"\n  [upprepning] ingen replik sades {UPPREPNING_MINST} ganger eller fler")
        bank.spara_nyligen()
        print("\nAvslutat.")


if __name__ == "__main__":
    main()
