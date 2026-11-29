# Uttalskontroll (version ap) - hittar repliker som rosten sager konstigt.
#
#   python uttal_kontroll.py              alla fasta repliker (tar en stund, ca 20-40 min)
#   python uttal_kontroll.py --max 200    bara de 200 forsta (for att prova)
#
# Piper laser upp varje fast replik med samma rost och radioljud som ingenjoren. Vosk
# lyssnar (utan fraslistan) och jamfor orden med texten. Repliker dar Vosk hor nagot
# helt annat hamnar overst i loggar\uttal_kontroll.txt. Skicka filen till Claude.
# Namn (Antonelli, Piastri ...) kanner Vosk ofta inte igen: de raknas inte som fel.

import argparse
import difflib
import json
import os
import re
import time
import wave

MAPP = os.path.dirname(os.path.abspath(__file__))
GRANS = 0.6        # likhet under detta skrivs i listan
ORD = re.compile(r"[a-z']+")


def ord_i(text, bort=()):
    return [o for o in ORD.findall((text or "").lower().replace("-", " ")) if o not in bort]


def likhet(text, hort, bort=()):
    """0-1: hur lika orden ar (namn och ord Vosk inte kan raknas inte)."""
    a, b = ord_i(text, bort), ord_i(hort, bort)
    if not a:
        return 1.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def lyssna(vosk, modell, fil):
    with wave.open(fil, "rb") as w:
        hz, data = w.getframerate(), w.readframes(w.getnframes())
    rek = vosk.KaldiRecognizer(modell, hz)
    for i in range(0, len(data), hz // 5 * 2):
        rek.AcceptWaveform(data[i:i + hz // 5 * 2])
    return json.loads(rek.FinalResult()).get("text", "")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--max", type=int, default=0)
    arg = a.parse_args()
    import installningar as I
    import vosk
    from ptt import valj_modell
    from race_engineer import skapa_radio
    from replikbank import Replikbank

    vosk.SetLogLevel(-1)
    bank = Replikbank(os.path.join(MAPP, I.REPLIKBANK))
    radio = skapa_radio()
    radio.uttal = bank.uttal
    modell = vosk.Model(valj_modell(MAPP, I.VOSK_MODELL))
    bort = {n.lower() for n in bank.uttal} | {"antonelli", "piastri", "verstappen", "hadjar",
                                              "colapinto", "bortoleto", "lindblad", "ocon",
                                              "gasly", "albon", "bottas", "chris"}
    texter = sorted({t for v in bank.repliker.values() for t in v}
                    | {t for v in bank.mallar.values() for t in v if "{" not in t})
    if arg.max:
        texter = texter[:arg.max]
    fynd, t0 = [], time.time()
    for n, text in enumerate(texter, 1):
        fil, _ = radio.ljudfil(text[:1].upper() + text[1:])
        hort = lyssna(vosk, modell, fil)
        p = likhet(text, hort, bort)
        if p < GRANS:
            fynd.append((p, text, hort))
        if n % 100 == 0 or n == len(texter):
            print(f"{n}/{len(texter)} klara, {len(fynd)} misstankta ({time.time() - t0:.0f} s)")
    fynd.sort()
    ut = os.path.join(MAPP, getattr(I, "LOGGAR", "loggar") or ".", "uttal_kontroll.txt")
    os.makedirs(os.path.dirname(ut), exist_ok=True)
    with open(ut, "w", encoding="utf-8") as f:
        f.write(f"# Uttalskontroll {time.strftime('%Y-%m-%d %H:%M')}: {len(fynd)} av "
                f"{len(texter)} repliker lat inte som texten (lagst forst)\n")
        for p, text, hort in fynd:
            f.write(f"{p:.2f} | {text} | hordes: {hort}\n")
    print(f"Klart. Listan finns i {os.path.relpath(ut, MAPP)}")


if __name__ == "__main__":
    main()
