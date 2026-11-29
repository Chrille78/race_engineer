# Telemetri live - F1 25, UDP-format 2026 (specifikation v1.2)
# Visar dina viktigaste varden och vilken situation ingenjoren skulle reagera pa.
# Stang av med Ctrl+C.

import socket
import struct
import time

PORT = 20777
UPPDATERA_SEK = 2

HEADER = struct.Struct("<HBBBBBQfIIBB")                      # 29 byte
LAP = struct.Struct("<IIHBHBHBHBfffBBBBBBBBBBBBBBBHHBfB")    # 57 byte per bil
TELE = struct.Struct("<HfffBbHBBH4H4B4BB4f4B")                # 59 byte per bil
STATUS = struct.Struct("<BBBBBfffHHBBHBBBbfffBffffB")         # 59 byte per bil
DAMAGE = struct.Struct("<4f4B4B4B18B")                        # 46 byte per bil
TELE2 = struct.Struct("<BBHBBHBB")                            # 10 byte per bil

VADER = {0: "klart", 1: "lite moln", 2: "mulet", 3: "latt regn", 4: "kraftigt regn", 5: "storm"}
ERS = {0: "av", 1: "medium", 2: "hotlap", 3: "boost"}
HJUL = ["BV", "BH", "FV", "FH"]  # bak vanster, bak hoger, fram vanster, fram hoger

s = {}            # senaste varden
tidigare = {}     # for att se forandringar


def situation(kod, text):
    print(f"  >> [{kod}] {text}")


def las_session(d):
    s["vader"] = d[29]
    s["varv_totalt"] = d[32]
    sessionstyp = d[35]
    s["sc"] = d[153]
    n = d[155]
    regn_max = 0
    for i in range(min(n, 64)):
        o = 156 + i * 8
        styp, minuter, vader, _, _, _, _, regn = struct.unpack_from("<BBBbbbbB", d, o)
        if styp == sessionstyp and 0 < minuter <= 15:
            regn_max = max(regn_max, regn)
    s["regn_15min"] = regn_max
    if regn_max >= 50 and s["vader"] < 3 and tidigare.get("regn_varnat") is not True:
        situation("rain_coming", f"{regn_max} % risk for regn inom 15 min")
        tidigare["regn_varnat"] = True
    if regn_max < 30:
        tidigare["regn_varnat"] = False


def las_lap(d, idx):
    f = LAP.unpack_from(d, 29 + idx * LAP.size)
    s["position"] = f[13]
    s["varv"] = f[14]


def las_tele(d, idx):
    f = TELE.unpack_from(d, 29 + idx * TELE.size)
    s["fart"] = f[0]
    s["vaxel"] = f[5]


def las_status(d, idx):
    f = STATUS.unpack_from(d, 29 + idx * STATUS.size)
    s["bransle_varv"] = f[7]
    s["dacktyp"] = f[14]
    s["dack_alder"] = f[15]
    s["ers"] = ERS.get(f[20], f[20])


def las_damage(d, idx):
    f = DAMAGE.unpack_from(d, 29 + idx * DAMAGE.size)
    slitage = f[0:4]
    varst = max(range(4), key=lambda i: slitage[i])
    s["slitage"] = slitage[varst]
    s["slitage_hjul"] = HJUL[varst]
    for grans in (50, 70):
        nyckel = f"slitage_{grans}"
        if slitage[varst] >= grans and not tidigare.get(nyckel):
            situation("tyre_wear", f"dacken over {grans} % ({HJUL[varst]})")
            tidigare[nyckel] = True
        if slitage[varst] < 10:
            tidigare[nyckel] = False   # nya dack
    delar = {"framvinge V": f[16], "framvinge H": f[17], "bakvinge": f[18],
             "golv": f[19], "diffusor": f[20], "sidokapor": f[21]}
    s["skada"] = max(delar.values())
    for namn, varde in delar.items():
        forra = tidigare.get(namn, 0)
        if varde >= forra + 10:
            situation("damage", f"{namn} {varde} % skadad")
        tidigare[namn] = varde


def las_tele2(d, idx):
    f = TELE2.unpack_from(d, 29 + idx * TELE2.size)
    s["overtake"] = "aktiv" if f[4] else ("tillganglig" if f[3] else "nej")
    s["aero"] = "rakstracka" if f[0] else "kurva"


def las_event(d, idx):
    kod = d[29:33].decode("ascii", errors="replace")
    if kod == "OVTK":
        forbi, blev_forbi = d[33], d[34]
        if forbi == idx:
            situation("position_gained", "du korde om nagon")
        elif blev_forbi == idx:
            situation("position_lost", "nagon korde om dig")
    elif kod == "SCAR":
        typ, handelse = d[33], d[34]
        if typ == 1 and handelse == 0:
            situation("safety_car", "safety car ute")
        elif typ == 2 and handelse == 0:
            print("  >> [vsc] virtuell safety car (ingen replikgrupp an)")
    elif kod == "RDFL":
        situation("red_flag", "rod flagg")
    elif kod == "FTLP":
        if d[33] == idx:
            tid = struct.unpack_from("<f", d, 34)[0]
            situation("fastest_lap", f"snabbaste varvet: {tid:.3f} s")
    elif kod == "COLL":
        v1, v2, grad = d[33], d[34], d[35]
        if idx in (v1, v2):
            print(f"  >> [kollision] grad {['lag', 'medel', 'hog'][min(grad, 2)]}")
    elif kod == "BUTN":
        knappar = struct.unpack_from("<I", d, 33)[0]
        udp = [str(i + 1) for i in range(12) if knappar & (0x00100000 << i)]
        if udp:
            print(f"  >> [knapp] UDP Action {', '.join(udp)}")
    elif kod == "PENA":
        if d[35] == idx:
            print(f"  >> [straff] typ {d[33]}, orsak {d[34]}")


def statusrad():
    if "position" not in s:
        return "Vantar pa kordata ..."
    delar = [
        f"P{s.get('position')}",
        f"Varv {s.get('varv')}/{s.get('varv_totalt', '?')}",
        f"{s.get('fart', 0)} km/h",
        f"Dack {s.get('slitage', 0):.0f} % ({s.get('slitage_hjul', '-')}), {s.get('dack_alder', 0)} varv",
        f"Bransle {s.get('bransle_varv', 0):+.1f} varv",
        f"ERS {s.get('ers', '-')}",
        f"Overtake {s.get('overtake', '-')}",
        f"Vader {VADER.get(s.get('vader'), '-')}, regn 15 min {s.get('regn_15min', 0)} %",
        f"Skada max {s.get('skada', 0)} %",
    ]
    return " | ".join(delar)


sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.settimeout(1.0)
print(f"Lyssnar pa port {PORT}. Kor ut pa banan ...")

LASARE = {1: las_session, 2: las_lap, 3: las_event, 6: las_tele,
          7: las_status, 10: las_damage, 16: las_tele2}
senast = time.time()

try:
    while True:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            data = None
        if data and len(data) >= HEADER.size:
            h = HEADER.unpack_from(data, 0)
            if h[0] != 2026:
                print(f"Fel format ({h[0]}). Satt UDP Format till 2026 i spelet.")
                time.sleep(2)
                continue
            lasare = LASARE.get(h[5])
            if lasare:
                try:
                    if h[5] == 1:
                        lasare(data)
                    else:
                        lasare(data, h[10])
                except struct.error:
                    pass
        if time.time() - senast >= UPPDATERA_SEK:
            senast = time.time()
            print(statusrad())
except KeyboardInterrupt:
    print("\nAvslutat.")
