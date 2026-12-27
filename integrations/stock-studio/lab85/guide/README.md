# Geführte Auswahl bei später oder fehlender Erlaubnis

Für die [Nano-Bildserie](../../agent73.py) mit Werkzeugkatalog, [angeforderter Temperatur null](../../smoke71.py) und Nullbudget bleibt die Grammatik aktiv. Im CPU-Versuch sinkt bei 1.024 gemischten Kandidaten die Zeit einer vollständig abgelehnten Nahbereichsliste von 54,82 auf 23,51 µs. Wie oft diese Arbeit bei 130k anfällt, ist offen. Der Versuch ändert weder Engine noch Paket oder MTP-Verkettung.

## Verfahren und Grenzen

[guide85.py](guide85.py) behält die zwei Maximalsuchen aus [Labor 84](../../lab84/guide/README.md) und ersetzt nur die Restsortierung. [Tail85](near85.inc) erzeugt ab der dritten Anfrage einen 64-Bit-Schlüssel je verbleibendem **Index**. Bei endlichen IEEE-754-binary32-Werten bleiben negative Bitmuster erhalten, bei positiven werden die unteren 31 Bits invertiert. Beide Nullen werden zuerst zu +0. Das ergibt absteigende Werte. Die unteren 32 Bits des Schlüssels sortieren bei Gleichstand die vorzeichenbehaftete ID aufsteigend. Identische Schlüssel erzeugen dieselben wiederholten Abfragen.

Schon sortierte Schlüssel bleiben in Ruhe. Bei mehr als 192 ursprünglichen Einträgen teilt der Versuch die unsortierten Schlüssel anhand der höchsten unterschiedlichen Bitposition und bis zu sechs Folge-Bits in 128 geordnete Bereiche. Jeder Bereich wird erst vor seiner Prüfung sortiert. Ein früher Treffer erspart alle späteren Sortierungen. Die Grenze ist eine Versuchseinstellung. Zwei feste Arrays und Zähler benötigen zusammen bis zu 16,5 KiB lokalen Speicher zuzüglich Aufrufrahmen. Windows-Stackkosten sind offen.

Gekoppelte Auswahl, Überlauf, leere Liste und nicht endliche Einzelwerte nutzen weiter G81. Das Maximum wird geprüft. Es gelten die [Eingabeannahmen aus Labor 84](../../lab84/guide/README.md) einschließlich gültiger Zeilen und verfügbarer Ressourcen. Kein Gleichheitsanspruch für Speicherfehler oder geänderte Gleitkommamodi.

## Messung

[Protokoll](linux.txt) unter Linux, AMD EPYC 9V74, CPU 6, g++ 14.2, C++20, -O3, -ffp-contract=off. Mediane in µs je Auswahl mit Testgrammatik.

| Kandidaten und Ergebnis | G81 | Labor 84 | Labor 85 |
| --- | ---: | ---: | ---: |
| 32 gesperrt | 0,325 | 0,352 | 0,342 |
| 512 gesperrt | 24,99 | 26,55 | 10,26 |
| 1.024 gesperrt | 54,82 | 56,34 | 23,51 |
| 1.024 gesperrt, gemischte Vorzeichen | 55,19 | 56,35 | 38,88 |
| 1.024, Treffer Rang 1 | 52,34 | 1,18 | 1,18 |
| 1.024, Treffer Rang 2 | 50,62 | 2,08 | 2,35 |
| 1.024, Treffer Rang 512 | 55,39 | 53,83 | 16,30 |

[Messprogramm](bench85.inc) mit 32 deterministischen Zeilen, Aufwärmen und sechs rotierenden ABC-CBA-Runden. Die drei Tripel zeigen je Variante Minimum, Median und Maximum von zwölf Messungen mit je `calls` Aufrufen in ns. `shape` 0–3 steht für gemischt, vorsortiert, gleiche Werte und gemischte Vorzeichen. `mode` 1–4 steht für ersten, zweiten, keinen und mittleren Treffer. Bei 32 Einträgen mit vollständiger Ablehnung liegt der Median über G81, bei Rang zwei mit 1.024 Einträgen über Labor 84. Die Verteilungen überlappen teils. Keine generelle Beschleunigung ableiten.

## Reproduktion

Aus diesem Ordner mit vollständigem OwnGufo-Checkout und sauberem Gufo-Quellbaum bei `4da5cd873eee8af0baa9ff267770fa9ea1119518` mit LF-Zeilenenden ausführen. CPU-Nummer bei Bedarf anpassen.

```sh
taskset -c 6 python3 -I -B guide85.py "$CLEAN" --bench
ASAN_OPTIONS=detect_leaks=0 python3 -I -B guide85.py "$CLEAN" --sanitize
(ulimit -c 0 && python3 -I -B faults.py "$CLEAN")
```

Der [Sortiertest](tests85.inc) erkannte im ersten Entwurf eine Umkehr der Vorzeichengruppen. Nach Korrektur bestanden 4.608 Vergleiche einschließlich Subnormalwerten und wiederholten IDs. [GuidedSelect](select85.inc) prüft 588 Abläufe mit dem extrahierten G81-Code einschließlich `GuidedPickRow`, `NeedsConstraintMask`, Aufrufreihenfolge, zweitem Fenster, 178 Host-Rückfällen, 350 ausgelösten Abfragefehlern und Maskenverwerfung nach Annahme. Hinzu kommen 19.440 Einzelvergleiche, 36.000 Baumfälle und 56 Stoppfälle aus Labor 84. Die Baumfälle prüfen die Einbindung in `GuidedPredict` mit kurzen und überlaufenden Listen. Die großen Listen durchlaufen separat `PickNear` und `GuidedSelect`.

Die Zähler stimmen in optimierten Wiederholungen und unter ASan/UBSan überein. LeakSanitizer brach in der Testumgebung unter ptrace ab. Der erfolgreiche Lauf schließt die Lecksuche aus. [Drei Gegenproben](faults.py) erkennen falsche Vorzeichen, übersprungene Bereichssortierung und den ausgelassenen zweiten Auswahlversuch.

Grammatik, Vokabular, Maskeninhalt, Modell und Gerät sind Testdoubles. Vor einer Übernahme Breite, erlaubten Rang, vollständige Ablehnungen und Zeitanteil auf Windows aggregiert messen. GPU-Übertragung, KV-Rücknahme, Werkzeugwirkung und die Zielrate bleiben offen.
