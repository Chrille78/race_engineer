# Samtal - tolkar det du sager och svarar med verklig telemetri.
# Ingen AI: fasta monster (regex) som klarar vanliga variationer.
#
# All logik har kors i huvudtraden (race_engineer.py lamnar over det du sagt via en ko).

import difflib
import os
import random
import re
import shutil
import time

from dack import BALANS, BEHOVER_FAS, FAS, balans_typ, fas_typ
from rapporter import BANA_EN

VERSION = "2026-12-23 aw"   # visas vid start, sa att man ser om filen ar bytt

SVARS_PAUS = (0.5, 1.0)   # sek naturlig paus fore svaret (version am: forut 1.2-2.2, radio check tog 2,7 s)

# Fraser som taligenkanningen far kanna igen (amerikansk stavning, t.ex. "tires",
# eftersom Vosk-modellen ar amerikansk). Lagg garna till egna.
FRASER = [
    "how are my tires", "how are the tires", "tires", "tire wear", "how are the tires looking",
    "what's the gap ahead", "what is the gap ahead", "gap ahead", "gap to the car in front",
    "what's the gap", "who's in front", "who is in front of me",
    "who's behind me", "who is behind me", "gap behind", "what's the gap behind",
    "what's my position", "what's my current position", "what position am i", "position",
    "where am i",
    "how's my pace", "how is my pace", "pace", "what was my last lap", "lap time",
    "how am i doing",
    "what's the weather forecast", "what's the weather", "weather", "is rain coming",
    "forecast",
    "when should we pit", "when should we box", "when do we pit", "pit window",
    "should we box this lap", "should we box", "should i box", "should we pit",
    "can we make it to the end", "can we make it", "will the tires last",
    "how's the fuel", "fuel",
    "what's our strategy", "what's the plan", "strategy",
    "let's switch to plan a", "let's switch to plan b", "let's switch to plan c",
    "switch to plan a", "switch to plan b", "switch to plan c", "plan a", "plan b", "plan c",
    "box this lap", "box box", "box now", "i want to pit now", "i want to box",
    "i have to pit", "i need to pit", "we have to pit", "we need to pit",      # version au
    "i can't drive this car", "i can't drive this", "i can't drive it",      # version au
    "you didn't warn me", "you didn't tell me", "why didn't you warn me",    # version au
    "should i add more wing", "more wing", "less wing", "wing setting",        # version au
    "pit this lap", "box anyway", "pit anyway", "do it anyway",
    "cancel the box", "stay out", "no box",
    "leave me alone for a while", "leave me alone", "be quiet", "stop talking",
    "talk to me", "you can talk again", "radio check", "can you hear me",
    "how's the track", "how is the track", "track conditions", "what are the conditions",
    "what's the track temperature", "track temperature", "is the track wet", "how's the grip",
    "yes", "yeah", "yes please", "no", "negative", "no thanks", "good", "fine", "okay",
    "all good", "feels good", "not bad", "bad", "terrible", "not good", "they're gone",
    "no grip", "understeer", "oversteer", "the car feels good", "the car feels bad",
    "how many laps left", "how many laps to go", "laps to go",
    "gap to the leader", "how's the car", "any damage", "damage",
    # Tillagda efter forsta korningen med mikrofon
    "check tires", "check the tires", "check damage", "check for damage", "how is the car",
    "time to box", "is it time to box", "do you want me to box", "when do we box",
    "what's the pit window", "when's the pit window", "when's my window",
    "retire", "i want to retire", "retire the car", "let's retire",
    "check the wing", "how's the wing", "how's the front wing", "front wing", "wing damage",
    "copy", "copy that", "understood", "thanks",
    "gap to leader", "gap to front", "gap to the front", "gap behind me", "gap to car ahead",
    # Straff och varningar (fas 2)
    # Version ap: varfor straffet (loggen 19:56:32) och kodordet for konstigt ljud
    "why do i have a penalty", "why the penalty", "why did i get a penalty",
    "what was the penalty for", "why do i have a ten second penalty", "flag that", "flag this",
    "not my fault", "he hit me", "he ran into me", "i didn't do anything",   # version ar
    "any penalties", "do we have a penalty", "do we have any penalties", "penalty", "penalties",
    "how many warnings", "any warnings", "warnings", "track limits",
    "how many track limits warnings",
    # Fran loggen 2026-10-25
    "yes box", "yeah box", "yes box box", "what lap is it", "what lap are we on",
    "which lap is it", "lap", "current lap",
    # Sektorer (fas 2)
    "where am i losing time", "where am i slow", "sector times", "sectors", "which sector",
    "how are my sectors",
    # Dack och balans (fas 2 steg 3)
    "understeer on entry", "understeer mid corner", "understeer on exit", "oversteer on entry",
    "oversteer mid corner", "oversteer on exit", "the rear is loose", "rear is loose",
    "the rear is snapping", "the car won't turn", "no front grip", "no rear grip",
    "locking the fronts", "locking the rears", "locking up", "front lock up", "rear lock up",
    "wheel spin", "no traction", "on entry", "on exit", "mid corner", "entry", "exit", "apex",
    "tire temperatures", "tire temps", "brake temperatures", "brake temps",
    "what's the brake bias", "brake bias", "how long will the tires last",
    "how many laps on these tires", "how long do the tires last",
    # Rivaler (fas 2 steg 4)
    "what tires is he on", "what's he on", "what tires is the car ahead on",
    "what tires is the car behind on", "what tires are they on",
    # Fran time trial-loggen 2026-11-01
    "losing grip", "losing grip in the corners", "lost grip",
    # Version y: fran raceloggarna 2026-11-01
    "i spun out", "i spun", "spun out", "spin", "i had a spin", "say again", "repeat that",
    "come again", "lost grip in the rear end", "lost the rear", "the rear end is loose",
    "losing the rear", "retire the car",
    # Version z: skador (inspelningen 2026-11-02) och nya fragor
    "what's the damage", "how's the damage", "damage report",
    # ERS och overtake (fas 2 steg 7)
    "how's the battery", "battery", "battery level", "how much battery", "energy",
    "how much energy", "deploy mode", "what's the deploy mode",
    "overtake", "is overtake available", "can i use overtake", "do i have overtake",
    # Strategi (fas 2 steg 6)
    "how many stops", "how many more stops", "do we need to stop", "do we need to pit",
    "one stop or two",
    # Version aa: fran inspelningarna 2026-11-02 (19:07:38 och 19:12:21)
    "the car's okay so far", "car's okay so far", "the car is okay so far", "okay so far",
    "so far so good", "the car is okay", "the car is fine", "car's fine",
    "i didn't lose a place", "i didn't lose a position",
    # Version ab: inspelningen 21:08:20 ("car seems fine right now" hordes som "car brake now")
    "car seems fine", "the car seems fine", "car seems fine right now", "seems fine",
    "feels fine", "car feels fine", "fine right now", "seems okay", "the car seems okay",
    "car seems good", "seems good",
    # Version ac: inspelningen 21:17:43 ("what do you mean i don't understand")
    "what do you mean", "i don't understand", "what do you mean i don't understand",
    "i don't get it", "what does that mean",
    # Stallorder
    "team orders", "tell him to let me through", "tell him to let me by", "let me through",
    "can he let me through", "swap positions",
    # Version ad: berattelsen, lagen, virtuell placering, ikapp, malvarv
    "debrief", "how did the race go", "race summary",
    "push mode", "push now", "let's push", "save tyres", "tyre save", "save the tyres",
    "manage the tyres", "normal mode", "back to normal",
    "virtual position", "where will i be after the stops", "where are we after the stops",
    "can i catch him", "can we catch him", "will i catch him",
    "target lap", "ideal lap", "what's the target",
    # Version ag: loggarna 2026-11-07 och fri tolkning
    "the car feels slow", "car feels slow", "the car is slow", "no pace", "no speed",
    "slow on the straights", "slow in the corners", "on the straights", "in the corners",
    "straights", "corners", "top speed", "loose in the rear", "the rear is sliding",
    "the front is pushing", "the front is washing out", "the car doesn't turn",
    "brakes are hot", "brakes are overheating",
    "one setting at a time", "one change at a time", "just one change", "change one setting",
    "i just want to change one setting at a time",
    "confirm", "yes retire", "confirm retire",
    # version ah
    "i didn't say anything", "nothing", "never mind",
    "not now", "later", "ask me later", "give me a second", "hold on",
    "i don't understand",
    "the rear", "the front", "rear", "front", "entry", "exit", "on entry", "on exit",
    # version ai (loggarna 2026-11-09). "I don't know" laggs inte till: ordet "know"
    # gjorde "no" till "don't know" i tre inspelningar. "i don't now" forstas anda.
    "what", "again",
    "out", "in", "coming out", "going in", "out of the corner", "into the corner",
    "on the throttle", "on the brakes", "braking", "the power",
    "traction", "turn in",
    # version aj (loggen 2026-11-12): box och grip
    "i have to box", "i need to box", "have to box", "need to box", "we need to box",
    "box me", "box please", "i'm boxing", "boxing this lap", "i'm coming in",
    "need more grip", "more grip", "i need more grip", "grip", "not enough grip",
    "lack of grip", "no grip at all",
    # version ao
    "need more speed on the straights", "need more top speed", "need to get faster",
    "how can i go faster",
    # version as (loggarna 2026-12-03): andras straff och "what should I change"
    "does he get a penalty", "will he get a penalty", "did he get a penalty",
    "is he getting a penalty", "is he under investigation", "has he got a penalty",
    "what should i change", "what do you suggest", "what would you change",
    "what should we change",
    # version at: traningsprogram och utveckling
    "give me a focus run", "focus run", "training run", "what should i work on",
    "what should i focus on", "am i getting quicker", "am i getting faster", "am i improving",
    "how am i progressing",
    # version ak (loggen 2026-11-14 11:44: 'is again', 'is the car behind going on me')
    "is he gaining", "is he gaining on me", "is the car behind gaining",
    "is the car behind gaining on me", "is he catching me", "is he closing",
    "is he closing in", "am i pulling away", "is the gap coming down",
    "am i catching him", "are we catching him", "am i gaining", "am i gaining on him",
    "are we gaining", "is the gap growing",
] + [f"does {namn} get a penalty" for namn in (
    "norris", "leclerc", "hamilton", "russell", "antonelli", "alonso", "stroll", "sainz",
    "lawson", "lindblad", "hulkenberg", "bearman", "perez")
] + [f"{fraga} {namn}" for namn in (
    # bara namn som finns i Vosk-modellens ordlista (piastri, verstappen, albon, gasly,
    # ocon, hadjar, colapinto, bortoleto och bottas saknas dar och kan inte horas)
    "norris", "leclerc", "hamilton", "russell", "antonelli", "alonso", "stroll", "sainz",
    "lawson", "lindblad", "hulkenberg", "bearman", "perez")
     for fraga in ("where is", "gap to", "where's")]

# Ordningen spelar roll: forsta traffen vinner.
NAMN_ORD = ("norris", "leclerc", "hamilton", "russell", "antonelli", "alonso", "stroll", "sainz",
            "lawson", "lindblad", "hulkenberg", "bearman", "perez")
