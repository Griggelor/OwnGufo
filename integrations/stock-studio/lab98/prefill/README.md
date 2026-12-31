# G88 · Speicherbesitz und Prefill

[Backlog](../../BACKLOG.md) · [Korrektur](../../native88/scratch.py) · [Flash-Plan](../../budget67.py) · [Tests](../../test_flash88.py)

## Reproduktion

Unter Linux ab `integrations/stock-studio`, mit g++ 14.2 und C++20. Beide Quellbäume müssen vollständig mit ihrer jeweiligen Generation gepatcht sein. Die Reihenfolge ist wichtig. Der erste Baum muss die alte Fehlerklasse reproduzieren. Das Labor liest die Quellen und kompiliert Ausschnitte in einem temporären Verzeichnis.

```sh
python3 -B lab98/prefill/host.py /pfad/zu/G87 /pfad/zu/G88
python3 -B -m unittest -q test_flash70 test_flash72 test_flash73 test_flash80r test_flash81 test_flash_events88 test_flash88 test_budget67 test_budget82 test_g70
```

Der zweite Lauf umfasste 80 Tests. 79 bestanden, der echte Windows-Ereignisabruf blieb unter Linux aus. Das Labor öffnet keine Modellnutzdaten und startet weder HIP noch einen Modellserver.

## R01 · Lebensdauer von Nano-Scratch

Im G87-Konstruktor von `Engine::Scratch` erhält der Decode-Puffer `lup` eine eigene Geräteanforderung. Die Freigabeliste übersprang ihn. Drei Konstruktionen und Destruktionen mit je 16 Zeilen hinterließen im simulierten Heap exakt drei dieser Puffer mit zusammen 602.112 Byte. Bei einem Fehler in der dritten Geräteanforderung blieben außerdem zwei frühere Zuteilungen und ein Ereignis bestehen. Der Konstruktor war zu diesem Zeitpunkt noch unvollständig, sein Destruktor lief daher nicht.

G88 konstruiert zuerst ein leeres Objekt, setzt die Besitzflags vor dem ersten Erwerb und gibt `lup` mit den anderen eigenen Puffern frei. Ereignis und MoE-Arbeitsbereich wechseln erst nach Erfolg in das Objekt. Der Test lässt den Treiber bei Fehlschlägen absichtlich unbrauchbare Ausgabezeiger schreiben. Geliehene Scores und MoE-Puffer verbleiben beim schmalen Eigentümer, die breiten Zeilen bei ihrer Arena.

- Der Lauf nutzt den echten Pfad durch `BufferSink`, `AllocateDevice` und `strict68::Device`. Gate, HIP, Host-Pins und Ereignisse sind simuliert. Jede doppelte oder fremde Freigabe bricht den Test ab.
- Zehn Wiederholungen mit je einem Decode- und Prefill-Objekt, 70 Fehler an Geräte- und Arena-Anforderungen sowie drei Fehler beim Ereignis, Host-Pin oder Gate endeten ohne offene eigene Ressourcen. Der Aufrufzähler von `hipMallocManaged` blieb null.
- Die echte äußere Prefill-Schleife und ihre Abbruchprüfung laufen mit simulierten Schichten, Ereignissen und Wartefunktionen. Bei 32.769 Zeilen und den Abfragepositionen 1, 2, 40, 41 und 80 wurden Abbruchsignal und Ausnahme des Rückrufs je einmal injiziert. Alle zehn Fälle räumten genau einmal auf und ließen einen Neustart mit neuer Sitzung zu.

Der Test weist die Verantwortung für einzelne Zuteilungen nach. Treiberresidenz, verspätete Fehler, Host-Commit und offene native Handles müssen auf dem Zielgerät separat über Laden, Abbruch, Entladen und Neustart gemessen werden. StrictVRAM bleibt unverändert. Aus den Befunden folgt keine Ursache für frühere Windows-Stillstände.

## P01 · Passgrenzen und Puffer

Die Tabelle zeigt den echten `PlanPassRows` mit residenten Experten, freiem Passlimit wie angegeben und ohne zusätzliche Aufnahmegrenzen. Die letzte Spalte zählt pro MQA-Block mögliche Zeilen ab einem Passanfang von 49.152 Positionen. Erst die Ausführung entscheidet über Filterwahl und Rückfall.

| Präfix | Neue Zeilen | Limit | Aufteilung | Filterkandidaten |
|---:|---:|---:|---|---:|
| 0 | 1.585 | 32.768 | 1.585 | 0 |
| 0 | 16.384 | 32.768 | 16.384 | 0 |
| 0 | 32.768 | 32.768 | 32.768 | 0 |
| 0 | 128.000 | 32.768 | 3 × 32.768 + 29.696 | 62.464 |
| 0 | 128.000 | 4.096 | 31 × 4.096 + 1.024 | 78.848 |
| 126.976 | 4.096 | 32.768 | 4.096 | 4.096 |

Bei 131.072 Kontextpositionen zählt der originale `CountingSink` für 5.632 residente Zeilen 1.931.499.520 Gerätebytes. Der zusätzliche breite Satz für 32.768 Zeilen braucht nach der 256-Byte-Ausrichtung 9.630.920.704 Byte. Beide nutzen denselben Score-Puffer von 256 MiB und denselben MoE-Arbeitsbereich. Die beiden Token-Stagingpuffer benötigen zusammen 153.600 gepinnte Hostbytes. Das sind Teilbeträge bei verfügbarer breiter Belegung. Modell, Decode, andere Sitzungsdaten und Treiberkosten fehlen.

