# G88 · Nebenstrom, Graphen und NPU

[Aufträge K07, K10 und R05](../../BACKLOG.md) · [Gufo-Vergleich](../../lab97/GUFO.md) · [A04](../gpu/README.md)

**Ergebnis.** Die Gewichte der MTP-Eingangsprojektion wären vor dem nächsten Token lesbar. Die Projektion selbst benötigt die vorherige Auswahl. Für eine CU-Maske und einen HIP-Graphen fehlt ein Windows-Zeitprofil. Der vorhandene NPU-Packer verliert in einer Host-Gegenprobe Information. Kein neuer Gerätepfad und keine Freigabe.

Ab `integrations/stock-studio` mit einer vollständig gepatchten G88-Quelle unter Linux ausführen.

```sh
python3 -B lab98/streams/host.py /pfad/zur/G88-Quelle
```

[host.py](host.py) bindet Originalfunktionen aus G88 in [host.cpp](host.cpp) ein und prüft die Reihenfolge der betroffenen Aufrufe. Die Gerätelaufzeiten sind simuliert. g++ 14.2 mit C++20 sowie ein separater ASan/UBSan-Lauf mit `detect_leaks=0` bestanden. Für erste lokale Windows-Indizien bietet die im Paket enthaltene Gufo-CLI ab dem Paketverzeichnis zwei getrennte Abfragen.

```powershell
.\gufo\gufo.exe diagnose --section gpu --json
.\gufo\gufo.exe diagnose --section npu --json
```

Laut `src/cli/src/diagnose/machine.rs` meldet die erste Abfrage unter anderem Architektur, `computeUnits` und gegebenenfalls `hipDeviceIndex`. Die GPU-Diagnose kann einen Pinning-Test ausführen. Die zweite prüft XRT und meldet Gerätezahl sowie gegebenenfalls `xrtDevice`. Beide Abfragen wurden hier nur im Quellcode geprüft. Sie laden kein Nano-Modell. Für die Auswertung genügen diese Felder und der jeweilige Status.

## K07 · Maske und MTP-Vorladen getrennt prüfen

- G88 erzeugt in `Engine::Load` zuerst zwei nicht blockierende Streams, prüft einmal `StreamsConcurrent` und legt den Indexstrom später an. Der Hosttest prüft die reale Auswertelogik aus `hip/nemochonk_prefetch.hip` mit drei unzulässigen Streamkombinationen, acht simulierten Antwortmustern und acht Fehlerstellen. Nur Start und Antwort ohne Zeitüberschreitung bestehen. Beide Abfragen zwischen den Starts sind relevant. Die Prüfung umfasst weder Last noch den späteren Indexstrom. `queue_policy` meldet explizit unbekannte Parallelität. Der alte Schalter für drei Queues gehört zu Gufo 0.45.0.
- Beim Decode erhält der Expertenstrom über `fork_ev_` die HC-Eingabe. Router und `latent_down` laufen vor Up und Down. Bei zurückgehaltenen Einzelzeilen kann ein zweiter Fork nach der MQA-Auswahl oder `GdpWaitPairs` vorgeschaltet sein. Vor dem Zusammenführen wartet der Hauptstrom auf `lat_ev_`. Der Indexstrom liefert über `idx_ev_` die Gewichte zur Auswahl. Die Wiederverwendung von `fork_ev_` verlangt, dass die zugehörige Warteoperation jeweils vor der nächsten Aufzeichnung eingereiht wird. Ein begrenztes Warten auf den GDP-Zähler ersetzt keinen dieser Datenübergänge.
- Erst auf dem Windows-Ziel die Zahl aus den HIP-Geräteeigenschaften und die tatsächlich unterstützte Masken-API der geladenen DLL feststellen. Den [Gufo-Versuch mit 16 aus 20](../../lab97/GUFO.md) nur bei passender Meldung separat testen, angeforderte und zurückgelesene Maske vergleichen und Parallelität unter Last prüfen. Ohne Unterstützung oder bei Fehlern beim Einrichten unmaskiert bleiben. Bei fehlender Überlappung keine zusätzlichen Wartepfade aktivieren. A04 liefert Stichproben zu `hold`, `fork`, `side`, `wait` und `iwait`. Diese Zeiten überschneiden sich.
- Im Sampling ruft der Planer `MtpDraftLanes` auf. Ein eigener Folgeversuch könnte unmittelbar vor der vorhandenen Wartephase einen begrenzten Anfang von `mtp_eh_proj_.qs` auf dem Nebenstrom lesen. Nur die unveränderlichen Gewichte gehören der Engine bis zum Entladen. Der Destruktor wartet dort auch auf ausstehendes Vorladen. Die nächste Auswahl einschließlich Abbruch steht zu diesem Zeitpunkt noch aus. Fehlvorladungen mitzählen. Die 16 Hostkombinationen aus Bereitschaft, einmaliger Übergabe und lokalen oder fremden offenen Verifikationen zeigen, wann `BeginPass` das Warten auslassen darf. Eine neue Synchronisation würde den Vergleich verfälschen.

