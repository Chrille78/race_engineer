# Race Engineer – så fungerar allt

Version 2026-11-12 aj (ändringar efter af: se ANDRINGAR.md). Ersätter *Race Engineer – så fungerar allt.pdf*.

En lokal race engineer för F1 25 (2026 Season Pack). Allt körs på din dator: ingen internet, ingen molntjänst, ingen AI. Ingenjören läser spelets telemetri, pratar med Piper-rösten `en_GB-northern_english_male-medium` och förstår dig via Vosk och push-to-talk.

## Kom igång

1. I F1 25: Inställningar → Telemetri: UDP på, port 20777, **UDP Format 2026**, send rate 20 Hz (60 Hz fungerar också).
2. Mappa en UDP Action-knapp på ratten (standard: UDP Action 1).
3. Första gången, och efter ändringar i ljudet: radera mappen `ljudcache` och kör `python forgenerera.py`. Det tar en stund men gör att ingenjören nästan aldrig behöver räkna fram rösten under racet.
4. Starta med `Starta_Race_Engineer.bat` (eller `python race_engineer.py`).

Andra lägen: `python race_engineer.py --text` (skriv frågor i konsolen) och `python race_engineer.py --mikrofoner` (lista mikrofoner).

## Filerna

| Fil | Uppgift |
|---|---|
| `race_engineer.py` | Startar allt. `Motor` kopplar ihop delarna och kör all logik i en tråd. |
| `telemetri.py` | Läser UDP-paketen (EA:s spec v1.2 för 2026 Season Pack, 24 bilar). |
| `historik.py` | Varv för varv under sessionen (bara i RAM). |
| `rapporter.py` | Gör om data till repliker. Returnerar inget hellre än att gissa. |
| `samtal.py` | Tolkar det du säger och svarar. Håller koll på frågor ingenjören ställt. |
| `tavling.py` | Straff, track limits, varningar och kontakter. |
| `dack.py` | Däcktemperaturer, blåsor, däckskador och balansråd. |
| `rivaler.py` | Bilen framför och bakom: depåstopp, däck och undercut-hot. |
| `energi.py` | ERS och overtake: batteri, overtake-läge, försvar, ERS-fel. |
| `strategi.py` | Strategimotorn: beräknat antal stopp och ungefär när. |
| `stallorder.py` | Stallorder till dig: släpp förbi stallkamraten, håll placeringarna. |
| `minne.py` | Minne per bana (mappen `minne`): bästa tider, sektorer, placering, setup. |
| `coach.py` | Körcoachning bit för bit, time trial-delta och målvarv. |
| `taktik.py` | Trafik framför, depåförlust, virtuell placering, "vi hinner ikapp", täck bilen bakom. |
| `berattelse.py` | Berättelsen efter racet. |
| `loggfil.py` | Sparar konsolloggen i mappen `loggar`. |
| `radioplan.py` | Bestämmer när ingenjören pratar och om vad. |
| `radio.py` | Radiokön, Piper, ljudcache och uppspelning. |
| `radio_effekt.py` | Teamradioljudet. Inställningar överst i filen. |
| `ptt.py` | Push-to-talk (ratt eller tangent) och Vosk. |
| `replikbank.py` / `replikbank.xlsx` | Alla repliker och mallar. Redigera i Excel. |
| `installningar.py` | Allt du kan ställa in. |
| `simulator.py` / `paketbyggare.py` | Kör ett simulerat race utan spelet. |
| `tests/` | Automatiska tester (`python -m unittest discover -s tests -t .`). |
| `uttal_test.py` | Läser upp förarnamnen med ingenjörens röst. Prova en ny stavning: `python uttal_test.py Verstappen Fer-stappen`. |
| `igenkanning_test.py` | Kör dina inspelningar genom alla Vosk-modeller som finns (med `facit.txt`: träffar per modell). |
| `telemetri_live.py`, `telemetri_test.py`, `rost_test.py` | Små felsökningsverktyg. |

## Hur ett varv fungerar

Huvudloopen tar emot paket (max 0,1 s väntan), avkodar dem och hanterar händelser. Var fjärdedels sekund kontrollerar den om du kör aktivt (sessionstiden rör sig, du är på banan, du har fart). Är du inte aktiv är radion tyst, utom svar på frågor du ställer.

Taligenkänning, tangentbord och textläge lämnar bara över det du sagt via en kö. Radion spelar i en egen tråd och meddelar tillbaka när något faktiskt har spelats. All övrig logik körs i huvudtråden, så två delar kan aldrig ändra samma sak samtidigt. Ett fel i en del skrivs ut men stänger inte programmet.

## Radion

### Prioritet

| Prio | Typ | Väntar högst |
|---|---|---|
| 1 | Kritiskt: safety car, röd flagg, skada, VSC | 12 s |
| 2 | Strategi, depåpåminnelse, svar till dig | 15 s |
| 3 | Vanlig raceinfo | 8 s |
| 4 | Uppmuntran, skämt (bara när inget annat väntar) | 5 s |

### Regler

- Kritiskt avbryter allt som inte är kritiskt.
- Det som får gå klart (startraden på griden, målgången) avbryts inte när radion tystas vid startljus, paus eller sessionsbyte.
- Allt kontrolleras **igen precis före uppspelning**: om det hunnit bli för gammalt, om situationen ändrats (t.ex. placeringen), om nyare info om samma ämne kommit, om du trycker på PTT. Det spelar roll eftersom rösten kan ta en stund att räkna fram.
- När du trycker PTT tystnar ingenjören (utom kritiskt) och gammalt i kön rensas. Medan du håller knappen börjar inget nytt spelas. Kritiskt som kommer under tiden väntar och får tillbaka tiden du pratade.
- När du släpper får bara svaret till dig, eller något kritiskt, börja under 3 sekunder.
- När han har ställt en fråga får bara kritiskt börja under 6 sekunder, så att du hinner svara. Svaret kommer efter en naturlig paus på 1,2–2,2 s.
- Minst ett anrop per minut under aktiv körning (40–50 s tystnad, aldrig över 57 s), om du inte sagt *leave me alone*.
- Vid flashback, sessionsbyte och paus töms kön.

## Ingenjören säger aldrig något han inte vet

