# Provar taligenkanningen mot dina sparade radioanrop (mappen inspelningar).
#
#   python igenkanning_test.py              alla inspelningar, alla modeller som finns
#   python igenkanning_test.py --fri        visar ocksa vad Vosk hor utan fraslistan
#
# Facit (valfritt): skriv vad du sa i inspelningar\facit.txt, en rad per inspelning:
#   184123 = check damage
#   184130 = check damage
# Till vanster: en del av filnamnet (t.ex. klockslaget). Da raknas traffarna per modell.
#
# Storre modell: ladda ner vosk-model-en-us-0.22-lgraph fran alphacephei.com/vosk/models,
# packa upp mappen bredvid programmet och kor det har skriptet igen.

import argparse
import glob
import json
import os
import wave

from ptt import MODELLER, TOPP_VARNING, tolka_ljud, topp
from samtal import FRASER, GISSNINGSBARA, normal

MAPP = os.path.dirname(os.path.abspath(__file__))
STORRE = ["vosk-model-en-us-0.22-lgraph", "vosk-model-en-us-0.22"]


def las_facit(mapp):
    facit = {}
    fil = os.path.join(mapp, "facit.txt")
    if os.path.exists(fil):
        for rad in open(fil, encoding="utf-8"):
            if "=" in rad:
                nyckel, text = rad.split("=", 1)
                if nyckel.strip():
                    facit[nyckel.strip()] = normal(text.strip())
    return facit


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--mapp", default=os.path.join(MAPP, "inspelningar"))
    a.add_argument("--fri", action="store_true", help="visa aven tolkningen utan fraslistan")
    arg = a.parse_args()
    import vosk
    vosk.SetLogLevel(-1)
    filer = sorted(glob.glob(os.path.join(arg.mapp, "*.wav")))
    if not filer:
        print(f"Inga inspelningar i {arg.mapp}")
        return
    # Version an: jamfor aven storre modeller som ligger bredvid programmet, aven om
    # programmet sjalvt inte anvander dem an
    kandidater = list(dict.fromkeys(MODELLER + STORRE))
    modeller = [m for m in kandidater if os.path.isdir(os.path.join(MAPP, m))]
    if not modeller:
        print("Ingen Vosk-modell hittades bredvid programmet.")
        return
    facit = las_facit(arg.mapp)
    grammatik = json.dumps(sorted(set(FRASER)) + ["[unk]"])
    ratt = {m: 0 for m in modeller}
    med_facit = 0
    laddade = {}
    for m in modeller:
        print(f"Laddar {m} ...")
        laddade[m] = vosk.Model(os.path.join(MAPP, m))
    print()
    for fil in filer:
        namn = os.path.basename(fil)
        with wave.open(fil) as w:
            hz, data = w.getframerate(), w.readframes(w.getnframes())
        t = topp(data)
        niva = f"topp {100 * t / 32768:.0f} %" + (" (nara overstyrning)" if t >= TOPP_VARNING else "")
        sa = next((v for k, v in facit.items() if k in namn), None)
        print(f"{namn}  ({len(data) / 2 / hz:.1f} s, {niva})")
        if sa:
            med_facit += 1
            print(f"    du sa:  {sa}")
        for m in modeller:
            text, sak, okanda, giss = tolka_ljud(vosk, laddade[m], hz, data, grammatik,
                                                 GISSNINGSBARA)
            hort = text or (f"(inget) -> did you mean '{giss}'?" if giss else "(inget)")
            tr = ""
            if sa:
                ok = normal(text) == sa or (not text and giss == sa)
                ratt[m] += ok
                tr = "  RATT" if ok else "  FEL"
            print(f"    {m[11:]:24s} {hort}  [{sak:.2f}{', okanda ' + str(okanda) if okanda else ''}]{tr}")
            if arg.fri:
                fri = tolka_ljud(vosk, laddade[m], hz, data, None, set())[0]
                print(f"    {'  utan fraslista':22s} {fri or '(inget)'}")
        print()
    if med_facit:
        print("Traffar mot facit.txt:")
        for m in modeller:
            print(f"    {m}: {ratt[m]} av {med_facit}")


if __name__ == "__main__":
    main()
