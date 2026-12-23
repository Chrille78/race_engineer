# Push-to-talk och taligenkanning (Vosk, helt lokalt).
#   Knappen: en UDP Action-knapp pa ratten (via spelets telemetri) eller en tangent.
#   Mikrofonen spelas bara in medan knappen ar nere.

import json
import os
import queue
import re
import sys
import threading
import time
import wave
from array import array
from collections import deque

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

BAS_UDP = 0x00100000      # UDP Action 1 enligt specen, 2 = <<1 osv

# Vosk-modeller i den ordning de provas nar VOSK_MODELL = "auto". lgraph ar borttagen:
# med din rost horde den "the" for "check damage" (igenkanning_test.py 2026-11-02).
MODELLER = ["vosk-model-small-en-us-0.15"]
TOPP_VARNING = 32000      # topp i inspelningen (av 32767): nara overstyrning
TYST_TOPP = 150           # version aw: topp under detta = helt tyst, micken ar troligen av
MISSAR_TIPS = 3           # version aw: sa manga forsok i rad utan ett ord: ar det ratt mick?
VARNING_PAUS = 600        # sek mellan varningarna om mikrofonnivan
ANDRA_PAUS = (0.5, 1.0, 0.0)   # sek tystnad runt ljudet i andra forsoket (provas i tur och ordning)
FRI_MIN_SEK = 0.5         # kortare tryck far ingen fri tolkning (oavsiktliga tryck)
FRI_MIN = 0.6             # minsta sakerhet for Vosks fria tolkning (reserv nar fraserna inte racker)


def valj_modell(mapp, installning):
    """Modellmappen att anvanda. "auto" = den storsta som finns bredvid programmet."""
    if installning and installning != "auto":
        return os.path.join(mapp, installning)
    for namn in MODELLER:
        if os.path.isdir(os.path.join(mapp, namn)):
            return os.path.join(mapp, namn)
    return os.path.join(mapp, MODELLER[-1])


def hitta_mikrofon(enheter, namn):
    """Version aw: numret pa mikrofonen vars namn innehaller namn (t.ex. "Realtek"), annars
    None. "Stereo Mix (Realtek)" och linjeingangar valjs bara om ingen mikrofon passar."""
    traffar = [(i, d["name"].lower()) for i, d in enumerate(enheter)
               if d["max_input_channels"] > 0 and namn.strip().lower() in d["name"].lower()]
    for i, n in traffar:
        if "mic" in n.replace("microsoft", "") or "mik" in n:
            return i
    return traffar[0][0] if traffar else None


def topp(data):
    """Hogsta nivan i 16-bitarsljud (0-32768)."""
    if not data:
        return 0
    a = array("h")
    a.frombytes(data[:len(data) - len(data) % 2])
    return max((abs(x) for x in a), default=0)


def fras_i(text, fraser):
    """Langsta kanda frasen som finns som hela ord i texten, eller None."""
    t = " " + " ".join(text.replace("[unk]", " ").lower().split()) + " "
    for f in sorted(fraser, key=len, reverse=True):
        if f" {f} " in t:
            return f
    return None


def sammanstall(delar):
    """Vosks delresultat -> (text, sakerhet, antal okanda ord)."""
    alla = [w for d in delar for w in d.get("result", [])]
    ord_ = [w for w in alla if w.get("word") != "[unk]"]
    text = " ".join(w["word"] for w in ord_)
    sakerhet = sum(w.get("conf", 0) for w in ord_) / len(ord_) if ord_ else 0.0
    return text, sakerhet, len(alla) - len(ord_)


def tolka_ljud(vosk, modell, hz, data, ord_json, fraser):
    """Hela kedjan som i spelet, for en inspelning: block om 0,1 s genom Vosk, sedan
    andra forsoket om inget kandes igen. Returnerar (text, sakerhet, okanda, gissning).
    Anvands av igenkanning_test.py."""
    rek = vosk.KaldiRecognizer(modell, hz, ord_json) if ord_json else vosk.KaldiRecognizer(modell, hz)
    rek.SetWords(True)
    delar, steg = [], hz // 10 * 2
    for i in range(0, len(data), steg):
        if rek.AcceptWaveform(data[i:i + steg]):
            delar.append(json.loads(rek.Result()))
    delar.append(json.loads(rek.FinalResult()))
    text, sakerhet, okanda = sammanstall(delar)
    gissning = None
    if not text and len(data) > hz * 2:
        gissning = andra_forsok(vosk, modell, hz, data, ord_json, fraser)
    return text, sakerhet, okanda, gissning


