# Nano · Drei Zeilen ohne Füllarbeit

Die Q8-Ausgabeprojektion von G86 liest das Gewicht bereits gemeinsam für ein bis acht Tokens. Bei drei Zeilen ohne Tail startet sie die Viererform, wiederholt die letzte Eingabe und verwirft deren zweites Ergebnis. G87 nutzt versuchsweise die Dreierform des vorhandenen Kernels mit denselben zwei Vokabeleinträgen je Wave. Die sechs Streifen, die Reihenfolge der 16 FMAs pro Teilprodukt, die Skalierung und der Reduktionsbaum bleiben erhalten.

Der Versuch gilt nur bei `OWNGUFO_HEAD87=1` für die volle Ausgabeprojektion einer einzelnen laufenden Verifikation unter StrictVRAM. Das Modell hat 262.144 Vokabeleinträge, 3.072 Eingabewerte und separat gespeicherte Q8-Skalen. Im G86-Profil mit Präsenzstrafe schließt der Runner das Screening aus. Zwei Vorschläge plus Anker ergeben die passende Form. Ein Auftrag ohne Dreierform kann den Versuch nicht belegen. Vorfüllung, Checkpoints, mehrere Sitzungen im Batch und der Screening-Pfad bleiben unverändert.

## Reproduktion

Im Studio-Ordner unter Linux mit Python und g++ ab Version 13 den Befehl `python3 lab96/head/run.py /pfad/zum/G86` ausführen. Der Test legt eine temporäre Kopie der benötigten Quellen an. Er verwendet den Scheduler aus `lab95/mtp/probe.cpp`. G86 bleibt unverändert. Für den Build auf einer Arbeitskopie `python3 native87/head.py /pfad/zum/G86` vor `native87/verify.py` ausführen.

Der Hosttest prüft CRLF, geänderte Quellen und doppelte Anwendung. Er führt das extrahierte `Engine::Head`, beide Dispatchs und die ausgewählten Kernel aus. Ein Recorder ersetzt den HIP-Start. 256 simulierte Lanes führen Barrieren und Wave-Shuffles aus. Zwei Blöcke in umgekehrter Reihenfolge liefern je Testfall 32 Vokabeleinträge für drei Zeilen. Fünf Eingaben ergeben 480 Logits je Form. Eine unabhängige skalare Rechnung prüft jedes Bit. Ein absichtlich beschädigter Wert der dritten Zeile muss auffallen.

| Pro 32 Vokabeleinträge | G86 | G87 aktiv |
|---|---:|---:|
| Logische int4-Leseaufrufe der Gewichte | 6.144 | 6.144 |
| FP32-FMA einschließlich Skalierung | 417.792 | 313.344 |
| Deklarierter LDS-Speicher pro Block in Byte | 8.192 | 6.144 |

Der Test mit g++ 14.2 bestand für fehlenden Schalter, `0`, `01` und `1`. Nur `1` wählte die Dreierform. Die Gegenprobe mit verfälschtem Logit schlug wie erwartet fehl. Hochgerechnet entfallen je passender Projektion 805.306.368 Dot-FMA und 50.331.648 Skalierungs-FMA. Das sind logische Operationen. Die reale Befehlzahl, Speicherbandbreite und Laufzeit auf gfx1151 sind offen.

## Zielgerät

Bei `OWNGUFO_TRACE73=1` meldet die erste passende Einreichung je Prozess `event=nano_head87 rows=3 tokens=4 exact=0 stage=submitted` oder `tokens=3 exact=1`. Das Feld `exact` bezeichnet die Übereinstimmung von Blockbreite und Zeilenzahl. Beide Pfade berechnen alle geforderten Logits. Der Marker belegt nur die Einreichung. Für einen Vergleich beide Arme jeweils neu starten, Modell, Eingabe, Seed, Leistungsprofil und restliche Schalter konstant halten. Die abgeschlossenen Dreierdurchgänge, Ausgaben, Arbeitszähler, Projektionsdauer und gesamte Decodezeit getrennt vergleichen.