MONSTER = [
    ("forare_fraga", r"^(where is|where's|gap to) (" + "|".join(NAMN_ORD) + r")$"),
    # Version ar: protester (loggen 2026-11-29 11:25:13: "ran" blev "rain" -> vadret)
    ("protest", r"not my fault|didn'?t do anything|\bdid nothing\b|\b(he|they) (hit|punted)"
                r" me\b|\b(ran|run|rain|crashed|drove) into me\b|took me out"),
    # Version ap: kodordet for ett meddelande som lat konstigt (markeras i loggen)
    # Version au: bara ensamt, nagra smaord far finnas runt (loggen 2026-12-09 18:21:46:
    # "I can't drive this" horde som "can flag this" mitt i "I have to pit")
    ("markera", r"^((okay|ok|please|can you|could you) )*flag( (that|this|it)( one| message)?)?"
                r"( please)?$|^flagged$"),
    # Version au: klagomal pa en varning som inte kom (loggen 2026-12-09 17:55:29: "you didn't
    # warn me about Hadjar" blev "he let me by" och stallorder)
    ("ursakt_varning", r"(didn'?t|did not|never|you not) (warn|tell) me|no warning"
                       r"|why didn'?t you (warn|tell|say)"),
    # Version au: setupfraga om vingen, inte skada (loggen 2026-12-09 19:03:37: "should i ...
    # the wing ... setting ... grip" -> "No damage on our side")
    ("vinge_fraga", r"^(?!.*\b(damage|damaged|broken|hit|hurt)\b).*(\bwings?\b.*\b(grip|setting"
                    r"|settings|setup|angle|downforce)\b|\b(more|less|add|increase|reduce|lower"
                    r"|raise)\b.*\bwings?\b)"),
    # Version au: bilen gar inte att kora. Race: fraga om box. Time trial: vad gor bilen?
    ("kan_inte_kora", r"can'?t (drive|handle) (this|it|the car)|(car|it'?s|it is) undriv"
                      r"|can'?t keep (it|the car) on the (road|track)"),
    # Version as: straff for nagon annan (loggen 2026-12-03 18:48:30: "does where snapping
    # get a penalty" blev balans pa ordet "snapping"). Aldrig i, we, me, my, our.
    ("straff_annan", r"\b(does|did|will|is|has|was) (?!(i|we|me|my|our)\b)\w+( \w+)? "
                     r"(get|gets|getting|got|gonna get|going to get|have|had|be)\b"
                     r".*\b(penalt\w*|warning|investigat\w*|stewards?)"
                     r"|^(?!.*\b(i|me|my|we|us|our)\b)(.*\b(he|him|his|they|them)\b"
                     r".*\b(penalt\w*|investigat\w*)|.*\b(penalt\w*|investigat\w*)\b.*"
                     r"\b(for|on) (him|them)\b)"),
    # Version as: "what should I change?" (loggen 2026-12-03 19:07:01)
    ("setup_fraga", r"what (should|do|can|shall|would) (i|we|you) change"
                    r"|what (would|do) you (suggest|recommend)|what changes? (should|do)"
                    r"|any setup (advice|changes?|suggestions?)"),
    ("lage_push", r"push mode|push now|let'?s push|attack mode"),
    ("lage_spara", r"save (the )?tires|t[iy]re sav|manage the tires|look after the tires"),
    ("lage_normal", r"normal mode|back to normal"),
    ("radio_check", r"radio check|can you hear|do you hear|read me"),
    ("tyst", r"leave me alone|be quiet|quiet|stop talking|shut up|less talk"),
    ("prata", r"talk to me|you can talk|talk again|i'?m back|keep me (updated|posted)"),
    ("forstar_inte", r"(don'?t|do not|didn'?t|did not) understand|don'?t get it|what do you mean"
                     r"|what does that mean|again understand|^what is okay$"),   # version an
    ("upprepa", r"say (it |that )?again|repeat( that)?|come again|what did you say"
                r"|didn'?t (get|hear) (that|you)"
                # version ai: 'what' och 'again' ensamma (loggen 19:54:39 och 19:54:47)
                r"|^(the |sorry )?(what|again|sorry|pardon|what was that)$"),
    ("stallorder", r"team orders?|let me (through|by|pass)|swap positions"),
    ("berattelse", r"debrief|how did the race go|race summary"),
    # Version at: traningsprogram i time trial och utveckling per bana
    ("traning", r"focus run|training (run|program\w*)|practice (run|program\w*)"
                r"|what should (i|we) (work|focus) on|give me a (program\w*|drill|plan for)"),
    ("utveckling", r"(am i|are we) (getting )?(quicker|faster|improving|better)"
                   r"|my progress|how am i progressing|progress here"),
    ("virtuell", r"virtual position|where (will|would|are) (i|we) be after|after the stops"),
    ("ikapp", r"(can|will) (i|we) catch"),
    # Version ak: trenden. Bilen framfor: du (i, we) narmar dig. Annars bilen bakom.
    ("trend_fram", r"(am i|are we|i'?m) (gaining|catching|closing)|gaining on him"
                   r"|catching (him|up to him)|closing (in )?on him|is (he|the car ahead|"
                   r"the gap to the car ahead) (pulling|getting) away"),
    ("trend_bak", r"\bgaining\b|catching (me|us)|clos(ing|es) (in|on me|on us)|is he closing"
                  r"|going on me|getting closer|pulling away|gap (coming down|growing)"
                  r"|^is (he )?again$"),
    ("malvarv", r"target lap|ideal lap|what'?s the target"),
    ("en_andring", r"\bone (setting|change|thing)\b|change one|just one change"),
    ("langsam", r"(car|it)('?s| is| feels?) (slow|sluggish)|\bno (pace|speed)\b|top speed"
                 r"|slow (on|down|in|through) the (straights?|corners?)|^(slow|straights?)$"),
    ("balans", "|".join(m.pattern for _, m in BALANS)),
    ("spunnit", r"\bi spun\b|\bspun (out|around|it)\b|\bspin(ning)? out\b|^spin\b"
                r"|i'?ve spun|i had a spin"),
    ("bias", r"brake bias|\bbias\b"),
    ("dack_temp", r"(tires?|brakes?) temp|temp\w* (of|on) the (tires|brakes)"
                  r"|brakes? (are |is )?(hot|overheating|cooking)"),
    ("rival_dack", r"what tires (is|are) (he|they|the car)|what'?s he on|what is he on"
                   r"|tires (is|are) (he|they) on"),
    ("dack_kvar", r"how (long|many laps).*(tires|these|them|rubber)"
                  r"|how long (will|do|can) (the |these )?tires"),
    ("stopp_antal", r"how many (more )?(pit )?stops|(do|will) (we|i) need to (stop|pit|box)|one stop or two"
                    r"|\b(one|two|three)[ -]stop"),
    ("batteri", r"battery|\benergy\b|\bers\b|deploy|harvest"),
    ("overtake_fraga", r"overtake"),
    ("box_avbryt", r"(cancel|abort|forget) (the )?(box|stop|pit)|stay out|no box|not boxing"),
    ("box_anyway", r"(box|pit|do it) anyway|box regardless|i said box|confirm (the )?box"),
    ("pit_nar", r"when (should|do|shall|can|will|would) (we|i) (box|pit|stop)|window"
                r"|when.*(box|pit|stop)"),
    # Version an: "should I box or retire?" (loggen 19:38: "did i box are retire")
    ("box_fraga", r"(should|shall|do|must|did) (we|i) (box|pit|stop)|time to (box|pit)"
                  r"|box (or|are) retire"
                  r"|want me to (box|pit)"),
    ("box", r"box|pit (this|now|next)|want to (pit|stop)|coming in"
            r"|(have|need|got) to (pit|stop|come in)\b"),   # version au: "i have to pit"
    ("plan_byt", r"plan ([abc])\b"),
    ("strategi", r"strateg|what'?s the plan|what is the plan|which plan"),
    ("klara_slut", r"make it|to the end|to the finish|the flag|last until|will .* last"),
    ("bransle", r"fuel"),
    # Version an: inte "abort" (loggen 18:58: "talking about Lawson" hordes som "abort")
    ("retire", r"\bretir"),
    ("straff_varfor", r"\bwhy\b.*\b(penalt\w*|warning|seconds?)\b"
                      r"|\b(penalt\w*|warning|seconds?)\b.*\bwhy\b"
                      r"|what (was|is) the (penalty|warning) for"),     # version ap
    ("straff", r"penalt|warning|track limits|steward"),
    ("sektor", r"sector|losing time|where am i (slow|losing)|(need|want) to (get|go) (faster|quicker)"
               r"|how (can|do) i (get|go) (faster|quicker)"),            # version ao
    # Version ao: "need more speed on the straights" (loggen 20:46:36)
    ("raka_fart", r"(more|need|lack|no|missing) (\w+ )?speed on the straights?"
                  r"|slow on the straights?|(need|want) more top speed"),
    ("dack", r"\btyres?\b|\btires?\b|rubber|\bwear\b"),
    ("bak", r"behind|back of me|chasing|following"),
    ("ledare", r"leader"),
    ("fram", r"gap|ahead|in front|front of me|within (a|the|one) second"),   # version an
    ("position", r"position|where am i|what place|what p\b|\b(lose|lost|losing) (a |the )?place"),
    ("vilket_varv", r"(what|which|current) lap(?! ?time)|lap (is it|are we)|^lap$"),
    ("varv_kvar", r"laps? (left|to go|remaining)|how many laps|(is this|this is) the last lap"
                  r"|^last this lap$"),          # version an
    ("tempo", r"pace|lap ?time|last lap|how fast|how am i doing|how'?s it going"),
    ("bana", r"track|condition|temperature|\btemp|how'?s the grip|how is the grip|grip level"),
    ("vader", r"weather|rain|forecast|\bdry\b|\bwet\b"),
    ("skada", r"damage|the car (ok|okay|alright)|how'?s the car|how is the car|wing"),
]
MONSTER = [(namn, re.compile(m)) for namn, m in MONSTER]

# Kommandon som andrar nagot. De kraver hogre sakerhet, att inget i meningen var
# okant for taligenkanningen OCH att hela meningen ar en kand fras. Taligenkanningen
# kan annars gora "time to box" till "me to box" (sag i en riktig korning).
KOMMANDON = {"box", "box_anyway", "box_avbryt", "plan_byt", "tyst"}
# Kvittenser utan att ingenjoren fragat nagot: inget svar behovs.
KVITTENS = {"okay", "ok", "copy", "copy that", "understood", "roger", "thanks", "thank you",
            "yes", "yeah", "no", "good", "fine", "all good",
            # version ah: du sa inget (loggen 2026-11-07 20:24, "You're breaking up")
            "i didn't say anything", "i didn't say nothing", "nothing", "never mind",
            "nevermind", "forget it", "it was nothing",
            # version ai: "I don't know" utan pagaende fraga
            "i don't know", "don't know", "not sure", "no idea"}
# Fyllnadsord fore ett kommando: "okay stay out" ar ett lika tydligt kommando som "stay out"
FYLLORD = re.compile(r"^(okay|ok|copy|yeah|yes|right|alright|no|so)\s+")
SENARE = re.compile(r"\b(not now|later|ask me later|give me a (second|sec|moment|minute)"
                    r"|hold on|wait|one sec(ond)?|in a (second|minute|bit))\b")
SENARE_SEK = 60     # "ask me later": fragan kommer tillbaka efter sa manga sekunder
FLASHBACK_MINNE = 150   # sek: en fraga som hörts fore en flashback stalls inte igen (version ak)
RADIO_CHECK_PERSONLIG = 0.7   # version al: sa ofta ar radio check personlig (bana, minne ...)
KANN_EFTER_MIN = 50     # sek: "front or rear?" igen tidigast efter ett helt varv (version ak)
KANN_EFTER_MAX = 300    # sek: sedan glomms den
KOMMANDO_MAX_ORD = 10   # langre meningar ger aldrig kommandon (loggen 2026-11-07 21:19)
# "Ja" som leder till depastopp maste vara en av dessa, exakt.
JA_FRASER = {"yes", "yeah", "yes please", "yep", "affirmative", "do it", "box", "box box",
             "box this lap", "let's do it", "yes box", "yeah box", "yes box box",
             "confirm", "yes retire", "confirm retire"}
# Version au: "yes i want to box" var inget ja (loggen 2026-12-09 18:22:02, "You're breaking
# up"). Hela meningen maste fortfarande vara ett box-ja, inga andra ord.
JA_BOX = re.compile(r"((yes|yeah|yep|okay) )?((i )?(want|wanna|need)( to)? |let'?s |we )?"
                    r"box( it| now| this lap| please)?( box)*")