- Värden från spelet sägs som fakta: placering, avstånd, däckslitage, bränslemarginal (MFD-värdet), temperatur, väder, depåfönster.
- Det programmet räknar ut sägs som uppskattningar: slitage per varv, slitage vid målgång ("by our numbers"), när däcken når 70 %, trender i avstånd och tempo.
- Värden som är äldre än 10 sekunder räknas som saknade. Då svarar han "No data on that yet" i stället för att läsa upp gamla siffror.
- Okänd däckålder nämns inte (0 varv sägs bara när spelet säger 0).
- Planer (A/B/C) som du säger noteras av ingenjören, men han påstår inte att något ändrats i spelet. Har du inte valt plan nämner han ingen.
- Spelet skickar vädret (himlen) men inte hur blöt banan är. Därför frågar han om greppet i stället för att bestämma. Konsolen visar spelets eget värde när det ändras: `[vader] spelet skickar 5 (a storm)`.

## Det du kan säga

Håll knappen, säg frasen, släpp. Exempel (Vosk-modellen är amerikansk, därav "tires"):

| Du säger | Ingenjören |
|---|---|
| radio check / can you hear me | Före racet: bekräftar och peppar. Mitt i racet: bekräftar och ger placering, varv och avstånd framåt. Träning/kval: bekräftar. |
| how are my tires / tire wear | Slitage, typ, ålder, värsta hjulet, takt |
| what's the gap ahead / who's in front | Avstånd och trend framåt |
| who's behind me / gap behind | Avstånd och trend bakåt |
| gap to the leader | Avstånd till ledaren |
| what's my position / where am i | Placering och varv |
| how's my pace / what was my last lap | Senaste varv, jämfört med snitt och förra stinten |
| how many laps left | Varv kvar (eller minuter i träning/kval) |
| what's the weather / is rain coming | Väder nu och prognos |
| how's the track / track temperature / how's the grip | Ban- och lufttemperatur, väder nu |
| how's the fuel | Bränslemarginal från MFD |
| can we make it to the end / will the tires last | Bränsle och uppskattat slitage vid flaggan |
| when should we pit / pit window | Spelets depåfönster och uppskattning |
| should we box | Råd utifrån däck, väder, safety car |
| box this lap / box box | Planerar stopp (kan avråda om däcken är fräscha) |
| box anyway | Stopp trots avrådan |
| cancel the box / stay out | Stryker stoppet |
| what's the plan / plan a, b, c | Noterar eller berättar din plan |
| leave me alone / be quiet | Bara viktigt i 5 minuter |
| retire / I want to retire / abort race | Bekräftar att ni bryter. Spelet bryter du själv. Hörde han osäkert (under 0,70) frågar han först: "Retire the car, are you sure?" |
| say again / repeat that / come again | Upprepar hans senaste replik |
| I spun out / I had a spin / spin | "Copy. Get it pointed the right way and watch your mirrors." |
| talk to me | Normal radio igen |
| any damage / how's the car | Skador |
| any penalties / how many warnings / track limits | Straffsekunder, obetalda straff, antal varningar |
| what lap is it / lap | Varv nu av totalt |
| where am I losing time / sectors / sector times | Senaste varvet mot dina bästa sektorer, och mot bilen framför |
| how long will the tires last / how many laps on these tires | Beräknat: varv tills det mest slitna däcket når 75 % |
| tire temps / brake temps | Däckens stomme fram och bak, bromsarna (utjämnat över några sekunder) |
| brake bias | Spelets bromsbalans (procent fram) |
| understeer / oversteer / the rear is loose / rear end / lost the rear / no front grip (+ on entry / mid corner / on exit) | Balansråd. Utan kurvdel frågar han: "Entry, mid-corner or exit?" |
| locking the fronts / locking the rears / locking up / wheel spin | Balansråd |
| what tires is he on / what tires is the car behind on | Rivalens däck och ålder mot dina |
| how many stops / do we need to pit / one stop or two | Beräknat: stopp kvar och ungefär vilket varv, plus spelets depåfönster |
| how's the battery / battery / energy / deploy mode | Energi i batteriet, läge, använt och skördat detta varv (spelets värden), och trenden vid linjen (beräknat) |
| team orders / tell him to let me through / let me through | Svar om stallorder (du får köra, eller håll placeringarna om det gäller) |
| what do you mean / I don't understand | Upprepar senaste repliken |
| debrief / how did the race go | Berättelsen efter racet (även i menyn efteråt) |
| push mode / save tyres / back to normal | Byter läge: fler avstånd, mer om däcken, normalt |
| virtual position / where will I be after the stops | Beräknad placering när alla stannat |
| can I catch him | Beräknat: när du är ikapp bilen framför, eller hur mycket som fattas |
| target lap / ideal lap | Time trial: summan av dina bästa sektorer |
| is overtake available / overtake / can I use overtake | Aktivt, tillgängligt, om hur många meter, eller avstängt av race control |
| what's the damage / damage report | Skador |
| the car feels bad / no grip / losing grip | Förklaringen om den syns i data (skada, kalla eller slitna däck), annars: "What's it doing, understeer or oversteer?" |

**Kände han inte igen meningen** men den liknar en känd fras (minst 60 %) frågar han "Did you mean check tires?". "Yes" kör frasen, "no" ber dig säga om. Kommandon (box, avbryt, plan, tyst, retire) gissas aldrig fram.

**Hörde han ingenting alls** (minst 1 s ljud) lyssnar han en gång till på samma ljud, med lite tystnad runt och flera alternativa tolkningar. Hittar han en känd fras frågar han "Did you mean check damage?". Samma regel: kommandon gissas aldrig.

**Modellen:** `VOSK_MODELL = "auto"` tar `vosk-model-small-en-us-0.15`. Den större lgraph-modellen hörde din röst sämre (testat 2026-11-02) och används inte. Jämför modeller med `python igenkanning_test.py`. Skriv vad du sa i `inspelningar\facit.txt` (`184123 = check damage`), så räknas träffarna. Obs: varje ny fras i listan ändrar hur Vosk tolkar de andra (en fras gjorde "check damage" till "check damage on"), därför testas dina inspelningar automatiskt.

**Mikrofonnivån:** når inspelningen nästan taket (topp cirka 98 %) varnar konsolen. Sänk då mikrofonnivån i Windows.

