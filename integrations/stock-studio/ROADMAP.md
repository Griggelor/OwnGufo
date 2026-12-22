# OwnGufo · Roadmap für Studio und Strix Halo

[Projektstart](../../START_HERE.md) · [Teststand](STATUS.md) · [Pakete](PORTABLE.md) · [Build](BUILD.md) · [G64 im Detail](G64.md) · [Rulith-Erfahrungen](TRANSFER.md)

## Ziel und Vergleich

Nano soll im zurückgespulten Agentenverlauf um 130.000 Positionen einschließlich der Bilder **mindestens 2.000 frische Positionen/s im Prefill und 50–70 Ausgabetokens/s in derselben korrekten Antwort** liefern. Primäres Maß für Agenten ist die Zeit bis zur verifizierten Wirkung. Die Fehlerrate, Zahl der Korrekturen und Wiederholungen mit erfassen. Ein sehr schneller gekürzter oder falscher Lauf verfehlt das Ziel.

- G63d hat mit Nano den ersten Modellstart im unveränderten Studio und 2.005,5 / 43,3 bei 7.535 frischen Positionen erreicht. Zwei fehlerhafte Tokenizer-Anfragen, vollständiger Experten-Cache trotz Streaming und hohe Wartezeit für Routen sind dokumentiert.
- [Gufo über Lemonade](FIELD62.md) erreichte in einem Agentenlauf 2.048,9 / 55,8 bei 91.432 Positionen mit 7.162 frischen. Bei 118.911 Positionen waren es 1.984 / 49,4 mit 4.163 frischen und 805 Ausgabetokens. Sechs vorangegangene 400er im letzteren Verlauf und unterschiedlich große Anfragen machen eine Kürzung möglich. Ein kalter erfolgreicher 130k-Bildlauf ist weiterhin offen.
- [Rulith](TRANSFER.md) bleibt Vergleichs- und Ideenquelle. Die eigene Gufo-Engine ist der aktive Weg. Wir ändern Studio nicht. Der bisherige Rulith-Ordner bleibt ein Rückweg für inkompatible Formate.

## G64 · Windows-Bau bestanden, Prüfung auf der 8060S offen

[Geprüftes Testpaket und Rückweg](PORTABLE.md) · [Testergebnisse](STATUS.md). Beim nächsten Lauf `event=studio_cpu` für Laden und Chat getrennt auswerten. Das neue Messfeld liefert Prozesszeit in mittleren logischen Kernen über das jeweilige Zeitfenster.

