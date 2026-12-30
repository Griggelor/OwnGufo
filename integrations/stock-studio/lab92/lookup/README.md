# G83 · Nano-Kontextsuche

[Produktionsänderung](../../native83/lookup.py) nach G82R3 auf Gufo `4da5cd873eee8af0baa9ff267770fa9ea1119518`. [Upstream #2704](https://github.com/gufo-org/gufo/pull/2704) motiviert die Reichweite für Kopieraufgaben. Im gepinnten Baum teilen sich Baumvorprüfung, Rückfall bei deaktivierter G81-Beschleunigung und MTP-Vorschlag bereits eine Suche in `nemochonk_speculative.cpp`. Die dortige Grenze steigt von 16.384 auf 262.144 Positionen inklusive ausstehender ID. Die Änderung reserviert keinen Index und vergrößert weder das konfigurierte Modellfenster noch die Verifikationsbreite. Eine separate CRLF-Normalisierung entfällt, da die Suche exakte Token-IDs verwendet.

Die SSE2-Schleife untersucht 32 mögliche Endpositionen pro Block mit zwei 16-Bit-Masken. Nach dem letzten Token prüft sie bei Bedarf das erste und eine möglichst abweichende innere ID. Ein Treffer verlangt den exakten Vergleich aller acht IDs. Der Baum darf beim jüngsten Achtertreffer abbrechen. Die volle Auswahl sucht bis 32 und ersetzt einen Treffer nur bei größerer Länge. Die skalare Schleife deckt den Rest und Plattformen ohne SSE2 ab. Kurze und lange Vorschläge, Rücknahme, Feedback, Kopien mit Überlappung und Verifikation bleiben erhalten. Längere oder bislang unsichtbare Treffer können die konkreten Vorschläge verändern.

**Laufzeitnachweis.** Bei aktivem StrictVRAM meldet der Prozess einmalig `event=nano_lookup83 window=262144 beyond16k=1`, wenn der ausgewählte, nichtleere Vorschlag auf einem Treffer beruht, dessen Anfang vor dem bisherigen Fenster liegt. Ein Treffer kann dabei die Grenze überqueren. Der Marker belegt weder Akzeptanz noch Beschleunigung. Er enthält keine Token oder Nutzerdaten. Für den Geräteversuch einen eindeutigen älteren Textblock mit mehr als 16.384 Token Abstand erneut anfordern. Pro frischem Prozess R3 und G83 mit identischem Prompt, Modell, Modus und Cache-Zustand vergleichen. Neben dem Marker Vorschläge und Akzeptanz unter `OWNGUFO_TRACE73=1`, Ausgabequalität und Gesamtdauer prüfen. Einen Kontrollfall ohne Kopien ergänzen. Windows, gfx1151 und Modellbetrieb bleiben für diesen CPU-Test offen.

## Reproduktion

Ab `integrations/stock-studio` mit einem bereits durch `native82/revision3.py` vorbereiteten Quellbaum in `R3`. Der Test kopiert nur die benötigte Datei in ein temporäres Verzeichnis und führt dort das echte Overlay aus.

```bash
python3 -B lab92/lookup/run.py "$R3"
ASAN_OPTIONS=detect_leaks=0 taskset -c 4 python3 -B lab92/lookup/run.py "$R3" --sanitize
taskset -c 5 python3 -B lab92/lookup/run.py "$R3" --bench
```

[Prüfer](run.py) und [C++-Gegenprobe](probe.cpp) kompilieren die produktiven Funktionen einschließlich der beiden Entscheidungsblöcke. Session, Konfiguration und Feedback sind Attrappen. Eine unabhängige chronologische Suche vergleicht Länge, Endposition, jüngsten Mindesttreffer, gesamte Ausgabe, Erweiterung und Marker. Geprüft sind unter anderem die Grenzen um 16.384 und 262.144, ungleich ausgerichtete Daten, knapper Restplatz, leere Historie, Tiefen bis `SIZE_MAX`, Gleichstand, Überlappung und veränderte Daten im gleichen Speicher. Die Installation akzeptiert CRLF-Quellen und verwirft veränderte Anker und doppelte Anwendung vor dem Schreiben.

- Linux x86-64, GCC 14.2.0, C++20. Je 25.569 Fälle pro Pfad (SSE2 und skalar), 327 mit Vorschlagsbeginn vor der alten Fenstergrenze, bestanden unter `-O3` und ASan/UBSan (30,2 s einschließlich Kompilierung). LeakSanitizer scheiterte in einer Vorprobe unter Prozessüberwachung, deshalb ohne Leckprüfung wiederholt.
- Drei absichtliche Änderungen in temporären Kopien führten erwartungsgemäß zu Fehlern. Gleichstand mit `>=`, Verschiebung der SIMD-Endposition um eins und Rückbau auf 16.384 verletzten die Assertions in `paths()`.
- Zusätzliche einmalige SSE2-Gegenprobe mit dem alten [G73-Korpus](../../checks/lookup73_test.py), dessen Randbeispiel auf 262.144 und dessen Vergleichsfunktion auf R3 mit erweitertem Fenster angepasst wurden. 45.483 Vergleiche, 23.995 Treffer, bestanden. Der extrahierte Suchcode stimmte mit dem integrierten lokalen Kandidaten überein.

## CPU-Kosten

[Messprogramm](bench.inc) und [Messwerte beider Läufe](host.csv). Linux-VM, gemeldete CPU AMD EPYC 9V74, logische CPU 5. Je acht rotierende synthetische Historien mit Seed 92, acht Wiederholungen pro Zeitfenster, indirekte Aufrufe mit Prüfsumme, eine Aufwärmrunde und neun Messungen je Variante in wechselnder Reihenfolge. Vollständige Läufe einschließlich Kompilierung und skalarer Gegenprobe dauerten 18,8 und 15,3 Sekunden. In der ersten Runde lief parallel auf CPU 4 die Sanitizer-Prüfung. Angegeben sind die beiden Mediane in µs pro Aufruf. Die mittlere Spalte isoliert die größere Reichweite mit unveränderter R3-Suche.

| Positionen und Fall | R3 | R3 mit 262.144 | G83 |
|---|---:|---:|---:|
| 8.192, kein Treffer, voll | 1,06 / 0,57 | 0,66 / 0,46 | 0,73 / 0,47 |
| 131.072, kein Treffer, Vorprüfung | 1,50 / 1,31 | 14,02 / 13,62 | 10,45 / 9,78 |
| 131.072, kein Treffer, voll | 2,16 / 1,19 | 11,18 / 7,91 | 13,76 / 7,91 |
| 131.072, 32er am Anfang, voll | 2,27 / 1,16 (verfehlt) | 13,63 / 9,80 | 12,26 / 11,36 |
| 131.072, acht mögliche IDs, voll | 8,62 / 5,06 | 162,32 / 78,18 | 52,58 / 42,86 |
| 131.072, fast gleichförmig, voll | 82,10 / 61,94 | 676,36 / 510,81 | 34,40 / 27,36 |
| 262.144, kein Treffer, voll | 2,10 / 1,23 | 25,58 / 16,33 | 23,99 / 22,69 |

Die Erweiterung kostet bei langen Historien ohne Treffer zusätzliche Zeit. Bei einheitlichen Reihen mit einer abweichenden inneren ID vermeidet der Filter viele Vergleiche. Eine erste 16er-Variante brauchte bei 262.144 ohne Treffer 31,25 µs für die Vorprüfung und 41,25 µs für die Vollsuche. Die 32er-Variante blieb in beiden Wiederholungen darunter. Die VM streut stark, etwa 19,88 bis 114,63 µs bei der vollen G83-Suche mit 262.144 und entferntem 32er-Treffer im ersten Lauf. Der Nutzen der größeren Reichweite hängt von tatsächlich akzeptierten Kopien ab. Die Hostmessung liefert keine Durchsatzaussage für die Radeon.
