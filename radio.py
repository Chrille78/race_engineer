# Radio - ko med fyra prioriteter, rostsyntes (Piper), ljudcache och uppspelning.
#   1 = kritiskt (far avbryta annat tal)   2 = viktig strategi / svar till dig
#   3 = normal raceinfo                    4 = lag prio (uppmuntran, skamt)
#
# Regler (andrade 2026-10-24):
#   * Ett meddelande kontrolleras igen PRECIS fore uppspelning: giltighetstid,
#     villkor, om nyare info om samma amne kommit, PTT och blockering.
#   * Medan du haller PTT borjar ingenting spelas. Nar du slapper far bara ditt
#     svar (eller nagot kritiskt) borja under SVARSFONSTER sekunder.
#   * Svar till dig kan ha en fordrojning (naturlig paus) utan att nagot blockeras.
#   * "efter"-funktioner meddelar om meddelandet faktiskt spelades. De kors i
#     huvudtraden via kor_aterkopplingar(), sa programlogiken bara har en trad.

import copy
import hashlib
import os
import queue
import random
import re
import threading
import time
import wave

import numpy as np

try:
    import winsound
except ImportError:          # inte Windows: tyst testlage
    winsound = None

import radio_effekt
from radio_effekt import skapa_wav

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

LIVSTID = {1: 12, 2: 15, 3: 8, 4: 5}  # sekunder ett meddelande far vanta i kon
# (1 = 12 s: tva kritiska samtidigt, t.ex. safety car + rod flagg, ska bada hinna sagas)
SVARSFONSTER = 3.0                    # sek efter PTT da bara svar/kritiskt far borja
TOLKNING_MAX = 6.0                    # sek: langst vantan pa taligenkanningen (version ai)
UPPREPNING_SEK = 300                  # samma rutinreplik sags inte igen inom sa manga sek
RADIO_VANTA_MAX = 4.0                 # version an: sek vanlig info hogst vantar pa en raksträcka
KEDJA_SEK = 12.0                      # version ap: tva meddelanden sa tatt = en kedja
KEDJA_PAUS = 4.0                      # sek tystnad innan ett tredje far komma (loggen 20:54)
SVARSTID_LOGG = 20                    # sek efter PTT: svarstiden skrivs i loggen (version ak)

# ---------- Version ak: stamningar och jubel ----------
# Piper har ingen kansla. Glad/fokuserad/mjuk later olika genom tempo (faktor pa TEMPO,
# lagre = snabbare), tonhojd (halvtoner), variation i intonationen (Pipers noise_scale och
# noise_w_scale, rostens standard 0.667 och 0.8) och styrka (dB extra i radions begransare).
# \"lugn\" ar rosten som forut. Andra garna i installningar.py (STAMNINGAR).
# Version al: bara en mild glad rost (du provade, \"det kandes ratt\"). Tonhojd och extra
# variation lat konstigt i version ak och ar borta.
STAMNINGAR = {
    "glad": {"tempo": 0.95, "ton": 0.0, "niva": 1.5},
}
STAMNING_KOD = [   # replikens kod (situation eller mall) -> stamning. Forsta traffen galler.
    ("glad", re.compile(r"^(position_gained|fastest_lap|snabbast_igen|nytt_basta|minne_basta"
                        r"|tt_nytt_(pb|sessionsbasta)|malgang_(vinst|podium|upp)|depa_forbi"
                        r"|sektor_basta|svar_tempo_(pb|basta)|setup_jamfor(_kort)?_battre"
                        r"|stall_tack|kval_pole|berattelse_snabbast)")),
    ("glad", re.compile(r"^(stallchef_vinst|stallchef_pall|sista_varvet_pall)")),
]
JUBEL_MAPP = "ljud"                   # jubel1.wav, jubel2.wav ... (garaget jublar)
JUBEL_NIVA = {"malgang_vinst": 1.0, "malgang_podium": 0.5}   # 1.0 = JUBEL_DB under rosten


def stamning_av(koder):
    """(stamning, jubel) for en replik, fran koderna i den ([(position, kod)], se
    Replikbank.koder_i). Forsta koden med en stamning galler, jubel = starkast."""
    stamning, jubel = "lugn", 0.0
    for _, kod in koder:
        jubel = max(jubel, JUBEL_NIVA.get(kod, 0.0))
        if stamning == "lugn":
            for namn, m in STAMNING_KOD:
                if m.match(kod):
                    stamning = namn
                    break
    return stamning, jubel


