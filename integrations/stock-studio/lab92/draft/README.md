# G83 · Zweistufige MTP-Vorschläge auf dem Host prüfen

Vorausgesetzt sind Linux mit glibc und `ucontext`, C++20, Python 3 und der nach [draft.py](../../native83/draft.py) erzeugte Quellbaum. Ab `integrations/stock-studio` ausführen.

```sh
python3 -B lab92/draft/check.py ROOT_G83 --mutate
python3 -B lab92/draft/check.py ROOT_G83
```

Der erste Lauf ersetzt ausschließlich in der temporären Testkopie die Mindestzahl 16 durch 15. Nur eine erkannte falsche Rangliste zählt dort als Erfolg. Der zweite Lauf muss die unabhängigen Sollwerte treffen. Es sind weder Modellgewichte noch GPU-Zugriff nötig.

## Befunde

- Die Engine hält im festen Nano-Profil 128 volle Chunks à 2.048 Slots und benötigt 16 Vorschläge je Chunk. Die Prüfung umfasst die Zuordnung aller 262.144 Slots. Ein nicht voller Chunk gehört nicht zum geprüften Vertrag.
- Ein Test mit synthetischen Spalten prüft den Originalcode zur Auswahl der 512 stärksten und der folgenden 1.024 Dimensionen, Sortierung innerhalb jeder Gruppe, stabile Gleichstände, konstante und energielose Spalten. Die Energien und Summen liegen nebeneinander in zwei vorhandenen MTP-Zeilen. Die neue GPU-Tabelle belegt 6.144 Bytes Nutzdaten. Der Test prüft statisch die Verwendung des gemeinsamen Zähl- und Allokationswegs sowie Freigabe und MTP-Zähler. Tatsächlicher Verbrauch einschließlich Allokatoraufschlägen bleibt offen.
- Der Test führt die extrahierten Funktionskörper für Spaltenstatistik, Bitlayout, Schwelle, Einzelauswahl und Batchauswahl aus. Er prüft das Bitlayout an fünf Blöcken einschließlich Anfang, Chunkgrenze und Ende. Der Vergleich für die Auswahl berechnet die erwarteten Scores unabhängig aus vier gewichteten Vorzeichen je Spur. Die Spalten liegen an beiden Enden beider Stufen.
- Ein simulierter Block bearbeitet nacheinander zwei volle Chunks. Die Referenz prüft 8 Einzelspuren und Batches mit 1, 2, 3, 5, 7 und 8 Spuren, ungenutzte Ausgabezeilen, Zeilenabstand und Schutzwerte. Die Fälle enthalten 1, 15, 16, 17, 30, 32, 64 oder 2.048 starke Slots. 30 benachbarte Slots belegen nur 15 Threads und lösen daher die vollständige Nachwertung aus. Konzentrierte Gewinner erzwingen das Nachfüllen der vier Einträge pro Wave. Gleichstände entscheidet der kleinere Slot.
- Auf Linux x86-64 mit GCC 14.2 und Python 3.12 erkannte der Mutantenlauf nach 5,97 s in Spur 0 an Position 17 die ID 17 statt 27. Der normale Lauf bestand nach 14,74 s. Eine separate CLI-Probe auf einer R3-Kopie prüfte CRLF, die Ablehnung einer geänderten letzten Datei ohne Teilschreibvorgang, alle sechs Ausgaben gegen den Kandidaten und erneutes Anwenden.

## Grenzen

Die kooperative Simulation wechselt die Reihenfolge der 32 Waves an Blockbarrieren. Sie ersetzt HIP-Shuffles, Abstimmungen, Synchronisation, Vektortypen und Datenübertragung durch Hostfunktionen. Die Testgewichte verwenden exakt darstellbare Werte mit Float anstelle von Half. Das prüft ausgewählte Ablaufreihenfolgen mit endlichen Scores. Es beweist weder allgemeine Race-Freiheit noch Verhalten bei NaN oder Überlauf. Die Schwelle sichert 16 Kandidaten vor der Nachwertung, wenn die Scores endlich bleiben.

Auf gfx1151 noch den tatsächlichen HIP-Build, Ressourcen, gleichartige Einzel- und Batch-Picks, Q8-Nachwertung, verifizierte Antworten, Akzeptanz und Zeit pro bestätigtem Token prüfen. Die Marker vor dem Kernelaufruf belegen nur dessen Auswahl. Eine andere Vorschlagsverteilung kann bei stochastischer Verifikation trotz gleicher Zielverteilung die konkrete Antwort zum selben Seed ändern.
