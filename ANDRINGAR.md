# Kodgranskning och åtgärder – 2026-10-24

Underlag: alla programfiler, `replikbank.xlsx` och EA:s officiella specifikation *Data Output from F1 25: 2026 Season Pack, version 1.2*. PDF:en *Race Engineer – så fungerar allt* fanns inte i zip-filen. Den är ersatt av `DOKUMENTATION.md`, som är skriven utifrån den färdiga koden.

## Bekräftade fel (rangordnade)

Varje fel nedan är reproducerat mot originalkoden eller visat med test, och har sedan rättats. Testet som skyddar mot att felet kommer tillbaka står inom parentes.

### Kritiska – funktion fungerade inte

1. **Röstkommandon kraschade (A).** `Samtal._svara()` skickade `fordrojning` till `Radio.sag()`, som inte tog emot det argumentet. Det gav `TypeError` vid varje svar. I textläget dog dessutom inläsningstråden. Nu har radiokön fördröjda svar (1,2–2,2 s) som inte blockerar telemetrin. (`test_samtal`: alla fraser ger exakt ett svar, svarets paus.)
2. **`Rapporter.bana()` saknades (B).** Den gav `AttributeError` vid frågor om banan och greppet. Nu finns den, och den använder ban- och lufttemperatur plus väder från spelet. Lufttemperaturen (`m_airTemperature`, byte 31) lästes inte alls tidigare. (`test_bana_med_riktiga_varden`)
3. **Obesvarade frågor gick aldrig ut.** `fraga` rensades bara när du pratade nästa gång. Efter en obesvarad fråga (t.ex. efter en skada) ställde ingenjören därför aldrig någon fler väder- eller däckfråga under racet. Hittades i det simulerade racet. (`test_obesvarad_fraga_glöms…`, `test_helt_race`)

### Allvarliga – fel information eller farliga beslut

4. **Frågor räknades som ställda innan de hörts.** Om frågan slängdes (PTT, för gammal, avbruten) väntade ingenjören ändå på svar, så ett "yes" kunde boxa på en fråga du aldrig hört. Nu gäller frågor, följdfrågor och "bekräftelse = påminnelse" först när de spelats. (`test_fragan_som_aldrig_hördes_galler_inte` med flera)
5. **Depåpåminnelsen kunde försvinna (D).** `box_paminnt` sattes även när radion var blockerad, när PTT rensade kön eller när påminnelsen blev för gammal. Nu sätts den när påminnelsen faktiskt spelats, och annars försöker han igen. (`Depapaminnelse`, 4 tester)
6. **Dubbel eller motsägande depåradio.** Om bekräftelsen fortfarande väntade på sin paus köades även påminnelsen, så du hörde "box box" två gånger. En bekräftelse kunde också spelas efter att boxen redan strukits. (`test_bekraftelse_sent…`, `test_bekraftelse_spelas_inte_om_boxen_redan_strukits`)
7. **Föråldrade meddelanden (C).** Giltighetstid och villkor kontrollerades bara före röstsyntesen. Nu kontrolleras de igen precis före uppspelning, och dessutom om nyare info om samma ämne har kommit och om PTT trycks. (`test_radio`, 16 tester)
8. **Ingenjören kunde prata medan du pratade.** Inget hindrade nya meddelanden medan PTT hölls, och rutinmeddelanden kunde hinna före svaret till dig. (`test_ptt_*`, `test_svar_har_fordrojning…`)
9. **Kritiskt meddelande tappades.** När safety car och röd flagg kom samtidigt hann den röda flaggans livstid (6 s) gå ut medan safety car-meddelandet spelades. Livstiden för prio 1 är nu 12 s. (`test_flera_handelser_samtidigt_kritiskt_forst`, 60 slumpfrön)
10. **Fel målgång.** CHQF betyder enligt specen att flaggan visats, vilket gäller ledaren. Ingenjören sa ändå "chequered flag, P5" mitt i ditt sista varv. Nu ger CHQF "last lap", och din egen målgång kommer från resultatstatus *finished*. (`test_flaggan_ger_sista_varvet…`)
11. **Saknade värden presenterades som riktiga (E).** Okänd däckålder blev "0 laps old", och gammal data (paket som slutat komma) lästes upp som aktuell. Nu nämns okänd ålder inte, och data äldre än 10 s räknas som saknad. Beräkningar sägs som uppskattningar ("by our numbers"). (`test_dack_utan_kand_alder…`, `test_gammal_data…`)
12. **Flashback (G).** Bara varvhistoriken justerades, och bara om man spolade över mållinjen. Nu används spelets FLBK-händelse: kön töms, väntande frågor glöms, och box-beslut, planval och beslutslogg efter flashback-punkten stryks. Sena radioåterkopplingar kan inte heller återuppliva gamla frågor. (`FlashbackOchSession`, 6 tester)
13. **Sessionsbyte** tömde inte radiokön, och SSTA nollställde inte varvräknaren, vilket kunde ge en falsk "flashback". (`test_sessionsbyte…`, `test_ssta_utan_nytt_id`)
14. **Regnstrategi.** All typ av regn (även lätt) på slicks behandlades som "fel däck → inters", och klart väder på inters som "fel däck", trots att spelet inte rapporterar hur blöt banan är. Nu gäller detta:
    - Vid lätt regn frågar han om greppet.
    - Vid kraftigt regn föreslår han inters, och vid storm wets.
    - Vid upptorkning frågar han, och bara om prognosen är torr. Han säger då själv att han inte ser banans fukt.
    
    (`Vader`, 6 tester)
15. **Påståenden om spelet.** "We're running plan A" sades även om du aldrig valt plan, och "switching to plan B" lät som om spelet ändrats. Nu används formuleringar som "noted". (`test_plan_utan_val…`)

### Övriga

16. **Trådar.** Samtal (taligenkänningstråd) och radioplan (huvudtråd) ändrade samma tillstånd utan lås. Nu körs all logik i huvudtråden.
17. **Undantag kunde avsluta programmet.** Huvudloopen saknade skydd. Nu skrivs felet ut och programmet fortsätter. Taligenkänningens tråd kunde dö tyst. Port upptagen ger nu ett begripligt meddelande.
18. **Säkerhet i röstkommandon.** Box, avbryt, plan, tyst läge och "yes" på box-frågor kräver nu säkerhet 0,70 och inga okända ord. "Are the tires okay?" tolkas inte längre som svaret "okay". "Not bad" betyder bra. "Plan A" första gången gav felaktigt "already on plan A".
19. **Bil bakom/framför.** Utgångna eller diskvalificerade bilar räknades som bilen bakom dig. Nu räknas bara aktiva bilar och bilar som gått i mål.
20. **Personbästa** kunde utlösas av en varvtid på 0.
21. **Radioljudet.** `KOMPRESSION = 8` (filen anger själv intervallet 1–4) var en tanh-klippare. Uppmätt: 38 % distorsion på en ren ton, 1,6–4 % av proverna i klippnivå och 4–10 gånger mer energi över 6 kHz. Bara det steget är bytt, mot en kompressor (6:1) och lätt mättnad (`MATTNAD = 2`). Resultatet är 6,6 % distorsion, ingen klippning och 1 dB marginal mot överstyrning när Windows omsamplar ljudet. Talet blir cirka 3,5 dB tystare. `MATTNAD = 3–4` ger mer styrka om det behövs. Filter, diskant, brus och klick är oförändrade. (`test_ljud`, även med riktig Piper)
22. **Ljudcachen** kände inte av ändringar i effektens beräkning. Nu finns `EFFEKT_VERSION` i cachenyckeln, och trasiga cachefiler skapas om.
23. **Mallar.** 13 mallar fanns bara som reserv i koden. Nu finns alla i Excel, och ett test kontrollerar att varje mall, variabel och kolumn C stämmer med koden.

## Tillägg efter första körningen i F1 25

24. **Mikrofonen öppnades bara ett sätt (Windows, MME, 16 000 Hz).** Det gav `PaErrorCode -9999 [MME error 1]` och då var röstkommandona avstängda hela passet, medan `[ptt] lyssnar ...` ändå skrevs ut. Nu provar programmet 16 000 Hz, mikrofonens egen hastighet och samma mikrofon via andra ljudlager (DirectSound, WASAPI). Vosk får den hastighet som faktiskt används (kontrollerat med riktiga Vosk: samma igenkänning vid 16, 44,1 och 48 kHz). Går inget, försöker en vakt igen var 10:e sekund, och den öppnar även igen om mikrofonen slutar fungera under körning (tidigare misstanke, nu åtgärdad). (`test_mikrofon`, 5 tester med ett simulerat Windows-ljudsystem)
25. **Diagnostik.** Konsolen visar nu vilken mikrofon och hastighet som används, om något hördes men inte kändes igen, och när spelet ändrar din resultatstatus (för att kontrollera målgången).

26. **Brottstycken kunde ge depåstopp.** "me to box" (troligen "time to box") gav ett box-beslut med säkerheten 0,79. Nu måste kommandon som ändrar något, och "ja" på box-frågor, vara en hel känd fras. Annars ber ingenjören dig upprepa. (`test_brottstycke_*`)
27. **Fler fraser** som användes i riktig körning: time to box, do you want me to box, pit window, check tires, check for damage, how is the car med flera.
28. **Kvittenser** ("okay", "copy that" med flera) utan att ingenjören frågat något får inget svar, i stället för "didn't understand".
29. **Efterrullning 0,3 s** när du släpper PTT, så att sista ordet inte klipps.
30. **"Should I box" med skadad framvinge** (minst 20 %) rekommenderar nu stopp för ny vinge.
31. **RAM växte** (289 → 408 MB på 17 minuter). Det berodde på onnxruntimes minnesarena, som sparar minne för varje ny meningslängd. Arenan är nu avstängd. Uppmätt: konstant cirka 195 MB i stället för över 300 MB efter 300 repliker. Syntesen blir 0,03 s långsammare.

32. **Målgången kunde utebli.** Spelet satte aldrig status *finished* i loggarna. Nu räknas också första passagen över mållinjen efter ledarens flagga, eller att varvräknaren passerar sista varvet. Är du själv ledare räknas flaggan direkt. Målgångsmeddelandet ligger kvar även om sessionen byts eller pausas i samma sekund. (`test_malgang_*`, `Malgang`)
33. **Vinge, däck och regn.** Frågorna räknades som ställda redan när de köades, så om de slängdes ställdes de aldrig igen. Nu räknas de först när de hörts. Vid framvingeskada på minst 30 % frågar ingenjören själv om ny vinge, aldrig två frågor i rad.
34. **"Should I box" på sista varvet** svarar nu att inget finns att vinna, i stället för att hänvisa till däcken.
35. **"Should I box" med golv-, diffusor- eller sidokåpeskada på minst 20 %** säger att ett stopp bara ger ny framvinge. *Antagande om spelet: bara framvingen byts vid depåstopp. Kontrollera i F1 25.*
36. **"Check damage"** nämner nu de två värsta skadorna, inte bara den värsta.
37. **Synpunkter utan fråga** ("understeer", "no grip", "feels good") kvitteras med "Copy, noted" i stället för "didn't understand".
38. **Versionsrad vid start.** Den visar vilka filer som är gamla om alla inte bytts.

39. **Ny funktion: genomgång före starten** och **målgång efter placering** (vinst, podium, poäng, utanför) med vunna placeringar från griden. Startpositionen läses från `m_gridPosition`, startljusen från STLG/LGOT.
40. **Tystnad vid starten.** Ingen rutinradio under startljusen och de första 20 s. Icke-kritiska händelser, som regnvarningen, skjuts upp tills starten är överstånden. (`test_uppskjuten_regnvarning…`)
41. **Falsk "paus" vid lamporna ut.** Bilen hade stått still på griden, så den räknades som "kör inte" i ögonblicket lamporna slocknade, och radiokön tömdes. (`test_aktiv_i_ogonblicket_lamporna_slocknar`, som visar felet utan rättningen)
42. **Versionskontrollen** följer nu varje fil för sig. Bara ändrade filer behöver bytas.

*Måste testas i F1 25:* att radion är aktiv på griden, alltså att sessionstiden rör sig före starten, och att STLG/LGOT kommer som specen anger.

43. **Målgång vid sessionsbyte.** F1 25 byter sessions-ID i samma ögonblick som du går i mål, och statusen *finished* kommer först i den nya sessionen. Det syntes i loggen som `Ny session` och sedan `resultatstatus 0 -> 3`. Nu sägs målgången om du var på sista varvet (eller efter flaggan) när sessionen byttes. (`test_malgang_nar_spelet_byter_session_vid_mallinjen`, `test_malgang_hors_trots_sessionsbyte`)
44. **"roger" borttaget ur taligenkänningen**, eftersom "gap to leader" hördes som "gap to roger". Korta former är tillagda: gap to leader, gap to front, gap behind me, gap to car ahead.
45. **Diagnostik för starten**: tidsstämplade `[start]`-rader för startljus, lamporna ute och genomgången, samt tid på aktiv/paus. Genomgången väntar nu 1 s i stället för 3 s.

46. **Ingen genomgång på griden (bekräftat i loggen).** F1 25 håller sessionstiden stilla på griden tills lamporna slocknar, och programmet tolkade det som paus. Radion blev aktiv först vid "lamporna ute". Nu räknas griden som aktiv. Simulatorn beter sig nu likadant som spelet. (`test_radion_aktiv_pa_griden…`, som visar felet utan rättningen)
47. **Skadesvaret** använde skadan från när repliken sades. Om vingen blev värre innan du svarade ("wing gone") fick du "bring it home" och sedan en vingfråga. Nu används skadan när du svarar.
48. **Färre placeringsrepliker i dueller.** Det kom 8 i ett kort lopp. Nu gäller minst 25 s mellan placeringsrepliker (`POSITION_PAUS` kan sättas i installningar.py).

49. **Depåstopp.** Radion fortsatte som vanligt i depåfilen. Nu är den tyst där, utom kritiskt och svar på dina frågor, och kön med rutininfo rensas när du kör in. Fyra sekunder efter utfarten kommer "Good stop, out in P11", och om någon ligger inom 2 s bakom nämns det också. Händelser under stoppet sägs efteråt. Däckvarningen stryks, eftersom däcken just bytts. (`Depastopp`, 3 tester)
50. **Diagnostik:** `[status] forarstatus ...` visar när spelet anger garage, utvarv, invarv eller på banan.

51. **Starten utan formationsvarv.** I F1 25 tänds startljusen cirka 1 s efter att loppet laddats, så en hel genomgång får inte plats. Nu kommer en kort rad direkt ("We're P7 on the grid. Good luck, mate."), som får gå klart även om ljusen tänds. Med formationsvarv kommer hela genomgången. Rättat fel: han försökte om och om igen, 4 gånger per sekund. Simulatorn har nu 1 s grid som spelet; `--formationsvarv` ger ett formationsvarv. (`test_utan_formationsvarv_kort_rad…`)
52. **Retire.** Bryter du loppet (status *retired*, *did not finish* eller *not classified*) kvitterar ingenjören det, även i pausmenyn och vid sessionsbytet efteråt. (`test_retire_kvitteras…`)

53. **Radio check beror på läget.** I menyn eller på griden: bekräftelse plus pepp (`svar_radio_check_pepp`). Mitt i racet: bekräftelse plus placering, varv och avstånd framåt. I träning och kval: bara bekräftelse. Testet med telemetri_test.py visade att spelet bara skickar knapptryckningar före "Race start", så någon riktig genomgång kan inte ges där.

54. **"I want to retire" gav ett svar om däck** (bekräftat i loggen), eftersom "re*tire*" innehåller "tire". Nu finns ett eget kommando (retire, abort race med flera), och "tire" räknas bara som helt ord. Svaret nämner inte menyn. När spelet sedan sätter status *retired* kommer ingen andra replik. Kontrollerat med riktiga Vosk.
55. **Flaggor.** Gul, grön och blå läses från `m_vehicleFiaFlags`. Inget av dem hanterades tidigare. Simulatorn har gul flagga varv 4 och blå varv 18.
56. **Spinn och stort positionstapp:** en replik för hela händelsen, en fråga om bilen och beröm när placeringarna kommer tillbaka. Rättat fel i testerna: placeringen före tidsfönstret räknades inte. (`Spinn`, 4 tester)
57. **Variation:** 171 nya repliker. Avståndet formuleras olika när det är kort eller långt, rutinradion får ibland en inledning och avslutning, och nya däck har egna repliker ("Fresh softs" i stället för "0 laps").
58. **Excels varning om Data Validation** visas inte längre (ofarlig).

## Kontrollerat utan fel

**Telemetri (F).** Alla struct-format, fältindex och paketstorlekar stämmer med specen v1.2:

