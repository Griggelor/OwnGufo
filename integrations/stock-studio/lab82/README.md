# G82 · Überlauf im Nano-Prefill

**Entscheidung offen.** Lohnt sich das Nachrechnen einzelner fehlerhafter Zeilen auf der 8060S? Der Versuch läuft getrennt von Gufo, Studio und Modell. Der produktive [G80-Pfad](../native80/prefill.py) bleibt unverändert. Er berechnet bei einem Überlauf die gesamte betroffene Gruppe erneut. Der Kandidat liest erst die Längen der Ausgaben vom Gerät und wiederholt nur zusammenhängende Bereiche mit Länge null. Bei vielen verstreuten Fehlern können der zusätzliche Rücktransfer und viele kleine Kernelstarts diesen Vorteil aufzehren.

## Reproduktion

Im Ordner `integrations/stock-studio` mit einem sauberen Checkout von [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) unter `$CLEAN`. Der [Generator](prefill.py) prüft den Hash der benötigten HIP-Datei und wendet die kumulative Transformation im Speicher an. CPU und HIP verwenden denselben [Prüfkörper](prefill.inc). Für CPU genügt G++ mit C++20 und `_Float16`.

```bash
python3 -I -B lab82/prefill.py "$CLEAN"
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab82/prefill.py "$CLEAN" --sanitize
python3 -I -B lab82/prefill.py "$CLEAN" --emit-hip /tmp/prefill82.hip
```

Der letzte Befehl erzeugt ausschließlich Quelltext und verweigert das Überschreiben. Der [Windows-Build](../../../.github/workflows/studio-gpu-lab82.yml) verwendet TheRock für gfx1151. Für ein System mit installiertem hipcc und passendem Gerät kompiliert und startet `python3 -I -B lab82/prefill.py "$CLEAN" --hip` die Probe.

**Im Vollpaket nur über `Adapter/Nano-Prefill.cmd` starten.** Vorher Modelle entladen und laufende Server schließen. Der Starter prüft Dateien, Speicher und Zeitgrenze. Die direkten EXE-Aufrufe unten beschreiben die interne Schnittstelle für den Build.

**EXE auf Windows.** `prefill82.exe --check-install` muss mit `PREFILL82 READY` und Exit 0 antworten. Dieser Zweig ruft in `main` keine HIP-Funktion auf. Der Lader kann vorab DLLs initialisieren. Nur `prefill82.exe --run-gfx1151` startet die Geräteprüfung. Falsche Argumente liefern Exit 2. Gerät 0 muss gfx1151 und Wave32 melden. Kein automatischer CPU-Ersatz. Maximal 256 MiB Scratch und insgesamt unter 278 MiB explizite GPU-Allokationen gleichzeitig, zuzüglich Laufzeit und Treiber.

Nur Exit 0 **und** die vollständige Abschlusszeile zählen. Die CPU liefert entsprechend `mode=cpu`. Bei Abbruch oder fehlender Zeile die Ausgabe samt letztem `CASE` sichern und keine Leistungswertung vornehmen.

```text
PASS lab=82 mode=hip rows=644 overflow=6 fallback=545 ids=1318912 mutations=8 selective=6 candidates=5141836
```

## Welche Fehler findet der Versuch?

[G81](../lab81/README.md) prüft jede der 16.384 Stichproben je Zeile. Seine 8.704 Plätze pro Teilbereich reichen selbst für den größten dortigen Fall. Der Test erreicht höchstens acht Zeilen und die erste Hälfte einer WMMA-Kachel. Bei der Gegenprobe mit `if (base >= 16) return acc;` am Anfang der skalaren Multiplikation blieb G81 grün. G82 scheiterte mit `threshold`. Das ist eine Lücke der früheren Probe, kein nachgewiesener Produktfehler.

| Fall | Beabsichtigte Belastung | Soll |
|---|---|---|
| 65.536 Schlüssel, 512 Zeilen | 256 MiB Scratch, 64 KiB Kopf, 16 Teilbereiche, 4.095 Plätze je Zeile und Teilbereich | Im ersten Teilbereich 4.094, 4.095 oder 4.096 Treffer. Nur Zeile 33 ab null überläuft. |
| 130.000 Schlüssel, 33 Zeilen | Bewusst verkleinerter Laborpuffer mit denselben 4.095 Plätzen, unvollständige zweite Kachel | Zeilen 0, 1, 16, 31 und 32 überlaufen. Drei getrennte Wiederholungen genügen. |
| Dieselben 33 Positionen in Gruppen zu 8, 4 und 1 | Getrennte Puffer mit 8.704 Plätzen je Teilbereich, verschobene Stichprobe und andere kausale Grenze | Keine Überläufe. Alle geordneten IDs stimmen mit der reparierten Gruppe überein. |

