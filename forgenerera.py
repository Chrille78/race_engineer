# Forgenerera - skapar ljudfiler for alla fasta repliker i forvag (valfritt).
# Kor innan racet: python forgenerera.py
# Da behover ingenjoren nastan aldrig rakna fram rosten under korningen.
# Filer som redan finns hoppas over, sa det gar fort andra gangen.

import os
import time

import installningar as I
from race_engineer import skapa_radio
from replikbank import Replikbank

MAPP = os.path.dirname(os.path.abspath(__file__))

bank = Replikbank(os.path.join(MAPP, I.REPLIKBANK))
radio = skapa_radio(os.cpu_count() or 4)   # version ap: samma installningar som ingenjoren
radio.uttal = bank.uttal
texter = [t for v in bank.repliker.values() for t in v]
texter += [t for v in bank.mallar.values() for t in v if "{" not in t]
texter = sorted(set(texter))
t0 = time.time()
for n, text in enumerate(texter, 1):
    radio.ljudfil(text[:1].upper() + text[1:])
    if n % 100 == 0 or n == len(texter):
        print(f"{n}/{len(texter)} klara ({time.time() - t0:.0f} s)")
print("Klart.")
