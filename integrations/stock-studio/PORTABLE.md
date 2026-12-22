# Windows-Pakete für Studio

Die [Windows-Pipeline](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio) erzeugt das vollständige ZIP für Windows x64. Erst nach bestandener Archivprüfung wird der jeweilige Download hier festgehalten. [Installationsanleitung](README.md).

## G63d · empfohlen für Studio

**[OwnGufo-Studio-G63d herunterladen](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578/artifacts/17551434506)** · [Windows-Prüflauf](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578) · [Quellstand](https://github.com/Griggelor/OwnGufo/tree/12a70c87f31dcbce15ba4833fbc2d915b09b9801/integrations/stock-studio) · [Teststand](STATUS.md)

22.12.2026 · Beide Archivebenen vollständig in einen neuen Ordner entpacken. In Studio `hip` als benutzerdefinierten llama.cpp-Ordner wählen. Spekulative Dekodierung auf Auto lassen. Für Nano den passenden BF16-Projektor lokal bereithalten. **Keine Dateien aus Rulith oder einem früheren Paket hinzukopieren.**

| ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| Actions-Download | 143480846 | `cb2993f1ac49c61e60f6d9fd5d5001e13c5ae2dd9df570b034d402c4b90ce0ed` |
| `Gufo-Studio-G63d-Windows-x64.zip` | 143480668 | `9ed48e91ed8800571c30adbe89d1eaf2c987b84d0de4ab23de678241540df15c` |

Die Paketprüfung ergab 396 Dateien einschließlich Manifest, davon 39 DLLs. Gufo `0c2b935` enthält den Nano-Langkontext-Fix. Die Binärdatei und der gesamte Ordner `hip/gufo` sind identisch zu G63c. Die Starter wurden neu kompiliert. Das Actions-Artefakt ist für 30 Tage vorgesehen.

## Frühe Vergleichsstände

Die folgenden Artefakte wurden vor dem Umzug gebaut. G63 und G63b können an `--spec-default` scheitern. G63c kann den F16-Projektor an Gufo weiterreichen. Frühere Actions-Artefakte laufen ab. [Prüfprotokoll](G63.md).

[G63c · Korrektur des automatischen Spekulationsschalters](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51070844816/artifacts/17551822411) · [Prüflauf](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51070844816)

[G63b · bisheriger Vergleich mit korrigiertem Nano-Langkontext](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51066154916/artifacts/17550881801) · [Nachweis](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51066154916) · Gufo-Windows-Prüfbau `0c2b935` vom 22.12.2026. Über denselben Ordnerwähler wie G63 starten. Keine Dateien der Pakete mischen.

[G63 mit Gufo v0.44.0](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51065394016/artifacts/17549701900) · [Prüfprotokoll](G63.md) · [Git-Export mit vollständiger Historie](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51065394016/artifacts/17549437264)

Beide ZIP-Ebenen in ein eigenes Verzeichnis entpacken. In Studio den bestehenden benutzerdefinierten llama.cpp-Ordner auf `hip` stellen. `hip/gufo` und `hip/runtime` müssen darunter bleiben. Für den optionalen Direktvergleich gibt es `hip/Gufo-Direct.exe`. Vor dem Wechsel das geladene Modell entladen.

| Datei im Actions-Archiv | Bytes | SHA-256 |
|---|---:|---|
| `Gufo-Studio-G63c-Windows-x64.zip` | 143476058 | `b84572f1c2e1eb2809fd7fe26c434170213a4520a2f7b1e4c5c2c35663064efa` |
| `Gufo-Studio-G63b-Windows-x64.zip` | 143474135 | `6972e1961acd08c09729e33215aba4db3030b1541ef2912dcfcfc0c36cd41dff` |
| `Gufo-Studio-G63-Windows-x64.zip` | 390958214 | `36b5933cdfe6b887cea52553864753644832e6f441c23af9e37c7632b2a6a525` |

Der Vergleichsstand v0.44.0 enthält [#2331](https://github.com/gufo-org/gufo/pull/2331) noch nicht. Für die Abnahme langer Nano-MTP-Verläufe den separaten korrigierten Stand verwenden.
