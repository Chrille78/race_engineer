# Paketbyggare - skapar UDP-paket i F1 25 format 2026 (specifikation v1.2).
# Anvands av simulator.py och testerna. Bara de falt programmet laser fylls i,
# resten ar nollor, men storlekar och positioner foljer specen exakt.

import struct

from telemetri import (DAMAGE, DELTAGARE, HEADER, HISTORIK, LAP, MAX_BILAR, PROGNOS, SETUP,
                       STATUS, STORLEK, TELE, TELE2, TT_DATA)


def header(pid, st, frame, spelare=0, uid=123456789):
    return HEADER.pack(2026, 25, 1, 26, 1, pid, uid, st, frame, frame, spelare, 255)


def session(st, frame, spelare=0, uid=123456789, vader=0, bantemp=30, lufttemp=22,
            varv_totalt=20, banlangd=5000, sessionstyp=15, tid_kvar=3600, sc=0,
            prognos=(), pit=(0, 0, 0), tittar=0, depa_fart=80, bana=11):
    """prognos: [(minuter, vader, regn %), ...] for aktuell sessionstyp."""
    d = bytearray(header(1, st, frame, spelare, uid) + bytes(STORLEK[1] - HEADER.size))
    d[29] = vader
    struct.pack_into("<bb", d, 30, bantemp, lufttemp)
    d[32] = varv_totalt
    struct.pack_into("<H", d, 33, banlangd)
    d[35] = sessionstyp
    struct.pack_into("<b", d, 36, bana)   # m_trackId
    struct.pack_into("<H", d, 38, tid_kvar)
    d[42] = depa_fart                      # m_pitSpeedLimit
    d[44] = tittar
    d[153] = sc
    d[155] = len(prognos)
    for k, (m, v, r) in enumerate(prognos):
        PROGNOS.pack_into(d, 156 + k * 8, sessionstyp, m, v, bantemp, 2, lufttemp, 2, r)
    d[682], d[683], d[684] = pit
    return bytes(d)


def bil(pos=0, varv=0, distans=0.0, sista_ms=0, fram_ms=0, ledare_ms=0, pit=0, stopp=0,
        ogiltig=0, forarstatus=4, resultat=2, grid=None, straff_sek=0, varningar=0,
        cc_varningar=0, dt=0, sg=0, avtjana=0, depa_aktiv=0, depa_ms=0, stopp_ms=0):
    """straff_sek .. avtjana: m_penalties, m_totalWarnings, m_cornerCuttingWarnings,
    m_numUnservedDriveThroughPens, m_numUnservedStopGoPens, m_pitStopShouldServePen.
    depa_aktiv, depa_ms, stopp_ms: m_pitLaneTimerActive, m_pitLaneTimeInLaneInMS,
    m_pitStopTimerInMS."""
    return dict(pos=pos, varv=varv, distans=distans, sista_ms=sista_ms, fram_ms=fram_ms,
                ledare_ms=ledare_ms, pit=pit, stopp=stopp, ogiltig=ogiltig,
                forarstatus=forarstatus, resultat=resultat, grid=pos if grid is None else grid,
                straff_sek=straff_sek, varningar=varningar, cc_varningar=cc_varningar,
                dt=dt, sg=sg, avtjana=avtjana, depa_aktiv=depa_aktiv, depa_ms=depa_ms,
                stopp_ms=stopp_ms)


def lap(st, frame, bilar, spelare=0, uid=123456789):
    """bilar: lista med dict fran bil() (index = bilens index), max 24."""
    d = bytearray(header(2, st, frame, spelare, uid) + bytes(MAX_BILAR * LAP.size + 2))
    for i, b in enumerate(bilar[:MAX_BILAR]):
        if not b:
            continue
        LAP.pack_into(d, 29 + i * LAP.size,
                      int(b["sista_ms"]), int(b.get("varvtid_ms", 0)),
                      b.get("s1_ms", 0) % 60000, b.get("s1_ms", 0) // 60000,
                      b.get("s2_ms", 0) % 60000, b.get("s2_ms", 0) // 60000,
                      b["fram_ms"] % 60000, b["fram_ms"] // 60000,
                      b["ledare_ms"] % 60000, b["ledare_ms"] // 60000,
                      float(b["distans"]), float(b.get("total", b["varv"] * 5000)), 0.0,
                      b["pos"], b["varv"], b["pit"], b["stopp"], b.get("sektor", 0), b["ogiltig"],
                      b.get("straff_sek", 0), b.get("varningar", 0), b.get("cc_varningar", 0),
                      b.get("dt", 0), b.get("sg", 0), b["grid"], b["forarstatus"], b["resultat"],
                      b.get("depa_aktiv", 0), b.get("depa_ms", 0), b.get("stopp_ms", 0),
                      b.get("avtjana", 0), 0.0, 255)
    return bytes(d)


