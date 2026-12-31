# L06 · Flüchtiger Suffixindex für eine Sitzung

[Backlog](../../BACKLOG.md) · [G88-Suche und Profil](../lookup/README.md) · [Korpus aus Labor 95](../../lab95/lookup/bench.inc)

Der Versuch prüft, wann ein separater Index die vorhandene exakte Suche überhaupt einholen könnte. Er läuft ausschließlich auf synthetischen Historien im CPU-Labor. Der Server bleibt unverändert. Ohne relevante Suchkosten im Gesamtprofil besteht kein Anlass für eine zweite Datenstruktur in der Engine.

## Reproduktion

Ab `integrations/stock-studio` mit einem gepatchten G88-Quellbaum, Linux x86-64 und g++ mit C++20 ausführen. Die normalen Tests haben keinen Zeitgrenzwert für die Entscheidung. Der optionale Messlauf gibt die Mediane als CSV auf stdout aus.

```sh
python3 -B lab98/index/host.py /pfad/zu/g88
python3 -B lab98/index/host.py /pfad/zu/g88 --bench
ASAN_OPTIONS=detect_leaks=0 python3 -B lab98/index/host.py /pfad/zu/g88 --sanitize
```

## Verfahren und Gegenproben

Die Sitzung besitzt die Historie und 65.536 Listenanfänge. Pro Token kommt ein 32-Bit-Verweis auf das vorherige Ende mit gleichem Bucket hinzu. Die acht jüngsten Token einschließlich des ausstehenden Tokens wählen die Liste. Ein Kandidat muss alle acht Original-IDs erfüllen. Die Suche verlängert rückwärts auf höchstens 32 IDs. Bei Gleichstand bleibt das jüngste erlaubte Ende erhalten. Die Vorprüfung endet bei acht. Nach 32 geprüften Kandidaten übernimmt G88 die vollständige Suche. Ein absichtlich dichter Gleichstand bleibt so auf den Aufwand der Referenz plus Vorarbeit begrenzt.

Bei jeder Rücknahme wird der jüngste Eintrag seiner Liste entfernt, bevor die Historie schrumpft. Nach einem Abbruch gibt es keine Verweise in den verworfenen Abschnitt. Eine Kopie erhält eigene Vektoren. Die numerischen Positionen bleiben gültig und die beiden Sitzungen können sich ab der Kopie unabhängig entwickeln. Der Destruktor gibt die Vektoren frei. Das Labor schreibt keine Inhalte auf Datenträger und verspricht keine sichere Löschung freigegebenen Speichers.

Bei 131.072 Positionen belegen die zusätzlichen Arrays 786.432 Bytes. Die Historie mit 524.288 Bytes ist separat. Eine vollständige Kopie benötigt beide erneut. Der Wert erfasst die reservierten Vektorelemente ohne Verwaltungsdaten.

`host.py` extrahiert die tatsächlichen G88-Funktionen `Find81<8>`, `Find81<32>` und `LookupDrafts`. Eine zweite Übersetzung des Suchblocks erzwingt SSE2. Ein unabhängiger Vergleich fügt das ausstehende Token explizit an, sucht chronologisch und ersetzt Gleichstände. Zusätzlich zu Länge und Ende prüft der Test die standardmäßige Vorschlagsfolge ohne Feedback. 4.818 Kontexte ergaben 9.636 Vergleiche, davon 2.454 Treffer und 4.136 Rückfälle. Letztere sind absichtlich häufig, weil auch Listen mit nur einem oder 16 Buckets geprüft wurden.

Die Tests enthalten Tiefen von null bis zehn sowie SIZE_MAX, negative und positive Tokenwerte, Grenzfälle um 262.144 inklusive ausstehender ID, Überlappungen, einen dichten Achter-Gleichstand, volle und leere Sitzungen, abgebrochene Acht-Zeilen-Erweiterungen, Wiederverwendung des Speichers und getrennte Kopien. GCC 14.2 bestand sie regulär sowie unter ASan und UBSan bei abgeschalteter Leckprüfung.

## Synthetische Messung

Linux-VM, gemeldeter AMD EPYC 9V74, G88 mit AVX2. Sieben Fälle analog zu Labor 95 bei 131.072 Positionen einschließlich ausstehender ID. Je Fall acht rotierende Historien, acht Wiederholungen pro Zeitfenster, eine Aufwärmrunde, neun Messrunden mit rotierender Variantenfolge und gemeinsamen Prüfsummen. Gemessen wird nur die Suche nach Länge und Ende für Tiefe drei. Separat enthalten Aufbau und Kopie die Historie. Anfügen und Rücknahme sind Zeiten pro Token bei 4.096 Änderungen. Freigabe ist der Mittelwert zweier Destruktoraufrufe je Runde. Die VM teilte Ressourcen mit anderen Prüfungen.

Je Zelle stehen die beiden aufeinanderfolgenden Läufe in Mikrosekunden. Die große Streuung schließt eine Entscheidung anhand kleiner Unterschiede aus.

| Verlauf | Aufbau | G88 | SSE2 | Index |
|---|---:|---:|---:|---:|
| kein Treffer | 847 / 1.214 | 10,15 / 12,74 | 11,94 / 17,14 | 0,11 / 0,14 |
| sofortiger 32er | 847 / 1.094 | 0,021 / 0,020 | 0,013 / 0,014 | 0,062 / 0,074 |
| älterer 16er | 921 / 1.299 | 10,32 / 13,77 | 11,59 / 19,11 | 0,25 / 0,27 |
| acht mögliche IDs | 1.063 / 2.755 | 22,24 / 82,69 | 33,70 / 130,22 | 0,15 / 0,20 |
| eine Abweichung im einheitlichen Lauf | 865 / 1.185 | 21,61 / 70,23 | 34,74 / 143,19 | 0,05 / 0,07 |
| entfernter 32er | 848 / 2.519 | 12,09 / 31,21 | 11,13 / 9,73 | 0,21 / 0,21 |
| dichter Achter-Gleichstand | 709 / 854 | 10,09 / 9,12 | 724,43 / 1.382,06 | 24,71 / 17,33 |

Im Fehlfall kostete die Kopie 149 / 184 µs, das Anhängen 5,89 / 5,82 ns, die Rücknahme 5,74 / 7,73 ns und die Freigabe 0,43 / 0,74 µs. Bei gleichem Suchaufwand und einem angefügten Token je Suche wäre der vollständige Aufbau samt Freigabe rechnerisch nach 85 bzw. 97 Fehlversuchen ausgeglichen. Dieser Quotient setzt eine gleichbleibende Geometrie voraus. Ein echter Kontext von 131.071 Positionen hat bei einer Grenze von 131.072 nur einen freien Platz. Für eine belastbare Entscheidung muss man deshalb den Verlauf ab früherem Aufbau, Restbudget, zusätzliche Pflege und die tatsächliche Zahl der Suchen berücksichtigen.

Beim sofortigen Treffer ist G88 schon schneller. Bei dichtem Gleichstand wechseln alle acht Historien nach der Vorarbeit zum bestehenden Scanner. Die übrigen sechs Fälle benötigen keinen Rückfall. Diese Daten entscheiden weder über reale Sitzungskosten noch über den Gesamtdurchsatz. Ein JSON-Escape-Vorschlag nach wörtlichem Fehlschlag bleibt separat offen. Dafür müssten tatsächliche Tokenizergrenzen und die Verifikation der Originaltoken geprüft werden.
