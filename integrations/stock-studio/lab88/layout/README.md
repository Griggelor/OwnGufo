# Labor 88 · Checkpoint-Nutzdaten

Hostprobe mit [Gufo 4da5cd87](https://github.com/gufo-org/gufo/tree/4da5cd873eee8af0baa9ff267770fa9ea1119518/src). Aus diesem Ordner gegen einen unveränderten Checkout ausführen.

```sh
python3 -I -B check_layout.py /pfad/zu/gufo
```

Die Probe prüft sieben Quelldateien per SHA-256 und kompiliert die echten Konstruktoren, Positionsfunktionen und Budgetpläne. Ersetzt sind externe Datentypen und die Kontextgrenze ohne RoPE-Skalierung. GCC 14.2, C++20, Linux, ASan/UBSan, zwei Layoutpaare mit je zehn Grenzpositionen sowie ungültige Fronten bestanden. Erster Lauf beim LeakSanitizer-Abschluss unter ptrace abgebrochen, Wiederholung mit `ASAN_OPTIONS=detect_leaks=0` bestanden. Gegenprobe ohne vier Bytes pro Qwen-Token scheiterte am erwarteten Zeilenvergleich. Keine HIP-Ausführung, kein GGUF, keine Messung der tatsächlichen Speicherbelegung.

| Beispiel mit 123.644 Positionen | Zeilen in Bytes | Privat in Bytes |
|---|---:|---:|
| Nano, 32 GDP und 8 MQA | 1.266.114.560 | 32.702.528 |
| Nano mit MTP | 1.424.377.600 | 32.714.816 |
| Qwen4 35B mit DFlash2 | 2.611.855.856 | 75.261.152 |
| Qwen4 35B mit MTP, acht Hidden-Zeilen, Draft um eine Position zurück | 2.872.989.680 | 67.168.928 |

Qwen mit einem Rank, 248.320 Vokabeleinträgen und ohne PLE gerechnet. Für das tatsächliche GGUF pro zusätzlichem Vokabeleintrag vier Bytes und bei PLE 294.912 Bytes ergänzen. Die Blockreihenfolge im Nano-Beispiel dient nur der Summenbildung. Die Zahlen gelten für ein vollständiges logisches Präfix. Geteilte Seiten, Teilerfassung, Rundung, Verdrängung, Register und temporäre Kopien verändern den physischen Bedarf. Schon die Qwen4-DFlash2-Gerätezeilen ohne Token-IDs benötigen bei dieser Länge 2.611.361.280 Bytes. Die beiden nativen BackingPlan-Funktionen liefern bei beispielhaften 2 GiB je 28.980 Seiten à 65.536 Bytes. Für eine eigenständige Vollkopie dieser Zeilen reicht das nicht. Das verwendete Budget des Feldlaufs und dessen Abbruchursache lassen sich daraus nicht ableiten.

## Grenzen für D2D

- [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_cache_adapter.cpp#L212-L280) schreibt 64 Bytes Metadata vom Host und nullt fehlende Logits mit memset. MQA-, Index- und MTP-Zeilen sowie GDP-Zustand, Faltung und Hidden eignen sich für getrennte D2D-Pfade. MTP-Zeilen enden bei max(0, n−1). [SessionStateAccess](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_state_layout.cpp#L217-L305) muss weiterhin Rollback, Regionsbindung und Stream-Abschluss sicherstellen.
- [Qwen privat](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/continuation_adapter.cpp#L640-L890) verwendet Host-Logits, 160 Bytes Metadata sowie CPU-Nullfüllung unbedeckter Teilbereiche. Das DFlash2-Fenster umfasst 64 Bytes Host-Header und bis zu 8.388.608 Bytes Gerätezeilen. Zunächst vollständige GDN- und Faltungszustände abtrennen. Lücken, Ringstücke und Fenster benötigen gesonderte Behandlung.
- [Qwen-Zeilen](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/continuation_adapter.cpp#L896-L1035) enthalten vier Host-Bytes je Token. V und bei YaRN-Faktor 1 auch K und gepoolte K direkt kopieren. Andernfalls muss der vorhandene Kernel die Schlüssel in nativer Rotation ausgeben. Vor dem Restore die Zielregion absichern und die Abdeckung mitführen.
- [TransferStream::Copy](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/runtime/hip/transfer_pool.cpp#L282-L309) akzeptiert nur Host↔Gerät. Auch [copy_observed_rows](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/runtime/hip/component_cache_resources.cpp#L599-L604) setzt D2H voraus. Die vorhandene Behandlung gerätegebundener geteilter Seiten beim Disk-Export setzt eine eigene Copy-Engine voraus. Vor einer Aktivierung Besitzer und Speicherart pro Payload mitführen, Übertragungen bis zum Abschluss binden und Hostleser einschließlich Persistenz absichern.
