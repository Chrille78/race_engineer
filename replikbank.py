# Replikbank - laser replikbank.xlsx.
#   Repliker:    fasta repliker per situation (som tidigare)
#   Situationer: prioritet per situation (1-4, eller gamla Hog/Mellan/Lag)
#   Mallar:      repliker med varden, t.ex. "Gap to {namn} is {gap}."
#   Uttal:       namn som rosten uttalar fel -> stavning som later ratt

import json
import os
import random
import re
import warnings
from collections import OrderedDict, deque

from openpyxl import load_workbook

VERSION = "2026-12-17 av"   # visas vid start, sa att man ser om filen ar bytt

GAMLA_PRIO = {"hög": 1, "hog": 1, "mellan": 3, "låg": 4, "lag": 4}
SLUT_MINNE = 6        # version ak: avslut ("Keep that rhythm.") som undviks i de narmaste valen
KOD_MINNE = 300       # version ak: sa manga senaste texter minns med sin kod (rostens stamning)
FYLLORD_SLUT = re.compile(r"\b(the|that|this|a|your|now|it|up)\b")


def slut(text):
    """Sista meningen, utan smaord: 'Keep that rhythm.' och 'Keep the rhythm.' ar samma."""
    meningar = [m for m in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if m]
    if not meningar:
        return ""
    t = FYLLORD_SLUT.sub(" ", re.sub(r"[^a-z' ]", " ", meningar[-1].lower()))
    return " ".join(t.split())

# Anvands bara om koden saknas i fliken Mallar. Lagg garna in egna varianter i Excel.
STANDARD_MALLAR = {
    "svar_bana": ["Track temperature {bantemp} degrees, air {lufttemp}.",
                  "Track is at {bantemp} degrees, air temperature {lufttemp}."],
    # Fragor fran ingenjoren
    "fraga_bil": ["How does the car feel?", "How's the car feeling?", "Talk to me, how's the car?"],
    "fraga_regn": ["It's raining properly now. Do you want to box for inters?",
                   "Heavy rain. Inters, yes or no?"],
    "fraga_dack": ["Tyres are at {slitage} percent. How do they feel?",
                   "{slitage} percent on the tyres. How are they holding up?"],
    "fraga_box": ["Do you want to box this lap?", "Want to come in this lap?"],
    "fraga_vinge": ["Do you want to box for a new front wing?", "Shall we change the front wing?"],
    # Svar pa dina svar
    "svar_noterat_bra": ["Copy, good to hear.", "Good. Keep it going."],
    "svar_noterat_dalig": ["Copy, we'll look at it.", "Understood, noted."],
    "svar_skada_bra": ["Copy. We'll keep an eye on it.", "Good. We'll monitor it from here."],
    "svar_skada_dalig": ["Copy, noted. Nurse it for now.", "Understood. Bring it home as best you can."],
    "svar_dack_bra": ["Good, we'll push on.", "Copy, keep going then."],
    "svar_stanna_ute": ["Copy, stay out.", "Understood, staying out."],
    "svar_box_inters": ["Copy, box this lap for inters.", "Understood, inters it is. Box this lap."],
    # Tillagda 2026-10-24 (finns aven i Excel-filen)
    "svar_bana_utan_luft": ["Track temperature is {bantemp} degrees."],
    "svar_dack_utan_alder": ["{slitage} percent wear on the {dack}s."],
    "fraga_regn_latt": ["Light rain now. How's the grip on the slicks?"],
    "fraga_storm": ["It's a storm out there. Do you want to box for full wets?"],
    "fraga_torkar": ["Skies are clear and no rain forecast. Do you want to box for slicks?"],
    "svar_stanna_ute_latt": ["Copy, stay out on slicks. Tell me if it gets worse."],
    "svar_box_wets": ["Copy, box this lap for full wets."],
    "svar_box_slicks": ["Copy, box this lap for slicks."],
    "svar_box_fraga_lattregn": ["Only light rain. It's down to your grip. If the slicks are "
                                "sliding, I'd box for inters."],
    "svar_box_fraga_torkar": ["Sky is dry and no rain forecast, but I can't see how wet the "
                              "track is. If the inters are overheating, it's time for slicks."],
    "svar_box_fraga_vinge": ["Yes, I'd box for a new front wing. It's at {procent} percent."],
    "svar_box_fraga_ej_fixbar": ["{del} damage is at {procent} percent, but a stop only gets "
                                 "you a new front wing. I'd stay out."],
    "depa_ut": ["Good stop. You're out in P{pos}."],
    "depa_ut_bak": ["{namn} is right behind, {gap}. Watch him into turn one."],
    "utgang": ["Okay, we're retiring the car. Tough one today."],
    "svar_radio_check_pepp": ["Loud and clear, mate. Car's good, you're good. Let's go racing."],
    "svar_dack_nya": ["Fresh {dack}s, {slitage} percent wear."],
    "svar_box_fraga_sc": ["Safety car's out, it's a cheaper stop now. Tyres at {slitage} "
                          "percent. I'd box."],
}