- Lap 57, Telemetry 59 (motortemperatur uint8), Status 59 (inkl. harvest limit), Damage 46, Telemetry 2 10 och Participants 60 byte per bil.
- Session-offsetarna 29–44, 153, 155/156 och 682–684. Hela sessionspaketet summerar till 926 byte.
- Skador på vingar, golv, diffusor, sidokåpa, växellåda och motor (index 16–21, 24, 25).
- Däckslitage, bränsle (`m_fuelRemainingLaps`), förarstatus och resultatstatus.
- SC/VSC (`SCAR`), OVTK, BUTN (UDP Action 1 = `0x00100000`) och FTLP.

Inga index ändrades. Testerna räknar om allt detta från specen.

## Verifierat automatiskt

89 tester, gröna med 60 olika slumpfrön:

- `test_telemetri`: avkodning av alla använda paket och händelser.
- `test_radio`: prioritet, avbrott, PTT, svarsfördröjning, föråldrat.
- `test_samtal`: alla fraser, alla svarsfunktioner, säkerhet, frågor.
- `test_radioplan`: depå, regelbunden radio, väder, SC/VSC/röd flagg, samtidiga händelser, flashback, sessionsbyte.
- `test_lopp`: fyra hela race på 20 varv (normalt, med flashback, med röd flagg, med ny session). Inga undantag, inget spelat efter giltighetstid och aldrig mer än 60 s tystnad under aktiv körning.
- `test_mallar`: alla koder och variabler.
- `test_ljud`: nivå, klippning, distorsion och cache, även med riktig Piper.
- `test_ptt`: UDP Action-bitar, lägen och maxtid.

Dessutom ett riktigt helhetstest: `race_engineer.py --text` med riktig Piper och riktig UDP mot `simulator.py --fart 10 --flashback --ny-session`. Det gav inga fel och använde 7,4 % av en kärna vid tio gånger fart.

## Måste testas i F1 25

1. Ljudet i spelet, med motorljudet: är `MATTNAD = 2` tillräckligt starkt? Prova 3.
2. Att `winsound` stoppar och startar rätt vid avbrott. Det går inte att testa här, eftersom det bara finns på Windows.
3. Vosk med din mikrofon: hur ofta säkerheten hamnar under 0,70 på "box".
4. Att `m_fuelRemainingLaps` verkligen är marginalen (+/−) som på MFD:n.
5. Flashback: att FLBK-händelsen kommer och att sessionstiden stämmer.
6. Omstart av session: nytt sessions-ID eller bara SSTA (båda hanteras).
7. Regn i verklig session: att frågorna kommer vid rimliga tillfällen.
8. Hela långa race med PTT på ratten.

## Misstankar (inte bekräftade)

- Om spelet inte räknar upp varvnumret vid målgång kommer sista varvets tid inte in i historiken. Det påverkar bara statistik efter målgång.
- Ingenjören vet inte om spelets eget depåfönster räknar med regn eller safety car.

## Passar i senare faser

- Undercut/overcut utifrån avstånd och pit-loss per bana.
- Däckval per stint utifrån `Tyre Sets`-paketet (paket 12, ger tillgängliga set och livslängd).
- Banans faktiska blöthet via däcktemperaturer och slip (Motion Ex) som stöd för regnbesluten.
- Straff och varningar (`PENA`) och kollisioner (`COLL`, med svårighetsgrad i 2026).
- Overtake mode och active aero (paket 16) som radioinformation.
- Final Classification (paket 8) för en kort sammanfattning efter racet.


# Fas 2 steg 1 och loggen – 2026-10-25 (version o)

## Testsviten

59. **De nyaste testerna låg i rotmappen**, inte i `tests/`. Därför körde sviten 89 gamla tester, och 5 av dem fallerade. Nu ligger alla tester i `tests/`.
60. **`test_start` var föråldrat efter punkt 51.** Det förväntade en full genomgång utan formationsvarv. Testet är rättat och delat i två: med formationsvarv och utan.
61. **`test_nara` fallerade med vissa slumpfrön**, också med originalkoden, eftersom den inte tog hänsyn till versal i början av repliken. Testet är rättat.

## Fel från loggen (bekräftade med test, rättade)

62. **Startraden på griden avbröts** ("hann inte sagas"). Startljusen tystade radion och avbröt även det som fick gå klart. Nu avbryter `tysta()` inte ett meddelande som ska gå klart.
63. **"yes box" som svar gav "say again" två gånger.** Nu är "yes box", "yeah box" och "yes box box" hela ja-fraser. Kravet på säkerhet 0,70 gäller fortfarande. Diagnostiken visar nu orsaken: osäker, eller inte en hel ja-fras.
64. **"Bring it home as best you can" trots planerat stopp.** När boxen redan är bestämd svarar han nu enligt planen (`svar_skada_dalig_box`).
65. **"3 laps remaining" i depån.** Mållinjen ligger ofta i depåfilen. Varv kvar och nytt bästa varv sägs inte där. Sista varvet sägs fortfarande.
66. **"what lap is it" och "lap" förstods inte.** Nytt kommando som svarar "Lap 4 of 5.".

## Tävlingshändelser (ny modul `tavling.py`)

67. **Avkodning enligt spec v1.2:**
    - PENA: byte 33–39.
    - COLL: byte 33–35, med svårighetsgrad.
    - DTSV/SGSV: byte 33.
    - LapData: `m_penalties` till `m_numUnservedStopGoPens` (index 19–23) och `m_pitStopShouldServePen` (30).
    - Inga befintliga index ändrade.
68. **Siffror från räknarna:** ökningar i räknarna paras ihop med PENA inom 2 s, i valfri ordning. Utan räknare sägs ingen siffra.
69. **Straff, varningar, kontakter och rivalstraff** fungerar enligt DOKUMENTATION.md. Spelmekanik är tyst: infringement 31, 32, 50, 51, 54 och varvstrykningar utan orsak.
70. **"Good stop" efter drive-through.** Ersatt med "Drive-through served. You're out in P..". (bekräftat med test)
71. **Avrådan från box trots obetalt straff, och "should we box" som ignorerade straffet.** Båda rättade. (bekräftat med test)
72. **Nya frågor:** "any penalties", "how many warnings", "track limits".
73. **Simulatorn** har nu straff, track limits, kontakter och rivalstraff.
74. **Belastning:** ett LapData-paket tar 21,5 µs (tidigare 11,9). Det är 0,13 % av en kärna vid 60 Hz.

**Verifierat:** 211 tester, gröna med 40 slumpfrön.

**Måste testas i F1 25:**
1. Att PENA och `m_penalties` kommer som specen anger, och vilka sekunder spelet sätter. Konsolen visar `[straff] typ .. brott .. tid ..` och `[kontakt] med bil .. grad ..`.
2. Om COLL kommer före eller efter skadepaketet.
3. Om spelet skickar PENA för strukna varv i kval.

## Lopp 2 (version p)

75. **Falsk paus när lamporna slocknar.** F1 25 håller sessionstiden stilla på griden. Vid LGOT var senaste tidsändringen därför flera sekunder gammal, och radion tystades och kön rensades. Nu räknas tiden som igång vid LGOT. (`test_logg_1025b`, bekräftat med test)

## Lopp 3 (version q)

Loggen bekräftar att version p fungerar:
- Startraden hördes hela vägen.
- Ingen falsk paus vid lamporna ute.
- Kontakter, varningar och tidsstraff kom som specen anger.
- PENA:s `time` var 255 för varningar och lika med ökningen i `m_penalties` för tidsstraff. Valet att ta siffrorna från räknaren stod sig.

76. **Fel uttal av namn** (bekräftat med Piper och samma röstmodell):
    - Leclerc blev /ˈlɛklɜːk/ och Sainz /seɪnts/.
    - Ny flik **Uttal** i replikbank.xlsx. Rösten får en stavning som låter rätt, loggen visar namnet som i spelet.
    - Förifyllt: Leclerc, Sainz, Ocon, Piastri, Perez ("Pérez" med accent uttalas redan rätt), Hadjar och Bortoleto, alla kontrollerade mot rösten.
    - (`test_uttal`, varav två med riktig Piper)

## Lopp 4 och sektoranalys (version r)

Loggen kördes med version p, så uttalet (q) var inte installerat.

77. **Formationsvarvet togs för starten.** F1 25 skickar LGOT när formationsvarvet börjar, utan STLG före.
    - Det gav "lamporna ute", rutinradio ("18 remaining"), gul flagga och ingen genomgång.
    - Nu räknas LGOT som start bara efter STLG. Under formationsvarvet kommer genomgången, radion är annars tyst och flaggor sägs inte.
    - Simulatorn gör nu formationsvarvet som spelet.
    - Fyra äldre tester som skickade LGOT utan STLG är rättade till spelets ordning.
    - (`test_logg_1026`, bekräftat med test)
78. **"no grip" tolkades som en fråga om banan** och gav bantemperaturen. Nu kvitteras det som en synpunkt. "how's the grip" är fortfarande en fråga. (bekräftat med test)
79. **Frågor drunknade.** Efter "how's the car?" kom två sekunder senare en placeringsreplik, VSC och gul flagga, och svaret hann aldrig fram. Nu får bara kritiskt börja under 6 s efter en hörd fråga. (bekräftat med test)
80. **"Purple" användes för personbästa.** Purple betyder snabbast av alla. Den varianten är ersatt.
81. **Strategisvaret** pratade om programmet ("No strategy model yet"). Raden är borttagen.
82. **"penalty" med bara varningar** svarar nu "No penalties. Warnings in total: 1." i stället för bara varningarna.

## Sektoranalys (fas 2 steg 2)

83. **Session History (paket 11) avkodat enligt spec v1.2:**
    - `m_carIdx` 29, `m_numLaps` 30, `m_bestSector1–3LapNum` 33–35.
    - LapHistoryData à 14 byte från byte 36, totalt 1460 byte.
    - Senaste avslutade varvet är `m_numLaps − 1`.
    - Varvet räknas som giltigt bara om alla fyra giltighetsbitarna är satta.
84. **Repliker och fråga:**
    - Tapp mot egna bästa sektorer och personbästa i en sektor.
    - Jämförelse med bilen framför.
    - Ny fråga: "where am I losing time".
85. **Belastning:** paket 11 tar 4,7 µs per paket (20 per sekund).

**Verifierat:** 245 tester, gröna med 20 slumpfrön.

**Måste testas i F1 25:**
1. Formationsvarv: att genomgången kommer och att starten räknas vid de riktiga startljusen.
2. Att sektorinfo kommer efter rena varv, och att "where am I losing time" svarar.
3. Det som inte hanns med förra gången: drive-through, track limits-varningar i serie, kval.

# Lopp 5–7 och depåradio – 2026-10-30 (version s)

Tre loggar från F1 25 med version r. Underlag: loggarna, alla programfiler och spec v1.2.

## Fel från loggarna (bekräftade med test före rättningen)

86. **Gul flagga när du själv var av banan.** Han varnade för den gula flaggan som du själv orsakade, och sa "Green again" efteråt (även efter flashback). Nu avgörs den gula efter 1 s: har du de senaste 10 s haft minst 3 hjul utanför banan (`m_surfaceType`: sten, grus, lera, sand, gräs) eller kört under 30 km/h i racet, är den din egen. Då kommer bara "You okay? Rejoin safely", och ingen grön efteråt. Gul från andra sägs som förut. Grön sägs bara efter en gul som faktiskt sagts. (`EgenGulFlagga`, 6 tester)
87. **Avstånd vid mållinjen.** "Car ahead is Piastri, 5.0 seconds" kom 3 s före målgångsmeddelandet. Nu ingen rutinradio på sista fjärdedelen av sista varvet, och kön rensas vid målgång. (`SistaVarvet`)
88. **"Piastri is 1.7 seconds ahead. Good work."** "Good work." var ett av de slumpade avsluten. Ersatt med "Keep it clean." (`Avslutning`)
89. **Startraden under startljusen.** Utan formationsvarv är griden cirka 1 s, så raden spelades alltid när ljusen tändes. Nu är han tyst till starten. Med formationsvarv kommer hela genomgången som förut. Tre äldre tester ändrade efter det nya beteendet. (`StartUtanFormationsvarv`)

## Vädret

90. **"Right now it's a storm" på inters.** Avkodningen stämmer med specen (`m_weather` byte 29, 5 = storm), alltså skickade spelet storm. Konsolen visar nu spelets värde när det ändras: `[vader] spelet skickar 5 (a storm)`. Jämför med vädret i spelet. (`VaderRattVarde`)
91. **Han sa inget om regnet under racet.** Nu:
    - "Rain is starting / getting heavier / easing / has stopped" när spelets väder ändrats och hållit i 8 s.
    - Storm på inters: frågar om greppet, dåligt → erbjuder full wets. "Should I box" svarar efter samma regel.
    - När det regnar nämns vädret oftare i rutinradion.
    (`Regn`, 4 tester)

## Depåradio (önskemål)

92. **Infarten:** limiter-rad, ibland med spelets hastighetsgräns (`m_pitSpeedLimit`, session byte 42).
93. **Stoppet:** vad som bytts och spelets stopptid (`m_pitStopTimerInMS`, LapData index 29). Sägs när bilen rullar igen. Inget vid straff.
94. **Utfarten:** varning om en bil på banan är högst 250 m bakom (`m_lapDistance`). Kalla däck efter däckbyte, med regnvariant. Varianten "Get the tyres switched on" i `depa_ut` är kortad, eftersom kalla däck nu har en egen rad.
95. Tidigare test som krävde total tystnad i depån tillåter nu limiter-raden.
(`Depastopp`, 5 tester)

Nya fält, enligt spec v1.2 och utan att något befintligt index ändrats: `m_surfaceType[4]` (CarTelemetry, sista 4 byte), `m_pitLaneTimerActive`, `m_pitLaneTimeInLaneInMS`, `m_pitStopTimerInMS` (LapData 27–29), `m_pitSpeedLimit` (Session byte 42).

## Uttal

96. Fliken Uttal fanns redan (punkt 76). Nytt verktyg `uttal_test.py` läser upp alla förare 2026 och namnen i fliken med ingenjörens röst och radioljud. `python uttal_test.py Verstappen Fer-stappen` provar en stavning utan att ändra Excel. Rösten betonar Verstappen på första stavelsen och säger Bottas med z-ljud, så de är troliga kandidater.

## Övrigt

97. Simulatorn har nu ett riktigt depåstopp (80 km/h i depån, stilla i boxen, stopptid 2,6 s).
98. Testhjälpen: hjulens underlag, depåtider och andra bilars avstånd kan sättas i testerna.

**Verifierat:** 266 tester, gröna med 24 slumpfrön.

**Måste testas i F1 25:**
1. Snurra eller åk av själv: ingen gul flagga, bara "you okay?".
2. Ett depåstopp: limiter, stopptid och vad som bytts. Att `m_pitStopTimerInMS` är stopptiden när spelet sköter depån.
3. Regn: att byten sägs, och vad `[vader]` visar jämfört med spelet.
4. Utfarten med trafik.

## Uttal (version s, tillägg)

99. **Piastri** lät fel med "Peeastree" (pi-uh-STRI). Ny stavning **Pea-astri**, som rösten säger pi-AST-ri. (`test_piastri_pi_ast_ri`, kontrollerat mot rösten)

# Lopp 8 – 2026-10-31 (version t)

18 varv med formationsvarv, två depåstopp och tre flashbacks. Det nya i version s fungerade: genomgången på formationsvarvet, "you okay?" i stället för gul flagga när du själv var av (två gånger), limiter-raden, kalla däck och `[vader]`-raden.

100. **Ingen stopptid vid första stoppet.** En stop-go kom 6 s före infarten men avtjänades först vid nästa stopp. Koden tystade stopptiden så fort ett straff väntade vid infarten. Nu avgörs det vid stoppet: tystnad bara om straffet faktiskt avtjänades (spelets SGSV/DTSV-händelse, eller att stop-go- eller tidsstraffet minskat). (`StoppMedObetaltStraff`, 3 tester)
101. **Varningen "Data Validation extension is not supported" vid start.** Den kommer när fliken i Excel har fått en listruta. Varningen dök upp när flikarna lästes, efter den del som redan dolde den. Nu döljs den under hela inläsningen. Ofarlig: programmet läser bara Excel, ändrar den aldrig. (`ExcelVarning`)

**Verifierat:** 271 tester, gröna med 24 slumpfrön.

**Fortfarande otestat i F1 25:** regn (racet var torrt), trafik vid depåutfarten, stopptiden.

# Fas 2 steg 3 och 4: däck och rivaler – 2026-10-31 (version u)

Två steg ur planen i samma paket. Nya moduler: `dack.py` och `rivaler.py`. Nya fält enligt spec v1.2, utan att något befintligt index ändrats:
- CarTelemetry: `m_brakesTemperature[4]`, `m_tyresSurfaceTemperature[4]`, `m_tyresInnerTemperature[4]`.
- CarStatus: `m_frontBrakeBias`, samt `m_visualTyreCompound` och `m_tyresAgeLaps` för alla bilar.
- CarDamage: `m_tyresDamage[4]`, `m_tyreBlisters[4]`.

