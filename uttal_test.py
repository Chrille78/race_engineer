# Uttalstest - laser upp forarnamnen med samma rost, tempo och radioljud som ingenjoren.
#
#   python uttal_test.py                       alla namn, ett i taget (Enter = nasta)
#   python uttal_test.py Verstappen            bara ett namn
#   python uttal_test.py Verstappen Fer-stappen   prova en ny stavning (andrar inget i Excel)
#
# Later ett namn fel: skriv namnet (som i spelet) i kolumn A och en stavning som later
# ratt i kolumn B i fliken Uttal i replikbank.xlsx. Prova stavningen har forst.

import os
import re
import sys

import installningar as I
from replikbank import Replikbank

# Forarna 2026 som spelet visar dem (efternamn). Namn i fliken Uttal laggs till automatiskt.
FORARE = ["Verstappen", "Hadjar", "Leclerc", "Hamilton", "Norris", "Piastri", "Russell",
          "Antonelli", "Alonso", "Stroll", "Gasly", "Colapinto", "Albon", "Sainz", "Ocon",
          "Bearman", "Hülkenberg", "Bortoleto", "Lawson", "Lindblad", "Pérez", "Bottas"]
MENING = "Gap to {namn} is 1.2 seconds. Contact with {namn} there."

MAPP = os.path.dirname(os.path.abspath(__file__))


def till_rosten(text, uttal):
    """Samma byte som radio.py gor: bara hela ord, bara i rosten."""
    for namn, stavning in uttal.items():
        text = re.sub(rf"\b{re.escape(namn)}\b", stavning, text)
    return text


def main():
    try:
        import winsound
    except ImportError:
        print("Uttalstestet spelar upp ljud och fungerar bara i Windows.")
        return
    from piper import PiperVoice, SynthesisConfig
    from radio_effekt import skapa_wav

    uttal = Replikbank(os.path.join(MAPP, I.REPLIKBANK)).uttal
    arg = sys.argv[1:]
    if len(arg) >= 2:
        uttal = dict(uttal, **{arg[0]: " ".join(arg[1:])})   # provstavning, bara nu
    namn = arg[:1] or FORARE + [n for n in uttal if n not in FORARE]

    rost = PiperVoice.load(os.path.join(MAPP, I.ROST))
    # Version al: samma talare som ingenjoren (forut alltid talare 0 i en rost med flera)
    syn = SynthesisConfig(length_scale=I.TEMPO, volume=1.0 if I.RADIO else I.VOLYM,
                          speaker_id=getattr(I, "TALARE", None))
    fil = os.path.join(MAPP, "uttal_test.wav")
    for i, n in enumerate(namn):
        stavning = uttal.get(n)
        print(f"{n:12} -> {stavning}" if stavning else f"{n:12}   (som det stavas)")
        skapa_wav(rost, till_rosten(MENING.format(namn=n), uttal), syn, fil, I.RADIO)
        winsound.PlaySound(fil, winsound.SND_FILENAME)
        if len(namn) > 1 and i < len(namn) - 1:
            if input("  Enter = nasta, q = sluta: ").strip().lower() == "q":
                break
    print("Klart.")


if __name__ == "__main__":
    main()
