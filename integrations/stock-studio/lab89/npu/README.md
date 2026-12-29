# NPU auf Strix Halo · Was im Windows-Paket tatsächlich nutzbar ist

29.12.2026 · [Prioritäten](../../ROADMAP.md) · [Drafter getrennt betrachten](../overlap/README.md)

**Entscheidung für G82R2.** Der vorhandene Windows-Build enthält NPU-Designs. Für die Textpfade von Nano und Qwen4 wird kein zusätzlicher Beschleuniger aktiviert. Die erste sinnvolle Messung ist ein isolierter Test der Speicherübergabe und genau einer Projektion, vor Normierung, Rotation und Eintrag in den KV-Cache. Der NPU-Pfad des Forks ist kein Laufzeitschalter des Pakets. Die NPU belegt ebenfalls Speicher auf diesem Rechner mit 32 GiB Host-RAM.

## Die Messungen richtig zuordnen

[Fork von mikealanni, f49fc88c](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/README.md) · [Qwen4-Konfiguration](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/docs/models/qwen4-35b-a3b/README.md) · [Benchmarkreihen](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/docs/models/qwen4-35b-a3b/BENCHMARKS.md) · [Qualitätsprobe](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/docs/models/qwen4-35b-a3b/QUALITY.md)

| Fremdmessung auf gfx1151, t/s | GPU | GPU und NPU | Einordnung |
|---|---:|---:|---|
| Qwen4 35B UD-Q4_K_XL, 8.192 | 2.958 | 4.011 | +35,6 %, MTP Q8_0, ohne Loom |
| Qwen4, 8.192 nach 128k | offen | 3.175 | Kosten des folgenden Blocks |
| Qwen4 mit Loom, 8.192 | offen | 5.027 | Bestwert mehrerer Einzelläufe, Spekulation aus |
| Qwen4 mit Loom, kalt 128k | offen | 4.455 | Server, zweite Gewichtskopie von etwa 33 GB |
| Nano 95B Preview im Loom-Format, 65.536 | 2.911 | 3.309 | +13,7 %, unterschiedliche Messtage |
| Nano wie darüber, 131.072 | 2.825 | 3.048 | +7,9 %, ohne Nachweis für unser GGUF mit Bildern |

Loom ist hier eine zusätzliche Komponente. Ein eigener Betriebssystemprozess ist dafür nicht belegt. Bei Nano nennt der Fork für die GPU mit MTP an 128k Tiefe 69,5 t/s für Prosa, 76,2 für Code und 73,0 für JSON, jeweils ein Greedy-Lauf über 256 Token. Die NPU-Zahlen betreffen den Prefill. Bei Qwen4 ohne Loom stimmte die wahrscheinlichste Token-ID in der Qualitätsprobe an 96,9 % der letzten 64 Positionen eines einzelnen Texts überein. Mittlere KL-Divergenz 0,0066, Maximum 0,068. Für Vision, Tools und das Langkontextziel fehlen Vergleichsdaten.

## Was die Übernahme kosten würde