## Däck (steg 3)

102. **Temperaturer** (stommen, utjämnad ca 6 s). Bara slicks:
     - över 110 °C i 20 s → varning för just det däcket
     - en axel under 80 °C i 20 s → för kallt, inte på utvarvet eller under SC
     - under SC/VSC: kalla däck sägs en gång per period
     Gränserna är programmets bedömning.
103. **Blåsor** vid 10, 30 och 50 %, en gång per steg. **Däckskada** som ökar 25 procentenheter sägs direkt (prio 2).
104. **Hur länge däcken räcker:** slitagetakten i stinten framskriven till 75 % (samma gräns som "klarar vi målet"). Ingår i däcksvaret. Nya frågor: "how long will the tires last", "how many laps on these tires".
105. **Svar:** "tire temps / brake temps" (stomme fram/bak och bromsar), "brake bias" (spelets värde).
106. **Balansråd** på "understeer / oversteer / rear is loose / no front grip / locking / wheel spin":
     - Saknas var i kurvan frågar han "Entry, mid-corner or exit?" (nya svarstyper i taligenkänningen).
     - Bromsbalansen sägs när rådet gäller den.
     - Slitna (minst 40 %) eller fel tempererade däck på samma axel nämns som en del av förklaringen.
     - "Understeer" som svar på "How's the car?" ger nu råd i stället för "noted". Ett äldre test använder därför "feels bad".

## Rivaler (steg 4)

107. Bilen **framför eller bakom kör in i depån:** det sägs. För bilen framför: "Push now", om du inte själv ska boxa.
108. **3 s efter hans utfart:** placering, framför eller bakom dig, och nya däck.
109. **Undercut-hot:** han kom ut bakom dig, och hans första hela varv efter utvarvet är minst 0,8 s snabbare än ditt senaste (och du har inte stannat).
110. **Däckskillnad** mot bilen framför eller bakom inom 3 s i rutinradion (annan blandning eller minst 5 varv). Ny fråga: "what tires is he on" / "what tires is the car behind on".

## Depån (hittat under arbetet)

111. **Kort depåfil:** utfarten kom innan stopp-raden hunnit sägas, så både stopptiden och "cold tyres" uteblev (syntes i simulatorn). Nu avslutas stoppet vid utfarten om det inte redan sagts. Stopptiden som sågs i boxen sparas, om spelet nollställer den vid utfarten. (`DepaKortFil`)
112. **Tidsstraff avtjänat vid stoppet:** ingen stopptid (den innehåller straffet), i stället "That's the 5 second penalty served. Out in P8." vid utfarten.

## Övrigt

113. **Ordlistetest:** alla röstfraser kontrolleras mot taligenkänningens ordlista, om Vosk och modellen finns. "wheelspin" saknades och heter "wheel spin".
114. Testhjälpen kan sätta andra bilars depåstatus, däck, varv och varvtider, samt dina temperaturer, bromsbalans, blåsor och däckskada.

**Verifierat:** 298 tester.

**Måste testas i F1 25:**
1. Att stommens temperatur (`m_tyresInnerTemperature`) ligger runt 90–105 °C i ett normalt race. Annars justeras gränserna (`VARM`, `KALL` överst i `dack.py`).
2. Att bromsbalansen i svaret stämmer med MFD:n.
3. Att andra bilars däck och ålder kommer i offline-race.
4. Balansråden: fråga med och utan kurvdel.

# Time trial, setupråd och skadeeffekter – 2026-11-01 (version v)

Underlag: time trial-loggen, raceloggen 2026-11-01 och dina två önskemål.

## Från loggarna

115. **Slitage i time trial.** "Softs, 3 laps old, 0 percent worn" och "Tyres are at 0 percent": däcken slits inte i time trial. Nu inget slitage där, och däckfrågan ger temperaturerna. (`TimeTrial`)
116. **"The car feels bad" / "no grip" → "Understood, noted."** Nu säger han förklaringen om den syns i data:
     - aero-skada minst 20 %, med effekten
     - kalla eller för varma däck (slicks)
     - slitage minst 50 %
     Annars frågar han "What's it doing, understeer or oversteer?", och svaret ger balansråd. Gäller även svaret "bad" på hans rutinfråga om bilen. Två äldre tester uppdaterade. (`IngetGrepp`)
117. **"no i want to box" tolkades som nej** ("Understood, staying out"). Innehåller ett svar både nej och box ber han nu om upprepning. "No box", "don't box" och "not boxing" är fortfarande rena nej. (`JaOchNej`)

## Önskemål

118. **Setupråd i garaget** (träning och time trial, session type 1–4 och 18). Två setupändringar per problem, med dina värden från spelets Car Setups (paket 5, nu avläst enligt spec v1.2, 50 byte per bil):
     - Steg: vingar ±2, krängningshämmare ±2, fjädring ±2, diff ±5 %, bromsbalans ±1, bromstryck −5 %.
     - Ett värde vid gränsen hoppas över. Utan setupdata ges samma råd utan siffror.
     - Skada som förklarar problemet nämns först.
     - Konsolen visar `[setup] ...` när setupen kommer eller ändras.
     I kval och race gäller racerådet (bromsbalans, diff, körstil). (`TimeTrial`)
119. **Vad skadorna gör.** Skadeanropet säger nu vilken del (den som just skadades) och effekten, före en avslutande fråga. Svaret på "how's the car" får effekten för den värsta delen. Effekten sägs från 10 %. Ett äldre test jämför nu bara början av skaderepliken. (`Skador`)

## Övrigt

120. Testet för inledningar ("Okay." osv.) kör nu 3000 s i stället för 1200 s. Med 1200 s gav slumpen ibland noll inledningar (cirka 2 %).
121. Paketbyggaren kan skapa Car Setups, och testhjälpen skickar det.

**Verifierat:** 313 tester, gröna med 24 slumpfrön.

**Måste testas i F1 25:**
1. Time trial: att `[setup]`-raden kommer, och att värdena stämmer med garaget.
2. Säg "understeer mid corner" i time trial. Kommer siffrorna?
3. En skada i racet: att delen och effekten sägs.
4. "No grip" med och utan skada.

# Bästa tiden i time trial – 2026-11-01 (version w)

122. **Fel bästa tid.** Loggen visar "Last lap 1 11.7" och sedan "Your best is 1 12.0", trots personbästa 1:11.689 i samma session. Programmet hade markerat varvet som ogiltigt med sin egen bedömning (`m_currentLapInvalid` under varvet), medan spelet räknade det som giltigt. Därför kom inte heller "your best yet".
     - Nu är spelets Session History (paket 11, `m_lapValidBitFlags`) facit för dina varv.
     - Programmets bedömning rättas när tiden stämmer, och skillnader loggas med `[varv]`. Då ser vi nästa gång vad som skilde. (`BastaTiden`)
123. **Time trial-paketet (14)** läses nu enligt spec v1.2: bästa i sessionen och personbästa, bara giltiga.
     - Nytt PB sägs, med tusendelar och förbättringen.
     - Nytt sessionsbästa sägs om det inte också är PB.
     - Tidssvaret säger bästa i sessionen och PB.
     - I time trial används inte programmets egen "your quickest lap so far".

**Verifierat:** 319 tester, gröna med 24 slumpfrön.

**Testa:** kör time trial, sätt ett nytt PB och lyssna. Kommer `[varv]`-rader i konsolen, skicka dem.

# Strukna varv och snurr – 2026-11-01 (version x)

PB-raderna i version w fungerade ("That's a PB! 1 29.875 …"), och inga `[varv]`-rader kom.

124. **Strukna varv sades inte.** Spelet skickade typ 12 och 13 ("invalidated without reason") och brott 26 och 30. Koden kände bara till typ 10, 11 och 14 och bara track limits-brott. Nu sägs även typ 12, 13 och 15, och väggkörning (30). Flashback (31) och återställning (32) är fortfarande tysta. Gäller inte race. (`StruketVarv`)
125. **Varvtiden säger att varvet inte räknas.** Loggen: "Last lap 1 30.1. Your personal best is 1 30.308". Varvet var struket. Ett strukket varv (från spelets händelse, även "this and next lap") ger nu "But that lap's been deleted."
126. **Snurr på varvet** (beräknat: minst 3 hjul utanför banan, eller under 30 km/h på ett snabbvarv) gäller nu i alla sessioner. Varvtiden får "Looked like you had a moment on that lap."
127. **Stort tapp utan känd orsak:** ett rent varv minst 3 s över bästa → "That's 4.2 seconds off your best. Did something happen?" Gäller inte utvarv.
128. **Snittet:** "1 29.7. 6.9 seconds up on your average" berodde på ett varv med snurr i snittet. Varv med snurr, och varv mer än 2,5 s över bästa, räknas inte längre in. (`Snurr`)
129. **"losing grip in corner"** gav bantemperaturen. Nu: "losing grip" och "lost grip" är ett klagomål (förklaring eller "understeer or oversteer?"). "How's the grip" ger fortfarande banan.
130. **Time trial:** spelets "fastest lap"-händelse sägs inte längre, eftersom PB- och sessionsraden kommer direkt efter.

**Verifierat:** 329 tester, gröna med 24 slumpfrön. De nya testerna fallerar på version w.

# Taligenkänning, domarna och genomgång – 2026-11-01 (version y)

