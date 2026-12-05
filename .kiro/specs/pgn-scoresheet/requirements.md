# Kravdokument: Partiblankett till PGN

## Introduktion

Verktyget låter en användare ladda upp en bild av en handskriven partiblankett (schackprotokoll), låta en AI-modell tolka dragen och sedan granska och rätta tolkningen mot schackreglerna. Resultatet kan spelas igenom i ett brädgränssnitt, analyseras och exporteras som PGN för import i till exempel chess.com och Lichess.

Första versionen är ett lokalt program i Python. Schacklogik och tolkning ligger i ett bibliotek utan GUI-beroenden, så att samma kärna senare kan användas i en webbtjänst för schackklubbar.

## Ordlista

- **Blankett:** Bild av ett handskrivet protokoll.
- **Drag:** Ett halvdrag (ett vitt eller ett svart drag).
- **SAN:** Standard Algebraic Notation, till exempel `Nf3`, `exd5`, `O-O`.
- **Tolkningsförslag:** Dragsekvens som AI-modellen läst ur bilden, innan validering.
- **Osäkert drag:** Drag som är ogiltigt enligt reglerna, eller som modellen markerat som svårläst.

## Krav

### Krav 1: Inläsning av blankett

**Användarberättelse:** Som användare vill jag ladda upp en bild på min partiblankett så att dragen läses in automatiskt.

Acceptanskriterier:
1. NÄR användaren väljer en bildfil (JPG, PNG, HEIC eller PDF) SKA systemet visa bilden i programmet.
2. NÄR bilden laddas SKA användaren kunna rotera den och beskära den till blankettens yta.
3. OM filen inte är en läsbar bild SKA systemet visa ett begripligt felmeddelande på svenska och lämna tidigare arbete orört.
4. Systemet SKA stödja blanketter med flera kolumner och flera sidor. Ett parti består av en eller flera bilder (till exempel fram- och baksida, drag 1–40 och 41–80).
5. NÄR ett parti har flera bilder SKA användaren kunna ange eller ändra ordningen, och systemet SKA föreslå ordning utifrån dragnumren som är tryckta på blanketten.
6. Systemet SKA kontrollera att dragnumren går i följd mellan bilderna och varna om ett nummer saknas eller förekommer två gånger.
7. Varje bild SKA kunna ha olika rotation, perspektiv och belysning. Systemet SKA rätta perspektivet (fotografier tagna snett) innan tolkning, automatiskt när blankettens hörn kan hittas och annars med hörnen utpekade av användaren.
8. Systemet SKA hantera att en bild saknar eller bara delvis har ifyllda drag (till exempel en baksida där bara de första raderna är använda).

### Krav 2: AI-tolkning av handstil

**Användarberättelse:** Som användare vill jag att en AI-modell läser handskriften så att jag slipper skriva in alla drag.

Acceptanskriterier:
1. NÄR användaren startar tolkning SKA systemet skicka bilden till OpenAI:s bildförstående modell och ta emot dragen som strukturerad data (dragnummer, färg, texten som lästes, säkerhet 0–1).
2. Systemet SKA läsa API-nyckeln från miljövariabel eller lokal konfiguration och aldrig skriva den i loggar eller exportfiler.
3. Systemet SKA även försöka läsa metadata från blanketten (spelare, datum, event, rond, bord, resultat) när den finns.
4. OM API-anropet misslyckas (nätverk, kvot, ogiltig nyckel) SKA systemet visa orsaken och låta användaren försöka igen eller mata in drag manuellt.
5. Systemet SKA visa hur många bilder som skickats, och att bilden lämnar datorn, innan första anropet godkänts av användaren.
6. Systemet SKA tolka blanketten cell för cell (dragnummer, färg) och spara varje cells position på bilden, så att varje drag kan visas som ett utklipp bredvid sin tolkning.
7. Systemet SKA skilja själva draget från annat som skrivits i cellen eller marginalen: anmärkningar (`!`, `?`, `!?`, `?!`, `??`, `!!`), kommentarer, tidsangivelser, alternativa drag inom parentes och ord som `remi`, `uppgivet`, `ger upp`. Anmärkningar sparas som PGN-annotering (NAG), övrig text som kommentar.
8. Systemet SKA läsa fritext i anmärkningsfältet (`Anm.`) och marginaler som kommentar knuten till partiet eller till ett angivet drag. Analyslinjer där (till exempel "14 Sxc8?! exd Sa5!") SKA sparas som text och får inte tolkas som partiets drag.
9. Systemet SKA tolka slutord: `Remi` eller `½-½` ger resultat 1/2-1/2, och `uppgivet` i en spelares kolumn ger förlust för den spelaren. Resultatet SKA kontrolleras mot eventuellt resultat på blanketten och mot ställningen, och avvikelser markeras.