**Inspelningar:** varje radioanrop sparas som WAV i mappen `inspelningar`, med tid och vad han hörde i filnamnet. Bara de senaste 100 sparas, äldre tas bort automatiskt. Stäng av med `INSPELNINGAR = ""`. Inspelningen fortsätter 0,5 s efter att du släppt knappen (och börjar 0,3 s före), så att första och sista ordet kommer med.

**Säkerhet:** under 0,55 i säkerhet ber han dig upprepa. Innehåller ett svar både nej och box ("no, I want to box") ber han dig upprepa. "No box" är ett rent nej. Kommandon som ändrar något (box, avbryt, plan, tyst läge, och "yes" på box-frågor) kräver 0,70 och att inget ord i meningen var okänt för Vosk.

## Frågor från ingenjören

Ingenjören kan fråga om bilen, däcken, skador och väder. En fråga gäller först när den faktiskt har hörts, och i 30 sekunder. Svarar du inte glöms den. Svar som *yes / no / good / bad / not bad / no grip / they're gone* fungerar. Börjar du med ett frågeord (what, how, are …) räknas det som en ny fråga, inte som ett svar.

## Strategiregler

| Läge (spelets data) | Ingenjören |
|---|---|
| Lätt regn på slicks (i 45 s) | Frågar om greppet. Dåligt → erbjuder inters. |
| Kraftigt regn på slicks | Frågar om inters |
| Storm på slicks | Frågar om full wets |
| Storm på inters (i 20 s) | Frågar om greppet. Dåligt → erbjuder full wets. |
| Inters/wets, klart väder, ingen regnprognos 10 min (i 90 s) | Frågar om slicks, men säger att han inte ser banans fukt |
| "Box" med under 35 % slitage, inget SC, ingen skada, rätt däck | Avråder en gång (40 s), säger återinträdesplats |
| Safety car/VSC och minst 25 % slitage | "Cheaper stop now" |
| Slitage minst 65 % | Rekommenderar stopp |
| Sista varvet | Avråder från stopp |

Samma väderfråga ställs högst var femte minut.

## Flaggor, spinn och variation

- **Flaggor** (spelets flagga för din bil): gul säger han efter 1 s, med kritisk prioritet och bara en gång även om flaggan blinkar. Grön säger han efter en gul som han sagt och som varat minst 3 s. Blå (du blir varvad) högst var 20:e sekund.
- **Din egen gula flagga:** har du de senaste 10 sekunderna haft minst 3 hjul på grus, gräs, sand, lera eller sten, eller kört under 30 km/h i racet (inte i depån, inte under SC/VSC, inte de första 15 s efter starten), är den gula flaggan din egen. Då säger han ingen gul flagga och ingen grön efteråt, bara "You okay? Rejoin safely" (högst var 30:e sekund, inte om han nyss pratat om skada eller kontakt).
- **Regnet:** han säger när regnet börjar, ökar, minskar eller slutar (när spelets väder hållit i 8 s). Vädret när du kör ut räknas inte som ett byte. När det regnar nämns vädret oftare i rutinradion.
- **Spinn eller stort tapp:** tappar du 3 eller fler placeringar inom 25 s kommer en lugnande replik i stället för en per omkörning, och sedan frågar han hur bilen känns. Tar du tillbaka 3 placeringar berömmer han det. Under starten väntar han tills de första 20 s gått. Placeringar som byts vid depåstopp räknas inte.
- **Variation:** de vanligaste replikerna har 6–9 varianter. Avstånd formuleras olika när de är under 1 s och 10 s eller mer. Rutinradion börjar ibland med "Okay." / "Right." och slutar ibland med "Keep pushing.", men aldrig samma inledning två gånger i rad. Andelen styrs av `INLEDNING_ANDEL` och `AVSLUTNING_ANDEL` i radioplan.py.

## Straff, varningar och kontakt

Källor: spelets händelser PENA, COLL, DTSV och SGSV, och straffräknarna i LapData.

- **Siffror kommer bara från spelets räknare** (`m_penalties`, `m_cornerCuttingWarnings`). PENA-fältet `time` används aldrig, eftersom specen inte definierar det tydligt. Kommer räknaren inte inom 2 s sägs straffet utan siffra.
- **Tidsstraff, drive-through och stop-go** sägs med orsak, till exempel "5 second time penalty for causing a collision". Har du flera straff sägs totalen.
- **Påminnelse** kommer bara när spelet skickar en ("serve within n laps" eller "serve this lap"). När straffet är avtjänat säger han det. Efter en drive-through säger han inte "Good stop".
- **Med obetalt straff** avråder han inte från box, och "should we box" svarar att straffet måste tas först.
- **Track limits:** "warning number N" med spelets antal. Strukna varv nämns bara i träning och kval.
- **Andra varningar:** blå eller gul flagga, safety car med flera. Han säger också om ni är nära diskvalificering.
- **Rivaler:** straff för bilen precis framför eller bakom.
- **Kontakt:**
  - Låg grad: tyst.
  - Medel: en kort rad.
  - Hög: frågar hur bilen känns.
  - Kom ett skadeanrop sägs bara det.
  - Under starten och i depån slängs kontakter.
  - Fick du inget straff för kontakten inom 8 s: "We'll ask the stewards to look at that one with Verstappen."
  - Får den andra föraren straff eller varning för att ha kört på dig: "Stewards have given Verstappen a warning for that one. Not your fault." (Bara när spelet säger det.)
- **Under starten och i depån** sparas straffen och sägs efteråt.
- **Spelmekanik** (flashback, återställning till banan, retry) nämns aldrig.

## Sektorer

Källa: spelets Session History (paket 11). Det ger varje bils sektortider per varv och bästa sektorer.

- **Efter varje rent varv** jämför han dina tre sektorer med dina bästa sektorer. Tappar du minst 0,2 s säger han var: "Lost four tenths in sector 2 that lap." Sätter du personbästa i en sektor (men inte hela varvet) säger han det.
- **Bilen framför (inom 3 s):** "Verstappen gains three tenths on you in sector 3. You're two tenths quicker in sector 1."
- **Varv som inte räknas:** ogiltiga varv (varvet eller någon sektor), depåvarv och varv med safety car eller VSC.
- **Bara ditt senaste varv,** och bara data som är nyare än 10 s.
- **Sektorinfo ingår i rutinradion.** Ett tapp på minst en halv sekund går före det mesta. Samma varv sägs bara en gång.

