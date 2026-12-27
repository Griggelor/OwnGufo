# Labor 84 · Doppelte Indexbewertungen im langen Prefill

27.12.2026, 21.51 Uhr MEZ. Vergleich mit [G81R2](../lab83/upstream.md). **Die Stichprobe weiterverwenden** ist der aussichtsreichste neue Versuch. Er erreicht auch gefilterte Gruppen ohne Überlauf. Der Effekt auf die Dauer der kalten Bildanfrage ist offen.

## Herkunft und Übertrag

Das bei Crucible integrierte [Crucible #440](https://github.com/jaedync/crucible-strix-halo/pull/440) meldet auf der 8060S für 131.081 frische Positionen 2.824,8 → 2.909,2 Token/s. Die 2,99 % umfassen mehrere Änderungen. Bei vollständig vorliegenden Schlüsseln [startet Crucible im jüngsten geeigneten Fenster](https://github.com/jaedync/crucible-strix-halo/blob/d0c65b384ab7c5b1d6ebac47074be86338354bbb/engine/model/nemochonk/kernels/native_select_stream.h#L933-L972), behält die Auswahl und filtert die übrigen Fenster dagegen. Der Start hängt von der Sichtbarkeit der ersten Abfrage ab.

Gufo berechnet erst eine [Stichprobe](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_kernels.hip#L1354-L1442) und danach im [Filter](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_kernels.hip#L1564-L1728) die Scores derselben Schlüssel erneut. Der [eigene Versuch](reuse.py) behält Stichprobe, 20-Bit-Schwelle und Split-Zuordnung bei. Die ersten 4.096 Schlüssel und die letzten 4.096 vor `E = floor(pos0 / 16) × 16` sind zusammenhängend. Davon lassen sich acht erste und sieben oder acht letzte **vollständige** 512er-Blöcke übernehmen. Acht letzte Blöcke passen genau für `pos0 % 512 < 16`. Der mittlere Teil der Stichprobe bleibt im Scan. Der Abstand der dort verteilten Kacheln erlaubt kein Auslassen ganzer Blöcke.

## Unabhängige Gegenrechnung

[reuse_budget.py](reuse_budget.py) aus dem Studio-Ordner mit `python3 -I -B lab84/reuse_budget.py` ausführen. Für abweichende Gruppen z. B. `--group 129967 130000 33 --bytes 17362816`. Ohne Byteangabe gelten 256 MiB. Mit wiederholtem `--pass START ZEILEN` lassen sich bekannte, zusammenhängende Passfolgen prüfen. Eine Summe über mehrere Passbreiten bestimmt diese Folge nicht eindeutig.

| Start inklusive | Ende exklusiv | Zeilen | Plätze je Split | Abstand in float | Eingesparte Bewertungen |
|---:|---:|---:|---:|---:|---:|
| 65.024 | 65.536 | 512 | 4.095 | 131.040 | 4.194.304 |
| 129.967 | 130.000 | 33 | 4.095 | 131.040 | 253.440 |
| 129.536 | 130.000 | 464 | 4.518 | 144.576 | 3.801.088 |
| 129.983 | 130.000 | 17 | 4.095 | 131.040 | 130.560 |

Die 33er- und 17er-Proben begrenzen den Arbeitsbereich absichtlich. Bei 256 MiB wären 63.534 bzw. 123.331 Plätze je Split möglich. Im letzten Fall treffen die beiden Hälften einer Wave32 an einer Blockgrenze auf verschiedene Splits.

**Speicher und Lebensdauer.** Nach dem [64-KiB-Kopf](../native80/prefill.py) bleiben 268.369.920 Byte. Bei R Zeilen passen je Split `C = floor(268369920 / (128 × R))` Paare aus Score und ID. Die Stichprobe belegt zu Beginn nur die ersten 16.384 der 32 × C float-Wörter jeder Zeile. Eine dauerhaft getrennte Ablage im selben Puffer würde 512 Plätze je Split kosten. [Die Schwellenberechnung](seed.inc) muss sämtliche benötigten Werte der eigenen Zeile vor dem ersten Überschreiben lesen und alle 1.024 Threads synchronisieren. Zwei ausgewählte Blöcke können zum gleichen Split gehören, also bis zu 1.024 Startwerte liefern. Bei knapperem Puffer Schreibzugriffe begrenzen, den echten Zähler erhalten und Nacharbeit erzwingen. Nach der Auswahl darf die nächste Gruppe auf demselben Stream den Bereich wiederverwenden. Die Überlaufflags aller eingereichten Gruppen bleiben bis zur Hostprüfung erhalten. Erst dann darf die dichte Nacharbeit auch den Kopf überschreiben.

**CPU-Prüfung.** Alle 512 Zeilenzahlen und alle 8.192 Startreste einer Split-Periode geprüft. Sieben Fälle separat bis auf die aktiven Wave-Paare ausgezählt. Fehler bei der 16er-Rundung, beim letzten Block, beim Zeilenabstand und beim Passstart wurden in vier getrennten Gegenproben erkannt. Die Rechnung prüft Geometrie und Kapazität. Sie führt keine HIP-Kernel aus.

**Reichweite.** Der [Passstart](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L1712-L1726) entscheidet ab 49.152 über den Filter. Zwei [zulässige Breiten](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_pass_plan.hpp#L11-L50) ab Position null ergeben bis 130.000 folgende Rechnungen je MQA-Schicht.

| Beispiel | Gruppen | Eingesparte kausale Abfrage-Schlüssel-Paare relativ zu Stichprobe plus Filter | Zusätzliche Stichprobenlesevorgänge in MiB |
|---|---:|---:|---:|
| 4.096er-Pässe | 158 | 662.306.816 von 8.566.694.504 (7,73 %) | 2.526,5 |
| 32.768er-Pässe | 126 | 528.089.088 von 7.358.726.760 (7,18 %) | 2.014,5 |

Mit aufgefüllten WMMA-Kacheln ergeben sich 7,73 bzw. 7,17 %. Das sind Rechenanteile innerhalb des gefilterten Scorers. Die Lesezahlen zählen angeforderte Werte im Quellcode, der reale DRAM-Verkehr hängt vom Cache ab. Register, Barrieren und zusätzliche Atomics können den Vorteil aufzehren. Erst A–B–B–A mit vollständigen IDs, Split-Zählern, Überlaufparität und anschließendem Gesamtvergleich werten.

## Weitere geprüfte Änderungen

- [Gufo #2639](https://github.com/gufo-org/gufo/pull/2639) ist ein LoRA-Entwurf. [Strata #12032](https://github.com/Niko1221/Strata/pull/12032) spart auf gfx1031 die BF16-Aufweitung der latenten MoE-Projektionen. [Gufo lädt beide bereits in Q8](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L483-L495). Keine weitere Speichergutschrift.
- [llama.cpp #35995](https://github.com/ggml-org/llama.cpp/pull/35995) begrenzt Rechenarbeit für unvollständige Expertenkacheln. Gufo gruppiert bereits nach [16er-Fragmenten](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_prefill.hip#L2131-L2166). [#35744](https://github.com/ggml-org/llama.cpp/pull/35744) meldet mit fester 65.536er-Draftliste Gewinne unter Vulkan und weniger Treffer im CJK-Gegenfall. [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.hpp#L458-L466) wählt bereits dynamisch 2.048 Zeilen zur Q8-Nachbewertung. Keine feste Vokabulargrenze übernehmen.
- [Quicksilver #241](https://github.com/quicksilver-ai/qwen4/pull/241) ist in `feat/dflash2-trunk` integriert. Ein Entwurf verlor Stopptokens oberhalb von 64 Einträgen. Im [geführten Versuch](guide/README.md) prüft nun ein eigener Gegenfall den einzigen Stopp hinter Eintrag 64.
- [Basalt #5086](https://github.com/jesdga95/basalt/pull/5086) betrifft Host-KV. Bei [Rulith](https://github.com/rulith-dev/rulith-inference/commit/4b745dfd5561c013fd9359bc6f1fa624a79342cf), [dessen Engine](https://github.com/rulith-dev/llama.cpp/commit/e71cd5c6621f51f473b5ebb1e2b0bc5daf2a7944), [Crucible](https://github.com/jaedync/crucible-strix-halo/commit/7447e332fabd17c17f15c08ee872c7a6abf561ad) und [Plasm](https://github.com/ROCm/plasm/commit/63fd4bb1407148209e4ceb8939e872fa95b6218f) ergab der erneute Standardzweig- und PR-Abgleich seit Labor 83 keinen neueren direkt vergleichbaren Nano-Test. StrictVRAM, FP16-Index, SSD-Verzicht und die Sperre von Flash Next bleiben erhalten.