Drei weitere Fälle prüfen die Abdeckung von Aufnahmen innerhalb eines Passes. Neun Gegenproben prüfen die vorhandene G84-Reparatur bei Lücken und ungültigen Ergebnissen, unter anderem 256 gegen 257 betroffene Zeilen und vier gegen fünf getrennte Bereiche. Für reale Kosten fehlen die einzelnen Zeiten von Index, Projektionen, Schlusszeilen, MTP und Rückfall einschließlich des letzten Teilblocks und der Zeit bis zum ersten Token.

## P02 · Wann zwei Kacheln Gewichte teilen könnten

G88 verwendet im F16-Pfad für bis zu 32.768 Zeilen bereits dieselbe Gruppierung für Up und Down. F16Fold teilt diese Eigenschaft, F16x2 und größere Aufrufe gruppieren erneut. Eine zusätzliche Wiederverwendung dekodierter Gewichte müsste innerhalb derselben Projektion stattfinden.

`MoeGroupKernel` ordnet nach der Zahl von 16er-Fragmenten. 97 bis 111 Zeilen liegen in derselben Klasse wie 112 volle Zeilen. Der Reg-W-Kernel teilt Up bei 1.536 Eingabezeilen in zwei Starts. Eine Arbeitseinheit deckt 256 Ausgabespalten ab, daher hat eine Up-Kachel 16 Teile und eine Down-Kachel drei. Aufeinanderfolgende Einheiten bearbeiten gewöhnlich verschiedene Teile. Das Hostmodell paart nur benachbarte volle Kacheln desselben Experten mit gleichem Ausgabeteil und lückenlosen Offsets innerhalb einer Grenze. Die Grenze ist ein synthetisches Ausschlussmerkmal. Im Gerätecode ist dafür noch kein Nachweis vorgesehen.

14 Grenzfälle einschließlich Resten und ungeraden Anzahlen deckten jede Eingabezeile genau einmal ab. Bei gleichmäßig verteilter synthetischer Auswahl von zehn aus 512 Experten gab es bis 5.632 Zeilen kein Paar. Bei 16.384 waren es 512 aus 1.536 Kacheln, bei 29.696 und 32.768 jeweils 1.024 aus 3.072 Kacheln. Diese Verteilung sagt nichts über reale Routerlast aus.

Ein zweiter vollständiger, doppelt gepufferter Aktivierungssatz erhöhte den lokalen Speicher von 32.256 auf 64.512 Byte je Block. Vor einem Eingriff sind die Vergabe der Arbeitseinheiten, Registerdruck, reale Paarhäufigkeit und der Vergleich an Bildgrenzen zu prüfen. Die bestehende `FinalRows`-Logik hält mit geladenem MTP alle Zeilen vor. Sechs Kontrollen mit 767, 768 und 769 Zeilen und zwei Aufnahmen bestätigen den Unterschied zur möglichen Verkürzung ohne MTP. Daher bleiben beide GPU-Pfade unverändert, bis Folgelogits, letzte Zustände, Rundungsreihenfolge und Laufzeit auf dem Gerät verglichen sind.

## R03 · Flash Next bleibt offline

Der Offlineplan weist bei vollständigem und passendem Verzeichnis für Zielmodell, Drafter und Vision getrennte Rücknahmeszenarien aus. Voraussetzung ist ein Kontext innerhalb der Metadaten mit Platz für mindestens eine Ankerzeile zusätzlich zur angenommenen Tiefe. Die Laufzeit verlangt außerdem `depth < max_verify`. Der Plan kennt weder die tatsächlich gewählte Tiefe noch die aktuelle Belegung.

| Tiefe | Logische Byte | Dedizierte Heap-Byte bei einzelner Rundung |
|---:|---:|---:|
| 1 | 118.038.528 | 119.537.664 |
| 3 | 130.010.112 | 132.120.576 |
| 7 | 153.953.280 | 157.286.400 |

Pro Zeile speichert der Quellstand für 36 lineare Schichten die Faltung und für das Modell die PLE-Historie. Die erste Zeile enthält zusätzlich den vollen rekurrenten Zustand, jede weitere nur die FP32-Daten für dessen Wiederherstellung. Eine Folgezeile benötigt insgesamt 5.985.792 Byte. Der Hosttest kompiliert `Executor::RollbackBytes`, `EnsureRollback`, `GdnRollbackRowFloats`, `DeviceHeapBytes` und `Dflash2::StateBytes`. Er simuliert die tatsächlichen Einzelanforderungen, Ablehnung, erneuten Versuch und Erhalt der bisherigen Zeiger. Bei 131.072 Positionen ergeben sich separat 3.221.225.472 Byte für den Ziel-KV und bei DFlash2 zusätzlich 64.557.056 Byte für dessen Zustand.

Für jede Tiefe N geben `device_rollback_N_request_bytes` und `device_rollback_N_heap_if_dedicated_bytes` die beiden Beträge an. Die Felder `device_if_rollback_N_subset_bytes` und `device_if_rollback_N_vision_subset_bytes` enthalten jeweils den bisherigen Teilbetrag aus Bereitschaft und Sitzungszustand, die separat gerundeten Zuteilungen und im zweiten Fall zusätzlich das bisherige Vision-Wachstum. Die zugehörigen `reference_device_if_rollback_N…_excess_bytes` vergleichen jeweils nur dieses Szenario mit der festen Referenz. Alternativen und Checkpoints dürfen nicht aufsummiert werden.

Bei unbekannter Geometrie, fehlenden Komponenten oder zu großem Kontext fehlen diese Beträge. Die bisherigen Statusfelder, `plan_complete=0`, die unbekannten Spitzenwerte und die Startsperre bleiben erhalten. Es gibt keine Aussage über reale freie Kapazität, die Ursache des Stillstands oder eine Freigabe.