## Däcken (fas 2 steg 3)

Källa: spelets CarTelemetry (stommens temperatur, bromsar), CarStatus (bromsbalans) och CarDamage (slitage, däckskada, blåsor). Temperaturerna jämnas ut över cirka 6 s, eftersom de svänger i varje kurva. Gränserna är programmets bedömning, inte spelets.

- **För varmt:** ett däck vars stomme är över 110 °C i 20 s. "The front left is running hot, 114 degrees."
- **För kallt:** en axel under 80 °C i 20 s. Inte på utvarvet (däckålder 0) och inte under SC/VSC.
- **Safety car:** kalla däck (under 80 °C i 10 s) sägs en gång per SC-period. "Keep the heat in the tyres."
- **Bara slicks.** Spelet säger inte vilket fönster inters och wets har, så där sägs inga temperaturvarningar. Du kan fortfarande fråga om temperaturerna.
- **Blåsor:** när ett däck når 10, 30 eller 50 %, en gång per steg.
- **Däckskada:** ökar den minst 25 procentenheter sägs det direkt.
- **Hur länge däcken räcker:** din slitagetakt i den här stinten (minst två varv) framskriven till 75 %. Ingår i däcksvaret och i rutinradion.
- **Temperaturvarningar** högst var 60:e sekund, och samma sak högst var 4:e minut.
- **Time trial:** däcken slits inte där, så han säger inget om slitage. Frågar du om däcken får du temperaturerna.

## Bästa tiden

- **Giltiga varv:** spelets Session History (paket 11) avgör om ett varv var giltigt. Programmets egen bedömning under varvet rättas efter spelet, och skillnader syns i konsolen: `[varv] varv 13 (71.689): spelet sager giltigt, programmet hade ogiltigt`.
- **Strukna varv** (träning, kval, time trial): när spelet stryker ditt varv för track limits, corner cutting eller väggkörning säger han det direkt ("Lap deleted, track limits."), också när spelet anger det "utan orsak". Varvtiden efteråt får "that one won't count". I race sägs inget.
- **Snurr och avåkningar:** har du haft minst 3 hjul utanför banan, eller stått nästan still, under varvet får varvtiden "Looked like you had a moment on that lap". Är ett rent varv minst 3 s över bästa utan att något syntes frågar han "Did something happen?". Varv med snurr, och varv mer än 2,5 s över bästa, räknas inte in i snittet som nästa varv jämförs med.
- **Time trial:** bästa tiden i sessionen och ditt personbästa tas direkt från spelets Time Trial-paket (paket 14), med tusendelar. Nytt personbästa: "New personal best! 1 11.689, 0.211 quicker than before." Nytt bästa i sessionen (men inte PB) sägs också. Efter en varvtid säger han bästa i sessionen och ditt PB.

**Balansråd.** När du säger vad bilen gör får du ett råd om sådant du kan ändra under racet: bromsbalans, diff och körstil.

| Du säger | Råd |
|---|---|
| understeer on entry | Bromsbalans bakåt (han säger din nuvarande) |
| understeer mid corner | Körstil: tålamod på gasen |
| understeer on exit | Mindre diff (öppnare) |
| oversteer on entry | Bromsbalans framåt |
| oversteer mid corner | Körstil: mjuk ratt, inte för tidigt på gasen |
| oversteer on exit | Körstil: mjukare gas, växla upp tidigare |
| locking the fronts / rears | Balans bakåt / framåt |
| wheel spin | Körstil, och en klick mer diff för grepp |

Om data förklarar problemet säger han det också: skada på vingen, golvet eller diffusorn (minst 20 %), slitna däck på den axeln (minst 40 %) eller för varma eller kalla däck. Råden är allmänna inställningsråd. Han vet inte din diff, bara bromsbalansen. Svarar du "understeer" på "How's the car?" får du råd i stället för "noted".

**Setupråd i garaget (träning och time trial).** Där kan du ändra hela setupen mellan runs, så han föreslår setupändringar för nästa run i stället, med dina nuvarande värden från spelet: "Copy, mid-corner understeer. For the next run: Front wing up, 28 to 30. Soften the front anti-roll bar, 10 to 8. Change one thing at a time." I kval och race gäller racerådet ovan.

| Du säger | Setupråd |
|---|---|
| understeer on entry | Bromsbalans bakåt 1, framvinge +2 |
| understeer mid corner | Framvinge +2, främre krängningshämmare −2 |
| understeer on exit | Diff på gas −5 %, framvinge +2 |
| oversteer on entry | Bromsbalans framåt 1, diff av gas +5 % |
| oversteer mid corner | Bakvinge +2, bakre krängningshämmare −2 |
| oversteer on exit | Bakre fjädring −2, bakvinge +2 |
| locking the fronts / rears | Bromsbalans bakåt / framåt 1, bromstryck −5 % |
| locking up | Bromstryck −5 % |
| wheel spin | Bakre fjädring −2, diff på gas +5 % |

Ett värde som redan är vid gränsen hoppas över. Har spelet inte skickat setupen säger han samma råd utan siffror. Konsolen visar setupen när den kommer eller ändras: `[setup] vingar 28/25, diff 60/50 %, ...`. Råden är allmänna setupråd.

## Skador

- **När en del skadas** (minst 10 procentenheter mer) säger han vilken och vad den brukar göra: "Front left wing damage, 25 percent. You'll probably feel some understeer." Frågan om hur bilen känns kommer sist.
- **Svaret på "how's the car"** får samma sak för den värsta delen.
- **Effekterna** är allmän F1-kunskap, inte spelets siffror, och sägs från 10 % skada: framvinge (understyrning), bakvinge och diffusor (mindre bakgrepp i snabba kurvor), golv (mindre downforce, märks mest i snabba kurvor), sidokåpa (liten förlust), växellåda och motor (skona dem).

## Rivalerna (fas 2 steg 4)

Källa: spelets LapData (depåstatus, placering, varvtider) och CarStatus för alla bilar (däckblandning och ålder).

