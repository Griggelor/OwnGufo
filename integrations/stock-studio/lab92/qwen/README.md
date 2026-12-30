# G83 · Qwen4-Projektionen beim Decode

[Overlay](../../native83/qwen.py) nach G82R3 einmal auf einen frischen Buildbaum anwenden. Basis ist Gufo `4da5cd873eee8af0baa9ff267770fa9ea1119518`. Der SHA-256-Pin gilt für die LF-Fassung von `src/families/qwen/qwen4exp_mmq/mmvq.hip.cpp`. Die vorhandenen CRLF- oder LF-Zeilenenden bleiben erhalten. Zum isolierten Rückbau beim Neubau nur diesen Overlay-Schritt auslassen.

## Herkunft und Entscheidung

Selektive Adaption aus [Gufo #2701](https://github.com/gufo-org/gufo/pull/2701), Stand [5f3c6a57](https://github.com/gufo-org/gufo/tree/5f3c6a5721b7cb63f217790db2dae860f9b4ff2d/src/families/qwen/qwen4exp_mmq), `dense_fused.hip.cpp` und Q8_0 in `row_formats.hpp`. MIT, Copyright (c) 2026 gufo contributors, Lizenz im Gufo-Stamm. Die bestehende llama.cpp-Herkunft dieser Bibliothek bleibt gemäß `VENDOR.md` erhalten.

Qwen4 UD-Q4_K_XL enthält auch dichte Q8_0-Projektionen. Bei wenigen Tokenzeilen wartet die bisherige Wave nach einer Ausgabezeile auf das Ende ihrer Arbeit. G83 hält die Eingabeblöcke in Registern und liest die nächsten Gewichte vor der laufenden Wave-Reduktion. Cache-Hinweise gelten nur für diese Gewichte. Hypothese ist weniger Wartezeit und weniger Verdrängung anderer vorausgelesener Gewichte. Der zusätzliche Registerbedarf und fehlende kontinuierliche Reader können den Gewinn aufheben.

Der Upstream-Vergleich kombiniert Reader, neue Projektionen und Mixer. Die dort gemessenen Vorteile sind für diese Teilübernahme offen. Die Basis lädt Mixer-Zeilen bereits früh. Der neue Reader, die wartenden Expertengruppen und globale Fortschrittszähler entfallen. Kein weiterer Stream, keine Sperre, kein zusätzlicher expliziter Speicherpool oder Dateizugriff. Spills sind am Gerätecode zu prüfen.

## Auswahl und Grenzen

`Executor::Dense` → `qwen4exp_mmq_q8_0_dense_vec_preq` → `mul_mat_vec_q8_dispatch` → `mul_mat_vec_q8_g83`. Auch der geteilte QKVZ-Pfad in `executor_layers.cpp` ruft den Adapter direkt auf. Nur gfx1151 Wave32, ohne Gate, nicht planar, kompakter Q8_1-Eingabestride.

| Geometrie K → Zeilen | Tokenzeilen | Zuordnung |
|---|---:|---|
| 2048 → 9216 | 1–8 | Q, K, V inklusive Q-Gate |
| 2048 → 11264 | 1–8 | QKVZ ohne die separat bearbeiteten 1024 Z-Zeilen |
| 2048 → 12288 | 1–8 | QKVZ vollständig |
| 4096 → 2048 | 1–3 | Ausgabe der Attention oder SSM |

Die Auswahl hängt an den Matrixmaßen, nicht am Modellnamen. Flash Next mit 2560 versteckten Dimensionen passt nicht auf diese Hauptprojektionen. Seine Startsperre bleibt bestehen. Für alle übrigen Formen gilt die ursprüngliche Auswahl. Die Änderung zielt auf Decode und schmale Verifikation. Ein schnellerer breiter Prefill lässt sich daraus nicht ableiten.

16 Gruppen × 8 Waves teilen die Ausgaben zyklisch in 128 disjunkte Folgen auf. Eine Wave übernimmt R = 2 Zeilen bei K = 2048 und bis zu drei Tokens, sonst eine. Alle zugelassenen Zeilenzahlen sind durch 128 × R teilbar. Damit ist der erste Load gültig und die Abfrage vor dem folgenden Load schließt den Zugriff nach der letzten Zeile aus. Pro Block lesen vier Lanes je acht Bytes ab Offset 0, 8, 16 oder 24. Die 34-Byte-Blöcke erfordern Zweibyteausrichtung. Rechenfolge wie bei `mul_mat_vec_q8_ahead` mit gerundetem Gewichtsskalenprodukt, FMA mit Eingabeskala und Reduktion 16, 8, 4, 2, 1.

## Reproduktion der Hostprüfung

Aus `integrations/stock-studio` mit dem unveränderten R3-Baum als Argument. Der Test verwendet nur eine temporäre Kopie.

```sh
python3 -IB lab92/qwen/check.py /pfad/zu/r3
ASAN_OPTIONS=detect_leaks=0 python3 -IB lab92/qwen/check.py /pfad/zu/r3 --sanitize
```

Linux x86-64, GCC 14.2.0. Normal 13,11 s, ASan/UBSan 35,09 s. Beide Läufe bestanden. Ein erster Sanitizer-Lauf brach nach 22,89 s beim LeakSanitizer-Abschluss unter ptrace ab. Der zweite Lauf schaltete nur die Lecksuche ab. Keine Aussage zur Leckfreiheit.

- Beide Zeilenenden, erneute Anwendung und beschädigte Quellen geprüft. Der übrige Quelltext bleibt bytegleich. Ausgabe-Pin LF `d4c3021689faa354a15dab630d7dd8c4af100a0b424942a7ad27c227c3141fc3`.
- 2160 Auswahlfälle einschließlich Ausschlüssen. Der Test extrahiert den erzeugten Zweig und ersetzt den Launch. Alle 11 Kernelinstanzen werden mit emulierten GPU-Operationen und echten Matrixgrößen ausgeführt. 416.768 FP32-Ergebnisse bitgleich zur separaten byteweisen Referenz. Eine Mutation des Skalarprodukts um eins wird erkannt.
- Separater Syntaxversuch mit libclang 19, HIP C++17, gfx1151, `-ffast-math -fno-finite-math-only` und Ersatzdeklarationen für die Gerätefunktionen ohne Diagnose. Keine Ausführung von HIP, Cache-Hinweisen oder parallelen Waves im Hostversuch.

## Offener Gerätenachweis

Im Windows-Build zunächst Register, Scratch, tatsächliche nichttemporale Loads und Launch-Geometrie gegen den Kontrollbuild prüfen. Im Geräteprofil den Namen `mul_mat_vec_q8_g83` und die Zahl der Aufrufe je Tokenbreite prüfen. Die Gegenprobe mit neun Tokens muss die bisherigen Matrixkacheln wählen. Den Q8_0-Operator für die vier Shapes bei 1, 2, 3, 4, 8 und 9 Tokens mit dem Kontrollbuild bitweise vergleichen. Die CPU-Referenz belegt keine Gleichheit mit der alten, vom HIP-Compiler optimierten Mehrzeilenrechnung.

Nach den üblichen Stabilitätsprüfungen Qwen4 Q4 mit DFlash2, BF16-Bildprojektor und identischem striktem Kontext ohne Profiler im Wechsel A/B/B/A messen. Für eine isolierte Aussage unterscheidet nur dieses Overlay die Builds. Gleiche Token-IDs, Cache-Historie, erzeugte Tokens, Verifikationsarbeit, Laufzeit je Phase und Speicher bei Start, Last und nach der Anfrage vergleichen. Ohne Gerätebeleg bleibt dies ein Versuch. Bei Ergebnisabweichung, Hänger, Speicherwarnung oder Exit 82 keine weitere Last.