## K10 · Unveränderte Breite schützt keine Adresse

Die vorhandene Hilfsklasse `src/runtime/hip/detail/hip_graph_decode_executor.hpp` wird von Nano aktuell nicht benutzt. Der Hosttest bindet zwei lebende Speicherorte an dieselbe synthetische Breite. Mit unverändertem Schlüssel erreicht der zweite Start noch den ersten Ort. Geänderte Ausführungs- oder Arbeitsidentität sperrt den Start. Für eine neue Aufnahme ist ein Reset erforderlich. Der Test prüft vier HIP-Fehler und eine Ausnahme während der Aufnahme. Nach einem Startfehler bleibt die Aufnahme gültig markiert. Ungeprüftes Wiederholen könnte Zustandsänderungen verdoppeln.

Ein künftiger Versuch müsste die Aufzeichnung auf einen Abschnitt mit festen Puffern begrenzen. Token-IDs als Startargumente, Position, Zeilen, Baumform, Filter, wechselnde GDP-Logs, Replay und Zählerziele müssen zum jeweiligen Start passen. `Session::BackRows` und `BackMtpRows` können Schreibseiten vorab umlegen. Das Scratch-Feld `phase` teilt Mixer und FFN denselben Speicher zu. Nur die separaten Decode-Expertenbereiche dürfen daneben laufen. Vor Restore, Abbruch, Speicherwechsel oder Freigabe alte Arbeit abschließen und betroffene Bindungen verwerfen.

Eine Windows-Zeitleiste muss CPU-Einreichung, tatsächlich leere GPU-Abschnitte und die beteiligten Streams gemeinsam zeigen. Die Differenz von Hostzeit und A04-Zeiten reicht wegen Überlappung und Stichproben nicht aus. Aufnahme, Aktualisierungen, Fehlschläge und den zusätzlichen Speicher in den Vergleich kompletter Antworten einbeziehen.

## R05 · Gegenprobe für die MTP-Projektion

Die GPU erzeugt `sc.hid` erst aus Token und vorherigem Hidden State. `mtp_eh_proj_` produziert `sc.mx`, das unmittelbar in Normalisierung, Experten und Residuum eingeht. Die beiden Zeilenabstände sind 12.352 und 3.136 Floats für 6.144 Eingaben und 3.072 Ausgaben. Ein direkter Wechsel zu den dicht angeordneten Hostzeilen von `Q8Gemm` wäre bereits bei der zweiten Zeile falsch.

Für diese Dimensionen zählen `Upload`, `Plan` und `Pack` aus `src/platform/npu/q8_gemm.cpp` 20.054.016 Byte gepackte Gewichte. Eine Zeile belegt 417.792 Byte Eingabe und 98.304 Byte Ergebnis in den Transferpuffern. Diese Nutzbereiche sind keine gemessenen Transferzeiten. Zusätzlich wären die erzeugten GPU-Werte dem Host zugänglich zu machen und die Ergebnisse vor der Wiederverwendung des Scratch-Bereichs zurückzugeben. Die aktuelle XRT-Reihenfolge ist Packen, `ToDevice`, Start und Warten, `FromDevice`, Hostkopie und Entpacken. Der eingebaute NPU-Timer umfasst nur Start und Warten.

Die synthetische erste Ausgabe hat genau ein Gewicht 1 an Stelle 1. Bei Eingabe 1 an Stelle 0 unterscheiden sich die FP32-Referenzen für 0 und ±2⁻¹⁷ an Stelle 1. Der echte Packer erzeugt identische Daten und Skalierungen für alle drei Fälle. ±2⁻¹⁴ unterscheidet er. Damit kann dieser Pfad nicht allgemein dieselben Werte garantieren. Ein positives XRT-Ergebnis oder der separate 2-MiB-Pfadtest belegt weder einen gemeinsam nutzbaren HIP/XRT-Puffer noch eine unabhängige Aufgabe. Erst bei einem anderen, nachweislich unabhängigen Kandidaten wären Gerätestart, Kopien, Synchronisation, Abbruch und Ergebnisvergleich gemeinsam zu messen.