Qwen4 teilt Schichten zwischen zwei Tokenblöcken auf. Bei 16.384 Positionen laufen zwei Bänke mit je 8.192. [Build](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/CMakeLists.txt) bindet Linux-XRT-Bibliotheken. [NpuGemm](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/npu_gemm.cpp#L578-L608) ordnet HIP-Hostseiten der GPU und XRT zu. Diese Puffer reduzieren Kopien und belasten die Hostseite. Der Isolationsmodus benötigt weitere XRT-Puffer und CPU-Kopien. Bei einer [Zeitüberschreitung](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/npu_gemm.cpp#L242-L266) können ausstehende Transfers bis Prozessende Ressourcen binden. Keine blinde Wiederverwendung oder automatische Wiederholung.

Eigene [Rechnung](check.py) aus [Puffergrößen](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/npu_gemm.cpp#L558-L565), [Gewichtsauswahl](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L2094-L2309) und [Executor](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L1020-L1102). Annahmen sind `GUFO_TWO_BANK=1`, `GUFO_NPU_WHOLE=1`, ausreichende Spalten, 2.048 Eingänge, 1.024 Ausgänge je Scheibe, 4.096 Zeilen pro Gruppe, alle genannten Projektionen Q8_0 und für die Konvertierung geeignet, kein isolierter Modus. Neun Byte je acht Werte. Zwei verschiedene hypothetische maximale Batchgrößen, keine Messung der tatsächlichen Konfiguration.

| Gepackte Daten oder reservierte Puffer | 8.192, MiB | 16.384, MiB |
|---|---:|---:|
| 30 × 12 SSM- und 10 × 9 QKV-Scheiben | 1.012,5 | 1.012,5 |
| Zusätzlich die sechs voreingestellten SSM-Scheiben je linearer Schicht | 405 | 405 |
| Gemeinsamer Experte, zweimal 40 Scheiben | 180 | 180 |
| Reguläre Eingabe- und Ausgabebänke | 288 | 576 |
| Zusätzliche Bänke für ganze Projektionen | 162 | 324 |
| Hintergrundbetrieb | 15,75 | 15,75 |
| **Summe dieser Posten** | **2.063,25** | **2.513,25** |

Die 405 MiB überlappen inhaltlich die bereits vollständig gepackte Projektion. Ein Teilbereichsverweis mit gemeinsamer Lebensdauer ist ein eigener Optimierungskandidat. Vorher Anordnung und Rundung des identischen Gewichtsblocks vergleichen. Die Rechnung enthält weder die GPU-Hauptgewichte noch temporäres Entpacken, Befehle und Treiberkosten. Die Zuordnung zu Windows Shared muss gemessen werden. Diese Zahlen erklären keinen früheren Schutzstopp.

Nano im Fork nutzt ein anderes Paket. [CMake](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/models/loom/extension.cmake#L27-L36) schließt Windows beim NPU-Plugin aus. Der [Job](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/models/loom/npu/nx_job.cpp#L99-L159) benötigt eigene BF16-Gewichte. Für 32 × 16.384 × 3.072 Werte sind das 3.072 MiB Dateien. 1.728 MiB gepackte Gewichte liegen innerhalb der 1.900-MiB-Arena. Zum [Zweibank-Patch](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/models/loom/npu/nc_patch_two_bank.py) kommen Austauschbereiche. Bei 4.608 Zeilen endet die zweite BF16-Ausgabe rechnerisch bei 536 MiB. Das [Plugin-Interface](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/models/loom/npu/hrx-npu.patch) übergibt eine Länge von 256 MiB. Ein größerer Pool kann ausreichen. Vor einem Port die tatsächlich zugeordnete und synchronisierte Länge beweisen. Kein beobachteter Speicherüberlauf.

## Eigener Hostversuch mit dem Windows-Quellstand

Das gepinnte native Archiv enthält 412 Einträge vor der Auswahl für die Auslieferung, davon 57 im NPU-Inventar mit 13 XCLBIN-Dateien. Die [Quellprüfung](https://github.com/mikealanni/gufo/blob/f49fc88cc9230098bdc186797664483cbabdd0bd/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L2039-L2066) sucht andere Designs, die fehlen. Die EXE enthält den XRT-Ladenamen. Die Treiberbibliothek gehört [zum Windows-System](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/BUILD-WINDOWS.md), ein echter Treiberstart wurde hier nicht geprüft. [Program::Import](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/platform/npu/xrt.cpp#L382-L398) erfordert ausgerichtete Hostadressen. Der [Windows-Pfad](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/platform/npu/npu.hpp#L74-L82) erlaubt keine parallelen Synchronisationen desselben XRT-Puffers. Eine HIP-Geräteadresse alleine reicht nicht.

[Q8-Probe](q8.py) extrahiert `Upload`, `Plan` und `Pack` unverändert aus [Q8Gemm](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/platform/npu/q8_gemm.cpp). Ersatzpuffer auf der CPU. Die [Nano-MQA](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L1615-L1644) umfasst Q, K, V und den Indexschlüssel. Bei ausgelassenem Q bleiben 640 Ausgänge. Die Qwen4-Geometrie enthält das Gate. Q8_0 dort nur bei passendem tatsächlichem Tensortyp prüfen. Gerechnet für **eine** Projektion und **4.096** Zeilen.

| Form K × N | Arena in Bytes | Teilaufrufe | Summierte A- und C-Bereiche | FP32-Ein- und Ausgabe bei 512 Zeilen |
|---|---:|---:|---:|---:|
| Nano 3.072 × 4.736 | 15.458.304 | 19 | 500 MiB | 15,25 MiB |
| Nano 3.072 × 640 | 2.088.960 | 13 | 244 MiB | 7,25 MiB |
| Qwen4 2.048 × 9.216 | 20.054.016 | 19 | 305 MiB | 22 MiB |

A und C sind die über alle Aufrufe summierten Bereiche der Synchronisation, weder simultaner Speicher noch gemessener Busverkehr. Zwei je 16 MiB große Puffer werden wiederverwendet. Nano benötigt bei K=3.072 zwei K-Abschnitte und repliziert Eingaben auf mehrere Streams. Selbst bei nur 640 Ausgängen entfallen 204 MiB auf A. Darum den vorhandenen Q8-Pfad zuerst als **Referenz für eine kleine Übergabe** nutzen. Für hochvolumigen Prefill sind direkt weiterverwendbare Ausgaben und ein für die Geometrie passendes Design entscheidend.

Geprüft mit GCC 14, ASan und UBSan. Je Form sechs Zeilenzahlen von 1 bis 8.192 geplant. 1, 8 und 9 Zeilen tatsächlich gepackt, alle Eingabepositionen samt Füllung und Kopien unabhängig ausgelesen. Für die Gewichte alle Skalen und 4.423.680 ausgewählte Codes geprüft. Absichtlich eine Skala 2⁻¹⁷ neben einer Skala 1 je Abschnitt eingebaut. 19.968 positive Skalen wurden bei der Umrechnung zu null. Ein konstruierter Grenzfall, keine Häufigkeit für reale Gewichte. Die eigentliche Multiplikation, die Ausgabe und die GPU-Übereinstimmung bleiben offen.

[Prüfung der Blockgrenzen](check.py) für 16.390 Längen und je drei Aufteilungen. Der eigene konservative Entwurf bildet nur gleich große Paare und überschreitet keine Bild- oder Checkpointgrenze. Ohne innere Grenze ergeben sich bei 123.644 und 130.000 jeweils 122.880 paarbare Positionen und ein GPU-Rest von 764 bzw. 7.120. Keine Kausalitäts- oder Gleichheitsgarantie der Schichtausführung.

```sh
# integrations/stock-studio, unmodifiziertes Gufo 4da5cd87 und natives R2-Artefakt
python3 -I -B lab89/npu/check.py engine.zip
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab89/npu/q8.py "$CLEAN"
```

**Nächster Versuch.** Mit eigenem Prozess und kleinem, vorab budgetiertem Puffer drei unterscheidbare Eingaben wiederholt wechseln. CPU-Referenz und GPU über dieselben Q8-Blöcke vergleichen. Alle Werte auf Endlichkeit prüfen, Nullreferenz gesondert behandeln. Warten, Ein- und Auspacken, Treiberaufrufe und konkurrierende GPU-Arbeit mitmessen. Ausstehende Zugriffe vor Freigabe bestätigen. Bei fehlender eindeutiger Zuordnung oder Reserven vor Beginn beim reinen GPU-Pfad bleiben. Keine Aktivierung aus einem isolierten Kernelwert ableiten.
