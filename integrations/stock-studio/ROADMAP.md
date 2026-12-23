# OwnGufo · Roadmap für Studio und Strix Halo

[Projektstart](../../START_HERE.md) · [Teststand](STATUS.md) · [Pakete](PORTABLE.md) · [Build](BUILD.md) · [G64 im Detail](G64.md) · [Rulith-Erfahrungen](TRANSFER.md)

## Ziel und Vergleich

Nano soll im zurückgespulten Agentenverlauf um 130.000 Positionen einschließlich der Bilder **mindestens 2.000 frische Positionen/s im Prefill und 50–70 Ausgabetokens/s in derselben korrekten Antwort** liefern. Primäres Maß für Agenten ist die Zeit bis zur verifizierten Wirkung. Die Fehlerrate, Zahl der Korrekturen und Wiederholungen mit erfassen. Ein sehr schneller gekürzter oder falscher Lauf verfehlt das Ziel.

- G63d hat mit Nano den ersten Modellstart im unveränderten Studio und 2.005,5 / 43,3 bei 7.535 frischen Positionen erreicht. Zwei fehlerhafte Tokenizer-Anfragen, vollständiger Experten-Cache trotz Streaming und hohe Wartezeit für Routen sind dokumentiert.
- [Gufo über Lemonade](FIELD62.md) erreichte in einem Agentenlauf 2.048,9 / 55,8 bei 91.432 Positionen mit 7.162 frischen. Bei 118.911 Positionen waren es 1.984 / 49,4 mit 4.163 frischen und 805 Ausgabetokens. Sechs vorangegangene 400er im letzteren Verlauf und unterschiedlich große Anfragen machen eine Kürzung möglich. Ein kalter erfolgreicher 130k-Bildlauf ist weiterhin offen.
- [Rulith](TRANSFER.md) bleibt Vergleichs- und Ideenquelle. Die eigene Gufo-Engine ist der aktive Weg. Wir ändern Studio nicht. Der bisherige Rulith-Ordner bleibt ein Rückweg für inkompatible Formate.

## G64 · Nano-Kurzchat auf der 8060S bestanden, weitere Prüfungen offen

[Geprüftes Testpaket und Rückweg](PORTABLE.md) · [Testergebnisse](STATUS.md). [Zwei Nano-Läufe vom 23.12.2026](FIELD64.md) mit residenten Hauptgewichten und sechs regulären Antworten. Nach der Sampling-Anpassung lag die erste Antwort bei 44,8 Tokens/s und die drei Folgeantworten zusammen bei rund 102,1 Tokens/s im Decode. Der Höchstwert von 136,0 trat bei 94,3 % Draft-Akzeptanz auf. Den isolierten Effekt der Einstellung und das 130k-Ziel müssen wir noch prüfen.

1. **Speicherentscheidung und CPU.** Im Kurzchat bestätigt sind `source=dedicated_vram`, `mode=resident`, `allocation_fallback=0` und der Wegfall der Experten-Cache-Intervalle. Offen sind CPU-Zeit je Phase, die physische Speicherbelegung im laufenden Decode und die Freigabe nach Entladen.
2. **Kontextvertrag.** In Studio die automatische Zählung mit und ohne Werkzeuge prüfen. `source=prepared` und korrekte Längen mit `input_tokens` abgleichen. HTTP 400, `context_length_exceeded`, zusätzliche Zählzeit und kleinere Ersatzanfragen erfassen. Die kurze Geschwindigkeitszeile mit dem HTTP-Abschluss vergleichen.
3. **Qualität und Wirkung.** Kurze Bildfrage, Wechsel zum Text, zweites Bild, Abbruch, Rückspulen und Folgefrage. Werkzeugtest über isolierte Instanz mit mehrzeiligem, verschachteltem JSON, Bindestrich im Namen und Rechenzeichen im Inhalt getrennt. Bestehende Felder erhalten und nach simuliert verlorener Antwort vor jedem weiteren Versuch unabhängig zurücklesen. Genau eine Wirkung und intakte nächste Runde. Keine produktiven Schreibtests.
4. **Langkontext.** 16k, 64k und 131.072 frische Textpositionen, 131.072 übernommene plus 2.048 neue, dann den realen Verlauf mit neun Bildern und denselben Kontrollfragen zu frühen und späten Informationen. Kalt, laufender Präfix und RAM-Wiederherstellung separat ausweisen. Echte Positionen, Medienfolge, Zählkosten, TTFT ab erstem Versuch, Prefill, Decode, akzeptierte Vorschläge, Runden, Gesamtzeit und bestätigte Antwort erfassen.

