# Labor 85 · Nano-Prefill, Verifikation und geführte Auswahl

[Ergebnisse der Runde](../G81R4.md) · [Testanleitung](../README.md) · [Bau](../BUILD.md) · [Quellvergleich](upstream.md) · [CPU-Versuch für geführte Auswahl](guide/README.md)

## Drei Varianten desselben Filteraufrufs

[held.py](held.py) erzeugt den Test aus Gufo `4da5cd87` und den bisherigen Versuchen. [HIP-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52177522689) für Windows x64, gfx1151. Der Modellserver ruft diesen Versuch nie auf.

| Arm | Stichprobe und Auswahl | Gelesene Stichprobenwerte pro Thread im Schwellenkernel | VGPR / SGPR | LDS in Byte |
|---|---|---:|---:|---:|
| A | Bisherige Filterlogik mit gemeinsamer Adresskorrektur aus Labor 84 | 32 | 24 / 20 | 18.576 |
| B | [Labor 84](../lab84/README.md) übernimmt Anfang und ausgerichtetes Ende in die Kandidatenliste | 40 | 25 / 22 | 18.640 |
| C | Gleiche Wiederverwendung wie B. Hält 16 Schlüssel über beide Histogramme und den Eintrag der Kandidaten | 16 | 34 / 22 | 18.640 |

Der Vergleich C gegen B isoliert die zusätzliche Änderung. Pro 1.024 Threads entfallen auf Quelltextebene 24.576 Lesezugriffe auf 32-Bit-Werte, also 96 KiB je gefilterter Zeile. Cache, Compiler und Auslastung entscheiden über den tatsächlichen Effekt. [Die Metadaten](kernels.json) aller zwölf Kernel weisen Wave32 und null VGPR- und SGPR-Spills aus. Der höhere Registerbedarf kann die gleichzeitig aktiven Wellen begrenzen. Keine Messung von Speicherverkehr oder gewonnener Zeit. C prüft die Stichprobengröße 16.384, behält den Arbeitsbereich von B und benötigt keinen zusätzlichen GPU-Puffer. A ist wegen der gemeinsamen Änderung am Stichproben-Kernel kein vollständiger Vergleich mit dem Produkt.

### Numerik und Grenzen

[Die Referenz](dense.inc) verwendet alle 128 Dimensionen und vier Köpfe. Keys und Queries sind ganzzahlige Vielfache von 1/32. Die kleinen Abweichungen nicht verschwindender Queries um ±2⁻¹⁹ müssen beim Halbpräzisionsschritt verschwinden. Vorzeichenbehaftete Gewichte sind Vielfache von 1/16. Die unabhängige ganzzahlige Skalarrechnung skaliert das Ergebnis mit 1/16.384. Selbst 4 × 128 × 15² × 18 bleibt unter 2²⁴. Der Test vermeidet damit Streitfälle über die Rundungsreihenfolge und erfasst Abweichungen bei der Zeilenwahl. Er behandelt keine beliebigen Modellwerte.

[Der Prüfer](compare.inc) rekonstruiert Stichprobe und 20-Bit-Schwelle, zählt alle 16 Splits separat, prüft Kandidaten, Duplikate und die sortierte Auswahl aus sämtlichen sichtbaren Schlüsseln. Bei gleichen Werten gewinnt der kleinere Schlüsselindex. Die drei Fälle erwarten keine Überläufe. Labor 84 enthält zusätzliche Gleichstands- und Überlauffälle. Diese wurden nicht mit C auf dem Gerät ausgeführt.

| Startposition | Zeilen | Kandidaten je Durchlauf |
|---:|---:|---:|
| 49.152 | 1 | 6.091 |
| 129.967 | 33 | 537.708 |
| 129.536 | 64 | 1.036.184 |

Die letzte Gruppe endet bei 129.600, die mittlere bei 130.000. Die [CPU-Simulation](dense-linux.txt) bestätigt 98 Zeilen und 200.704 IDs je Arm. ASan und UBSan lieferten dieselbe Ausgabe. Sie bildet die Matrixprodukte skalar nach, verwendet für die Schwelle eine Rangstatistik und bildet die Zuordnung der gehaltenen Werte zusätzlich nach. Keine Ausführung der HIP-Instruktionen auf der CPU.

