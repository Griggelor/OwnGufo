# Nano MTP G86 · Exakte Auswahl aus 2.048 Logits

[Overlay](../../native86/mtp.py) · [Prüfung](run.py) · [Referenz](probe.cpp)

## Welcher Aufruf sich ändert

Nach Sign-Vorauswahl und Q8-Nachrechnung rufen `MtpDraftTop` und `MtpDraftLanes` dieselbe HIP-Funktion `TopRowMapSmall` auf. Der gekoppelte Entwurf fordert acht Kandidaten an. Der Batch-Planer fordert bei positivem Temperaturwert 32 an und verwendet bei gemischten Gruppen das Maximum. Jede Zeile liest anschließend nur ihr eigenes Präfix. Das separate `ShortlistPick` für k=0, Kopiertreffer und die Zielverifikation bleiben unberührt.

| 2.048 Kandidaten je Zeile | G85 | G86 |
| --- | --- | --- |
| k=8 | Eine Wave pro Zeile, 64 Eingaben pro Thread | 32 Waves pro Zeile, zwei Eingaben pro Thread |
| k=32 | Pro aktiver Top-Zeile ein Radix-Kernel und ein Mapping-Kernel, auch bei gemischtem Batch | Ein gemeinsamer Start mit einem Block pro Zeile, inklusive Mapping |
| Übrige Formen | bisherige Auswahl | unverändert |

Jede Wave sortiert zwei Hälften gegenläufig und behält die obere Hälfte durch paarweises Maximum und bitonisches Mischen. Danach führt der Block 32 sortierte Teillisten in fünf Stufen zusammen. Ein verworfener Kandidat hat schon in seiner Teilliste mindestens k bessere Kandidaten. Den Rang bilden der bisherige FP32-Schlüssel und die invertierte Position. Bei Gleichstand gewinnt die frühere Position, auch bei ±0. Die Ausgabe liest das ursprüngliche FP32-Muster und die zugehörige Token-ID. NaN nimmt an der Wahl nicht teil. Sind zu wenige Einträge gültig, schreibt der Kernel die spezifizierten Leerwerte INT_MAX und −∞, ohne mit INT_MAX auf die ID-Tabelle zuzugreifen. Das bisherige separate Mapping prüft diesen Sonderfall nicht. Für die neuen Formen werden 2 bzw. 8 KiB statisches LDS pro Block deklariert.

## Nachweis und Grenzen

Ab `integrations/stock-studio` mit einem fertig gepatchten G85-Quellbaum unter Linux und g++ ausführen.

```sh
python3 -IB lab95/mtp/run.py /pfad/zu/G85
```

Der Test installiert das Overlay auf temporären CRLF-Kopien und verlangt Ablehnung veränderter oder bereits gepatchter Quellen. Er kompiliert den echten Dispatcher mit ersetzten Startausdrücken und prüft 1.608 Kombinationen. Die CPU-Probe führt den extrahierten Kernelkörper mit 1.024 kooperativen Kontexten pro Block aus. Sie simuliert XOR-Austausch und Barrieren. 26 Zeilen umfassen Einzelaufruf, Gruppen, Schutzbereiche, Zufallsbits, NaN, Unendlichkeiten, doppelte IDs, Gleichstände und konzentrierte Maxima. Eine unabhängige stabile Sortierung vergleicht IDs und FP32-Bits. Eine Mutation mit umgekehrter Gleichstandsregel muss fehlschlagen.

Der Host belegt weder HIP-Kompilierung noch Ressourcenbelegung, reale Synchronisation oder Zeitgewinn. Auf gfx1151 getrennt mit identischer Eingabe, Seed, Historie und Temperatur gegen G85 prüfen. Bei mehreren Sitzungen auch gemischte Gruppen einschließen. `event=nano_mtp86 k=8 phase=launch` bzw. `k=32` erscheint einmal pro Form beim Start. Erst ein erfolgreicher Synchronisationsabschluss, passende `nano_mtp`-Ereignisse und geprüfte Ergebnisse belegen den vollständigen Durchlauf. 32 Waves und fünf Barrieren kosten Zeit. Die reduzierte serielle Arbeit oder Startzahl allein entscheidet nicht über den Durchsatz.