def andra_forsok(vosk, modell, hz, data, ord_json, fraser):
    """Beraknat: nar forsta tolkningen inte gav nagot lyssnar han igen pa samma ljud,
    med lite tystnad runt (Vosk missade en hel fras i en riktig inspelning annars) och
    flera alternativa tolkningar. Returnerar den kanda fras som hittas forst, eller None.
    Resultatet anvands bara som en fraga ("Did you mean ...?"), aldrig som ett kommando."""
    if not data or not hz:
        return None
    for paus in ANDRA_PAUS:
        tyst = b"\0\0" * int(hz * paus)
        rek = (vosk.KaldiRecognizer(modell, hz, ord_json) if ord_json
               else vosk.KaldiRecognizer(modell, hz))
        rek.SetMaxAlternatives(5)
        rek.AcceptWaveform(tyst + data + tyst)
        for alt in json.loads(rek.FinalResult()).get("alternatives", []):
            f = fras_i(alt.get("text", ""), fraser)
            if f:
                return f
    return None


def fri_tolkning(vosk, modell, hz, data):
    """Version ag: samma ljud utan fraslistan (Vosk hor alla ord den kanner till).
    Ar samre an fraserna med din rost, men fangar meningar som fraserna saknar, t.ex.
    \"I just want to change one setting at a time\". Returnerar texten eller None."""
    if not data or not hz:
        return None
    rek = vosk.KaldiRecognizer(modell, hz)
    rek.SetWords(True)
    rek.AcceptWaveform(data)
    text, sakerhet, _ = sammanstall([json.loads(rek.FinalResult())])
    return text if text and sakerhet >= FRI_MIN else None


def vk_kod(namn):
    namn = (namn or "").strip().upper()
    if not namn:
        return None
    if namn.startswith("F") and namn[1:].isdigit():
        return 0x6F + int(namn[1:])           # F1 = 0x70
    if len(namn) == 1 and namn.isalnum():
        return ord(namn)
    return {"SPACE": 0x20, "INSERT": 0x2D, "HOME": 0x24, "END": 0x23,
            "PAGEUP": 0x21, "PAGEDOWN": 0x22, "PAUSE": 0x13}.get(namn)


class PTT:
    def __init__(self, tangent, udp_knapp, lage, max_sek, vid_start, vid_stopp):
        self.udp_bit = BAS_UDP << (udp_knapp - 1) if udp_knapp else 0
        self.lage, self.max_sek = lage, max_sek
        self.vid_start, self.vid_stopp = vid_start, vid_stopp
        self._nere = {"tangent": False, "udp": False}
        self._aktiv = False
        self._start = 0.0
        self._las = threading.Lock()
        vk = vk_kod(tangent)
        if vk and sys.platform == "win32":
            threading.Thread(target=self._tangentbord, args=(vk,), daemon=True).start()

    def _tangentbord(self, vk):
        import ctypes
        las = ctypes.windll.user32.GetAsyncKeyState
        while True:
            try:
                self._satt("tangent", bool(las(vk) & 0x8000))
            except Exception as fel:
                print(f"  [ptt] fel i tangentlasningen: {fel}")
            time.sleep(0.03)

    def udp_knappar(self, status):
        if self.udp_bit:
            self._satt("udp", bool(status & self.udp_bit))

    def _satt(self, kalla, nere):
        with self._las:
            forut = self._nere[kalla]
            self._nere[kalla] = nere
            if self.lage == "tryck":
                if nere and not forut:
                    self._vaxla(not self._aktiv)
            else:
                self._vaxla(any(self._nere.values()))

    def _vaxla(self, aktiv):
        if aktiv == self._aktiv:
            return
        self._aktiv = aktiv
        if aktiv:
            self._start = time.time()
            self.vid_start()
        else:
            self.vid_stopp(time.time() - self._start)

    def slut_pa_tal(self):
        """Fran taligenkanningen i 'tryck'-lage: du har tystnat."""
        if self.lage == "tryck":
            with self._las:
                self._vaxla(False)

    def tick(self):
        with self._las:
            if self._aktiv and time.time() - self._start > self.max_sek:
                print("  [ptt] max tid, slutar lyssna")
                self._nere = {k: False for k in self._nere}
                self._vaxla(False)


