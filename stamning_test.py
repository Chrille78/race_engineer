# Stamningstest (version al) - vanlig och glad rost, plus vinst och
# pall med jubel fran garaget. Kor: python stamning_test.py
# Varden andras i installningar.py (STAMNING, STAMNINGAR, JUBEL, JUBEL_DB).
# Filerna sparas i mappen stamningsprov, sa att du kan lyssna igen.

import os
import sys

try:
    import winsound
except ImportError:        # inte Windows: filerna skapas men spelas inte
    winsound = None

import installningar as I
import radio_effekt
from radio import Radio, STAMNINGAR

MAPP = os.path.dirname(os.path.abspath(__file__))
UT = os.path.join(MAPP, "stamningsprov")

PROV = [
    ("lugn", 0.0, "Gap to Russell is about two seconds. Keep it steady."),
    ("glad", 0.0, "Gap to Russell is about two seconds. Keep it steady."),
    ("glad", 0.0, "That's a PB! You've found two tenths."),
    ("glad", 0.5, "That's a podium, P3! Brilliant drive, mate."),
    ("glad", 1.0, "YES! Get in there! You've won it! P1! What a drive, mate!"),
]


def main():
    radio_effekt.NIVA_DB = getattr(I, "NIVA_DB", radio_effekt.NIVA_DB)
    radio_effekt.JUBEL_DB = getattr(I, "JUBEL_DB", radio_effekt.JUBEL_DB)
    radio = Radio(MAPP, I.ROST, I.TEMPO, I.RADIO, I.VOLYM, I.TTS_TRADAR, I.LJUDCACHE,
                  starta=False, paus=getattr(I, "PAUS_MENING", 0.0),
                  talare=getattr(I, "TALARE", None))
    radio.stamningar = dict(getattr(I, "STAMNINGAR", None) or STAMNINGAR)
    if not radio.jubelljud:
        print("Inga jubelljud hittades i mappen ljud (jubel1.wav ...). Proven blir utan jubel.")
    os.makedirs(UT, exist_ok=True)
    for nr, (stamning, jubel, text) in enumerate(PROV, 1):
        fil = os.path.join(UT, f"{nr:02d}_{stamning}{'_jubel' if jubel else ''}.wav")
        jub = radio._valj_jubel(jubel)
        radio._syntes(text, fil, **radio._tillval(stamning, jub, False))
        print(f"{nr:2d}. {stamning:6s}{' + jubel' if jub else '':9s} {text}")
        if winsound and "--tyst" not in sys.argv:
            winsound.PlaySound(fil, winsound.SND_FILENAME)
    print(f"\nKlart. Filerna finns i {os.path.relpath(UT, MAPP)}. Ta bort mappen nar du lyssnat klart.")


if __name__ == "__main__":
    main()
