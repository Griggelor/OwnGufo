# Strix Halo · Vergleich für Test62 vom 22.12.2026

> Historischer Stand vom 22.12.2026. [Aktueller Einstieg](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/README.md) · [Status](STATUS.md) · [Roadmap](ROADMAP.md).

[Eigene Messungen](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md) · [Roadmap](ROADMAP.md) · [Bisherige Recherche](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/STRIX60.md)

**Externe Projektangaben, lokal nicht reproduziert.** Mehrere Projekte melden deutlich höhere Werte. Die größte offene Frage ist die Verarbeitung langer Nano-Kontexte. Für Muse ist zunächst zu klären, wie stark die Antwortart die DFlash2-Treffer begrenzt. Bei Flash Next fehlt ein externer Lauf mit identischem Bildverlauf. Verlinkte Projektseiten können später aktualisiert werden.

## Was Test62 aus den Referenzen übernimmt

Die folgenden Angaben beziehen sich auf die am 22.12.2026 sichtbaren Projektstände. Es handelt sich um eigenständige Implementierungen und abgeleitete Gegenproben. Kein externer Kernel wurde unverändert eingebaut.

| Fundstelle | Verfahren | Konsequenz für Rulith |
| --- | --- | --- |
| [Gufo #2240](https://github.com/gufo-org/gufo/pull/2240) und [#2244](https://github.com/gufo-org/gufo/pull/2244) | Exakte untere Schranke, alle relevanten Schlüssel prüfen, nur verbleibende Kandidaten materialisieren. Für kurze Decode-Batches beweist Gufo ausreichende Kapazität für jede Teilliste. | Im Test62-Radixpfad liegt die Schranke noch hinter der Score-Berechnung. Der reguläre Versuch bleibt asynchron. Ein eigener Kontrollmodus vergleicht geordnete IDs. Der wichtige nächste Schritt wäre die Auswahl direkt beim Scoring. |
| [Gufo #2246](https://github.com/gufo-org/gufo/pull/2246) | Mehrere WMMA-Kacheln pro Arbeitseinheit und mehr unabhängige Gruppen, um Daten wiederzuverwenden und am Ende eines Auftrags mehr Recheneinheiten auszulasten. | Die neue Aufteilung trennt Indexer und Attention. Die konkrete WMMA-Kachel ist nicht portiert. Graphgröße, Registerdruck, Speicher und Gesamtzeit entscheiden über die nächste Änderung. |
| [Gufo #2236](https://github.com/gufo-org/gufo/pull/2236) und [#2243](https://github.com/gufo-org/gufo/pull/2243) | Eingaben über mehrere Zeilen wiederverwenden, Skalen bei passender Verteilung verlustfrei verdichten. | Bei hoher MoE-Zeit zuerst vorhandene MXFP4-Formate und Skalenverteilung prüfen. Der Direct-Read-Pfad bleibt erhalten. Ohne verlustfreien Rückweg und Speichermessung kein Umpacken. |
| [Gufo #2248](https://github.com/gufo-org/gufo/pull/2248) | Vier Zeilen als lineare oder verzweigte MTP-Verifikation. Im ausgewiesenen Greedy-Test mit 2.048 Eingaben etwa 3–4 % Zugewinn, der separate Kurzbenchmark mit Lookup bleibt fast gleich. | Bei den gesampelten Studio-Sitzungen zuerst echte Kosten pro akzeptiertem Token und Slot-Limits kontrollieren. Für Verzweigungen wären außerdem korrekte Zustände von Rekurrenz, KV, Grammatik und Sampler pro Elternzeile nachzuweisen. |
| [Loom Nano](https://huggingface.co/loom-fun/NemoChonk-Nano-95B-A7B-Preview-loom) | Eigene Langkontextmessungen und Mehrfachaufrufe mit Werkzeughistorie. | Separate Kalt- und Folgemessung, zehn vorherige Werkzeugrunden, verschiedene Serialisierungen und tatsächliches Rücklesen im isolierten Dienst prüfen. |
| [Unsloth Studio #24800](https://github.com/unslothai/unsloth/pull/24800) | Ausstehende parallele Aufrufe für die Platzschätzung gemeinsam darstellen. | Alter und gruppierter Aufbau gegen den echten Testserver. Route und Ablehnungsgrund erfassen. Weder den installierten Client ändern noch echte Assistant-Nachrichten still umschreiben. |

**Einordnung des Leistungsziels.** Loom meldet im 128K-Profil 2.571,6 PP und 71,5 TG. Bei Gufo stehen bei Tiefe 131.072 für gemischte Daten mit MTP 1.873,94 PP und 59,27 TG. Die dortige PP-Messung umfasst 2.048 neue Tokens. Beide Berichte begründen die Priorität für Nano. Die Übertragbarkeit auf Windows, MXFP4, die vorhandene Bildhistorie und die reale Aufgabenqualität bleibt offen. Der größte Unterschied zum aktuellen Rulith-Versuch ist das Vermeiden der großen Zwischenergebnisse im Indexer. Ein schnellerer Top-k-Schritt allein kann diese Einsparung nicht erreichen.

## Wie die Zahlen zu lesen sind

- Ein Kaltlauf mit 126.247 neuen Positionen umfasst den Aufbau des gesamten Kontexts. Ein Benchmark mit 131.072 bereits vorhandenen Positionen plus 2.048 neuen misst einen anderen Arbeitsabschnitt. Die Kapazität eines Slots ist wiederum keine Angabe zur verarbeiteten Promptlänge.
- PP steht für Promptverarbeitung, TG für Generierung, jeweils in Tokens pro Sekunde. Ein Nutzer, mehrere gleichzeitige Anfragen und die Summe über Nutzer getrennt bewerten. Texte mit langen Wiederholungen begünstigen Kopien und Spekulation.
- Test61 verwendet Windows/HIP, einen Slot, Sampling und echte Chats. Für keinen der folgenden Werte liegen identische Prompts, Quantisierung, Caches, Sampler, Leistungsgrenzen und Qualitätsprüfungen in Kombination vor. Aus den Abständen lässt sich kein lokaler Beschleunigungsfaktor ableiten.

## Nano

| Quelle und Bedingungen | PP | TG | Nutzen für den Vergleich |
| --- | ---: | ---: | --- |
| [Test61](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md), MXFP4, integriertes MTP, 124.271 frisch + 2.048 vorhanden | 657,62 | 35,56 | Zweite Antwort mit 393 Ausgaben. Über vier Antworten 33,27 TG. |
| [Loom, Modellkarte](https://huggingface.co/loom-fun/NemoChonk-Nano-95B-A7B-Preview-loom), `chat-1m`, 128K / 256K, Median aus drei Durchläufen | 2.571,6 / 2.381,1 | 71,5 / 68,6 | 8060S, Ubuntu 24.04, 123 W, aktives Warten, elastische Speicherbelegung, UD-Q4_K_XL. Eigenes Paket mit Q8_0-MTP. Genaue Konfiguration pro Langkontextzeile vor einer Nachmessung prüfen. |
| [Gufo](https://gufo.blog/benchmarks/nemochonk-nano), gemischter Text, MTP bei Tiefe 131.072 | 1.873,94 | 59,27 | 2.048 neue Eingabetokens, 128 Ausgaben, ein Nutzer. Ohne Drafter 36,09 TG bei dieser Tiefe. |
| [Strata 0.2.36](https://github.com/Niko1221/Strata/releases/tag/v0.2.36), Ultra / Compact | 801,2 / 699,3 | 53,1 / 55,8 | Windows 11 HIP UMA, ein Chat, greedy, S8_K, DMTP-5. PP bei 32K, Slotkapazität 128K. Ohne DMTP 31,70 / 34,05 TG. |
| [Rulith 0.10.0](https://github.com/rulith-dev/rulith-inference/blob/4b745dfd5561c013fd9359bc6f1fa624a79342cf/docs/results.md), MXFP4-Q8_0 | 1.412–1.432 | 33,5 / 49 | `llama-bench` mit PP 2.048 und TG 128 ohne Draftkopf. 49 im separaten Serverversuch mit Kopf. Keine 128K-Messung. |

Loom berichtet zusätzlich 87,1 TG im gesampelten Test mit vier Werkzeugdefinitionen gegenüber 34,0 für llama.cpp ROCm. Das ist eine Geschwindigkeit, keine Quote erfolgreicher Schreibvorgänge. Die Vergleichsmethodik nennt für die Einzelnutzer-Tests eigene Draft-Tiefen von sieben und drei. Die getrennte Vier-Nutzer-Messung ist für Studio mit einem Slot ungeeignet.

Der Changelog derselben Modellkarte nennt zwei relevante Fehlerklassen. Erstens muss die Vorlage auch bei langen Argumenten, mehreren Aufrufen und leerem, fehlendem oder `null`-Inhalt die Werkzeughistorie vollständig darstellen. Zweitens können geteilte UTF-8-Sequenzen und offene Thinking-Blöcke den Streaming-Parser treffen. Als Regressionen mit künstlichen Argumenten um 53 Byte, 2 und 20 KB prüfen. Ein Aufruf im Thinking darf durch eine Testanpassung keine ungewollte Ausführung auslösen. Diese Hinweise beweisen keine entsprechende Ursache in Test61.

## Flash Next

| Quelle und Bedingungen | PP | TG | Unterschied zum Testchat |
| --- | ---: | ---: | --- |
| [Test61](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md), EXL3 4,05 Bit, 126.247 neue Positionen | 969,49 | 29,46 | PP des ersten Auftrags mit neun Bildern, TG über alle zehn Anfragen mit Bildhistorie. |
| [Talus 0.1.3 und Strata](https://github.com/tomasreminek/strix-halo), 126,6K | 1.271 | 42,9 | Nahe Kontextlänge, modifiziertes UD-IQ4_XS, INT8-KV und eigener MTP-Kopf. Vision über separates Frontend möglich. Derselbe Bildanteil ist nicht belegt. |
| [Halogen 0.16.3, gleiche Messreihe](https://github.com/tomasreminek/strix-halo), ca. 126K | 1.702 | 34,98 | UD-IQ4_XS, nativer MTP-Kopf. Hoher PP und hoher TG fallen hier auf verschiedene Engines. |
| [Gufo Q4, MTP / DFlash2](https://github.com/gufo-org/gufo/blob/main/docs/internal/models/qwen3.8-flash-next/BENCHMARKS.md), Tiefe 131.072 | 1.481,19 / 1.651,18 | 39,87 / 49,44 | Rund 2.048 neue Tokens und 128 Ausgaben. PP laut Tabellendefinition als Bestwert, TG für gemischten Text. 156,00 TG mit DFlash2 betreffen wiederholten Text. |
| [Rulith 0.6.8](https://github.com/rulith-dev/rulith-inference/blob/4b745dfd5561c013fd9359bc6f1fa624a79342cf/docs/results.md), EXL3 4,05 Bit | 1.340 | 46 | 86K Text, greedy, Bildverarbeitung aus, acht Slots konfiguriert, MTP 3, F16-KV. |

Zuerst den identischen 126K-Verlauf mit derselben Engine und separater Textkontrolle messen. Bei den Bildern sind ein residenter inaktiver Drafter, der Medienwechsel und die Bildverarbeitung selbst verschiedene Kosten. Die Zahlen von Gufo liefern keine Begründung, die Schutzbedingung für DFlash2 im Bildpfad zu entfernen.

## Muse Glimmer 1.5

| Quelle | Prosa TG | Code TG | Weitere Angaben |
| --- | ---: | ---: | --- |
| [Test61](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md), kurzer Chat, genaue Inhaltsart unbestimmt | – | – | Erste Antwort 14,32, drei zusammen 15,79. 475,87 PP bei 8.872 Positionen. |
| [Muse-Gufo-Erweiterung](https://github.com/franzmoca/muse-glimmer-gufo-extension/blob/main/docs/models/muse-glimmer-1.5-30b/BENCHMARKS.md), 19.12., `59699ad02` | 26,5 | 66,2 | Mathematik 56,5. Meta INT4 Safetensors, DFlash2, Temperatur 0,8. Je ein Prompt und 400 Ausgaben. Ohne Draft in dieser Tabelle 15,2. |
| [llama.cpp ROCm in derselben Untersuchung](https://github.com/franzmoca/muse-glimmer-gufo-extension/blob/main/docs/models/muse-glimmer-1.5-30b/BENCHMARKS.md), `e922afc6e` | 15–24 | 39,7–49,6 | Meta INT4 GGUF mit Drafter. Andere Eingaben. |
| [Rulith 0.10.0](https://github.com/rulith-dev/rulith-inference/blob/4b745dfd5561c013fd9359bc6f1fa624a79342cf/docs/results.md), offizielles INT4-Q4_K | 45 | 36 | Einzelner Werkzeugaufruf 80. Separat PP 2.048 mit 560–597, TG 128 mit 13,5 ohne Drafter. |

Ein kurzer Alltagschat kann mit einer Codefortsetzung kaum verglichen werden. Für Muse zuerst gleiche Ausgangszustände, Zielmodell allein und DFlash2 auf vier getrennten Aufgaben messen. Neben Trefferquote und Zeit auch Anzahl der nötigen Korrekturen und Korrektheit erfassen.

## Technische Spuren und Entscheidung

| Spur | Externer Befund | Konsequenz für Test62 |
| --- | --- | --- |
| [Gufo #2240](https://github.com/gufo-org/gufo/pull/2240) und [#2246](https://github.com/gufo-org/gufo/pull/2246) | Exakte Auswahl über Schwellen und weniger Speicherverkehr im Nano-Indexer. #2240 meldet +3,2 % PP bei 256K. #2246 meldet −17,5 % Zeit eines Kernels bei 128K, +4,1 % PP bei 512K. | Das Wachstum der eigenen Zeiten mit der Kontexttiefe untersuchen. Zielpfad und Top-k-Indizes bei Grenzfällen prüfen. Nur bei relevantem gemessenem Anteil einen isolierten Prototyp versuchen. |
| [Gufo #2244](https://github.com/gufo-org/gufo/pull/2244) und [#2248](https://github.com/gufo-org/gufo/pull/2248) | Gefilterte Indexauswahl für Decode und Verifikation ab 64K bei höchstens acht Zeilen. Separate Optimierung von vier Verifikationszeilen bei greedy MTP mit +3,2 bis +4,1 % im `spec_check`. | Ein- und Mehrzeilenprüfung getrennt profilieren. Die Einsparungen aus einzelnen Experimenten lassen sich nicht addieren. |
| [Gufo #2290](https://github.com/gufo-org/gufo/pull/2290) | Der größere Zugewinn entfällt auf Qwen4. Bei Flash Next über sechs Prompts nur +0,35 % MTP und +0,12 % direkt. | Kein priorisierter Port für Flash Next. |
| [Gufo #2295](https://github.com/gufo-org/gufo/pull/2295) | Nach breitem Nano-Prefill rund 9,5 GiB temporären Speicher freigegeben. Kein klarer Geschwindigkeitsgewinn. | Spitzenbelegung und verbleibende Belegung getrennt messen. Kein vergleichbarer Speicherverlust in Rulith belegt. |

Das kurzfristig wertvollste Ergebnis wäre ein reproduzierbarer Vergleich mit denselben Gewichten, demselben Sampler und derselben Aufgabe. Ein zweiter, separat ausgewiesener Versuch kann andere Gewichtsformate und passende MTP-Köpfe testen. Die vorhandenen Formate, Studio-Integration, VRAM-Prüfung und Schutzmaßnahmen bleiben der Ausgangspunkt. Keine Übernahme fremder Implementierungen oder automatischen Profilwechsel aus diesen Angaben.