## Taligenkänning
131. **Inspelningar** (`ptt.py`): varje radioanrop sparas som WAV i `inspelningar\` (tid + det han hörde i namnet). Bara de senaste 100, äldre tas bort direkt. Inställningar: `INSPELNINGAR`, `MAX_INSPELNINGAR`. Syftet: du skickar några där han hörde fel, så testar jag mot din röst. (`Filer`)
132. **Efterrull 0,5 s** (var 0,3 s), så att sista ordet kommer med.
133. **"Did you mean …?"** för meningar som inte känns igen men liknar en känd fras (minst 60 %). Kommandon gissas aldrig fram. Känslor ("feels bad", "no grip") går före gissningen. (`test_menade_du`)
134. **"Say again"** upprepar senaste repliken.
135. **"I spun out"** och liknande: eget svar. Loggen: 'i spin out', 'spin spin' → okänd. (`test_i_spun_out`)
136. **"Rear end", "lost the rear", "losing the back"** = oversteer. Loggen: 'i lost grip in the rear end spin out' → "Copy, noted. Nurse it for now." (`test_rear_end_ar_oversteer`)
137. **Retire med osäker igenkänning** (under 0,70, eller okänt ord): frågar först. Loggen: 'are retire' (0,67). (`test_retire_osakert_fragar_forst`)

## Radion
138. **"Nurse" borta.** Ersatt med "Manage it for now" och "bring it in carefully".
139. **Skaderepliken:** delen och effekten före en avslutande fråga, även för "Let us know …", "Tell us …", "Report …". Loggen: "Let us know about the balance. Front left wing damage …" (`Skadeordning`)
140. **"Chris"** i några repliker: "you okay?", PB, radio check, målgång, genomgång.

## Domarna
141. **Kontakt utan straff för dig** inom 8 s: "We'll ask the stewards to look at that one with Verstappen."
142. **Den andra föraren får skulden** (straff eller varning för kollision med dig, enligt spelets PENA): "Stewards have given Verstappen a warning for that one. Not your fault." Sägs oavsett var bilen ligger. "Not your fault" bara när spelet dömt den andra. (`Domarna`)

## Varvtid och genomgång
143. **Varvtid direkt efter mållinjen** i träning, kval och time trial (1,5 s, så att spelets PB hinner komma). Inte utvarv, inte race. (`Varvtid`)
144. **Genomgång efter racet** direkt efter målgångsrepliken: bästa rena varv (tid och varv), depåstopp och straffsekunder. (`Genomgang`)

## Städning
145. **Ljudcachen:** filer som inte använts på 30 dagar tas bort vid start (`CACHE_DAGAR`). Använda filer får ny tid när de spelas.

**Verifierat:** 346 tester, gröna med 24 slumpfrön. De nya testerna fallerar på version x.

# Taligenkänning, ERS/overtake och strategi – 2026-11-02 (version z)

Underlag: dina tre inspelningar (18:40:19, 18:41:23, 18:41:30) och spec v1.2.

## Taligenkänning
146. **Inspelningen 18:41:23 gav "(inget)".** Med fraslistan hörde Vosk ingenting, trots att du sa en hel fras (sju sekunder senare hördes "check damage"). Med lite tystnad runt ljudet finns "check damage" bland Vosks alternativ. Nu: hörs inget i minst 1 s ljud lyssnar han igen på samma ljud (tystnad 0,5 s / 1,0 s / ingen runt, 5 alternativ) och frågar **"Did you mean check damage?"**. Kommandon (box, avbryt, plan, tyst, retire) gissas aldrig. Inspelningen får namnet `gissat_<fras>`. (`test_igenkanning`, riktig Vosk mot dina filer i `tests\ljud`, bekräftat med test)
147. **Mikrofonnivån:** alla tre inspelningarna har toppar på 99–100 % och tal runt −7 till −10 dBFS (uppmätt). Konsolen varnar nu (högst var 10:e minut): `[ptt] mikrofonen ar nara overstyrning`. Om det försämrar igenkänningen vet vi inte än.
148. **`VOSK_MODELL = "auto"`**: använder `vosk-model-en-us-0.22-lgraph` om mappen finns, annars small. Konsolen visar vilken.
149. **Nytt verktyg `igenkanning_test.py`**: kör alla inspelningar genom alla modeller som finns. Med `inspelningar\facit.txt` (`184123 = check damage`) räknas träffarna per modell.
150. **Fraslistan påverkar igenkänningen.** Den nya frasen "any damage on the car" gjorde att din "check damage" hördes som "check damage on". Frasen är borttagen. Inspelningstesterna fångar sådant nu.
151. **Nya fraser:** what's the damage, how's the damage, damage report, samt fraserna för ERS, overtake och strategi nedan.

## ERS och overtake (fas 2 steg 7, ny modul `energi.py`)
Nya fält enligt spec v1.2, inga befintliga index ändrade: `m_ersDeployMode`, `m_ersHarvestedThisLapMGUK/MGUH`, `m_ersHarvestedLimitPerLap`, `m_ersDeployedThisLap` (CarStatus), `m_ersFault` (CarDamage), `m_overtakeActivationDistance` och `m_overtakeActive` för alla bilar (CarTelemetry2), händelserna OVEN/OVDI.
152. **Race control:** "Overtake mode is enabled / disabled." (OVEN/OVDI).
153. **Overtake tillgängligt** och bilen framför inom 1,2 s: "Overtake available on Verstappen. Use it." Högst en gång per varv.
154. **Försvar:** bilen bakom (inom 1,0 s) slår på overtake: "Norris is using overtake behind. Defend." Högst var 30:e s.
155. **ERS-fel** (spelets `m_ersFault`): kritiskt anrop.
156. **Lågt batteri (beräknat):** under 15 % av den högsta energin i sessionen i 5 s. Sägs som uppskattning, högst var 3:e minut. Spelet anger inte batteriets storlek.
157. **Frågor:** "how's the battery" (energi, läge, använt och skördat detta varv, enligt spelet) och "is overtake available" (aktivt, tillgängligt, om hur många meter, avstängt).

## Strategimotor (fas 2 steg 6, ny modul `strategi.py`)
158. **Beräknat:** stopp kvar och ungefär när däcken är slut (75 %), utifrån slitagetakten i stinten. Nästa set antas slitas lika fort. Sägs med "by our numbers". Inget i regn.
159. **Frågor:** "how many stops", "do we need to pit", "one stop or two". "What's the strategy" får planen före spelets depåfönster.
160. **Rutinradion** säger planen (från 3 varv i stinten), och igen när den ändras. Inte när box redan är bestämd, inte de sista 3 varven.

**Verifierat:** 377 tester, gröna med 24 slumpfrön (radion väljer nu även strategiraden).

**Testa i F1 25:**
1. Overtake: kommer OVEN och "overtake available" vid rätt tillfällen? Konsolen visar `[overtake] race control: pa/av`.
2. "How's the battery": stämmer energin med MFD:n?
3. Strategiraden i ett torrt race med minst 15 varv.
4. Sänk mikrofonnivån och spela in några fraser. Skicka gärna `facit.txt`.

# Race 2026-11-02 och igenkänningstestet (version aa)

Underlag: konsolloggen från racet med version z, `igenkanning_test.py --fri` och vad du sa i inspelningarna.

## Taligenkänning
161. **lgraph är sämre med din röst** (igenkanning_test.py): med och utan fraslista blev "check damage" till "the". Small hör dig ganska rätt fritt ("the cars okay so far", "i didn't know a place"). Problemet var att fraserna saknades. lgraph är borttagen ur "auto", och mappen kan raderas.
162. **Nya fraser:** "the car's okay so far", "so far so good", "the car is fine" med flera räknas som svaret "bra". "I didn't lose a place" ger din placering enligt spelet. Dina tre gamla inspelningar hörs fortfarande rätt (testat).

## Från loggen
163. **Genomgången på formationsvarvet uteblev.** Du sa "radio check" medan den köades, PTT tystade den ("hann inte sagas") och den försöktes aldrig igen. Nu kommer den igen 5 s senare (högst 3 försök, aldrig under startljusen). (`GenomgangAvbruten`, bekräftat med test)
164. **"Deploy mode none"** sägs inte längre (läge 0 säger inget).
165. **Overtake efter en gammal OVDI.** OVDI kom under en paus, och sedan kom ingen ny OVEN, trots att spelet gav dig overtake. Frågan hade svarat "disabled by race control". Nu gäller spelets bil (tillgängligt eller aktivt) före en gammal OVDI. (bekräftat med test)
166. **"Fastest lap is yours" och "Personal best, 1 33.2" för samma varv.** Nu bara den första. (bekräftat med test)
167. **Två track limits-varningar i samma sekund** gav "…warning number 1. Track limits. That's warning number 2." Nu en rad med det senaste antalet. Varje varning paras med sin egen ökning i räknaren. (bekräftat med test)
168. **"Front left wing at 100 percent. You'll probably feel some understeer."** Från 50 % säger han nu att delen är svårt skadad (framvinge, bakvinge, golv, diffusor). Två äldre tester godtar nu båda varianterna.

**Fungerade i loggen:** batterisvaret, "overtake available", försvar mot overtake bakom, "how many stops", "Did you mean gap to the car in front?", "say again", "we'll ask the stewards" och genomgången efter racet.

**Verifierat:** 386 tester, gröna med 24 slumpfrön.

**Frågor till dig:**
- "Battery's low" kom 4 gånger på 20 minuter. Är det lagom eller för ofta?
- Vad sa du vid 'car brake now' (21:08) och 'are you me alone for damage' (21:17)? Skicka gärna de inspelningarna.

# Inspelningen 21:08:20 (version ab)

169. **"car seems fine right now" hördes som "car brake now"** och gav "Didn't get that one" på frågan "how's the car?". Frasen saknades. Nu finns "car seems fine (right now)", "seems fine/okay/good", "feels fine", "fine right now" med flera, och de räknas som svaret "bra". Inspelningen ligger i `tests\ljud` och hörs nu ordagrant rätt. Dina fyra andra inspelningar hörs fortfarande rätt. (bekräftat med test)
170. Mikrofonen: inspelningen har topp 61 %. Bra nivå.

**Verifierat:** 388 tester, gröna med 6 slumpfrön.

# Stallkamrat, batteritrend, idealvarv och stallorder (version ac)

Underlag: dina önskemål efter racet 2026-11-02 och inspelningen 21:17:43.

171. **Lite saktare tal:** `TEMPO = 1.08` (var 1.0). Ljudcachen skapas om automatiskt. Kör `python forgenerera.py` en gång.
172. **Stallkamraten** (spelets `m_teamId` i Participants, nytt fält, inga index ändrade): kontakt ger "Contact with Piastri. We'll deal with that after the race." Ingen domarrad och ingen "Not your fault", även om spelet straffar honom. (`Stallkamrat`)
173. **Batteriet:** "Battery's low" (ögonblicksvärde) är borttaget. Batteriet töms och laddas varje raksträcka, så det sa inget. Nu gäller:
     - Han mäter energin vid mållinjen varje varv (spelets värde).
     - Trenden räknas över 3 varv (beräknat). Sjunker den minst 0,3 MJ per varv: "Battery's trending down, about 0.4 a lap." Högst var 5:e minut.
     - Depå- och SC-varv bryter jämförelsen.
     - Bilen framför eller bakom kommer inom 1 s: "Battery's healthy, you can attack Verstappen." eller "…battery's low. Harvest where you can…". Batteriet räknas som högt över 70 % och lågt under 30 % av sessionens högsta. Högst var 3:e minut per sida.
     - "How's the battery" säger också trenden.
     (`Batteritrend`)
174. **Spelets idealvarv** (`m_pitStopWindowIdealLap/LatestLap`). Spelet skickar inte om du valt box i menyn, därför:
     - varvet före: "Ideal lap for the stop is next lap."
     - på idealvarvet: "Box this lap?" Svarar du "yes" blir det box med påminnelse.
     - sista varvet i fönstret: "Last lap of the pit window."
     Inte i regn, inte när box redan är bestämd, inte när strategimotorn räknar med att däcken räcker och inte efter att du stannat i fönstret. (`Idealvarv`)
175. **Stallorder (ny modul `stallorder.py`, `STALLORDER = True`).** Ordern gäller alltid dig, eftersom spelets AI inte lyssnar.
     - **"Let him through":** stallkamraten är precis bakom inom 1 s och klart snabbare två varv i rad (0,4 s/varv), eller har minst 8 varv färskare däck, och ingen annan bil ligger inom 1,5 s bakom honom.
     - **Uppföljning:** "Thanks, Chris" när han är förbi. Efter 2 varv utan byte: "we asked you to let him through". Sedan inget mer.
     - **"Hold positions":** de sista 5 varven, ni ligger intill varandra inom 1,5 s, båda i poängen. Kör du om honom efteråt: "Chris, we said hold positions."
     - **Du frågar** ("tell him to let me through", "team orders"): "Negative, you're free to race him."
     (`Stallorder`)
176. **Varvtiden med stort tapp:** frågan kommer nu sist och bästa tiden i samma mening: "You did a 1 38.8. That's 5.0 seconds off your best of 1 33.9. Did something happen?" (bekräftat med test)
177. **"What do you mean" / "I don't understand"** upprepar senaste repliken. Inspelningen 21:17:43 hördes som "are you me alone for damage" och hörs nu "are you mean i don't understand". (bekräftat med test)
178. Repliker som ska ha hörts innan de räknas (idealvarv, stallorder) försöker igen om PTT eller en paus tystade dem.

**Verifierat:** 410 tester, gröna med 24 slumpfrön.

**Testa i F1 25:**
1. Ett race där spelets strategi har ett stopp: kommer "next lap", "Box this lap?" och sista varvet i fönstret?
2. Batteriet: kommer trendraden bara när batteriet faktiskt sjunker varv för varv?
3. Stallkamraten: kör som Lando och lägg dig framför Piastri. Kommer ordern när han är snabbare?

# Minne, coachning, adaptiv radio, taktik och berättelsen (version ad)

Det stora bygget före testperioden. Allt bygger på spelets värden. Det som är beräknat sägs som uppskattning.

179. **Loggfil:** konsolloggen sparas också i `loggar\ÅÅÅÅMMDD-HHMMSS.txt`, en fil per start. Bara de 20 senaste sparas (`LOGGAR`, `MAX_LOGGAR`).
180. **Minne per bana** (ny modul `minne.py`, mappen `minne`, en liten JSON-fil per bana från spelets `m_trackId`):
     - **Race:** bästa racevarv, senaste placering och startplats, vilken sektor som varit svagast (snitt minst 0,15 s mot egen bästa sektor), uppmätt depåförlust.
       - Före starten (formationsvarvet): "Last time here you finished P4 from P9. Your best race lap here is a 1 33.2."
       - I racet: "That's your best ever race lap here."
       - Har samma sektor varit svagast i minst 2 race: "Sector 2 has been your weak spot here before."
     - **Time trial:** bästa sektorer någonsin och vingarna när du satte ditt PB: "Last time here your PB was on wings 28 and 20."
181. **Körcoachning** (ny modul `coach.py`): var 10:e meter sparas tid, fart och broms. Efter ett rent varv jämförs det bit för bit (200 m) mot ditt bästa rena varv i passet. Den bit där mest tid gick (minst 0,12 s) beskrivs med var den ligger och varför: "Two tenths down early in sector 2 against your best. You're braking about 40 metres earlier there." Spelet vet inte var kurvorna är, därför nämns inga kurvnamn. Svar också på "where am I losing time".
182. **Time trial:**
     - "Up two tenths after sector 1": delta efter sektor 1 och 2, spelets sektortider mot spelets PB-sektorer (`TT_DELTA`).
     - **Målvarv (beräknat):** summan av dina bästa sektorer någonsin. "Your best sectors add up to a 1 10.600, 0.400 under your PB." Fråga: "target lap".
183. **Adaptiv radio:**
     - I en duell (bil inom 1 s) väljer rutinradion bara det som rör kampen (avstånd, ikapp, strategi, väder, varv kvar, bränsle).
     - På lugna sträckor (ingen bil inom 3 s) blir pauserna kortare.
     - De sista 3 varven och efter att du sagt "quiet" två gånger blir de längre.
     - Han pratar alltid minst en gång per minut.
184. **Trafik framför:** varvade bilar 2–6 s framför dig på banan: "Backmarker ahead in about 4 seconds, Sainz."
185. **Depåförlust (beräknad):** in- och utvarvet mot dina rena varv före stoppet. Sparas i minnet per bana.
186. **Virtuell placering (beräknad):** bilar framför som inte stannat och ligger närmare än depåförlusten hamnar bakom dig: "Once everyone has stopped, you're effectively P5." Fråga: "virtual position".
187. **"Vi hinner ikapp" (beräknat):** avståndet och hur fort det minskar: "At this rate we catch Russell with 3 laps to go." Hinner vi inte säger han hur mycket som fattas. Fråga: "can I catch him".
188. **Täck bilen bakom:** bilen bakom (inom 3 s) går in. Efter "Russell is in" frågar han "Box this lap to cover him?". "Yes" ger box. Bara i torrt väder, när minst 5 varv är kvar, ni har lika många stopp och ingen box redan är bestämd.
189. **Regnets ankomst:** från spelets prognos: "Rain expected in about 10 minutes, around lap 14." Igen när det är 5 minuter kvar. Ersätter den gamla allmänna regnvarningen när prognosen visar regn.
190. **Push och spara:** "push mode" ger fler avstånd och mer tempo i rutinradion, "save tyres" ger mer om däcken. "Back to normal" återställer.
191. **Berättelsen efter racet** (ny modul `berattelse.py`): 5 s efter målgångsrepliken, 3–4 meningar om starten, det avgörande ögonblicket (stoppet eller varvet där du vann flest platser), en kontakt, målgången, snabbaste varv, stopp och straff. Den spelas klart även i resultatmenyn. Fråga: "debrief", även efteråt i menyn. Den ersätter den korta genomgången.
192. **Ändrade äldre tester** (avsiktligt nytt beteende):
     - sektorraden testas utan duell
     - regnvarningen godtar regnets ankomst
     - genomgången ligger i berättelsen.
193. **Rättat under bygget:** Samtal hade redan ett fält `plan` ("plan B"), så kopplingen till radioplanen heter `radioplan`. Repliker som tystas (PTT, paus) får sägas igen: trafik, regn och minnesrader.

**Verifierat:** 436 tester, gröna med 24 slumpfrön.

**Testa i F1 25 (testperioden):**
1. Time trial: deltat efter sektor 1 och 2, målvarvet, coachraden efter ett långsammare varv.
2. Race: trafik och varvade bilar, "can I catch him", virtuell placering efter ditt stopp, täckningsfrågan.
3. Kör samma bana två gånger: minnesraden på formationsvarvet.
4. Berättelsen efter målgång och "debrief" i menyn.
5. Skicka filen från `loggar` efter varje pass.

# Testperioden: race 2026-11-04 (version ae)

Underlag: loggen `20261104-202040.txt` och inspelningarna från racet. Racet kördes med de gamla ptt.py och dack.py (loggen varnade). Nu visar versionsraden "alla filer stammer".

194. **"Did you mean …?" föreslog fraser som inte passade läget.** Loggen: 'how did out' → "Say again, was that how did the race go?" mitt i racet, och 'target' → "Did you mean target lap?" i racet. Nu föreslås bara det som har ett svar just då: debrief när du gått i mål (eller efteråt i menyn), target lap i time trial, och racefrågor (stopp, ikapp, overtake, virtuell placering, stallorder) bara i race. Gäller även andra försöket. (`GissningIRacet`, bekräftat med test)
195. **"16 places gone, but it's a long race"** på varv 1 av 5. Repliker om "long race" och "plenty of time" ligger nu i egna koder (`stort_tapp_langt`, `start_mal_bak_langt`) och sägs bara när minst 10 varv återstår (`LANGT_KVAR` i rapporter.py, programmets bedömning). `start_mal_bak` har två nya repliker som passar alla längder. (`LangtRace`, bekräftat med test)
196. **"Not our day, bring it home" vid retire.** "Bring it home" betyder att köra i mål. Ändrat till "Bring it back to the garage." (bekräftat med test)
197. **Testsviten:** din `tests\test_logg_1101.py` var från version y, så två tester fallerade mot dack.py (aa). Rättade som i punkt 168. Två äldre spinntester godtar nu båda tappkoderna.
198. **Excel** ändrades direkt i filens XML, så att din listruta i fliken Repliker ligger kvar (openpyxl tar bort den när den sparar).

**Verifierat:** 449 tester, gröna med 24 slumpfrön. Taligenkänningstesterna kördes med riktig Vosk.

**Väntar på dig:** vad du sa i 'how did out', 'are the no yeah', 'target', 'all have a' och 'time the alone lap'. De fraserna läggs in först när du skrivit det.

# Race 2026-11-04 21:20 (version af)

Underlag: loggen `20261104-212002.txt` (körd med version ad).

199. **Ingen berättelse efter racet.** Spelet bytte session vid mållinjen ("Ny session", sedan status 0 → 3). Varven och händelserna nollställdes före målgången, så berättelsen och den korta genomgången blev tomma, och racet sparades inte i minnet per bana. Nu väntar nollställningen tills målgången hanterats. Bana, antal varv och sessionstyp ligger kvar tills spelets nya sessionspaket kommer. (`BerattelseVidSessionsbyte`, bekräftat med test)
200. **"Chris, we said hold positions" före ordern.** Ordern köades, du körde om Piastri innan den spelats, och tillrättavisningen ersatte ordern i kön. Därefter kom ordern. Nu gäller en order först när den hörts. Byter ni plats innan den hörts sägs den inte. (`HallPlaceringar`, bekräftat med test)
201. **"Hold positions" på varv 1 av 5.** "De sista 5 varven" var hela racet. Nu gäller också andra halvan av racet. (bekräftat med test)
202. Samma regel för "let him through": den sägs inte om ni hunnit byta plats.

**Kontrollerat utan fel:** ingen kontaktrad med Piastri 21:21:16, eftersom kontakten med Hamilton sades 18 s innan (`KONTAKT_PAUS` 20 s). Varningen 21:20:39 ströks av flashbacken till 2,6 s.

**Till nästa bygge (slutvarvsfokus):** däckraden på sista varvet ("about 26 more laps on this set").

**Verifierat:** 457 tester, gröna med 24 slumpfrön.

# Loggarna 2026-11-07: time trial och race (version ag)

Underlag: `20261107-140203.txt` (kort race och time trial) och `20261107-145156.txt` (race) med dina 100 inspelningar. Varje fel är först bekräftat med ett test mot version af (30 tester föll, 7 kunde inte köras alls) och sedan rättat.

## Fel från loggarna

203. **"Lap deleted" på fel varv (time trial).** Straffet kom 5–7 s efter mållinjen och gjorde det *nya* varvet ogiltigt. Spelet sa sedan att varvet var giltigt (varv 8, 10 och 12). I träning, kval och time trial gäller nu spelets egen flagga för pågående varv (`m_currentLapInvalid`). Visar den inte ogiltigt inom 2,5 s sägs inget, och loggen skriver varför. I race gäller straffet som förut. Straffraden i loggen visar nu också programmets varv, metern och spelets flagga. (`TimeTrialLoggen`)
204. **"35.2 seconds up after sector 2" direkt från garaget.** Varvet från före garaget levde kvar. Garaget meddelas nu även när radion är tyst, och deltat sägs inte på ett varv som började i garaget. Ett delta utanför 0,8–1,25 gånger PB-sektorn räknas som fel data.
205. **Två varvtider med 11 s mellanrum.** Ett varv som "klaras" på mindre än halva varvtiden (sessionstid) sägs inte. Loggen skriver `[varv] ... misstänkt` med detaljer, så att orsaken syns nästa gång.
206. **Bästa varv och PB efter varje varv.** Rutinradion nämner dem bara när de ändrats. Frågar du själv nämns de alltid.
207. **"The car feels slow" förstods inte.** Han frågar nu "Straights or corners?":
     - **Straights:** i garaget ett steg mindre bakvinge med dina värden, i race drag och batteri.
     - **Corners:** "Understeer or oversteer?", sedan den vanliga balansfrågan.
208. **Svaga gissningar.** "Did you mean" kräver nu 0,70 i likhet (var 0,60). Alla tre felgissningarna i loggarna låg på 0,60–0,63.
209. **"Not your fault" fast ni båda fick varning (15:03:57).** Spelet varnade både dig och Leclerc. Nu: "Leclerc has been warned too." "Not your fault" väntar 2 s för att se om du också får ett straff.
210. **"Shall we change the front wing?" mitt i ditt retire (15:07:57).** Taligenkänningen tog mer än 3 s, och under tiden hann frågan köas. Nu gäller:
     - Ingen ny fråga startar medan du pratar eller 8 s efteråt.
     - Köade frågor som inte hörts slängs när du pratar.
     - Efter retire kommer inga fler frågor.
211. **Retire kräver alltid bekräftelse:** "Confirm, you want to retire?" Svara "yes", "confirm" eller "retire" igen.
212. **"Clean stop. Out in P5." när sessionen började i depån.** Första paketet räknas inte längre som depåinfart, och ut ur depån utan sedd infart ger inget depåbesked.
213. **Däckprognos de sista varven.** Under 4 varv kvar sägs ingen prognos, och sista varvet ingen rutinrad om däcken.
214. **Liten skada lät dramatisk** ("something's broken" för 16 %). Under 30 % väljs bara lugna skaderepliker.
215. *Inte ändrat:* första repliken tog 2 s. Rösten värms redan upp vid start, och siffran var snittet för en lång mening (genomgången).

## Taligenkänning

216. **Fraslistan är kvar.** Fritt tal var sämre med din röst ("the garfield slow"). Ovanpå fraslistan kommer två lager:
     - **Nyckelord:** "rear" + "loose", "back end" + "losing", "front" + "pushing", "slow" + "car", "brakes" + "hot" och liknande.
     - **Fri tolkning som reserv:** förstår han inte, lyssnar Vosk igen på samma ljud utan fraslistan (cirka 0,2 s).

     Båda gäller bara frågor och beskrivningar av bilen, aldrig box, retire, plan, tyst läge, körläge eller stallorder. Stängs av med `FRI_TOLKNING`.
217. **Förarnamn:** "where is Norris" och "gap to Hamilton" ger placering och avstånd. Namnen i passet läggs till automatiskt. Piastri, Verstappen, Albon, Gasly, Ocon, Hadjar, Colapinto, Bortoleto och Bottas finns inte i Vosk-modellens ordlista och kan inte höras.
218. **Nya fraser:** "the car feels slow", "slow on the straights/in the corners", "loose in the rear", "the front is pushing", "brakes are hot", "one setting at a time". "I just want to change one setting at a time" ger första ändringen från senaste setupråd.
219. **`loggar\felhorningar.txt`:** det som inte förstods direkt, med vad den fria tolkningen hörde. De 500 senaste raderna sparas (`FELHORNINGAR`).

Mot dina inspelningar:
- "or is" och "where is no race" hörs nu som "where is norris".
- "the car feels slow" ger "Straights or corners?".
- "…loose in the rear" ger balansfrågan.
- 19:19:00 och 19:19:27 ger "one setting at a time".

## Nytt

220. **Coachning kurva för kurva.** Bromszonerna på ditt bästa varv delar in varvet. Kurvan där du tappade mest sägs med:
     - namn på Silverstone, Spa, Monza, Monaco, Suzuka och Interlagos (kontrollerade mot flera källor)
     - nummer på övriga banor ("Turn 11")
     - "braking zone 3" utan `kurvor.json`

     Ny orsak: "You're on the throttle about 30 metres later out of there." Med färre än 3 bromszoner jämförs det i 200 m-bitar som förut.
221. **`hamta_kurvor.py`.** Kör `pip install fastf1` och sedan `python hamta_kurvor.py` en gång med internet. Det skapar `kurvor.json` från F1:s data. FastF1:s cache tas bort efteråt. FastF1 säger själv att kurvdatan är ungefärlig, därför kopplas en plats bara till en kurva inom 150 m. Avståndet skalas mot spelets banlängd.
222. **Track limits på samma ställe** (inom 150 m, beräknat): "Same place as last time." / "That's 3 times at the same corner."
223. **Setupjämförelse** (träning och time trial, ny modul `setupjamfor.py`): "Compared with the last run, rear wing 25 to 30. Two tenths quicker in sector 3."
224. **Läget efter spinn eller krock** (race): "Right, P7 now. We lost 2 there. Norris ahead, 1.8 seconds."
225. **Bromsarna** över 1000 °C i 10 s (programmets bedömning): "Brakes are getting hot, front left at 1080 degrees."
226. **Kalla däck ut ur garaget** (träning och time trial).

## Fanns redan

Dessa föreslog jag som nya, men de fanns redan i koden:
- avbryta med PTT
- "leave me alone"
- varningar för däcktemperatur
- bränsle
- räknare för track limits-varningar
- frågor om slitage, avstånd och placering
- målvarvet

## Ändrade äldre tester (avsiktligt nytt beteende)

- Retire kräver bekräftelse.
- Time trial-straff kräver spelets flagga.
- "how did out" (0,60) gissas inte längre.
- Varven i ett time trial-test tar nu realistisk sessionstid.
- PENA har fältet `distans`.
- Testhjälpen skickar `ogiltig` och `forarstatus`.

**Verifierat:** 500 tester (43 nya), gröna med 24 slumpfrön. Taligenkänningstesterna kördes med riktig Vosk mot dina inspelningar.

**Testa i F1 25:**
1. Time trial: kommer "Lap deleted" bara när spelet visar varvet som ogiltigt? Kommer inget delta direkt efter garaget?
2. Säg "the car feels slow", "where is Norris" och "I just want to change one setting at a time".
3. Kör `hamta_kurvor.py` och sedan time trial: nämner coachraden kurvor?
4. Ändra vingen mellan två runs: kommer setupjämförelsen?
5. Skicka `loggar\felhorningar.txt` tillsammans med loggen.

# Loggarna 2026-11-07 kväll: race 20:24, felhörningar och time trial 21:07 (version ah)

Varje fel är först bekräftat med ett test mot version ag (28 av 29 nya tester föll; det 29:e kontrollerar att race utan fönster fungerar som förut) och sedan rättat.

## Strategi

227. **Spelets depåfönster är din plan.** Du väljer strategin i menyn före racet. Finns ett fönster gäller:
     - Han planerar alltid stoppet. Aldrig mer "we can make it on these" (20:32:09).
     - "Should I box" i fönstret ger "Yes, box this lap. That's the plan."
     - "Should I box" före fönstret ger "Not yet, the window opens on lap 12."
     - Han avråder aldrig i fönstret. Långt före fönstret med däck under 50 % säger han "Bit early … Your call."

     Utan fönster (sprint, korta race) gäller slitaget som förut.
228. **"In nu" eller "ett varv till", varje varv i fönstret** (uppskattningar som kan bli fel ibland, som för en riktig ingenjör):
     - **Undercut:** en bil inom två placeringar har just stannat. Han frågar: "Russell has pitted. Box this lap to cover him?"
     - **Trafik:** du skulle komma ut precis bakom en bil (depåförlusten mot avstånden bakom). Han säger: "Stay out one more lap. Box now and you come out behind Gasly."
     - **Tempo:** senaste varvet ligger inom 0,25 s av stintens bästa. Han säger: "Stay out one more lap, you're still quick on these."
     - **Sista varvet i fönstret:** in, det är planen.

     Loggen skriver `[strategi] varv 12: in (...)`.
229. **Spelets "rejoin"-placering kontrolleras.** "We'd rejoin around P16" var fel, du kom ut P4. Skiljer spelets siffra mer än 3 placeringar från vår egen beräkning (depåförlusten mot avstånden bakom) gäller vår.

## Racet 20:24

230. **"Well done, up one" när bilen framför gick i depån.** Nu säger han till exempel "Russell has pitted, you're up to P4."
231. **Stewards-repliken** sägs bara vid hård kontakt (grad 2), en gång per förare och efter 20 s.
232. **Ingen "lost a position" direkt efter en hård krock.** Lägesrapporten tar det.
233. **Lägesrapport även efter krock** (grad 2) när du tappat placeringar: placering och avstånd fram och bak.
234. **"Okay stay out" godtas.** Fyllnadsord före ett kommando (okay, copy, yeah, right) räknas inte.
235. **Ett beröm åt gången.** Inget "Lovely, mega" 2 s efter "mega lap".
236. **Korta tryck (under 0,5 s) får ingen fri tolkning.**
237. **Varvbesked upprepas inte efter flashback.** "10 laps left" kom inte igen som "10 to go".
238. **"How's the car" efter några kurvor.** Skadebeskedet kommer direkt, men frågan kommer:
     - tidigast efter 30 s
     - efter minst en sektorgräns
     - inte i en duell (under 1 s)
     - inte alls om du redan sagt något om bilen

     Gäller krock, skada och spinn.

## Felhörningarna

239. **"I didn't say anything", "nothing" och "never mind"** räknas som kvittens, och han svarar inte.
240. **"Not now", "later", "ask me later" och "give me a second"** ger "Copy, later." Frågan kommer tillbaka efter cirka 60 s, om du inte sagt något om bilen innan dess.
241. **Tryck under paus eller flashback** (och 3 s efter) ger inget "say again".

## Time trial 21:07

242. **Bara "Entry or exit?"** Säger du själv "mid-corner" förstås det ändå.
243. **"Is the rear" räknas som ett svar.** Svar som börjar med "is" räknades förut som en ny fråga.
244. **"Did you mean" tar aldrig över hans egen fråga.** Han ställer om frågan i stället: "Sorry, didn't get that. Is it the front or the rear …"
245. **Retire finns bara i race.** Meningar över 10 ord ger aldrig kommandon. 21:19:50 innehöll "abort".
246. **"I don't understand" stryker hans fråga:** "No worries, forget that one." Utan pågående fråga upprepar han som förut.
247. **Track limits i time trial och kval sägs vid mållinjen,** enligt spelets slutgiltiga besked (paket 11, han väntar upp till 4 s): "Lap time 1 10.4. That one won't count though … Track limits. Same corner again." Spelets flagga under varvet visade sig opålitlig (varv 9 blev PB efter "Lap deleted").
248. **"Both" eller "everywhere"** på "Straights or corners?" ger en kontroll i spelets data, i den här ordningen:
     1. skada
     2. däcktemperatur
     3. slitage
     4. batteri (race)
     5. annars coachraden om var du tappar mest

     "Both" ligger inte i fraslistan (det gjorde brus till "both"). Den fria tolkningen fångar det.

## Taligenkänning

Fraslistan är kontrollerad mot alla 100 inspelningar. Inget blev sämre, och dessa blev rättare: "I didn't say anything", "you can ask me that …" och "the rear". "Forget it" lades inte till ("target" hördes då som "forget").

**Mikrofonen:** ingen av kvällens inspelningar var klippt. Varningen gällde enstaka toppar.

## Ändrade äldre tester (avsiktligt nytt beteende)

- Frågan om kurvdel är "fraga_in_ut".
- Bilfrågan efter skada, krock och spinn kommer efter 30 s och en sektorgräns.
- Hård kontakt ger "kontakt_stor" utan fråga.
- Stewards bara vid grad 2.
- "What do you mean" är egen avsikt (`forstar_inte`).
- Fönstret gäller även när slitaget räcker.
- Strategitester utan fönster har `pit_fonster=(0, 0, 0)`.
- Struket varv sägs vid mållinjen, och spelets historik skickas i testerna (`spelets_varv`).

**Verifierat:** 529 tester (29 nya), gröna med 24 slumpfrön.

**Testa i F1 25:**
1. Race med depåfönster: kommer "Window opens", sedan in nu eller ett varv till, och "Yes, box this lap" på din fråga?
2. Krock: kommer bilfrågan först efter en stund?
3. Time trial: kommer track limits med varvtiden, och svaret "entry or exit"?
4. Säg "not now" på en fråga, och "both" på "Straights or corners?".

# Loggarna 2026-11-09: race 18:37, time trial 19:00 och 19:52, race 20:09 (version ai)

Stabiliseringsbygge, inga nya funktioner. Varje fel bekräftades med ett test mot version ah innan det rättades (`tests/test_version_ai.py`).

## Time trial

249. **Omstart av varvet** ("restart lap"): spelets varvtid börjar om utan att varvnumret ändras. Då nollställs ogiltigt, incident och track limits från det avbrutna försöket. Förut sa han "Looked like you had a moment on that lap" på ett rent varv (varv 9, 11 och 15 kl. 19:14, 19:18 och 19:28). Konsolen visar `[varv] varv 9 startades om`.
250. **Varvtiden upprepas inte.** Utanför race sägs den bara vid mållinjen (eller som PB/sessionsbästa). Rutinradion sa den förut igen 1–2 minuter senare (19:19:35, 19:22:38, 19:24:51 och 19:58:26).
251. **Track limits-straffet** räknas på händelsens varv om det gällde varvet som just tog slut.

## Samtal

252. **Fler svar på "entry or exit?":** out, coming out, out of the corner, on the throttle, the power, traction (= exit) och going in, into the corner, the brakes, braking, turn in (= entry). "Out are the corner" (19:26:42) förstås nu.
253. **Frågan varieras:** "Entry or exit?", "On the brakes or on the throttle?", "Turn-in or getting on the power?" och "Is that braking or traction?". Alla svar ovan gäller oavsett variant.
254. **"I don't know"** på en fråga: på "entry or exit?" ett allmänt råd för understeer eller oversteer, annars "No worries, tell me when you know." Den fria tolkningen används nu även som svar på hans fråga (20:02:48 hördes "i don't now", fritt "i don't know").
255. **Högst två omfrågningar,** med en ny formulering varje gång. Sedan släpper han frågan (eller ger det allmänna rådet).
256. **"What", "again" och "yes say again"** betyder att han upprepar senaste repliken (19:54:39–19:55:06).
257. **Säger du "understeer" eller "oversteer" på en bilfråga** är det svaret, även om meningen innehåller annat. Förut blev "let's push … understeer in the corner" push-läge och sedan "understeer or oversteer?" (20:02:23).

## Radion

258. **Svaret till dig kommer först.** Fönstret efter radioknappen hålls öppet tills taligenkänningen är klar (högst 6 s). Förut hann "You've got overtake" före "Copy, box this lap" (18:41:35). Med samma prioritet går svaret till dig före annat.
259. **Tystnaden efter en fråga gäller direkt** när frågan spelats. Förut hann "Mega! Fastest lap" in 2 s efter "how's the car?" (18:39:15).
260. **Samma rutinreplik ordagrant** sägs inte igen inom 5 minuter. Svar till dig och viktigt (prio 1–2) upprepas alltid.
261. **Långsammare och starkare röst,** överst i `installningar.py`:
     - `TEMPO = 1.20` (förut 1.08)
     - `PAUS_MENING = 0.25`: kort tystnad mellan meningarna
     - `NIVA_DB = 3.0`: starkare tal med en begränsare som ser framåt, så topparna inte klipps. Uppmätt med riktig röst: cirka 2 dB starkare. 4 ger cirka 2,7 dB.

     Ljudcachen skapas om automatiskt.

## Race

262. **"Battery's low"** sägs högst en gång på 3 minuter, oavsett om bilen är framför eller bakom (20:14:19 och 20:14:24).
263. **Lägesbeskedet efter en incident** räknar från bästa placeringen 30 s före. Förut: "Still P20, nothing lost" efter att placeringarna runnit iväg med trasig vinge (18:43:58).
264. **"Lost 3 there" och "4 down"** sägs inte båda. Hann tappet sägas efter att lägesbeskedet köats, stryks lägesbeskedet.
265. **Hela framvingen:** "Front wing is damaged on both sides, 100 percent." i stället för två meningar.
266. **Berättelsen:** ingen "Clean start" om det blev kontakt på varv 1. I stället "Busy first lap from P2."

## Taligenkänning

Fraslistan är kontrollerad mot alla 100 inspelningar. "I don't know" lades **inte** till i fraslistan: ordet "know" gjorde "no" till "don't know" i tre inspelningar. "I don't now" och "i don't no" förstås ändå. Med de tillagda fraserna blev "out are the corner" → "out of the corner", och "what" och "again" förstås. Ingen inspelning som förstods förut blev fel.

**Känt:** utan en öppen fråga ger "let's push … understeer" fortfarande push-läge.

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_lite_saktare`: tempot får vara upp till 1.25.

