# Radioeffekt - gor rosten till teamradio: smalare ljud, mer diskant,
# jamnare volym, lite brus och ett "klick" i borjan och slutet.
#
# Kedja: bandpass + diskant -> kompressor -> latt mattnad -> brus/klick -> niva.
# Andring 2026-10-24: den tidigare tanh-"kompressionen" (KOMPRESSION = 8) klippte
# rosten (38 % distorsion pa en ren ton). Den ar ersatt av en riktig kompressor
# plus en latt mattnad. Filter, diskant, brus och klick ar oforandrade.

import wave
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

VERSION = "2026-11-27 ap"   # visas vid start, sa att man ser om filen ar bytt

# ---------------- Installningar ----------------
# Version aj: lite mindre radioeffekt (var: diskant 4, kompression 6, mattnad 2,
# brus 0.005, band ca 350-3800 Hz)
DISKANT = 3.0       # extra diskant i dB (0 = ingen, 6 = tydlig, 10 = mycket)
KOMPRESSION = 5.0   # kompressorns ratio (1 = av, 4 = mattlig, 6 = tydlig radio, 10 = mycket)
MATTNAD = 1.5       # radions "grus"/overstyrning (0 = ren, 2 = latt, 4 = tydlig, 8 = som forut)
BRUS = 0.004        # bakgrundsbrus (0 = inget, 0.05 = mycket)
LAG_HZ = 200        # bas under ca 1,4 x detta tas bort (var 250, alltsa ca 350 Hz)
HOG_HZ = 5800       # diskant over ca 0,75 x detta tas bort (var 5000, alltsa ca 3800 Hz)
SPRAK = True        # klick/brus i borjan och slutet av varje anrop
STYRKA = 1.0        # slutvolym 0.0-1.0 (1.0 = max, med 1 dB marginal mot sprak)
NIVA_DB = 0.0       # hogre talniva i dB (0 = som forut). Topparna begransas, sa det sprakar
                    # inte. Stalls in i installningar.py (NIVA_DB), som gar fore detta varde.
# -----------------------------------------------

# Version ak: jubel fran garaget vid vinst/pall (mixas in fore radioeffekten)
JUBEL_DB = -12.0    # jubelns niva mot rosten (dB) vid vinst (uppmatt ca -10 dB efter radion).
                    # Pallen ar ca 6 dB svagare. Stalls in i installningar.py (JUBEL_DB).
JUBEL_EFTER = 1.2   # sek jubel efter att rosten slutat
JUBEL_UT = 0.9      # sek utfasning i slutet

# Andras nar effektens berakning andras, sa att gamla ljudfiler i cachen inte anvands.
EFFEKT_VERSION = 3
_TROSKEL_DB = -20.0     # kompressorns troskel, relativt talets toppniva
_TAK = 0.89             # -1 dBFS: marginal mot overstyrning nar Windows omsamplar ljudet


def _filter(x, sr):
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / sr)
    f[0] = 1.0
    g = 1 / (1 + (LAG_HZ / f) ** 4)              # tar bort bas under ca 280 Hz
    g *= 1 / (1 + (f / HOG_HZ) ** 4)             # tar bort diskant over ca 4400 Hz
    lyft = 10 ** (DISKANT / 20) - 1
    g *= 1 + lyft * np.exp(-((f - 2500) / 900) ** 2)  # lyfter omradet runt 2500 Hz
    return np.fft.irfft(np.fft.rfft(x) * g, n)


def _brus(prover, sr, niva):
    return _filter(np.random.randn(prover) * niva, sr)


