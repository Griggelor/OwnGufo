# OwnGufo · Stand 22.12.2026

[Bedienung](README.md) · [Pakete](PORTABLE.md) · [Roadmap](ROADMAP.md) · [Bau](BUILD.md)

- **PASS** für die [erste Windows-Prüfung im Fork](https://github.com/Griggelor/OwnGufo/actions/runs/51072404509). Studio und der Hauptzweig bleiben unverändert.
- **FAIL im Feld mit G63c.** Die automatische Spekulationsvorgabe wurde korrekt verarbeitet. Gufo erreichte den Loader mit Nano, MTP und 262.144 Positionen. Der Projektor `mmproj-F16.gguf` scheiterte am ersten Query-Gewicht. Der alte Adapter gab BF16 aus, ohne den Tensor zu prüfen. Exitcode 1 vor der ersten Inferenz.
- **PASS lokal mit G63d.** 26 Tests bestanden. Eine Windows-Prüfung lief ausschließlich auf dem Runner. Modellordner mit F16 und BF16 sowie defekte, fehlende, umbenannte und mehrdeutige Projektoren geprüft. 345 Dateien der Referenz-Engine und Lizenzunterlagen mit G63c verglichen.
- **PASS für [G63d unter Windows](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578).** 27 Tests, neun weitere Prüfungen mit gepackten Startern und simuliertem Modellserver, fünf separate MCP-Szenarien und die echte Gufo-CLI. Nach erneutem Download [beide ZIP-Digests](PORTABLE.md), 395 Manifest-Einträge, isolierte Studio-Ordnerwahl und zwölf Startargument-Kombinationen bestätigt. Die Modell- und HTTP-Tests bestanden lokal auch mit den ausgelieferten Python-Modulen.
- **NOT_RUN** für den alternativen vollständigen HIP-Quellbau im Fork. Der geprüfte Paketbau verwendete absichtlich die Referenz-Engine von G63c. Der native Ersatzweg steht in [BUILD.md](BUILD.md).
- **NOT_RUN** für Modellstart, Vision, Geschwindigkeit und Werkzeugwirkung auf der 8060S mit G63d.

## Ursache und Korrektur

Gufo prüft in [Nano Vision](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/vision/nemochonk_vision_encoder.hip#L700-L755) für `v.blk.0.attn_q.weight` die Form 2048 × 2048, BF16 und gültige Daten. Auch ein fehlender oder falsch dimensionierter Tensor ergibt dieselbe Fehlermeldung. Der Dateiname F16 ist ein starker Hinweis. Die Originaldatei lag für eine direkte Untersuchung nicht vor. Die von G63c ausgegebene Bezeichnung BF16 war fest einprogrammiert. Der native Start hatte den expliziten Projektor aus der Kommandozeile verwendet.

[vision.py](vision.py) liest die begrenzte GGUF-Tabelle, prüft den ersten Query-Tensor und protokolliert die getroffene Auswahl. Für [Qwen](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/families/qwen/vision/encoder.hip#L484-L512) ist der kombinierte QKV-Tensor mit 1152 × 3456 maßgeblich. Eine automatische Ersetzung findet nur im Studio-Modus und bei einer F16-Standarddatei im ausgewählten Modellverzeichnis statt. Die Gewichte bleiben unverändert. Gufo prüft das vollständige Modell. Der direkte Modus, alternative Pfade und gültige BF16-Dateien bleiben erhalten.

## Speicherentscheidung

Beim Laden meldete der Prozess 89,52 GiB freie dedizierte GPU-Kapazität bei 95,83 GiB insgesamt und rund 18,24 GiB verfügbaren Host-RAM. Der [Nano-Lader](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/nemochonk_engine.cpp#L847-L865) verglich 61.919 MiB für Gewichte, MTP, weitere Belegung und Reserve mit 19.123 MiB aus `HostAvailableBytes()`. Damit wurde automatisches Experten-Streaming gewählt. 6.506 MiB bezeichnen die dauerhaft geladenen Gewichte außerhalb der gestreamten Experten.

Der [Expertenspeicher](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/runtime/hip/expert_stream/store.cpp#L1228-L1243) prüft die dedizierte Kapazität getrennt für den Cache. Die hohe freie GPU-Kapazität und die Entscheidung für Streaming können deshalb gleichzeitig auftreten. [Gufo dokumentiert](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/docs/models/nemochonk-nano.md#L45-L55) langsamere kalte Anfragen und höchstens 4.096 Promptpositionen pro Durchgang bei Streaming. Der konkrete Lauf endete vor dem Prefill. Ein Durchsatzverlust wurde hier nicht gemessen. `--expert-cache-bytes` würde das Streaming erzwingen. Es wird kein fiktiver RAM-Wert an Gufo gemeldet. Die [Roadmap](ROADMAP.md) trennt diese Untersuchung vom Startfix.

## Verlauf und Quellen

[Integration und Chronik bis G63c](G63.md) · [Vorstudie](GUFO_STUDIO.md) · [Lemonade-Messreihen](FIELD62.md) · [Externe Benchmarks und Optimierungskandidaten](STRIX62.md)
