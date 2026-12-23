# Telemetri - laser F1 25 UDP-format 2026 (EA:s specifikation
# "Data Output from F1 25: 2026 Season Pack", version 1.2, max 24 bilar).
#
# Alla struct-format, fältindex och paketstorlekar nedan ar kontrollerade mot
# specifikationen 2026-10-24 (se tests/test_telemetri.py som raknar om storlekarna).
#
# Varden fran SPELET lagras rakt av (enheter enligt specen).
# Varden som programmet RAKNAR UT sjalvt finns i funktioner markerade "beraknat".

import struct
import time

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

HEADER = struct.Struct("<HBBBBBQfIIBB")                      # 29 byte
LAP = struct.Struct("<IIHBHBHBHBfffBBBBBBBBBBBBBBBHHBfB")    # 57 byte per bil
SESSION_STABIL = 3.0   # version ap: sek efter forsta sessionspaketet innan regnvarningen
TELE = struct.Struct("<HfffBbHBBH4H4B4BB4f4B")                # 59 byte per bil
STATUS = struct.Struct("<BBBBBfffHHBBHBBBbfffBffffB")         # 59 byte per bil
DAMAGE = struct.Struct("<4f4B4B4B18B")                        # 46 byte per bil
SETUP = struct.Struct("<BBBBffffBBBBBBBBBffffBf")             # 50 byte per bil (paket 5)
TT_DATA = struct.Struct("<BHIIIIBBBBBB")                        # 25 byte (paket 14), tre st
TELE2 = struct.Struct("<BBHBBHBB")                            # 10 byte per bil
DELTAGARE = struct.Struct("<BHHHBBB32sBBHBB12s")              # 60 byte per bil
PROGNOS = struct.Struct("<BBBbbbbB")                          # 8 byte per prov
HISTORIK = struct.Struct("<IHBHBHBB")                         # 14 byte per varv (paket 11)
MAX_BILAR = 24

# Paketstorlekar enligt specen (anvands for att upptacka fel format)
STORLEK = {1: 926, 2: 1399, 3: 45, 4: 1470, 5: 1233, 6: 1448, 7: 1445, 10: 1133, 11: 1460,
           14: 104, 16: 269}
TIDSKORNING = 18     # session type: Time Trial

# Hur gammalt ett varde far vara innan det raknas som saknat (sekunder)
MAX_ALDER = 10.0

# Egen incident (beraknat): du har akt av eller star nastan still pa banan.
AV_BANAN = {3, 4, 5, 6, 7}   # m_surfaceType: sten, grus, lera, sand, gras (appendix i specen)
AV_HJUL = 3                  # minst sa manga hjul utanfor banan (tva hjul i graset ar vanligt)
STILLA_FART = 30             # km/h: under detta i racet (inte i depan) = snurrat/stannat
OMSTART_FALL_MS = 3000       # varvtiden sjonk minst sa mycket inom samma varv ...
OMSTART_START_MS = 3000      # ... till under detta: varvet startades om (time trial)
OMSTART_FLAGGA_MS = 4000     # sa lange efter en omstart galler inte spelets kvarliggande flagga
EGEN_FONSTER = 10            # sek: en gul flagga sa har lange efter en incident ar din egen

RACE = {15, 16, 17}
VADER_EN = {0: "clear skies", 1: "light cloud", 2: "overcast", 3: "light rain",
            4: "heavy rain", 5: "a storm"}
DACK_EN = {16: "soft", 17: "medium", 18: "hard", 7: "intermediate", 8: "wet"}
TORRA = (16, 17, 18)
VATA = (7, 8)
HJUL_EN = ["rear left", "rear right", "front left", "front right"]
FORARSTATUS = {0: "garage", 1: "snabbvarv", 2: "invarv", 3: "utvarv", 4: "pa banan"}
DELAR_EN = ["front left wing", "front right wing", "rear wing", "floor", "diffuser",
            "sidepod"]


# Straffraknare i LapData (specen v1.2): falt -> index i LAP
STRAFF_INDEX = {"straff_sek": 19, "varningar": 20, "cc_varningar": 21, "dt": 22, "sg": 23}
ANDRAS_RAKNARE = ("straff_sek",)      # for andra bilar foljs bara tidsstraffen


class Bil:
    __slots__ = ("sista_ms", "delta_fram_ms", "delta_ledare_ms", "distans", "pos",
                 "varv", "pit", "stopp", "ogiltig", "forarstatus", "resultat", "grid",
                 "straff_sek", "varningar", "cc_varningar", "dt", "sg", "avtjana",
                 "depa_aktiv", "depa_ms", "stopp_ms", "dacktyp", "dackalder", "overtake_aktiv",
                 "total")

    def __init__(self):
        self.sista_ms = self.delta_fram_ms = self.delta_ledare_ms = 0
        self.distans = 0.0
        self.pos = self.varv = self.pit = self.stopp = self.ogiltig = 0
        self.forarstatus = self.resultat = self.grid = 0
        self.straff_sek = self.varningar = self.cc_varningar = self.dt = self.sg = 0
        self.avtjana = 0
        self.depa_aktiv = self.depa_ms = self.stopp_ms = 0
        self.dacktyp = self.dackalder = None     # CarStatus (alla bilar)
        self.overtake_aktiv = None               # CarTelemetry2 (alla bilar)
        self.total = 0.0                         # m_totalDistance (m)


def _snygga_namn(ratt):
    namn = ratt.split(b"\0")[0].decode("utf-8", errors="replace").strip()
    if not namn or namn.lower() in ("player", "driver"):
        return None
    sista = namn.split()[-1]
    return sista.title() if sista.isupper() else sista