def _prio(v):
    try:
        return max(1, min(4, int(v)))
    except (TypeError, ValueError):
        return GAMLA_PRIO.get(str(v).strip().lower(), 3)


class Replikbank:
    def __init__(self, fil):
        # Excel sparar tillagg (t.ex. listrutor) som openpyxl inte laser. Ofarligt, och
        # varningen kommer forst nar flikarna lases, sa hela inlasningen ligger har inne.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self._las(fil)

    def _las(self, fil):
        wb = load_workbook(fil, read_only=True, data_only=True)
        self.repliker, self.prio, self.mallar = {}, {}, {}
        for rad in wb["Repliker"].iter_rows(min_row=2, values_only=True):
            sit, text = (tuple(rad) + (None, None))[:2]
            if sit and text:
                self.repliker.setdefault(str(sit).strip(), []).append(str(text).strip())
        for rad in wb["Situationer"].iter_rows(min_row=5, values_only=True):
            if rad and rad[0] and rad[2]:
                self.prio[str(rad[0]).strip()] = _prio(rad[2])
        if "Mallar" in wb.sheetnames:
            for rad in wb["Mallar"].iter_rows(min_row=5, values_only=True):
                kod, text = (tuple(rad) + (None, None))[:2]
                if kod and text:
                    self.mallar.setdefault(str(kod).strip(), []).append(str(text).strip())
        else:
            print("  [varning] fliken Mallar saknas i replikbanken")
        self.uttal = {}            # namn -> stavning som later ratt (fliken Uttal)
        if "Uttal" in wb.sheetnames:
            for rad in wb["Uttal"].iter_rows(min_row=5, values_only=True):
                namn, stavning = (tuple(rad) + (None, None))[:2]
                if namn and stavning:
                    self.uttal[str(namn).strip()] = str(stavning).strip()
        for kod, texter in STANDARD_MALLAR.items():
            self.mallar.setdefault(kod, texter)
        self._nyligen = {}
        self._slut_nyligen = deque(maxlen=SLUT_MINNE)
        self._slut_sit = {}                    # version av: nyckel -> avslut i den situationen
        self._koder = OrderedDict()            # text -> kod for de senaste texterna

    def antal(self):
        return (sum(len(v) for v in self.repliker.values()),
                sum(len(v) for v in self.mallar.values()))

    def _valj(self, nyckel, alla):
        """Slumpad replik som inte sagts nyligen. Version aj: bara ungefar halften av
        varianterna minns. Mindes alla utom en blev ordningen tvingad (loggen 2026-11-12:
        atta uppmuntringar i exakt samma ordning, varv efter varv)."""
        gamla = self._nyligen.setdefault(nyckel, [])
        unika = list(dict.fromkeys(alla))
        kandidater = [r for r in unika if r not in gamla] or unika
        # Version ak: inte samma avslut som nyss, aven fran en annan situation (loggen
        # 11:44:10 "... Keep that rhythm." och 11:44:14 "3 laps. Keep the rhythm.")
        slut_nyligen = getattr(self, "_slut_nyligen", None)
        if slut_nyligen is not None:
            nya = ([r for r in kandidater if slut(r) not in slut_nyligen]
                   or [r for r in unika if slut(r) not in slut_nyligen])
            kandidater = nya or kandidater
        # Version av: inom samma situation gar avsluten runt innan nagot kommer igen
        # (loggen 2026-12-17: "Don't let him back." tre ganger i position_gained, 260
        # repliker med bara atta olika avslut). Regeln ovan (inte samma avslut som nyss)
        # gar forst.
        cache = self.__dict__.setdefault("_avslut_antal", {})
        if nyckel not in cache:
            cache[nyckel] = len({slut(r) for r in unika
                                 if len(re.split(r"(?<=[.!?])\s+", r.strip())) > 1})
        sit_slut = None
        if cache[nyckel] >= 2:
            sit_slut = self.__dict__.setdefault("_slut_sit", {}).setdefault(
                nyckel, deque(maxlen=cache[nyckel] - 1))
            kandidater = [r for r in kandidater if slut(r) not in sit_slut] or kandidater
        r = random.choice(kandidater)
        gamla.append(r)
        del gamla[:-max(1, min(20, len(unika) // 2))]
        if len(re.split(r"(?<=[.!?])\s+", r.strip())) > 1:
            if slut_nyligen is not None:
                slut_nyligen.append(slut(r))
            if sit_slut is not None:
                sit_slut.append(slut(r))
        return r

    # ---------- Version am: senast anvanda repliker minns mellan passen ----------
    def ladda_nyligen(self, fil):
        """Lasar vilka repliker som anvants senast (forra korningen), sa att samma rad
        inte kommer direkt igen nasta pass (loggarna 15:27 och 15:58: samma radio check)."""
        self._nyligen_fil = fil
        try:
            with open(fil, encoding="utf-8") as f:
                data = json.load(f)
            self._nyligen = {k: list(v) for k, v in data.items() if isinstance(v, list)}
        except (OSError, ValueError):
            pass

    def spara_nyligen(self):
        fil = getattr(self, "_nyligen_fil", None)
        if not fil:
            return
        try:
            tmp = fil + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._nyligen, f)
            os.replace(tmp, fil)
        except OSError:
            pass

    def _minns_kod(self, text, kod):
        """Version ak: vilken situation/mall en text kom fran (rostens stamning, jubel)."""
        koder = getattr(self, "_koder", None)
        if koder is None or not text:
            return
        koder[text] = kod
        koder.move_to_end(text)
        while len(koder) > KOD_MINNE:
            koder.popitem(last=False)

    def koder_i(self, text):
        """Koderna for de kanda texter som finns i text, i ordning: [(position, kod)]."""
        ut = []
        for t, kod in list(getattr(self, "_koder", {}).items()):
            i = text.find(t)
            if i >= 0:
                ut.append((i, kod))
        return sorted(ut)

    def replik(self, sit, utan=None):
        """En replik for situationen. utan = regex: repliker som matchar valjs inte
        (finns inga andra anvands alla)."""
        alla = self.repliker.get(sit)
        if alla and utan:
            alla = [r for r in alla if not re.search(utan, r, re.I)] or alla
        text = self._valj(sit + ("|" + utan if utan else ""), alla) if alla else None
        self._minns_kod(text, sit)
        return text

    def mall(self, kod, **v):
        alla = self.mallar.get(kod)
        if not alla:
            print(f"  [varning] mallen '{kod}' saknas i replikbanken")
            return None
        text = self._valj("mall:" + kod, alla)
        try:
            text = text.format(**v)
        except (KeyError, IndexError, ValueError):
            print(f"  [varning] fel variabel i mallen '{kod}': {text}")
            return None
        text = re.sub(r"\b1 laps\b", "1 lap", text)
        text = text[:1].upper() + text[1:]
        self._minns_kod(text, kod)
        self._minns_kod(text.rstrip(".!?"), kod)   # som del av en langre mening
        return text
