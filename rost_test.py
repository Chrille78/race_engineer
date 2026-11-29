# Rosttest - spelar upp nagra repliker med Piper-rosten.
# Andra TEMPO om rosten ar for langsam eller for snabb.
# Radioljudet stalls in i radio_effekt.py.

import os
import winsound
from piper import PiperVoice, SynthesisConfig
from radio_effekt import skapa_wav

ROST = "en_GB-northern_english_male-medium.onnx"
TEMPO = 0.9   # 1.0 = normal takt, lagre = snabbare (t.ex. 0.8)
VOLYM = 2.0   # anvands bara nar RADIO = False
RADIO = True  # True = teamradio-ljud, False = ren rost

REPLIKER = [
    "Radio check. You're doing fine, we're just bored.",
    "Heads up, safety car has been deployed. Watch your delta.",
    "Nice move! Now defend.",
    "We're seeing some damage on the car. Tell us how the car feels.",
    "Rain is on the way. Keep an eye on the grip levels.",
]

mapp = os.path.dirname(os.path.abspath(__file__))
rost = PiperVoice.load(os.path.join(mapp, ROST))
syn = SynthesisConfig(length_scale=TEMPO, volume=1.0 if RADIO else VOLYM)
fil = os.path.join(mapp, "test.wav")

for text in REPLIKER:
    print(text)
    skapa_wav(rost, text, syn, fil, RADIO)
    winsound.PlaySound(fil, winsound.SND_FILENAME)

print("Klart.")