# Svar pa ingenjorens fragor. Kontrolleras i denna ordning.
SVAR_MONSTER = [
    ("bra", r"\bnot (too |that )?bad\b"),
    ("dalig", r"\b(more|need|needs|not enough|lack of|lacking) (\w+ )?grip\b|^(the )?grip$"
              r"|\b(bad|terrible|awful|horrible|gone|dead|struggling|no grip|sliding"
              r"|losing (the )?grip|lost (the )?grip"
              r"|understeer|oversteer|worse|not (good|great))\b"),
    ("bra", r"\b(good|fine|okay|ok|alright|all right|great|decent|happy|no problem)\b"),
    # Version an: "no box", "don't box", "out", "not retire" ... ar nej (loggen 18:28:32
    # "i'm no box", 18:58:59 "well I don't want to retire" blev ett ja)
    ("nej", r"^(no|nope|negative)\b|\b(stay out|not yet|keep going|no thanks|no box"
            r"|don'?t (box|change|retire|want)|not retire|not now)\b|^out$"),
    ("ja", r"^(yes|yeah|yep|affirm|affirmative|sure|please|do it|go|confirm)\b"
           r"|\b(let'?s do it|box)\b"),
    ("bada", r"\bboth\b|everywhere|all over|whole lap|all round|all around"),
    # Version ao: "both" hors som "go", "boat", "bot" (bara pa fragan om ingang/utgang)
    ("bada_in_ut", r"^(go|boat|bot|both of them|bowl)$"),
    ("senare", r"\b(not now|later|ask me later|give me a (second|sec|moment|minute)"
               r"|hold on|one sec(ond)?|in a (second|minute|bit))\b"),
    ("raka", r"\bstraights?\b|top speed|straight line|\bdrag\b"),
    ("kurvor", r"\bcorners?\b|\bturns?\b|cornering"),
    ("under", r"understeer|\bfront\b|push|wash"),
    ("over", r"oversteer|\brear\b|\bloose\b|back end|snap|\bthe back\b|^back$"),   # back: ar
    ("vet_inte", r"\b(i )?(don'?t|do not|dunno)( really)? (know|now|no)\b|\bnot sure\b"
                 r"|\bno idea\b|\bcan'?t (tell|say)\b|^dunno$"),   # version ai
] + [(namn, m.pattern) for namn, m in FAS] + [  # var i kurvan (svar pa "entry or exit?")
    # Version ai: bara som svar pa "entry or exit?" (loggen 19:26:42 'out are the corner')
    ("in", r"^(it'?s |on )?(in|into|going in)\b"),
    ("ut", r"\bout\b"),
]
SVAR_MONSTER = [(namn, re.compile(m)) for namn, m in SVAR_MONSTER]
# Version am: "never mind" / "forget it" var som helst i meningen (loggen 16:42:43: "the front
# wing now never mind" blev en skadefraga) och "I didn't say that" (16:42:36).
SLAPP = re.compile(r"\bnever ?mind\b|\bforget (it|that|about it)\b|\bfor get it\b"
                   r"|\bdon'?t worry about it\b")
ANGRA = re.compile(r"\b(didn'?t|did not|never) say that\b|\bnot what i (said|meant)\b"
                   r"|\bscrap that\b|\bthat'?s (wrong|not right)\b")
# Version am: problemord vager tyngre an "fine/good" (16:46:29: "I can't find the grip in the
# corner when I'm coming out" horde som "I can fine the grip" -> "Copy, good to hear.")
# Version an: pa fragor om box, ny vinge och att bryta: "no" eller "don't" var som helst
# ar ett nej (loggen 18:28:32 "i'm no box", 18:58:59 "well I don't want to retire")
NEKANDE = re.compile(r"\bno\b(?! (idea|problem))|\b(don'?t|not|never)\b"
                     r"(?! (really )?(know|sure|understand|get it|bad))")
# Version as: "entry and exit", "all corner" (hors "our corner") och "whole corner" ar ocksa
# "both" pa fragan om ingang/utgang (loggen 2026-12-03 18:46:15 och 18:48:58)
BADA_IN_UT = re.compile(r"^(go|boat|bot|both of them|bowl)$"
                        r"|\b(all|our|whole|hole|old) (the )?corners?\b"
                        r"|\b(entry|in|braking) (and|end|an|n|&) (on )?(the )?(exit|out)\b"
                        r"|\ball the way (through|round|around)\b")
NEKANDE_FRAGOR = {"fraga_vinge", "fraga_retire", "fraga_box_bekrafta", "fraga_box"}
PROBLEMORD = re.compile(r"\b(grip|coming out|getting out|limits?|losing|lost|sliding|slide"
                        r"|can'?t|cannot|struggl\w*|rear|front|snap\w*|spin\w*|lock\w*)\b")
# Version au: negation fore bra-ordet ("the car doesn't feel good", loggen 2026-12-09
# 19:11:02-19:11:14: tre ganger "Copy, good to hear")
NEGERAT_BRA = re.compile(r"\b(don'?t|doesn'?t|isn'?t|is not|not|never|ain'?t|didn'?t|wasn'?t"
                         r"|won'?t)(\s+\w+){0,2}\s+(good|fine|okay|ok|alright|all right|great"
                         r"|decent|happy)\b")
# Borjar meningen som en fraga ar det inte ett svar ("are the tires okay?").
FRAGEORD = re.compile(r"^(what|what's|whats|how|how's|hows|when|where|who|who's|which|is|are"
                      r"|can|could|should|shall|will|would|does|any)\b|^do (we|i|you)\b")
# Version ap
EKO_BIL = re.compile(r"^(how'?s|hows|how is) (the )?car( feeling| feel)?( is| it'?s| its)?\b")
SVAR_FORE = {"is", "are", "will", "was", "its", "it's", "it"}
BRA_DALIG = re.compile(r"\b(good|fine|okay|ok|alright|great|decent|bad|terrible|awful|horrible"
                       r"|worse|struggling)\b")
TAPP_REGN = re.compile(r"\b(rain\w*|wet|water|aquaplan\w*|spray|slippery|grip)\b")
TAPP_MISSTAG = re.compile(r"\b(spun|spin|off|mistake|lock\w*|traffic|wide|crash\w*|hit|slid\w*"
                          r"|grass|gravel|wall|contact|yellow|flashback)\b")
BALANS_MINNE = 60   # version ar: sek som fram/bak du sagt galler
BILKANSLA = re.compile(r"\bcorners?\b|\bgrip\b|coming out|\bexit\b|traction|\bentry\b")
BILAR_RUNT = {"trend_bak", "trend_fram", "bak", "fram", "ikapp", "virtuell", "ledare"}


def axel_i(t):
    """Version ar: "fram", "bak" eller None ur det du sa (rear och back = bak)."""
    bak, fram = re.search(r"\brears?\b|\bback\b", t), re.search(r"\bfronts?\b", t)
    if bak and not fram:
        return "bak"
    if fram and not bak:
        return "fram"
    return None


NEJ_BOX = re.compile(r"\b(no|not|don'?t|do not)( want to)? box(ing)?\b")
BALANS_FRAGOR = {"fraga_bil", "fraga_fas", "fraga_vad", "fraga_raka_kurvor",
                 "fraga_under_over", "fraga_in_ut", "fraga_fram_bak"}   # fragor som en beskrivning av bilen ersatter
MENADE_GRANS = 0.7  # likhet (0-1) for "Did you mean ...?" (loggen 2026-11-07: 0,6 gav fel gissningar)
FRAGA_EFTER_PTT = 8 # sek efter radioknappen: ingenjoren staller ingen ny fraga (ditt svar kommer)
RETIRE_TYST = 300   # sek efter att du brutit: inga fler fragor
FELHORNINGAR_MAX = 500   # rader i felhorningar.txt
MAX_OMFRAGOR = 2    # sa manga ganger fragan stalls om, sedan slapps den (version ai)
# Version aj: en mening som bara handlar om att boxa, men inte ar en kand fras ("me box",
# "the damage to box"). Den ger en bekraftelsefraga i stallet for "say again".
BOX_ORD = {"box", "i", "i'm", "im", "have", "has", "need", "needs", "to", "want", "wanna",
           "gotta", "got", "we", "let's", "lets", "me", "please", "now", "this", "lap", "in",
           "coming", "the", "damage", "damaged", "wing", "front", "okay", "ok", "yeah", "yes",
           "it", "for", "a", "new", "go", "going", "right", "so", "and", "car"}
# Version aj: "need more grip", "more grip on it", "grip" (loggen 19:55-20:00)
GREPP = re.compile(r"\b(more|need|needs|lack|lacking|not enough|missing|zero|losing|lost"
                   r"|no)\b.*\bgrip\b|^(the )?grip$|\bgrip\b.*\b(gone|missing|lacking)\b")
# Version aj: rattelse av balansen ("understeer not oversteer"): in/ut fran forra beskedet
RATTELSE = re.compile(r"\bnot\b|\bno\b|i mean|actually|wrong|instead|sorry")
RATTELSE_SEK = 90
SVAR_MIN_SAKERHET = 0.40   # kort svar pa en pagaende fraga godtas fran denna sakerhet
SVAR_MIN_ETT_ORD = 0.20    # version ao: ett giltigt ord ("exit" 0.33, loggen 22:32:25)
MISSFORSTAND_SEK = 60      # "I don't understand" sa lange efter ett svar
AMNE_EN = {"skada": "damage", "dack": "the tyres", "fram": "the gap ahead",
           "bak": "the car behind", "position": "your position", "tempo": "your lap times",
           "bana": "the track", "vader": "the weather", "straff": "penalties",
           "sektor": "your sectors", "batteri": "the battery", "bransle": "fuel",
           "strategi": "strategy", "pit_nar": "the pit window", "box_fraga": "boxing",
           "varv_kvar": "laps left", "ledare": "the leader", "dack_temp": "temperatures",
           "bias": "brake bias", "malvarv": "the target lap", "langsam": "pace",
           "spunnit": "the spin", "dack_kvar": "tyre life", "vilket_varv": "the lap count",
           "klara_slut": "making it to the end", "stopp_antal": "stops",
           "overtake_fraga": "overtake", "rival_dack": "his tyres",
           "trend_bak": "the car behind", "trend_fram": "the gap ahead",
           "straff_annan": "his penalty", "setup_fraga": "the setup"}
# "I don't know" pa en fraga (version ai). Vosk hor ibland "i don't now" / "i don't no".
VET_INTE = dict(SVAR_MONSTER)["vet_inte"]


# Fri tolkning med nyckelord (version ag): nar ingen fras kandes igen far nagra ord i
# meningen racka. Bara fragor och beskrivningar av bilen, aldrig kommandon (box, retire ...).
# (kanonisk fras, [ordgrupper]) - minst ett ord ur varje grupp maste finnas i meningen.
NYCKELORD = [
    ("oversteer", [{"rear", "back", "backend", "tail"},
                   {"loose", "sliding", "slides", "slide", "snap", "snapping", "snaps", "stepping",
                    "steps", "nervous", "unstable", "light", "twitchy", "kicking", "rotating",
                    "losing", "lost", "lose"}]),
    ("understeer", [{"front", "nose"},
                    {"pushing", "push", "washing", "wash", "sliding", "plowing", "ploughing",
                     "bite", "grip"}]),
    ("understeer", [{"won't", "doesn't", "wont", "doesnt", "not"}, {"turn", "turning", "rotate"}]),
    ("the car feels slow", [{"slow", "sluggish", "draggy"},
                            {"car", "feels", "feel", "it", "it's", "we're", "i'm", "straights",
                             "straight", "corners", "corner"}]),
    ("brake temperatures", [{"brake", "brakes"},
                            {"hot", "temperature", "temperatures", "temp", "temps", "cooking",
                             "overheating", "fade", "fading", "glowing"}]),
]
# Avsikter som far komma fran nyckelord eller fri tolkning (aldrig kommandon)
FRI_AVSIKTER_FORBJUDNA = {"box", "box_anyway", "box_avbryt", "plan_byt", "tyst", "retire",
                          "lage_push", "lage_spara", "lage_normal", "stallorder"}
FORARE_AVSIKTER = {None, "fram", "bak", "position", "ledare", "tempo", "forare_fraga"}   # namn gar fore dessa
FORARE_ORD = re.compile(r"\b(where|where's|gap|far|about|position|behind|ahead|front|doing"
                        r"|is|catch)\b")


def ord_i(text):
    return {w.strip(".,?!") for w in normal(text).split()}


def forstar(text):
    """Beraknat: kanner samtalet igen meningen (en fras, ett svar, nyckelord)? Anvands av
    taligenkanningen: annars provas en fri tolkning av samma ljud (version ag)."""
    t = normal(text or "")
    if not t:
        return False
    return bool(tolka(t)[0] or t in KVITTENS or nyckelord(t)
                or any(m.search(t) for _, m in SVAR_MONSTER))


def nyckelord(text):
    """Kanonisk fras om nyckelorden passar, annars None (beraknat, ingen AI)."""
    w = ord_i(text)
    for kanon, grupper in NYCKELORD:
        if all(w & g for g in grupper):
            return kanon
    return None
FRAGA_SEK = 30      # sa lange ingenjoren vantar pa ditt svar (raknat fran nar fragan hordes)
EKO_SEK = 12        # version at: sa lange en ingenjorsreplik kan horas som eko i mikrofonen
FRAGA_TYST = 6      # sek efter en hord fraga da bara kritiskt far borja (du ska hinna svara)