- **Bilen framför eller bakom kör in i depån:** "Hamilton is pitting." För bilen framför, om du inte själv ska boxa: "Push now, this is your chance."
- **3 s efter hans utfart:** placering och om han är framför eller bakom dig, och däcken om de är nya: "Hamilton is out on hards in P6, behind you."
- **Undercut-hot:** kom han ut bakom dig, och är hans första hela varv efter utvarvet minst 0,8 s snabbare än ditt senaste varv (och du har inte stannat): "Hamilton is 1.4 seconds a lap quicker on the new hards. Undercut threat."
- **Däckskillnad i rutinradion:** bilen framför eller bakom inom 3 s, med annan blandning eller minst 5 varvs skillnad i ålder.
- Rivaler följs inte medan du själv är i depån.

## ERS och overtake (fas 2 steg 7)

Källa: CarStatus (energi, läge, skördat och använt detta varv), CarDamage (ERS-fel), CarTelemetry2 (overtake för alla bilar) och händelserna OVEN/OVDI.

- **Race control** slår på eller av overtake: "Overtake mode is enabled." / "Overtake mode is disabled."
- **Overtake tillgängligt** (spelet) och bilen framför inom 1,2 s: "Overtake available on Verstappen. Use it." Högst en gång per varv.
- **Försvar:** bilen bakom, inom 1,0 s, slår på overtake: "Norris is using overtake behind. Defend." Högst var 30:e sekund.
- **ERS-fel:** kritiskt anrop.
- **Batteriet vid mållinjen:** batteriet töms och laddas på varje raksträcka, så ögonblicksvärdet säger inget. Han mäter i stället energin vid mållinjen varje varv (spelets värde). Sjunker den minst 0,3 MJ per varv över 3 varv (beräknat): "Battery's trending down, about 0.4 a lap." Högst var 5:e minut. Depå- och SC-varv bryter jämförelsen.
- **Attack och försvar:** när bilen framför eller bakom kommer inom 1 s säger han om batteriet vid linjen är friskt (över 70 % av sessionens högsta) eller lågt (under 30 %). Högst var 3:e minut per sida.
- Inget av detta sägs under starten, i depån eller på slutet av sista varvet.

## Strategimotorn (fas 2 steg 6)

Allt är beräknat och sägs som uppskattning ("by our numbers"):
- Slitagetakten i stinten (minst två varv) framskriven till 75 % ger när däcken är slut.
- Räcker de inte till flaggan räknas antalet stopp, med antagandet att nästa set slits lika fort.
- Exempel: "By our numbers that's one more stop. These tyres are done around lap 16."
- Spelets depåfönster sägs bredvid som fakta.
- Regnar det, eller passar däcken inte vädret, säger motorn inget. Då styr vädret.
- I rutinradion kommer planen när stinten har minst 3 varv, och igen när antalet stopp eller varvet ändras. Inte när box redan är bestämd och inte de sista 3 varven.

## Minne per bana

En liten fil per bana i mappen `minne` (spelets bana-ID). Bara spelets värden sparas.
- **Race:** bästa racevarv, senaste placering och startplats, svagaste sektorn per race och uppmätt depåförlust. Före starten: "Last time here you finished P4 from P9." Slår du rekordet: "That's your best ever race lap here." Samma svaga sektor i minst 2 race nämns en gång per race.
- **Time trial:** bästa sektorer någonsin (för målvarvet) och vingarna när du satte ditt PB.

## Körcoachning

Var 10:e meter sparas tid, fart och broms. Efter varje rent varv jämförs det i bitar om 200 m mot ditt bästa rena varv i passet. Den bit där mest tid gick (minst 0,12 s) beskrivs:
- **var:** tidigt, mitt i eller sent i sektor 1–3 (spelet vet inte var kurvorna är)
- **varför:** tidigare inbromsning (minst 15 m), lägre minimifart eller lägre fart ut (minst 5 km/h).

Sägs i rutinradion efter varvet och på "where am I losing time".

## Time trial

- **Delta mot PB** efter sektor 1 och 2: spelets sektortider mot spelets PB-sektorer. Stäng av med `TT_DELTA = False`.
- **Målvarv (beräknat):** summan av dina bästa sektorer någonsin. Sägs när den är minst 0,1 s under PB, och på "target lap".

## Adaptiv radio

- **Duell** (bil inom 1 s): rutinradion väljer bara det som rör kampen och det viktigaste.
- **Lugn sträcka** (ingen bil inom 3 s): kortare pauser.
- **Sista 3 varven** och efter två "quiet" i racet: längre pauser.
- Han pratar alltid minst en gång per minut.
- **Push/spara:** "push mode" ger fler avstånd och mer tempo, "save tyres" mer om däcken, "back to normal" återställer.

## Taktik i racet

- **Trafik:** varvade bilar 2–6 s framför dig på banan, högst var 45:e sekund.
- **Depåförlust (beräknad):** in- och utvarvet mot dina rena varv före stoppet.
- **Virtuell placering (beräknad):** efter ditt stopp räknas bilar framför som inte stannat och ligger närmare än depåförlusten som bakom dig.
- **Vi hinner ikapp (beräknat):** avståndet och närmandet per varv ger vilket varv du är ikapp, eller hur mycket som fattas vid flaggan.
- **Täck bilen bakom:** går bilen bakom (inom 3 s) in, frågar han direkt efter "Russell is in" om du vill boxa nästa varv. Bara i torrt väder, med minst 5 varv kvar, samma antal stopp och ingen box redan bestämd.
- **Regnets ankomst:** från spelets prognos, i minuter och (beräknat) varv. Igen vid 5 minuter.

## Berättelsen efter racet

5 s efter målgångsrepliken: 3–4 meningar om starten, det avgörande ögonblicket (stoppet eller varvet där du vann flest platser), en kontakt och målgången (placering mot start, snabbaste varv, stopp, straff). Den spelas klart även i resultatmenyn. "Debrief" ger den igen, även efteråt i menyn.

## Spelets idealvarv

Spelets strategi anger idealvarv och senaste varv för stoppet. Spelet skickar inte om du valt box i menyn, därför:
- varvet före: "Ideal lap for the stop is next lap."
- på idealvarvet: "This is the ideal lap for the stop. Box this lap?" Svarar du "yes" blir det box med påminnelse.
- sista varvet i fönstret, om du inte stannat: "Last lap of the pit window."

