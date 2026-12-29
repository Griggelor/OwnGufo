# Labor 86 · Kontextkopien bei Nano 95B

**Entscheidung für G81R5** — Den Drafter unverändert lassen. [Gufo #2652](https://github.com/gufo-org/gufo/pull/2652) kann Kopfaufrufe einsparen. Derselbe Mechanismus verdoppelt bei einer falschen langen Kopie die Verifikationsbreite. Hier läuft nur die CPU-Probe, ohne Server oder Modell.

[Weiterentwicklung mit #2664, kompaktem Index und adaptiver Verifikation](VIEWS.md)

## Reproduktion

Ab `integrations/stock-studio` mit Python 3, Linux x86-64 und C++20. CLEAN und NEW bezeichnen lokale Gufo-Quellbäume für [4da5cd87](https://github.com/gufo-org/gufo/tree/4da5cd873eee8af0baa9ff267770fa9ea1119518) und [07845ea9](https://github.com/gufo-org/gufo/tree/07845ea9b080a8cc385db3e0661faa05cd445d28). [run.py](run.py) prüft die verwendeten Dateien per SHA-256 nach CRLF-Normalisierung und baut in einem temporären Verzeichnis.

```sh
python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW" --bench
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW" --sanitize
```

Der erste Lauf mit LeakSanitizer brach wegen der Prozessüberwachung hier ab. Auf einem System ohne diese Einschränkung die Variable weglassen. Endstand mit GCC 14.2 auf AMD EPYC 9V74, jeweils SSE2 und skalar, 20,6 s mit Messung und 20,0 s mit ASan/UBSan. Beide Aufrufe bestanden ohne Warnungen. Lecks bleiben ungeprüft.

## Übertrag und Gegenproben

- Der [G81-Vorfilter](../../native81/apply.py) sucht für die Existenzprüfung ab acht Tokens mit drei Positionen Abstand. Er übersieht unter den neuen Regeln einen Vierertreffer und die Wiederholung eines einzelnen Tokens bei genau acht Historientokens. Die Variante in [probe.cpp](probe.cpp) nutzt die G81-Suchschleife einmal mit Mindestlänge 4 bzw. geführt 8, Abstand 1 und Obergrenze 32. Sie setzt periodisch fort. Innerhalb von 16.384 Positionen gewinnt bei gleicher Länge der jüngste Treffer.
- Der [Einzelpfad](https://github.com/gufo-org/gufo/blob/07845ea9b080a8cc385db3e0661faa05cd445d28/src/models/nemochonk_nano/nemochonk_coupled.cpp#L928-L1055) prüft zuerst erzwungene Tokens. Ab 16 Treffertokens versucht er bis zu 15 Kopien ohne Kopf. Sonst braucht er die Bestätigung des ersten Tokens durch den Kopf und mindestens vier nutzbare Kopien, höchstens sieben. Die Grammatik läuft auf einer Zustandskopie. Der Zielpfad entscheidet über Annahme und Folgetoken.
- Je Suchpfad bestanden acht Originalfälle, 18.210 Vergleiche mit `FindCopy`, 4.320 Routenfälle, 64 Stopp- und Grammatikfälle, beide Alternativäste und alle 16 Präfixlängen einschließlich Folgeschritt. Dazu erzwungene Tokens, fehlende Historie, MTP-Rückstand, Kopfstopp und acht Vergleichspaare. Ein absichtlich auf 32 Bit gekürzter Kettenpfad scheiterte separat an `replay prefix`. Ein vertauschter Quellstand scheiterte vor dem Build.
- Originalcode umfasst Suchreferenz, Eintrittsbedingungen, `VerifyPlanner`, Greedy- und geführte Kopfwahl, `RunNemoChonkTreeStep`, Kettenkonstante und `GdpReplay::Row`. Synthetisch sind Kopflogits, Zielvorhersagen, Grammatikautomat, erzwungene Folge und die Anwendung der Rücknahme auf die Tokenhistorie. Die Paare schalten Kopien am neuen Einzelpfad ein und aus. Sie vergleichen keine zwei kompletten Engines.

## Eigene Messungen

Bei acht passenden Tokens, Zustimmung des Kopfes und richtiger Folge sanken die Kopfaufrufe von sieben auf einen bei acht Ausgaben. Bei 16 Treffertokens und richtiger Folge lieferte die Kopie 16 Ausgaben ohne Kopf. Widerspricht das erste Zieltoken der Kopie und stimmt mit dem Kopf überein, lieferte die Kontrolle zwei Ausgaben und verwarf sechs Zeilen. Die Kopie lieferte eine Ausgabe und verwarf 15 Zeilen. Jede Ausgabezahl enthält das abschließende Zieltoken.

Nur CPU-Suche mit 130.000 Historientokens und Mindestlänge acht. Median in µs je Aufruf mit Minimum und Maximum aus zehn abwechselnden Paaren nach zwei Aufwärmpaaren. Je 120 Aufrufe, für den unmittelbaren 32er-Treffer 15.000.

| Eingabe | Gufo 07845ea9 | Angepasster SSE2-Filter |
| --- | ---: | ---: |
| Kein Treffer | 21,90 (18,40–46,52) | 2,81 (2,21–6,73) |
| 16er-Treffer | 25,24 (18,82–38,54) | 2,55 (2,28–4,47) |
| Häufiges Endtoken | 30,14 (24,57–40,15) | 5,29 (2,89–9,55) |
| 32er-Treffer | 0,191 (0,159–0,220) | 0,073 (0,060–0,090) |

**Offen auf Windows 11 / gfx1151** sind der vollständige 64-Bit-Rücknahmepfad bis Zeile 15, GPU-Zustand, MTP-Nachführung, Abbruch, echte Werkzeuggrammatik und Folgeanfrage. Den 8-Zeilen-Batchpfad separat erhalten. Erst die Zeit je bestätigter Ausgabe bei gleicher Bildantwort und Werkzeugwirkung auf Nano UD-Q4_K_XL entscheidet. Die Suchzeiten belegen keinen Decode-Gewinn.