def _kompressor(x, sr, ratio, troskel_db=_TROSKEL_DB, attack_ms=1.0, release_ms=50.0):
    """Toppkannande kompressor. Raknar i block om 1 ms, sa loopen blir kort
    (ca 1 000 varv per sekund tal) och inga extra bibliotek behovs."""
    if ratio <= 1:
        return x
    blk = max(1, int(sr / 1000))
    n = -(-len(x) // blk)
    p = np.zeros(n * blk)
    p[:len(x)] = x
    niva = 20 * np.log10(np.max(np.abs(p.reshape(n, blk)), axis=1) + 1e-9)
    mal = -np.maximum(niva - troskel_db, 0.0) * (1 - 1 / ratio)
    a, r = np.exp(-1.0 / attack_ms), np.exp(-1.0 / release_ms)
    g, s = np.empty(n), 0.0
    for i, m in enumerate(mal):
        k = a if m < s else r
        s = k * s + (1 - k) * m
        g[i] = s
    forstarkning = np.interp(np.arange(len(x)), np.arange(n) * blk + blk / 2, g)
    return x * 10 ** (forstarkning / 20)


def _begransa(x, sr, niva_db, fonster_ms=2.0):
    """Hojer talet niva_db och tar ner topparna igen med en begransare som ser framat
    (version ai). Forstarkningen ar som lagst runt varje topp och mjukas ut over
    fonster_ms, sa ingen topp gar over 1.0 och inget klipps. Uppmatt med riktigt tal:
    NIVA_DB = 3 ger ca 2 dB starkare tal, 4 ger ca 2,7 dB."""
    if niva_db <= 0:
        return x
    x = x * 10 ** (niva_db / 20)
    w = max(1, int(sr * fonster_ms / 1000))
    mal = np.minimum(1.0, 1.0 / np.maximum(np.abs(x), 1e-9))
    g = sliding_window_view(np.pad(mal, (w, w), mode="edge"), 2 * w + 1).min(axis=1)
    g = sliding_window_view(np.pad(g, (w // 2, w - w // 2), mode="edge"), w + 1).mean(axis=1)
    return x * g[:len(x)]


def _normera(x, tak=1.0):
    return x / (np.max(np.abs(x)) + 1e-9) * tak


def _tonhojd(ljud, ton):
    """Version ak: tonhojden ton halvtoner upp (eller ner). Langden andras med samma faktor,
    darfor raknar rosten fram talet sa mycket langsammare forst (se Radio._syn_for)."""
    r = 2 ** (ton / 12)
    n = int(len(ljud) / r)
    return np.interp(np.arange(n) * r, np.arange(len(ljud)), ljud)


def _rms(x):
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0


def _mixa_jubel(rost, sr, ljud, niva, filtrera=False):
    """Version ak: jubel under rosten och en stund efter, JUBEL_DB under talet (vinst,
    niva 1.0). I radion mixas det in efter kompressorn (annars trycker den upp jublet till
    nastan samma niva som rosten) men fore mattnad och brus, och genom samma filter."""
    data, jsr = ljud
    data = np.asarray(data, dtype=np.float64)
    if jsr != sr:
        n = int(len(data) * sr / jsr)
        data = np.interp(np.arange(n) * jsr / sr, np.arange(len(data)), data)
    total = len(rost) + int(JUBEL_EFTER * sr)
    j = np.zeros(total)
    n = min(total, len(data))
    j[:n] = data[:n]
    inn = min(n, int(0.15 * sr))
    j[:inn] *= np.linspace(0, 1, inn)
    slut = min(n, int(JUBEL_UT * sr))
    j[n - slut:n] *= np.linspace(1, 0, slut)
    if filtrera:
        j = _filter(j, sr)
    tal = rost[np.abs(rost) > 0.05 * (np.max(np.abs(rost)) + 1e-9)]
    if _rms(j[:n]) <= 0 or _rms(tal) <= 0:
        return rost
    j *= niva * 10 ** (JUBEL_DB / 20) * _rms(tal) / _rms(j[:n])
    x = np.zeros(total)
    x[:len(rost)] = rost
    return x + j


def radio(ljud, sr, niva_extra=0.0, jubel=None):
    x = _normera(_filter(np.asarray(ljud, dtype=np.float64), sr))
    x = _normera(_kompressor(x, sr, KOMPRESSION))
    x = _normera(_begransa(x, sr, max(0.0, NIVA_DB + niva_extra)))
    if jubel:
        x = _normera(_mixa_jubel(x, sr, *jubel, filtrera=True))
    if MATTNAD > 0:
        x = np.tanh(MATTNAD * x) / np.tanh(MATTNAD)
    x += _brus(len(x), sr, BRUS)
    if SPRAK:
        n1, n2 = int(0.08 * sr), int(0.12 * sr)
        borjan = _brus(n1, sr, 0.25) * np.linspace(1, 0, n1)
        slut = _brus(n2, sr, 0.3) * np.linspace(1, 0, n2) ** 2
        tyst = np.zeros(int(0.03 * sr))
        x = np.concatenate([borjan, tyst, x, tyst, slut])
    x = _normera(x, _TAK * max(0.0, min(1.0, STYRKA)))
    return (x * 32767).astype(np.int16)


def cachenyckel():
    """Allt som paverkar ljudet. Andras nagot har, skapas nya ljudfiler."""
    return (f"v{EFFEKT_VERSION}|{DISKANT}|{KOMPRESSION}|{MATTNAD}|{BRUS}|{SPRAK}|{STYRKA}"
            + (f"|niva{NIVA_DB}" if NIVA_DB else "")
            + f"|filter{LAG_HZ}-{HOG_HZ}")          # version ap: filtret saknades


def skapa_wav(rost, text, syn, fil, anvand_radio=True, paus=0.0, ton=0.0, niva_extra=0.0,
              jubel=None):
    """Later Piper-rosten saga text och sparar som wav, med eller utan radioeffekt.
    paus = sekunder tystnad mellan meningarna (Piper ger en bit per mening).
    Version ak: ton = halvtoner (stamning), niva_extra = dB i begransaren,
    jubel = ((prover, hz), niva) som mixas in."""
    bitar = list(rost.synthesize(text, syn_config=syn))
    if not bitar:
        raise ValueError(f"rostsyntesen gav inget ljud for: {text!r}")
    sr = bitar[0].sample_rate
    delar = []
    for i, b in enumerate(bitar):
        if i and paus > 0:
            delar.append(np.zeros(int(round(paus * sr)), dtype=np.float32))
        delar.append(b.audio_float_array)
    ljud = np.concatenate(delar)
    if ton:
        ljud = _tonhojd(ljud, ton)
    if jubel and not anvand_radio:
        ljud = _mixa_jubel(ljud, sr, *jubel)
    data = (radio(ljud, sr, niva_extra, jubel) if anvand_radio
            else (np.clip(ljud, -1, 1) * 32767).astype(np.int16))
    with wave.open(fil, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())
    return len(data) / sr