Inte i regn, inte när box redan är bestämd och inte när strategimotorn räknar med att däcken räcker till målet.

## Stallkamraten och stallorder

Stallkamraten läses från spelets team-ID. Spelets AI lyssnar inte på ingenjören, så order gäller alltid **dig**.
- **Kontakt med stallkamraten:** ingen domarrad och ingen "Not your fault". I stället: "Contact with Piastri. We'll deal with that after the race."
- **"Let him through":** han ligger precis bakom inom 1 s och är klart snabbare (0,4 s/varv två varv i rad) eller har minst 8 varv färskare däck, och ingen annan bil ligger inom 1,5 s bakom honom. Släpper du förbi: "Thanks, Chris." Efter 2 varv utan byte kommer en påminnelse, sedan inget mer.
- **"Hold positions":** de sista 5 varven, men tidigast andra halvan av racet. Ni ligger intill varandra inom 1,5 s och båda i poängen. Kör du om honom efter att du hört ordern: "Chris, we said hold positions." Byter ni plats innan ordern hörts sägs den inte.
- **Frågar du** om stallorder: "Negative, you're free to race him", eller "hold positions" om den ordern gäller.
- Stäng av med `STALLORDER = False` i installningar.py.

## Depåstoppet

- **Infarten:** "Limiter, limiter. Stay inside the line." eller med spelets hastighetsgräns, "Limiter on. Speed limit 80." (bara i race).
- **När stoppet är klart** och bilen rullar igen: vad som bytts (nya däck, ny framvinge) och spelets stopptid, till exempel "New front wing and fresh softs. 2.8 second stop." Nya däck = däckåldern blev 0. Ny vinge = vingskadan sjönk minst 10 procentenheter. Avtjänas ett straff vid stoppet sägs ingen stopptid. Ett tidsstraff sägs vid utfarten ("That's the 5 second penalty served. Out in P8."). Ett straff som bara väntar påverkar inte. Är depåfilen kort sägs stoppet ändå före utfartsraden.
- **Utfarten:** finns en bil på banan högst 250 m bakom dig när du passerar utfartslinjen varnar han direkt ("Norris coming, careful at the exit.").
- **4 s efter utfarten:** placeringen, bilen bakom om den är inom 2 s (om han inte redan varnat för den) och kalla däck om de bytts (i regn: "watch the white lines").
- I övrigt är radion tyst i depån, utom kritiskt och svar till dig.

## Depåpåminnelse

När du bestämt box påminner han vid 60 % av varvet ("Box this lap"). Påminnelsen räknas först när den faktiskt hörts. Blev den blockerad eller avbruten försöker han igen. Hörde du bekräftelsen sent på varvet räcker den som påminnelse. Missar du depån säger han det. En bekräftelse spelas inte om boxen hunnit strykas.

## Starten och målgången

**Formationsvarv:** F1 25 skickar "lamporna ute" (LGOT) när formationsvarvet börjar, utan startljus före. Det räknas inte som start. Under formationsvarvet:
- kommer hela genomgången
- är radion annars tyst
- sägs inga flaggor
- fungerar paus och flashback som vanligt.

Starten är startljusen (STLG) följda av LGOT.

**Före starten:** utan formationsvarv är griden bara cirka 1 s i F1 25, så han är tyst till starten (en rad hamnade alltid samtidigt som startljusen). Pepp före racet får du med "radio check" i menyn. Med formationsvarv ger ingenjören en kort genomgång. Den innehåller startposition, antal varv, däck, bana och väder och regnrisk inom en timme, om den finns. Sist kommer en rad som beror på startpositionen: pole, P2–3 (podiet), P4–10 (poäng) eller P11+ (jobba oss uppåt). Bara det spelet faktiskt skickat tas med. Genomgången räknas först när den hörts, och den sägs aldrig efter att startljusen tänts.

**Starten:** helt tyst under startljusen (STLG till LGOT) och de första 20 sekunderna efter. Kritiskt (safety car, skada, röd flagg) går alltid igenom. Annat, till exempel en regnprognos, sparas och sägs efteråt. Kommer du in mitt i ett lopp blir det ingen genomgång.

**Sista varvet:** ingen rutinradio på sista fjärdedelen av varvet, så att inget avstånd sägs precis före mållinjen.

**Efter målgång** beror tonen på placeringen: vinst (mycket glad), P2–3 podium (glad), P4–10 poäng, P11+ ("tough one"). Har du tagit minst två placeringar sedan starten säger han det också. Tappade placeringar nämns inte. Direkt efter kommer en kort genomgång: bästa varv (tid och varv), antal depåstopp och straffsekunder, till exempel "Quick debrief, Chris. Best lap a 1 31.2 on lap 3. One stop today." Bryter du loppet (Retire) kvitterar han det.

**Träning, kval och time trial:** varvtiden sägs 1,5 s efter mållinjen (inte på utvarv). Har spelet just gett ett PB eller sessionsbästa räcker den raden. Raderna finns i Excel under koderna `start_*` och `malgang_*`.

## Flashback, omstart och ny session

- **Flashback** (spelets FLBK-händelse): varv efter den tidpunkten glöms, kön töms, väntande frågor glöms och box-beslut eller planval efter flashback-punkten stryks. Beslut från före gäller fortfarande.
- **Ny session** (nytt sessions-ID eller SSTA-händelse): allt nollställs.
- **Målgång**: spelets CHQF betyder att ledaren tagit flaggan. Då säger han "last lap". Din egen målgång räknas när spelet sätter din status till *finished*, när du passerar mållinjen efter flaggan, eller när varvräknaren går förbi sista varvet. Målgångsmeddelandet sägs även om sessionen byts direkt.

## Radioljudet

Kedjan i `radio_effekt.py`: bandpass (cirka 350–3800 Hz) med diskantlyft runt 2,5 kHz → kompressor → lätt mättnad → brus och klick → nivå med 1 dB marginal.

