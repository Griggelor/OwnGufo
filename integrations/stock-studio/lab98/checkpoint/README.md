# P05 · Nano-Checkpoint und Rücknahme auf dem Host

Aus dem Verzeichnis `integrations/stock-studio` mit `python3 -I -B lab98/checkpoint/host.py G88_ROOT` starten. Das Argument bezeichnet den gepatchten Quellbaum mit `src/`. G++ mit C++20, ASan und UBSan ist nötig. LeakSanitizer ist wegen der überwachten Laufumgebung deaktiviert. Temporäre Programmdateien werden entfernt.

## Was tatsächlich ausgeführt wird

[host.py](host.py) bindet nach SHA-256-Prüfung die unveränderten Zeilenoperationen aus [vram88.hip](../../lab88/vram/vram88.hip) mit den G88-Quellen unter `src/models/nemochonk_nano` zusammen. Das Programm führt `StateLayout`, `Covered`, `BeginRestore`, `CopyRowsIn`, `LoadPrivatePiece`, `Validate` und `Invalidate` aus. Die alten Prüfungen der kopierten Zeilenmuster und der Größenrechnung bleiben getrennt.

Die zwei Zeilensegmente der HIP-Probe werden über Zahl und Länge ihrer Komponenten mit dem Nano-Layout abgeglichen. Der Hostversuch verwendet 257 Positionen, davon 256 MTP-Zeilen, mit 40 synthetisch angeordneten Blöcken analog [Layoutprüfung](../../lab88/layout/README.md). Zusammen 35.674.176 Nutzbytes in 94 Komponenten.

- 24 Zeilenbereiche für Key, Value und Index-Key der acht MQA-Blöcke sowie drei für MTP.
- 64 private Bereiche für GDP-Zustand und Faltungsverlauf. Der Test lädt die beiden Hälften jedes Faltungsverlaufs in umgekehrter Reihenfolge.
- Metadaten mit Position und Versionen, Logits und letzter MTP-Hidden-Vektor.

Hostpuffer ersetzen Geräteadressen, die Modellbelegung und HIP-Streams. Die Testhülle modelliert Besitz ganzer unveränderlicher Komponenten, Schlüssel für Modellladung, Präfix, Entwurf und Generation, Nutzdatenbudget und Veröffentlichung. Sie hält eine Referenz bis zum Ende des Lesens. Es gibt keinen echten Seitenpool, keine parallele Ausführung und keine Gerätezuweisung.

## Befunde und Freigabegrenze

Jede der 94 einzeln ausgelassenen Komponenten verhindert die Validierung. Eine doppelte Positionskennung scheitert vor dem Überschreiben. Vier abweichende Identitäten sperrt die Testhülle. Fehler im zweiten Sicherungssegment, abgebrochene private Sicherung, fehlende Abschlussbestätigung und ein Byte zu wenig Nutzdatenbudget lassen die alte Generation lesbar.

Beim Restore prüft der Versuch Ausfall vor dem zweiten Segment, eine fehlende MTP-Value-Zeile, Abbruch nach vollständigem Einreichen, fehlgeschlagene Synchronisation, falsche Position und Überlauf des privaten Bereichs. Der erste Fall zeigt bereits überschriebene Daten und `restoring=true` bei `failed=false`. Der Fehler liegt außerhalb der Adaptermethode. Ein erneuter Restore bleibt gesperrt. Schlägt auch die Synchronisation beim Invalidieren fehl, bleibt die Sitzung gesperrt. Erst nach bestätigter Invalidierung wird auf denselben Puffern eine andere Generation wiederhergestellt und Byte für Byte geprüft.

Ein gezielter Bitwechsel im letzten MTP-Hidden-Byte passiert die strukturelle Validierung. Der zusätzliche Bytevergleich der Testhülle erkennt ihn vor Veröffentlichung. Eine vollständige Bereichsabdeckung allein beweist weder korrekten Transfer noch richtige Folgelogits.

**Keine Freigabe.** Zuerst muss P04 auf der Zielhardware relevante Snapshot- oder Restore-Zeit zeigen. Vor einem Geräteversuch fehlen reale Eigentumsübergänge für geliehene und geteilte Seiten, Entwurfspuffer außerhalb des Layouts, Modell- und Bildidentität, abgebrochene Transfers mit ausstehenden Zugriffen sowie alle Reserven einschließlich temporärer Kopien. Vor Aktivierung außerdem auf dem Gerät nach Restore und Neuberechnung dieselben ersten beiden Folgeschritte vergleichen. Bei unbestätigter Synchronisation kein Zugriff und keine Freigabe betroffener Puffer. Der Server bleibt unverändert.

## Gegenprüfung am G88-Aufrufer

Für den untersuchten Abbruch ist im bestehenden Nano-RAM-Pfad eine Sperre vorhanden. Der äußere Callback der HIP-Teilprobe ist kein Serverpfad.

- `src/serving/text/component_text_cache.cpp` um Zeile 2800 ruft `BeginSharedRestore` auf, für Nano über die Standardimplementierung von `src/runtime/cache/adapter.hpp` mit `BeginRestore`. Die Quellreferenzen leben über den Kopierblock hinaus. Erst nach `TransferBatch::Finish` und erfolgreichem `Validate` wird der Restore als erfolgreich markiert.
- `src/serving/text/component_cache_support.hpp` prüft mit `Check` jedes Warteergebnis. Ausstehende Aufträge warten beim Abwickeln im Destruktor aus `src/runtime/cache/completion.cpp`. Die Laborprüfung kompiliert diese drei Originalteile separat. Ein Fehler bei der zweiten Einreichung lässt den ersten Auftrag auslaufen. Ein erst beim zweiten Warten gemeldeter Fehler lässt auch den dritten Auftrag auslaufen. Die Testsignale prüfen dabei jeweils die Lebenszeit von Stream und Quellbesitzer. In beiden Fällen wird die nachfolgende Validierung übersprungen.
- Der Fehlerzweig in `component_text_cache.cpp` um Zeile 3052 invalidiert unabhängig von `failed`. Bei Fehlschlag wirft er weiter. Sonst kann ein anderer Kandidat oder ein kalter Start folgen. `NemoChonkSlot::IsValid` in `nemochonk_cache_adapter.hpp` verlangt sowohl `!restoring` als auch `!failed`. `src/runtime/cache/slot.cpp` verweigert den Commit ungültiger Slots und invalidiert nicht bestätigte Leases. Bei fehlgeschlagener Invalidierung verwirft der Lease-Zustand den Slot. `ReconcileComponentState` in `nemochonk_runner.cpp` prüft die tatsächliche Sitzungsposition.

Die Prüfung des gesamten Aufrufwegs ist eine Quellprüfung. Nur die benannten Fragmente laufen auf dem Host. Insbesondere muss ein echtes HIP-Warteergebnis auch im Fehlerfall alle Zugriffe beendet haben. Das verlangt der Vertrag aus `completion.hpp`. Die Testsignale können dessen Einhaltung durch einen Treiber nicht belegen.
