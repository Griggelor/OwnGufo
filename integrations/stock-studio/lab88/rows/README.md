# Labor 88 · Qwen4-Zeilentransfer

[check.py](check.py) kompiliert Auszüge des unveränderten [Gufo-Adapters](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/continuation_adapter.cpp#L896-L1036) zweimal. Der Dateihash ist gebunden. Die zweite Fassung wählt die Kopierrichtung anhand des Zieltyps im Testauftrag. Quellbaum und ausgelieferter Server bleiben unverändert.

Unter Linux ab `integrations/stock-studio` ausführen. `CLEAN` ist der unveränderte Checkout 4da5cd87.

```sh
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab88/rows/check.py "$CLEAN"
```

| Variante | Host-Rundläufe | Geräte-Rundläufe im Testmodell | Unverträgliche Geräterouten |
|---|---:|---:|---:|
| Unveränderte Methoden mit simulierten Aufrufen | 14 | 0 | 12 |
| Getrennte Übertragungsrichtungen | 14 | 12 | 0 |

K, V und gepoolte K jeweils für Hauptmodell und MTP, mit YaRN-Faktor 1 und 4. Die beiden Token-Fälle bleiben auf dem Host. Im simulierten Gerätepfad wird der Umweg über die Abfrage einer registrierten Hostadresse und den temporären Host-Transfer für native K-Zeilen vermieden. Der bestehende Aufruf zur Rückrotation muss sein Ergebnis unmittelbar in den Gerätepuffer schreiben. Ein verändertes Bitmuster des Ersatzkernels erkennt eine fälschliche Rohkopie. Der Test umfasst Teilbereiche, ungeänderte Ränder, abweichende Entwurfsgrenzen, ungültige Längen, fehlende Zielseiten, Fehler beim Kopieren und beim Kernelstart sowie die Ablehnung eines zweiten Versuchs im fehlgeschlagenen Restore.

ASan/UBSan und explizite Vergleichswerte. Im ersten Aufbau war die Simulation des Zieltyps nicht gesetzt. Die negative Vergleichsprobe schlug wie erwartet an. Nach Korrektur des Testaufbaus sind beide Varianten wie oben reproduziert. Die Fehler der ersten Variante sind absichtlich inkompatible Puffer im Simulator. Sie belegen keinen solchen Fehler im normalen Gufo-Betrieb.

**Grenze.** Das Experiment nutzt pro Transfer einen unveränderlichen Speichertyp, synchrone Ersatzaufrufe und kleine Puffer. Der produktive Pool muss den Typ vom tatsächlichen Eigentümer erben und dessen Lebensdauer bis zum Abschluss der Kopie sichern. Die Prüfung deckt weder die numerische RoPE-Umrechnung noch konkurrierende Streams, vollständige private Zustände, DFlash-Fenster oder den Windows-Treiber ab. Das [separate HIP-Programm](../vram/vram88.hip) prüft den Transport synthetischer Zeilen auf dem Zielgerät, ohne Aufruf dieser Adaptermethoden.
