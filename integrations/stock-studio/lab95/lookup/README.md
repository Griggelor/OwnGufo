# G86 · Exakte Nano-Kopiersuche

[Overlay](../../native86/lookup.py) auf dem vollständigen G85-Baum, vor weiteren Änderungen an `nemochonk_speculative.cpp`. SHA-256 nach Installation mit LF ist `049caea2752929b8aa4f297476aa41b2d41bd516b81afbf0394521dce93f49fc`. Das Overlay bindet die komplette Eingabe per SHA-256. Es erzeugt keinen persistenten Index und hält keine Zeiger auf alte Slotdaten.

**Invariante.** Die Suche läuft vom jüngsten zum ältesten Ende. Nach einem Treffer der Länge L kann nur eine Übereinstimmung von mindestens L+1 IDs gewinnen. Die erste Maske prüft deshalb zunächst die achte ID von hinten, später die ID an Abstand L vom letzten Token. Zusätzlich prüft sie letzte und innere ID. Alle überlebenden Kandidaten durchlaufen den bisherigen exakten Vergleich. Die Reihenfolge der 32 Bits nach zwei AVX2-Packoperationen wird vor der Auswertung korrigiert. Die Restschleife übernimmt, sobald die älteste benötigte ID eines Blocks außerhalb des Fensters läge. Mindestlänge 8, Maximallänge 32, Fenster 262.144 inklusive ausstehender ID und bisherige Regel für sehr knappe Historien bleiben erhalten.

**Pfad.** Für x86-64 mit GCC oder Clang und positiver Laufzeitabfrage von AVX2. Der übrige Code benötigt keine globalen AVX2-Flags. SSE2 und skalare Suche bleiben als Rückfall erhalten. Baumvorprüfung und voller Vorschlag verwenden dieselbe Logik. Bei Präsenzstrafe mit positiver Temperatur ist die Baumvorprüfung im G85-Runner ausgeschlossen. Ein regulärer Sampling-Vorschlag erreicht die Vollsuche über `ProposeBatch` und `Begin`. Sampling und mehrere Slots behalten die kurze Grenze bei Treffern unter 16 IDs. Die Verteilung, Zufallszustände und Prüfung der Vorschläge bleiben unberührt.

## Prüfung ab integrations/stock-studio

```bash
python3 -IB lab95/lookup/run.py "$G85"
ASAN_OPTIONS=detect_leaks=0 taskset -c 3 python3 -IB lab95/lookup/run.py "$G85" --sanitize
taskset -c 6 python3 -IB lab95/lookup/run.py "$G85" --bench
```

Der [Prüfer](run.py) installiert das echte Overlay auf einer CRLF-Kopie und prüft, dass Drift und doppelte Installation die Datei unangetastet lassen. Aufbau und synthetischer Korpus stammen aus [Labor 92](../../lab92/lookup/README.md). [Unabhängige Referenz](probe.cpp) mit explizitem Kontext, chronologischer Teilfolgensuche, Rückwärtsvergleich und Ersetzen bei Gleichstand. Die echten Baum- und Vorschlagsblöcke laufen gegen vereinfachte Session-, Feedback- und Konfigurationsobjekte. Abgedeckt sind unter anderem Fenstergrenzen, Überlappungen, aktualisierte Inhalte bei unveränderter Adresse, knapper Restplatz und alle 32 Positionen pro Block für jede verbesserbare Länge 8–31.

Mit GCC 14.2.0, C++20, Linux x86-64 je 28.643 Fälle pro Pfad bestanden, davon jeweils 327 vor der früheren 16k-Grenze. Automatische Auswahl auf AVX2-CPU, erzwungene SSE2- und skalare Übersetzung jeweils mit `-O3` und ASan/UBSan ohne Leckprüfung. Drei separate Änderungen in temporären Kopien scheiterten erwartungsgemäß an Assertions. Falsche Reihenfolge der AVX2-Gruppen verletzte die Baumentscheidung, ein um eins zu großer Vorgängerabstand und Ersetzen bei Gleichstand verletzten den Referenzvergleich. Die ersten beiden Fehler belegen auch die Ausführung des AVX2-Zweigs.

## CPU-Messung

[Messprogramm](bench.inc) und [beide Läufe](host.csv) auf AMD EPYC 9V74, VM, logische CPU 6. Pro Fall acht rotierende Historien und acht Wiederholungen, eine Aufwärmrunde, neun alternierende Messrunden je Variante mit Prüfsummen. Angegeben sind die zwei Mediane in µs pro Vollsuche einschließlich Vorschlag. Im zweiten Lauf war die Korrektheitsprüfung erweitert und es liefen weitere Prüfungen parallel. Die Eingaben und das Messverfahren waren gleich.

| Positionen und synthetischer Fall | G85 | G86 |
|---|---:|---:|
| 131.072 ohne Treffer | 9,15 / 10,81 | 6,00 / 8,41 |
| 131.072 mit entferntem 32er | 10,18 / 10,84 | 6,17 / 8,56 |
| 131.072 mit dichtem Achter-Gleichstand | 702,78 / 744,63 | 8,37 / 9,99 |
| 262.144 ohne Treffer | 15,99 / 22,68 | 12,57 / 16,93 |
| 262.144 mit acht möglichen IDs | 49,99 / 67,61 | 41,30 / 50,79 |
| 262.144 mit sofortigem 32er | 0,0225 / 0,0391 | 0,0228 / 0,0415 |

Der Achter-Gleichstand ist ein gezielter Extremfall mit nur einer abweichenden ID unmittelbar vor dem Suffix. Sofortige Treffer wurden teils geringfügig langsamer. Die VM-Zeiten streuen stark. Die CPU-Ersparnis im typischen synthetischen Fehlfall beträgt wenige Mikrosekunden. Windows/clang-cl, echte Häufigkeiten, Ende-zu-Ende-Durchsatz und GPU-Wirkung sind hier ungeprüft.