### Krav 3: Svenska och engelska notation

**Användarberättelse:** Som användare vill jag kunna läsa in protokoll skrivna på både svenska och engelska.

Acceptanskriterier:
1. Systemet SKA tolka svenska pjäsbokstäver (K kung, D dam, T torn, L löpare, S springare) och engelska (K, Q, R, B, N).
2. Systemet SKA hantera varianter som `0-0`, `O-O`, `0-0-0`, `x`, `:`, `+`, `#`, `e.p.`, `=D`, `=Q` samt bondeomvandling med både svenska och engelska bokstäver.
3. Systemet SKA tolka bokstaven `B` i kontexten: på svenska blankett är `b` en kolumn och `B` kan vara engelsk löpare. Tvetydiga fall SKA lösas med ställningen (se krav 4) och annars markeras som osäkra.
4. Användaren SKA kunna ange blankettens språk (Svenska, Engelska, Automatiskt). Standard är Automatiskt.
5. Exporterad PGN SKA alltid använda engelska pjäsbokstäver.

### Krav 4: Regelbaserad validering och tolkning

**Användarberättelse:** Som användare vill jag att programmet använder schackreglerna för att rätta felläsningar, så att partiet blir korrekt.

Acceptanskriterier:
1. Systemet SKA spela upp dragen från startställningen och kontrollera varje drag mot gällande regler (tillåtna drag, schack, rockad, en passant, bondeomvandling, matt, patt).
2. NÄR ett drag är tvetydigt eller ogiltigt som läst SKA systemet generera kandidater bland de lagliga dragen, rangordnade efter likhet med den lästa texten (till exempel `5` ↔ `S`, `c` ↔ `e`, `1` ↔ `l`, `0` ↔ `O`) och efter modellens säkerhet.
3. Systemet SKA stanna vid det första osäkra draget, markera det och visa kandidaterna, eftersom senare drag beror på ställningen.
4. NÄR användaren väljer en kandidat eller skriver ett drag SKA valideringen fortsätta från det draget.
5. Systemet SKA inte tyst ändra ett läst drag. Alla automatiska korrigeringar SKA vara synliga och kunna ångras.
6. Systemet SKA kunna hantera ofullständiga partier (protokollet slutar före matt eller uppgivet parti) och avslutade partier med resultat.

### Krav 4b: Lära sig skribentens handstil

**Användarberättelse:** Som användare vill jag att programmet lär sig hur just den här personen skriver, så att en krumelur som jag en gång tolkat som `a` alltid tolkas som `a` i resten av protokollet.

Bakgrund: På exempelblanketterna skrivs `g` som `q`, `1` som `l` eller `I`, `4` som `y`, `f` som `t`, och `a`, `e`, `o` och `c` liknar varandra. Samma skribent skriver likadant genom hela blanketten, så en rättning ger information om alla andra drag.

Acceptanskriterier:
1. NÄR användaren rättar ett drag SKA systemet kunna registrera rättningen som en tecken-för-tecken-regel för den skribenten (till exempel "detta tecken är `a`"), förutom att rätta själva draget.
2. NÄR en sådan regel registrerats SKA systemet föreslå att den tillämpas på alla andra drag i samma blankett där samma felläsning förekommer, och visa vilka drag som påverkas innan användaren godkänner.
3. NÄR regler godkänts SKA systemet köra om valideringen från det första påverkade draget och uppdatera kandidatlistan.
4. Systemet SKA ha en skribentprofil per person (namn eller etikett), som innehåller:
   a. regler för enskilda tecken (tecken som liknar varandra och hur de brukar vara avsedda),
   b. skribentens språk och pjäsbokstäver (svenska eller engelska),
   c. övriga vanor, till exempel `0-0` eller `O-O`, `x` eller `:`, `-` mellan rutor (`Ta-d1`), om `+` skrivs och hur promotering anges (`d1-D`).
