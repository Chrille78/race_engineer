# Setupjamforelse (version ag): traning och time trial. Varje run fran garaget far en egen
# rad: setupen nar du korde ut och dina basta sektorer pa giltiga varv (spelets tider,
# paket 11). Nar en ny run med annan setup har ett giltigt varv jamfors sektorerna med
# forra runnen: "Compared with the last run, rear wing 25 to 30. Sector 3 two tenths
# quicker." Jamforelsen ar beraknad, andringarna ar dina egna varden.

from rapporter import tiondelar

VERSION = "2026-11-12 aj"   # visas vid start, sa att man ser om filen ar bytt

SKILLNAD = 0.1      # sek: minsta sektorskillnad som namns
MAX_SKILLNAD = 2.0  # sek: storre skillnad i en sektor ar ett misstag, inte setupen (version aj)
FALT_EN = {"framvinge": "front wing", "bakvinge": "rear wing", "diff_pa": "on-throttle diff",
           "diff_av": "off-throttle diff", "fram_arb": "front anti-roll bar",
           "bak_arb": "rear anti-roll bar", "fram_fjader": "front springs",
           "bak_fjader": "rear springs", "bias": "brake bias", "bromstryck": "brake pressure"}
MAX_ANDRINGAR = 2   # sa manga andringar namns, sedan "and more"


class SetupJamfor:
    def __init__(self, plan):
        self.p, self.t, self.b = plan, plan.t, plan.b
        self.nollstall()

    def nollstall(self):
        self.runs = []          # {"setup": dict, "basta": [s1, s2, s3] (sek eller None)}
        self._i_garaget = None
        self._senast_varv = None
        self.rad = None         # (nyckel, text) att saga i rutinradion
        self._sagd = None       # version aj: senast sagda slutsatsen (run, sektor, battre)

    def garage(self, inne):
        """Spelets forarstatus. Ut ur garaget med en annan setup = en ny run."""
        self._i_garaget = inne
        t = self.t
        if not inne and t.setup and self.p.dack.i_garaget():
            setup = dict(t.setup)
            if not self.runs or self.runs[-1]["setup"] != setup:
                self.runs.append({"setup": setup, "basta": [None, None, None]})

    def tick(self):
        t, jag = self.t, self.t.jag()
        if not jag or not self.p.dack.i_garaget():
            return
        i_garaget = bool(self._i_garaget)
        if not self.runs and t.setup:
            self.runs.append({"setup": dict(t.setup), "basta": [None, None, None]})
        s = t.sektorer.get(t.spelare)
        if not s or s["varv"] == self._senast_varv:
            return
        self._senast_varv = s["varv"]
        if not s["giltig"] or not self.runs or i_garaget:
            return
        h = next((v for v in self.p.h.varv if v["nr"] == s["varv"]), None)
        if h is not None and (h.get("incident") or h.get("ogiltig")):
            return                           # version aj: snurr pa varvet (loggen 21:20:14)
        if t.setup and dict(t.setup) != self.runs[-1]["setup"]:
            return                           # setupen andrad utan att du varit i garaget
        run = self.runs[-1]
        run["basta"] = [x if b is None else min(b, x) for b, x in zip(run["basta"], s["s"])]
        self._jamfor()

    def _forra(self):
        for r in reversed(self.runs[:-1]):
            if all(r["basta"]) and r["setup"] != self.runs[-1]["setup"]:
                return r
        return None

    def _jamfor(self):
        """Version aj: utan att rakna upp installningarna och bara den storsta skillnaden,
        som en siffra i ord (loggen 2026-11-12: \"front anti-roll bar 16 to 14, rear anti-roll
        bar 15 to 13. Sector 2 is three tenths slower. Three tenths slower in sector 3\")."""
        ny, gammal = self.runs[-1], self._forra()
        if not gammal or not all(ny["basta"]):
            return
        if not any(gammal["setup"].get(k) != ny["setup"].get(k) for k in FALT_EN):
            return
        diffar = [(n + 1, a - b) for n, (a, b) in enumerate(zip(ny["basta"], gammal["basta"]))]
        if any(abs(d) > MAX_SKILLNAD for _, d in diffar):
            return                           # ett misstag i en sektor sager inget om setupen
        diffar = sorted(((n, d) for n, d in diffar if abs(d) >= SKILLNAD), key=lambda x: -abs(x[1]))
        if diffar:
            n, d = diffar[0]
            text = self.b.mall("setup_jamfor_kort_battre" if d < 0 else "setup_jamfor_kort_samre",
                               n=n, tid=tiondelar(d))
            slutsats = (n, d < 0)
        else:
            text = self.b.mall("setup_jamfor_kort_lika")
            slutsats = None
        nyckel = (len(self.runs), slutsats)   # samma slutsats for samma run sags inte igen
        if nyckel == self._sagd:
            return
        self.rad = (nyckel, text)

    def sagd(self, nyckel):
        self._sagd = nyckel

    def kandidat(self):
        """(poang, nyckel, text) for rutinradion."""
        if not self.rad:
            return None
        return (62, self.rad[0], self.rad[1])