class Telemetri:
    def __init__(self):
        self.handelser = []
        self.fel_format = None
        self.nollstall()

    # ---------- Grund ----------
    def nollstall(self):
        self._vantar_malgang = False
        self.session_uid = None
        self.spelare = 0
        self.bilar = [Bil() for _ in range(MAX_BILAR)]
        self.namn = [None] * MAX_BILAR
        self.team = [None] * MAX_BILAR   # m_teamId (Participants)
        self.bana = -1             # m_trackId
        self.varvtid_ms = 0        # m_currentLapTimeInMS (du)
        self.sektor = 0            # m_sector: 0, 1, 2 (du)
        self.s1_ms = self.s2_ms = 0   # m_sector1/2TimeMSPart + MinutesPart (du, detta varv)
        self.broms = 0.0           # m_brake (0-1, du)
        self.gas = 0.0             # m_throttle (0-1, du)
        # Session (spelet)
        self.vader = None
        self.bantemp = None
        self.lufttemp = None
        self.varv_totalt = 0
        self.banlangd = 0
        self.sessionstyp = 0
        self.tid_kvar = None
        self.tittar = 0
        self.sc_status = 0
        self.prognos = []          # (minuter, vader, regn %) for aktuell sessionstyp
        self.pit_ideal = self.pit_senast = self.pit_ateranslut = 0
        self.depa_fart = 0         # m_pitSpeedLimit (km/h), 0 = okant
        # Spelarens bil (spelet)
        self.fart = 0
        self.ytor = (0, 0, 0, 0)   # m_surfaceType per hjul (BV, BH, FV, FH)
        self.innertemp = None      # m_tyresInnerTemperature [BV, BH, FV, FH] (C)
        self.yttemp = None         # m_tyresSurfaceTemperature
        self.bromstemp = None      # m_brakesTemperature
        self.bromsbalans = None    # m_frontBrakeBias (procent fram)
        self.dackskada = None      # m_tyresDamage [BV, BH, FV, FH] procent
        self.blasor = None         # m_tyreBlisters [BV, BH, FV, FH] procent
        self.setup = None          # din setup (paket 5): framvinge, bakvinge, diff ...
        self._setup_loggad = None
        self.ny_skada = None       # (del, procent) senaste del som skadats (minst +10)
        self.tt_session = None     # time trial: basta tid i sessionen (ms, spelet)
        # Version ap: forsta varvet ingenjoren sag (race laddat mitt i), ditt senaste straff
        # (brott enligt specen) och nar forsta sessionspaketet kom
        self.forsta_varv = None
        self.eget_brott = None
        self.session_start = None
        self.tt_pb = None          # time trial: ditt personbasta (ms, spelet)
        self.tt_pb_sektorer = None # time trial: PB-varvets sektorer (ms, spelet)
        self._spelar_varv = None   # dina avslutade varv enligt spelet: nr -> (ms, giltigt)
        self.dacktyp = None
        self.dackalder = None      # None = okant (0 ar ett riktigt varde: nya dack)
        self.bransle_varv = None   # MFD-vardet: + = marginal, - = for lite
        self.ers_energi = None     # m_ersStoreEnergy (Joule)
        self.ers_lage = None       # m_ersDeployMode: 0 none, 1 medium, 2 hotlap, 3 boost
        self.ers_skordat = None    # m_ersHarvestedThisLapMGUK + MGUH (Joule, detta varv)
        self.ers_grans = None      # m_ersHarvestedLimitPerLap (Joule)
        self.ers_anvant = None     # m_ersDeployedThisLap (Joule)
        self.ers_max = 0.0         # beraknat: hogsta energin sedan sessionen borjade
        self.ers_fel = None        # m_ersFault (CarDamage): 0 ok, 1 fel
        self.slitage = None        # [BV, BH, FV, FH] procent
        self.skador = None         # del -> procent
        self.overtake = None       # "active" / "available" / None (CarTelemetry2)
        self.overtake_avstand = 0  # m_overtakeActivationDistance (m), 0 = inte pa vag
        self.overtake_tillatet = None   # OVEN/OVDI: race control har slagit pa/av overtake
        self.fia_flagga = None     # spelets flagga for var bil (se _status)
        self.sektorer = {}         # bil -> senaste avslutade varvets sektorer (paket 11)
        # Nar varje pakettyp senast kom (for att upptacka gammal data)
        self.senast_paket = {}
        # Tider (beraknat av programmet)
        self.senast_data = 0.0
        self.sessionstid = -1.0
        self.sessionstid_andrad = 0.0
        self.senast_fart = 0.0
        self.malgang_tid = 0.0
        self.tidigare = {}
        self._nollstall_overgangar()

    def _nollstall_overgangar(self):
        """Allt som anvands for att upptacka forandringar mellan paket."""
        self.tidigare = {}
        self._forra_varv = None
        self._forra_pit = None         # None = forsta paketet i sessionen: ingen depahandelse
        self._forra_resultat = 0
        self._forra_forarstatus = None
        self._forra_distans = None
        self._flagga = False           # ledaren har tagit flaggan
        self._malgang_skickad = False
        self.startljus = False         # startljusen tands (STLG) men har inte slocknat an
        self.lampor_ute = False        # LGOT: loppet har startat
        self.lampor_ute_tid = 0.0
        self.formationsvarv = False    # F1 25 skickar LGOT (utan STLG) nar formationsvarvet borjar
        self._varv_ogiltig = self._varv_pit = self._varv_sc = False
        self._omstart_flagga = False   # version aj: spelets flagga efter en omstart vantas ut
        self._varv_incident = False    # beraknat: av banan / snurrat under varvet
        self._nasta_ogiltig = False    # spelet: "this and next lap invalidated"
        self._forra_varvtid = None     # m_currentLapTimeInMS i forra paketet (omstart av varv)
        self._forra_raknare = {}       # (bil, falt) -> senaste varde (straff och varningar)
        self.incident_tid = 0.0        # beraknat: senaste gang du var av banan eller stod still

    def _hand(self, typ, data=None):
        self.handelser.append((typ, data))

    def hamta_handelser(self):
        h, self.handelser = self.handelser, []
        return h

    def jag(self):
        return self.bilar[self.spelare] if self.spelare < MAX_BILAR else None

    def ar_race(self):
        return self.sessionstyp in RACE

    def farsk(self, pid, nu=None):
        """Beraknat: True om pakettypen kommit nyligen (annars ar vardena gamla)."""
        t = self.senast_paket.get(pid)
        return t is not None and (nu or time.time()) - t <= MAX_ALDER

    # ---------- Paket ----------
    def hantera(self, d):
        if len(d) < HEADER.size:
            return
        h = HEADER.unpack_from(d, 0)
        if h[0] != 2026:
            self.fel_format = h[0]
            return
        self.fel_format = None
        pid, nu = h[5], time.time()
        if pid in STORLEK and len(d) < STORLEK[pid]:
            return   # fel storlek, tolka inte
        if self.session_uid is not None and h[6] != self.session_uid and h[6] != 0:
            jag = self.jag()
            # Version an: ett race som byter session medan du kor (resultat 2) pa de tva
            # sista varven kan vara malgangen (loggen 2026-11-16 18:33: racet laddat mitt i,
            # ingen malgang). Nasta sessions forsta paket avgor. Loggen visar varfor.
            vantar = self._pa_sista_varvet() or bool(
                self.ar_race() and not self._malgang_skickad and jag and jag.resultat == 2
                and self.varv_totalt and jag.varv >= self.varv_totalt - 1)
            if self.ar_race() and jag:
                print(f"  [session] byte: varv {jag.varv} av {self.varv_totalt}, status "
                      f"{jag.resultat}, flagga {bool(self._flagga)}, vantar malgang {vantar}")
            fore = (self.bana, self.varv_totalt, self.sessionstyp)
            self.nollstall()
            self._vantar_malgang = vantar   # spelet byter session i samma stund som malgang
            if vantar:
                # Loggen 2026-11-04 21:29: racets data maste finnas kvar tills malgangen
                # sagts (berattelsen, minnet per bana). Samma bana och race tills spelets
                # nya sessionspaket kommer och skriver over vardena.
                self.bana, self.varv_totalt, self.sessionstyp = fore
            self._hand("ny_session", "vid_malgang" if vantar else None)
        self.session_uid = h[6]
        self.senast_data = nu
        if h[7] != self.sessionstid:
            self.sessionstid = h[7]
            self.sessionstid_andrad = nu
        self.spelare = h[10]
        if self.spelare >= MAX_BILAR:
            return
        f = self._lasare.get(pid)
        if f:
            try:
                f(self, d, nu)
                self.senast_paket[pid] = nu
            except struct.error:
                pass

    def sen_start(self):
        """Version ap: True om ingenjoren kom in mitt i ett race (forsta varvet han sag
        var 2 eller senare och ingen start). Det som hant fore det vet han inte."""
        return bool(self.ar_race() and self.forsta_varv and self.forsta_varv >= 2
                    and not self.lampor_ute)

    def _session(self, d, nu):
        if self.session_start is None:
            self.session_start = nu
        if d[29] != self.vader:
            print(f"  {time.strftime('%H:%M:%S')} [vader] spelet skickar {d[29]} "
                  f"({VADER_EN.get(d[29], 'okant')})")
        self.vader = d[29]
        self.bantemp = struct.unpack_from("<b", d, 30)[0]
        self.lufttemp = struct.unpack_from("<b", d, 31)[0]
        self.varv_totalt = d[32]
        self.banlangd = struct.unpack_from("<H", d, 33)[0]
        self.sessionstyp = d[35]
        self.bana = struct.unpack_from("<b", d, 36)[0]   # m_trackId (-1 = okand)
        self.tid_kvar = struct.unpack_from("<H", d, 38)[0]
        self.depa_fart = d[42]
        self.tittar = d[44]
        self.sc_status = d[153]
        prognos = []
        for i in range(min(d[155], 64)):
            styp, minuter, vader, _, _, _, _, regn = PROGNOS.unpack_from(d, 156 + i * 8)
            if styp == self.sessionstyp:
                prognos.append((minuter, vader, regn))
        self.prognos = sorted(prognos)
        self.pit_ideal, self.pit_senast, self.pit_ateranslut = d[682], d[683], d[684]
        if self.varv_totalt > 1 and self.pit_senast >= self.varv_totalt:
            # Version av: spelet kan ge ett senaste varv efter malet (loggen 2026-12-17
            # 19:49:00: "latest lap 22" i ett race pa 18 varv). Faltet lases som forut.
            self.pit_senast = self.varv_totalt - 1
        # Regnvarning (oforandrad logik)
        regn = max([r for m, v, r in prognos if 0 < m <= 15] or [0])
        # Version ap: spelets forsta sessionspaket kan visa fel vader (loggen 19:51:20:
        # "rain expected in 5 minutes", sekunden innan det borjade regna)
        stabil = nu - self.session_start >= SESSION_STABIL
        if regn >= 50 and self.vader < 3 and not self.tidigare.get("regn") and stabil:
            self._hand("situation", "rain_coming")
            self.tidigare["regn"] = True
        if regn < 30:
            self.tidigare["regn"] = False

    def _lap(self, d, nu):
        for i, f in enumerate(LAP.iter_unpack(d[29:29 + MAX_BILAR * LAP.size])):
            b = self.bilar[i]
            b.sista_ms = f[0]
            b.delta_fram_ms = f[6] + f[7] * 60000
            b.delta_ledare_ms = f[8] + f[9] * 60000
            b.distans = f[10]
            b.total = f[11]                    # m_totalDistance
            b.pos, b.varv, b.pit, b.stopp = f[13], f[14], f[15], f[16]
            b.ogiltig, b.grid, b.forarstatus, b.resultat = f[18], f[24], f[25], f[26]
            b.straff_sek, b.varningar, b.cc_varningar, b.dt, b.sg = f[19:24]
            b.avtjana = f[30]                  # m_pitStopShouldServePen
            b.depa_aktiv, b.depa_ms, b.stopp_ms = f[27], f[28], f[29]   # depatider
            if i == self.spelare:
                if self.forsta_varv is None and f[14]:
                    self.forsta_varv = f[14]
                self.varvtid_ms, self.sektor = f[1], f[17]
                self.s1_ms, self.s2_ms = f[2] + f[3] * 60000, f[4] + f[5] * 60000
            self._raknare(i, b)
        jag = self.jag()
        if self._vantar_malgang:           # forsta paketet efter sessionsbyte vid malgang
            self._vantar_malgang = False
            if jag.resultat == 3:
                self._malgang(nu)
            self._hand("session_klar")         # nu far racets data nollstallas
        if jag.resultat != self._forra_resultat:
            print(f"  {time.strftime('%H:%M:%S')} [status] resultatstatus "
                  f"{self._forra_resultat} -> {jag.resultat}")
        if jag.resultat == 3 and self._forra_resultat != 3:
            self.malgang_tid = nu
            if self._forra_resultat == 2:      # vi gick sjalva i mal just nu
                self._malgang(nu)
        elif jag.resultat in (4, 6, 7) and self._forra_resultat == 2:
            self._hand("utgang")               # brutit: did not finish / not classified / retired
        elif jag.resultat == 2 and self.ar_race() and self._over_mallinjen(jag):
            if self.varv_totalt and jag.varv > self.varv_totalt:
                self._malgang(nu)              # varvraknaren gick forbi sista varvet
            elif self._flagga:
                self._malgang(nu)              # forsta passagen efter ledarens flagga
        self._forra_resultat = jag.resultat
        self._forra_distans = jag.distans
        if getattr(self, "_omstart_flagga", False):
            if not jag.ogiltig or self.varvtid_ms is None or self.varvtid_ms > OMSTART_FLAGGA_MS:
                self._omstart_flagga = False   # spelet har nollstallt flaggan (eller tiden gatt)
        if not getattr(self, "_omstart_flagga", False):
            self._varv_ogiltig |= bool(jag.ogiltig)
        self._varv_pit |= jag.pit != 0
        self._varv_sc |= self.sc_status in (1, 2)
        if self._forra_pit is None:
            pass                               # loggen 2026-11-07: sessionen borjade i depan
        elif jag.pit != 0 and self._forra_pit == 0:
            self._hand("depa_in")
        elif jag.pit == 0 and self._forra_pit != 0:
            self._hand("depa_ut")
        self._forra_pit = jag.pit
        if jag.forarstatus != self._forra_forarstatus:
            print(f"  {time.strftime('%H:%M:%S')} [status] forarstatus "
                  f"{FORARSTATUS.get(self._forra_forarstatus, '?')} -> "
                  f"{FORARSTATUS.get(jag.forarstatus, '?')}")
            if jag.forarstatus == 0:
                self._hand("garage", True)         # in i garaget (radion ar da tyst)
            elif self._forra_forarstatus == 0:
                self._hand("garage", False)        # ut ur garaget
            self._forra_forarstatus = jag.forarstatus
        if self._forra_varv is None or jag.varv == 0:
            self._forra_varv = jag.varv
        elif jag.varv > self._forra_varv:
            self._hand("varv_klart", self._varv_data(jag))
            self._forra_varv = jag.varv
            self._varv_ogiltig = bool(jag.ogiltig) or self._nasta_ogiltig
            self._nasta_ogiltig = False
            self._varv_incident = False
            self._varv_pit = jag.pit != 0
            self._varv_sc = self.sc_status in (1, 2)
        elif jag.varv < self._forra_varv:
            self._hand("tillbaka", jag.varv)    # flashback over mallinjen
            self._forra_varv = jag.varv
            self._varv_ogiltig = bool(jag.ogiltig) or self._nasta_ogiltig
            self._nasta_ogiltig = False
            self._varv_incident = False
            self._varv_pit = jag.pit != 0
            self._varv_sc = self.sc_status in (1, 2)
        elif self._omstart(jag):
            # Version ai: time trial, "restart lap". Varvnumret ar detsamma men tiden borjar
            # om (loggen 2026-11-09: varv 9, 11 och 15). Det avbrutna forsokets flagga och
            # incident ska inte folja med (spelet sa sedan "giltigt").
            print(f"  {time.strftime('%H:%M:%S')} [varv] varv {jag.varv} startades om "
                  f"({self._forra_varvtid / 1000:.1f} s -> {self.varvtid_ms / 1000:.1f} s)")
            # Version aj: spelets flagga ligger ofta kvar en stund efter omstarten (loggen
            # 2026-11-12 21:24:01). Den galler forst nar spelet visat giltigt en gang.
            self._varv_ogiltig = False
            self._omstart_flagga = True
            self._nasta_ogiltig = False
            self._varv_incident = False
            self._hand("varv_omstart", jag.varv)
        self._forra_varvtid = self.varvtid_ms

    def _omstart(self, jag):
        """Beraknat: inte race, samma varv, och spelets varvtid borjade om fran noll."""
        f, ny = self._forra_varvtid, self.varvtid_ms
        if self.ar_race() or f is None or ny is None or jag.varv != self._forra_varv:
            return False
        return f - ny > OMSTART_FALL_MS and ny < OMSTART_START_MS

    def _raknare(self, i, b):
        """Okade straffsekunder/varningar. Forsta vardet i sessionen ger ingen handelse."""
        for falt in (STRAFF_INDEX if i == self.spelare else ANDRAS_RAKNARE):
            ny, nyckel = getattr(b, falt), (i, falt)
            forra = self._forra_raknare.get(nyckel)
            self._forra_raknare[nyckel] = ny
            if forra is not None and ny > forra:
                self._hand("straff_raknare", {"bil": i, "falt": falt, "fran": forra, "till": ny})

    def _pa_sista_varvet(self):
        """Beraknat: race, inte i mal an, och pa sista varvet (eller efter flaggan)."""
        jag = self.jag()
        return bool(self.ar_race() and not self._malgang_skickad and jag and jag.resultat == 2
                    and (self._flagga or (self.varv_totalt and jag.varv >= self.varv_totalt)))

    def _over_mallinjen(self, jag):
        """Beraknat: passerade vi mallinjen sedan forra paketet?"""
        if self._forra_varv is not None and jag.varv > self._forra_varv:
            return True
        f, lang = self._forra_distans, self.banlangd
        return bool(lang and f is not None and f > 0.8 * lang and 0 <= jag.distans < 0.2 * lang)

    def _malgang(self, nu):
        if not self._malgang_skickad:
            self._malgang_skickad = True
            self.malgang_tid = nu
            self._hand("malgang")

    def _varv_data(self, jag):
        fram, bak = self.fram(), self.bak()

        def stopp(info):                     # version aw: (depastopp, i depan) for den bilen
            return (self.bilar[info[0]].stopp, self.bilar[info[0]].pit) if info else None
        return {
            "fram_stopp": stopp(fram), "bak_stopp": stopp(bak),
            "nr": jag.varv - 1, "tid": jag.sista_ms / 1000, "ogiltig": self._varv_ogiltig,
            "incident": self._varv_incident,
            "pit": self._varv_pit, "sc": self._varv_sc, "pos": jag.pos,
            "slitage": max(self.slitage) if self.slitage else None,
            "dacktyp": self.dacktyp, "dackalder": self.dackalder,
            "bransle": self.bransle_varv,
            "fram": fram, "bak": bak, "stopp": jag.stopp,
            "sessionstid": self.sessionstid,
        }

    def _tele(self, d, nu):
        f = TELE.unpack_from(d, 29 + self.spelare * TELE.size)
        self.fart = f[0]
        self.gas, self.broms = f[1], f[3]    # m_throttle, m_brake
        self._styr(f[2])                     # m_steer (-1..1), version al: red mist
        self._korstil(f, nu)                 # version am: gas+broms, vaxling, motor, tryck
        self.ytor = f[27:31]                 # m_surfaceType[4]
        self.bromstemp = list(f[10:14])      # m_brakesTemperature[4]
        self.yttemp = list(f[14:18])         # m_tyresSurfaceTemperature[4]
        self.innertemp = list(f[18:22])      # m_tyresInnerTemperature[4]
        if self.fart > 10:
            self.senast_fart = nu
        self._incident_koll(nu)

    def _incident_koll(self, nu):
        """Beraknat: ar du av banan (minst AV_HJUL hjul) eller star nastan still i racet?"""
        jag = self.jag()
        if not jag or jag.pit or jag.resultat != 2:
            return
        if self.ar_race() and not self.start_gjord():
            return
        if not self.ar_race() and jag.forarstatus not in (1, 4):
            return                      # traning/kval/time trial: bara snabbvarv och pa banan
        av = sum(1 for y in self.ytor if y in AV_BANAN)
        startar = self.lampor_ute and nu - self.lampor_ute_tid < 15
        if av >= AV_HJUL or (self.fart < STILLA_FART and not startar and self.sc_status == 0):
            self.incident_tid = nu
            self._varv_incident = True

    STYR_STEG = 0.06        # version al: rattrorelse at andra hallet minst sa mycket = en
    STYR_FART = 80          # korrigering (bara over sa manga km/h)

    def _styr(self, s):
        """Version al: raknar rattkorrigeringar (riktningsbyten med minst STYR_STEG) per
        varv. Anvands bara for loggen (\"red mist\") tills granserna ar provade."""
        if not hasattr(self, "_styr_ref"):
            self._styr_ref, self._styr_rikt, self.styr_vandningar, self._styr_prov = s, 0, 0, 0
        if self.fart is None or self.fart < self.STYR_FART:
            self._styr_ref = s
            return
        self._styr_prov += 1
        d = s - self._styr_ref
        if self._styr_rikt >= 0 and d <= -self.STYR_STEG:
            if self._styr_rikt > 0:
                self.styr_vandningar += 1
            self._styr_rikt, self._styr_ref = -1, s
        elif self._styr_rikt <= 0 and d >= self.STYR_STEG:
            if self._styr_rikt < 0:
                self.styr_vandningar += 1
            self._styr_rikt, self._styr_ref = 1, s
        elif (self._styr_rikt > 0 and s > self._styr_ref) or (self._styr_rikt < 0 and s < self._styr_ref):
            self._styr_ref = s                # samma riktning, langre ut

    GAS_BROMS = 0.2         # version am: bada over sa mycket samtidigt = overlapp
    BEGRANSARE = 0.985      # varvtal over sa stor del av det hogsta sedda = pa begransaren

    def _korstil(self, f, nu):
        """Version am: mats per varv for loggen (gas och broms samtidigt, uppvaxlingar,
        begransaren, motortemperatur, dacktryck). Ingenjoren sager inget an."""
        k = self.__dict__.setdefault("_ks", {"overlapp": 0.0, "overlapp_platser": [],
                                             "uppv": [], "begr": 0.0, "motor": 0,
                                             "tryck": [], "rpm_max": 0, "forra": None})
        forra, k["forra"] = k["forra"], (nu, f[5], f[6])
        if self.fart is None or self.fart < 50 or forra is None:
            return
        dt = min(max(nu - forra[0], 0.0), 0.2)
        if f[1] > self.GAS_BROMS and f[3] > self.GAS_BROMS:
            jag = self.jag()
            if jag and (not k["overlapp_platser"] or
                        abs(jag.distans - k["overlapp_platser"][-1][0]) > 100):
                k["overlapp_platser"].append([jag.distans, 0.0])
            if k["overlapp_platser"]:
                k["overlapp_platser"][-1][1] += dt
            k["overlapp"] += dt
        k["rpm_max"] = max(k["rpm_max"], f[6])
        if f[5] > forra[1] >= 1:
            k["uppv"].append(forra[2])           # varvtalet nar du vaxlade upp
        if k["rpm_max"] and f[6] >= self.BEGRANSARE * k["rpm_max"]:
            k["begr"] += dt
        k["motor"] = max(k["motor"], f[22])
        k["tryck"].append(tuple(f[23:27]))
        del k["tryck"][:-400]

    def ta_korstil(self):
        """Matningarna sedan forra anropet (ett varv) och nollstall. None utan prover."""
        k = self.__dict__.get("_ks")
        if not k or not k["tryck"]:
            return None
        ut = dict(k, tryck=list(k["tryck"]), uppv=list(k["uppv"]),
                  overlapp_platser=list(k["overlapp_platser"]))
        k.update(overlapp=0.0, overlapp_platser=[], uppv=[], begr=0.0, motor=0, tryck=[])
        return ut

    def nollstall_varvmatning(self):
        """Version am: vid flashback borjar matningarna om (annars raknas varvet dubbelt)."""
        self.ta_korstil()
        self.ta_styr_vandningar()

    def ta_styr_vandningar(self):
        """Antalet sedan forra anropet (ett varv), None om inga prover."""
        if not getattr(self, "_styr_prov", 0):
            return None
        n, self.styr_vandningar, self._styr_prov = self.styr_vandningar, 0, 0
        return n

    def egen_incident(self, nu=None):
        """Beraknat: har du nyss varit av banan eller statt still (inom EGEN_FONSTER s)?"""
        return (nu or time.time()) - self.incident_tid <= EGEN_FONSTER

    def _status(self, d, nu):
        for i, b in enumerate(self.bilar):   # alla bilars dack (for rivalerna)
            o = 29 + i * STATUS.size
            b.dacktyp, b.dackalder = d[o + 26], d[o + 27]
        f = STATUS.unpack_from(d, 29 + self.spelare * STATUS.size)
        self.bromsbalans = f[3]      # m_frontBrakeBias
        self.bransle_varv = f[7]     # m_fuelRemainingLaps (vardet pa MFD)
        self.dacktyp = f[14]         # m_visualTyreCompound
        self.dackalder = f[15]       # m_tyresAgeLaps
        self.ers_energi = f[19]      # m_ersStoreEnergy
        self.ers_lage = f[20]        # m_ersDeployMode
        self.ers_skordat = f[21] + f[22]   # m_ersHarvestedThisLapMGUK + MGUH
        self.ers_grans = f[23]       # m_ersHarvestedLimitPerLap
        self.ers_anvant = f[24]      # m_ersDeployedThisLap
        self.ers_max = max(self.ers_max, f[19])
        flagga = f[16]               # m_vehicleFiaFlags: -1 okand, 0 ingen, 1 gron, 2 bla, 3 gul
        if flagga != self.fia_flagga:
            if flagga in (0, 1, 2, 3):
                self._hand("fia_flagga", (self.fia_flagga, flagga))
            self.fia_flagga = flagga

    def _damage(self, d, nu):
        f = DAMAGE.unpack_from(d, 29 + self.spelare * DAMAGE.size)
        self.slitage = list(f[0:4])
        self.dackskada = list(f[4:8])        # m_tyresDamage[4]
        self.blasor = list(f[12:16])         # m_tyreBlisters[4]
        self.skador = dict(zip(DELAR_EN + ["gearbox", "engine"],
                               list(f[16:22]) + [f[24], f[25]]))
        if f[23] and self.ers_fel == 0:      # m_ersFault: 0 -> 1
            self._hand("ers_fel")
        self.ers_fel = f[23]
        # Befintlig logik for slitage och skador
        slitage = max(f[0:4])
        for grans in (50, 70):
            nyckel = f"slitage_{grans}"
            if slitage >= grans and not self.tidigare.get(nyckel):
                self._hand("situation", "tyre_wear")
                self.tidigare[nyckel] = True
            if slitage < 10:
                self.tidigare[nyckel] = False
        for i, namn in enumerate(DELAR_EN):
            varde = f[16 + i]
            if namn in self.tidigare and varde >= self.tidigare[namn] + 10:
                self.ny_skada = (namn, varde)
                self._hand("situation", "damage")
            self.tidigare[namn] = varde

    def _setup(self, d, nu):
        f = SETUP.unpack_from(d, 29 + self.spelare * SETUP.size)
        self.setup = {"framvinge": f[0], "bakvinge": f[1], "diff_pa": f[2], "diff_av": f[3],
                      "fram_fjader": f[8], "bak_fjader": f[9], "fram_arb": f[10],
                      "bak_arb": f[11], "bromstryck": f[14], "bias": f[15],
                      # Version an: hela setupen (camber, toe, markfrigang, motorbroms, tryck)
                      "fram_camber": round(f[4], 2), "bak_camber": round(f[5], 2),
                      "fram_toe": round(f[6], 2), "bak_toe": round(f[7], 2),
                      "fram_hojd": f[12], "bak_hojd": f[13], "motorbroms": f[16],
                      "tryck_fram": round((f[19] + f[20]) / 2, 1),
                      "tryck_bak": round((f[17] + f[18]) / 2, 1)}
        # Version aj: alla installningar som visas. Forut saknades bromstryck och fjadring,
        # sa en andring av bara dem syntes inte i loggen (2026-11-12 21:16).
        nyckel = (self.session_uid,) + tuple(self.setup[k] for k in sorted(self.setup))
        if nyckel != self._setup_loggad:
            forra = getattr(self, "_setup_forra", None)
            self._setup_loggad = nyckel
            self._setup_forra = dict(self.setup)
            s = self.setup
            if forra and self.session_uid == getattr(self, "_setup_forra_uid", None):
                # Version ao: bara det som andrats, aven camber, toe, hojd, motorbroms, tryck
                # (loggen 21:53:28-41: samma rad 14 ganger)
                andrat = [f"{k} {forra[k]} -> {s[k]}" for k in sorted(s) if forra.get(k) != s[k]]
                print(f"  {time.strftime('%H:%M:%S')} [setup] " + ", ".join(andrat))
                return
            self._setup_forra_uid = self.session_uid
            print(f"  {time.strftime('%H:%M:%S')} [setup] vingar {s['framvinge']}/{s['bakvinge']}"
                  f", diff {s['diff_pa']}/{s['diff_av']} %, krangningshammare "
                  f"{s['fram_arb']}/{s['bak_arb']}, fjadring {s['fram_fjader']}/"
                  f"{s['bak_fjader']}, bias {s['bias']} %, bromstryck {s['bromstryck']} %")

    def _tidskorning(self, d, nu):
        """Time Trial (paket 14): basta tid i sessionen och personbasta, som spelet anger."""
        s = TT_DATA.unpack_from(d, 29)
        p = TT_DATA.unpack_from(d, 29 + TT_DATA.size)
        ny_session = s[2] if s[2] and s[11] else None
        if ny_session and self.tt_session and ny_session < self.tt_session:
            self._hand("nytt_sessionsbasta", (self.tt_session, ny_session))
        if ny_session:
            self.tt_session = ny_session
        pb = p[2] if p[2] and p[11] else None      # m_lapTimeInMS, m_valid
        if pb and p[3] and p[4] and p[5]:
            self.tt_pb_sektorer = (p[3], p[4], p[5])   # m_sector1/2/3TimeInMS
        if pb and self.tt_pb and pb < self.tt_pb:
            self._hand("nytt_pb", (self.tt_pb, pb))
        if pb:
            self.tt_pb = pb

    def ar_tidskorning(self):
        return self.sessionstyp == TIDSKORNING

    def _tele2(self, d, nu):
        for i, b in enumerate(self.bilar):   # m_overtakeActive for alla bilar (rivalerna)
            b.overtake_aktiv = d[29 + i * TELE2.size + 5]
        f = TELE2.unpack_from(d, 29 + self.spelare * TELE2.size)
        forra = self.overtake
        self.overtake = "active" if f[4] else ("available" if f[3] else None)
        self.overtake_avstand = f[5]         # m_overtakeActivationDistance
        if self.overtake != forra:
            self._hand("overtake", (forra, self.overtake))

    def _deltagare(self, d, nu):
        for i in range(MAX_BILAR):
            p = DELTAGARE.unpack_from(d, 30 + i * DELTAGARE.size)
            self.namn[i] = _snygga_namn(p[7])
            self.team[i] = p[3]                  # m_teamId

    def _event(self, d, nu):
        kod = d[29:33].decode("ascii", errors="replace")
        idx = self.spelare
        if kod == "BUTN":
            self._hand("knappar", struct.unpack_from("<I", d, 33)[0])
        elif kod == "SSTA":
            self._nollstall_overgangar()
            self._hand("ny_session")
        elif kod == "FLBK":
            # Flashback: m_flashbackFrameIdentifier (uint32) + m_flashbackSessionTime (float)
            self._hand("flashback", struct.unpack_from("<f", d, 37)[0])
        elif kod == "OVTK":
            if d[33] == idx:
                self._hand("situation", "position_gained")
            elif d[34] == idx:
                self._hand("situation", "position_lost")
        elif kod == "SCAR":
            typ, han = d[33], d[34]       # typ: 1 = SC, 2 = VSC. han: 0 ut, 1 pa vag in, 2 inne
            if typ == 1 and han == 0:
                self._hand("situation", "safety_car")
            elif typ == 1 and han == 1:
                self._hand("mall", "sc_in")
            elif typ == 2 and han == 0:
                self._hand("mall", "vsc")
            elif typ == 2 and han in (1, 2):
                self._hand("mall", "vsc_slut")
        elif kod == "STLG":
            if not self.startljus:
                print(f"  {time.strftime('%H:%M:%S')} [start] startljusen tands")
                self.startljus = True
                self._hand("startljus")
        elif kod == "LGOT" and not self.startljus and not self.lampor_ute:
            # Ingen STLG fore: formationsvarvet borjar (sag i F1 25), inte starten.
            print(f"  {time.strftime('%H:%M:%S')} [start] formationsvarvet borjar")
            self.formationsvarv = True
        elif kod == "LGOT":
            print(f"  {time.strftime('%H:%M:%S')} [start] lamporna ute")
            self.startljus = False
            self.lampor_ute, self.lampor_ute_tid = True, nu
            self.sessionstid_andrad = nu      # griden holl tiden still: den borjar ga nu
            self._hand("lampor_ute")
        elif kod == "PENA":
            # penaltyType, infringementType, vehicleIdx, otherVehicleIdx, time, lapNum,
            # placesGained (7 x uint8). 'time' ar oklart definierat i specen och sags aldrig.
            typ, brott, bil, annan, tid, varv, platser = d[33:40]
            jag = self.jag()
            if bil == idx:
                print(f"  {time.strftime('%H:%M:%S')} [straff] typ {typ} brott {brott} "
                      f"annan {annan} tid {tid} varv {varv} (programmets varv "
                      f"{jag.varv if jag else '?'}, {jag.distans if jag else 0:.0f} m, "
                      f"spelets flagga: {'ogiltigt' if jag and jag.ogiltig else 'giltigt'})")
            if bil == idx and typ in (10, 11, 12, 13, 14, 15) and self.ar_race():
                # Race: spelet strok varvet. Traning och time trial: spelets egen flagga for
                # pagaende varv (m_currentLapInvalid) avgor, se tavling (loggen 2026-11-07).
                self._varv_ogiltig = True
                if typ in (11, 13):
                    self._nasta_ogiltig = True
            if bil == idx and typ in (0, 1, 2, 4, 5):
                self.eget_brott = brott           # version ap: "why do I have a penalty?"
            self._hand("straff", {"typ": typ, "brott": brott, "bil": bil, "annan": annan,
                                  "tid": tid, "varv": varv, "platser": platser,
                                  "distans": jag.distans if jag else None})
        elif kod == "COLL":
            v1, v2, grad = d[33], d[34], d[35]    # severity: 0 lag, 1 medel, 2 hog
            if idx in (v1, v2):
                annan = v2 if v1 == idx else v1
                print(f"  {time.strftime('%H:%M:%S')} [kontakt] med bil {annan} grad {grad}")
                self._hand("kollision", {"annan": annan, "grad": grad})
        elif kod in ("DTSV", "SGSV") and d[33] == idx:
            self._hand("straff_avtjanat", "dt" if kod == "DTSV" else "sg")
        elif kod in ("OVEN", "OVDI"):
            self.overtake_tillatet = kod == "OVEN"
            print(f"  {time.strftime('%H:%M:%S')} [overtake] race control: "
                  f"{'pa' if kod == 'OVEN' else 'av'}")
            self._hand("overtake_lage", self.overtake_tillatet)
        elif kod == "RDFL":
            self._hand("situation", "red_flag")
        elif kod == "FTLP" and d[33] == idx:
            self._hand("situation", "fastest_lap")
        elif kod == "CHQF":
            # Specen: "The chequered flag has been waved" - galler ledaren, inte
            # nodvandigtvis oss. Var egen malgang kommer fran resultatstatus (se _lap).
            jag = self.jag()
            # Version aw: bara i race. I traning och kval kor du klart varvet
            if jag and jag.pos == 1 and jag.resultat == 2 and self.ar_race():
                self._malgang(nu)              # vi ar ledaren: flaggan ar var malgang
            else:
                self._flagga = True
                self._hand("flagga")

    def _historik(self, d, nu):
        """Session History (paket 11, en bil per paket). Sparar senaste avslutade varvets
        sektorer och bilens basta sektorer, i sekunder, som spelet anger dem."""
        bil, n = d[29], min(d[30], 100)
        if bil >= MAX_BILAR or n < 2:
            return                             # inget avslutat varv an
        def varv(nr):
            f = HISTORIK.unpack_from(d, 36 + (nr - 1) * HISTORIK.size)
            return f[0], (f[1] + f[2] * 60000, f[3] + f[4] * 60000, f[5] + f[6] * 60000), f[7]
        if bil == self.spelare:                # spelets egen giltighet for dina varv
            dina = {}
            for nr in range(1, n):
                ms, _, fl = varv(nr)
                if ms:
                    dina[nr] = (ms, bool(fl & 0x01))
            if dina != self._spelar_varv:
                self._spelar_varv = dina
                self._hand("varv_giltighet", dina)
        tid, sek, flaggor = varv(n - 1)        # m_numLaps raknar med det pagaende varvet
        if not tid or not all(sek):
            return
        basta = []
        for k in range(3):
            nr = d[33 + k]                     # m_bestSector1..3LapNum
            ms = varv(nr)[1][k] if 1 <= nr <= n - 1 else 0
            basta.append(ms / 1000 if ms else None)
        self.sektorer[bil] = {"varv": n - 1, "tid": tid / 1000, "s": tuple(x / 1000 for x in sek),
                              "giltig": flaggor & 0x0F == 0x0F,   # varvet och alla sektorer
                              "basta": tuple(basta) if all(basta) else None,
                              "basta_varv": tuple(d[33:36]), "basta_hela": d[32], "nu": nu}

    _lasare = {1: _session, 2: _lap, 3: _event, 4: _deltagare, 5: _setup, 6: _tele,
               7: _status, 10: _damage, 11: _historik, 14: _tidskorning, 16: _tele2}

    # ---------- Beraknat av programmet ----------
    def aktiv_korning(self, nu=None):
        """Beraknat: True nar vi kor och radion far anvandas."""
        nu = nu or time.time()
        jag = self.jag()
        if jag is None or self.tittar or nu - self.senast_data > 2:
            return False
        if (jag.resultat == 2 and self.ar_race() and not self.start_gjord()
                and (not self.formationsvarv or self.startljus)):
            return True                       # griden: F1 25 haller sessionstiden pa 0 till starten
                                              # (pa formationsvarvet gar tiden: vanlig pauskoll)
        if nu - self.sessionstid_andrad > 1.5:
            return False                      # pausat (sessionstiden star still)
        if jag.resultat == 3:
            return nu - self.malgang_tid < 25  # kort stund efter malgang
        if jag.resultat != 2:
            return False                      # inte aktiv
        if jag.forarstatus == 0:
            return False                      # i garaget
        if self.lampor_ute and nu - self.lampor_ute_tid < 15:
            return True                       # just startat: stod still pa griden nyss
        return nu - self.senast_fart < 15     # star still lange = inte kor

    def start_gjord(self):
        """Beraknat: har loppet startat? (Inte bara LGOT: man kan ga in mitt i ett lopp.)"""
        jag = self.jag()
        if self.lampor_ute or not self.ar_race() or jag is None:
            return True
        if self.startljus:
            return False
        if self.formationsvarv:
            return jag.varv >= 2                 # starten kommer med STLG/LGOT
        if jag.varv >= 2:
            return True
        return self.fart > 100 and self.sc_status != 3   # kor fort utan formationsvarv

    def i_depan(self):
        """Spelets depastatus: 1 = pa vag in, 2 = i depaomradet."""
        jag = self.jag()
        return bool(jag and jag.pit in (1, 2))

    def stallkamrat(self, i):
        """Spelets m_teamId: True om bil i kor for samma team som du."""
        mitt = self.team[self.spelare] if self.spelare < MAX_BILAR else None
        return (i is not None and i != self.spelare and mitt is not None
                and 0 <= i < MAX_BILAR and self.team[i] == mitt)

    def stallkamrat_idx(self):
        for i in range(MAX_BILAR):
            if self.stallkamrat(i) and self.bilar[i].resultat in (2, 3):
                return i
        return None

    def bil_pa_position(self, pos):
        for i, b in enumerate(self.bilar):
            if b.pos == pos and b.resultat in (2, 3):   # aktiv eller i mal
                return i
        return None

    def fram(self):
        """Spelets tidsavstand till bilen framfor: (index, sekunder) eller None."""
        jag = self.jag()
        if not jag or jag.pos <= 1 or jag.delta_fram_ms <= 0 or not self.farsk(2):
            return None
        i = self.bil_pa_position(jag.pos - 1)
        return None if i is None else (i, jag.delta_fram_ms / 1000)

    def bak(self):
        """Bilen bakoms eget avstand till oss: (index, sekunder) eller None."""
        jag = self.jag()
        if not jag or not jag.pos or not self.farsk(2):
            return None
        i = self.bil_pa_position(jag.pos + 1)
        if i is None or self.bilar[i].delta_fram_ms <= 0:
            return None
        return i, self.bilar[i].delta_fram_ms / 1000

    def varv_kvar(self):
        """Beraknat: varv kvar inklusive det pagaende."""
        jag = self.jag()
        if not self.ar_race() or not self.varv_totalt or not jag or not jag.varv:
            return None
        return max(self.varv_totalt - jag.varv + 1, 0)
