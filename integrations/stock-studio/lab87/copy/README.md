# Labor 87 · Nano-Kopien bei CRLF und Pfeilnummern

**CPU-Versuch, kein Produktionswechsel.** Bei 3.200 synthetischen Codezeilen mit gemischten Zeilenenden und Pfeilnummern sinkt die Zahl isolierter Wörterbuchabfragen für 99.200 Zielbytes von 70.400 auf 7.133. Dafür wächst der Index von 139.694 auf 477.790 Positionen. Vor einer Übernahme müssen ein echter Tokenizer, das Hostbudget und die Kosten des Neuaufbaus mit dem normalen Kontextabgleich geprüft werden.

## Vergleich

Die drei verwendeten Dateien aus dem [Merge von #2664](https://github.com/gufo-org/gufo/commit/a85d75bc34a789f894503493b0f59585882da2fc) stimmen mit dem früheren [Labor 86](../../lab86/copy/VIEWS.md) überein. [compare.py](compare.py) prüft die SHA-256-Werte von Implementierung, Header und Originaltest über die dortigen Pins. Es baut zwei getrennte Namensräume in einem temporären Verzeichnis. Beide verwenden den gleichen Byte-Tokenizer aus Labor 86 und die originale Hash-Tabelle. Die Ergänzung [extra.inc](extra.inc) wirkt nur im zweiten Namensraum.

- Bereits vorhanden ist die Umwandlung von CRLF in LF für JSON und die Textansicht nummerierter Blöcke mit Doppelpunkt, Tab oder senkrechtem Strich. Unnummerierte Blöcke erhalten bisher nur JSON. Die Ergänzung legt für einen solchen Block mit mindestens zwei Zeilen und mindestens einem CRLF zusätzlich den normalisierten Text ab. Einzelne CR bleiben erhalten.
- Bei mindestens zwei aufeinanderfolgenden Zeilennummern mit direkt anschließendem U+2192, etwa `   9→` und `  10→`, entstehen zusätzlich Text und JSON ohne Präfix. Auf den Pfeil folgende Einrückung bleibt erhalten. Der Versuch erlaubt eine bis sieben Ziffern. Lücken, Wiederholungen, andere Pfeilarten und Leerzeichen vor dem Pfeil unterbrechen die Folge. Die Zeichenfolge `1→x` gefolgt von `2→y` bleibt semantisch mehrdeutig. Daher bleibt das ursprüngliche JSON verfügbar.
- Die jüngste gleich lange Fundstelle gewinnt. Bei der ersten Variante kam die neue JSON-Ansicht zuletzt. Damit verschlechterte sich die Kontrolle mit erhaltenen Nummern von 21.312 auf 21.396 Abfragen. Jetzt kommt das ursprüngliche JSON zuletzt. Damit bleibt die Kontrolle gleich, während JSON ohne Nummern 12.559 statt der zunächst gemessenen 12.335 Abfragen braucht.

## Messung

[compare.cpp](compare.cpp) wartet explizit auf den Aufbau und ruft das echte `CopyViews::Find` ab 16 übereinstimmenden Bytes mit maximal 15 Vorschlägen auf. Pro Schritt verbraucht der Test ein vorgegebenes Zielbyte und die unmittelbar anschließenden korrekten Vorschläge. Er vergleicht jede rekonstruierte Ausgabe vollständig mit der separat erzeugten Zielsequenz. Bei einem falschen Vorschlag endet die Übernahme vor diesem Byte. Gewichte, MTP, normaler Kontextabgleich, Verifikationsbaum, Sampling und GPU bleiben außen vor. Die Zahlen messen weder Modellgeschwindigkeit noch reale Tokenannahme.

| Eingabe und gewünschte Ausgabe | Zielbytes | Abfragen bisher | Abfragen ergänzt | Korrekt kopierte Bytes bisher → ergänzt |
|---|---:|---:|---:|---:|
| Unnummeriert LF, Text | 99.200 | 70.400 | 70.400 | 28.800 → 28.800 |
| Unnummeriert gemischt, Text | 99.200 | 70.400 | 7.133 | 28.800 → 92.067 |
| Unnummeriert gemischt, JSON | 108.800 | 12.335 | 12.335 | 96.465 → 96.465 |
| Senkrechter Strich, Text | 99.200 | 7.133 | 7.133 | 92.067 → 92.067 |
| Pfeil LF, Text | 99.200 | 70.400 | 7.133 | 28.800 → 92.067 |
| Pfeil gemischt, Text | 99.200 | 70.400 | 7.133 | 28.800 → 92.067 |
| Pfeil gemischt, JSON ohne Nummern | 108.800 | 60.288 | 12.559 | 48.512 → 96.241 |
| Pfeil gemischt, JSON mit Nummern | 139.693 | 21.312 | 21.312 | 118.381 → 118.381 |
| Pfeil gemischt, jede fünfte Zeile bearbeitet | 94.720 | 71.680 | 20.443 | 23.040 → 74.277 |
| Unabhängige Antwort | 4.096 | 4.096 | 4.096 | 0 → 0 |

Die Pfeileingabe mit gemischten Zeilenenden hat 132.226 Bytes. `tokens()` zählt Indexpositionen einschließlich Trennern. Bei gemischten Zeilen ohne Nummern steigt dieser Wert von 108.801 auf 208.002. Speicher in Bytes und Wartezeiten sind offen. Die nächste Gegenprobe sollte für vollständig nummerierte Blöcke die zusätzliche LF-Ansicht mit Nummern gezielt weglassen und die Folgen für Antworten mit erhaltenen Nummern messen.

## Reproduktion

Ab `integrations/stock-studio` mit einem lokalen Gufo-Quellbaum am obigen Merge. Keine Gewichte erforderlich.

```sh
python3 -I -B lab87/copy/compare.py "$MERGED"
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab87/copy/compare.py "$MERGED" --sanitize
python3 -I -B lab87/copy/compare.py "$MERGED" --unchanged
```

Der letzte Aufruf ist eine absichtlich rote Gegenprobe. Er kompiliert zweimal den unveränderten Stand und scheitert mit `FAIL missing LF view`. Auf Linux mit GCC 14.2 liefen die beiden regulären Aufrufe einschließlich Build in 8,1 und 13,6 Sekunden bei paralleler Ausführung durch. Alle zehn Zeilen der Ergebnisausgabe stimmten bytegleich überein. Beide Arme prüfen zusätzlich die Originalfunktionen `LineNumbers` und `Views`. Eigene Fälle umfassen 256 Kombinationen von Zeilenenden und Zifferngrenzen, Fließtext mit Pfeilen, Einrückung, fehlendes finales LF, beschädigte UTF-8-Präfixe, Bild- und Steuergrenzen. Der erste Sanitizer-Versuch meldete neben der damaligen Verschlechterung der Nummernkontrolle einen Abbruch von LeakSanitizer unter Prozessüberwachung. Der Endlauf prüfte ASan und UBSan ohne Leckprüfung.