1. **Speicherentscheidung und CPU.** [Prüfplan](G64.md#Abnahme-auf-dem-Zielgerät) mit dem Kurzchat ausführen. `source=dedicated_vram`, `mode=resident`, `allocation_fallback=0` und Wegfall der Experten-Intervalle bestätigen. Bei Streaming trotz freier Kapazität Budget und Bedarf einzeln erklären. Das Limit nicht blind anheben. CPU-Zeit, RAM, dedizierten und geteilten GPU-Speicher in allen Phasen vergleichen. Nach Entladen und erneutem Start nach verbleibender Belegung suchen.
2. **Kontextvertrag.** In Studio die automatische Zählung mit und ohne Werkzeuge prüfen. `source=prepared` und korrekte Längen mit `input_tokens` abgleichen. HTTP 400, `context_length_exceeded`, zusätzliche Zählzeit und kleinere Ersatzanfragen erfassen. Die kurze Geschwindigkeitszeile mit dem HTTP-Abschluss vergleichen.
3. **Qualität und Wirkung.** Kurze Bildfrage, Wechsel zum Text, zweites Bild, Abbruch, Rückspulen und Folgefrage. Werkzeugtest über isolierte Instanz mit mehrzeiligem, verschachteltem JSON, Bindestrich im Namen und Rechenzeichen im Inhalt getrennt. Bestehende Felder erhalten und nach simuliert verlorener Antwort vor jedem weiteren Versuch unabhängig zurücklesen. Genau eine Wirkung und intakte nächste Runde. Keine produktiven Schreibtests.
4. **Langkontext.** 16k, 64k und 131.072 frische Textpositionen, 131.072 übernommene plus 2.048 neue, dann den realen Verlauf mit neun Bildern und denselben Kontrollfragen zu frühen und späten Informationen. Kalt, laufender Präfix und RAM-Wiederherstellung separat ausweisen. Echte Positionen, Medienfolge, Zählkosten, TTFT ab erstem Versuch, Prefill, Decode, akzeptierte Vorschläge, Runden, Gesamtzeit und bestätigte Antwort erfassen.

Für die Ursachenanalyse dieselbe G64-Engine nativ automatisch und mit erzwungenem Streaming vergleichen. Den Studio-Weg separat mit dem Direktzugriff auf die gleiche Engine messen. Studio „Aus“ ist beim Adapter keine Kontrolle ohne MTP. Modell, Quantisierung, Projektor, MTP, Sampler, Seed, Temperaturzustand und Antwortaufgabe konstant halten. Mindestens drei wechselnde Paare mit Median und Streuung anstreben. Diagnose mit Synchronisation vom normalen Durchsatzlauf trennen. Die Auswahl der nächsten Arbeit folgt den Ergebnissen.

## G65 · nach dem Engpass entscheiden

| Befund | Nächster isolierter Versuch | Entscheidungskriterium |
| --- | --- | --- |
| Streaming bleibt aktiv oder RAM wächst stark | DXGI-Erkennung und Reserve prüfen, Cache-Checkpoints und zusätzliche Sitzungsbelegung messen | Keine Auslagerung durch übergroße Grants, keine neuen OOMs |
| Residente Gewichte, hohe CPU-Zeit | Threadzeit für GPU-Warten, Host-Sampling, Verifikation, Promptvorbereitung, Netzwerk und Zählung trennen | Die langsamste belegte Phase gezielt senken |
| Erste Token oder Prefill bremsen | Indexer, Top-k, Masken, Attention, Projektionen, Experten, GDP, MTP-Nachführung und Vision messen. Mehr als 4.096 gleiche Scores und Kausalität mit Referenz prüfen | Weniger Gesamtdauer ohne verlorene Positionen, falsche Bildzuordnung oder Logit-Abweichung |
| Zu wenig Ausgabe je Runde | Native Draftquellen getrennt messen. Feste Breiten 1, 2 und 3 gegen Gufo-Automatik und Zielmodell allein. Erst dann adaptive Kostenregel prüfen | Zeit je korrektem Token sinkt bei unveränderter Abnahme und Rücknahme |
| Hohe Kopierlast im Agentenchat | Vorhandene Chat-Suche gegen kürzere Treffer und separat gegen Verlauf vor den jüngsten 16.384 Positionen messen | Nettozeit inklusive Suche und Zielverifikation sinkt. Keine Verstärkung von Schleifen |
| Verlorene oder fehlerhafte Tool Calls | Rohgenerierung, Parser, Streaming-Deltas, Argumentstruktur, Antwort und persistierten Zustand an synthetischen Fällen vergleichen | Keine stillen Verluste, Doppelwirkung oder fingierte Erfolgsmeldung |

[Messmethodik und frühere Fehlschläge](TRANSFER.md) · [Vergleichsprojekte](STRIX62.md). Unterhalb der Streuung oder bei weniger als etwa fünf Prozent Gewinn kostenintensive Optimierungen zurückstellen. Korrektheitsbehebungen separat bewerten. Kein genereller Austausch von Gufo-Sampler, KV-Cache oder Scheduler.

## Weitere Modelle und Upstream

Flash Next als zweite Kontrolle mit gleicher Quantisierung, MTP und DFlash2 einzeln. Für eine spätere Synchronisierung die auf dem Hauptzweig hinzugekommenen Gufo-Änderungen [#2343](https://github.com/gufo-org/gufo/pull/2343) zum DFlash2-Ring und [#2344](https://github.com/gufo-org/gufo/pull/2344) zur CLI gegen den gepinnten G64-Stand prüfen. Help-Ausgabe und Startargumente erneut testen. Qwen4 anschließend über die [vorhandenen Profile](README.md) prüfen. Muse bleibt zurückgestellt. EXL3 und GGUF getrennt beurteilen.

Für Upstream kleine eigenständige Patches gegen den dann aktuellen Gufo-Stand vorbereiten. Zuerst die Windows-Speicherentscheidung mit reproduzierbarem Vorher/Nachher und Tests für knappen Speicher. Studio-Speziallogik separat halten. Diffs, Lizenzen und Regressionen prüfen. Erst nach fachlicher Freigabe und explizitem Auftrag veröffentlichen.
