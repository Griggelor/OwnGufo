# Labor 86 · Wörterbuch über bearbeitete Texte und adaptive Kopierlänge

**Experiment im Quellbaum für G81R5.** Der produktive Drafter bleibt G81. Der Test verbindet die [Suche und Verifikation von #2652](README.md) mit dem noch offenen [Gufo #2664](https://github.com/gufo-org/gufo/pull/2664). Damit lässt sich überprüfen, ob eine kompaktere Suchstruktur dieselben Vorschläge liefert und wann sich eine breitere Verifikation verschwendet.

## Was Windows bereits gezeigt hat

Der Autor von #2664 meldet auf Strix Halo, Windows 11, einer Sitzung, Temperatur 0 und deaktiviertem Reasoning folgende alternierende Fremdmessung. Die Gewichte stammen aus AtomicChat Q4_K_M, intern Q8_0 und MXFP4, mit Unsloth-MTP. Die konfigurierte Kontextgröße beträgt 440k.

| Aufgabe | Bisher in diesem Vergleich | Mit alternativen Ansichten |
|---|---:|---:|
| Werkzeug schreibt nummerierte Datei zurück | 119 t/s | 236 t/s |
| Datei als Codeblock | 113 t/s | 223 t/s |
| Deutsche Prosa | 60,1 t/s | 59,8 t/s |
| Nummerierte Eingabe 118k, Prefill | 2.388 t/s | 2.409 t/s |
| Zugehörige 1.279 Ausgabetokens | 94,4 t/s | 127,8 t/s |

Laut Autor waren die Antworten identisch. Bei der Datei stieg die Annahme von 1.576/1.902 auf 1.812/1.824. Die auf Kopien ausgelegten Aufgaben erklären die Priorität für lange Werkzeugantworten. Eine allgemeine Prognose für Bilder, Top-p, Nano UD-Q4_K_XL oder 130k lässt sich daraus nicht ableiten.

## Eigener Versuch mit kompaktem Index

[views.py](views.py) bindet fünf Dateien aus [99cc94f6](https://github.com/neuvoai-org/gufo/tree/99cc94f650adbfdc3a46bf5f49ddbe1de2b00158/src/models/nemochonk_nano) per SHA-256. Der Versuch übernimmt das Entfernen der Zeilennummern, die JSON-Schreibweise, den Bau im Hintergrund, die Suche, `WithViewCopy` und die ursprünglichen Tests der Zeilenformate. [views.inc](views.inc) ersetzt den Tokenizer durch eine bewusst einfache Zuordnung eines Bytes zu einer ID. Die Wörterbuchgrenzen an Bild- und Steuer-IDs, gleich lange Ersetzungen, die noch ausstehende Berechnung, Text/JSON-Gleichstände und ein Fehler der Neukodierung sind eigene Testfälle.

Im Vergleichsarm ersetzen Felder von 32-Bit-Positionen die Knotentabelle für Viererfolgen. Die letzte Position jeder Folge und die Vorgängerkette bleiben erhalten. Bei einer Kollision entscheidet der direkte Vergleich aller vier IDs. Ein Feld hat `2n+1` Plätze pro Seite. Das Experiment gibt den Aufbau bei über 2.097.152 Indexpositionen je Seite oder 64 erfolglosen Sondierungen auf. Der Grenzwert schützt nur diese Tabelle. Er begrenzt weder den gesamten Prozess noch die vorherige Neukodierung. Ein Übertrag braucht eine Reservierung vor dem Aufbau und einen begrenzten Arbeitsthread. Bei stark repetitiven Daten kann das Feld gegenüber wenigen verschiedenen Schlüsseln relativ teuer sein.

**CPU-Ergebnis** mit 130.000 synthetischen Eingabe-IDs, 217.752 Positionen in Text- und JSON-Ansichten, GCC 14.2 und libstdc++. Die tatsächlich beim STL-Allokator noch angeforderten Bytes für Tabelle und Vorgängerkette sanken von 6.187.632 auf 2.613.032 (−57,8 %). Tokenvektoren, Text, temporäre Daten, Heap-Rundung und Threadstapel sind ausgeschlossen. Die beiden temporären Protokolle aller 24.699 Abrufe waren bytegleich, einschließlich Trefferlänge, Fortsetzung und der protokollierten JSON-Kennung. Normallauf und ASan/UBSan lieferten dieselben Zähler. Die rohe Suchspur bleibt im temporären Verzeichnis.

| Künstliche Antwort | Verifikationsrunden ohne Ansichten | Mit Ansichten | Kontrollierte Ausgaben mit Ansichten | Ungeprüfter Rest |
|---|---:|---:|---:|---:|
| Text ohne Nummern | 849 | 113 | 1.598 | 1 |
| Als JSON-Inhalt | 1.246 | 123 | 1.749 | 0 |
| Geänderte Zeilenenden | 1.544 | 1.198 | 1.646 | 3 |
| Unabhängige Wiederholung | 65 | 65 | 799 | 0 |

Diese Zahlen gelten für beide Indeximplementierungen. Das erste Token wird vorgegeben. Ein absichtlich unpassender MTP-Kopf isoliert direkte Kopien. Die Zielvorhersagen stammen aus der jeweiligen synthetischen Antwort. Die Abbruchgrenze des verwendeten Baumpfads lässt bis zu drei letzte Tokens offen. Die JSON-Kennung steuert im Versuch die Auswahl der Ansicht. Eine echte Werkzeuggrammatik wird hier nicht ausgeführt. Die Zahlen sind keine Modelltimings.

**Wichtig bei Temperatur 0,6.** [Begin](https://github.com/neuvoai-org/gufo/blob/99cc94f650adbfdc3a46bf5f49ddbe1de2b00158/src/models/nemochonk_nano/nemochonk_speculative.cpp#L668-L687) übergibt `sampled` als Warteflag. [WithViewCopy](https://github.com/neuvoai-org/gufo/blob/99cc94f650adbfdc3a46bf5f49ddbe1de2b00158/src/models/nemochonk_nano/nemochonk_speculative.cpp#L540-L557) kann daher auf den Aufbau warten. Der Greedy-Baumpfad prüft die Bereitschaft ohne diese Warteanforderung. Eine unbedingte Umstellung auf sofortigen Rückfall könnte die Reproduzierbarkeit gesampelter Ausgaben verändern. Kaltstart, warme Werkzeugfolge, vorzeitiger Abbruch und Wechsel zu einem gleich großen anderen Bild separat messen. Neuaufbau und Abbau alter Indizes dürfen die StrictVRAM-Reserven für Host und Commit nicht aufbrauchen.

## Adaptive Verifikation einer direkten Kopie

[adaptive.inc](adaptive.inc) entscheidet über sieben oder 15 Vorschläge, bevor der Test die Zielwerte erstellt. Die lange Variante setzt zunächst zwei vollständig akzeptierte kurze Folgen voraus. Eine zweite Regel gleicht zusätzlich das bereits vom Zielmodell ausgegebene achte Token mit der nächsten Wörterbuchposition ab. Dazu ist keine weitere Zielauswertung nötig. Nach einem Fehlschlag wird wieder kurz geprüft. Als Kontrolle dienen beide festen Längen. Der Versuch beschränkt sich auf vollständige direkte Einzelkopien. Bei einer unklaren Zuordnung, erzwungenen Ausgabe oder Unterbrechung wird der Zustand verworfen.

4.096 Folgen aus drei unabhängig kontrollierten Treffertiefen von 0 bis 15 mit beiden Regeln, jeweils SSE2 und skalar. Die Prüfung umfasst Ausgaben, Rücknahme, Anschlussposition, sechs Arten ungültiger Rückmeldung und den Vergleich mit einer separaten Zustandsrechnung. Pro Tabellenfeld stehen **Ausgaben / verifizierte Zeilen** aus zwölf unabhängigen Fällen mit gemeinsamem Regler. Die Ausgabe enthält das zusätzliche Zieltoken. Es sind keine gleich langen Ende-zu-Ende-Antworten.

| Richtige Kopiertokens pro Fall | Immer 7 | Immer 15 | Nach 2 Treffern | Zusätzlich 8. Token |
|---|---:|---:|---:|---:|
| 15 | 96 / 96 | 192 / 192 | 176 / 176 | 176 / 176 |
| 7 | 96 / 96 | 96 / 192 | 96 / 128 | 96 / 96 |
| 8 | 96 / 96 | 108 / 192 | 100 / 128 | 100 / 128 |
| 15, 15, 0 im Wechsel | 68 / 96 | 132 / 192 | 68 / 128 | 68 / 128 |
| Dreimal 15, dreimal 0 | 54 / 96 | 102 / 192 | 70 / 128 | 70 / 128 |

Die achte Vorhersage verhindert im Siebenerfall die unnötige Erweiterung. Im Wechsel 15, 15, 0 fällt jede Erweiterung auf einen Fehlschlag. Deshalb vor einer Aktivierung die reale Gesamtzeit je bestätigter Ausgabe einschließlich Korrektur, Rücknahme und der längsten Streaming-Pause vergleichen. Die heutigen aggregierten `prefix83`-Zähler können die zeitliche Reihenfolge nicht rekonstruieren.

## Reproduktion

Die ersten beiden Quellbäume entsprechen [README.md](README.md). `VIEWS` ist der Stand `99cc94f650adbfdc3a46bf5f49ddbe1de2b00158` von [neuvoai-org/gufo](https://github.com/neuvoai-org/gufo). Beide Tests erzeugen nur temporäre Binärdateien und brauchen kein Modell.

```sh
python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW"
python3 -I -B lab86/copy/views.py "$CLEAN" "$NEW" "$VIEWS"
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW" --sanitize
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab86/copy/views.py "$CLEAN" "$NEW" "$VIEWS" --sanitize
```
