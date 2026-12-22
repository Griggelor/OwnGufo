# OwnGufo · Stand 22.12.2026

[Bedienung](README.md) · [Pakete](PORTABLE.md) · [Roadmap](ROADMAP.md) · [Bau](BUILD.md)

- **PASS** für die [erste Windows-Prüfung im Fork](https://github.com/Griggelor/OwnGufo/actions/runs/51072404509). Studio und der Hauptzweig bleiben unverändert.
- **FAIL im Feld mit G63c.** Die automatische Spekulationsvorgabe wurde korrekt verarbeitet. Gufo erreichte den Loader mit Nano, MTP und 262.144 Positionen. Der Projektor `mmproj-F16.gguf` scheiterte am ersten Query-Gewicht. Der alte Adapter gab BF16 aus, ohne den Tensor zu prüfen. Exitcode 1 vor der ersten Inferenz.
- **PASS lokal mit G63d.** 26 Tests bestanden. Eine Windows-Prüfung bleibt dem Runner vorbehalten. Modellordner mit F16 und BF16 sowie defekte, fehlende, umbenannte und mehrdeutige Projektoren geprüft. 345 Dateien der Referenz-Engine und Lizenzunterlagen mit G63c verglichen.
- **NOT_RUN** für Modellstart, Vision, Geschwindigkeit und Werkzeugwirkung auf der 8060S mit G63d.
