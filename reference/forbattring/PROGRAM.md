# Förbättringsloopen

Ägaren 2026-12-22: verktyget ska bli mindre buggigt, effektivare och säkrare,
siffrorna ska vara rätt, och vi får inte ljuga för oss själva. Det här är
**inte** ett sätt att få bättre aktieval: köp- och säljreglerna rörs inte (E164).

## Var

- Egen kopia: `~/stocks-forbattring`, grenen `forbattring`. Nattjobben läser
  `~/stocks` och påverkas inte förrän ägaren sagt ja till att grenen tas in.
- Kopian har egna exemplar av `data/cache` och `data/vss.sqlite` och länkar
  till `sources/`. Kör aldrig ett jobb som skriver eller skickar därifrån.

## En runda

1. **Mät:** `tools/scoreboard.py --save före.json` och
   `tools/rule_impact.py --save före-värden.json`.
2. **Välj EN sak**, i ordningen: fel siffror, tysta fel, säkerhet, fart,
   struktur.
3. **Skriv provet först.** Det ska falla på den gamla koden.
4. **Rätta**, så lite som möjligt.
5. **Kör allt:** `tools/run_tests.py`, `tools/scoreboard.py --against
   före.json`, `tools/rule_impact.py --diff före-värden.json`. Ett eget värde
   som flyttar sig ska ha en förklaring i loggen.
6. **Motbevis:** en separat granskare som inte gjort ändringen får koden och
   försöker visa att den är fel. Hen får inte slutsatsen i förväg.
7. **Behåll eller backa**, en commit per runda, och en rad i `LOGG.md`
   -- också när rundan misslyckades.

Stopp efter tio rundor eller tre i rad utan vinst. Sist, en gång:
`tools/scoreboard.py --final`, som öppnar de undanlagda värderingarna.

## Så ljuger vi inte för oss själva

- `tools/scoreboard.py` och `facit.json` ändras inte av loopen. Tavlan
  skriver ut bådas kontrollsumma och säger till om de ändrats.
- Ett prov skrivs aldrig om för att bli grönt. Måste ett prov ändras för att
  det krävde det gamla felet, står det i loggen vilket och varför.
- Åtta av de 24 handvärderingarna är undanlagda. De öppnas bara på slutet.
- Det som inte gick att hämta visas som "saknas", aldrig som noll eller
  "inget nytt".
- Köp- och säljregler, gränser och säljnivåer ändras aldrig här.
- Backtester används inte som mått: då skulle loopen anpassa koden till
  gamla kurser.

## Vad tavlan inte mäter

Den mäter spärren (`section5_gate`), inte hela vägen till ett färdigt värde:
ett fel den släpper kan stoppas senare, när aktien räknas. Handvärderingarna
är våra egna och kan vara fel. Tavlan säger om maskinen räknar som vi gör för
hand, inte om aktien är värd det.
