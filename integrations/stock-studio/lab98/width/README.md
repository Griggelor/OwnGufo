# G88 · Breite, Replay und Expertengruppen

[Backlog A06, K03, K05 und K06](../../BACKLOG.md) · [Auswertung gepaarter Zeiten](../gpu/pairs.py)

## Reproduktion

Ab `integrations/stock-studio` mit g++ 14, C++20 und der bereits gepatchten G88-Quelle ausführen. Der Versuch läuft auf der CPU ohne Modell und HIP. Die Quelle bleibt unverändert.

```sh
python3 -B lab98/width/host.py /pfad/zu/g88
ASAN_OPTIONS=detect_leaks=0 python3 -B lab98/width/host.py /pfad/zu/g88 --sanitize
```

## GDP und Folgezustand

`host.py` extrahiert die tatsächlichen Funktionen für die beiden Logseiten, Besitzer, `Accept`, Zeilenauswahl, Übernahme und Materialisierung. Dazu gehören die Adressrechnung von `RowLog` und `ReplayOf`, die Formeln von `GdpReplayRows` und `GdpReplayedInput` sowie der Körper von `GdpSettleKernel`. Die Schleifen in `cases.cpp` simulieren einzelne Threadnummern. Zwei GDP-Blöcke mit Lücke in der Schichtliste prüfen jeweils die erste und letzte Rekurrenz-Lane mit 16 Schlüsseln sowie je vier Faltungskanäle am Anfang und Ende. Der Vergleichswert entsteht seriell aus den übernommenen synthetischen Token und unabhängig von Logadressen und Zeilenmasken.

- 36 Kombinationen aus voriger Breite und Übernahme mal 36 aktuelle Kombinationen ergeben 1.296 Übergänge. `keep=1` übernimmt nur den Anker. Bei einer einzigen Zeile gibt es keine Spekulation. Zwei weitere Schritte mit 7/3 und 8/8 prüfen die Fortsetzung.
- 1.008 Paarvergleiche halten Präfix, Logkoeffizienten der gemeinsamen Zeilen und übernommene Anzahl konstant und erhöhen die aktuelle Breite um eins. Die Kontrolle materialisiert den Zustand vor den Folgeschritten, kopiert die Stichprobe in eine andere Sitzung und überschreibt die ursprünglichen Werte. In allen 4.608 Versuchen stimmt die Stichprobe exakt mit der seriellen Referenz überein.
- Zwei Sitzungen erzwingen die Wiederverwendung einer noch belegten Logseite. Der bisherige Besitzer wird vor dem Überschreiben abgearbeitet. Geprüft sind auch Freigabe beim Destruktor, wiederholte Sicherung, falsche Sitzung, ungültiges keep und zwei nichtlineare Zeilenmasken mit Startversatz. Veränderte Reihenfolge, eine zusätzlich übernommene Zeile und verlorenes Replay werden jeweils erkannt.

Die originale Auswahl von `GdpLayerMega` nimmt bei passenden Gewichten und Puffern sieben Zeilen an und weist acht ab. Für acht wird der Quellzweig mit `Mm` vor `GdpDecodeFused` statisch geprüft und die Breitenprüfung des zweiten Disponenten mit simuliertem Start durchlaufen. Die Einzeleingabe ohne Log schreibt im Test den direkten Referenzzustand. Projektionswerte, Delta und Zerfall sind synthetisch. Der Test modelliert die Übergabe an MTP, Sicherung und Wiederherstellung. Er deckt keine komplette Modellrechnung, konkurrierende HIP-Streams oder den Cache-Transport ab.

Bei voller Annahme durchläuft G88 ebenfalls die aufgezeichneten Zeilen. Der Kontrollpfad belegt keine zusätzliche Kopie eines vollständigen Zustands beim `Accept`. Für einen Bankwechsel fehlt damit der Nachweis einer relevanten Kopierlast. Offen bleiben die Gerätezeit des Replay, die Materialisierung bei einer Sicherung und der gesamte Folgeschritt. Dazu die gepaarten Messungen einschließlich der wiederhergestellten Kontrolle auf tatsächlichen Präfixen durchführen und getrennt den Profilaufwand bestimmen.

## K03 · Eine Gruppe gegen vier Zeilen und Rest

Der Test verwendet `MoeGroupEntries` aus G88. Eine Hostfunktion erzeugt die Bitmaske der 32 Lanes, danach laufen die echten Rang- und Zuordnungsschritte. Die Ein-Zeilen-Restgruppe ist als einzelne Zuordnung pro Experte modelliert. Jede Variante muss jede Zuordnung genau einmal in der richtigen Reihenfolge ausführen.

Je Breite entstanden 256 synthetische Routen mit zehn unterschiedlichen Experten pro Zeile und Auswahlmengen von 16 bis 512. Kapazität ist die Summe der maximalen Gruppengrößen je führender Gruppe. Sie misst weder Registerbelegung noch tatsächliche Speicherzugriffe.

| Zeilen | Zuordnungen | Gruppen zusammen | Zusätzliche Gruppen bei Teilung | Kapazität zusammen | Kapazität geteilt |
|---:|---:|---:|---:|---:|---:|
| 5 | 12.800 | 11.139 | 612 | 89.112 | 39.324 |
| 6 | 15.360 | 13.006 | 1.061 | 104.048 | 46.450 |
| 7 | 17.920 | 14.851 | 1.507 | 118.808 | 58.286 |
| 8 | 20.480 | 16.483 | 1.915 | 131.864 | 73.592 |

Die Zusatzgruppen entsprechen genau der Schnittmenge der Experten beider Teile. Zwei Gegenbeispiele je Breite zeigen die Spannweite. Bei disjunkten Routen sinkt die Kapazität ohne zusätzliche Gruppen. Bei zehn durchgängig identischen Experten verdoppelt sich die Gruppenzahl von zehn auf zwanzig. Eine Entscheidung über die Teilung verlangt reale Routen, Prüfungen der resultierenden Werte und Zeiten für beide Kernel einschließlich zusätzlicher Starts. Es bleibt beim bisherigen Pfad.
