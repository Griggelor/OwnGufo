# Labor 92 · Windows-Zeilen im Kopierwörterbuch

**Offline-Versuch, kein Bestandteil des Servers.** [Gufo #2696](https://github.com/gufo-org/gufo/pull/2696) hilft in dieser Gegenprobe, wenn die Antwort einen nummerierten Block ohne Nummern und mit CRLF zurückschreibt. Der Preis sind zusätzliche Indexeinträge und in Wiederholungen mitunter verdrängte Treffer. Die Ergebnisse reichen für keine automatische Ablösung von [Labor 87](../../lab87/copy/README.md). G83s exakter Kontextvergleich über die vorhandenen IDs bleibt unabhängig davon.

## Was verglichen wurde

| Arm | Stand und Verhalten |
|---|---|
| Lab87 | [Gufo a85d75bc](https://github.com/gufo-org/gufo/commit/a85d75bc34a789f894503493b0f59585882da2fc) mit der bisherigen [Laborergänzung](../../lab87/copy/extra.inc). Bei Pfeilnummern bleiben auch Fassungen mit Nummern erhalten. Unnummerierter CRLF-Text erhält eine LF-Textansicht. |
| base | [Gufo 1738cc78](https://github.com/gufo-org/gufo/commit/1738cc78d719f122eea941963bf711d19098e246), Basis von #2696. Mindestens drei aufsteigende nummerierte Zeilen ergeben Text und JSON ohne Nummern. Andere mehrzeilige Blöcke erhalten nur JSON. CRLF wird zu LF. |
| PR2696 | [Gufo 1cb0c85e](https://github.com/gufo-org/gufo/commit/1cb0c85e2471fcb8eb8b50797ad457ef799dc46f), gepinnter PR-Kopf. Jeder Block mit CRLF erhält zusätzlich zuerst die Fassung mit den ursprünglichen Zeilenenden. Reine LF-Blöcke bleiben unverändert. |

Der Unterschied zwischen base und PR2696 isoliert den Effekt der zusätzlichen Fassung. Der Vergleich mit Lab87 schließt auch Unterschiede in der Erkennung von Zeilennummern, der Auswahl bei Gleichstand und den angebotenen Ansichten ein.

[check.py](check.py) kompiliert zuerst beide unveränderten Upstream-Tests. Für den direkten Vergleich erzeugt es drei getrennte C++-Namensräume in einem temporären Verzeichnis und verwendet den Generator von Lab87 für dessen bisherigen Kandidaten. Der [Mess-Allocator](meter.hpp) zählt die tatsächlich angeforderten Bytes für Tokenvektoren, Vorgängerketten und Hash-Tabellen beider Seiten einschließlich Buckets und Knoten. Die Belegung ist separat für jeden Aufbau gemessen. Sie umfasst weder Prozess-RSS noch Verwaltungsaufwand des Allocators, Tokenizer, temporäre Strings, Promptkopie oder Thread-Stack. Ein zweiter Aufbau beginnt erst nach Freigabe des gemessenen Speichers.

[Eigene Fixtures](views.cpp) erzeugen 96 Codezeilen und die gewünschten Antworten unabhängig von den Ansichten. Der Test wartet auf den fertigen Index. Pro Abfrage gibt er ein Zielbyte vor und übernimmt danach nur das längste korrekte Präfix aus bis zu 15 Vorschlägen bei mindestens 16 übereinstimmenden Bytes. Die vollständige Bytefolge wird geprüft. In [host.csv](host.csv) zählt `wrong` die Abfragen mit einer ersten Abweichung, `proposed` auch verworfene Restvorschläge und `accepted` nur die tatsächlich übernommenen Bytes. Eine kleine Schrittzahl ist günstig für diesen isolierten Ablauf. Die reale Verifikation, das Zusammenspiel mit MTP, die konkurrierende Kontextsuche, die Anlaufzeit des Hintergrundthreads und ein echter Modelltokenizer fehlen. Die Abfragen sind keine Modell-Token und keine Zeitmessung des Decodes.

## Ergebnisse

Jeweils Abfragen für die identische gewünschte Ausgabe. Für die CRLF- und Mischfälle sind die Zeilen mit U+2192 nummeriert, außer wo ausdrücklich anders angegeben.

| Eingabe → Ziel | Lab87 | base | PR2696 |
|---|---:|---:|---:|
| LF → LF | 192 | 192 | 192 |
| CRLF → CRLF | 1.633 | 1.633 | 198 |
| CRLF → JSON mit CRLF | 1.704 | 1.704 | 210 |
| CRLF → LF | 192 | 192 | 192 |
| Gemischt → gemischt | 1.153 | 1.153 | 197 |
| Unnummeriert gemischt → LF | 192 | 1.632 | 1.632 |
| Gemischt → JSON mit Nummern und LF | 227 | 2.007 | 2.007 |
| Gemischt → LF, jede fünfte Zeile bearbeitet | 650 | 650 | 650 |
| Unabhängige Antwort | 512 | 512 | 512 |

Bei CRLF → CRLF gehen 96 Abfragen mit Abweichung auf eine zurück. Der Index für 3.404 Eingabe-IDs beansprucht 293.672 Bytes in Lab87, 162.504 in base und 273.920 in PR2696. Bei unnummeriertem gemischtem Text erzeugt der PR trotz 5.996 Indexpositionen gegenüber 2.934 in base keinen Gewinn für das LF-Textziel.

**Grenzen und Gegenbeispiele**

- **Verdoppelte Kandidaten.** Ein früher Block besitzt die einzige passende lange Fortsetzung. Jüngere Blöcke haben denselben kurzen Schlüssel und einen abweichenden Kontext. Im Hilfsindex `PromptLookup::FindIn` fällt der einzige Treffer mit dem PR ab acht statt 16 jüngeren Blöcken aus der Suche. In `PromptViews::Find` geschieht dies ab 128 statt 256. Die Probe prüft je fünf Anzahlen um beide Schwellen, trennt die Blöcke und kontrolliert bei einem Treffer das Folgebyte. Die Befunde betreffen die Vorschlagsabdeckung. Sie beweisen keine falsche verifizierte Antwort.
- **Gleichstand.** Am Ende der letzten Zeile gewinnt bei Tiefe eins LF. Bei Tiefe zwei gewinnt CRLF, weil zwei Folgebytes vorhanden sind. Das kann bei gewünschtem LF bereits das erste vorgeschlagene Byte verfehlen. Auch aufsteigende Zahlen mit Leerzeichen vor dem Pfeil und Lücken können als Nummern erkannt werden, obwohl sie Teil des Inhalts sein könnten.
- **Eingabelimit.** Getestet sind 262.143, 262.144 und 262.145 IDs sowie ein vollständig abgeschnittener Anfangsblock. Das Suffix kann eine nummerierte Folge anschneiden. Das Limit begrenzt keine resultierende Indexgröße. Ein synthetischer Belastungsfall mit je 62 Steuerbytes `0x01` und CRLF pro Zeile erzwingt lange JSON-Escapes. 262.144 IDs ergeben im PR 3.072.002 Indexpositionen und 54.500.000 angeforderte Bytes, in base 27.041.756 und in Lab87 31.340.720 Bytes. Das ist ein Gegenbeispiel, keine allgemeine Obergrenze.
- **Fehlgeschlagener Aufbau.** Eine Testgrenze für den Index von 5.395 statt der benötigten 5.396 Bytes löst genau eine Ablehnung aus. Der Index bleibt unsichtbar und liefert keine Vorschläge. Trotzdem sind nach `Wait()` 5.372 Bytes bis zum Abbau gebunden. Bei 5.396 und 5.397 Bytes gelingt der Aufbau. Die Grenze existiert nur im Labor. Vor einer Integration müssten offener Aufbau und fehlgeschlagene Zustände im Hostbudget mitgezählt und zuverlässig freigegeben werden.
- **Weitere Prüfungen.** 64 Kombinationen von Zeilenenden mit Einrückung, einzelnen CR, JSON und dem Übergang 99 → 100. Getrennte Kontrollen für Steuer- und Medien-IDs. Die unveränderten Upstream-Tests prüfen zusätzlich unter anderem Kontextvorrang, Wiederaufnahme und das Verwerfen einer laufenden Erstellung.

## Reproduktion und Rechte

Drei lokale Quellbäume gemäß [sources.json](sources.json) bereitstellen, in Reihenfolge Lab87-Basis, PR-Basis, PR-Kopf. Es genügen die dort genannten Dateien mit ihrer Ordnerstruktur und der jeweiligen MIT-Lizenz (Copyright 2026 gufo contributors). Der Versuch verteilt keinen dieser Quellbäume weiter. Alle Eingaben werden lokal mit SHA-256 nach Vereinheitlichung der Dateizeilenenden geprüft. Das verändert keine CRLF-Daten der Laufzeittests. Die künstlichen Testdaten sind im Prüfprogramm enthalten. Keine Netzverbindung, keine Gewichte, kein HIP.

Ab `integrations/stock-studio` mit einem C++20-Compiler und Python ausführen.

```bash
python3 -I -B lab92/views/check.py "$LAB87_BASE" "$BASE2696" "$PR2696" --cross
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab92/views/check.py "$LAB87_BASE" "$BASE2696" "$PR2696" --sanitize
```

Linux x86-64, GCC 14.2.0. Beide regulären Upstream-Tests und alle 30 Messzeilen bestanden unter `-O3` und ASan/UBSan mit bytegleichen Tabellen. Laufzeiten einschließlich Build bei paralleler Last 55,1 und 54,7 Sekunden. LeakSanitizer wegen Prozessüberwachung ausgelassen. `--cross` verlangt zusätzlich, dass die neuen Originaltests auf der PR-Basis an der beibehaltenen CRLF-Ausgabe scheitern. Diese erwartete Ablehnung wurde bestätigt. Eine separate Gegenprobe ohne Mess-Allocator ergab dieselben Positionen, Abfragen und Kopierergebnisse in allen 30 Zeilen. Änderungen an jeder der fünf gepinnten PR-Dateien wurden einzeln vor der Kompilierung abgewiesen. Die zehn früheren Lab87-Fälle liefen separat unverändert durch.
