# Traning och utveckling (version at).
#   Traningsprogram i time trial: du ber om en "focus run". Ingenjoren valjer sektorn med
#     mest kvar (dina senaste rena varv mot din basta sektor), ger ett mal och utvarderar
#     efter PROGRAM_VARV rena varv (eller nar du kor in i garaget).
#   Utveckling per bana: basta varvet i varje pass sparas i minnet per bana (race och time
#     trial for sig). Pa fragan "am I getting quicker?" jamfors passet med nagra pass sedan,
#     och i time trial sags det en gang per pass nar ett nytt passbasta ar tydligt snabbare.
# Allt bygger pa spelets varv- och sektortider. Valet av sektor ar programmets bedomning.

import time

from historik import Historik
from rapporter import tiondelar

VERSION = "2026-12-05 at"   # visas vid start, sa att man ser om filen ar bytt

PROGRAM_VARV = 3       # rena varv i ett traningsprogram
PROGRAM_MAX_VARV = 6   # varv (aven ogiltiga) innan programmet avslutas anda
MIN_RENA = 2           # rena varv i passet innan en sektor kan valjas
SENASTE = 5            # rena varv som jamfors mot basta sektorn
ERBJUD_EFTER = 4       # rena varv i passet innan ingenjoren erbjuder ett program (en gang)
BATTRE = 0.05          # sek: sa mycket snabbare raknas som en forbattring
UTV_TILLBAKA = 3       # jamfor med passet sa manga pass sedan (eller det aldsta)
UTV_MIN_PASS = 2       # tidigare pass som kravs
UTV_AUTO = 0.1         # sek: time trial, passbasta sa mycket snabbare an forr sags sjalv


