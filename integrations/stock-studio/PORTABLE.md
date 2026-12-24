# Windows-Pakete für Studio

Die historische [G64-Windows-Pipeline](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio) erzeugt das vollständige ZIP für Windows x64. Erst nach bestandener Archivprüfung wird der jeweilige Download hier festgehalten. [Installationsanleitung](README.md).

## G65 · getrennte Lieferung vom 24.12.2026

**Empfehlung nach dem [Nano-Feldvergleich](FIELD65.md).** Den G65-Ordner `Adapter/` behalten. Für die Radeon 8060S den Server beenden und den vollständigen Nachbarordner `gufo/` durch das entpackte [Originalarchiv 0.44.0 für Windows x64](https://github.com/gufo-org/gufo/releases/download/v0.44.0/gufo-v0.44.0-windows-x86_64.zip) ersetzen. SHA-256 des ZIPs `36ee1a76cc6a70cbde8e1ea41032901c100d9664d5b5d91f253a23b87e8a4d3f`. Keine DLLs mischen. Im Startlog `event=engine_contract version=0.44.0` prüfen. GPU-Layer Auto oder `-1`, kein `--no-mmap`. Diese Kombination hat einen kurzen Chat bestanden. Die Langkontext-Abnahme steht aus.

Das ausgelieferte Vollpaket `OwnGufo-G65-Gufo-0.45.0-Windows-x64.zip` hat 143.709.816 Bytes und SHA-256 `7e00c79766c18ca47291470d4bb7b295eed3d062064914e17ff1aa4aff651188`. Es verbindet den [geprüften Windows-Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/artifacts/17803192676) mit der [Original-Engine 0.45.0](https://github.com/gufo-org/gufo/releases/tag/v0.45.0). Das Vollpaket wurde separat bereitgestellt. Mit den beiden folgenden Eingängen lässt sich derselbe Ordnerinhalt herstellen.

| Eingang | SHA-256 des inneren bzw. veröffentlichten ZIPs | Ziel |
| --- | --- | --- |
| [OwnGufo-Adapter-G65.zip](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/artifacts/17803192676) | `3e2e78ee1a99d6a1c7d67f88f2db4eaf7fd8470a36ff1491588d3c1965a4c1a6` | `Adapter/` aus dem inneren Archiv übernehmen |
| [gufo-v0.45.0-windows-x86_64.zip](https://github.com/gufo-org/gufo/releases/download/v0.45.0/gufo-v0.45.0-windows-x86_64.zip) | `1d8f2193460ba5c84a8084939678a6407b8c58aff5b09f45ad4773dcd93ebcec` | Vollständig nach `gufo/` entpacken |

Alle 49 Adapterdateien und 368 Gufo-Dateien sind bytegleich mit den Eingängen. Das gemeinsame Manifest ersetzt das reine Adaptermanifest. Der GitHub-Download des Adapters enthält eine weitere ZIP-Ebene. Der SHA-256 des äußeren Actions-Archivs ist `b7ecb3cda9102c5f824da9bb441e6f37a76dbc7390e6ee87074173b95106d033`. Das Artefakt ist laut GitHub bis 23.01.2027 vorgesehen. Ein frischer [Build](BUILD.md) ist jederzeit aus dem Quellstand möglich.

Im Vollpaket direkt `Adapter` als Studio-Ordner wählen. Für einen späteren Enginewechsel nur das vollständige Verzeichnis `gufo` ersetzen, die EXE liegt direkt darunter. Für einen Vergleich mit der eigenen Engine G64 aus `hip/gufo` übernehmen. Auf diesem Rechner Flash Next weiterhin pausieren. Das Manifest beschreibt nur den Auslieferungszustand. [Anleitung und Grenzen](README.md) · [Prüfstatus](STATUS.md)

## G64 · Rückweg für die Radeon 8060S

**[OwnGufo-Studio-G64 herunterladen](https://github.com/Griggelor/OwnGufo/actions/runs/51092380394/artifacts/17561816385)** · [Windows-Paketbau](https://github.com/Griggelor/OwnGufo/actions/runs/51092380394) · [Nativer Bau](https://github.com/Griggelor/OwnGufo/actions/runs/51078662506) · [Gerätetest](G64.md) · [Prüfstatus](STATUS.md)

22.12.2026 · Das Paket enthält die neue eigene Engine, die Starter, das eingebettete Python, die vier Adaptermodule und alle Laufzeitbibliotheken. Zum Download der Actions-Artefakte bei GitHub anmelden. Das aktuelle Archiv ist laut GitHub bis zum 21.01.2027 vorgesehen. Nach Ablauf aus dem [Fork neu bauen](BUILD.md). Keine Gewichte enthalten.

1. Modell entladen, beide ZIP-Ebenen in einen neuen Ordner entpacken und in unverändertem Studio dessen `hip` als benutzerdefinierten llama.cpp-Ordner auswählen. G63d unverändert als Rückweg behalten. Alte und neue Laufzeitdateien getrennt lassen.
2. Nano UD-Q4_K_XL, Q8_0-MTP, BF16-Projektor, ein Slot, 262.144 Kontextpositionen und Spekulation Auto. [Detaillierte Einrichtung](README.md).
3. Zuerst den identischen Kurzchat testen. `event=expert_placement`, `event=studio_speed` und `event=studio_cpu` im Protokoll suchen. Der [erste G64-Feldtest](FIELD64.md) bestätigt den residenten Pfad für Nano. Die Prüfung weiterer Modelle ist noch offen.

| Datei | Bytes | SHA-256 |
| --- | ---: | --- |
| Actions-Download | 143505894 | `e3d4c5b7a32b52419ea21e7483f8922fc03278f665afab757e2a561bd38f9a89` |
| `Gufo-Studio-G64-Windows-x64.zip` | 143505718 | `fcf7335263f47ec20d6e1569f4e2a197a8b2005e179b60a574baa5c0c47b5871` |
| `hip/gufo/gufo.exe` | 42231808 | `bf2a359093c3db5b4d6256697fcc03270db9202610b28eabe767d879e48e790b` |

[Engine 9886d5d1](https://github.com/Griggelor/OwnGufo/tree/9886d5d175e40cac27d8c199f3ec2a4427e64595) · [Paket und Starter 69a14094](https://github.com/Griggelor/OwnGufo/tree/69a1409496deb3dab9e664d4dbdc3a378fa2e055/integrations/stock-studio) · [Eingang und Digests](engine64.json)

396 Dateien inklusive Manifest, davon 39 DLLs. Beide ZIP-Ebenen und alle 395 Manifest-Einträge nach dem Download geprüft. Die ausgelieferte EXE stimmt bytegenau mit dem nativen Build überein. Für reine Skriptänderungen ist dieses Vollpaket die [Bezugsrevision](adapter-base.txt). Das spätere kleine ZIP enthält nur die gegenüber dieser Basis geänderten Dateien unter `hip/runtime`.

## G63d · Referenz und Rückweg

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