5. NÄR en blankett laddas SKA användaren kunna välja en befintlig skribentprofil, och systemet SKA föreslå profil utifrån tidigare blanketter om det går.
6. Systemet SKA använda profilen vid tolkning: reglerna skickas till AI-modellen som instruktion, med utklipp av användarens tidigare rättade tecken som exempel när det behövs, och används vid rangordning av kandidater.
7. Profilen SKA uppdateras av varje bekräftad rättning och kunna visas, redigeras och exporteras av användaren.
8. Profiler SKA lagras lokalt och inte skickas till någon annan än AI-leverantören som en del av tolkningsanropet, med användarens godkännande.
9. Systemet SKA aldrig tillämpa en regel tyst. Alla drag som ändrats av en profilregel SKA märkas så att användaren kan se och ångra dem.

### Krav 5: Granskning mot originalbilden

**Användarberättelse:** Som användare vill jag se bilden och ställningen samtidigt så att jag kan tolka slarvigt skrivna drag.

Acceptanskriterier:
1. Systemet SKA visa blankettbilden, schackbrädet och dragslistan i samma fönster.
2. Systemet SKA låta användaren zooma och panorera bilden.
3. NÄR ett drag är valt SKA systemet markera dragets cell på rätt bild (fram- eller baksida) och visa utklippet förstorat bredvid den tolkade texten. Om positionen saknas visas hela bilden.
4. Användaren SKA kunna redigera, infoga och ta bort drag i listan. Efter varje ändring SKA partiet valideras om från ändringspunkten.
5. Användaren SKA kunna ångra och göra om ändringar.

### Krav 6: Genomspelning

**Användarberättelse:** Som användare vill jag spela igenom partiet drag för drag.

Acceptanskriterier:
1. Systemet SKA ha knappar och tangentbordsgenvägar för första, föregående, nästa och sista drag.
2. Systemet SKA kunna spela upp partiet automatiskt med inställbar hastighet.
3. Systemet SKA markera senaste draget på brädet och visa fångade pjäser och materialbalans.
4. Användaren SKA kunna vända brädet.
5. Dragslistan SKA visas i valfri notation (svenska eller engelska pjäsbokstäver) oberoende av hur blanketten var skriven.

### Krav 7: Analysläge

**Användarberättelse:** Som användare vill jag kunna prova egna drag och få datorhjälp från en vald ställning.

Acceptanskriterier:
1. NÄR användaren går in i analysläge SKA han eller hon kunna flytta pjäser på brädet från den aktuella ställningen och skapa varianter utan att ändra det inlästa partiet.
2. Systemet SKA kunna ansluta till en lokalt installerad UCI-motor (Stockfish) och visa bästa drag, utvärdering och huvudvariant för ställningen.
3. OM ingen motor finns konfigurerad SKA analysläget fungera utan motorstöd och visa hur motorn installeras.
4. Användaren SKA kunna spara en variant som kommentar eller sidovariant i PGN-exporten.
5. Användaren SKA kunna gå ur analysläget och återvända till partiets huvudlinje.

### Krav 8: Metadata

**Användarberättelse:** Som användare vill jag fylla i och rätta partiets uppgifter så att PGN-filen blir komplett.

Acceptanskriterier:
1. Systemet SKA ha fält för PGN:s sju standardtaggar (Event, Site, Date, Round, White, Black, Result) samt WhiteElo, BlackElo, ECO, TimeControl och Annotator.
2. Fält som lästs från blanketten SKA förifyllas och kunna redigeras.
3. Datum SKA valideras (`ÅÅÅÅ.MM.DD`, med `??` för okända delar).
4. Resultat SKA vara ett av `1-0`, `0-1`, `1/2-1/2`, `*`. Systemet SKA föreslå resultat från ställningen vid matt eller patt.
5. Användaren SKA kunna spara metadata som mall (till exempel klubbens evenemang och plats) för snabb inmatning av flera partier.

### Krav 9: PGN-export och import

**Användarberättelse:** Som användare vill jag exportera partiet som PGN för att spela det på chess.com eller Lichess.