def normal(text):
    t = " ".join(text.lower().replace("tyres", "tires").split())
    return re.sub(r"\bbox( box)+\b", "box box", t)     # version aj: "box box box box ..."


def tolka(text):
    t = normal(text)
    for namn, m in MONSTER:
        traff = m.search(t)
        if traff:
            return namn, traff
    return None, None


KOMMANDO_FRASER = {normal(f) for f in FRASER if tolka(f)[0] in KOMMANDON}
# Kommandon som aldrig gissas fram via "did you mean"
INTE_GISSA = KOMMANDON | {"retire", "upprepa", "forstar_inte"}   # version ak: "Say again, was that say again?"
# Fraser som taligenkanningens andra forsok far foresla ("Did you mean ...?")
GISSNINGSBARA = {normal(f) for f in FRASER if tolka(f)[0] and tolka(f)[0] not in INTE_GISSA}
# Version au: foreslas inte i time trial ("Did you mean what's he on?", loggen 2026-12-09 18:55:41)
INTE_I_TT = {"rival_dack", "box_fraga", "pit_nar", "strategi", "ledare", "position",
             "klara_slut", "stopp_antal", "overtake_fraga", "stallorder", "straff_annan"}
# Fragor som bara finns i race. De foreslas inte i traning, kval eller time trial.
BARA_RACE = {"stopp_antal", "ikapp", "overtake_fraga", "virtuell", "stallorder", "retire",
             "trend_bak", "trend_fram", "straff_annan"}