| Inställning | Standard | Betydelse |
|---|---|---|
| `DISKANT` | 4.0 | Extra diskant i dB |
| `KOMPRESSION` | 6.0 | Kompressorns ratio (1 = av) |
| `MATTNAD` | 2.0 | Radions "grus". 8 ≈ det gamla ljudet (starkare men distorderat) |
| `BRUS` | 0.005 | Bakgrundsbrus |
| `SPRAK` | True | Klick i början och slutet |
| `STYRKA` | 1.0 | Slutvolym |

Ändrar du något skapas nya ljudfiler automatiskt. Cachefiler som inte använts på 30 dagar (`CACHE_DAGAR`) tas bort när programmet startar, så gamla röstinställningar inte ligger kvar och tar plats.

## Inställningar (`installningar.py`)

Röst: `ROST`, `TEMPO` (1.08, högre = saktare), `RADIO`, `VOLYM`, `TTS_TRADAR` (2 kärnor för rösten), `LJUDCACHE`, `CACHE_DAGAR` (oanvända cachefiler tas bort efter så många dagar, 30).
Telemetri: `PORT`.
PTT: `PTT_UDP_KNAPP`, `PTT_TANGENT`, `PTT_LAGE` (hall/tryck), `MAX_TAL_SEK`, `VOSK_MODELL` ("auto"), `MIKROFON`, `MIN_SAKERHET`, `MIN_SAKERHET_KOMMANDO`, `ANVAND_GRAMMATIK`, `INSPELNINGAR` (mapp för dina radioanrop, "" = av), `MAX_INSPELNINGAR` (100).
Radio: `TYSTNAD_MIN`, `TYSTNAD_MAX`, `TYST_LAGE_MIN`, `SKAMT_ANDEL`, `PAUS` (sekunder innan samma situation får sägas igen).
Stallorder: `STALLORDER`.
Minne och coachning: `MINNE` (mapp), `TT_DELTA`.
Loggfil: `LOGGAR` (mapp), `MAX_LOGGAR` (20).
Övrigt: `RESURS_LOGG_SEK`.

## Replikbanken

- **Situationer**: prioritet per händelse.
- **Repliker**: fasta repliker per situation (lägg till rader).
- **Mallar**: repliker med värden, t.ex. `Gap to {namn} is {gap}.` Använd bara variablerna i kolumn C. Testet `tests/test_mallar.py` kontrollerar att variablerna stämmer med koden.
- **Uttal**: namn som rösten säger fel och en stavning som låter rätt, till exempel Leclerc → Le Clair och Sainz → Sines. Bara hela ord byts, och bara i rösten. Konsolen visar namnet som i spelet. Nya stavningar ger nya ljudfiler automatiskt. Lyssna med `python uttal_test.py`.

## Belastning

Avkodningen tar cirka 7 µs per paket (under 0,5 % av en kärna även vid 60 Hz). Programmet körs med lägre prioritet än spelet. Det tunga är rösten (cirka 0,3 s per ny replik på 2 kärnor). Därför cachas alla repliker utan siffror, och `forgenerera.py` skapar dem i förväg.

## Testa utan spelet

```
python -m unittest discover -s tests -t .      (alla automatiska tester)
python race_engineer.py --text                 (fönster 1)
python simulator.py --fart 3                   (fönster 2)
```

Simulatorn börjar med 1 s på griden som i F1 25 (du startar P7), startljus och start, och kör sedan 20 varv med safety car, omkörning, skada, lätt och kraftigt regn, depåstopp, VSC, flagga och målgång. Scenariot har också:
- track limits-varning (varv 3)
- gul flagga (varv 4)
- kontakt och 5 s tidsstraff (varv 5)
- hård kontakt med skada (varv 9)
- straff för bilen framför (varv 11)
- blå flagga (varv 18) Tillval: `--formationsvarv`, `--ingen-start`, `--flashback`, `--rodflagg`, `--ny-session`, `--paus 30`.

## Felsökning

| Problem | Gör så här |
|---|---|
| "Fel format (2025)" | Sätt UDP Format till 2026 i spelet |
| Ingen data | Kör `telemetri_test.py` och se om paket kommer |
| "Kan inte lyssna på port 20777" | Ett annat program använder porten, stäng det |
| "Mikrofonen gick inte att öppna" | Programmet provar själv flera sätt (16 000 Hz, mikrofonens egen hastighet, andra ljudlager) och försöker igen var 10:e sekund. Står det kvar: stäng program som håller mikrofonen (röstchatt, Discord), slå av "exklusiv kontroll" för mikrofonen i Windows, eller sätt `MIKROFON` (en del av namnet, t.ex. `"Realtek"`, eller nummer från `--mikrofoner`). |
| Röstkommandon startar inte alls | `pip install vosk sounddevice` |
| Han ber dig upprepa ofta | Sänk `MIN_SAKERHET` lite, prata närmare mikrofonen |
| Rösten hackar i spelet | Sänk `TTS_TRADAR` till 1, kör `forgenerera.py` |
| För svag röst | Höj `MATTNAD` till 3–4 |


## Version ag (2026-11-07): taligenkänning, kurvor och setup

**Taligenkänningen i tre steg.**
1. Fraslistan (`ANVAND_GRAMMATIK`).
2. Nyckelord i meningen ("rear" + "loose" betyder överstyrning).
3. En fri tolkning av samma ljud när inget av det räckte (`FRI_TOLKNING`).

Steg 2 och 3 ger bara frågor och beskrivningar av bilen, aldrig kommandon. Det som inte förstods hamnar i `loggar\felhorningar.txt`. Förarnamnen i passet kan höras om de finns i Vosks ordlista: "where is Norris", "gap to Hamilton".

**Kurvor.** `hamta_kurvor.py` (en gång, med internet och `pip install fastf1`) skapar `kurvor.json` med riktiga kurvnummer. Kurvnamnen finns i `kurvor.py`. Utan filen numreras bromszonerna från ditt bästa varv. Coachningen jämför kurva för kurva: inbromsning, minimifart, gaspådrag och fart ut.

**Track limits i time trial och träning** sägs när spelets flagga för pågående varv visar ogiltigt. Upprepas de inom 150 m nämns att det är samma ställe.

**Setupjämförelse** (`setupjamfor.py`): varje run från garaget jämförs med förra runnen, sektor för sektor, när setupen ändrats.