Acceptanskriterier:
1. NÄR användaren exporterar SKA systemet skriva en giltig PGN-fil enligt PGN-standarden (UTF-8, taggpar, SAN-drag, resultat).
2. Systemet SKA inte exportera ett parti med ogiltiga drag utan att varna användaren. Användaren SKA kunna välja att exportera fram till sista giltiga draget.
3. Systemet SKA kunna kopiera PGN-texten till Urklipp.
4. Systemet SKA kunna öppna en befintlig PGN-fil för granskning och analys.
5. Exporterad PGN SKA gå att importera utan fel i en referensläsare (testas med `python-chess` och manuellt mot chess.com och Lichess).

### Krav 10: Arbetsflöde för flera partier

**Användarberättelse:** Som klubbfunktionär vill jag kunna mata in många blanketter efter en turnering.

Acceptanskriterier:
1. Systemet SKA spara ett projekt per parti (bild, tolkningsförslag, rättningar, metadata) så att arbetet kan återupptas.
2. Systemet SKA kunna exportera flera partier till en enda PGN-fil.
3. Systemet SKA visa status per parti: inläst, har osäkra drag, granskat, exporterat.

### Krav 11: Förberedelse för webbtjänst

**Användarberättelse:** Som utvecklare vill jag att kärnan är återanvändbar så att en webbtjänst för klubbar kan byggas utan omskrivning.

Acceptanskriterier:
1. Notation, validering, kandidatgenerering, PGN-hantering och AI-anrop SKA ligga i ett bibliotek utan beroende av GUI-ramverk.
2. Biblioteket SKA kunna köras från kommandorad (bild in, PGN och lista över osäkra drag ut).
3. AI-leverantören SKA ligga bakom ett gränssnitt så att modellen kan bytas utan att resten ändras.

## Icke-funktionella krav

- **Språk:** Svenskt gränssnitt. Koden och dokumentationen kan vara på engelska.
- **Plattform:** Windows först, Python 3.11 eller senare.
- **Integritet:** Bilder skickas bara till OpenAI efter användarens godkännande. Inga bilder eller partier sparas utanför användarens dator i första versionen.
- **Kvalitetsmått:** Tolkningen mäts mot en liten uppsättning egna blanketter med facit. Mål: minst 90 % av dragen rätt efter regelbaserad rättning, och varje kvarvarande fel SKA vara markerat för granskning.
- **Svarstid:** Tolkning av en sida ska normalt ta under 30 sekunder, och brädet ska reagera på drag på under 100 ms.

## Utanför omfånget i första versionen

- Webbtjänst, användarkonton och betalning.
- Tolkning av tryckta partier ur böcker och tidningar (kan fungera, men optimeras inte).
- Inbyggd egen schackmotor.
- Direktuppladdning till chess.com eller Lichess.

## Öppna frågor

1. Vilken GUI-teknik ska första versionen använda? Förslag: PySide6, eller en lokal webbapp (till exempel FastAPI + webbläsare) som sparar omskrivningen till webbtjänst. Avgörs i designfasen.
2. Vilken OpenAI-modell ger bäst handstilstolkning till rimlig kostnad? Avgörs med ett litet test på riktiga blanketter.
3. Exempelblanketter: Tre bilder finns i `examples/` (två partier, ett med fram- och baksida). Fler skribenter behövs för att mäta kvalitet på riktigt. Minst 5–10.
4. Facit: För att mäta träffsäkerhet behövs rätt dragföljd för exemplen. Vill du skriva in den (eller rätta programmets första försök) när vi har en första tolkning?

## Iakttagelser från exempelblanketterna

- Blanketten är tryckt ("Ölands Schacksällskap") med 2 × 2 kolumner (vit/svart), 40 drag per sida. Parti 1 har drag 1–40 på framsidan och 41–57 på baksidan. Parti 2 ryms på en sida (37 drag).
- Fotona är tagna snett med synlig bakgrund och ringpärm, vilket gör perspektivrättning och beskärning nödvändig.
- Tryckta fält: datum, turnering, klass, grupp, rond, match, bord, spelöppning, spelare med rating. De finns både som tryckt etikett och handskrivet värde.
- Handskrivna drag blandar bokstäver och siffror som liknar varandra (se krav 4b), och rättningar eller överstrykningar förekommer.
- Texten `uppgivet` och `Remi` står i dragkolumnen. Anmärkningsfältet innehåller analys med flera drag.
- Datumets årtal är överskrivet, så det kan inte alltid avgöras.