Für die Ursachenanalyse dieselbe G64-Engine nativ automatisch und mit erzwungenem Streaming vergleichen. Den Studio-Weg separat mit dem Direktzugriff auf die gleiche Engine messen. Studio „Aus“ ist beim Adapter keine Kontrolle ohne MTP. Modell, Quantisierung, Projektor, MTP, Sampler, Seed, Temperaturzustand und Antwortaufgabe konstant halten. Mindestens drei wechselnde Paare mit Median und Streuung anstreben. Diagnose mit Synchronisation vom normalen Durchsatzlauf trennen. Die Auswahl der Leistungsoptimierungen folgt den Ergebnissen.

## G65 · fester Bestandteil nach dem G64-Feldtest

**Ein Adapter für Original-Gufo, OwnGufo und kompatible experimentelle Builds.** Entsprechend der G64-Auswertung die [Austauschbarkeit der Engine](#engine-separat-aktualisieren) unabhängig vom gemessenen Leistungsengpass umsetzen. Das G64-Testpaket bleibt für den Vergleich unverändert.

### Priorität 0 für Flash Next unter Windows

[Systemstillstand und isolierte Budgetprüfung](FIELD64.md#7-flash-next-systemstillstand). Auf dem betroffenen Rechner keine erneute Flash-Ausführung vor der Absicherung. Der ausgelieferte G64-Stand bleibt unverändert. Ziel ist ein nachvollziehbarer Abbruch, bevor der Prozess den Rechner unter kritischen Speicherdruck setzt.

1. Den beobachteten Stillstand im Prefill mit vorhandenem Log und Windows-Ereignissen abgleichen. Letzten erfolgreichen Prefill-Schritt, Speicherzuwachs je Block und gleichzeitige Checkpoint- oder Bildverarbeitung untersuchen. Beim Wechsel die Freigabe des vorherigen Prozesses prüfen. Keine automatische Wiederholung nach einer Budgetablehnung.
2. Vor dem großen Upload die gemessenen Tensorgrößen, Drafter, Bildprojektor, Sitzungszustand und maximale gleichzeitig aktive Arbeitsbereiche berücksichtigen. Dedizierten Rest, DXGI-Budget, Host-RAM und Commit-Spielraum gesondert prüfen. Zusagen genau einmal anrechnen. Reserve für Desktop und Treiber erhalten. N-Gramm-Tabelle und Host-Checkpoints separat begrenzen.
3. Auch nach erfolgreichem Modellstart vor jedem Prefill-Block und jeder weiteren großen Zuteilung das verbleibende Budget prüfen. Vor einem riskanten Block dessen Breite nur bei nachweislich ausreichender Reserve reduzieren, sonst die Anfrage geordnet abbrechen. Den Übergang zu geteiltem oder verwaltetem Speicher im geschützten Profil explizit kontrollieren. Bei fehlender belastbarer Messung oder zu kleinem Budget früh und mit konkretem Grund abbrechen. Keine stillen Kontextkürzungen. Die Prüfung muss auch bei einem Engine-Wechsel verlässlich sein.
4. Zuerst synthetische Grenzfälle ohne reale Speicherlast prüfen. Dazu zählen das Beispiel mit 6.144 MiB dediziert frei, null Rest, fehlendes DXGI, konkurrierende Belegung, Host-Druck und fehlgeschlagene Zuteilung. Als eigenen Verlauf einen erfolgreichen Start mit anschließendem Einbruch beider Reserven im Prefill nachstellen. Kontrollieren, dass die nächste teure Allokation unterbleibt und der abgebrochene Präfix nicht als vollständig erhalten bleibt. Ablehnung vor dem Upload, Freigabe und ausbleibende Wiederholung prüfen. Erst nach bestandener Absicherung einen begrenzten Hardwaretest planen. Nano und die übrigen Plattformen separat auf Regressionen testen.

### Prioritäten aus den Feldprotokollen

1. **Platzierung sichtbar machen.** Für MTP den echten Bytebedarf, freien HIP- und dedizierten Speicher vor dem Versuch, gewählten und tatsächlich verwendeten Allokator und etwaigen Fallback protokollieren. Vision, Sitzungszustand und temporären Speicher separat erfassen. Windows-Budget und Nutzung während des Decodes stichprobenartig prüfen. Geräteauskunft an Studio und native Messung hinsichtlich des geteilten Anteils vergleichen. Eigene Host-Checkpoints weiter ausweisen.
2. **CPU-Ursache trennen.** Prozesszeit für Prefill und Decode, wirksames Sampling einschließlich Strafen, Auswahl auf Gerät oder Host, kopierte Logit-Zeilen und Bytes, MTP gegen Lookup sowie Synchronisationszeiten differenziert messen. Je Vorschlagsquelle angenommene und vorgeschlagene Tokens sowie Runden zählen. CPU-ms pro Ausgabetoken, Ausgabetokens je Runde und Wiederholungen für dieselbe Aufgabe bei kaltem und warmem Präfix getrennt ausweisen. Diagnosezähler ohne zusätzliche Synchronisation im Normalbetrieb. Die Zeitanteile nicht als additive Wartezeit behandeln. Mit/ohne MTP und mit beiden Samplerprofilen einzeln vergleichen. Keine produktiven Einstellungen ungefragt überschreiben.
3. **Startabbrüche.** Vor dem Abbruch datensparsam Modellfamilie, ausgewähltes Teil, Quantisierung und erlaubte Werte der beiden Schalter erfassen. Herkunft nur bei verfügbarer Evidenz angeben. `--load-mode` und `--lazy-mode` nach Bedeutung und Engine-Fähigkeiten behandeln. Keine still verworfenen expliziten Benutzervorgaben. Qwen4 und Flash Next anhand der Modellmanifeste prüfen. DeepSeek als separates Profil mit eigener Streaming- und Drafterlogik untersuchen. Ohne passende Variante präzise Diagnose erhalten.
4. **Kontext.** Vorzählung, Promptlänge vor und nach Ausrichtung am Live-Verlauf und tatsächlich übernommenen Präfix vergleichen. Für die beobachteten 8.203 gegenüber 8.205 Positionen die Ursache vor einer Korrektur nachweisen.

### Abnahmekriterien für den Engine-Wechsel

1. Bei entladenem Modell nur den vollständigen Ordner `hip/gufo/` einschließlich passender Bibliotheken und Daten austauschen. Studio, Ordnerwahl, Starter und Adapterskripte bleiben unverändert. Auch der Rückwechsel muss funktionieren.
2. Beim Start die tatsächlich geladene Engine und die unterstützten Funktionen erkennen. Im Log die ermittelte Version, den gewählten Zählpfad und verfügbare Diagnosefunktionen ausweisen. Bei unbekannter Revision den Dateihash zur Identifikation verwenden. Keine alte Paketkennung als laufende Engine melden.
3. Wo verfügbar die vorbereiteten Token-IDs des Forks verwenden. Für Original-Gufo einen getesteten Standardpfad für das Rendern und Zählen bereitstellen. Die fehlende Erweiterung allein darf keinen HTTP 502 verursachen. Keine erfundenen IDs oder stillen Nullwerte. Bei tatsächlich inkompatiblen Builds die fehlende Voraussetzung verständlich benennen.
4. Mit demselben Adapter Original und Fork sowie einen experimentellen Build prüfen. Startargumente, Bereitschaft, Modellprofile, Tokenzählung mit und ohne Werkzeuge, Bildchat, Streaming und Abbruch abdecken. Die Zählung mit der nativen Eingabelänge vergleichen. Auf OwnGufo zusätzlich VRAM-Entscheidung und Durchsatzzeile kontrollieren.

### G65 · Leistungsoptimierungen nach dem gemessenen Engpass auswählen

| Befund | Nächster isolierter Versuch | Entscheidungskriterium |
| --- | --- | --- |
| Streaming bleibt aktiv oder RAM wächst stark | DXGI-Erkennung und Reserve prüfen, Cache-Checkpoints und zusätzliche Sitzungsbelegung messen | Keine Auslagerung durch übergroße Grants, keine neuen OOMs |
| Residente Gewichte, hohe CPU-Zeit | Threadzeit für GPU-Warten, Host-Sampling, Verifikation, Promptvorbereitung, Netzwerk und Zählung trennen | Die langsamste belegte Phase gezielt senken |
| Erste Token oder Prefill bremsen | Indexer, Top-k, Masken, Attention, Projektionen, Experten, GDP, MTP-Nachführung und Vision messen. Mehr als 4.096 gleiche Scores und Kausalität mit Referenz prüfen | Weniger Gesamtdauer ohne verlorene Positionen, falsche Bildzuordnung oder Logit-Abweichung |
| Zu wenig Ausgabe je Runde | Native Draftquellen getrennt messen. Feste Breiten 1, 2 und 3 gegen Gufo-Automatik und Zielmodell allein. Erst dann adaptive Kostenregel prüfen | Zeit je korrektem Token sinkt bei unveränderter Abnahme und Rücknahme |
| Hohe Kopierlast im Agentenchat | Vorhandene Chat-Suche gegen kürzere Treffer und separat gegen Verlauf vor den jüngsten 16.384 Positionen messen | Nettozeit inklusive Suche und Zielverifikation sinkt. Keine Verstärkung von Schleifen |
| Verlorene oder fehlerhafte Tool Calls | Rohgenerierung, Parser, Streaming-Deltas, Argumentstruktur, Antwort und persistierten Zustand an synthetischen Fällen vergleichen | Keine stillen Verluste, Doppelwirkung oder fingierte Erfolgsmeldung |

[Messmethodik und frühere Fehlschläge](TRANSFER.md) · [Vergleichsprojekte](STRIX62.md). Unterhalb der Streuung oder bei weniger als etwa fünf Prozent Gewinn kostenintensive Optimierungen zurückstellen. Korrektheitsbehebungen separat bewerten. Kein genereller Austausch von Gufo-Sampler, KV-Cache oder Scheduler.

## Engine separat aktualisieren

G64 verwendet die [Gufo-Basis 131bc866](https://github.com/Griggelor/OwnGufo/tree/131bc8661ccd354501b6108d88219832ca7b773f). Im [Vergleich zum nativen G64-Build](https://github.com/Griggelor/OwnGufo/compare/131bc8661ccd354501b6108d88219832ca7b773f...9886d5d175e40cac27d8c199f3ec2a4427e64595) betreffen die eigenen Engine-Änderungen acht Dateien unter `src` mit 205 hinzugefügten und 24 entfernten Zeilen. Vier Dateien betreffen Nanos Speicherwahl und vier die Chat-Schnittstelle samt Messwerten. Der Adapter einschließlich Windows-Starter umfasst separat fünf Laufzeitquellen mit 1.006 Zeilen. Davon änderten sich [gegenüber G63d](https://github.com/Griggelor/OwnGufo/compare/12a70c87f31dcbce15ba4833fbc2d915b09b9801...69a1409496deb3dab9e664d4dbdc3a378fa2e055) drei Dateien mit 104 hinzugefügten und neun entfernten Zeilen. Tests, Workflows und Doku sind in diesen Angaben ausgeklammert.

- **Kompatibler OwnGufo-Bau.** Die Engine läuft in einem separaten Prozess. Für einen isolierten Vergleich das Modell entladen, den Paketordner kopieren und darin `hip/gufo` als geschlossene Einheit mit EXE, DLLs, Kerneln und Daten ersetzen. Den Starter und `hip/runtime` beibehalten. Die Revision in `hip/runtime/gufo-revision.txt` stammt aus dem Paket. Bei manuellem Austausch bleibt sie ohne Anpassung auf dem alten Stand. Manifest und Prüfsummen gelten nur für das Originalpaket. Für die reguläre Auslieferung gilt [BUILD.md](BUILD.md).
- **Original-Gufo.** Der [G64-Adapter](bridge.py) fordert `/apply-template?studio_tokens=1` an. Der [geprüfte Originalstand](https://github.com/Griggelor/OwnGufo/blob/131bc8661ccd354501b6108d88219832ca7b773f/src/serving/api/openai_chat.cpp) lieferte vor dem G64-Patch nur den Prompt. Fehlen die Token-IDs bei einer HTTP-200-Antwort, meldet der Adapter HTTP 502 mit `invalid_template`. [Der isolierte Vertragstest](test_bridge.py) bestätigt diesen Fall. Ein erfolgreicher Start allein reicht nicht. Eigene Speicherregel und native Kurzzeile sind ebenfalls an den Engine-Bau gebunden. `Gufo-Direct.exe` umgeht die HTTP-Übersetzung. Kompatible Startargumente und Laufzeitdateien bleiben dafür Voraussetzung.
- **Geplant für G65.** Die [Abnahmekriterien für den Engine-Wechsel](#abnahmekriterien-für-den-engine-wechsel) gelten nach dem G64-Feldtest. Eine separate Auslieferung des Engine-Ordners mit Revisions- und Hashangaben bleibt eine Option.

## Weitere Modelle und Upstream

Flash Next erst nach der Absicherung als zweite Kontrolle mit gleicher Quantisierung, MTP und DFlash2 einzeln. G64 enthält bereits die Gufo-Änderungen [#2343](https://github.com/gufo-org/gufo/pull/2343) zum DFlash2-Ring und [#2344](https://github.com/gufo-org/gufo/pull/2344) zur CLI. Bei künftigen Synchronisierungen Help-Ausgabe und Startargumente erneut testen. Qwen4 anschließend über die [vorhandenen Profile](README.md) prüfen. Muse bleibt zurückgestellt. EXL3 und GGUF getrennt beurteilen.

Für Upstream kleine eigenständige Patches gegen den dann aktuellen Gufo-Stand vorbereiten. Zuerst die Windows-Speicherentscheidung mit reproduzierbarem Vorher/Nachher und Tests für knappen Speicher. Studio-Speziallogik separat halten. Diffs, Lizenzen und Regressionen prüfen. Erst nach fachlicher Freigabe und explizitem Auftrag veröffentlichen.