**Verifierat:** 558 tester (30 nya), gröna med 24 slumpfrön.


# Loggarna 2026-11-12: time trial 19:38, race 20:09, time trial 20:31 (version aj)

Felen bekräftades med testerna i `tests/test_version_aj.py` mot version ai innan de rättades.

## Fel

267. **Omstart av varvet kraschade** (31 gånger i loggen): `data` i stället för `d` i `race_engineer.py`. Track limits från det avbrutna försöket glömdes därför aldrig.
268. **Spelets "ogiltigt" låg kvar efter en omstart** (21:24:01) och gjorde nästa varv ogiltigt. Flaggan räknas nu först när spelet visat giltigt en gång, högst 4 s.
269. **Setupraden i loggen** skrevs inte när bara bromstryck eller fjädring ändrades. Nu skrivs den vid varje ändring. Ingenjörens "brake pressure 100 to 95" 21:20 var troligen rätt.
270. **Valet av repliker gick i fast ordning.** Väljaren mindes alla varianter utom en, så åtta uppmuntringar kom i exakt samma ordning varv efter varv. Nu minns den hälften och slumpar bland resten.
271. **"How's the car?" kom 14 s efter en kontakt** (20:10:57). Väntan räknas nu från det senaste som hänt: kontakt (även lätt), avåkning eller skada.

