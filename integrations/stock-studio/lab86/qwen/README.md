# Qwen4 35B-A3B · Speicherprüfung vor einem Übertrag von Gufo #2656

**Entscheidung vom 29.12.2026.** G81 beibehalten. [Gufo #2656](https://github.com/gufo-org/gufo/pull/2656) beschleunigt Decode und belegt keinen Korrektheitsfehler in G81. Beim Übertragen kann jedoch ein später Rückfall auf F16 die erste Speicherrechnung überschreiten. Die folgende CPU-Probe reproduziert den Unterschied. Sie startet weder Server noch GPU. Flash Next bleibt gesperrt.

## Quellen und Grenzen

- [G81-Basis 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L519-L638) reserviert für diese BF16-Projektionen immer F16 samt 4.096 Byte Rand. Dazu kommt bei passender Breite C12 mit begrenztem Platz für nicht kodierbare Blöcke.
- [Gufo c887aed9](https://github.com/gufo-org/gufo/blob/c887aed93682f3b84e4b3d00aef66142ed498e41/src/families/qwen/qwen4exp_engine/engine.cpp#L258-L263) unterscheidet den eingebauten Modellpfad und Erweiterungen. [UploadShards](https://github.com/gufo-org/gufo/blob/c887aed93682f3b84e4b3d00aef66142ed498e41/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L1975-L2043) meldet den Bedarf nach einem ersten Durchgang. [HalfProjection](https://github.com/gufo-org/gufo/blob/c887aed93682f3b84e4b3d00aef66142ed498e41/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L574-L723) lässt beim eingebauten Hauptmodell F16 zunächst weg. Reicht der C12-Nebenpuffer beim Kodieren nicht aus, erhöht die Funktion nachträglich `measured` und fordert F16 an. Die Abschlussprüfung `requested == measured` kann daher trotz Abweichung vom ersten Plan bestehen. Erweiterungen und der [MTP-Block](https://github.com/gufo-org/gufo/blob/c887aed93682f3b84e4b3d00aef66142ed498e41/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L1516-L1521) behalten F16. Die zusätzliche C11-Kopie großer Projektionen ersetzt diese Absicherung nicht.
- [OwnGufo native81](../../native81/apply.py) übernimmt über die Vorgänger die [Prüfung vor Upload](../../native71/apply.py) und [Quellbindungen](../../native73/blobs.json). Alle fünf mit #2656 gemeinsamen Dateien im G81-Manifest stimmten per SHA-256 mit der Basis überein. Betroffen sind `engine.cpp`, `rocm/device_model.cpp`, `rocm/executor.cpp`, `rocm/executor_internal.hpp` und `rocm/executor_passes.cpp`. Schon auf der Basis ohne Overlay scheitert `git apply --check` für diese fünf PR-Teile bei `executor.cpp:729`. Zudem ändert der PR das Ende des Aufrufs von `Announce`, das die G71-Transformation erwartet. Die eigene [RMS-Korrektur](../../native79/apply.py) in `kernels.hip.cpp` gehört nicht zum PR. Der [Vergleich bis e474a8de](https://github.com/gufo-org/gufo/compare/c887aed93682f3b84e4b3d00aef66142ed498e41...e474a8de7a0234e94e7c3fe5cb0c1bf86abef3d5) enthält keine weiteren Änderungen an diesen Qwen4-Projektionen.

## Reproduktion

Ab `integrations/stock-studio` mit einem lokalen Gufo-Git-Repository, das beide Commits enthält, oder zwei getrennten unveränderten Quellbäumen der oben genannten Stände ausführen. Python 3, Git für die erste Variante und ein C++20-Compiler mit `_Float16` werden benötigt.

```sh
python3 -I -B lab86/qwen/probe.py /pfad/gufo
python3 -I -B lab86/qwen/probe.py /pfad/4da5cd87 /pfad/c887aed9
```

[probe.py](probe.py) prüft acht Originaldateien nach LF-Normalisierung gegen SHA-256. Es extrahiert die beiden Varianten von `HalfProjection`, `EncodeC12`, die Formatkonstanten und die neuen C11-Uploadfunktionen in ein temporäres Verzeichnis und kompiliert sie mit dem vollständigen C11-Hostencoder. [probe.cpp](probe.cpp) ersetzt Modellquelle, Geräteallokation, HIP-Kopien und Freigabe der Quelldaten durch CPU-Operationen. Es hält die erste Plansumme unabhängig von der späteren Korrektur fest und kontrolliert die tatsächlichen Kopien anhand ihrer Zeiger. Gemessen werden angeforderte Nutzbytes einschließlich Rand und reservierter Nebenpuffer je Projektion. Heap-Rundung, vollständiger StrictVRAM-Pfad, reales GGUF, Hostspitze, GPU-Kernel, Modellqualität und Windows-Zeiten bleiben ungeprüft.

**Ergebnis mit synthetischen BF16-Daten.** 2.048 Zeilen mit Werten 1 und in genau ausgewählten 32er-Blöcken einmal 2⁻¹⁶. Ein solcher Block sprengt die erlaubte Exponentenspanne. Je Breite wurden ein Block unter, an und ein Block über der Kapazität geprüft. Die Tabelle zeigt den letzten Fall für das eingebaute Hauptmodell von #2656.

| Breite | Platz in Blöcken | C11 aktiv beim Upload | Erster Plan in Byte | Angefordert in Byte | Mehrbedarf in Byte |
| ---: | ---: | --- | ---: | ---: | ---: |
| 512 | 343 | nein | 1.627.584 | 3.728.832 | 2.101.248 |
| 2.048 | 1.326 | ja | 12.405.068 | 20.797.772 | 8.392.704 |
| 4.096 | 2.637 | ja | 24.804.824 | 41.586.136 | 16.781.312 |

G81 und die Variante mit beibehaltenem F16 trafen den ersten Plan in allen neun Fällen. Auch die konservative Obergrenze aus einem Messdurchgang mit beibehaltenem F16 deckte jede spätere Anforderung ab. Ein zusätzlicher Test mit konstant 64 prüfte die Ablehnung durch C11 bei weiter möglichem C12.

Linux x86-64, GCC 14.2, zwei Quellbäume, 28/28 bestanden in 17,95 s inklusive Bau. Vertauschte Quellen wurden vor dem Bau abgewiesen. Die absichtlich falsche Erwartung, der erste Plan reiche immer aus, scheiterte bei `initial plan delta`. Der erste Sanitizer-Lauf brach durch die hier nicht lauffähige LeakSanitizer-Prüfung ab. Mit `ASAN_OPTIONS=detect_leaks=0` und `--sanitize` bestanden 28/28 in 45,25 s unter AddressSanitizer und UBSan. Lecks ungeprüft.

## Nutzen und nächster Nachweis

[Fremdmessung auf gfx1151 gegen 86d565c9](https://github.com/gufo-org/gufo/blob/c887aed93682f3b84e4b3d00aef66142ed498e41/docs/internal/models/qwen4-35b-a3b/BENCHMARKS.md) für den gesamten PR mit 36 Dateien und mehreren neuen Kerneln. Q8_K_XL mit DFlash2 gewann 4,8 %, Q4_K_XL mit DFlash2 1,5 % und Q4_K_XL mit MTP 2,2 %. Für Q8 werden 1,3 GB weniger Gerätespeicher genannt, für Q4 mit MTP 61 MB mehr. Prefill blieb innerhalb 0,2 %. Keine Übertragung dieser Werte auf G81, Windows oder Nano.

Vor einem Übertrag F16 als eigene Reserve mit Heap-Rundung in die erste strikte Prüfung einrechnen oder die Kodierbarkeit vor der Freigabe exakt feststellen. Die gemeldete Obergrenze von der tatsächlichen Uploadsumme trennen. Gegen knappen Speicher knapp unter und an der Grenze testen. Anschließend Q8 DFlash2 bei 8.192 Plätzen sowie Q4 DFlash2 und Q4 MTP getrennt gegen G81 prüfen. Gleiche Modellteile, Treiber, Eingaben, Cachehistorie und Startreihenfolge kontrollieren, echte Pfadwahl, Peak, Ausgaben, Tool-Effekt und Zeiten pro Anfrage sichern.

## Nachtrag vom 29.12.2026 · Dynamic 3.5 und die 153 t/s

**Q4 mit MTP ist der erste separate Vergleichskandidat für Qwen4.** [Gufo #2662](https://github.com/gufo-org/gufo/pull/2662) war beim Abruf offen, geprüft am Stand `d3442c37`. Die gemeldeten 153 t/s sind ein gerundeter Fremdmesswert für Qwen4-35B-A3B. Beide Seiten des Q4-Vergleichs verwenden bereits dieselbe neue Datei. Der Versuch isoliert daher keinen Geschwindigkeitsgewinn durch den Wechsel der Quantisierung.

[Gufo-Messungen](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/docs/internal/models/qwen4-35b-a3b/BENCHMARKS.md) auf gfx1151 gegen `d3456fe8`, ein Nutzer, Greedy, geometrisches Mittel von sechs Serveranfragen. Die separate Spalte tg128 stammt aus drei Durchläufen von `gufo bench`.

| Gewichte vorher → nachher | MTP in t/s | DFlash2 in t/s | tg128 in t/s |
| --- | ---: | ---: | ---: |
| Q4 neu → neu | 150,71 → 152,99 | 145,27 → 145,98 | 74,73 → 74,84 |
| Q8 alt → neu | 119,60 → 117,99 | 117,77 → 116,48 | 58,47 → 58,95–58,97 |

Der Q4-MTP-Unterschied beträgt +1,51 %. Der [öffentliche Funktionstest für Q4](https://github.com/gufo-org/gufo/pull/2662#issuecomment-8159193043) lief mit DFlash2. Er bestätigt die MTP-Zahl nicht. Bei Q8 ändern sich Gewichte, Ausgaben und Annahmeraten. Ein separater Vergleich mit gleichem neuem Q8 und gleichen Texten zeigt für das Vorauslesen und die cache-schonenden Expertenzugriffe zusammen 107,71 → 113,99 t/s mit DFlash2 über zwölf Anfragen. Der [Vorausleser](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/src/families/qwen/qwen4exp_engine/rocm/executor_prefetch.cpp#L123-L157) benötigt passende gepackte Projektionen und Experten in allen Schichten. Er erklärt die Q4-Zahl nicht.

**Modellwechsel getrennt behandeln.** [Unsloth](https://unsloth.ai/docs/basics/dynamic-3.0-ggufs/unsloth-dynamic-3.5-ggufs) beschreibt eine neue Kalibrierung mit Agentenaufgaben, mehrsprachigen Dialogen und strukturiertem JSON. Die dortigen Langkontext-Benchmarks verwenden andere Aufgaben und Grenzen. Laut [Gufo-Dateiliste mit Prüfsummen](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/src/models/qwen4_35b_a3b/models.lock.json) wechselt die Revision von `400b9113` auf `b068eecc`. Bei gleichen Namen wächst jeweils der erste Teil um 377.446.400 Byte für Q4 und 1.120.911.360 Byte für Q8. Zweiter Teil, Q8_0-MTP-Datei und BF16-Projektor behalten ihre Prüfsummen. Q4 verwendet Q8_0 für Kopf und Einbettung. Q8 legt unter anderem Kopf, Einbettung und Mixer in BF16 ab. Der PR erhält diese Präzision bei den Mixern. Die [Qualitätsprüfung](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/docs/internal/models/qwen4-35b-a3b/QUALITY.md) zeigt für das neue Q8 gegenüber erneuter Q8_0-Kodierung eine geringere mittlere KL-Divergenz zur CPU-Referenz von llama.cpp (0,01031 statt 0,01279). Bei Q4 sinkt die mittlere KL-Divergenz um 0,0024, die negative Log-Likelihood auf einem einzelnen Text steigt um 0,0095. Eigene Werkzeugaufgaben samt unverändertem Wortlaut und tatsächlich zurückgelesener Wirkung bleiben nötig.

**StrictVRAM bleibt Voraussetzung.** Die Dateigröße entspricht nicht der Gerätebelegung. Der Quellvergleich ergab für [HalfProjection in #2662](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L593-L743) exakt denselben Funktionskörper wie in #2656. Die obige CPU-Probe lief nur für #2656 und die G81-Basis. Zusätzlich legt `ReserveStepPlan` je neu benötigtem Schlüssel zwei Hostkopien und per `hipMalloc` einen Geräteplan an. Die [Ausnahmeliste](https://github.com/gufo-org/gufo/blob/d3442c37d137c7d7182b244fbb603b9605ec131a/tests/families/qwen/qwen4exp/uncounted_allocations.json) weist diese spätere Anforderung ausdrücklich aus. Vor Übernahme Plananzahl begrenzen oder nachweisen, Bedarf vorab einrechnen und Allokationsfehler prüfen. Alte Dateien separat behalten, Revision und SHA-256 je Teil prüfen. Zuerst auf derselben Engine alt gegen neu testen, dann auf denselben neuen Gewichten die Engine wechseln. Keine Freigabe für G81, Nano oder Flash Next aus diesen Ergebnissen.