def las_ljud(fil):
    """Wav (8, 16, 24 eller 32 bitar, mono eller stereo) -> (prover -1..1 mono, hz)."""
    with wave.open(fil, "rb") as w:
        kanaler, bredd, hz = w.getnchannels(), w.getsampwidth(), w.getframerate()
        rad = w.readframes(w.getnframes())
    if bredd == 1:
        x = (np.frombuffer(rad, dtype=np.uint8).astype(np.float64) - 128) / 128
    elif bredd == 2:
        x = np.frombuffer(rad, dtype="<i2").astype(np.float64) / 32768
    elif bredd == 3:
        b = np.frombuffer(rad, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(v >= 1 << 23, v - (1 << 24), v).astype(np.float64) / (1 << 23)
    elif bredd == 4:
        x = np.frombuffer(rad, dtype="<i4").astype(np.float64) / (1 << 31)
    else:
        raise ValueError(f"{bredd * 8} bitar stods inte")
    if kanaler > 1:
        x = x[:len(x) // kanaler * kanaler].reshape(-1, kanaler).mean(axis=1)
    return x, hz


def ladda_rost(fil, tradar):
    """Laddar Piper med begransat antal tradar och utan 'spinnande' tradar,
    sa att rostsyntesen inte tar processorkraft fran spelet."""
    import onnxruntime
    from piper import PiperVoice
    original = onnxruntime.SessionOptions

    def begransad():
        o = original()
        o.intra_op_num_threads = tradar
        o.inter_op_num_threads = 1
        o.enable_cpu_mem_arena = False     # annars vaxer RAM for varje ny meningslangd
        o.enable_mem_pattern = False
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")
        o.add_session_config_entry("session.inter_op.allow_spinning", "0")
        return o

    onnxruntime.SessionOptions = begransad
    try:
        return PiperVoice.load(fil)
    finally:
        onnxruntime.SessionOptions = original



def rost_stampel(mapp, rostfil):
    """Version ap: rostfilens storlek i cachenyckeln (bytt rostfil = nya ljudfiler)."""
    try:
        return f"#{os.path.getsize(os.path.join(mapp or '', rostfil))}" if rostfil else ""
    except OSError:
        return ""


def rensa_cache(mapp, dagar, nu=None):
    """Tar bort cachefiler som inte anvants pa 'dagar' dagar (gamla rostinstallningar,
    repliker som tagits bort). Anvanda filer far ny tid nar de spelas. Returnerar antal."""
    if not dagar or not os.path.isdir(mapp):
        return 0
    grans = (nu or time.time()) - dagar * 86400
    antal = 0
    for namn in os.listdir(mapp):
        if not namn.endswith((".wav", ".tmp")):
            continue
        fil = os.path.join(mapp, namn)
        try:
            if os.path.getmtime(fil) < grans:
                os.remove(fil)
                antal += 1
        except OSError:
            pass
    return antal

class Meddelande:
    __slots__ = ("prio", "text", "amne", "skapad", "klar_fran", "giltig_till", "villkor",
                 "fran_forare", "gen", "efter", "behall", "vanta_svar", "stamning", "jubel",
                 "roll", "ptt_kvar")


class Radio:
    def __init__(self, mapp, rostfil, tempo, radio_pa, volym, tradar, cachemapp,
                 klocka=time.time, starta=True, paus=0.0, talare=None, chef_talare=None,
                 chef_tempo=None, chef_rost=None):
        self.klocka = klocka
        self.mapp = mapp
        self.radio_pa = radio_pa
        self.rost = None
        self.syntes = None
        self._chef_fil = self._chef_rost = None
        self.chef_syntes = None            # version al: stallchefens rost (None = ingen)
        if rostfil:
            from piper import SynthesisConfig
            self.rost = ladda_rost(os.path.join(mapp, rostfil), tradar)
            self.syntes = SynthesisConfig(length_scale=tempo, volume=1.0 if radio_pa else volym,
                                          speaker_id=talare if self._flera(talare) else None)
            self._chef_fil = (os.path.join(mapp, chef_rost)
                              if chef_rost and chef_rost != rostfil else None)
            self._chef_rost = None
            if chef_talare is not None and self._chef_fil and os.path.exists(self._chef_fil):
                # Version an: stallchefen fran en egen rost (vctk) som bara laddas nar en
                # replik saknas i cachen. Ingenjoren har sin vanliga rost.
                self.chef_syntes = SynthesisConfig(length_scale=chef_tempo or tempo,
                                                   volume=1.0 if radio_pa else volym,
                                                   speaker_id=chef_talare)
            elif chef_talare is not None and self._chef_fil:
                print(f"  [rost] {chef_rost} saknas, ingenjoren tar stallchefens repliker")
            elif chef_talare is not None and self._flera(chef_talare):
                # Version al: stallchefen ar en annan talare i samma rostmodell (inga
                # extra resurser). Rosten maste ha flera talare (t.ex. en_GB-vctk-medium).
                self.chef_syntes = SynthesisConfig(length_scale=chef_tempo or tempo,
                                                   volume=1.0 if radio_pa else volym,
                                                   speaker_id=chef_talare)
        self.paus = paus                   # sek tystnad mellan meningarna (version ai)
        self.talare = talare
        self.stamningar = dict(STAMNINGAR)  # version ak: {} = alltid samma rost
        self.stamning_for = None           # funktion(text) -> (stamning, jubel), se race_engineer
        self.upptagen_fn = None            # version an: funktion() -> True nar du bromsar/svanger
        self._syn = {}                     # stamning -> Pipers installning
        self._syntes_las = threading.Lock()
        self.senaste_syntes = None         # sek for senaste rostsyntesen (None = fran cachen)
        self.jubelljud = self._las_jubel(mapp)
        self._senaste_jubel = None
        self.cachemapp = os.path.join(mapp, cachemapp)
        os.makedirs(self.cachemapp, exist_ok=True)
        stampel = rost_stampel(mapp, rostfil)    # version ap: en ny rostfil = nya ljudfiler
        self._cachenyckel = (f"{rostfil}{stampel}|{tempo}|{radio_pa}|{volym}|"
                             f"{radio_effekt.cachenyckel()}" + (f"|paus{paus}" if paus else "")
                             + (f"|talare{talare}" if talare is not None else ""))
        self._chefnyckel = (f"{chef_rost or rostfil}|chef{chef_talare}|{chef_tempo}|"
                            f"{radio_effekt.cachenyckel()}")
        self._ko = []
        self._las = threading.Condition()
        self._pratar = 0
        self._avbryt = threading.Event()
        self._nr = 0
        self._langd = {}
        self._gen = {}                     # amne -> senaste generation
        self._aktuell = None               # meddelandet som behandlas just nu
        self.uttal = {}                    # namn -> stavning for rosten (fliken Uttal)
        self._aterkoppling = queue.SimpleQueue()
        self.blockerad = True
        self.tyst_till = 0.0
        self.ptt_aktiv = False
        self._ptt_start = 0.0
        self.ptt_slappt = -1e9             # nar du senast slappte radioknappen
        self.vantar_svar_till = 0.0
        self.tolkar_till = 0.0             # taligenkanningen arbetar: svaret ar pa vag
        self._spelade = {}                 # text -> nar den senast spelades (rutin)
        self.senaste_kommunikation = klocka()
        self.senaste = []                  # de senaste replikerna som borjat spelas
        self.senaste_filer = []            # version ap: deras ljudfiler ("flag that")
        self._starter = []                 # version ap: nar de senaste borjade
        self._senast_slut = -1e9           # version ap: nar det senaste slutade
        self.sagda = {}                    # text -> antal ganger spelad (version aj, "Avslutat")
        self.tts_tider = []
        if starta:
            threading.Thread(target=self._talare, daemon=True).start()

    def _flera(self, talare):
        """Har rosten flera talare (och finns talaren)? Annars ignoreras talaren."""
        if talare is None or self.rost is None:
            return False
        n = getattr(getattr(self.rost, "config", None), "num_speakers", 1) or 1
        if n <= 1 or not 0 <= talare < n:
            print(f"  [rost] talare {talare} finns inte i rosten (den har {n}), anvands inte")
            return False
        return True

    def _chef_modell(self):
        """Version an: stallchefens rost. En egen rostfil laddas forst nar den behovs."""
        if not self._chef_fil:
            return self.rost
        if self._chef_rost is None:
            t0 = time.perf_counter()
            self._chef_rost = ladda_rost(self._chef_fil, 1)
            print(f"  [rost] stallchefens rost laddad ({time.perf_counter() - t0:.1f} s)")
        return self._chef_rost

    def forvarm_chef(self, texter, trad=True):
        """Version an: alla stallchefens repliker i cachen. Saknas nagon laddas hans rost en
        gang, sedan slapps den (ingen extra RAM under korningen)."""
        if self.chef_syntes is None:
            return

        def kor():
            try:
                for t in texter:
                    if t and "{" not in t:
                        self.chef_ljudfil(t[:1].upper() + t[1:])
            except Exception as fel:
                print(f"  [rost] stallchefens repliker kunde inte skapas: {fel}")
            finally:
                if self._chef_fil:
                    self._chef_rost = None
        if trad:
            threading.Thread(target=kor, daemon=True).start()
        else:
            kor()

    @property
    def har_stallchef(self):
        return self.chef_syntes is not None

    # ---------- Styrning ----------
    def sag(self, text, prio=3, amne=None, livstid=None, villkor=None, fran_forare=False,
            fordrojning=0.0, efter=None, behall=False, vanta_svar=0.0, roll=None,
            ptt_kvar=False):
        """Lagger ett meddelande i kon. True = accepterat (inte samma sak som spelat:
        anvand efter=funktion(spelad) for att fa veta det)."""
        if not text:
            return False
        nu = self.klocka()
        with self._las:
            if self.blockerad and not (fran_forare or behall):
                return False
            if prio >= 3 and nu < self.tyst_till:
                return False
            if prio == 4 and (self._pratar or self._ko):
                return False                  # lag prio vantar inte i ko
            m = Meddelande()
            m.prio, m.text, m.amne, m.skapad = prio, text, amne, nu
            m.klar_fran = nu + max(0.0, fordrojning or 0.0)
            m.giltig_till = m.klar_fran + (livstid or LIVSTID[prio])
            m.villkor, m.fran_forare, m.efter = villkor, fran_forare, efter
            m.behall = behall            # t.ex. malgangen: sags aven om sessionen just slutat
            m.vanta_svar = vanta_svar    # en fraga: tyst sa lange efter att den spelats
            m.gen = 0
            m.roll = roll                # version al: \"stallchef\" = stallchefens rost
            m.ptt_kvar = ptt_kvar        # version as: kastas inte nar du trycker pa radion
            m.stamning, m.jubel = "lugn", 0.0
            if self.stamning_for:
                try:
                    m.stamning, m.jubel = self.stamning_for(text)
                except Exception:
                    pass
            if amne:                          # nyare info om samma sak ersatter aldre
                m.gen = self._gen.get(amne, 0) + 1
                self._gen[amne] = m.gen
                self._kasta([x for x in self._ko if x.amne == amne])
            if fran_forare:
                self.vantar_svar_till = 0.0   # svaret ar har, fonstret behovs inte
                self.tolkar_till = 0.0
            self._ko.append(m)
            if prio == 1 and self._pratar > 1:
                self._avbryt.set()            # kritiskt avbryter
            self._las.notify()
        return True

    def ptt_tryck(self):
        """Du trycker pa radioknappen: tystna (utom kritiskt) och rensa gammalt."""
        with self._las:
            self.ptt_aktiv = True
            self._ptt_start = self.klocka()
            # Version as: egna straff och varningar ligger kvar (loggen 2026-12-03 18:45:07:
            # varningen for kontakten kastades nar du svarade pa vingfragan)
            self._kasta([m for m in self._ko if m.prio != 1 and not getattr(m, "ptt_kvar", False)])
            if self._pratar >= 2:
                self._avbryt.set()

    avbryt_for_ptt = ptt_tryck            # gammalt namn

    def ptt_slapp(self, tolkar=False):
        """Du slapper knappen. Kvarvarande meddelanden far tillbaka tiden du pratade,
        och under SVARSFONSTER sekunder far bara svaret till dig (eller kritiskt) borja.
        tolkar = taligenkanningen arbetar: fonstret ar oppet tills tolkning_klar() (hogst
        TOLKNING_MAX s). Loggen 2026-11-09 18:41: tolkningen tog over 3 s och en
        overtake-replik hann fore "Copy, box this lap"."""
        with self._las:
            if not self.ptt_aktiv:
                return
            self.ptt_aktiv = False
            nu = self.klocka()
            self.ptt_slappt = nu
            hallit = nu - self._ptt_start
            for m in self._ko:
                m.giltig_till += hallit
            self.vantar_svar_till = nu + SVARSFONSTER
            self.tolkar_till = nu + TOLKNING_MAX if tolkar else 0.0
            self._las.notify()

    def tolkning_klar(self):
        """Det du sa har tolkats. Kommer ett svar sa koas det nu, annars ar fonstret slut."""
        with self._las:
            self.tolkar_till = 0.0
            self._las.notify()

    def vanta_pa_svar(self, sek):
        """En fraga har hörts: under sek sekunder far bara kritiskt eller ditt svar borja."""
        with self._las:
            self.vantar_svar_till = max(self.vantar_svar_till, self.klocka() + sek)

    def kasta_amne(self, amne):
        """Tar bort allt med amnet ur kon (t.ex. ingenjorens fragor nar du just pratat)."""
        with self._las:
            self._kasta([m for m in self._ko if m.amne == amne])

    def rensa_rutin(self):
        """Tar bort vanlig raceinfo ur kon (t.ex. vid depastopp: avstanden stammer inte)."""
        with self._las:
            self._kasta([m for m in self._ko if m.prio >= 3 and not m.fran_forare])

    def tysta(self):
        """Tom kon och avbryt. Det som far ga klart (behall) avbryts inte."""
        with self._las:
            self._kasta([m for m in self._ko if not m.behall])
            if self._pratar and not (self._aktuell and self._aktuell.behall):
                self._avbryt.set()

    def satt_blockerad(self, b):
        if b and not self.blockerad:
            self.tysta()
        self.blockerad = b

    def ledig(self):
        return not self._pratar and not self._ko

    def markera_kommunikation(self):
        self.senaste_kommunikation = self.klocka()

    def kor_aterkopplingar(self):
        """Kors i huvudtraden: talar om for resten av programmet vad som faktiskt sades."""
        while True:
            try:
                efter, spelad = self._aterkoppling.get_nowait()
            except queue.Empty:
                return
            try:
                efter(spelad)
            except Exception as fel:
                print(f"  [fel efter radio] {fel}")

    # ---------- Internt ----------
    def _kasta(self, lista):
        """Tar bort meddelanden ur kon (las maste vara taget)."""
        for m in lista:
            if m in self._ko:
                self._ko.remove(m)
            self._aterkoppla(m, False)

    def _aterkoppla(self, m, spelad):
        if m.efter:
            self._aterkoppling.put((m.efter, spelad))

    def _valj(self):
        """Valjer nasta meddelande som far spelas nu (las maste vara taget)."""
        nu = self.klocka()
        self._kasta([m for m in self._ko if m.giltig_till < nu])
        if self.ptt_aktiv or not self._ko:
            return None
        redo = [m for m in self._ko if m.klar_fran <= nu]
        svar_pa_vag = nu < self.vantar_svar_till or nu < self.tolkar_till or any(
            m.fran_forare and m.klar_fran > nu for m in self._ko)
        if svar_pa_vag:                       # ingenting far komma fore svaret till dig
            redo = [m for m in redo if m.prio == 1 or m.fran_forare]
        upptagen = self.upptagen_fn
        if upptagen and redo:
            # Version an: vanlig info (prio 3-4) vantar medan du bromsar hart eller ar mitt i
            # en kurva, hogst RADIO_VANTA_MAX s. Varningar och svar till dig gar direkt.
            try:
                nu_upptagen = upptagen()
            except Exception:
                nu_upptagen = False
            if nu_upptagen:
                redo = [m for m in redo if m.prio <= 2 or m.fran_forare
                        or nu - m.klar_fran > RADIO_VANTA_MAX]
        if redo and self._i_kedja(nu):
            # Version ap: hogst tva meddelanden i rad, sedan en kort tystnad (loggen
            # 20:53:56-20:54:06: fyra pa 10 s och fragan forsvann). Kritiskt och svar gar.
            # Viktigt (prio 2, t.ex. depan och rivaler) far fortsatta, men inte fragor.
            redo = [m for m in redo if m.fran_forare or m.behall
                    or (m.prio <= 2 and not m.vanta_svar)]
        if not redo:
            return None
        m = min(redo, key=lambda m: (m.prio, not m.fran_forare, m.skapad))   # svaret forst
        self._ko.remove(m)
        self._pratar = m.prio
        self._aktuell = m
        self._avbryt.clear()
        return m

    def _i_kedja(self, nu):
        s = self._starter
        return (len(s) >= 2 and s[-1] - s[-2] <= KEDJA_SEK
                and nu - self._senast_slut < KEDJA_PAUS)

    def _nasta_vantan(self):
        nu = self.klocka()
        tider = [m.klar_fran - nu for m in self._ko if m.klar_fran > nu]
        if self._ko and self._i_kedja(nu):
            tider.append(self._senast_slut + KEDJA_PAUS - nu)
        if self.vantar_svar_till > nu:
            tider.append(self.vantar_svar_till - nu)
        if self.tolkar_till > nu:
            tider.append(self.tolkar_till - nu)
        return max(0.02, min(tider + [0.5]))

    def _talare(self):
        while True:
            with self._las:
                m = self._valj()
                while m is None:
                    self._las.wait(self._nasta_vantan())
                    m = self._valj()
            self._behandla(m)

    def steg(self):
        """For tester: behandla ett meddelande direkt i anropande trad."""
        with self._las:
            m = self._valj()
        if m:
            self._behandla(m)
        return m

    def _villkor_ok(self, m):
        if not m.villkor:
            return True
        try:
            return bool(m.villkor())
        except Exception:
            return False

    def _behandla(self, m):
        pratade = spelad = False
        aterlagt = False
        try:
            if not self._villkor_ok(m):
                return                        # situationen har andrats
            self.senaste_syntes = None
            fil, langd = (self._skapa_ljud(m.text, m.stamning, m.jubel) if m.roll is None
                          else self._skapa_ljud(m.text, m.stamning, m.jubel, roll=m.roll))
            with self._las:                   # rostsyntesen kan ta tid: kolla allt igen
                if self.ptt_aktiv and m.prio == 1 and not self._avbryt.is_set():
                    self._ko.append(m)        # kritiskt vantar tills du slappt knappen
                    aterlagt = True
                    return
                ok = (not self._avbryt.is_set()
                      and not self.ptt_aktiv
                      and not (self.blockerad and not (m.fran_forare or m.behall))
                      and self.klocka() <= m.giltig_till
                      and (not m.amne or self._gen.get(m.amne) == m.gen)
                      and not self._nyss_sagd(m))
            if not ok or not self._villkor_ok(m):
                return
            self.senaste.append(m.text)       # for "say again"
            del self.senaste[:-5]
            self.senaste_filer.append(fil)
            del self.senaste_filer[:-5]
            self._starter.append(self.klocka())
            del self._starter[:-3]
            self._spelade[m.text] = self.klocka()
            self.sagda[m.text] = self.sagda.get(m.text, 0) + 1
            self._visa(m)
            pratade = True
            sedan = self.klocka() - self.ptt_slappt
            if m.fran_forare and 0 <= sedan < SVARSTID_LOGG:
                # Version ak: hur lang tid svaret tog (forsta radio check var langsam)
                rost = (f"rosten {self.senaste_syntes:.1f} s" if self.senaste_syntes is not None
                        else "fran cachen")
                print(f"  [ptt] svaret borjade {sedan:.1f} s efter att du slappte knappen "
                      f"({rost})")
            self._spela(fil)
            spelad = self._vanta(langd)
            if not spelad:
                self._stoppa_ljud()
        except Exception as fel:
            print(f"  [fel i radion] {fel}")
        finally:
            with self._las:
                self._pratar = 0
                self._aktuell = None
                if spelad and m.vanta_svar:   # direkt, fore nasta meddelande (version ai)
                    self.vantar_svar_till = max(self.vantar_svar_till,
                                                self.klocka() + m.vanta_svar)
            if pratade:
                self.senaste_kommunikation = self.klocka()
                self._senast_slut = self.klocka()
            if not aterlagt:
                self._aterkoppla(m, spelad)

    def _nyss_sagd(self, m):
        """Samma rutinreplik ordagrant inom UPPREPNING_SEK s: inte igen (version ai).
        Svar till dig och viktigt (prio 1-2) upprepas alltid."""
        if m.fran_forare or m.prio < 3:
            return False
        nar = self._spelade.get(m.text)
        if len(self._spelade) > 200:
            grans = self.klocka() - UPPREPNING_SEK
            self._spelade = {t: n for t, n in self._spelade.items() if n >= grans}
        return nar is not None and self.klocka() - nar < UPPREPNING_SEK

    # ---------- Ljud (bytbart i tester) ----------
    def _visa(self, m):
        vem = "stallchef" if getattr(m, "roll", None) == "stallchef" else f"radio P{m.prio}"
        print(f"  {time.strftime('%H:%M:%S')} [{vem}] {m.text}")

    def _skapa_ljud(self, text, stamning=None, jubel=0.0, roll=None):
        if roll == "stallchef" and self.chef_syntes is not None:
            return self.chef_ljudfil(text, jubel)
        return self.ljudfil(text, stamning, jubel)

    def chef_ljudfil(self, text, jubel=0.0):
        """Version al: stallchefens rost (samma modell, annan talare). Sparas i cachen."""
        text = self._tal(text)
        jub = self._valj_jubel(jubel)
        if jub or any(c.isdigit() for c in text):
            self._nr = 1 - self._nr
            fil = os.path.join(self.mapp, f"tal{self._nr}.wav")
        else:
            h = hashlib.sha1((self._chefnyckel + "|" + text).encode()).hexdigest()[:16]
            fil = os.path.join(self.cachemapp, h + ".wav")
            if fil in self._langd:
                return fil, self._langd[fil]
            if os.path.exists(fil):
                try:
                    with wave.open(fil, "rb") as w:
                        self._langd[fil] = w.getnframes() / w.getframerate()
                    return fil, self._langd[fil]
                except (wave.Error, EOFError, OSError):
                    pass
        with self._syntes_las:
            t0 = time.perf_counter()
            rost = self._chef_modell()
            langd = skapa_wav(rost, text, self.chef_syntes, fil + ".tmp", self.radio_pa,
                              paus=self.paus, jubel=jub)
            self.senaste_syntes = time.perf_counter() - t0
        os.replace(fil + ".tmp", fil)
        if not jub and not any(c.isdigit() for c in text):
            self._langd[fil] = langd
        return fil, langd

    def _spela(self, fil):
        if winsound:
            winsound.PlaySound(fil, winsound.SND_FILENAME | winsound.SND_ASYNC
                               | winsound.SND_NODEFAULT)

    def _stoppa_ljud(self):
        if winsound:
            winsound.PlaySound(None, 0)

    def _vanta(self, sek):
        """True om hela meddelandet hann spelas, False om det avbrots."""
        return not self._avbryt.wait(sek)

    # ---------- Stamningar, jubel och forvarmning (version ak) ----------
    def _stamning_param(self, stamning):
        if not stamning or stamning == "lugn":
            return None
        return self.stamningar.get(stamning) or None

    def _nyckel(self, stamning):
        """Cachenyckeln. \"lugn\" (och ingen stamning) ger samma filer som forut."""
        p = self._stamning_param(stamning)
        if not p:
            return self._cachenyckel
        return f"{self._cachenyckel}|st:{stamning}:{sorted(p.items())}"

    def _syn_for(self, stamning):
        p = self._stamning_param(stamning)
        if not p or self.syntes is None:
            return self.syntes
        if stamning not in self._syn:
            syn = copy.copy(self.syntes)
            bas = getattr(self.syntes, "length_scale", None) or 1.0
            syn.length_scale = bas * p.get("tempo", 1.0) * 2 ** (p.get("ton", 0.0) / 12)
            if p.get("variation") is not None:
                syn.noise_scale = p["variation"]
            if p.get("variation_w") is not None:
                syn.noise_w_scale = p["variation_w"]
            self._syn[stamning] = syn
        return self._syn[stamning]

    def _las_jubel(self, mapp):
        """Jubelljuden i mappen ljud (jubel*.wav). Andra format hoppas over."""
        katalog = os.path.join(mapp or "", JUBEL_MAPP)
        if not os.path.isdir(katalog):
            return []
        ut = []
        for namn in sorted(os.listdir(katalog)):
            if not namn.lower().startswith("jubel"):
                continue
            fil = os.path.join(katalog, namn)
            if not namn.lower().endswith(".wav"):
                print(f"  [ljud] {namn}: bara wav-filer anvands, hoppas over")
                continue
            try:
                x, hz = las_ljud(fil)
            except Exception as fel:
                print(f"  [ljud] {namn} gick inte att lasa: {fel}")
                continue
            if len(x) > hz // 2 and np.max(np.abs(x)) > 0:
                ut.append((x, hz))
        if ut:
            print(f"  [ljud] {len(ut)} jubelljud laddade")
        return ut

    def _valj_jubel(self, niva):
        if not niva or not self.jubelljud:
            return None
        val = [j for j in self.jubelljud if j is not self._senaste_jubel] or self.jubelljud
        j = random.choice(val)
        self._senaste_jubel = j
        return j, niva

    def forvarm(self, texter, trad=True):
        """Version ak: raknar fram rosten en gang (forsta syntesen ar alltid langsam) och
        lagger de vanligaste svaren i cachen, i bakgrunden medan programmet startar."""
        if not self.rost:
            return

        def kor():
            try:
                fil = os.path.join(self.mapp, f"varm{threading.get_ident()}.wav")
                self._syntes("Radio check, loud and clear.", fil, varm=True)
                try:
                    os.remove(fil)
                except OSError:
                    pass
                for t in texter:
                    if t and "{" not in t:
                        self.ljudfil(t[:1].upper() + t[1:], varm=True)
            except Exception as fel:
                print(f"  [rost] forvarmningen misslyckades: {fel}")
        if trad:
            threading.Thread(target=kor, daemon=True).start()
        else:
            kor()

    @staticmethod
    def _tillval(stamning, jubel, varm):
        """Bara det som inte ar standard skickas vidare till _syntes."""
        ut = {}
        if stamning and stamning != "lugn":
            ut["stamning"] = stamning
        if jubel:
            ut["jubel"] = jubel
        if varm:
            ut["varm"] = True
        return ut

    def _syntes(self, text, fil, stamning=None, jubel=None, varm=False):
        p = self._stamning_param(stamning) or {}
        with self._syntes_las:                # rosten anvands aldrig fran tva tradar samtidigt
            t0 = time.perf_counter()
            langd = skapa_wav(self.rost, text, self._syn_for(stamning), fil, self.radio_pa,
                              paus=self.paus, ton=p.get("ton", 0.0),
                              niva_extra=p.get("niva", 0.0), jubel=jubel)
            tid = time.perf_counter() - t0
        if not varm:                          # forvarmningen raknas inte som en replik
            self.senaste_syntes = tid
            self.tts_tider.append(tid)
            del self.tts_tider[:-50]
        return langd

    def _tal(self, text):
        """Texten som rosten far: namn byts mot en stavning som later ratt (hela ord)."""
        for namn, stavning in self.uttal.items():
            text = re.sub(rf"\b{re.escape(namn)}\b", stavning, text)
        return text

    def ljudfil(self, text, stamning=None, jubel=0.0, varm=False):
        """Repliker utan siffror sparas i cachen och ateranvands.
        Loggen visar namnet som i spelet. Rosten och cachen anvander uttalet.
        Version ak: stamning andrar rosten (egen cachenyckel), jubel sparas aldrig."""
        text = self._tal(text)
        jub = self._valj_jubel(jubel)
        if jub or any(c.isdigit() for c in text):
            self._nr = 1 - self._nr
            fil = os.path.join(self.mapp, f"tal{self._nr}.wav")
            return fil, self._syntes(text, fil, **self._tillval(stamning, jub, varm))
        h = hashlib.sha1((self._nyckel(stamning) + "|" + text).encode()).hexdigest()[:16]
        fil = os.path.join(self.cachemapp, h + ".wav")
        if fil in self._langd:
            return fil, self._langd[fil]
        langd = None
        if os.path.exists(fil):
            try:
                with wave.open(fil, "rb") as w:
                    langd = w.getnframes() / w.getframerate()
            except (wave.Error, EOFError, OSError):
                langd = None                  # trasig fil (t.ex. avbruten skrivning)
        if langd is None:
            tmp = f"{fil}.{threading.get_ident()}.tmp"    # forvarmningen kan skriva samtidigt
            langd = self._syntes(text, tmp, **self._tillval(stamning, None, varm))
            os.replace(tmp, fil)
        else:
            try:
                os.utime(fil)                 # anvand nu: rensas inte (se rensa_cache)
            except OSError:
                pass
        self._langd[fil] = langd
        return fil, langd