def event(kod, st, frame, detaljer=b"", spelare=0, uid=123456789):
    d = header(3, st, frame, spelare, uid) + kod.encode("ascii") + detaljer
    return d + bytes(STORLEK[3] - len(d))


def straff(st, frame, typ, brott, bil, annan=255, tid=0, varv=1, platser=0, spelare=0,
           uid=123456789):
    """PENA: penaltyType, infringementType, vehicleIdx, otherVehicleIdx, time, lapNum,
    placesGained (specen v1.2, 7 x uint8)."""
    return event("PENA", st, frame, bytes([typ, brott, bil, annan, tid, varv, platser]),
                 spelare, uid)


def kollision(st, frame, bil1, bil2, grad, spelare=0, uid=123456789):
    """COLL: vehicle1Idx, vehicle2Idx, severity (0 lag, 1 medel, 2 hog)."""
    return event("COLL", st, frame, bytes([bil1, bil2, grad]), spelare, uid)


def knappar(st, frame, status, spelare=0):
    return event("BUTN", st, frame, struct.pack("<I", status), spelare)


def flashback(st, frame, till_st, spelare=0):
    return event("FLBK", st, frame, struct.pack("<If", frame, till_st), spelare)


def tele(st, frame, fart, spelare=0, uid=123456789, ytor=(0, 0, 0, 0),
         innertemp=(95, 95, 95, 95), yttemp=(95, 95, 95, 95), bromstemp=(500, 500, 500, 500)):
    """ytor: m_surfaceType for de fyra hjulen (0 asfalt, 4 grus, 7 gras ...).
    Temperaturer i ordningen BV, BH, FV, FH (spelets ordning)."""
    d = bytearray(header(6, st, frame, spelare, uid) + bytes(MAX_BILAR * TELE.size + 3))
    TELE.pack_into(d, 29 + spelare * TELE.size, fart, 0.0, 0.0, 0.0, 0, 0, 0, 0, 0, 0,
                   *bromstemp, *yttemp, *innertemp, 90, 23.0, 23.0, 21.0, 21.0, *ytor)
    return bytes(d)


def status(st, frame, spelare=0, uid=123456789, bransle_varv=1.0, dacktyp=17, dackalder=0,
           ers=3e6, fia=0, bromsbalans=56, andras_dack=None, ers_lage=1, ers_mguk=0.0,
           ers_mguh=0.0, ers_grans=0.0, ers_anvant=0.0):
    """andras_dack: {bil: (dacktyp, dackalder)} for andra bilar (m_visualTyreCompound,
    m_tyresAgeLaps)."""
    d = bytearray(header(7, st, frame, spelare, uid) + bytes(MAX_BILAR * STATUS.size))
    for i, (typ, alder) in (andras_dack or {}).items():
        STATUS.pack_into(d, 29 + i * STATUS.size, 0, 0, 1, 56, 0, 50.0, 110.0, 1.0, 12000,
                         4000, 8, 0, 0, 18, typ, alder, 0, 0.0, 0.0, 3e6, 1, 0.0, 0.0, 0.0,
                         0.0, 0)
    STATUS.pack_into(d, 29 + spelare * STATUS.size, 0, 0, 1, bromsbalans, 0, 50.0, 110.0,
                     float(bransle_varv), 12000, 4000, 8, 0, 0, 18, dacktyp, dackalder, fia,
                     0.0, 0.0, float(ers), ers_lage, float(ers_mguk), float(ers_mguh),
                     float(ers_grans), float(ers_anvant), 0)
    return bytes(d)


def skada(st, frame, slitage=(0, 0, 0, 0), delar=None, vaxellada=0, motor=0, spelare=0,
          uid=123456789, dackskada=(0, 0, 0, 0), blasor=(0, 0, 0, 0), ers_fel=0):
    """delar: dict med nycklar ur telemetri.DELAR_EN -> procent."""
    from telemetri import DELAR_EN
    delar = delar or {}
    d = bytearray(header(10, st, frame, spelare, uid) + bytes(MAX_BILAR * DAMAGE.size))
    del18 = [int(delar.get(n, 0)) for n in DELAR_EN] + [0, ers_fel, vaxellada, motor] + [0] * 8
    DAMAGE.pack_into(d, 29 + spelare * DAMAGE.size, *[float(x) for x in slitage],
                     *dackskada, 0, 0, 0, 0, *blasor, *del18)
    return bytes(d)


