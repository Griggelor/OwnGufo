# Labor 88 · Private Checkpoint-Daten

Die Hostprobe trennt die Daten einer privaten Komponente nach ihrem tatsächlichen Zugriff. Sie ergänzt die [Zeilenprobe](../rows/README.md). Aus `integrations/stock-studio` gegen den unveränderten Gufo-Stand 4da5cd873eee8af0baa9ff267770fa9ea1119518 ausführen.

```sh
python3 -I -B lab88/private/check.py /pfad/zu/clean-gufo
```

| Komponente | CPU-Zugriff | Im Versuch getrennt abgelegte Gerätedaten |
|---|---|---|
| Qwen4-DFlash2 | 64 Byte Header | 2.048 Zeilen zu 4.096 Byte, davon 0 bis 2.048 gültig |
| Qwen | 160 Byte Metadaten und vollständige Logits | Faltung, rekurrenter Zustand, PLE-Historie, MTP-Residual, Hidden-Zeilen und rohe Indexschlüssel |
| Nano | 64 Byte Metadaten | GDP-Zustand, Faltung, MTP-Hidden und Logits. Fehlende Logits erfordern Nullfüllung |

**Ein kurzes DFlash2-Fenster spart im vorhandenen Restore keine Transfergröße.** Bei einer gültigen Zeile überträgt die Capture-Logik 4.096 Byte, nullt die übrigen 8.384.512 Byte und setzt den Header. Load liest alle 8.388.608 Datenbytes zurück. Ein abweichendes Fensterende beim Speichern setzt die gültige Länge auf null. Die native Auswahl für die nächste Nutzung übernimmt bei falscher Kennung, abweichendem Ende oder 2.049 Zeilen kein Fenster. Daraus folgt keine Ablehnung des Gesamtcheckpoints.

**Vollständige Bereichsabdeckung allein reicht nicht.** Der [Qwen-Adapter](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/continuation_adapter.cpp#L630-L895) erfasst den Bereich vor dem Transfer. Beim injizierten Lesefehler liefert Covered bereits wahr. Der Fehlerstatus sperrt den nächsten Ladeversuch. [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_cache_adapter.cpp#L447-L478) erfasst ihn erst nach erfolgreicher Übergabe an Submit. In beiden Fällen muss der Besitzer auch den Abschluss der Übertragungen prüfen.

## Evidenz und Grenzen

Sieben Dateihashes sichern die Fragmente. Der Test kompiliert PrivateRegion, CapturePrivatePiece, LoadPrivatePiece, [LiveWindow und AwaitStored](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.cpp#L448-L468), die [Fensterauswahl](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/continuation_adapter.cpp#L1115-L1124) und [Nano CapturePrivateInto](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_cache_adapter.cpp#L212-L314). Die Methoden sind in kleine Testklassen eingebettet. Relative Indizes werden vor der Zeigeraddition geklammert. Instrumentierte CPU-Kopien prüfen die Bereichsgrenze. Transfer und Nullfüllung adressieren im getrennten Fall einen zweiten Vektor. Die logische Ansicht behält dort ein kontrolliertes Füllmuster. Eine pauschal als Gerätespeicher behandelte Ablage scheitert unter anderem am Header, am Transferziel und an der Nullfüllung.

GCC 14.2, Linux, C++20, UBSan. Letzter Lauf 11,0 s einschließlich Übersetzung. Elf Fensterfälle jeweils als vollständige Hostkopie und mit getrennten Teilkopien, 14 Qwen- und neun Nano-Gerätefälle sowie beide Metadatenpfade bestanden. Geprüft sind unter anderem die Naht bei Byte 63/64/65, der 2.112-Zeilen-Ring, verschiedene Fronten, ein In-Pass-Fenster und die Position 123.644. Zwei isolierte Mutationen ohne Nullfüllung bzw. mit um eine Zeile versetztem Ringanfang scheiterten beide am Bytevergleich. Die Mutationen sind im normalen Testlauf entfernt.

Synthetische Inhalte, reduzierte Qwen-Logit- und Zustandsfelder, simulierte Sitzungen, Ereignisse und synchrone Übertragungen. DFlash2-Fenster und Nano-Privatgrößen entsprechen der gepinnten Geometrie. Kein vollständiger Modellzustand, kein Nachweis von GPU-Residenz, Nebenläufigkeit, Durchsatz oder Speicherersparnis. Server und Quellbaum bleiben unverändert.