In einer frühen Fassung wiederholten sich die Eingaben nach sieben Zeilen. Falsche Zugriffe auf nur die ersten sieben Zeilen bestanden alle Vergleiche. Seit [75c976b1](https://github.com/Griggelor/OwnGufo/commit/75c976b1e7d05677f61347e1ffc87eea6e60199e) sind die Zeilen innerhalb einer Gruppe verschieden. [Vier Gegenproben](faults.py) erkennen falsche Zeilen für Queries, Gewichte, beide zugleich und eine verschobene Spaltenauswahl. [Ausgabe](faults-linux.txt). Der Maschinencode der GPU ist gleich geblieben, die Eingaben und Sollwerte des Windows-Programms haben sich geändert. Für die Abnahme nur das in [engine67.json](../engine67.json) gebundene Artefakt verwenden.

[wave85.py](wave85.py) führt zusätzlich den erzeugten HIP-Rumpf der Schwellenbestimmung mit eingebettetem `TopKPickBin` als 1.024 kooperative CPU-Aufgaben aus. Die Simulation behält alle zwölf Barrieren, tauscht Wellen- und Lane-Reihenfolgen und prüft Schwelle, Kandidaten, begrenzte Kapazität, Nachbarzeilen und Zähler. [1.204 Blöcke bestanden, sechs gezielte Fehler erkannt](wave-linux.txt). Kein Nachweis der Speicherordnung auf einer realen GPU.

### Gerätelauf

Erst die [Nano-Serie](../README.md). Bei unauffälligem System und freiem Gerät nach Entladen aller Modelle optional `Adapter/Nano-Register.cmd`. Der Watchdog gilt auch hier. Nur `ja` startet Rechenarbeit. Die [Auswertung](../labcheck85.py) akzeptiert erst nach vollständiger Prüfung des Protokolls Zeiten im Bericht `Nano-G81-Held85-*.json`. Je Gruppe aufwärmen mit ABC, dann ABCCBA. Zeit von der Einreichung bis zur Gerätesynchronisation über alle vier Kernel, ohne Initialisierung, Auslesen und Referenzrechnung. `shorter_in_both_pairs` verlangt C schneller als beide Alternativen in jeder Reihenfolge. `gpu_pair_observed=false` lässt den gemeinsamen Nachweis der GPU-Speicherzähler offen. Zwei Zeiten je Arm sind ein Hinweis. Vor Produktübernahme weitere Wiederholungen, echte Aktivierungen, Fehlerpfade, Modellqualität sowie Endzeiten gegen G81 prüfen.

## Verifikation und Wörterbuch

`python3 -I -B lab85/suffix85.py SERIE.json` prüft die vollständige G81R2-, R3- oder R4-Serie über [screen84.py](../lab84/screen84.py). Der Bericht trennt die kalte Text- und Bildanfrage. Für einfache, nicht verzweigte Vorschläge mit mindestens zwei Entwürfen bleiben angenommene Tokens und der erste nicht angenommene Vorschlag enthalten. Bei p Vorschlägen und a Annahmen bleiben also mindestens `min(p, a + 1)` erhalten. Damit bleibt die Stelle für eine eventuelle Korrektur im untersuchten Präfix. Das beweist weder das tatsächliche Auftreten einer Korrektur noch die Gleichheit eines geänderten Modelllaufs.

- `fixed_removable` zählt, wie viele nachfolgende Vorschläge eine feste Grenze pro Form in **allen beobachteten** Runden entfernt hätte. Eine spätere Anfrage kann längere Präfixe benötigen.
- `oracle_removable` verwendet das erst nach der Prüfung bekannte Ergebnis jeder Runde. `oracle_verify_upper_us` rechnet selbst die komplette gemessene Verifikationszeit der kürzbaren Runden als vermeidbar, zuzüglich einer Mikrosekunde pro Runde für Abschneidung. Andere Arbeit und Ausgaben bleiben unverändert. `exceeds_suffix_only=true` schließt für dieses Szenario aus, das Ziel nur damit zu erreichen.
- MTP, einfache Greedy-Bäume und Wörterbuch erscheinen getrennt. Geführte, erzwungene, gekoppelte und verzweigte Runden erhalten keine Kürzungsempfehlung. Leere Gruppen sind zulässig. Keine Verrechnung von angenommenen Vorschlägen als HTTP-Ausgabe. [4.096 Vergleiche mit expliziten Annahmefolgen](check_suffix.py) sowie drei vollständige synthetische Serien und zwei Negativfälle bestanden.

Der Bericht dient der Auswahl von Experimenten. Für eine adaptive Entscheidung braucht es vorab verfügbare Merkmale und getrennte Testaufgaben. Geänderte Batches können Numerik, Fortsetzung, Grammatik, Rücknahme und Kosten des Folgeaufrufs ändern. Der produktive Planner bleibt bei G81.
