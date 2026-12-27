# Nano-Wörterbuch im CPU-Labor 83

**Entscheidung vom 27.12.2026.** Den Versuch getrennt vom Server halten. Bei 131.072 Positionen sank die Zeit für eine ergebnislose Vorprüfung um 0,574 µs. Das ist bei einem solchen Aufruf je Ausgabetoken rund 0,006–0,0075 % des Zielbudgets von 10.000–7.692 µs für 100–130 Token/s. Die größte Einsparung in der vollen Suche betrug hier 49,35 µs bei künstlich gehäuften Kollisionen. Selbst bei einer solchen Suche je Token wären das rund 0,49–0,64 %. Die Aufrufzahl und die Verteilung der Treffer im echten Decode sind offen. Keine Hochrechnung auf Gerätedurchsatz. Erst bei messbarem Anteil auf Strix Halo wären ein Windows-Vergleich und eine CPU-Auswahl mit Rückweg auf G81 sinnvoll.

## Funktionsweise

[Prüfprogramm](lookup83.py) und [AVX2-Schleife](lookup83.inc) verwenden die echte [G81-Transformation](../native81/apply.py) auf [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518). Das Programm ersetzt im Arbeitsspeicher nur den SIMD-Filter von G81. Die ursprüngliche Funktion bleibt daneben als Referenz erhalten. Kein Index und kein Zustand über Aufrufe hinweg. Das Paket enthält diesen Versuch nicht.

Vier Gruppen zu acht Endpositionen vergleichen zuerst das noch ausstehende Token. Bei leerer Vereinigungsmaske entfallen alle weiteren Vergleiche dieses 32er-Blocks. Sonst prüft AVX2 zusätzlich den Anfang des Mindesttreffers und eine innere Position, möglichst mit einer anderen ID als am Ende. Alle drei Bedingungen sind für jeden Treffer ab acht Token notwendig. Die höchste gesetzte Bitposition kommt zuerst. Der unveränderte exakte Vergleich bestimmt Länge und Ende, die Vorprüfung begrenzt auf acht und die volle Auswahl auf 32 Token. Bei gleicher Länge gewinnt der neuere Treffer. Die letzten höchstens 31 Positionen prüft die skalare Schleife. Auch bei 262.144 Positionen bleibt das Fenster auf 16.384 beschränkt.

Ein erster Entwurf verglich in jedem 16er-Block alle drei Positionen mit fester innerer Position. In einer Vorprobe bei 131.072 Positionen dauerte die volle Suche ohne Treffer 2,430 statt 1,030 µs und die Vorprüfung beim entfernten 16er-Treffer 0,516 statt 0,357 µs. Deshalb wurde dieser Entwurf verworfen. Die folgenden Werte gelten nur für die 32er-Variante.

## Prüfung und Wiederholung

Linux x86-64 mit AVX2, GCC 14.2.0, C++20. Aus dem Ordner `integrations/stock-studio` mit einem unveränderten Checkout in `CLEAN` ausführen. Beide Funktionen im selben Programm mit `-mavx2`. Die vorhandenen SSE2-Intrinsics von G81 bleiben dabei im Quelltext erhalten.

```bash
python3 -B lab83/lookup83.py "$CLEAN"
ASAN_OPTIONS=detect_leaks=0 python3 -B lab83/lookup83.py "$CLEAN" --sanitize
for i in 1 2 3
do
  taskset -c 2 python3 -B lab83/lookup83.py "$CLEAN" --bench
done
```

- 45.483 Vergleiche aus dem [bestehenden Prüfprogramm](../checks/lookup73_test.py), davon 23.957 Treffer. Zusätzlich zur Tokenfolge wurden Länge, Endposition und das Vorliegen eines Treffers geprüft. Enthalten sind Änderungen im selben Speicher, Rücksetzung, nicht ausgerichtete Daten, verschiedene Tiefen, Fenstergrenzen, Überlappungen und Gleichstände.
- 432 weitere Historien mit 8.192, 131.072 und 262.144 Positionen. Eine unabhängige skalare Vorwärtssuche prüfte Trefferlänge und Endposition der vollen Suche sowie das Ergebnis der Vorprüfung bei Tiefe drei. Ausgabe und optionale Erweiterung stimmten mit G81 überein. Eine absichtliche Verschiebung der höchsten Achtergruppe um ein Bit in einer temporären Kopie ließ den Vergleich der Tokenfolge scheitern.
- Optimierte Läufe und ASan/UBSan bestanden. Der erste Sanitizer-Lauf brach bei der LeakSanitizer-Endprüfung unter Prozessüberwachung ab. Deshalb erfolgte die Wiederholung ohne Leckprüfung. Keine Aussage über Lecks oder Windows-Codeerzeugung.

## Messung

Linux-VM, gemeldete CPU AMD EPYC 9V74, logische CPU 2, GCC `-O3`. Je Fall 16 synthetische Historien mit festem Seed, rotierend je 32 Wiederholungen, 512 indirekte Aufrufe pro Zeitmessung. Eine Aufwärmrunde, dann zwölf Messungen je Funktion in wechselnder Reihenfolge. Die volle Suche enthält Erzeugung und Prüfsumme der Ausgabe. Exakte Gleichheit wurde vor der Zeitmessung separat geprüft. Angaben in **µs je Aufruf**, Median aus drei Laufmedianen bei 131.072 Positionen. Probe und volle Suche werden separat aufgerufen.

| Eingabe | G81 Probe | AVX2 Probe | G81 voll | AVX2 voll |
|---|---:|---:|---:|---:|
| Letztes Token fehlt | 1,4052 | 0,8314 | 0,9437 | 0,7879 |
| Sofortiger 32er-Treffer | 0,0071 | 0,0042 | 0,0184 | 0,0184 |
| 16er-Treffer rund 4.096 Positionen zurück | 0,3569 | 0,1868 | 0,9920 | 0,8366 |
| Acht IDs, kein Treffer | 2,3361 | 2,0288 | 2,5831 | 2,2241 |
| Gleichförmig mit einer abweichenden inneren ID | 36,5683 | 1,9396 | 51,3977 | 2,0488 |
| Achtertreffer am alten Fensterrand oder bis zu 15 Stellen daneben | 1,5127 | 0,8782 | 1,0287 | 0,8316 |
| Zwei 32er-Treffer | 0,1703 | 0,0936 | 0,1339 | 0,1131 |
| Zwei IDs, alle Historien mit Treffer | 0,1619 | 0,1134 | 50,4841 | 27,0542 |
| Alle drei Filterpositionen passen, innere ID weicht ab | 26,0838 | 9,1006 | 30,3906 | 10,6497 |

Bei 8.192 Positionen sank die Vorprüfung ohne Treffer von 0,7281 auf 0,3675 µs, bei 262.144 von 1,5302 auf 0,8843 µs. Über die drei Längen lagen 53 der 54 Mediane niedriger, einer war auf vier Nachkommastellen gleich. Die einzelnen Messungen streuten. Bei 131.072 Positionen ohne Treffer lagen die drei Laufmediane der Vorprüfung bei 1,4040–1,4265 µs für G81 und 0,8162–0,8629 µs für den Versuch. Bei acht IDs überlappten die Bereiche mit 2,1793–2,4988 und 1,9954–2,3764 µs. Einzelne Zeitmessungen der vollen Suche bei zwei IDs erreichten 166,46 bzw. 42,72 µs je Aufruf im Mittel. Die synthetischen Fälle haben keine angenommene Gewichtung im Modellbetrieb.