## Samtal

272. **Box:** "I have to box", "I need to box", "box me", "box box box …" m.fl. är kommandon. En mening som bara handlar om box men inte är en känd fras ("me box", "the damage to box") ger "Box this lap, is that right?" i stället för "say again". Inget stopp utan ett tydligt ja.
273. **Grip:** "need more grip", "more grip on it", "grip", "no grip", "losing grip" ger "Front or rear?". Fram = understeer, bak = oversteer, sedan in eller ut.
274. **Rättelse:** "understeer not oversteer" inom 90 s behåller in/ut från förra beskedet.
275. **"Spin out of the corner"** är oversteer på utgången (förut skada, "wing").
276. **"I don't understand" efter ett svar:** "Sorry, I took that as a question about damage …". Andra gången släpper han det.
277. **Korta svar** ("throttle" 0.50) godtas från säkerhet 0,40 när han väntar på svar på sin egen fråga.

## Setupråd

278. **En ändring i taget.** Säger du samma problem igen och har gjort ändringen kommer nästa steg. Har du inte gjort den kommer samma igen.
279. **Inga siffror medan du kör.** Bara riktningen ("soften the rear suspension a little"). Med siffror när du kör in i garaget.
280. **Setupjämförelsen** räknar inte upp inställningarna, nämner bara största skillnaden, hoppar över varv med snurr och skillnader över 2 s, och säger samma slutsats en gång.

## Färre siffror medan du kör

281. **Varvet vid mållinjen:** ingen varvtid och inget bästa. "That lap's deleted. Track limits." eller "Two tenths quicker than your recent average." Ett vanligt varv utan jämförelse ger tystnad.
282. **PB och bästa i passet:** bara skillnaden i ord ("That's a PB! You've found two tenths.").
283. **Målvarvet:** "Your best sectors say there's two tenths more in it." Frågar du får du tiderna.
284. **Avstånd i rutinradion** avrundas ("about two seconds"). Efter en incident: placeringen och bara närmaste bilen.
285. **Skador i ord** ("The front right wing is badly damaged"). Procent när du frågar.
286. **Larm om däck och bromsar** utan temperaturer, balansråd utan slitageprocent.
287. **Sektortapp** sägs inte för varv med snurr eller över 2 s.

## Race

288. **Kraftig vingskada (50 % eller mer) med varv kvar:** ingen "Manage it for now". Vingfrågan går före bilfrågan. Varför den uteblev 20:10 gick inte att återskapa.

## Upprepningar

289. **42 uppmuntringar** (förut 8).
290. **Vid "Avslutat"** listas repliker som sagts minst 3 gånger: `[upprepning] 4x '...'`.

## Ljud

291. **Lite mindre radioeffekt:** bredare band (ca 280–4400 Hz i stället för 350–3800), diskant 4 → 3 dB, kompression 6 → 5, mattnad 2 → 1,5, brus 0,005 → 0,004. Värdena står överst i `radio_effekt.py`. Cachen byggs om (effektversion 3), så kör `forgenerera.py`.

## Struket

Punkt 8 i genomgången: startplatsen är spelets `m_gridPosition` (kontrollerat mot specen) och "fastest lap" spelets egen FTLP-händelse. P1 → P5 → P9 → P22 stämmer.

## Ändrade äldre tester (avsiktligt nytt beteende)

- Siffror i larm, PB, målvarv, setupråd och setupjämförelse: `test_fas2_dack_rivaler` (3), `test_logg_1101` (6), `test_version_ad` (2), `test_version_ag` (4), `test_version_ai` (2), `test_version_y` (2), `test_logg_1101b` (1).
- "No grip" och "losing grip" ger "Front or rear?": `test_logg_1026`, `test_logg_1101b`.
- "Me to box" ger en bekräftelsefråga i stället för "say again": `test_samtal`.

**Verifierat:** 593 tester (41 nya), gröna med 24 slumpfrön. De nya fraserna är inte provade mot Vosk.


# Loggen 2026-11-14: race 10:48, time trial 11:07, race 11:41 (version ak)

Felen bekräftades med testerna i `tests/test_version_ak.py` mot version aj innan de rättades.

## Flashback

292. **Samma skada sades igen efter varje flashback** (10:54–10:58, "front wing badly damaged" fem gånger). Skadan som sagts minns i 150 s. Samma del sägs igen bara om skadan är minst 10 % större.
293. **Samma fråga ställdes igen efter flashback** ("box for a new front wing?" fyra gånger på 37 s). En fråga som hörts före en flashback ställs inte igen inom 150 s.
294. **Samma varv berömdes två gånger** (10:58:35 "benchmark", flashback, 10:58:50 "personal best"). Spärren mellan snabbaste varv och PB använde fel namn (`nytt_basta` i stället för `nytt_basta_kort`) och fungerade aldrig. Nu ett beröm per varv, även efter en flashback.

## Race

295. **Ingen vingfråga med 3 varv kvar eller färre**, utom vid minst 75 % skada (10:57:05). "Should I box?" svarar då att stoppet kostar mer än vingen.
296. **Snabbaste varv** sades tre gånger på fem varv (11:41). Första gången en hel replik, sedan en kort rad ("Quicker again."). Varvet direkt efter ett snabbaste varv sägs inget.
297. **Däcken i rutinradion i ord** (11:46:13: tre siffror med två varv kvar): "Tyres will make the end.", "Tyres are holding up well.". Högst en siffra (varv kvar i däcken). Frågar du får du alla siffror. "Info." är borttaget som inledning.
298. **"Is he gaining?"** fanns inte (11:44:30 'is again', 11:44:55 'is the car behind going on me' gav bara avståndet). Nu svarar han med trenden per varv ("gaining, about two tenths a lap" / "pulling away" / "steady"), eller jämfört med mållinjen om det bara finns ett varv. "Am I catching him?" gäller bilen framför.
299. **Antonelli-raden:** "Overtake on the car behind, it's Antonelli" är ersatt av "Antonelli behind has overtake. Defend."

## Time trial

300. **Dubbelt PB** (11:35:56 "Quickest this session" och 11:35:59 "That's a PB!"). "Bästa i passet" väntar 4 s och stryks om PB för samma varv kommer.
301. **Garaget:** bara siffrorna ("Here are the numbers. Soften the rear suspension, 14 to 12."), inte hela meningen igen (11:09:15 och 11:09:49).

## Samtal

302. **"Slow in the corners" + "I don't know":** "Give it a lap and see which end is letting go." Efter ett helt varv (tidigast 50 s) frågar han "front or rear?" igen. Säger du själv något om bilen under tiden stryks frågan.
303. **"Say again, was that say again?"** "Say again" föreslås aldrig som gissning.
304. **"In the corner"** som svar på "Straights or corners?" är kontrollerat (test).

## Upprepningar

305. **Samma avslut två gånger i rad** (11:44:10 "Keep that rhythm.", 11:44:14 "Keep the rhythm."). Väljaren undviker avslut som använts i de 6 senaste valen, även från andra situationer. "Great pace." är borta från omkörningsreplikerna (28 st).

## Första radio check

306. **Taligenkänningen byggdes om vid första trycket i varje race.** Förarnamnen kommer i början av passet och igenkännaren med alla fraser byggdes om först när du tryckte. Nu byggs den direkt i bakgrunden. Kommer namn mitt i ett anrop byggs den efter anropet (förut kunde anropet tappas).
307. **Uppvärmningen värmde inte upp.** "Radio check." låg i cachen, så rösten räknades aldrig fram vid start. Nu görs en riktig syntes i bakgrunden, och svaren på radio check läggs i cachen. Uppvärmningen räknas inte i `[resurs] rost`.
308. **Loggen visar tiden:** `[ptt] tolkat pa 0.4 s` och `[ptt] svaret borjade 2.1 s efter att du slappte knappen (rosten 0.6 s)`.

## Röst

309. **Stämningar:** glad (omkörning, snabbaste varv, PB, vinst, pall), fokuserad (skada, straff, flaggor, sista varvet, försvar) och mjuk (tappad placering, krock, utbrytning). Glad: lite snabbare, 1,5 halvton högre, livligare intonation och 1,5 dB starkare. Lugn är rösten som förut, så den gamla cachen gäller. Värdena står i `radio.py` (`STAMNINGAR`). Stäng av med `STAMNING = False` i `installningar.py`. Provskript: `python stamning_test.py`.
310. **Jubel från garaget** vid vinst (cirka 10 dB under rösten) och pall (cirka 16 dB under), från `ljud\jubel*.wav`. Det mixas in efter radions kompressor (före den tryckte kompressorn upp jublet nästan till röstens nivå) men genom samma filter. Nivån ställs med `JUBEL_DB` (standard -12) i `installningar.py`. Bara wav-filer används.

Nya rader som går att lägga i `installningar.py` (utan dem gäller standardvärdena):

```
STAMNING = True       # False = samma rost hela tiden
STAMNINGAR = None     # None = standardvardena i radio.py
JUBEL = True          # garaget jublar vid vinst och pall
JUBEL_DB = -12        # -8 = starkare, -16 = svagare
```

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_logg_1101.test_sessionsbasta_utan_pb`: väntar 7 s ("bästa i passet" väntar 4 s på PB).
- `tests/hjalp.py`: testradion tar emot stämning och jubel.

**Verifierat:** 630 tester (37 nya). Stämningar och jubel är provade med en konstgjord röst (tonhöjd, längd och nivåer uppmätta), inte med Piper. De nya fraserna är inte provade mot Vosk.


# Version al: listan med 20 punkter (2026-11-15)

Nya funktioner. Testerna finns i `tests/test_version_al.py`.

## Röster

311. **Bara den milda glada rösten** (5 % snabbare, 1,5 dB starkare, ingen tonhöjd) vid vinst, pall, PB, snabbaste varv och omkörningar. Fokus och mjuk är borttagna.
312. **Ny ingenjörsröst:** `TALARE` väljer talare i en röst med flera talare (vctk 69). Cachen byggs om för den nya rösten.
313. **Stallchefen:** en annan talare i samma röstmodell (vctk 76, eget tempo). Inga extra resurser. Han hörs efter vinst och pall, och med högst en skarp order per race eller pass. I loggen står `[stallchef]`. Med en röst som bara har en talare tar ingenjören hans repliker.

## Time trial

314. **Tre ogiltiga varv i rad:** "Ninety percent, one clean banker lap." En gång per svit.
315. **Krasch eller omstart:** efter 4 s en lugn påminnelse (andas, slappna av i händerna), högst var fjärde minut. Omstart när du kör in i garaget räknas inte.
316. **Tre krascher eller omstarter på 3 minuter:** stallchefen beordrar ett lugnt varv.
317. **En kurva i taget:** är det samma kurva som förra varvet säger han "Forget the rest of the lap, just nail that one."
318. **Jämnhet:** har en sektor över 0,25 s spridning på fem rena varv (minst dubbelt så mycket som de andra) säger han till. Högst var femte varv.
319. **Sammanfattning i garaget:** runnens bästa varv mot PB, eller "no clean lap", före setupsiffrorna.

## Race

320. **Två varningar för track limits med två varv kvar:** skarp order från stallchefen.
321. **Sista varvet, P4 och bilen framför inom 1,5 s:** "Empty the battery, everything you've got."
322. **Start:** genomgången före start slutar med en rad om första varvet ("Survive, then we race").
323. **Mål från minnet:** efter "Last time here you finished P4" kommer "Let's beat that P4 today."
324. **Försvar:** bilen bakom inom 1 s och minst 0,15 s snabbare i en sektor (spelets sektortider): "He's quicker in sector 2. Cover the inside into Turn 4." Kurvan är första kurvan i sektorn från kurvlistan. Högst varannan minut per bil.
325. **Däcktaktik i rutinradion** utan siffror: äldre, nyare, mjukare eller hårdare däck ger "he'll fade, be patient" och liknande. Frågar du får du varven som förut.
326. **Red mist:** rattkorrigeringar per varv skrivs i loggen (`[red mist] varv 5: 42 rattkorrigeringar (snitt 30) HOGT`). Ingenjören säger inget än. Gränserna sätts när vi sett dina loggar.

## Samtal

327. **Personlig radio check** (7 av 10 gånger före start och i time trial): banan, förra resultatet där, regn i prognosen. "Loud and clear, Chris. Monza again. Last time here P4, let's beat that."
328. **Interna skämt:** track limits i en kurva som du gått utanför i minst 4 gånger (alla pass, sparas i minnet per bana) ger "Turn 4 again. You two really need to talk." Ett per pass.

## Inte gjort

Punkt 20 (uttalet med den nya rösten) väntar på en logg. Punkt 4: påminnelse om att ta bort den gamla rösten efter några sessioner.

## Inställningar (lägg till i `installningar.py`)

```
ROST = "en_GB-vctk-medium.onnx"
TALARE = 69
TEMPO = 1.75
STALLCHEF_TALARE = 76
STALLCHEF_TEMPO = 1.1
```

Raderna `STAMNING` och `STAMNINGAR` från förra gången kan tas bort, standardvärdet är nu samma milda glada röst. Gamla rösten: `ROST = "en_GB-northern_english_male-medium.onnx"`, `TEMPO = 1.20` och ta bort `TALARE` (stallchefen tystnar då och ingenjören tar hans repliker).

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_fas2_dack_rivaler.test_dackskillnad_i_rutinradion`: däcktaktik i ord i stället för varv.
- `test_samtal.test_pa_griden_pepp`: radio check kan vara personlig.
- `test_version_ak.test_stamning_fran_replikens_kod`: skada är den vanliga rösten.

**Verifierat:** 655 tester (25 nya), gröna med 24 slumpfrön. Rösterna och stallchefen är provade med en konstgjord röst, inte med Piper.


# Version am: loggarna 2026-11-15 och listan (2026-11-15)

Testerna finns i `tests/test_version_am.py`.

## Röst och radio

329. **Kortare paus före svar:** 0,5–1 s (förut 1,2–2,2 s). Radio check tog 2,7 s fast svaret låg i cachen.
330. **Stallchefen upprepar inte "P1" och "Chris"** direkt efter ingenjören.
331. **Radio check:** 30 vanliga svar, 21 före start och 4–6 av varje personlig sort. Färre börjar med "Loud and clear".
332. **Senast använda repliker minns mellan passen** (`minne\senaste_repliker.json`), så samma rad inte kommer direkt igen nästa pass.

## Samtal (time trial 16:30)