**Retire** kräver alltid bekräftelse. Ingenjören ställer ingen ny fråga medan du pratar eller 8 s efteråt.


## Version ah (2026-11-08): strategin följer din plan

**Spelets depåfönster är din strategi** (du väljer den i menyn). Finns ett fönster planerar han alltid stoppet och avråder aldrig i fönstret. Varje varv i fönstret bedömer han "in nu" (undercut, sista varvet, planen) eller "ett varv till" (trafik när du kommer ut, tempo kvar i däcken). Allt finns i `strategi.py`. Utan fönster (sprint, korta race) styr slitaget som förut.

**Frågor:**
- "How's the car" kommer efter några kurvor, aldrig direkt efter en krock.
- "Not now" skjuter upp frågan.
- "I don't understand" stryker den.
- Om kurvdelen frågar han bara "entry or exit".

**Time trial:** track limits sägs med varvtiden, enligt spelets slutgiltiga besked.


## Version ak (2026-11-14): stämningar, jubel och flashback

**Rösten har stämningar.** Varje replik får en stämning efter vad den handlar om (replikens kod i replikbanken):

| Stämning | När | Rösten |
|---|---|---|
| lugn | allt annat | som förut (samma cache) |
| glad | omkörning, snabbaste varv, PB, vinst, pall | lite snabbare, 1,5 halvton högre, livligare, starkare |
| fokus | skada, straff, flaggor, sista varvet, försvar | jämnare, något snabbare |
| mjuk | tappad placering, krock, utbrytning | långsammare, något lägre, lugnare |

Piper har ingen inbyggd känsla. Stämningen görs med tempo, tonhöjd (rösten räknas fram långsammare och spelas sedan snabbare), Pipers variation (`noise_scale`, `noise_w_scale`) och styrka i radions begränsare. Värdena står i `STAMNINGAR` i `radio.py`. `STAMNING = False` i `installningar.py` stänger av. Lyssna med `python stamning_test.py` (filerna hamnar i `stamningsprov`).

**Jubel från garaget.** Vid vinst och pall mixas ett jubel från `ljud\jubel*.wav` in under rösten och ungefär en sekund efter. Det läggs efter radions kompressor (annars trycks jublet upp till nästan röstens nivå) men går genom samma filter, mättnad och brus, så det låter som att det kommer via mikrofonen. Nivån ställs med `JUBEL_DB` (standard -12, ungefär 10 dB under rösten vid vinst och 16 dB vid pall). Bara wav (8–32 bitar, mono eller stereo, valfri samplingsfrekvens). `JUBEL = False` stänger av.

**Flashback.** Skador, frågor och beröm som sagts före en flashback minns i 150 s (berömmet i ett varv), så samma sak sägs inte igen när du kör om samma bit.

**Taligenkänningen** byggs om i bakgrunden när förarnamnen kommer, inte vid nästa knapptryck. Loggen visar `[ptt] tolkat pa ...` och `[ptt] svaret borjade ... efter att du slappte knappen`.


## Version al (2026-11-15): stallchefen, fokus och ny röst

**Röster.** `ROST`, `TALARE` och `TEMPO` i `installningar.py` väljer ingenjörens röst (en_GB-vctk-medium, talare 69, tempo 1.75). Stallchefen är en annan talare i samma modell (`STALLCHEF_TALARE`, `STALLCHEF_TEMPO`). Han hörs efter vinst och pall och med högst en skarp order per race eller pass. Glad röst (lite snabbare och starkare) vid vinst, pall, PB, snabbaste varv och omkörningar.

**Fokus (`fokus.py`).** I time trial: tre ogiltiga varv i rad, lugn påminnelse efter krasch eller omstart, stallchefen vid tre krascher på 3 minuter, jämnhet i sektorerna och en sammanfattning av runnen i garaget. I race: skarp order om track limits på slutet och push på sista varvet när pallen är nära. Red mist (rattkorrigeringar) skrivs bara i loggen.

**Race.** Försvar med sektorn och kurvan där bilen bakom är snabbare, däcktaktik i ord, en rad om första varvet och ett mål från minnet före start.

**Samtal.** Personlig radio check (bana, förra resultatet, regn) och interna skämt om kurvor du ofta går utanför i (sparas i minnet per bana).


## Version am (2026-11-15)

**Loggrader för körstil** (ingenjören säger inget än): `[red mist]`, `[gas+broms]`, `[vaxling]`, `[motor]` och `[tryck]` per varv. Varv med flashback, depå eller avåkning räknas inte. När vi sett dina siffror sätts gränserna, och sedan börjar ingenjören säga till.

**Repliker mellan passen:** de senast använda sparas i `minne\senaste_repliker.json`, så samma rad inte kommer först varje pass.

**Kurvor:** `hamta_kurvor.py` hämtar kurvnummer från MultiViewers öppna bandata utan F1-konto. Vid start står hur många banor som har kurvnummer.


## Version at (2026-12-05): red mist, träning och utveckling

**Körstil på radion.** Red mist jämförs med ditt vanliga antal rattkorrigeringar per varv: passets snitt, eller banans minne från tidigare pass när passet är kort. Ingenjören säger till vid sektorgränserna och vid mållinjen, högst tre gånger per pass. Efter en flashback räknas resten av varvet om det är minst 40 %. Gas och broms samtidigt nämns med kurvans namn, en gång per kurva.

**Kurvnamn.** `kurvor.json` (MultiViewer) mäts i tiondels meter. Gränsen för närmaste kurva (`KURVA_NARA`, 150 m) räknas om till filens enhet.

**Träningsprogram (`traning.py`).** I time trial: säg "give me a focus run" eller "what should I work on". Ingenjören väljer sektorn med mest kvar, ger målet (din bästa sektor) och utvärderar efter tre rena varv eller när du kör in i garaget.

**Utveckling per bana.** Passets bästa varv sparas i minnet per bana, för race och time trial var för sig. "Am I getting quicker?" jämför med tre pass sedan. I time trial säger han det själv en gång per pass när ett nytt passbästa är tydligt snabbare.

**Radion.** Eko från högtalarna (bitar av det ingenjören just sagt) får inget svar. Inget svar om spelet pausas eller gör en flashback under knapptrycket. Upprepningskollen vid "Avslutat" räknar även enskilda meningar.