class Traning:
    def __init__(self, plan):
        self.p, self.t, self.b, self.r = plan, plan.t, plan.b, plan.r
        self.nollstall()

    def nollstall(self):
        self.prog = None            # {"sektor", "fore", "mal", "rena", "varv", "basta"}
        self.rena = []              # time trial: rena varvens sektortider (s1, s2, s3)
        self.erbjudet = False
        self.utv_sagd = False

    # ---------- Traningsprogram ----------
    def _basta_sektorer(self):
        """Basta sektorerna du kort har: minnet per bana och passets rena varv."""
        kand = []
        minne = getattr(self.p, "minne", None)
        m = minne.tt_basta_sektorer(self.t.bana) if minne else None
        if m:
            kand.append(m)
        kand += self.rena
        if not kand:
            return None
        return tuple(min(s[k] for s in kand) for k in range(3))

    def valj_sektor(self):
        """(sektor 0-2, ditt snitt, basta) for sektorn med mest kvar, eller None."""
        if len(self.rena) < MIN_RENA:
            return None
        basta = self._basta_sektorer()
        senaste = self.rena[-SENASTE:]
        snitt = [sum(s[k] for s in senaste) / len(senaste) for k in range(3)]
        k = max(range(3), key=lambda i: snitt[i] - basta[i])
        return k, snitt[k], basta[k]

    def starta(self):
        """Svar pa "give me a focus run"."""
        if not self.t.ar_tidskorning():
            return self.b.mall("traning_bara_tt")
        val = self.valj_sektor()
        if not val:
            return self.b.mall("traning_for_tidigt")
        k, snitt, basta = val
        self.prog = {"sektor": k, "fore": snitt, "mal": basta, "rena": 0, "varv": 0,
                     "basta": None}
        print(f"  [traning] sektor {k + 1}: snitt {snitt:.3f}, mal {basta:.3f}")
        start = self.b.mall("traning_start", n=PROGRAM_VARV, sektor=k + 1)
        mal = self.b.mall("traning_mal", tid=f"{basta:.1f}")
        return " ".join(x for x in (start, mal) if x)

    def varv(self, v):
        """Ett avslutat time trial-varv med spelets slutgiltiga besked. Text att saga, None."""
        if not self.t.ar_tidskorning():
            return None
        s = self.r._sektor(self.t.spelare)
        ren = (not v["ogiltig"] and not v.get("incident") and not v.get("pit") and v["tid"] > 0
               and s and s.get("varv") == v["nr"] and all(s.get("s") or ()))
        if ren:
            self.rena = (self.rena + [tuple(s["s"])])[-20:]
        p = self.prog
        if p:
            p["varv"] += 1
            if ren:
                p["rena"] += 1
                tid = s["s"][p["sektor"]]
                p["basta"] = tid if p["basta"] is None else min(p["basta"], tid)
            if p["rena"] >= PROGRAM_VARV or p["varv"] >= PROGRAM_MAX_VARV:
                return self.avsluta()
            return None
        if ren and not self.erbjudet and len(self.rena) >= ERBJUD_EFTER:
            self.erbjudet = True
            return self.b.mall("traning_erbjud")
        return None

    def avsluta(self):
        """Utvardering av programmet (efter varven eller i garaget). None utan program."""
        p, self.prog = self.prog, None
        if not p:
            return None
        n = p["sektor"] + 1
        if p["basta"] is None:
            return self.b.mall("traning_inga_rena", sektor=n)
        vinst = p["fore"] - p["basta"]
        print(f"  [traning] klar: sektor {n} basta {p['basta']:.3f} mot snitt "
              f"{p['fore']:.3f} fore ({vinst:+.3f})")
        if vinst >= BATTRE:
            text = self.b.mall("traning_klar_battre", sektor=n, tid=tiondelar(vinst))
            if p["basta"] <= p["mal"] + 0.0005:
                text = f"{text} {self.b.mall('traning_klar_mal')}"
            return text
        return self.b.mall("traning_klar_samma", sektor=n)

    def garage(self):
        return self.avsluta() if self.prog else None

    # ---------- Utveckling per bana ----------
    def spara_varv(self, v, lage):
        """Ett rent varv: passets basta i minnet. Time trial: en gang per pass sags det om
        passbastat ar tydligt snabbare an for nagra pass sedan."""
        minne = getattr(self.p, "minne", None)
        if not minne or v["tid"] <= 0 or v["ogiltig"] or v.get("incident") or v.get("pit"):
            return None
        if lage == "race" and not Historik.ren(v):
            return None
        ny_basta = minne.spara_pass(self.t.bana, lage, v["tid"])
        if lage != "tt" or not ny_basta or self.utv_sagd:
            return None
        u = self.utveckling(lage)
        if u and u["diff"] >= UTV_AUTO:
            self.utv_sagd = True
            print(f"  [utveckling] {u['diff']:.3f} s snabbare an for {u['n']} pass sedan")
            return self.b.mall("utveckling_tt_auto", tid=tiondelar(u["diff"]), n=u["n"])
        return None

    def utveckling(self, lage):
        """{'diff': sek snabbare (negativt = langsammare), 'n': pass sedan} eller None."""
        minne = getattr(self.p, "minne", None)
        if not minne:
            return None
        nu, forr = minne.pass_jamfor(self.t.bana, lage)
        if nu is None or len(forr) < UTV_MIN_PASS:
            return None
        n = min(UTV_TILLBAKA, len(forr))
        return {"diff": forr[-n] - nu, "n": n}

    def svar(self):
        """Svar pa "am I getting quicker here?"."""
        lage = "tt" if self.t.ar_tidskorning() else "race"
        u = self.utveckling(lage)
        if not u:
            return self.b.mall("utveckling_inget")
        vad = "sessions" if lage == "tt" else "races"
        tid = tiondelar(u["diff"])
        if not tid:
            return self.b.mall("utveckling_samma", n=u["n"], vad=vad)
        kod = "utveckling_snabbare" if u["diff"] > 0 else "utveckling_langsammare"
        return self.b.mall(kod, tid=tid, n=u["n"], vad=vad)
