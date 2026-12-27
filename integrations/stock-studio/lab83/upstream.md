# Labor 83 · Was sich seit G81R1 geändert hat

27.12.2026, 21.15 Uhr MEZ. Abgleich mit der [Sichtung um 19.57 Uhr](../lab81r1/upstream.md) über GitHub-PRs, Commits und ausgewählte Diffs. **Für Nano hat die korrekte Übergabe zwischen MTP-Runden Vorrang.** Keine der Fremdmessungen belegt einen Gewinn mit UD-Q4_K_XL, Q8-MTP und BF16-Bild auf Windows/gfx1151 bei 130.000 frischen Positionen.

## MTP und Rücknahme

[Quicksilver #237](https://github.com/quicksilver-ai/qwen4/pull/237) ist offen. Der [Metal-Code 86d8b073](https://github.com/quicksilver-ai/qwen4/blob/86d8b073190687465457ef02ccd5c32d6e6387d0/src/metal_executor.zig#L6630-L6798) verbindet im Greedy-Fall das Festschreiben von Runde N mit Entwurf und nur lesender linearer Prüfung für N+1. **Der neue Code weicht von der PR-Beschreibung ab.** Bei ungültiger ID oder nicht endlichem Wert in N+1 bleibt N gültig. Der Code verwirft die Vorschau, löscht `draft_k0_valid` und liefert null Folgeentwürfe. Die [Tests](https://github.com/quicksilver-ai/qwen4/blob/86d8b073190687465457ef02ccd5c32d6e6387d0/tests/gpu_issue144_oq4e_mtp_speed_test.zig) vergleichen die Cursor mit einem getrennten Commit. Die rund 3 % sind eine Prognose für Metal.

Für Nano zuerst verworfene Vorarbeit von einem Fehler im benötigten Schritt trennen. Gegen den Einzelpfad nach null, teilweiser und voller Annahme auch Stopptoken, Abbruch, nächste Anfrage und KV-/GDP-/MTP-Zustand prüfen. Bei [geführter und gezogener Auswahl](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_speculative.cpp#L825-L902) bleiben zusätzliche Abhängigkeiten. Ein Test synthetischer Kandidaten belegt keine vollständige Verifikation. [Basalt #4057](https://github.com/jesdga95/basalt/commit/0a7208ec73e4994b2969d374b1c68491b083d111) ist inzwischen integriert. Seine CUDA-Kostenregel für lineare Präfixe liefert keinen Nachweis für Nano-Bäume.

## Prefill und Top-K

[Strata #12021](https://github.com/Niko1221/Strata/commit/d3db35e8579a273bd00c022e459d874e6388240e) erweitert die parallele Auswahl von 8 auf 32 Zeilen und ändert zugleich den WMMA-Scorer. [#12022](https://github.com/Niko1221/Strata/commit/d6b7044c0685b18865347c791a6d0806828ba46b) ergänzt Q8-MQA. Beide PRs sind offen. Die [2.661,9 Eingabetokens/s](https://github.com/Niko1221/Strata/pull/12022) sind der Median von fünf Läufen des gesamten Stapels auf zwei V100 mit 130.048 Positionen.

**Vorläufig zurückstellen.** Gufo begrenzt die Aufteilung sowohl im [Aufrufer](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L1681-L1713) als auch im [HIP-Dispatch](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_kernels.hip#L3612-L3634) auf acht Zeilen. Ab Position 16.384 wären für 32 Zeilen inklusive FP32-Scores bei Zeilenabstand 131.072 genau 35.128.320 Byte nötig, davon [573.472 Byte Arbeitsbereich je Zeile](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_kernels.hip#L1112-L1125). Das passt in die bestehenden 256 MiB.

Die Gegenrechnung für gleichmäßige Pässe von 2.048, 4.096 oder 8.192 ab Position null ergibt **keinen passenden Rest von 9–32 Zeilen**. Vor 49.152 gilt die Gruppengröße `floor(67108864 / auf_vier_aufgerundetes_n_kv)`, begrenzt durch die restlichen Zeilen. Danach wiederholt [G80](../native80/prefill.py) ganze 512er-Gruppen, am Ende bleiben 464. Bild-, Checkpoint- und andere Passgrenzen können das ändern. Erst bei belegtem Anteil dieser Breiten die Grenze isoliert im [Labor](../lab82/README.md) mit 8/9/32/33 Zeilen, Gleichständen, identischen IDs und unverändertem Puffer vergleichen.

## Weitere Entscheidungen

| Geprüfter Stand | Konsequenz |
|---|---|
| [Gufo #2632 integriert](https://github.com/gufo-org/gufo/commit/761e355807f70606b0c7d498ce937e42b93384a9), [#2638 offen](https://github.com/gufo-org/gufo/pull/2638) | Beide RMS-Stellen in Qwen4 entsprechen bereits [G79](../native79/apply.py). Beim Basiswechsel die Ersetzung entfernen und beide Zweige prüfen. Die Q4_K-Erweiterung betrifft ein gesondertes Mischformat. |
| [Crucible #498 integriert](https://github.com/jaedync/crucible-strix-halo/commit/7447e332fabd17c17f15c08ee872c7a6abf561ad) | Reine Teständerung für GLM auf 8060S. Beim Dialogwechsel gemeldete Treffer zu Beginn und Ende, tatsächlichen Fortschritt, aktive Wiederverwendung und Verdrängung im Leerlauf gegen kalte Antworten prüfen. |
| [Basalt #5071 offen](https://github.com/jesdga95/basalt/pull/5071), [Strata #12025 als Entwurf offen](https://github.com/Niko1221/Strata/pull/12025) | Für lange Werkzeugfälle ähnliche Zahlen, falsche Jahre und einen fehlenden Eintrag als Gegenproben verwenden. Bei `none` und `auto` die Zählung gegen das tatsächlich gerenderte Werkzeugangebot prüfen. Der Strata-Befund betrifft Anthropic. Ein Fehler im Studio-Adapter ist damit nicht belegt. |
| [llama.cpp #36026 als Entwurf offen](https://github.com/ggml-org/llama.cpp/pull/36026) | DeepSeek4 übergab unmaskierte Zustände in falscher Form. Bei einem Gerätepfad pro Token Host- und Gerätezeile vor der Vorschlagswahl vergleichen. Die Annahmequote allein schützt nicht vor Layoutfehlern. |
| [Rulith-App](https://github.com/rulith-dev/rulith-inference/commit/4b745dfd5561c013fd9359bc6f1fa624a79342cf) und [Engine](https://github.com/rulith-dev/llama.cpp/commit/e71cd5c6621f51f473b5ebb1e2b0bc5daf2a7944) vom 19.12., [Plasm #185 offen](https://github.com/ROCm/plasm/pull/185) | In den abgefragten Standardzweigen und PR-Aktualisierungen kein neuer vergleichbarer Nano-Lauf. Plasm nutzt EXL3 und FP8. FP16-Index, StrictVRAM und RAM-Checkpoints bleiben erhalten. Keine SSD-Auslagerung. Flash Next ausschließlich offline. |

## Plasm · Hadamard-KV8 auf Strix Halo

**Entscheidung vom 27.12., 21.22 Uhr MEZ.** Als getrennten Versuch für Qwen4 vormerken. Nano behält FP16. Der [Hinweis aus KI Updates 7](https://github.com/ROCm/plasm/pull/173#issuecomment-8125734767) stammt von 18.04 Uhr MEZ und ergänzt die frühere Sichtung. [PR 172](https://github.com/ROCm/plasm/pull/172) integriert affines KV8 für Qwen4. Der offene [PR 173](https://github.com/ROCm/plasm/pull/173) enthält den [Hadamard-Kernel für Inkling](https://github.com/ROCm/plasm/blob/ddfe78030b41aaaa7f4bb5aacf8ca38cad0ebf2f/arch/gfx1201/engines/inkling2/kernels/k_qkvr_prep_kv8.asm#L387-L447). Den lokal genannten Qwen4-Commit `15cfe716` und Branch `feat/qwen4-hint8-kv8` lieferten weder ROCm/plasm noch davidtai/plasm-rocm.

Die [Originalgrafik](https://github.com/ROCm/plasm/blob/ddfe78030b41aaaa7f4bb5aacf8ca38cad0ebf2f/docs/kv8_affine_vs_fast8_hint8_compounding.svg) meldet Qwen4-35B-A3B, gfx1151, 128K, Greedy, ABBA. Vergleichsbasis ist **affines KV8 mit 8,5 Bit**. FAST8 nutzt Vorzeichen vor H128 und FP16/BF16-WMMA, HINT8 reines H128 und INT8-WMMA.

| Drafter | Variante | Affin → 8,125 Bit in Token/s | Änderung der Trefferquote in Prozentpunkten |
|---|---|---:|---:|
| MTP-3 | FAST8 | 115,0 → 130,4 | +11,4 |
| MTP-3 | HINT8 | 98,6 → 108,1 | +6,3 |
| DFlash2 | FAST8 | 78,0 → 88,0 | +8,3 |
| DFlash2 | HINT8 | 58,5 → 71,5 | +9,6 |

Rohzahlen angenommener Tokens und Runden fehlen. Die niedrigere mittlere KL-Divergenz stammt aus kürzeren Tests mit 5K Text bzw. 16K Code. PR 172 nennt für einen anderen 128K-DFlash2-Lauf 99,7 Token/s mit FP16 und 95,5 mit INT8 und affinem KV8. Die verschiedenen Ausgangswerte erlauben keine Verkettung der Gewinne.

### Nutzdaten und Integrationsgrenzen

Je 128 Werte kosten FP16, affin und symmetrisch 256, 136 und 130 Byte. Die Rechnung verwendet je 256er-Kopf zwei getrennte H128-Blöcke mit je einer FP16-Skala. Nur K und V, volle 131.072 Plätze, ohne Seitenrundung oder Zusage physischer Freigabe.

| Geometrie | FP16 in MiB | Affin in MiB | H128 in MiB | Ersparnis zu FP16 in MiB |
|---|---:|---:|---:|---:|
| [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L1392-L1421), 8+1 MQA | 1.152 | 612 | 585 | 567 |
| [Qwen4](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_model/config.cpp#L298-L313), 10 Schichten mit je 2 KV-Köpfen | 2.560 | 1.360 | 1.300 | 1.260 |
| [Qwen4 mit MTP-Region](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L2004-L2068), 10+1 | 2.816 | 1.496 | 1.430 | 1.386 |

- Nanos [separater 128er-Index](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_config.hpp#L48-L54) bleibt bei 288 MiB. So ergeben sich 873 statt 1.440 MiB einschließlich Index. Die frühere FP8-Rechnung änderte auch den Index. [Kopien für Baumzweige](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L3562-L3584) müssten die Skalen mitführen.
- Qwen4 behält FP32-Indexring, gepoolte FP16-Schlüssel und GDN. Q und K erst nach RoPE gleich transformieren, V mitdrehen und die Ausgabe vor dem [teils fusionierten Gate](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor_layers.cpp#L2068-L2091) zurückdrehen. [YaRN-Wechsel](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L2227-L2272) und [Snapshots](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor_passes.cpp#L1471-L1541) setzen FP16 voraus. [DFlash2](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.hpp#L49-L55) hat einen eigenen Ring mit 2.112 Zeilen. Keine Gutschrift für die im spekulativen Modus deklarierte zusätzliche Region ohne Beleg tatsächlicher Belegung.

### Eigene CPU-Gegenprobe

`python3 -I -B lab83/kv83.py` aus dem Studio-Ordner. [Versuch](kv83.py) mit Python 3.12.16, 16 Abfragen auf 32 K/V-Paaren je Fall, Breite 256. Relative L2-Abweichung der Attention-Ausgabe gegenüber denselben FP16-Eingaben mit doppelter Rechengenauigkeit. Eigene feste Vorzeichen, keine Nachbildung der GPU-Rundung. Bei Skalenunterlauf bricht die Probe ab.

| Eingaben | Affin | H128 | H128 mit Vorzeichen | H128 mit zusätzlicher Q-Quantisierung |
|---|---:|---:|---:|---:|
| Gleichverteilt | 0,4013 % | 0,6713 % | 0,7307 % | 0,7050 % |
| Zwei Ausreißer | 0,6770 % | 0,5242 % | 0,5727 % | 0,5505 % |
| Um 2 verschoben | 0,0024 % | 0,4413 % | 0,1242 % | 0,4412 % |

Matrixreferenz, Umkehrung, Attention ohne Quantisierung und Fehlerfälle bestanden. Zwei verschiedene FP16-Schlüssel mit Abstand 2⁻¹³ werden nach H128-Quantisierung identisch. Deshalb vor Freigabe mit identischen Eingaben zuerst nur das KV-Format gegen FP16 ändern, anschließend die Q-Rechnung isolieren. Logits, erste Abweichung, angenommene und vorgeschlagene Tokens, Ausgabe je Runde, Rollback, Restore, Vision und tatsächliche Werkzeugwirkung für MTP und DFlash2 getrennt prüfen. Die Probe misst weder Modellqualität noch Durchsatz.