def setup(st, frame, spelare=0, uid=123456789, framvinge=25, bakvinge=25, diff_pa=60,
          diff_av=50, fram_fjader=20, bak_fjader=20, fram_arb=10, bak_arb=10, bromstryck=100,
          bias=56):
    """Paket 5 (Car Setups), bara din bil. 1233 byte."""
    d = bytearray(header(5, st, frame, spelare, uid) + bytes(MAX_BILAR * SETUP.size + 4))
    SETUP.pack_into(d, 29 + spelare * SETUP.size, framvinge, bakvinge, diff_pa, diff_av,
                    -3.0, -1.5, 0.05, 0.2, fram_fjader, bak_fjader, fram_arb, bak_arb, 40, 50,
                    bromstryck, bias, 50, 23.0, 23.0, 25.0, 25.0, 0, 10.0)
    return bytes(d)


def tidskorning(st, frame, session_ms=0, pb_ms=0, spelare=0, uid=123456789, giltig=1,
                pb_sektorer=(0, 0, 0)):
    """Paket 14 (Time Trial): basta i sessionen och personbasta. 104 byte."""
    d = bytearray(header(14, st, frame, spelare, uid) + bytes(3 * TT_DATA.size))
    TT_DATA.pack_into(d, 29, spelare, 0, session_ms, 0, 0, 0, 0, 0, 0, 0, 1, giltig)
    TT_DATA.pack_into(d, 29 + TT_DATA.size, spelare, 0, pb_ms, *pb_sektorer, 0, 0, 0, 0, 1, giltig)
    return bytes(d)


def tele2(st, frame, spelare=0, overtake_tillganglig=0, overtake_aktiv=0, uid=123456789,
          overtake_avstand=0, andras_overtake=None):
    """Paket 16 (Car Telemetry 2). andras_overtake: {bil: m_overtakeActive}."""
    d = bytearray(header(16, st, frame, spelare, uid) + bytes(MAX_BILAR * TELE2.size))
    for i, aktiv in (andras_overtake or {}).items():
        TELE2.pack_into(d, 29 + i * TELE2.size, 0, 0, 0, 0, aktiv, 0, 1, 0)
    TELE2.pack_into(d, 29 + spelare * TELE2.size, 0, 0, 0, overtake_tillganglig,
                    overtake_aktiv, overtake_avstand, 1, 0)
    return bytes(d)


def deltagare(st, frame, namn, spelare=0, uid=123456789, team=None):
    """team: {bil: m_teamId}. Standard: varje bil eget team (inga stallkamrater)."""
    d = bytearray(header(4, st, frame, spelare, uid) + bytes(1 + MAX_BILAR * DELTAGARE.size))
    d[29] = len(namn)
    for i, n in enumerate(namn[:MAX_BILAR]):
        DELTAGARE.pack_into(d, 30 + i * DELTAGARE.size, 1, i, 0, (team or {}).get(i, 100 + i),
                            0, i + 1, 10, n.encode("utf-8"), 1, 0, 0, 1, 0, bytes(12))
    return bytes(d)


def historik(st, frame, bil, varv, basta=(0, 0, 0, 0), spelare=0, uid=123456789,
             pagaende=True):
    """Session History (paket 11). varv: [(varvtid_ms, (s1, s2, s3) ms, flaggor), ...]
    for avslutade varv. basta: (bastaVarv, basta S1, S2, S3) som varvnummer (1-baserade).
    pagaende=True: m_numLaps raknar med det pagaende varvet (som i specen)."""
    d = bytearray(header(11, st, frame, spelare, uid) + bytes(STORLEK[11] - HEADER.size))
    d[29], d[30] = bil, len(varv) + (1 if pagaende else 0)
    d[32:36] = bytes(basta)
    for k, (tid, sek, flaggor) in enumerate(varv[:100]):
        s1, s2, s3 = sek
        HISTORIK.pack_into(d, 36 + k * HISTORIK.size, int(tid), s1 % 60000, s1 // 60000,
                           s2 % 60000, s2 // 60000, s3 % 60000, s3 // 60000, flaggor)
    return bytes(d)
