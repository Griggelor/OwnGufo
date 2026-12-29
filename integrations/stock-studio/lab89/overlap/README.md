# DFlash2 und überlappende Verifikation

29.12.2026 · [Quellen und Prioritäten](../README.md) · [Kostentabelle](../../lab88/width/README.md)

**Zuerst die Arbeit für bereits vorliegende Zeilen vorbereiten.** Die GPU behält die Entscheidung über alle ausgegebenen Token. Es gibt keinen zusätzlichen Zufallszug und keinen Commit vor der Verifikation. Keiner der Versuche aktiviert einen anderen Drafter im Paket.

## Literaturabgleich

Die Zuordnung der drei arXiv-Nummern aus der ersten Übersicht war vertauscht. Stand dieser Auswertung sind die jeweiligen Originalabstracts.

- [PaPaSpec, 2611.37439](https://arxiv.org/abs/2611.37439) beschränkt die Drafterebenen auf schon vorliegende Zielzustände. Die Autoren nennen bei einer Anfrage auf H100 einen Vorteil von 19 bis 31 % gegenüber DFlash. Hier ändern sich auch Konditionierung und erreichbare Akzeptanz. Das vorhandene DFlash2-Modell lässt sich nicht durch bloßes Vorziehen seines gesamten Aufrufs entsprechend umstellen.
- [HeadStart, 2612.06227](https://arxiv.org/abs/2612.06227) schätzt aus Zwischenzuständen sowohl Ablehnungsstelle als auch Korrekturtoken und lässt einen unveränderten Drafter Alternativen berechnen. Die untersuchte Ausgabegleichheit gilt für Greedy auf H200. Eine richtige Länge mit falschem Anschlusstoken ist ein Fehlschlag. Vor einem Modellversuch Abdeckung des vollständigen Paares und Rechenaufwand bei Fehlschlägen messen.
- [DPara, 2609.27396](https://arxiv.org/abs/2609.27396) trennt gemeinsame Vorarbeit für alle möglichen Grenzen von einem nachgelagerten Kopf mit tatsächlichem Anschlusstoken. Bewertet wurde die Methode an Qwen3 8B und 14B. Dafür wären eigene kompatible Gewichte nötig. Die Wiederverwendung einer gemeinsamen Vorarbeit ist direkt prüfbar.

## Eigener C++20-Versuch

Die [reale Commit-Methode](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L1594-L1624) findet den zusammenhängend erfassten Bereich, der die letzte gültige Zeile enthält. [Inject und StoreContext](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.cpp#L467-L542) verarbeiten Zielmerkmale, normieren, projizieren K/V für fünf Schichten und aktualisieren einen Ring. Die nächste Vorschlagsberechnung braucht dann auch das tatsächliche Ankertoken. Ein Vorlauf muss den Anschluss nicht erraten, wenn er nur diese zeilenweise Vorbereitung durchführt.

[Hostprototyp](row.cpp.in) mit [drei aus dem gepatchten R2-Quellstand extrahierten Originalmethoden](check.py). Er berechnet die Fortsetzung einmal in einen getrennten Ring. Erst nach gültiger Entscheidung kopiert er das bestätigte Präfix in den Live-Ring. Ein veraltetes Ergebnis wird verbraucht und kann auch bei späterer Fertigmeldung keine Zeile überschreiben. Das Rechenmodell ersetzt HIP, Normierung, Projektion und Rotation durch unterscheidbare Signaturen. Dieselben Daten müssen mit normaler Kürzung vor der Berechnung und mit Kürzung danach in allen elf vollständigen Ebenen einschließlich unberührter Bereiche übereinstimmen.

- 864 Präfixvergleiche. Acht Startpositionen einschließlich Ringüberlauf, 123.644 und 130.000. Drei Batchversätze und jede mögliche positive Freigabelänge bei 1 bis 8 Zeilen. Unabhängige Kontrolle der Signaturen. Fehlende, geteilte oder zu kurze Merkmalsbereiche erzwingen den bisherigen Weg.
- 1.728 gesperrte Fälle bei Abbruch, falschem Schlüssel, geänderter Sitzungslänge oder unzulässiger Freigabelänge im [Prüfstand des Paketcommits](https://github.com/Griggelor/OwnGufo/tree/43ac5a5f741bc1b706c01f8bbe3167d02489b8ce/integrations/stock-studio/lab89/overlap). Ein zusätzlicher Test mit demselben Schlüssel und vertauschtem Zielring schlug danach erwartungsgemäß fehl. Die Laborfassung bindet jetzt auch den Besitzer und alle elf Zielzeiger. Weitere 2.496 Verwechslungen abgewehrt, zusammen 4.224. Mit ASan und UBSan auf der CPU bestanden.
- Ausgeschlossen sind ausstehende Restores, Lücken, Kopier- und Grammatikzweige, echte Nebenläufigkeit und die mathematische Gleichheit der GEMV-Kernel für verschiedene Zeilenzahlen. Ein echter zweiter Stream muss eigene temporäre Daten, Ereignisse und unveränderliche Merkmalsbereiche bis Abschluss behalten. Vor dem Modellversuch die Zeileninvarianz der gewählten GPU-Kernel sowie Freigabe und Wiederverwendung nach Fehler prüfen. Der Laborring in voller Länge ist eine Adressierungshilfe. Für die spätere Ausführung reichen bei gleicher Rechnung getrennte neue Zeilen.

```sh
# integrations/stock-studio, R2 ist das Ergebnis beider Overlays
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab89/overlap/check.py "$R2"
```

## Welchen Gewinn kann bloße Überlappung liefern?

Für eine Sitzung setzt die vorhandene Qwen4-Q4-Tabelle 1,6 ms Drafterkosten an. Bei unveränderter Tokenzahl, Verifikationsdauer V und vollständig verdecktem Drafter beträgt der ideale **Durchsatzgewinn** (V + 1,6) / V − 1. Keine zusätzlichen Kopien, kein Bandbreitenkonflikt. Der Test berechnet ausschließlich die Grenzen aus der vorhandenen Formel. Er liefert keine neuen Gerätelaufzeiten.

| Kontext | Zwei Zielzeilen | Vier | Acht |
|---|---:|---:|---:|
| 0 | 9,25 % | 7,69 % | 5,69 % |
| 123.644 | 7,65 % | 6,24 % | 4,53 % |
| 130.000 | 7,58 % | 6,18 % | 4,48 % |

Der Vorlauf deckt nur eine Teiloperation ab. Diese Obergrenzen gelten für das vollständige Verschwinden der angesetzten Drafterzeit bei identischer Akzeptanz. Sie begrenzen weder einen besseren Drafter noch einen schnelleren Zielkernel. Die Schätzung von 12,5 % aus der Übersicht ist für diese Tabelle zu hoch. Als Nächstes GPU-Ereignisse für Zielmerkmale, Inject, Vorschlag, Zielverifikation und Besitzwechsel getrennt auswerten. Zuerst Greedy, dann die tatsächlichen Samplingwerte mit Wiederholungsstrafen und Werkzeugen. NPU erst bei belegtem Zeitfenster und gemessenen Übergabekosten.
