# Hamtar kurvnummer for banorna och sparar dem i kurvor.json. Kor EN gang (kraver
# internet), sedan ar allt offline igen:
#
#   python hamta_kurvor.py           (bara banor som saknas)
#   python hamta_kurvor.py --alla    (alla banor igen)
#
# Version am: utan F1-konto. Data fran MultiViewers oppna bandata (samma kurvpositioner
# som FastF1 anvander), inga extra paket behovs. Kurvans plats raknas langs banans kontur
# fran mallinjen. Det ar en uppskattning: kolla nagra kurvnamn i forsta passet. Ser en
# bana konstig ut far den numrerade bromszoner som forut (ta bort den ur kurvor.json).

import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

MAPP = os.path.dirname(os.path.abspath(__file__))
FIL = os.path.join(MAPP, "kurvor.json")
API = "https://api.multiviewer.app/api/v1/circuits/{nyckel}/{ar}"
AR = (2025, 2024, 2026)
NYCKLAR = range(1, 200)        # MultiViewers banor letas upp efter namn (inga gissade nycklar)

# m_trackId (EA:s spec) -> ord som finns i MultiViewers namn pa banan/orten
BANOR = {0: ("melbourne", "albert park"), 2: ("shanghai",), 3: ("sakhir", "bahrain"),
         4: ("catalunya", "barcelona"), 5: ("monaco", "monte carlo"),
         6: ("montreal", "gilles"), 7: ("silverstone",), 9: ("hungaroring", "budapest"),
         10: ("spa",), 11: ("monza",), 12: ("singapore", "marina bay"), 13: ("suzuka",),
         14: ("yas marina", "abu dhabi"), 15: ("austin", "americas"),
         16: ("interlagos", "sao paulo"), 17: ("spielberg", "red bull ring"),
         19: ("mexico",), 20: ("baku",), 26: ("zandvoort",), 27: ("imola",),
         29: ("jeddah",), 30: ("miami",), 31: ("las vegas",), 32: ("lusail", "qatar"),
         42: ("madrid", "madring")}


def hamta_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "race-engineer/1.0"})
    with urllib.request.urlopen(req, timeout=15) as svar:
        return json.loads(svar.read().decode("utf-8"))


def langs(xs, ys):
    """Kumulativ langd langs konturen (konturens enheter)."""
    d = [0.0]
    for i in range(1, len(xs)):
        d.append(d[-1] + math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]))
    return d


def kurvor_fran(data):
    """{"langd", "kurvor": [[distans, nummer, bokstav], ...]} eller None om det inte gar ihop."""
    xs, ys = data.get("x") or [], data.get("y") or []
    if len(xs) < 50 or len(xs) != len(ys) or not data.get("corners"):
        return None
    d = langs(xs, ys)
    total = d[-1] + math.hypot(xs[0] - xs[-1], ys[0] - ys[-1])
    ut = []
    for k in data["corners"]:
        p = k.get("trackPosition") or {}
        if "x" not in p or "number" not in k:
            continue
        i = min(range(len(xs)), key=lambda j: (xs[j] - p["x"]) ** 2 + (ys[j] - p["y"]) ** 2)
        ut.append([round(d[i], 1), str(int(k["number"])), str(k.get("letter") or "")])
    if not ut:
        return None
    ut.sort()
    # Kontroll: kurvorna ska komma i nummerordning fran mallinjen (konturen borjar dar).
    nummer = [int(n) for _, n, _ in ut]
    i_ordning = sum(1 for a, b in zip(nummer, nummer[1:]) if b >= a)
    if nummer[0] != 1 or i_ordning < 0.8 * (len(nummer) - 1):
        return None
    return {"langd": round(total, 1), "kurvor": ut}


def main():
    ut = {}
    if os.path.exists(FIL):
        with open(FIL, encoding="utf-8") as f:
            ut = json.load(f)
    saknas = {b: o for b, o in BANOR.items() if str(b) not in ut or "--alla" in sys.argv}
    if not saknas:
        print("Alla banor finns redan. Kor med --alla for att hamta om dem.")
        return
    print(f"Letar efter {len(saknas)} banor hos MultiViewer (tar nagon minut) ...")
    hittade = {}
    for ar in AR:
        for nyckel in NYCKLAR:
            if len(hittade) == len(saknas):
                break
            try:
                data = hamta_json(API.format(nyckel=nyckel, ar=ar))
            except (urllib.error.URLError, ValueError, OSError):
                continue
            namn = " ".join(str(data.get(f, "")) for f in
                            ("circuitName", "location", "countryName", "meetingName")).lower()
            for bana, ord_ in saknas.items():
                if bana in hittade or not any(o in namn for o in ord_):
                    continue
                k = kurvor_fran(data)
                if k:
                    k["kalla"] = f"MultiViewer {ar} ({data.get('circuitName', nyckel)})"
                    hittade[bana] = k
                    print(f"  {ord_[0].title()}: {len(k['kurvor'])} kurvor ({k['kalla']})")
                else:
                    print(f"  {ord_[0].title()}: bandata hittades men stammer inte, hoppas over")
            time.sleep(0.05)
    for bana, k in hittade.items():
        ut[str(bana)] = k
    with open(FIL, "w", encoding="utf-8") as f:
        json.dump(ut, f, indent=1)
    for bana, ord_ in saknas.items():
        if bana not in hittade:
            print(f"  {ord_[0].title()}: hittades inte, den banan far numrerade bromszoner")
    print(f"Klart. {len(ut)} banor i {os.path.basename(FIL)}.")


if __name__ == "__main__":
    main()
