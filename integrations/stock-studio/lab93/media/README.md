# G84 · Gemischte Bildgrößen im Studio-Adapter

Der [Transport](../../transport80.py) behält die bisherige Auswahl, wenn sie mindestens die Hälfte des Eingabekörpers abdeckt. Sonst zählen beim internen Versand von 2,5 bis 4 MiB auch vollständige Bild-URIs ab 65.536 Byte. Zusammen müssen die Bereiche mindestens die Hälfte der Eingabe und im Mittel mindestens 131.072 Byte pro URI erreichen. Das schließt eine Gruppe aus lauter 131.071-Byte-URIs aus. Maximal 64 Kandidaten werden geprüft und 32 Bereiche übernommen. Nur validierte Bereiche aus unveränderlichen Bytes mit geprüftem Eigentümer werden als Views weitergegeben.

`media_skip84` meldet einen festen Grund. `missing` bezeichnet einen fehlenden Treffer im Suchfenster, `coverage` unzureichende Abdeckung oder Größe, `limit` zu viele Kandidaten oder Bereiche, `unsafe` eine ungeeignete Darstellung und `placement` eine abgelehnte Zuordnung. Der normale JSON-Pfad prüft weiterhin die Eingabe.

## Lokaler Vergleich

Ab `integrations/stock-studio`, Linux, Python 3.12, g++ und SSE2. `G83` bezeichnet den unveränderten Stand 94e0c938 von OwnGufo.

```bash
python3 -B -m unittest -q test_media84 test_medium82 test_host84 test_transport80 test_media80r test_wire81r1 test_history86 test_media_reuse
python3 -I -B lab93/media/compare.py "$G83/integrations/stock-studio/transport80.py"
```

Der [Vergleich](compare.py) tauscht das Transportmodul bei gleicher Bridge. Je Fall 3.036.383 Eingabebytes und 3.036.313 geprüfte Ausgabebytes, wechselnde Reihenfolge, ein Aufwärmpaar, 14 Zeitpaare und drei getrennte Messpaare mit tracemalloc. Median auf dem Linux-Host mit dem aus host.cpp kompilierten SSE2-Scanner.

| Synthetische Base64-Größen in KiB | Views G83 → G84 | Übersetzung in ms | Python-Spitze in MiB |
|---|---:|---:|---:|
| 64, 80, 96, 112, 256, 384, 600 | 0 → 7 | 18,913 → 8,871 | 14,579 → 8,051 |
| 64 und siebenmal 220 | 7 → 7 | 9,169 → 9,100 | 8,355 → 8,356 |
| Zwölfmal 127 | 0 → 0 | 19,129 → 19,226 | 14,581 → 14,582 |

Mit reinem Python-Scanner sank der Median im Mischfall von 19,621 auf 9,792 ms. Kleine Unterschiede in den Kontrollfällen erlauben keine Geschwindigkeitsaussage. Die Messung betrifft nur die Übersetzung. Die Tests prüfen außerdem beide HTTP-Aufrufe auf identische Bytes und einen TCP-Durchlauf mit echtem Adapter und synthetischem Backend. Windows, echte Bildverarbeitung, Zeit bis zur ersten Antwort und GPU-Speicher sind offen.
