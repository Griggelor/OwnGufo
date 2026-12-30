# G83 · Einmal gelesene Nano-Gewichte

[Overlay](../../native83/memory.py) nach G82R3 auf einer entbehrlichen Buildkopie ausführen. Grundlage ist [Gufo #2704](https://github.com/gufo-org/gufo/pull/2704) am [geprüften Stand](https://github.com/gufo-org/gufo/tree/9b20e2b6915db2b305389d35e0cc267d7c6b5812/src/models/nemochonk_nano/hip), MIT, Copyright (c) 2026 gufo contributors. Der Lizenztext steht in `LICENSE` der Gufo-Quellen und muss mitgeliefert werden.

Die Hypothese ist, dass ein Cache-Hinweis für gestreamte Gewichte mehr Platz für wiederverwendete Daten lässt. Die Upstream-Messung umfasst weitere Kernel. Eine Übertragung der dortigen Gewinne auf Windows oder diese Teilmenge ist offen.

| Stelle | Auswahl und Grenze |
| --- | --- |
| `GemvQ8Rows` | Je 16 Bytes Q8 pro Lane innerhalb von `off < k`. Im gepinnten Dispatch teilen nur die nicht exakten Achterblöcke Gewichte zwischen Tokenblöcken. Sie behalten reguläre Loads, auch bei nur einem Restblock. Das gilt für `GemvQ8` ab 13 Tokens und `GdpBatch` mit Tail ab 11 Tokens, ohne Tail für alle Achterblöcke. Der bisherige Clamp für gepolsterte Ausgabezeilen bleibt erhalten. |
| `OutGemvStriped` | Nur der bereits vorhandene GDP-Ausgang für ein Token. Gruppen und Wellen lesen getrennte Zeilen, die drei Streifen getrennte Spalten. Keine Verschiebung von Wartepunkten. |
| `ColGemvPartialKernel` | Vier Bytes je angeforderter Spalte und Vierergruppe. Alle Tokens eines Aufrufs teilen den Akkumulatorblock. Die Prüfungen für lebende Zeilen und gesetzte Maskenbits stehen weiterhin vor dem Zugriff. |

Der HIP-Gerätepfad braucht gfx1151 und das Clang-Builtin. Andernfalls gilt der normale Lesezugriff gleicher Breite. Die unveränderten Aufrufer `nemochonk_kernels.hip` und `nemochonk_mega_batch.hip` werden mitgeprüft, weil von ihrer Aufteilung die Auswahl abhängt. Bei einer Änderung der Pins die Aufteilung erneut prüfen. Keine neuen Puffer, Vorgriffe, Barrieren oder Hostaktionen. Die Q8-Tails mit paarweise gleichen Lane-Adressen, Aktivierungen, KV-Daten und Zustände bleiben bei diesem Overlay unverändert. Kein Eingriff in das Prefetch-Protokoll.

## Reproduktion ab stock-studio

```sh
python3 -B lab92/memory/check.py PFAD_ZUR_G82R3_QUELLKOPIE
python3 -B lab92/memory/frontend.py
```

Linux x86-64, Python 3.12.16, GCC 14.2, libclang 19. Beide Prüfungen bestanden, 1,80 s und 0,18 s in einem Lauf.

- Die CLI arbeitet auf temporären Kopien. Geprüft sind die fünf einzeln verfälschten Pins ohne Teiländerung, ein zweiter Aufruf, CRLF und die vier erwarteten Ausgaben. Die C++20-Probe nimmt die erzeugten Ladeausdrücke mit instrumentierten Aufrufen und echter Host-Rückfallfunktion. Sie prüft sieben GEMV-Formen, den GDP-Zugriff und alle 65.536 Spaltenmasken jeweils mit und ohne gültige Ausgabezeile. Ein erzwungener nichttemporaler Aufruf beim geteilten Achterblock fällt mit Code 3 auf.
- Das Clang-Frontend prüft den Geräteausdruck für 4, 8 und 16 Bytes mit AMDGPU-Ziel gfx1151. HIP- und Standardtypen sind dabei auf Minimaldefinitionen reduziert. Eine vom Template abhängige Ausrichtung am skalaren Typ scheiterte zunächst. Die korrigierte Fassung prüft die natürliche Ausrichtung per `static_assert` und erzeugt keine Diagnosen.

## Offener Zielnachweis

Diese Prüfungen führen keinen HIP-Kernel aus. Für den isolierten Vergleich in einer zweiten Buildkopie nur den Körper der generierten `LoadOnce`-Funktion durch `return *p;` ersetzen. Andere G83-Komponenten unverändert lassen. Vor dem Lauf den gfx1151-Gerätecode, VGPR, Scratch und die tatsächlichen Kernelstarts prüfen. Gleiche Modellteile, MTP, Tokens, Startzustände, Treiber und Leistungseinstellungen verwenden. Erst bei unauffälligem Speicherverlauf abwechselnd Referenz, Kandidat, Kandidat, Referenz messen. Einzelne und gebündelte Dekodierung einschließlich der Grenzen 8/9, 10/11 und 12/13 prüfen. Identische Logits und Tokens, Dauer je Phase, Gesamtdauer sowie VRAM, Shared und RAM erfassen. Bei Abweichung, Schutzstopp oder auffälligem Speicheranstieg abbrechen. Ohne isolierten Vergleich lässt sich dieser Änderung kein Durchsatzgewinn zuschreiben.