def spara_inspelning(mapp, hz, data, text, max_antal, nu=None):
    """Sparar en inspelning som WAV (namn: tid + vad som hordes) och tar bort de aldsta sa
    att hogst max_antal finns kvar. Returnerar filens sokvag eller None."""
    if not mapp or not data or not hz:
        return None
    os.makedirs(mapp, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(nu or time.time()))
    namn = re.sub(r"[^a-z0-9]+", "_", (text or "inget").lower()).strip("_")[:40] or "inget"
    fil = os.path.join(mapp, f"{stamp}_{namn}.wav")
    n = 1
    while os.path.exists(fil):
        n += 1
        fil = os.path.join(mapp, f"{stamp}_{namn}_{n}.wav")
    with wave.open(fil, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(hz)
        w.writeframes(data)
    filer = sorted(f for f in os.listdir(mapp) if f.endswith(".wav"))
    for gammal in filer[:max(0, len(filer) - max_antal)]:
        try:
            os.remove(os.path.join(mapp, gammal))
        except OSError:
            pass
    return fil


class Lyssnare:
    START, STOPP, FORBERED = object(), object(), object()

    def __init__(self, modellmapp, fraser, mikrofon, grammatik, vid_resultat, vid_tal_slut,
                 inspelningar=None, max_inspelningar=100, gissningsbara=None, forstar=None):
        import sounddevice
        import vosk
        vosk.SetLogLevel(-1)
        self.sd, self.vosk = sounddevice, vosk
        self.modell = vosk.Model(modellmapp)
        self._fraser = set(fraser)
        self._ord = json.dumps(sorted(self._fraser) + ["[unk]"]) if grammatik else None
        self.forstar = forstar            # samtal.forstar: annars provas fri tolkning
        # fraser som far foreslas i andra forsoket ("Did you mean ...?"), aldrig kommandon
        self.gissningsbara = set(gissningsbara if gissningsbara is not None else fraser)
        self._varnad = 0.0
        self.mikrofon = mikrofon
        self.mikrofon_namn = None         # version aw: den som faktiskt anvands (loggen)
        self._missar = 0
        self._mick_varnad = False
        self.rek, self._rek_hz, self._rek_ord = None, None, None
        self.hz = None
        self.vid_resultat, self.vid_tal_slut = vid_resultat, vid_tal_slut
        self.inspelningar, self.max_inspelningar = inspelningar, max_inspelningar
        self._ljuddata = []
        self._delar, self._aktiv = [], False
        self._ko = queue.Queue()
        self._forrull = deque(maxlen=3)       # 0,3 s fore knapptrycket
        self._spelar_in = False
        self._sek = 0.0
        self.overflow = 0
        self.stream = None
        self.oppen = self._oppna()
        self._stopp_tid = None
        self._ko.put(self.FORBERED)       # version ak: byggs direkt, inte vid forsta trycket
        threading.Thread(target=self._arbetare, daemon=True).start()
        threading.Thread(target=self._vakt, daemon=True).start()

    # ---------- Mikrofonen ----------
    def _kandidater(self):
        """Satt att oppna mikrofonen, i tur och ordning. Windows-mikrofoner finns ofta
        via flera ljudlager (MME, DirectSound, WASAPI) och vagrar ibland 16 000 Hz."""
        sd, mick = self.sd, self._vald_mikrofon()
        try:
            enhet = sd.query_devices(mick, "input")
        except Exception:
            return [(mick, 16000)]
        ut = [(mick, 16000), (mick, int(enhet["default_samplerate"]))]
        namn = enhet["name"][:25].lower()
        try:
            for i, d in enumerate(sd.query_devices()):
                if (d["max_input_channels"] > 0 and d["name"][:25].lower() == namn
                        and d["hostapi"] != enhet["hostapi"]):
                    ut += [(i, 16000), (i, int(d["default_samplerate"]))]
        except Exception:
            pass
        sett, unika = set(), []
        for k in ut:
            if k not in sett:
                sett.add(k)
                unika.append(k)
        return unika

    def _vald_mikrofon(self):
        """Version aw: MIKROFON kan vara ett namn ("Realtek"). Da spelar det ingen roll vad
        Windows har som standard (loggen 2026-12-23: headsetet G533 valdes)."""
        if not isinstance(self.mikrofon, str) or not self.mikrofon.strip():
            return self.mikrofon if self.mikrofon != "" else None
        try:
            enheter = list(self.sd.query_devices())
        except Exception:
            enheter = []
        nr = hitta_mikrofon(enheter, self.mikrofon)
        if nr is None and not self._mick_varnad:
            self._mick_varnad = True
            print(f"  [ptt] VARNING: hittar ingen mikrofon med namnet '{self.mikrofon}'. "
                  "Anvander Windows standard.")
            finns = dict.fromkeys(d["name"] for d in enheter if d["max_input_channels"] > 0)
            print(f"        Finns: {', '.join(finns) or 'inga'}")
        return nr

    def _oppna(self, tyst=False):
        senaste = None
        for enhet, hz in self._kandidater():
            try:
                strom = self.sd.RawInputStream(samplerate=hz, blocksize=hz // 10, dtype="int16",
                                               channels=1, device=enhet, callback=self._ljud)
                strom.start()
            except Exception as fel:
                senaste = fel
                continue
            self.stream, self.hz = strom, hz
            try:
                namn = self.sd.query_devices(enhet, "input")["name"]
            except Exception:
                namn = str(enhet)
            self.mikrofon_namn = namn
            print(f"  [ptt] mikrofon: {namn}, {hz} Hz"
                  + (" (Windows standard)" if self.mikrofon in (None, "") else ""))
            return True
        if not tyst:
            print(f"  [ptt] Mikrofonen gick inte att oppna: {senaste}")
            print("        Forsoker igen var 10:e sekund. Kolla att inget annat program")
            print("        haller mikrofonen (t.ex. rostchatt i spelet eller Discord).")
        return False

    def _vakt(self):
        """Oppnar mikrofonen igen om den inte gick att oppna eller slutat fungera."""
        while True:
            time.sleep(10)
            try:
                if self.stream is not None and self.stream.active:
                    continue
                if self.stream is not None:
                    print("  [ptt] mikrofonen slutade fungera, oppnar igen ...")
                    try:
                        self.stream.close()
                    except Exception:
                        pass
                    self.stream = None
                self.oppen = self._oppna(tyst=True)
                if self.oppen:
                    self._ko.put(self.FORBERED)
                    print("  [ptt] Rostkommandon fungerar nu.")
            except Exception as fel:
                print(f"  [ptt] fel i mikrofonvakten: {fel}")

    def lagg_till_namn(self, namn):
        """Forarnamnen i passet (spelets Participants) blir ord taligenkanningen kan hora:
        \"where is Norris\", \"gap to Norris\". Galler fran nasta knapptryck."""
        if self._ord is None:
            return
        nya = {f"{f} {n.lower()}" for n in namn if n for f in ("where is", "gap to")}
        if nya <= self._fraser:
            return
        self._fraser |= nya
        self._ord = json.dumps(sorted(self._fraser) + ["[unk]"])
        # Version ak: byggs om direkt i bakgrunden, inte vid nasta knapptryck. Det tog
        # flera sekunder, sa forsta radio check i varje race var langsam.
        self._ko.put(self.FORBERED)

    def _ny_igenkannare(self):
        if self.rek is None or self._rek_hz != self.hz or self._rek_ord != self._ord:
            v = self.vosk
            t0 = time.perf_counter()
            ord_ = self._ord
            self.rek = (v.KaldiRecognizer(self.modell, self.hz, ord_) if ord_
                        else v.KaldiRecognizer(self.modell, self.hz))
            self.rek.SetWords(True)
            self._rek_hz, self._rek_ord = self.hz, ord_
            tid = time.perf_counter() - t0
            if tid >= 0.3:
                print(f"  [ptt] taligenkanningen forberedd ({tid:.1f} s)")

    def _ljud(self, data, frames, tid, status):
        if status and status.input_overflow:
            self.overflow += 1
        b = bytes(data)
        if self._spelar_in:
            self._ko.put(b)
        else:
            self._forrull.append(b)

    def starta(self):
        self._ko.put(self.START)
        for b in list(self._forrull):
            self._ko.put(b)
        self._forrull.clear()
        self._spelar_in = True

    EFTERRULL = 0.5     # sek inspelning efter att du slappt knappen (sista ordet)

    def stoppa(self, sek=0.0):
        self._sek = sek

        def klart():
            self._spelar_in = False
            self._stopp_tid = time.perf_counter()
            self._ko.put(self.STOPP)
        if self.EFTERRULL > 0:
            threading.Timer(self.EFTERRULL, klart).start()
        else:
            klart()

    def _arbetare(self):
        self._delar, self._aktiv = [], False
        while True:
            self.behandla(self._ko.get())

    def behandla(self, b):
        """Ett stycke fran kon: START, ljud eller STOPP."""
        try:
            if b is self.FORBERED:
                if self.hz is not None and not self._aktiv:
                    self._ny_igenkannare()    # mitt i ett anrop: byggs efter STOPP
            elif b is self.START:
                if self.hz is None:
                    return                    # mikrofonen ar inte oppen
                self._ny_igenkannare()
                self.rek.Reset()
                self._delar, self._aktiv = [], True
                self._ljuddata = []
            elif b is self.STOPP:
                if self._aktiv:
                    self._delar.append(json.loads(self.rek.FinalResult()))
                    self._klar(self._delar)
                self._aktiv = False
                if self.hz is not None and self._rek_ord != self._ord:
                    self._ny_igenkannare()    # namn kom medan du pratade
            elif self._aktiv:
                self._ljuddata.append(b)      # for andra forsoket och inspelningen
                if self.rek.AcceptWaveform(b):
                    r = json.loads(self.rek.Result())
                    self._delar.append(r)
                    if r.get("text"):
                        self.vid_tal_slut()
        except Exception as fel:              # taligenkanningen far aldrig do tyst
            print(f"  [fel i taligenkanningen] {fel}")
            self._delar, self._aktiv = [], False

    def _klar(self, delar):
        text, sakerhet, okanda = sammanstall(delar)   # okanda: ord som inte fanns bland fraserna
        ljud = b"".join(self._ljuddata)
        self._niva(ljud)
        gissning = None
        if not text and len(ljud) > self.hz * 2:      # minst 1 s ljud men inget kant ord
            try:
                gissning = andra_forsok(self.vosk, self.modell, self.hz, ljud, self._ord,
                                        self.gissningsbara)
            except Exception as fel:
                print(f"  [fel i andra forsoket] {fel}")
            if gissning:
                print(f"  [ptt] andra forsoket: '{gissning}' (fragar om du menade det)")
        fri = None
        if (self.forstar and self._sek >= FRI_MIN_SEK and len(ljud) > self.hz // 2
                and not self.forstar(text)):
            try:
                fri = fri_tolkning(self.vosk, self.modell, self.hz, ljud)
            except Exception as fel:
                print(f"  [fel i fri tolkning] {fel}")
            if fri:
                print(f"  [ptt] fri tolkning: '{fri}'")
        if self.inspelningar:
            try:
                spara_inspelning(self.inspelningar, self.hz, ljud,
                                 text or (f"gissat {gissning}" if gissning else ""),
                                 self.max_inspelningar)
            except OSError as fel:
                print(f"  [inspelning] kunde inte sparas: {fel}")
        if self._stopp_tid is not None:
            print(f"  [ptt] tolkat pa {time.perf_counter() - self._stopp_tid:.1f} s")
            self._stopp_tid = None
        niva = topp(ljud)
        tyst = not text and not fri and not gissning and niva < TYST_TOPP
        self._miss_koll(bool(text or fri or gissning), niva, tyst)
        try:
            if tyst:
                self.vid_resultat(text, sakerhet, self._sek, okanda, gissning, fri, True)
            else:
                self.vid_resultat(text, sakerhet, self._sek, okanda, gissning, fri)
        except Exception as fel:
            print(f"  [fel i samtal] {fel}")

    def _miss_koll(self, hort, niva, tyst):
        """Version aw: nivan i loggen nar inget horts, och ett tips om fel mikrofon."""
        if hort:
            self._missar = 0
            return
        if self._sek <= 1.0:
            return                            # for kort for att saga nagot (t.ex. en flashback)
        self._missar += 1
        print("  [ptt] helt tyst, ar micken pa?" if tyst else
              f"  [ptt] inget ord hort, niva {100 * niva / 32768:.0f} %")
        if self._missar == MISSAR_TIPS:
            print(f"  [ptt] {self._missar} forsok i rad utan ett ord. Ar '{self.mikrofon_namn}' "
                  "ratt mikrofon?")
            print('        Annars: skriv t.ex. MIKROFON = "Realtek" i installningar.py')

    def _niva(self, ljud):
        """Uppmatt: toppar nara 32767 betyder att mikrofonen ar nara overstyrning."""
        t = topp(ljud)
        if t >= TOPP_VARNING and time.time() - self._varnad > VARNING_PAUS:
            self._varnad = time.time()
            print(f"  [ptt] mikrofonen ar nara overstyrning (topp {100 * t / 32768:.0f} %). "
                  "Sank mikrofonnivan i Windows, t.ex. till 70 %.")
