# Installningar for Race Engineer. Allt du kan stalla in finns har.

# ---------------- Rost ----------------
TEMPO = 1.20           # 1.0 = normal, lagre = snabbare, hogre = saktare (version ai: 1.08 -> 1.20)
NIVA_DB = 3.0          # starkare tal i radion, dB (0 = som forut). Topparna begransas.
PAUS_MENING = 0.25     # sekunder tystnad mellan meningarna (0 = ingen)
ROST = "en_GB-northern_english_male-medium.onnx"
TEMPO = 1.20
STALLCHEF_ROST = "en_GB-vctk-medium.onnx"
STALLCHEF_TALARE = 76
STALLCHEF_TEMPO = 1.1
VOLYM = 2.0            # anvands bara nar RADIO = False
RADIO = True           # teamradio-ljud (stalls in i radio_effekt.py)
TTS_TRADAR = 2         # processorkarnor rostsyntesen far anvanda (lagt = mindre risk for hack)
REPLIKBANK = "replikbank.xlsx"
LJUDCACHE = "ljudcache"   # mapp for sparade repliker (snabbare och mindre CPU)
CACHE_DAGAR = 30          # cachefiler som inte anvants pa sa manga dagar tas bort vid start

# ---------------- Telemetri ----------------
PORT = 20777

# ---------------- Push-to-talk ----------------
PTT_UDP_KNAPP = 1      # UDP Action-knapp (1-12) du mappat pa ratten. 0 = av
PTT_TANGENT = "F9"     # tangent for test (fungerar aven nar spelet har fokus). "" = av
PTT_LAGE = "hall"      # "hall" = hall nere medan du pratar
                       # "tryck" = tryck en gang, slutar sjalv nar du tystnar
MAX_TAL_SEK = 8        # langsta inspelning
VOSK_MODELL = "auto"   # "auto" = storsta modellen som finns bredvid programmet:
                       # vosk-model-en-us-0.22-lgraph om den finns, annars
                       # vosk-model-small-en-us-0.15. Eller ett mappnamn.
INSPELNINGAR = "inspelningar"   # mapp for dina radioanrop (WAV). "" = spara inga
MAX_INSPELNINGAR = 100          # bara de senaste sparas, aldre tas bort automatiskt
LOGGAR = "loggar"               # mapp for konsolloggen (en fil per start). "" = spara inga
MAX_LOGGAR = 20                 # bara de senaste sparas, aldre tas bort automatiskt
MIKROFON = None        # None = standard. Annars numret fran: python race_engineer.py --mikrofoner
MIN_SAKERHET = 0.55    # under detta ber ingenjoren dig upprepa (0-1)
MIN_SAKERHET_KOMMANDO = 0.70   # box, avbryt box, plan, tyst lage och "ja" pa box-fragor.
                               # Under detta, eller om ett ord var okant, fragar han igen.
ANVAND_GRAMMATIK = True   # True = kanner bara igen racefraser (sakrare). False = fri tolkning
FRI_TOLKNING = True       # nar fraserna inte racker: lyssna igen pa samma ljud utan fraslistan
                          # (bara for fragor och beskrivningar av bilen, aldrig kommandon)
FELHORNINGAR = True       # det som inte forstods sparas i loggar\felhorningar.txt (500 rader)

# ---------------- Regelbunden radio ----------------
TYSTNAD_MIN = 40       # sekunder, kortaste lugna paus
TYSTNAD_MAX = 50       # sekunder, langsta lugna paus (60 ar alltid ovre grans)
TYST_LAGE_MIN = 5      # "leave me alone" galler sa har manga minuter
SKAMT_ANDEL = 0.25     # andel av lugna stunder dar ett skamt ar tillatet

# Sekunder innan samma situation far kommenteras igen
PAUS = {
    "safety_car": 30, "red_flag": 30, "damage": 30, "rain_coming": 120,
    "position_gained": 15, "position_lost": 15, "tyre_wear": 60,
    "fastest_lap": 60, "idle_joke": 0, "vsc": 30, "vsc_slut": 20, "sc_in": 30,
}

# ---------------- Minne och coachning ----------------
MINNE = "minne"        # mapp for minnet per bana (sma JSON-filer). "" = inget minne
TT_DELTA = True        # time trial: delta mot PB efter sektor 1 och 2
KURVOR = "kurvor.json" # riktiga kurvnummer (skapas av hamta_kurvor.py). Saknas den: bromszoner

# ---------------- Stallorder ----------------
STALLORDER = True      # True = ingenjoren kan be dig slappa forbi stallkamraten / halla placeringarna

# ---------------- Ovrigt ----------------
RESURS_LOGG_SEK = 60   # hur ofta CPU/RAM skrivs ut. 0 = av