class Samtal:
    min_sakerhet = 0.55
    min_sakerhet_kommando = 0.70

    def __init__(self, tele, hist, bank, rapp, radio, tyst_minuter):
        self.t, self.h, self.b, self.r, self.radio = tele, hist, bank, rapp, radio
        self.tyst_minuter = tyst_minuter
        self.felhorningar = None           # fil for det som inte forstods (satts av race_engineer)
        self.bil_kommentar_tid = -1e9      # senast du sa nagot om bilen (balans, synpunkt ...)
        self.senare = None                 # (kod, svar, tid): "ask me later"
        self.dack = self.rivaler = None    # satts av Radioplan
        self.energi = self.strategi = self.stallorder = None
        self.radioplan = None              # satts av Radioplan
        self._gen = 0
        self.nollstall()

    def nollstall(self):
        self._gen += 1             # gamla radio-aterkopplingar galler inte langre
        self.plan = "A"
        self.plan_varv = None      # None = du har inte valt plan i den har sessionen
        self.plan_historik = []    # (sessionstid, plan)
        self.beslut = []           # (tid, varv, beskrivning, sessionstid)
        self.box_varv = None       # varvet vi ska stanna pa
        self.box_sessionstid = None
        self.box_paminnt = False
        self.avradde_tid = 0.0
        self.fraga = None          # fragan ingenjoren vantar svar pa (har hörts)
        self.fraga_koad = None     # fragan ligger i radiokon men har inte hörts an
        self.box_bekraftas = False # en box-bekraftelse vantar pa att sagas
        self.retire_tid = 0.0      # nar du senast sa att du vill bryta
        self._efter_svar = []      # funktion(spelad) som kors nar nasta svar spelats/slangts
        self._svar_villkor = None  # nasta svar galler bara om detta fortfarande ar sant
        self._senaste_balans = None   # (tid, typ, fas): for rattelser (version aj)
        self._balans_axel = None      # (tid, typ): fram/bak du sagt (version ar)
        self._senast_svar = None      # (tid, avsikt): for "I don't understand" (version aj)
        self._senaste_text = ""
        self._fragat = {}             # kod -> nar fragan senast hördes (version ak, flashback)
        self._fb_tid = -1e9           # senaste flashback
        self.kann_efter = None        # (tid, varv): "I don't know" -> ett varv till (version ak)

    def bunden(self, f):
        """Kor f bara om ingen nollstallning/flashback skett sedan."""
        gen = self._gen

        def kor(*a):
            if gen == self._gen:
                return f(*a)
        return kor

    def _varv(self):
        jag = self.t.jag()
        return jag.varv if jag else 0

    def _minns(self, text):
        if text.startswith(("balans", "synpunkt", "bilen", "langsam", "svar pa fraga_bil",
                            "svar pa fraga_raka", "svar pa fraga_under")):
            self.bil_kommentar_tid = time.time()
        self._minns_logg(text)

    def _minns_logg(self, text):
        self.beslut.append((time.time(), self._varv(), text, self.t.sessionstid))
        print(f"  [beslut] varv {self._varv()}: {text}")

    # ---------- In ----------
    def hantera(self, text, sakerhet=1.0, sek=1.0, okanda=0, gissning=None, fri=None,
                tyst=False):
        text = (text or "").strip()
        fri = (fri or "").strip() or None
        self._senaste_text = normal(text or fri or "")
        klar = getattr(self.radio, "tolkning_klar", None)
        if klar:
            klar()                            # svarsfonstret behover inte vanta langre
        # Du har pratat: ingenjorens fragor som inte hörts an ar inaktuella (loggen 2026-11-07:
        # "Shall we change the front wing?" kom efter att du sagt retire).
        self.radio.kasta_amne("fraga")
        if self._eko(text or fri or "", sakerhet if text else 0.0):
            # Version at: du kor med hogtalare och mikrofonen horde ingenjoren sjalv (loggen
            # 2026-12-05 19:19:30 'keep an eye' fyra sekunder efter "keep an eye on it")
            print(f"  [du] '{text or fri}' ar ingenjorens egna ord (eko), inget svar")
            return
        if not text:
            if tyst:
                # Version aw: micken ar avstangd eller fel (loggen 2026-12-22 20:33: tre "say
                # again" fast det var helt tyst)
                print(f"  [du] (helt tyst, {sek:.1f} s)")
                if sek > 1.0:
                    self._svara(self.b.mall("svar_mick_tyst"))
                return
            print(f"  [du] (inget kandes igen, {sek:.1f} s)")
            if fri and self.fraga and self._svar_pa_fraga(fri, False):
                print(f"  [du] fri tolkning som svar: '{fri}'")
                return                        # t.ex. "both" (finns inte i fraslistan)
            if fri and self._fri_tolkning(fri, text):
                return
            if (gissning and normal(gissning) in GISSNINGSBARA
                    and self._passar(tolka(gissning)[0])):
                self._felhorning(text, fri, sakerhet, f"menade du '{gissning}'?")
                self._fraga_menade(gissning)       # andra forsoket hittade en kand fras
            elif sek > 1.0:
                self._felhorning(text, fri, sakerhet, "inget kandes igen")
                self._svara(self.b.mall("svar_otydlig"))
            return
        grans = SVAR_MIN_ETT_ORD if len(normal(text).split()) == 1 else SVAR_MIN_SAKERHET
        if (self.min_sakerhet > sakerhet >= grans and self.fraga
                and self.fraga["kod"] not in NEKANDE_FRAGOR
                and len(normal(text).split()) <= 3 and self._svar_pa_fraga(text, False)):
            # Version aj: kort svar pa hans egen fraga ('throttle' 0.50, loggen 21:19:04)
            print(f"  [du] '{text}' ({sakerhet:.2f}) godtogs som kort svar pa fragan")
            return
        if sakerhet < self.min_sakerhet:
            print(f"  [du] '{text}' (osaker {sakerhet:.2f})")
            if fri and self._fri_tolkning(fri, text):
                return
            self._felhorning(text, fri, sakerhet, "osaker")
            self._svara(self.b.mall("svar_otydlig"))
            return
        sakert_kommando = sakerhet >= self.min_sakerhet_kommando and not okanda
        t_norm = normal(text)
        if SLAPP.search(t_norm) and (self.fraga or t_norm not in KVITTENS):
            # Version am: slapp det, aven mitt i en fraga
            self.fraga = None
            print(f"  [du] '{text}' -> slapp det")
            self._svara(self.b.mall("svar_slapp"))
            return
        if tolka(t_norm)[0] == "markera":
            # Version ap: kodordet ar aldrig ett svar, en vantande fraga ligger kvar
            print(f"  [du] '{text}' -> markera")
            self._svara(self._markera(None))
            return
        if ANGRA.search(t_norm):
            self._angra(text)
            return
        if self._balans_tar_over(text):
            return
        if self._svar_pa_fraga(text, sakert_kommando):
            return
        if self.fraga and self.fraga["kod"] == "fraga_menade":
            self.fraga = None                 # du sa nagot annat: gissningen ar inaktuell
        namn, traff = tolka(text)
        forare = self._forare_i(text, namn)
        if forare is not None:
            print(f"  [du] '{text}' -> forare {self.t.namn[forare]} ({sakerhet:.2f})")
            self._svara(self.r.forare(forare) or self.b.mall("svar_ingen_data"))
            return
        print(f"  [du] '{text}' -> {namn or 'okand'} ({sakerhet:.2f})")
        if not namn:
            if normal(text) in KVITTENS:
                print("  [du] kvittens, inget svar behovs")
                return
            if GREPP.search(normal(text)):
                print(f"  [du] '{text}' -> grepp")
                self._minns("synpunkt: grepp")
                self._svara(self.grepp_svar())
                return
            synpunkt = self._synpunkt(text)
            if synpunkt:
                self._minns(f"synpunkt: {synpunkt}")
                self._svara(self.dalig_svar() if synpunkt == "dalig"
                            else self.b.mall("svar_noterat_bra"))
                return
            if self._fri_tolkning(text, text, kalla="nyckelord"):
                return
            if fri and self.fraga and self._svar_pa_fraga(fri, False):
                # Version ai: den fria tolkningen ar ett svar pa fragan ("i don't know")
                print(f"  [du] fri tolkning som svar: '{fri}'")
                self._felhorning(text, fri, sakerhet, f"forstod via fri tolkning: svar")
                return
            if fri and self._fri_tolkning(fri, text):
                return
            if self.fraga and self.fraga["kod"] != "fraga_menade" and self.fraga.get("text"):
                # Version ah: en pagaende fraga ersatts aldrig av "Did you mean"
                self._felhorning(text, fri, sakerhet, f"okand under {self.fraga['kod']}")
                self._stall_om(text)
                return
            menade = self._menade(text)
            if menade:
                print(f"  [du] '{text}' -> menade du '{menade}'?")
                self._felhorning(text, fri, sakerhet, f"menade du '{menade}'?")
                self._fraga_menade(menade)
                return
            self._felhorning(text, fri, sakerhet, "okand")
            self._svara(self.b.mall("svar_okand"))
            return
        if namn in KOMMANDON | {"retire"} and len(normal(text).split()) > KOMMANDO_MAX_ORD:
            print("  [du] lang och rorig mening: inget kommando")
            self._felhorning(text, fri, sakerhet, f"lang mening, inget kommando ({namn})")
            self._svara(self.b.mall("svar_okand"))
            return
        if namn == "retire" and not self.t.ar_race():
            print("  [du] retire finns bara i race")
            self._svara(self.b.mall("svar_okand"))
            return
        if namn in ("box", "box_anyway", "box_avbryt") and self.t.ar_tidskorning():
            # Version au: inga depastopp i time trial (loggen 2026-12-09 19:10:51: "are rear
            # the can pit this car" -> box -> "Missed that, say again")
            print("  [du] box finns inte i time trial")
            if fri and self._fri_tolkning(fri, text):
                return
            self._felhorning(text, fri, sakerhet, "box i time trial")
            self._svara(self.b.mall("svar_okand"))
            return
        if namn in KOMMANDON and (not sakert_kommando
                                  or FYLLORD.sub("", normal(text)) not in KOMMANDO_FRASER):
            if namn == "box" and self.box_varv is not None:
                # Version au: stoppet ar redan bestamt, ingen fraga (loggen 2026-12-09
                # 18:22:29: "yes want box" -> "Confirm, box this lap?")
                print("  [du] box, och stoppet ar redan bestamt")
                self._svara(self.b.mall("svar_box_redan"))
                return
            if (namn == "box" and sakerhet >= self.min_sakerhet_kommando
                    and set(normal(text).split()) <= BOX_ORD):
                # Version aj: 'me box', 'the damage to box' (loggen 20:11): fraga i stallet
                # for "say again" fem ganger. Inget stopp utan ett tydligt ja.
                print("  [du] box, men inte en kand fras: ber om bekraftelse")
                self._svara(self.foljdfraga("fraga_box_bekrafta", {
                    "ja": lambda: self._box(None),
                    "nej": lambda: self.b.mall("svar_stanna_ute")}))
                return
            print("  [du] kommandot ar for osakert, ber om upprepning")
            self._svara(self.b.mall("svar_otydlig"))
            return
        if (namn in KOMMANDON or namn == "retire") and fri and tolka(fri)[0] != namn:
            # Version ao: fraslistan sager ett kommando men den fria tolkningen hor nagot
            # annat ("talk to box lawson" / fritt "keep talking about lawson"): fraga igen
            print(f"  [du] '{text}' -> {namn}, men fritt '{fri}': fragar igen")
            self._svara(self.b.mall("svar_otydlig"))
            return
        if namn not in ("forstar_inte", "upprepa"):
            self._senast_svar = (time.time(), namn)
        self._sakert = sakert_kommando
        if namn.startswith("trend_") and BILKANSLA.search(normal(text)):
            # Version ar: "gaining ... coming out of corners" handlar om bilen, inte om
            # bilen bakom (loggen 2026-11-29 11:34:42)
            print(f"  [du] '{text}' -> {namn}, men meningen handlar om bilen")
            self._svara(self.dalig_svar())
            return
        if namn in BILAR_RUNT and self.t.ar_tidskorning():
            self._svara(self.b.mall("svar_tt_ensam"))   # version ar: inga bilar i time trial
            return
        svar = getattr(self, "_" + namn)(traff)
        self._svara(svar or self.b.mall("svar_ingen_data"))

    def _eko(self, hort, sakerhet=0.0):
        """Version at: True om det som hordes bara ar en bit av nagot ingenjoren sagt de
        senaste EKO_SEK sekunderna (hogtalarna hors i mikrofonen). Galler inte svar pa hans
        fraga, inte en kand fras som hordes sakert och inte enstaka ord."""
        if self.fraga or self.fraga_koad:
            return False
        ord_ = re.sub(r"[^a-z' ]", " ", normal(hort)).split()
        if len(ord_) < 2:
            return False
        if tolka(" ".join(ord_))[0] and sakerhet >= self.min_sakerhet:
            return False
        bit = " " + " ".join(ord_) + " "
        nu = time.time()
        for text, nar in list(getattr(self.radio, "_spelade", {}).items()):
            if 0 <= nu - nar <= EKO_SEK:
                hans = " " + " ".join(re.sub(r"[^a-z' ]", " ", normal(text)).split()) + " "
                if bit in hans:
                    return True
        return False

    # ---------- Ingenjorens fragor ----------
    def vanta_svar(self, kod, svar, sek=FRAGA_SEK, text=None):
        """Fragan har hörts: vanta pa svar. text = fragan, for att kunna stalla om den."""
        self.fraga = {"kod": kod, "svar": svar, "till": time.time() + sek, "text": text}
        self.radio.vanta_pa_svar(FRAGA_TYST)

    def vantar_pa_svar(self):
        """True om en hörd fraga fortfarande vantar pa svar. Gamla fragor glöms."""
        if self.fraga and time.time() > self.fraga["till"]:
            print(f"  [fraga] inget svar pa {self.fraga['kod']}, glommer den")
            self.fraga = None
        return self.fraga is not None

    def upptagen_av_fraga(self):
        return self.vantar_pa_svar() or self.fraga_koad is not None

    def stall_fraga(self, kod, svar, prio=3, vid_hord=None, **v):
        """Staller en fraga. svar = {"ja"/"nej"/"bra"/"dalig": funktion som ger svarstext}.
        Fragan raknas som stalld forst nar den faktiskt spelats upp."""
        if self.upptagen_av_fraga() or not self.far_fraga():
            return False
        forra = self._fragat.get(kod)
        if forra is not None and forra < self._fb_tid and time.time() - forra < FLASHBACK_MINNE:
            # Version ak: fragan hördes fore en flashback (loggen 10:57:05-10:57:42:
            # \"box for a new front wing?\" fyra ganger pa 37 s)
            return False
        text = self.b.mall(kod, **v)
        if not text:
            return False

        def efter(spelad):
            self.fraga_koad = None
            borjad = text in list(getattr(self.radio, "senaste", []))[-2:]
            if spelad:
                self._fragat[kod] = time.time()
                self.vanta_svar(kod, svar, text=text)
                if vid_hord:
                    vid_hord()
            elif borjad:
                # Version aq: avbruten av en paus men hord till stor del. Den ar stalld och
                # upprepas inte direkt efter pausen (loggen 2026-11-28 19:33:42 och 19:33:46).
                # Version ar: och ditt svar galler (avbruten av radioknappen, 11:56:30).
                self._fragat[kod] = time.time()
                self.vanta_svar(kod, svar, text=text)
                if vid_hord:
                    vid_hord()
        if self.radio.sag(text, prio, amne="fraga", efter=self.bunden(efter),
                          vanta_svar=FRAGA_TYST):
            self.fraga_koad = kod
            return True
        return False

    def far_fraga(self):
        """Far ingenjoren borja en ny fraga nu? Inte medan du pratar eller strax efter
        (ditt svar ar pa vag, loggen 2026-11-07) och inte efter att du brutit loppet."""
        nu = self.radio.klocka()
        if getattr(self.radio, "ptt_aktiv", False):
            return False
        if nu - getattr(self.radio, "ptt_slappt", -1e9) < FRAGA_EFTER_PTT:
            return False
        return time.time() - self.retire_tid > RETIRE_TYST

    def foljdfraga(self, kod, svar, **v):
        """Fraga direkt i ett svar. Returnerar texten. Fragan galler nar svaret hörts."""
        text = self.b.mall(kod, **v)
        fragan = text.split(". ")[-1] if text else None
        def efter(spelad):
            # Version ar: aven om du tryckte pa radion medan fragan lastes (den avbrots)
            # galler fragan (loggen 2026-11-29 11:56:30: "the throttle" blev okand)
            borjad = bool(fragan) and any(fragan in x for x in list(getattr(self.radio, "senaste", []))[-2:])
            if spelad or borjad:
                self.vanta_svar(kod, svar, text=fragan)
        self._efter_svar.append(efter)
        self._svar_med_fraga = True
        return text

    def _svar_pa_fraga(self, text, sakert):
        f = self.fraga
        if not f or time.time() > f["till"]:
            self.fraga = None
            return False
        t = normal(text)
        if tolka(t)[0] == "upprepa":
            return False                      # "yes say again": han upprepar (version ai)
        if f["kod"] == "fraga_tapp":
            return self._svar_tapp(f, t, text)
        if "bra" in f["svar"] or "dalig" in f["svar"]:
            # Version ap: "is okay", "are good", "will bad" ar svar (Vosk hor "it's" som
            # "is"), och "how's the car is rear bad" ar fragan upprepad plus svaret
            # (loggarna 2026-11-27 20:15 och 20:49)
            rest = EKO_BIL.sub("", t).strip()
            if rest and rest != t:
                t = rest
            ord_ = t.split()
            if (1 < len(ord_) <= 3 and ord_[0] in SVAR_FORE
                    and BRA_DALIG.search(" ".join(ord_[1:]))):
                t = " ".join(ord_[1:])
        if VET_INTE.search(t) and not tolka(t)[0]:
            # "I don't know" (version ai): allmant rad om fragan har ett, annars slapps den
            self.fraga = None
            print(f"  [du] '{text}' -> vet inte ({f['kod']})")
            self._minns(f"vet inte: {f['kod']}")
            gor = f["svar"].get("vet_inte")
            self._svara((gor() if gor else None) or self.b.mall("svar_vet_inte"))
            return True
        if SENARE.search(t) and not tolka(t)[0]:
            # "Not now" / "ask me later": fragan kommer tillbaka senare (version ah)
            self.fraga = None
            self.senare = (f["kod"], f["svar"], time.time() + SENARE_SEK, f.get("text"))
            print(f"  [du] '{text}' -> senare ({f['kod']})")
            self._svara(self.b.mall("svar_senare"))
            return True
        specifik = any(kat in f["svar"] and kat not in ("ja", "nej", "bra", "dalig")
                       and m.search(t) for kat, m in SVAR_MONSTER)
        axel = axel_i(t)
        if (f["kod"] in ("fraga_bil", "fraga_vad") and axel
                and not dict(SVAR_MONSTER)["bra"].search(t)):
            # Version ao: "rear" pa "How's the car?" (loggen 21:54:43). Version ar: aven
            # "the car's rear ..." och "the back" (loggen 2026-11-29 11:38:52, 11:35:34)
            self.fraga = None
            self._minns(f"svar pa {f['kod']}: {t}")
            self._svara(self._balans_typ("over" if axel == "bak" else "under", fas_typ(t)))
            return True
        if FRAGEORD.search(t) and not specifik:
            return False                      # en ny fraga, inte ett svar
        if specifik and t.startswith(("is ", "it's ", "its ", "what's ", "whats ")):   # what's: ar
            t = t.split(" ", 1)[1]            # "is the rear" -> "the rear" (loggen 21:25:13)
        utan_nej_box = NEJ_BOX.sub("", t)          # "no box", "don't box" ar ett rent nej
        ja = dict(SVAR_MONSTER).get("ja")
        if ("ja" in f["svar"] and "nej" in f["svar"] and dict(SVAR_MONSTER)["nej"].search(t)
                and ja.search(utan_nej_box)):
            print(f"  [du] '{text}' -> bade ja och nej, ber om upprepning")
            self._svara(self.b.mall("svar_otydlig"))
            return True
        if "bada" in f["svar"] and "in" in f["svar"] and BADA_IN_UT.search(t):
            print(f"  [du] '{text}' -> both (svar pa {f['kod']})")    # version ao
            self.fraga = None
            self._minns(f"svar pa {f['kod']}: bada")
            self._svara(f["svar"]["bada"]())
            return True
        if f["kod"] in NEKANDE_FRAGOR and "nej" in f["svar"] and NEKANDE.search(t) \
                and not VET_INTE.search(t) and tolka(text)[0] != "forstar_inte":
            print(f"  [du] '{text}' -> nekande, svar pa {f['kod']}: nej")
            self.fraga = None
            self._minns(f"svar pa {f['kod']}: nej")
            self._svara(f["svar"]["nej"]())
            return True
        if "in" in f["svar"] and "ut" in f["svar"]:
            # Version am: bade ingang och utgang i svaret -> fraga igen, gissa inte
            # (loggen 16:42:21: "what do you mean braking on exit" blev "oversteer on entry")
            traff = {kat for kat, m in SVAR_MONSTER if kat in ("in", "ut") and m.search(t)}
            if len(traff) == 2:
                print(f"  [du] '{text}' -> bade ingang och utgang, fragar igen")
                self.vanta_svar(f["kod"], f["svar"], text=f.get("text"))
                self._svara(self.b.mall("fraga_in_ut_igen"))
                return True
        for kat, m in SVAR_MONSTER:
            if kat in f["svar"] and m.search(t):
                if kat == "bra" and "dalig" in f["svar"] and NEGERAT_BRA.search(t):
                    kat = "dalig"                     # version au: "doesn't feel good"
                if (kat == "ja" and f["kod"] == "fraga_box_bekrafta" and sakert
                        and tolka(t)[0] in ("box", "box_anyway")
                        and FYLLORD.sub("", t) in KOMMANDO_FRASER):
                    self.fraga = None                 # version aj: "box anyway" = ja
                    print(f"  [du] '{text}' -> svar pa {f['kod']}: ja")
                    self._minns(f"svar pa {f['kod']}: ja")
                    self._svara(self._box(None, insisterar=tolka(t)[0] == "box_anyway"))
                    return True
                if (sakert and f["kod"] == "fraga_vinge" and "ja" in f["svar"]
                        and JA_BOX.fullmatch(t)):
                    # Version ar: "yeah box box box box box" (loggen 2026-11-29 11:08:06)
                    # Version au: aven "yes i want to box" (loggen 2026-12-09 18:22:02)
                    return self._svar(f, "ja", text)
                if kat == "ja" and (not sakert or t not in JA_FRASER):
                    orsak = "osaker" if not sakert else "inte en hel ja-fras"
                    print(f"  [du] '{text}' -> ja ({orsak}), ber om upprepning")
                    self._svara(self.b.mall("svar_otydlig"))
                    return True
                return self._svar(f, kat, text)
        return False

    def _svar_tapp(self, f, t, text):
        """Version ap: svaret pa "What happened?" efter ett langsamt varv (loggen 19:53:49:
        'is rain in' blev en vaderfraga)."""
        if TAPP_REGN.search(t):
            kat = "regn"
        elif TAPP_MISSTAG.search(t):
            kat = "misstag"
        elif tolka(t)[0] and FRAGEORD.search(t):
            return False                      # en riktig fraga
        else:
            kat = "noterat"
        self.fraga = None
        print(f"  [du] '{text}' -> svar pa fraga_tapp: {kat}")
        self._minns(f"svar pa fraga_tapp: {kat}")
        self._svara(self.b.mall("svar_tapp_" + kat))
        return True

    def _svar(self, f, kat, text):
        self.fraga = None
        print(f"  [du] '{text}' -> svar pa {f['kod']}: {kat}")
        self._minns(f"svar pa {f['kod']}: {kat}")
        self._svara(f["svar"][kat]())
        return True

    def _stall_om(self, text):
        """Fragan stalls om med en annan formulering, hogst MAX_OMFRAGOR ganger. Sedan
        slapps den: allmant rad om fragan har ett, annars "forget that one" (version ai)."""
        f = self.fraga
        f["omfragor"] = f.get("omfragor", 0) + 1
        if f["omfragor"] > MAX_OMFRAGOR:
            print(f"  [du] '{text}' -> okand, fragan {f['kod']} slapps")
            self.fraga = None
            gor = f["svar"].get("vet_inte")
            self._svara((gor() if gor else None) or self.b.mall("svar_glom_fragan"))
            return
        print(f"  [du] '{text}' -> okand, fragan {f['kod']} staller om")
        f["text"] = self._ny_formulering(f["kod"], f["text"])
        f["till"] = time.time() + FRAGA_SEK
        self._svara(f"{self.b.mall('svar_fraga_igen')} {f['text']}")

    def _ny_formulering(self, kod, text):
        """Samma fraga med andra ord, om mallen har varianter utan varden."""
        varianter = self.b.mallar.get(kod, [])
        if not varianter or any("{" in v for v in varianter):
            return text
        andra = [v.split(". ")[-1] for v in varianter if v.split(". ")[-1] not in text]
        return random.choice(andra) if andra else text

    def _balans_tar_over(self, text):
        """Under en fraga om bilen: sager du "understeer" eller "oversteer" ar det svaret,
        aven om meningen innehaller annat (loggen 2026-11-09 20:02: "let's push ... is
        understeer in the corner" blev push-lage och sedan "understeer or oversteer?")."""
        f = self.fraga
        if not f or f["kod"] not in BALANS_FRAGOR or time.time() > f["till"] or not self.dack:
            return False
        t = normal(text)
        typ = balans_typ(t) or balans_typ(nyckelord(t) or "")
        if f["kod"] == "fraga_in_ut" and typ not in ("under", "over"):
            return False                      # "traction" ar svaret exit, inte hjulspinn
        if not typ and tolka(t)[0] != "balans":
            return False
        self.fraga = None
        if not typ:
            return False                      # tolkas som vanligt (balans)
        fas = fas_typ(t)
        print(f"  [du] '{text}' -> balans {typ}{' ' + fas if fas else ''} (svar pa {f['kod']})")
        self.bil_kommentar_tid = time.time()
        self._svara(self._balans_typ(typ, fas) or self.b.mall("svar_ingen_data"))
        return True

    @staticmethod
    def _synpunkt(text):
        """'understeer', 'feels bad', 'no grip' ... utan att ingenjoren fragat.
        Version am: 'bra' bara utan problemord, annars 'dalig' (han fragar vad bilen gor)."""
        t = normal(text)
        if FRAGEORD.search(t):
            return None        # version an: en fraga ar ingen asikt ("what is okay?" -> "good to hear")
        for kat, m in SVAR_MONSTER:
            if kat in ("bra", "dalig") and m.search(t):
                if kat == "bra" and (PROBLEMORD.search(t) or NEGERAT_BRA.search(t)):
                    return "dalig"
                return kat
        return None

    def _angra(self, text):
        """Version am: 'No, I didn't say that': senaste setupradet stryks."""
        self.fraga = None
        d = getattr(self, "dack", None)
        if d is not None and getattr(d, "garage_rad", None):
            d.garage_rad = None
        senaste = next((b for b in reversed(self.beslut) if time.time() - b[0] < 180), None)
        print(f"  [du] '{text}' -> angra"
              + (f" (stryker: {senaste[2]})" if senaste else ""))
        self._minns("angrat senaste")
        self._svara(self.b.mall("svar_angra"))

    def _svara(self, text):
        efter_lista, self._efter_svar = self._efter_svar, []
        villkor, self._svar_villkor = self._svar_villkor, None
        fraga, self._svar_med_fraga = getattr(self, "_svar_med_fraga", False), False
        efter = None
        if efter_lista:
            def kor_efter(spelad):
                for f in efter_lista:
                    f(spelad)
            efter = self.bunden(kor_efter)
        self.radio.sag(text, prio=2, livstid=15, fran_forare=True,
                       fordrojning=random.uniform(*SVARS_PAUS), efter=efter, villkor=villkor,
                       vanta_svar=FRAGA_TYST if fraga else 0.0)

    # ---------- Fragor ----------
    def _radio_check(self, _):
        t, jag = self.t, self.t.jag()
        kor = bool(jag and jag.resultat == 2 and t.farsk(2))
        if not kor or (t.ar_race() and not t.start_gjord()):
            # menyn eller griden: pepp, ibland personlig (version al)
            return self._radio_check_personlig() or self.b.mall("svar_radio_check_pepp")
        if t.ar_race():
            return " ".join(x for x in (self.b.mall("svar_radio_check"),
                                        self.r.lagesrapport()) if x)
        if t.ar_tidskorning() and random.random() < RADIO_CHECK_PERSONLIG:
            bana = BANA_EN.get(t.bana)
            if bana:
                return self.b.mall("svar_radio_check_tt", bana=bana)
        return self.b.mall("svar_radio_check")                  # traning/kval

    def _radio_check_personlig(self):
        """Version al: radio check med banan, forra resultatet dar eller vadret. Bara det
        spelet och minnet vet. Ibland (RADIO_CHECK_PERSONLIG), annars None."""
        if random.random() >= RADIO_CHECK_PERSONLIG:
            return None
        t = self.t
        bana = BANA_EN.get(t.bana)
        val = []
        minne = getattr(self.radioplan, "minne", None) if self.radioplan else None
        senast = minne.senaste_race(t.bana) if (minne and t.ar_race()) else None
        if bana and senast and senast.get("pos"):
            if senast["pos"] == 1:
                val.append(self.b.mall("svar_radio_check_bana_vinst", bana=bana))
            else:
                val.append(self.b.mall("svar_radio_check_bana_minne", bana=bana,
                                       pos=senast["pos"]))
        if bana and t.ar_tidskorning():
            val.append(self.b.mall("svar_radio_check_tt", bana=bana))
        regn = max((r for m, v, r in (t.prognos or []) if 0 < m <= 60), default=0)
        if t.vader is not None and t.vader < 3 and regn >= 40:
            val.append(self.b.mall("svar_radio_check_regn"))
        if bana and not val:
            val.append(self.b.mall("svar_radio_check_bana", bana=bana))
        val = [v for v in val if v]
        return random.choice(val) if val else None

    def _position(self, _):
        return self.r.position()

    def _fram(self, _):
        return self.r.fram()

    def _bak(self, _):
        return self.r.bak()

    def _ledare(self, _):
        return self.r.ledare()

    def _dack(self, _):
        if self.t.ar_tidskorning() and self.dack:
            return self.dack.temperaturer()      # time trial: dacken slits inte
        return self.r.dack()

    def dalig_svar(self):
        """'The car feels bad' / 'no grip': forklaringen om den syns i data (skada, kalla
        eller slitna dack), annars fragar han vad bilen gor."""
        if GREPP.search(self._senaste_text or ""):
            return self.grepp_svar()          # version aj: "more grip" -> fram eller bak?
        t = normal(self._senaste_text or "")
        axel = axel_i(t)
        orsak = self.dack.dalig_orsak(axel) if self.dack else None
        if orsak:
            return orsak
        # Version ar: axel (och fas) i meningen ger svaret direkt, som "more grip" (version
        # ao). Loggen 2026-11-29 11:35:16: "terrible grip in the rear when I'm coming out of
        # corners" -> "Is it the front or the rear?"
        if axel:
            return self._balans_typ("over" if axel == "bak" else "under", fas_typ(t))
        ba = getattr(self, "_balans_axel", None)
        if ba and time.time() - ba[0] < BALANS_MINNE:
            # Version ar: du sa nyss fram eller bak, han fragar inte igen utan om det som
            # saknas (loggen 2026-11-29 11:39:12: "front or the rear?" efter "rear bad")
            return self._balans_typ(ba[1], fas_typ(t))
        return self.foljdfraga("fraga_vad", {"bra": lambda: self.b.mall("svar_noterat_bra")})

    def grepp_svar(self):
        """Version aj: 'need more grip': forklaringen om den syns i data, annars 'front or
        rear?'. Fram = understeer, bak = oversteer, sedan in eller ut som vanligt."""
        orsak = self.dack.dalig_orsak(axel_i(normal(self._senaste_text or ""))) \
            if self.dack else None
        if orsak:
            return orsak
        # Version ao: sa du redan fram/bak (och in/ut) i forsta meningen fragar han inte
        # igen (loggen 22:31:42: "losing grip rear on exit on throttle" -> "front or rear?")
        t = normal(self._senaste_text or "")
        bak, fram = re.search(r"\brear\b|\bback\b", t), re.search(r"\bfront", t)
        if bak and not fram:
            return self._balans_typ("over", fas_typ(t))
        if fram and not bak:
            return self._balans_typ("under", fas_typ(t))
        allman = lambda: self.b.mall("svar_grepp_allman")
        fas = fas_typ(t)          # version as: "no grip coming out of corner" = utgang
        return self.foljdfraga("fraga_fram_bak", {
            "under": lambda: self._balans_typ("under", fas),
            "over": lambda: self._balans_typ("over", fas),
            "vet_inte": allman, "bada": allman})

    def _balans(self, traff):
        """Du beskriver bilen: rad (bromsbalans, diff, korstil). Saknas var i kurvan
        fragar han forst, for raden skiljer sig mellan in- och utgang."""
        if not self.dack:
            return None
        text = traff.string
        return self._balans_typ(balans_typ(text), fas_typ(text))

    def _balans_typ(self, typ, fas):
        if typ in BEHOVER_FAS and not fas:
            sb = self._senaste_balans
            if (sb and time.time() - sb[0] < RATTELSE_SEK and sb[2] in ("in", "mitt", "ut")
                    and (sb[1] != typ or RATTELSE.search(self._senaste_text or ""))):
                # Version aj: "it understeer not oversteer" (loggen 19:47:39): in/ut fran
                # forra beskedet galler, i stallet for att fraga igen
                fas = sb[2]
                print(f"  [du] rattelse: {sb[1]} -> {typ}, {fas} som forut")
        self._minns(f"balans: {typ}{' ' + fas if fas else ''}")
        self._balans_axel = (time.time(), typ)     # version ar: axeln du sagt (punkt 14)
        if typ in BEHOVER_FAS and not fas:
            # Version ah: bara in eller ut (kurvorna ar korta, mitten gar inte att bedoma).
            # Sager du "mid-corner" sjalv forstas det anda.
            return self.foljdfraga("fraga_in_ut", {
                "in": lambda: self._balans_rad(typ, "in"),
                "mitt": lambda: self._balans_rad(typ, "mitt"),
                "bada": lambda: self._balans_rad(typ, "mitt"),     # version ao: "both"/"go"
                "ut": lambda: self._balans_rad(typ, "ut"),
                "vet_inte": lambda: self.dack.balans(typ, "okand")})
        return self._balans_rad(typ, fas)

    def _balans_rad(self, typ, fas):
        if typ in BEHOVER_FAS and fas:
            self._senaste_balans = (time.time(), typ, fas)
        return self.dack.balans(typ, fas)

    def _bias(self, _):
        return self.dack.bias() if self.dack else None

    def _dack_temp(self, _):
        return self.dack.temperaturer() if self.dack else None

    def _dack_kvar(self, _):
        kvar = self.r.dack_varv_kvar()
        if kvar is None:
            return self.b.mall("svar_dack_for_tidigt")
        if kvar < 0.5:
            return self.b.mall("svar_dack_slut")
        return self.b.mall("svar_dack_kvar", varv=max(1, round(kvar)))

    def _rival_dack(self, traff):
        if not self.rivaler:
            return None
        sida = "bak" if re.search(r"behind|back", traff.string) else "fram"
        return self.rivaler.svar_dack(sida)

    def _tempo(self, _):
        return self.r.tempo()

    def _bana(self, _):
        return self.r.bana()

    def _vader(self, _):
        return self.r.vader()

    def _bransle(self, _):
        return self.r.bransle() if self.t.ar_race() else self.b.mall("svar_ej_race")

    def _klara_slut(self, _):
        return self.r.klara_slut()

    def _vilket_varv(self, _):
        return self.r.varv() if self.t.ar_race() else self.b.mall("svar_ej_race")

    def _varv_kvar(self, _):
        return self.r.varv_kvar() or self.r.tid_kvar()

    def _skada(self, traff):
        text = getattr(traff, "string", "") or ""
        return self.r.skada_del(text)      # version au: en viss del om du fragar om en

    def _pit_nar(self, _):
        return self.r.pit_nar()

    def _box_fraga(self, _):
        strategi = getattr(self.r, "strategi", None)
        if strategi is not None:
            strategi.ja_planen = False
        svar = self.r.box_fraga()
        if svar and strategi is not None and getattr(strategi, "ja_planen", False) \
                and self.box_varv is None:
            # Version av: "Yep, this lap. Box, box." ar ett beslut. Loggen 2026-12-17
            # 19:55:37: inget stopp sattes, sa stallorder och strategin fortsatte som om
            # inget sagts, och du fick saga box tva ganger till.
            varv = self._varv()
            text = self.planera_box()
            if self.box_varv != varv:
                return text                   # for sent i varvet: "box next lap"
        return svar

    def _straff(self, _):
        return self.r.straff()

    def _straff_annan(self, traff):
        """Version as: "Does Verstappen get a penalty?" (loggen 2026-12-03 18:48:30)."""
        tav = getattr(self.radioplan, "tavling", None) if self.radioplan else None
        if not tav:
            return None
        text = traff.string if traff else ""
        w = ord_i(text)
        bil = next((i for i, namn in enumerate(self.t.namn)
                    if namn and i != self.t.spelare and namn.lower() in w), None)
        return tav.svar_andras_straff(bil)

    def _setup_fraga(self, _):
        """Version as: "What should I change?" Senaste setupradet (med siffror nar du star
        i garaget), annars fragar han vad bilen gor (loggen 2026-12-03 19:07:01)."""
        d = self.dack
        if not d:
            return None
        if d.garage_rad and not d.kor_nu():
            return d.ta_garage_rad()
        rad = d.senaste_rad(siffror=not d.kor_nu())
        if rad:
            return rad
        allman = lambda: self.b.mall("svar_grepp_allman")
        return self.foljdfraga("fraga_setup_vad", {
            "under": lambda: self._balans_typ("under", None),
            "over": lambda: self._balans_typ("over", None),
            "vet_inte": allman, "bada": allman})

    def _vinge_fraga(self, _):
        """Version au: mer eller mindre vinge. Avvagningen, en andring i taget."""
        return self.b.mall("svar_vinge_fraga_race" if self.t.ar_race() else "svar_vinge_fraga")

    def _ursakt_varning(self, _):
        return self.b.mall("svar_ursakt_varning")

    def _kan_inte_kora(self, _):
        """Version au: "I can't drive this car". I race fragar han om stopp, i time trial
        och traning vad bilen gor (loggen 2026-12-09 18:21:46 och 19:10:51)."""
        if self.t.ar_race():
            if self.box_varv is not None:
                return self.b.mall("svar_box_redan")
            return self.foljdfraga("fraga_kan_inte_kora_race", {
                "ja": lambda: self._box(None, insisterar=True),
                "nej": lambda: self.b.mall("svar_stanna_ute")})
        allman = lambda: self.b.mall("svar_grepp_allman")
        return self.foljdfraga("fraga_kan_inte_kora_tt", {
            "under": lambda: self._balans_typ("under", None),
            "over": lambda: self._balans_typ("over", None),
            "vet_inte": allman, "bada": allman})

    def _protest(self, _):
        return self.b.mall("svar_protest")

    def _straff_varfor(self, _):
        return self.r.straff_varfor()

    def _markera(self, _):
        """Version ap: "flag that" - de tva senaste meddelandena markeras i loggen och
        ljudfilerna sparas i loggar\\markerade. Svaret ar bara "Copy"."""
        texter = list(getattr(self.radio, "senaste", []))[-2:]
        filer = list(getattr(self.radio, "senaste_filer", []))[-2:]
        print(f"  [markerad] {time.strftime('%H:%M:%S')} " + " | ".join(f"'{t}'" for t in texter))
        mapp = getattr(self, "markerade", None)
        if mapp and filer:
            try:
                os.makedirs(mapp, exist_ok=True)
                stam = time.strftime("%Y%m%d-%H%M%S")
                for n, fil in enumerate(filer, 1):
                    if fil and os.path.exists(fil):
                        shutil.copyfile(fil, os.path.join(mapp, f"{stam}_{n}.wav"))
            except OSError as fel:
                print(f"  [markerad] ljudfilerna kunde inte sparas: {fel}")
        return self.b.mall("svar_markerad")

    def _sektor(self, _):
        coach = self.radioplan.coach.svar() if self.radioplan else None   # bit for bit
        return " ".join(x for x in (coach, self.r.sektorer()) if x) or None

    def _langsam(self, traff):
        """'The car feels slow': pa raksträckorna eller i kurvorna? (version ag)"""
        t = traff.string if traff else ""
        if re.search(r"straight|top speed|drag", t):
            return self._langsam_raka()
        if re.search(r"corner|\bturns?\b", t):
            return self._langsam_kurvor()
        self._minns("bilen kanns langsam")
        if re.search(r"\bboth\b|everywhere|all over", t):
            return self._langsam_bada()
        return self.foljdfraga("fraga_raka_kurvor", {"raka": self._langsam_raka,
                                                     "kurvor": self._langsam_kurvor,
                                                     "bada": self._langsam_bada})

    def _forstar_inte(self, _):
        """'I don't understand': fragan stryks, inget mer om den (version ah). Var det ett
        svar han nyss gav, sager han vad han trodde att du fragade (version aj, loggen
        20:59:34-20:59:55: samma \"Car's clean, no damage\" tre ganger)."""
        if self.fraga or self.fraga_koad:
            kod = self.fraga["kod"] if self.fraga else self.fraga_koad
            print(f"  [du] forstar inte -> fragan {kod} stryks")
            self.fraga = None
            return self.b.mall("svar_glom_fragan")
        s, nu = self._senast_svar, time.time()
        if s and nu - s[0] < MISSFORSTAND_SEK:
            if s[1] == "missforstand":
                self._senast_svar = None
                return self.b.mall("svar_missforstand_igen")
            amne = AMNE_EN.get(s[1])
            if amne:
                print(f"  [du] forstar inte -> han trodde att du fragade om {s[1]}")
                self._senast_svar = (nu, "missforstand")
                return self.b.mall("svar_missforstand", sak=amne)
        return self._upprepa(None)

    def senare_koll(self):
        """Kors av radioplanen: 'ask me later'-fragan kommer tillbaka."""
        if not self.senare or time.time() < self.senare[2]:
            return
        kod, svar, _, text = self.senare
        if time.time() - self.bil_kommentar_tid < SENARE_SEK and kod in BALANS_FRAGOR:
            self.senare = None                 # du har redan sagt nagot om bilen
            return
        if kod in ("fraga_bil", "fraga_dack", "fraga_vinge", "fraga_raka_kurvor"):
            if self.stall_fraga(kod, svar, prio=3):
                self.senare = None
        else:
            self.senare = None

    def _langsam_bada(self):
        """'Both': det som paverkar hela varvet, med spelets data (version ah)."""
        self._minns("langsam overallt")
        skador = {k: v for k, v in (self.r._skador() or {}).items()
                  if k in ("floor", "diffuser", "sidepod", "front left wing",
                           "front right wing", "rear wing")}
        varst = max(skador.items(), key=lambda x: x[1], default=(None, 0))
        if varst[1] >= 10:
            return self.b.mall("svar_langsam_skada", **{"del": varst[0], "procent": varst[1]})
        d = self.dack
        larm = d.temp_nu() if d else None
        if larm:
            return self.b.mall(larm[0], **larm[1])
        s = self.r._slitage()
        if s and max(s) >= 50 and not self.t.ar_tidskorning():
            return self.b.mall("svar_langsam_slitage", slitage=round(max(s)))
        if self.energi and self.t.ar_race():
            batteri = self.energi.svar_batteri()
            if batteri and "low" in batteri.lower():
                return batteri
        coach = getattr(self.radioplan, "coach", None) if self.radioplan else None
        rad = coach.rad[1] if coach and coach.rad else None
        return " ".join(x for x in (self.b.mall("svar_langsam_inget"), rad) if x)

    def _raka_fart(self, _):
        return self._langsam_raka()

    def _bada_in_ut(self, _):
        return None

    def _langsam_raka(self):
        self._minns("langsam pa raksträckorna")
        d = self.dack
        if d and d.i_garaget():
            rad = d.mindre_vinge()
            if rad:
                return rad
        delar = [self.b.mall("svar_langsam_raka")]
        if self.energi and self.t.ar_race():
            delar.append(self.energi.svar_batteri())
        return " ".join(x for x in delar if x)

    def _langsam_kurvor(self):
        return self.foljdfraga("fraga_under_over", {
            "under": lambda: self._balans_typ("under", None),
            "over": lambda: self._balans_typ("over", None),
            "vet_inte": self._kann_efter})

    def _kann_efter(self):
        """Version ak: 'slow in the corners' + 'I don't know': ett varv till dar du kanner
        efter fram eller bak. Efter varvet fragar han igen (oppna listan punkt 1)."""
        self.kann_efter = (time.time(), self._varv())
        return self.b.mall("svar_kann_efter")

    def kann_efter_koll(self):
        """Kors av radioplanen: efter ett helt varv (forsta sektorn, minst KANN_EFTER_MIN s)
        kommer \"front or rear?\" tillbaka. Har du sagt nagot om bilen sedan dess stryks den."""
        k = self.kann_efter
        if not k:
            return
        nu, (start, varv) = time.time(), k
        if self.bil_kommentar_tid > start or nu - start > KANN_EFTER_MAX:
            self.kann_efter = None
            return
        if self._varv() < varv:
            self.kann_efter = (start, self._varv())    # time trial: varvet startades om
            return
        if nu - start < KANN_EFTER_MIN or self._varv() <= varv or self.t.sektor not in (0, None):
            return
        if self.stall_fraga("fraga_fram_bak_igen", {
                "under": lambda: self._balans_typ("under", None),
                "over": lambda: self._balans_typ("over", None),
                "vet_inte": lambda: self.b.mall("svar_grepp_allman"),
                "bada": lambda: self.b.mall("svar_grepp_allman")}, prio=3):
            self.kann_efter = None

    def _trend_bak(self, _):
        return self.r.trend("bak")

    def _trend_fram(self, _):
        return self.r.trend("fram")

    def _forare_fraga(self, traff):
        """'Where is Lawson' nar Lawson inte ar med i passet."""
        return self.b.mall("svar_forare_okand")

    def _en_andring(self, _):
        """'I just want to change one setting at a time': den forsta andringen fran senaste
        setupradet (version ag, inspelningen 2026-11-04 19:19:27)."""
        rad = self.dack.forsta_andring() if self.dack else None
        if rad:
            return f"{self.b.mall('svar_en_andring')} {rad}"
        return self.b.mall("svar_en_andring_utan")

    def _forare_i(self, text, avsikt):
        """Index for en forare du namner (\"where is Norris\", \"gap to Norris\"), annars None."""
        if avsikt not in FORARE_AVSIKTER:
            return None
        w = ord_i(text)
        for i, namn in enumerate(self.t.namn):
            if (namn and i != self.t.spelare and namn.lower() in w
                    and (FORARE_ORD.search(normal(text)) or len(w) <= 3)):
                return i
        return None

    # ---------- Fri tolkning och felhorningar ----------
    def _fri_tolkning(self, fri, text, kalla="fri tolkning"):
        """Nyckelord eller Vosks fria tolkning, nar fraserna inte rackte. Bara fragor och
        beskrivningar av bilen, aldrig kommandon. True om ett svar gavs."""
        avsikt, traff = tolka(fri)
        if not avsikt:
            kanon = nyckelord(fri)
            if kanon:
                avsikt, traff = tolka(f"{kanon} {normal(fri)}")
        if not avsikt and kalla != "nyckelord":
            forare = self._forare_i(fri, None)
            if forare is not None:
                print(f"  [du] {kalla}: '{fri}' -> forare {self.t.namn[forare]}")
                self._felhorning(text, fri, None, f"forstod via {kalla}: forare")
                self._svara(self.r.forare(forare) or self.b.mall("svar_ingen_data"))
                return True
        if not avsikt or avsikt in FRI_AVSIKTER_FORBJUDNA or not self._passar(avsikt):
            return False
        print(f"  [du] {kalla}: '{fri}' -> {avsikt}")
        self._felhorning(text, fri if kalla != "nyckelord" else None, None,
                         f"forstod via {kalla}: {avsikt}")
        self._sakert = False
        self._svara(getattr(self, "_" + avsikt)(traff) or self.b.mall("svar_ingen_data"))
        return True

    def _felhorning(self, text, fri, sakerhet, resultat):
        """Sparar det som inte forstods direkt i felhorningar.txt (de senaste 500 raderna),
        sa att fraslistan kan vaxa efter hur du faktiskt pratar."""
        fil = self.felhorningar
        if not fil:
            return
        rad = (f"{time.strftime('%Y-%m-%d %H:%M:%S')} | hordes: '{text}'"
               + (f" | fritt: '{fri}'" if fri else "")
               + (f" | sakerhet {sakerhet:.2f}" if sakerhet else "") + f" | {resultat}\n")
        try:
            rader = []
            if os.path.exists(fil):
                with open(fil, encoding="utf-8") as f:
                    rader = f.readlines()
            rader = (rader + [rad])[-FELHORNINGAR_MAX:]
            with open(fil, "w", encoding="utf-8") as f:
                f.writelines(rader)
        except OSError as fel:
            print(f"  [felhorningar] kunde inte sparas: {fel}")

    # ---------- Kommandon ----------
    def _retire(self, text):
        """Alltid en bekraftelse forst (version ag). Sager du retire igen pa fragan galler det.
        Version an: med "don't", "not", "no" ar det ett nej (loggen 18:58:59: "well I don't
        want to retire" godkandes som att bryta)."""
        hela = text.string if hasattr(text, "string") else (text or "")
        if re.search(r"\b(don'?t|not|never|no)\b", normal(hela)):
            print(f"  [du] '{hela}' -> nekande, bryter inte")
            self.fraga = None
            return self.b.mall("svar_retire_nej")
        if self.fraga and self.fraga["kod"] == "fraga_retire" and getattr(self, "_sakert", False):
            self.fraga = None
            return self._bryt()
        return self.foljdfraga("fraga_retire", {"ja": self._bryt,
                                                "nej": lambda: self.b.mall("svar_retire_nej")})

    def _bryt(self):
        self.retire_tid = time.time()
        self.radio.kasta_amne("fraga")          # inga vinge- eller dackfragor efter detta
        self._minns("vill bryta loppet")
        return self.b.mall("svar_retire")

    def _spunnit(self, _):
        self._minns("snurrade")
        return self.b.mall("svar_spunnit")

    def _upprepa(self, _):
        """'Say again': den senaste repliken som inte var ett 'say again' fran honom."""
        bort = [re.compile(re.sub(r"\\\{[a-z_]+\\\}", ".+", re.escape(t)) + "$")
                for kod in ("svar_otydlig", "svar_okand", "fraga_menade", "svar_menade_nej")
                for t in self.b.mallar.get(kod, [])]
        for text in reversed(getattr(self.radio, "senaste", [])):
            if not any(m.match(text) for m in bort) and not text.startswith("Did you mean"):
                return text
        return self.b.mall("svar_upprepa_inget")

    INTE_GISSA = INTE_GISSA

    def _menade(self, text):
        """Narmaste kanda fras for en mening som inte kandes igen (minst 0,6 likhet)."""
        t = normal(text)
        if len(t) < 4:
            return None
        basta, varde = None, 0.0
        for fras in FRASER:
            avsikt = tolka(fras)[0]
            if not avsikt or avsikt in self.INTE_GISSA or not self._passar(avsikt):
                continue
            v = difflib.SequenceMatcher(None, t, normal(fras)).ratio()
            if v > varde:
                basta, varde = fras, v
        return basta if varde >= MENADE_GRANS else None

    def _passar(self, avsikt):
        """Far avsikten foreslas med "Did you mean ...?" just nu? Bara det som har ett svar
        i lagets session: berattelsen nar racet ar slut, malvarvet i time trial, racefragorna
        i race. (Loggen 2026-11-04: \"how did the race go?\" och \"target lap?\" mitt i racet.)"""
        t, jag = self.t, self.t.jag()
        if avsikt == "berattelse":
            if t.ar_race() and jag and jag.resultat == 3:
                return True                       # du har gatt i mal
            pagar = t.ar_race() and jag and jag.resultat == 2 and self.t.farsk(2)
            return bool(not pagar and self.radioplan and self.radioplan.berattelse.senaste_text)
        if avsikt == "malvarv":
            return t.ar_tidskorning()
        if avsikt in BILAR_RUNT | {"forare_fraga"} | INTE_I_TT and t.ar_tidskorning():
            return False                          # version as: "where's Perez?" i time trial
        if avsikt in BARA_RACE:
            return t.ar_race()
        return True

    def _fraga_menade(self, fras):
        self._svara(self.foljdfraga("fraga_menade", {
            "ja": lambda: self._utfor(fras),
            "nej": lambda: self.b.mall("svar_menade_nej")}, fras=fras))

    def _utfor(self, fras):
        namn, traff = tolka(fras)
        self._minns(f"menade: {fras}")
        self._sakert = True
        return getattr(self, "_" + namn)(traff) or self.b.mall("svar_ingen_data")

    def _tyst(self, _):
        self.radio.tyst_till = time.time() + self.tyst_minuter * 60
        if self.radioplan:
            self.radioplan.tyst_begard()        # den adaptiva radion lar sig
        self._minns("tyst lage")
        return self.b.mall("svar_tyst")

    def _prata(self, _):
        self.radio.tyst_till = 0
        return self.b.mall("svar_prata")

    def _strategi(self, _):
        delar = []
        if self.plan_varv is not None:
            delar.append(self.b.mall("svar_strategi", plan=self.plan))
        if self.box_varv is not None:
            delar.append(self.b.mall("svar_box_redan"))
        elif self.strategi:
            delar.append(self.strategi.text())      # beraknat: stopp till och ungefar nar
        delar.append(self.r.pit_fonster())
        return " ".join(d for d in delar if d)

    def _stopp_antal(self, traff):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        return self._strategi(traff) or self.b.mall("svar_strategi_for_tidigt")

    def _traning(self, _):
        tr = getattr(self, "traning", None)
        return tr.starta() if tr else None

    def _utveckling(self, _):
        tr = getattr(self, "traning", None)
        return tr.svar() if tr else None

    def _berattelse(self, _):
        p = self.radioplan
        if not p:
            return None
        text = (p.berattelse.text() if self.t.ar_race() and self.t.jag()
                and self.t.jag().resultat == 3 else None) or p.berattelse.senaste_text
        return text or self.b.mall("svar_berattelse_inget")

    def _lage_push(self, _):
        if self.radioplan:
            self.radioplan.korlage = "push"
        return self.b.mall("svar_lage_push")

    def _lage_spara(self, _):
        if self.radioplan:
            self.radioplan.korlage = "spara"
        return self.b.mall("svar_lage_spara")

    def _lage_normal(self, _):
        if self.radioplan:
            self.radioplan.korlage = "normal"
        return self.b.mall("svar_lage_normal")

    def _virtuell(self, _):
        return self.radioplan.taktik.svar_virtuell() if self.radioplan else None

    def _ikapp(self, _):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        return self.radioplan.taktik.ikapp_text(fraga=True) if self.radioplan else None

    def _malvarv(self, _):
        if not self.t.ar_tidskorning():
            return self.b.mall("svar_malvarv_ej_tt")
        p = self.radioplan
        return p.coach.malvarv_text(p.minne.tt_basta_sektorer(self.t.bana), fraga=True) \
            or self.b.mall("svar_malvarv_okant")

    def _stallorder(self, _):
        return self.stallorder.svar() if self.stallorder else None

    def _batteri(self, _):
        return self.energi.svar_batteri() if self.energi else None

    def _overtake_fraga(self, _):
        if not self.t.ar_race():
            return self.b.mall("svar_ej_race")
        return self.energi.svar_overtake() if self.energi else None

    def _plan_byt(self, traff):
        plan = traff.group(1).upper()
        if plan == self.plan and self.plan_varv is not None:
            return self.b.mall("svar_plan_redan", plan=plan)
        self.plan, self.plan_varv = plan, self._varv()
        self.plan_historik.append((self.t.sessionstid, plan))
        self._minns(f"plan {plan}")
        return self.b.mall("svar_plan_ok", plan=plan)

    def _box(self, _, insisterar=False):
        if self.box_varv is not None:
            return self.b.mall("svar_box_redan")
        nu = time.time()
        if not insisterar and nu - self.avradde_tid > 40:
            invandning = self.r.box_invandning()
            if invandning:
                self.avradde_tid = nu
                self._minns("avradde fran depastopp")
                return invandning
        return self.planera_box()

    def _box_anyway(self, traff):
        return self._box(traff, insisterar=True)

    def _box_avbryt(self, _):
        if self.box_varv is None:
            return self.b.mall("svar_box_ingen")
        self.box_varv = None
        self._minns("box avbruten")
        return self.b.mall("svar_box_avbryt")

    def planera_box(self):
        jag = self.t.jag()
        self.box_varv, self.box_paminnt = self._varv(), False
        self.box_sessionstid = self.t.sessionstid
        sent = bool(jag and self.t.banlangd and jag.distans > 0.85 * self.t.banlangd)
        if jag and self.t.banlangd:
            # Version an: for loggen, sa att gransen for "for sent" kan sattas ratt (loggen
            # 18:59:24: "too late, box next lap", men du kom in samma varv)
            print(f"  [depa] box-anrop vid {jag.distans:.0f} m av {self.t.banlangd} "
                  f"({jag.distans / self.t.banlangd:.0%}), {'for sent' if sent else 'i tid'}")
        if sent:
            self.box_varv += 1
        elif jag and self.t.banlangd and jag.distans >= 0.6 * self.t.banlangd:
            # Bekraftelsen ar paminnelsen - men bara om den faktiskt hors.
            varv = self.box_varv
            self.box_bekraftas = True

            def bekraftad(spelad):
                self.box_bekraftas = False
                if spelad and self.box_varv == varv:
                    self.box_paminnt = True
            self._efter_svar.append(bekraftad)
        self.avradde_tid = 0
        beslut = self.box_varv
        self._svar_villkor = lambda: self.box_varv == beslut   # inte om boxen redan strukits
        self._minns(f"box varv {self.box_varv}")
        return self.b.mall("svar_box_nasta" if sent else "svar_box_ok")

    # ---------- Flashback ----------
    def flashback(self, sessionstid):
        """Spelet har spolats tillbaka. Det som bestamts efter den tidpunkten har inte hant."""
        self._gen += 1
        bil = self.fraga if self.fraga and self.fraga["kod"] in BALANS_FRAGOR else None
        self.fraga = self.fraga_koad = None
        if bil:
            # Version ar: bilen kanns likadant efter en flashback, sa en fraga om bilen
            # vantar kvar pa ditt svar (loggen 2026-11-29 11:18:44: "Straights or corners?")
            bil["till"] = time.time() + FRAGA_SEK
            self.fraga = bil
        self.box_bekraftas = False
        self._efter_svar = []
        self._svar_villkor = None
        self.avradde_tid = 0.0
        self._fb_tid = time.time()            # version ak: fragor fore flashbacken minns
        if (self.box_varv is not None and self.box_sessionstid is not None
                and sessionstid < self.box_sessionstid):
            self.box_varv = self.box_sessionstid = None
            print("  [beslut] box struken (flashback till fore beslutet)")
        self.beslut = [b for b in self.beslut if b[3] is None or b[3] <= sessionstid]
        self.plan_historik = [p for p in self.plan_historik if p[0] <= sessionstid]
        if self.plan_historik:
            self.plan = self.plan_historik[-1][1]
        else:
            self.plan, self.plan_varv = "A", None