333. **"Is that braking or traction?" är borttagen.** Den förvirrade ("what do you mean"). Ny variant: "Going into the corner or coming out?"
334. **Både ingång och utgång i svaret** ("braking on exit") ger en ny fråga i stället för en gissning.
335. **"No, I didn't say that"** stryker senaste rådet: "Copy, scrap that one."
336. **"Never mind" och "forget it" var som helst i meningen** släpper det, även mitt i en fråga.
337. **Problemord** (grip, coming out, losing, can't ...) väger tyngre än "fine/good". "I can't find the grip..." blev förut "Copy, good to hear."

## Race

338. **Din varning före andras:** "Warning from the stewards ... Leclerc got a warning for that one as well."
339. **Ingen "defend" när du drar ifrån:** "Verstappen is six tenths back, but you're pulling away."
340. **"He'll fade" bara om hans varvtider sjunker** (senaste varvet 0,15 s långsammare än de två före). Annars "he's holding his pace".
341. **Genomgången:** raden om första kurvan är borttagen ur målraderna (raden om första varvet säger det).

## Time trial

342. **Krasch = farten under 60 km/h inom 4 s** (spinn eller stopp). Att bara gå utanför banan räknas inte. Stallchefen var på väg att säga "stop driving angry" efter tre avåkningar.
343. **Sammanfattningen i garaget** räknar bara rena varv utan avåkning. Mer än 2 s från PB ger bara tiden.
344. **Kurvfart i ord på banan** ("Carry a bit more speed through the slowest part there"). Siffran står i loggen.
345. **Hela setupen sparas med PB**, inte bara vingar och bromsbalans.

## Bara i loggen (gränserna sätts när vi sett dina siffror)

346. `[gas+broms]` sekunder med gas och broms samtidigt per varv, med platserna.
347. `[vaxling]` uppväxlingar, varvtal vid växling och tid på begränsaren.
348. `[motor]` högsta motortemperatur och `[tryck]` däcktryck fram/bak per varv.
349. **Red mist med flashback:** varv med flashback räknas inte, och varv 1 ingår inte i snittet.

## Övrigt

350. **Felmeddelanden hamnar i loggfilen** (förut bara i fönstret).
351. **Startbesked om kurvor:** `[kurvor] 25 banor med kurvnummer` eller att `kurvor.json` saknas.
352. **Nytt `hamta_kurvor.py` utan F1-konto** (MultiViewers öppna bandata, inga extra paket). Inte provat mot internet härifrån.
353. **Testerna låser inte längre dina inställningar** (`TEMPO`, `NIVA_DB`).
354. **`uttal_test.py`** använder samma talare som ingenjören.

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_samtal`: pausen före svar är 0,5–1 s.
- `test_version_ad.test_lagre_minimifart`: kurvfarten i ord.
- `test_version_ac` och `test_version_ai`: kontrollerar bara att `TEMPO` och `NIVA_DB` är rimliga.
- `test_version_al.test_daktaktik_utan_siffror`: "he'll fade" kräver att han tappar.

**Verifierat:** 674 tester (19 nya), gröna med 24 slumpfrön.


# Version an: loggarna 2026-11-16 och listan (2026-11-16)

Testerna finns i `tests/test_version_an.py`.

## Säkerhet

355. **Bryta racet:** "abort" räknas inte längre ("talking about Lawson" hördes som "abort"). Innehåller svaret "don't", "not" eller "no" är det ett nej. "Well I don't want to retire" godkändes förut.
356. **Nej på box-, ving- och retirefrågor:** "no box", "out", "don't box", "stay out" och "no" var som helst i meningen.

## Buggar

357. **Fel namn vid depåstopp:** bilen som hamnat närmast bakom dig, inte den första som syntes i depån ("Norris has pitted" sex gånger).
358. **Placering efter flashback** börjar om tyst ("dropped us to P8").
359. **Målgång vid sessionsbyte** på de två sista varven fångas. `[session]` i loggen visar varv, status och varför.
360. **Kalla/varma däck** högst två påminnelser, sedan bara om det blivit minst 5 °C sämre.
361. **"Did something happen?"** frågas inte vid en känd stor skada (40 % eller mer).
362. **Frågor räknas inte som åsikter** ("What is okay?" gav "good to hear"). "I don't understand" ger ingen "did you mean"-fråga.
363. **"Harder hards"** blev "on the hards, harder than ours". Målraderna före start nämner inte starten.

## Nya frågor

364. "Is this the last lap?", "Am I within a second of …?", "Should I box or retire?".

## Röst

365. **Stallchefen från en egen röstfil** (`STALLCHEF_ROST`). Den laddas bara om en replik saknas i cachen, alla hans repliker skapas vid start och sedan släpps rösten. Ingenjören har sin vanliga röst.

## Setup

366. **Alla 19 inställningar** (camber, toe, markfrigång, motorbroms, däcktryck och fjädring fram nya) och 3–4 ändringar per problem enligt din tabell, minsta ingreppet först. Hjulspinn ger nu mer öppen diff (förut mer låst).
367. **Utvärdering i garaget:** gjorde du ändringen och blev runnen minst 0,15 s långsammare säger han "That change didn't help, go back to 14". Den ändringen hoppas över nästa gång på samma bana (sparas i minnet). Gav den tid säger han det.
368. **Däcktemperaturen under runnen** ger råd om däcktryck eller toe i garaget.
369. **Skillnad mot PB-setupen i ord** vid start av time trial ("Compared to your PB setup here, you had less front wing and a softer rear").

## Time trial

370. **PB-trend per bana** över flera dagar.
371. **Plan för passet** en gång per pass.

## Race

372. **Radiotiming:** vanlig info väntar medan du bromsar hårt eller är mitt i en kurva, högst 4 s. Varningar och svar går direkt.
373. **Vinster i rad på banan** nämns före start.
374. **Loggrader:** `[depa] box-anrop vid X m` (för gränsen för "too late") och `[prognos]` vid depåstopp.

Undercut-varningen fanns redan: han frågar om han ska täcka bilen bakom när den går i depå.

## Inte gjort

Kurvan som kostar mest per bana. Inspelning av race (eget bygge).

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_logg_1101`, `test_version_aj`: nya ordningen i setupråden (minsta ingreppet först).
- `test_version_ad.test_tt_setup_fran_pb`: skillnaden mot PB-setupen i ord.
- `test_nytt_n`: "abort race" är inte längre retire.

**Verifierat:** 687 tester (13 nya), gröna med 24 slumpfrön.


# Version ao: loggarna 2026-11-20 och listan (2026-11-20)

Testerna finns i `tests/test_version_ao.py`.

375. **Krasch och omstart inom 10 s räknas som en händelse** (stallchefen kom för tidigt, 20:05).
376. **Tappräknaren börjar om vid flashback** ("that hurt, 3 places", 20:23:41).
377. **Fler varianter i berättelsen** (3–9 per rad, förut 1–2), i genomgången och i "had a moment" (14 varianter). "Had a moment" sägs bara varannan gång.
378. **Snabbaste varv efter ett dåligt race** (P11 eller sämre, eller 3 platser ner) kommer före avslutningen: "At least we took the fastest lap."
379. **"Need more speed on the straights"** ger rådet om vingen.
380. **Samma bil nämns inte två gånger vid depåstopp** ("Russell has pitted" två gånger).
381. **Redan svårt skadad del** (över 50 %) får en kort rad vid nästa smäll: "More damage on the front wing."
382. **"Both" på frågan om ingång eller utgång:** "go", "boat", "bot" räknas som both, bara där.
383. **Kommandon (box, retire) kräver att den fria tolkningen håller med.** Hör den något annat frågar han igen.
384. **Setupraden visar bara det som ändrats**, även camber, toe, höjd, motorbroms och tryck.
385. **"Need to get faster"** ger coachens svar.
386. **"Rear" eller "front" som svar på "How's the car?"** ger frågan om ingång eller utgång.
387. **Ingenjören säger till om körstil**, högst en gång per pass och sak: red mist (1,5 gånger ditt snitt), gas och broms (över 1,5 s per varv eller 0,5 s på ett ställe), växling (under 80 % av max eller över 1 s på begränsaren), motor (över 130 °C).
388. **Ett giltigt svarsord godtas från 0,20 säkerhet** ("exit" 0,33 kastades bort). Inte på frågor om box, vinge eller retire.
389. **Fram/bak och in/ut från första meningen** gäller, han frågar inte om dem igen.
390. **Garaget: okänt PB ger bara tiden** (förut "new PB" fast det inte var det).
391. **"Pit wall status: relaxed" är borttagen.**
392. **Inget beröm eller "clean" inom 30 s efter en avåkning**, eller på ett varv med avåkning.

## Ändrade äldre tester (avsiktligt nytt beteende)

- `test_logg_1101`, `test_version_aj`: setupraden visar bara ändringen.
- `test_version_ad.test_berattelsen`: tål varianter i berättelsen.
- `test_version_ai.test_hogst_tva_omfragor`: "go" betyder nu "both" på in/ut-frågan.


# Version ap: loggarna 2026-11-27 och listan (2026-11-27)

Testerna finns i `tests/test_version_ap.py`.

393. **Uttalstestet hoppar over sig sjalvt** nar uttal_test.wav saknas.
394. **Straff mitt i racet:** kom ingenjoren in efter start svarar han "Nothing on our screens" i stallet for "all clear" (19:56:25). **"Why do I have a penalty?"** ger orsaken fran spelets senaste straff, annars "No reason on our screens".
395. **"Is okay", "are good", "will bad"** ar svar pa "How's the car?" (20:15, 20:49). "How's the car ... rear bad" ar fragan upprepad plus svaret, inte en skadefraga.
396. **Ingen "hold positions" inom 30 s efter "ga for det"** (20:18:22). Pallrepliken sager inte "last lap" igen.
397. **Vader:** rutinradion tar inte upp ett amne du fragat om de senaste 2 minuterna (19:54:39). Ingen regnvarning de forsta 3 s av ett pass (19:51:20).
398. **"What happened?"** efter ett langsamt varv ar en fraga: ditt svar (regn, misstag, annat) far ett svar (19:53:59).
399. **Malgang i poangen men 3+ platser ner:** ingen "nice job" (20:19:30).
400. **uttal_kontroll.py** (nytt): Piper laser alla fasta repliker, Vosk lyssnar, och de som inte later som texten hamnar i loggar\uttal_kontroll.txt. Mellandacksrepliken ar omskriven.
401. **Cachen:** forgenerera.py anvander samma rostinstallningar som ingenjoren (forut saknades paus och +3 dB, sa filerna anvandes aldrig). Filtret och rostfilen ingar i cachenyckeln.
402. **Vaxlingskommentaren:** inte pa varv 1 eller forsta halva varvet, och han sager om det ar begransaren eller tidiga uppvaxlingar.
403. **Hogst tva meddelanden i rad:** sedan 4 s tystnad for vanlig info och fragor. Kritiskt, prio 2 och svar till dig gar direkt (20:53:56-20:54:06).
404. **Sista varvet:** bilen framfor inom 1 s ger "go for it" (21:08:54). Batteriet: aldrig "harvest" pa sista varvet (21:09:34).
405. **Fler varianter:** batteri med bil nara (7) och "quicker in sector" (7).
406. **Tydligare:** golvskadan ("less grip in the fast corners") och "Lost {n} places".
407. **"Flag that"** markerar de tva senaste meddelandena i loggen (`[markerad]`) och sparar ljudet i loggar\markerade (rensas efter 30 dagar). Svaret ar "Copy", en vantande fraga ligger kvar. Paminnelse vid start.

## Andrade aldre tester (avsiktligt nytt beteende)

- `test_tavling.test_inga_straff`: startar pa varv 1 (mitt i racet blir det "nothing on our screens").
- `test_radio.test_prioritet_forst`, `test_fas2_dack_rivaler.test_bilen_framfor_stannar...`: pausen efter tva meddelanden i rad.
- `test_version_al.test_sista_varvet_pallen_inom_rackhall`: godtar pallrepliken utan "last lap".
- `test_version_ai.test_niva_hojer_talet_utan_att_klippa`: hoppar over sig sjalvt utan uttal_test.wav.


# Version aq: uttalet och loggarna 2026-11-28

Testerna finns i `tests/test_version_aq.py`.

408. **"Don't take any risks"** (25 repliker) har bytts mot andra avslutningar. "Risks" lat som "rizz".
409. **"Get in!"** har bytts mot "Yes!", "Lovely!" och "Great stuff!". "Well done, up one" ar nu tva meningar: "Well done. That's a place."
410. **"Hmm."** ar borttaget (37 repliker), och "Keep him in sight" har blivit "Stay with him".
411. **Uttalskontrollen:** "high tyre wear", "Mind the tyres, though", "And that's a position", "Bad luck there" och "Understeer or oversteer?" ar omskrivna. Fragan ar nu "Is it the front or the rear?", och svaren fungerar som forut.
412. **Ingen "How's the car?"** pa in- och utvarvet (19:13:19).
413. **"Front tyres are locking"** tolkas nu som framdacken, sa svaret galler bara dem (19:19:24).
414. **Genomgangen** sager inte samma placeringar tva ganger (19:21:25).
415. **Track limits:** varningen kommer forst, sedan straffet den gav (19:21:03).
416. **Dackskada 95-100 %** ar en punktering: "Puncture! Box this lap." Skador direkt efter en flashback kontrolleras igen efter 3 s, eftersom det kan vara gammal data (19:29:58).
417. **Hogst ett berom forst:** 89 repliker andrades, t.ex. "Lovely, mega, great job" som blev "Great job" (19:31:08).
418. **En fraga som avbryts av en paus** raknas som stalld och stalls inte igen direkt efter (19:33:42/46).
419. **Kontakter som spolats bort** med en flashback finns inte i genomgangen (19:40:59).

Replikbanken: nya mallar dack_punktering och berattelse_mal_ingen_vag. Inga aldre tester har andrats.


# Version ar: loggarna 2026-11-29 (race 11:07, time trial 11:30)

Testerna finns i `tests/test_version_ar.py`. Varje punkt ar kontrollerad mot tidigare andringar. Andring 382 ("go" = both) ligger kvar. Punkt 421 ar ett undantag fran andring 12.

420. **"Yeah box box box box box"** ar ett ja pa vingfragan (11:08:06). Andring 63 godkande bara "yeah box".
421. **Fragor om bilen ligger kvar efter en flashback** ("Straights or corners?", 11:18:44). Ovriga fragor glomms som forut.
422. **Ingen attack mot stallkamraten efter "hold positions"** (11:23:32). Det galler batteriet, sista varvet och pallraden.
423. **"The rear bad"** ger skadan pa golv, diffusor eller bakvinge, inte framvingen (11:24:27).
424. **Protester** ("not my fault", "I didn't do anything", "he hit me/ran into me") far ett svar och tolkas inte som en vaderfraga (11:25:13).
425. **Hogst en batterirad pa 30 s**, framat och bakat tillsammans (11:16:14/22).
426. **Ingen bilfraga pa sista varvet** (11:25:23).
427. **Time trial:** fragor om bilar runt dig ger "It's just you and the clock." "Gaining ... coming out of corners" handlar om bilen (11:34:42, 11:40:49).
428. **Axel i beskrivningen ger svaret direkt:** "terrible grip in the rear when I'm coming out of corners" -> oversteer pa utgangen, utan fragor (11:35:16).
429. **"It's the back", "what's the back", "the car's rear ..."** forstas som bak (11:35:34, 11:38:52).
430. **Fragan galler aven om du tryckte pa radion medan den lastes** ("the throttle", 11:56:35).
431. **Ingen "front or rear?" igen** inom 60 s efter att du sagt fram eller bak (11:39:12).
432. **Setupradet i garaget:** ar andringen redan gjord sager han det i stallet for siffrorna (11:47:51).

Replikbanken: nya mallar svar_protest, svar_tt_ensam och setup_redan_gjord. Inga aldre tester har andrats.


# Version as: loggarna 2026-12-03 (race 18:42, time trial i Baku 18:59)

Testerna finns i `tests/test_version_as.py`. Varje punkt ar kontrollerad mot tidigare andringar. Andring 382 ("go" = both) och version am (otydlig blandning av in och ut ger en ny fraga) ligger kvar. Punkt 446 bygger vidare pa version ah och ar.

433. **"Does Verstappen get a penalty?"** ar en egen fraga och tolkas inte som balans pa ordet "snapping" (18:48:30). Svaret kommer fran spelets straff for den bilen, annars "with the stewards" om teamet anmalt kontakten, annars "nothing from the stewards". Utan namn galler bilen du senast hade kontakt med.
434. **Egna straff och varningar kastas inte nar du trycker pa radion,** och de far vanta 40 s i kon (18:45:07: varningen for kontakten med Hamilton hordes aldrig).
435. **Inga "we'll ask the stewards"** inom 60 s efter att du sjalv fatt skulden for en kontakt med samma bil (18:45:45).
436. **Berattelsen efter racet** namner det storsta tappet pa en gang (16 platser pa varv 5) och den hardaste kontakten, inte den forsta (18:50:34).
437. **"Entry and exit"** (aven "entry end exit") ar "both" pa fragan om ingang/utgang (18:48:58-18:49:07).
438. **"All corner"** (hors "our corner"), "whole corner" och "all the way through" ar ocksa "both" (18:46:15).
439. **"What should I change?"** ger senaste setupradet, med siffror i garaget. Finns inget rad fragar han fram eller bak (19:07:01).
440. **Vaggen ar inte track limits:** brott 30 ger "You touched the wall there." och raknas inte som "same corner again" (20:27:23, 20:31:02).
441. **"No grip coming out of corner"** ger "front or rear?" och sedan rad for utgangen, utan "Turn-in or getting on the power?" (20:30:11-20:30:28).
442. **Ingen "How's the car?"** inom 30 s efter en avakning, kontakt eller vaggtraff, aven i time trial (19:08:21, 20:21:18, 20:30:00).
443. **Time trial:** inga forarnamn som gissning ("Did you mean where's Perez?", 20:36:54).
444. **"Three gone in a row"** kommer efter "lap deleted", i samma meddelande (20:30:56 och 20:31:02).
445. **Resursraden** skrivs var 10:e minut i paus, meny och garage, i stallet for varje minut.

Inte ett fel: "didn't say" (19:07:24) fick inget svar eftersom du tryckte pa radion igen innan svaret hann borja.

Replikbanken: nya mallar svar_annan_straff, svar_annan_straff_utan_orsak, svar_annan_varning, svar_annan_varning_utan_orsak, svar_annan_vi, svar_annan_domare, svar_annan_inget, svar_annan_inget_utan_namn, berattelse_tapp, berattelse_tapp_kontakt, varv_struket_vagg och fraga_setup_vad. Fraslistan har fatt fragor om straff och "what should I change".

Ett aldre test har andrats avsiktligt: `test_logg_1101b.test_vaggkorning_raknas` vantade sig "track limits" for vaggen (brott 30). Nu vantar det sig vaggen (punkt 440).

**Verifierat:** 792 tester (29 nya), grona med 24 slumpfron. De nya fraserna ar inte provade mot Vosk.


# Version at: loggarna 2026-12-05 (race 18:57 med manga flashbacks, race i Spielberg 19:32) och listan

Testerna finns i `tests/test_version_at.py`. Varje punkt ar kontrollerad mot tidigare andringar. Punkt 451 bygger vidare pa version aq (bortspolade kontakter), punkt 452 pa fixen fran 2026-11-07 (tryck under paus). Punkt 456 andrar ett val fran version am: ett varv med flashback raknas nu om resten av varvet ar minst 40 %.

446. **Red mist sags pa riktigt:** jamfors med ditt vanliga antal rattkorrigeringar (passets snitt, eller banans minne fran tidigare pass i korta race). Minst 1,5 ganger och 6 fler an vanligt, vid sektorgranserna och vid mallinjen. Hogst 3 per pass, minst 3 varv emellan, aldrig direkt efter en avakning. Fyra nya varianter.
447. **Gas och broms samtidigt med kurvans namn:** "You're on throttle and brake together into Turn 1." En gang per kurva, hogst 3 per pass.
448. **Traningsprogram i time trial:** "give me a focus run" / "what should I work on". Ingenjoren valjer sektorn med mest kvar (dina senaste rena varv mot din basta sektor), ger malet och utvarderar efter 3 rena varv eller i garaget. Han erbjuder det en gang per pass efter 4 rena varv.
449. **Utveckling per bana:** passets basta varv sparas per bana (race och time trial for sig). "Am I getting quicker?" jamfor med tre pass sedan. I time trial sager han sjalv en gang per pass nar ett nytt passbasta ar minst en tiondel snabbare an da.
450. **Kurvnamnen hittades nastan aldrig:** kurvor.json ar i tiondels meter, men gransen raknades i meter (ca 15 m i stallet for 150). Nu Turn 1, 3, 4 och 10 i Spielberg dar loggen visade "337 m" (19:33). Galler aven "same corner again" och kurvjamforelsen.
451. **Berattelsen glommer det som spolats bort:** den rensades efter tiden nu i stallet for tiden flashbacken gick till, sa inget rensades ("cost us 3 places", 19:22:27).
452. **Inget svar om spelet pausas eller gor en flashback medan du haller knappen eller innan svaret** ("does" 19:11:43, "what's the debrief" 19:15:36). Ett tryck som borjar i menyn (debrief efter racet) besvaras som forut.
453. **Upprepningskollen raknar aven meningar** som kommer igen i olika repliker (`[upprepning] mening 3x ...`). Skadeeffekterna har fatt 25 nya varianter ("That front wing is badly damaged." tre ganger).
454. **Punkteringen tar over vingfragan:** en vingfraga som vantar pa svar eller ligger i kon slangs, och ordern sager att vingen byts ocksa (19:15:15/17).
455. **Eko fran hogtalarna:** en bit av nagot ingenjoren sagt de senaste 12 s far inget svar ("keep an eye" 19:19:30, "the front" 19:06:16). Inte for svar pa hans fragor, inte for kanda fraser som hordes sakert.
456. **Red mist efter flashback:** resten av varvet raknas om det ar minst 40 % av varvet, omraknat till ett helt varv. En ny avakning efter flashbacken gor att varvet inte raknas.
457. **En replik om tappet efter en spinn:** "he's ahead now" sags inte medan lagesrapporten vantar (19:35:50 och 19:36:00).
458. **"That knock" bara om kontakten var nyss** (inom 10 s). Annars en neutral skadereplik (19:37:08, 49 s efter kontakten).

Replikbanken: nya mallar korstil_gas_broms_kurva, punktering_vinge_ocksa, traning_* (10) och utveckling_* (5), fler varianter for korstil_red_mist och skada_effekt_*. Fraslistan har fatt "focus run", "what should I work on", "am I getting quicker" med flera.

Minnet per bana (`minne\bana_*.json`) far tva nya falt: `pass` (basta varvet per pass) och `styr` (rattkorrigeringar per varv), for race och time trial var for sig.

Ett aldre test har andrats avsiktligt: `test_version_ad.test_tidigare_inbromsning` vantade sig "early in sector 2". Nu hittas kurvan, "at Lesmo 1" (punkt 450).

**Verifierat:** 841 tester (49 nya), grona med 24 slumpfron. De nya fraserna ar inte provade mot Vosk.


# Version au: loggarna 2026-12-09 (race i 58 varv 17:44, race i 5 varv 18:20, time trial i Baku 18:51) och listan

Testerna finns i `tests/test_version_au.py`. Varje punkt ar kontrollerad mot tidigare andringar. Punkt 459 bygger vidare pa version an/ao, punkt 469 skarper kodordet fran version ap och punkt 463 och 475 bygger vidare pa version ar respektive ak. Ingen punkt vander pa en tidigare fix.

459. **"Hulkenberg has pitted" sex ganger:** en bil som brutit stod i garaget med pit-status hela tiden och fick aran for varje riktig omkorning (17:47-17:50). Nu raknas bara en aktiv bil som just svanger in, och samma bil namns inte igen forran nasta stopp.
460. **Upprepningskollen** visar aven samma replik med andra siffror (`[upprepning] med andra siffror 6x 'Hulkenberg has pitted, you're up to P#.'`).
461. **"yes i want to box"** ar ett ja pa vingfragan (18:22:02, "You're breaking up").
462. **Ingen "Confirm, box this lap?"** nar stoppet redan ar bestamt (18:22:29). Han svarar att ni boxar.
463. **Ingen vingfraga direkt efter en omstart:** skada som fanns nar sessionen borjade ger ingen fraga de forsta 20 s (18:22:51).
464. **Sista varvet:** kommer bilen framfor inom rackhall efter "nice and tidy" blir det "Change of plan ..." (18:31:41/44). Pallrepliken strax efter en attackrad sager inte "empty the battery" igen (18:31:51).
465. **Dacksvaret:** racker dacken till mal sags det i ord, inte "21 laps left" med 5 kvar. Slitaget per varv sags inte nar prognosen sags, sa aldrig "by our numbers" tva ganger (17:51:53).
466. **Fragan om en viss del** ("damage the wing") svarar om den delen. Annars som forut (17:57:01).
467. **Overtake:** strax efter "Overtake mode is enabled" sager han inte "overtake" igen, bara att bilen framfor ar inom rackhall (18:25:06/08).
468. **Radioknappen fran spelet ignoreras i paus och flashback mitt i racet** (fem tryck 18:29-18:31 som du inte gjort). Efter malgangen och med tangenten fungerar den som forut.
469. **"flag that" bara ensamt** (nagra smaord far finnas runt). "I can't drive this" horde som "can flag this" mitt i "I have to pit" (18:21:46). "I have to pit" ar nu box. "I can't drive this car": i race fragar han om stopp, i time trial vad bilen gor.
470. **Trafiken:** varje varvad bil en gang per varv och minst 10 s mellan anropen (forut 45 s for alla bilar, sa Hadjar kom aldrig efter Alonso, 17:55:11). En varvad bil narmare an 2 s far "right in front". Loggen visar vilka bilar som valdes bort (`[trafik] ...`). "You didn't warn me" far en ursakt i stallet for stallorder (17:55:29).
471. **"Doesn't feel good" ar daligt,** inte "good to hear" (19:11:02-19:11:14). Galler aven svaret pa "how's the car".
472. **Hjalplaget i time trial:** tre incidenter (krasch, omstart, struket varv) pa 5 min. Da inga skamt, inget berom och ingen ny "breathe"-replik. Samma kurva tva ganger ger "That's twice at the castle now." och ett tips for kurvan: Baku-urvalet (T2, T3, T7, slottet, kronet efter slottet, T16), annars ett allmant rad. Ett rent varv eller 10 min utan incident avslutar laget. Stallchefens order ar kvar som forut, hjalpraden kommer efter den.
473. **Inga skamt direkt efter ett struket varv eller ett eget straff** ("we're just enjoying the show" samma sekund, 18:55:07).
474. **"Should I add wing for grip"** ar en setupfraga, inte skada (19:03:37). Svaret ar avvagningen och sma steg.
475. **Time trial:** inget depastopp ("can pit this car", 19:10:51) och inga racefragor som gissning ("Did you mean what's he on?", 18:55:41).

Inte ett fel: "that hurt, 17 places" (18:21:34) stammer troligen. Du gick upp fran P8 i starten och hamnade sist av 22 efter kontakten. Markeringen dar var den falska "flag this" (punkt 469).

Replikbanken: nya mallar ers_attack_sista_andrat, sista_varvet_pall_igen, svar_dack_racet_ut, svar_skada_del_ok, overtake_tillganglig_efter_pa, fraga_kan_inte_kora_race, fraga_kan_inte_kora_tt, trafik_nara, svar_ursakt_varning, kamp_samma_stalle, kamp_tips_allman, kamp_marginal, svar_vinge_fraga, svar_vinge_fraga_race och bantips_baku_* (6). Fraslistan har fatt "I have to pit", "I can't drive this car", "you didn't warn me", "more wing" med flera.

Ny fil: `bantips.py` (tipsen per bana och kurva, forst Baku).

Ett aldre test har andrats avsiktligt: `test_radioplan.test_vingskada_utan_skadeanrop_fragar_anda` kor nu 25 s i stallet for 10 s innan vingfragan vantas (punkt 463).

**Verifierat:** 880 tester (39 nya), grona med 24 slumpfron. De nya fraserna ar inte provade mot Vosk.


# Version av: loggarna 2026-12-17 (race i 71 varv 19:08, race i Brasilien 19:39 och 20:28) och listan

Testerna finns i `tests/test_version_av.py`. Varje punkt ar kontrollerad mot tidigare andringar. Ingen punkt vander pa en tidigare fix. Punkt 479 bygger vidare pa version au (punkt 470), punkt 480 pa version ak (avslut), punkt 481 pa version ak (skada fore flashback) och punkt 486 pa version ap (gransen for "good points").

476. **"Box, box" som svar satte inget stopp** (19:55:37). Svaret "Yep, this lap. Box, box." pa "should I box" bestammer nu stoppet. Strategiraden i loggen skrivs bara nar beslutet andras (forut ca 80 rader).
477. **Ingen stallorder "let him through" nar du boxar samma varv** (19:55:45).
478. **Depafonstret slutar fore malet:** spelets "latest lap 22" i ett race pa 18 varv blir varv 17 (19:49:00, 19:55:23).
479. **Varvade bilar en gang per bil:** "traffic coming" en gang, och en gang till nar han ar precis framfor. Kommer han over 20 s bort (forbi eller borta) far han namnas igen. Forut en gang per varv: Hulkenberg fem ganger pa 5 min (19:16-19:21).
480. **Avsluten gar runt inom samma situation** innan nagot kommer igen ("Don't let him back." tre ganger). Regeln fran version ak (inte samma avslut som nyss) gar forst.
481. **Skadan och "you okay?" vantar 3,5 s.** Alla 8 skaderapporter foljdes av en flashback inom 2-4 s. Pausar du hinner de strykas. Skadan raknas som sagd forst nar den horts, sa nasta krasch efter flashbacken sags.
482. **Versionsvarningen for bantips.py var falsk:** filen laddas forst vid behov. Nu laddar versionskollen den sjalv.
483. **Slitaget per varv sags bara nar det ar trovardigt:** matt over minst halva dackets alder, eller i linje med slitaget delat med aldern ("44 laps old, 24 percent ... 2.6 percent per lap", 19:19:09). Galler aven "tyres hit seventy percent in about ...".
484. **"Hold positions" stoppar aven en attackrad som redan ligger i kon** (20:58:58 / 20:59:02), och dacktaktiken sager inte "attack early" mot stallkamraten (21:00:17).
485. **"Tyres will make the end" sags inte fore det planerade stoppet** (20:50:04). Galler aven svaret nar du fragar.
486. **Malgang och berattelse i samma ton:** tva platser ner fran start ger inte "good points" (forut tre). En plats ner ger en lugn mening i berattelsen i stallet for "Not our day" (21:05:58 / 21:06:05).
487. **Andras depastopp ar ingen hojdpunkt:** platser du fick nar bilar framfor gick i depan raknas inte i "the big gains came on lap 10" (21:06:05).

Replikbanken: ny mall berattelse_mal_ner_lite (4 varianter).

Aldre tester har andrats avsiktligt: `test_radioplan` (tre skadetester far langre tid, punkt 481), `test_logg_1030.EgenGulFlagga` (4 -> 8 s, punkt 481), `test_version_ak.DackRutin` och `test_version_au.DackSvar` (stoppet ar gjort, punkt 485).

**Verifierat:** 907 tester (27 nya), grona med 24 slumpfron.


# Version aw: loggarna 2026-12-22 20:22, 2026-12-23 19:10 och 19:32 (hel sprinthelg) och listan

Testerna finns i `tests/test_version_aw.py`. Varje punkt ar kontrollerad mot tidigare andringar. Ingen punkt vander pa en tidigare fix. Punkt 488 och 495 bygger vidare pa version au (punkt 472) respektive ap (punkt 402), punkt 491 pa version av (479), punkt 497 pa version av (484) och punkt 504 pa version at.

488. **En krasch raknas en gang i time trial.** Stod du stilla i over 10 s raknades samma krasch igen ("Turn 2 has caught you twice", stallchefens order). Nu maste du upp i 100 km/h innan nasta kan raknas. Omstart eller struket varv under kraschen hor till den.
489. **Vadret:** bara regn i rutinradion, inte sol och moln. I time trial aldrig av sig sjalv ("clear skies" nio ganger pa 12 min). Fragar du far du svar som forut.
490. **Upprepningskollen raknar aven per amne:** `[upprepning] amne 9x svar_vader_nu (t.ex. ...)`, fran 6 ganger.
491. **Varvade bilar pa rad:** tre eller fler inom 20 s ger "Train of backmarkers ahead" en gang, sedan bara "right in front" per bil tills taget ar borta (16 anrop pa 8 min).
492. **"Best lap"** sags bara nar programmet kanner till hela racet (egna varv eller spelets Session History).
493. **Trenden** raknas inte over den andra bilens depastopp ("growing, 5.8 seconds a lap").
494. **"That lap went a bit sideways"** sags bara de forsta 35 % av nasta varv och inte pa sista varvet. Galler aven strukna varv och stora tapp.
495. **"Short-shifting"** kraver minst fyra tidiga uppvaxlingar och minst en fjardedel av varvets. En enda vid 3983 rpm rackte forut.
496. **Inget berom for omkorning under gul flagga** eller inom 10 s efter att den kom.
497. **"Hold positions" stoppar aven forsvar mot stallkamraten:** sektorraden, batteriet, overtake, dacktaktiken och "defend" i avstandet bakat.
498. **Helt tyst mikrofon:** "Nothing coming through on your side" i stallet for "say again". Loggen visar nivan nar inget ord hordes, och efter tre missar i rad fragar den om det ar ratt mikrofon.
499. **`MIKROFON` kan vara ett namn,** t.ex. `"Realtek"`. "Stereo Mix" valjs inte om det finns en riktig mikrofon med namnet. Hittas den inte: varning, lista och Windows standard.
500. **Latt skada (under 30 %) pa sista varvet sags inte.** Stor skada och punktering som forut.
501. **Rekordvarvet raknas som ett berom,** sa omkorningen strax efter far inget till.
502. **Slutet pa traning och kval:** egna repliker, ingen vinst och ingen stallchef. Pole sags bara i passet som avgor griden, och "as it stands" sa lange nagon annan kor. Flaggan i kval ar inte malgang.
503. **Omkorningar kommenteras bara i race.**
504. **Red mist och korstil raknar inte in- och utvarv.** Har utvarvet och snabbvarvet samma nummer borjar matningen om.
505. **Ingen fraga om slicks i latt regn med hogst tva varv kvar.** Kraftigt regn fragar han om anda.
506. **Gul flagga har 11 varianter** (forut 5), gron 5.

Replikbanken: nya mallar trafik_tag, svar_mick_tyst, traning_slut, kval_del_slut, kval_preliminart, kval_pole, kval_bra och kval_bak.

**Verifierat:** 959 tester (52 nya), grona med 24 slumpfron. Inte provat mot riktig mikrofon eller i spelet.