Alle vier Köpfe verwenden exakt darstellbare Werte an den Koordinaten 0, 33, 66 und 127. Die jeweils letzten 512 Schlüssel steigen streng an und schlagen alle Gleichstände. Spätere Positionen dürfen frühere Zeilen nie beeinflussen. Die verbleibenden Plätze belegen die kleinsten zulässigen IDs unter den gleich hohen Bewertungen. Die Sollauswahl folgt daraus direkt ohne Sortierfunktion des Prüflings. Ein vollständiger kausaler Durchlauf zählt die erwarteten Kandidaten je Teilbereich. Bei Überlauf ist die Reihenfolge der gespeicherten Teilmenge frei. Geprüft werden Anzahl, Eindeutigkeit, Score, Zuständigkeit, Grenze, Null-Länge und unveränderte Ausgabewächter. Die acht eingebauten Mutationen betreffen Zukunft, Score, Teilzähler, Schwelle, Länge, Teilausgabe, Top-IDs und Überlaufflag.

**Nachweisgrenzen.** CPU führt die extrahierten Schleifen für Stichprobe, Filter und dichte Bewertung aus. Skalare Produkte der aktiven Koordinaten, lokale Ablagen und Standardbibliothek ersetzen WMMA, Ballots, atomare Verteilung und GPU-Auswahl. HIP verwendet den echten `IndexerTopKFiltered` mit gemeinsamem Speicher für Stichprobe und Kandidaten, dem letzten Flagplatz und vier Kerneln. Der Prüfcode startet zur Nacharbeit die extrahierte dichte Bewertung und je nach Größe die einfache oder vierteilige Auswahl. In Summe enthält die Quelle zehn Kernel. Die zentrale Engine, mehrere gleichzeitig eingereichte Gruppen, reale Gewichte und beliebige Rundungsfälle bleiben außerhalb des Versuchs. Die Stichprobenwerte selbst prüft weiterhin G81, da der HIP-Filter hier denselben Speicher überschreibt.

## Messung und Bewertung

Die beiden Fälle mit Überlauf werden aus demselben gespeicherten Filterergebnis wiederhergestellt. Je Variante ein Aufwärmlauf, anschließend A–B–B–A. `RECOVERY` nennt die Dauer in Mikrosekunden vom Beginn der Nacharbeit bis zur Gerätesynchronisation. A rechnet die ganze Gruppe, B enthält die zusätzliche Längenabfrage und die selektive Arbeit. Filter, Wiederherstellen der Eingabe und Prüfen der Ausgabe liegen außerhalb dieses Fensters. Beide Reihenfolgen separat auswerten. Nur bei gleicher Ausgabe und reproduzierbar kürzerer Nacharbeit in beiden Paaren einen Integrationstest erwägen. Dafür zuerst die wirkliche Häufigkeit und Verteilung der Überläufe im Feld bestimmen. Ohne Überlauf entfällt die untersuchte Arbeit.

**Lokale Gegenprüfung.** Debian 13, G++ 14.2.0. CPU mit Optimierung sowie ASan und UBSan bestanden. LeakSanitizer war deaktiviert. In einem getrennten Lauf lagen die Spitzen für die Kompilierung bei 213.248 KiB und für den Prozess bei 453.728 KiB. Der Versuch mit einer zusätzlich zugelassenen Zukunftsposition scheiterte am Teilzähler. Ein gesetztes Flag ohne defekte Zeile und eine ungültige Länge wurden getrennt erkannt. Fünf Argumentfälle und sieben Geräte- und Fehlerfälle wurden mit extrahiertem Einstieg und ersetzten HIP-Aufrufen geprüft. Ein sauberes Teilverzeichnis nach dem Windows-Workflow sowie LF und CRLF erzeugten identische 68.045 Bytes, SHA-256 `8537ac4bb77b2285158de6491c00bdb497c86e4072c4577fbd202e6a07bbc2ce`. Lokal fehlten HIP-Compiler und GPU. Der CPU-Befund belegt weder einen Geräteerfolg noch einen Zeitgewinn.
