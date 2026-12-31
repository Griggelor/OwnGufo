# G87 · Kurze Kopien gegen MTP

Die G86-Langprobe ergab 65 angenommene Tokens aus 40 Dreierkopien und 70 aus zehn Siebenerkopien. Die Gruppen hatten unterschiedliche Voraussetzungen. Dieser Versuch vergleicht MTP und Kopien deshalb nur an Positionen mit vorhandenem kurzem Treffer. Eine Beschleunigung auf der 8060S ist offen.

## Verhalten

Nach G86 zuerst `python3 native87/lookup.py <Buildbaum>` anwenden. Nur `OWNGUFO_LOOKUP87=1` beim Prozessstart aktiviert die Änderung. Ohne diesen Wert bleibt die Wahl von G86 erhalten. Die Messung über `OWNGUFO_TRACE73=1` ist unabhängig davon.

- Einzelner StrictVRAM-Schritt ohne Logprobs und ohne Guided-Objekt. MTP und Kopien sind erst nach den bestehenden Zustandsprüfungen möglich. Der Baumtest bleibt unverändert. Treffer ab 16 und weniger als drei verfügbare Folgetokens behalten die bisherige Länge.
- Für 8–11 und 12–15 übereinstimmende Tokens getrennt beginnen die Vergleiche mit Kopie, MTP, MTP, Kopie. Nur tatsächlich ausgeführte Runden trainieren. Jede achte Runde prüft die Alternative. Zwei vollständige Kopien der aktuellen Breite erhöhen 3 auf 5 oder 5 auf 7. Teiltreffer reduzieren auf 3, ab fünf angenommenen Tokens auf 5. Verfügbare Folge, Kontext und Budget begrenzen den Vorschlag. Der Batchplaner trifft weiterhin seine eigene Auswahl.
- Pro Quelle und Gruppe werden bisherige Mikrosekunden und ausgegebene Tokens vor jedem neuen Messwert mit 7/8 gewichtet. MTP gewinnt bei mehr als 5 % geringeren Mikrosekunden pro ausgegebenem Token. Das sind zu prüfende Heuristiken. Das Muster ist kein randomisiertes Experiment. Eine Rücksetzung des Slot-Feedbacks löscht auch diese Daten.
- Die Wahl liegt vor jeder Ziehung des aktuellen Vorschlags. Kopien behalten die Punktverteilung mit Wahrscheinlichkeit 1. MTP läuft über den normalen Planer und die originale Ziehung. Der Verifier bleibt zuständig. Die Wahl kann den RNG-Verbrauch und damit die konkrete Ausgabe bei gleichem Seed ändern. Laufzeitabhängigkeit verhindert eine Reproduzierbarkeitszusage mit eingeschalteter Regel.

## Messung

`event=nano_lookup87` erscheint nach dem Abschluss eines Schrittes mit Treffer im gesperrten Einzelpfad. `active` zeigt die erlaubte Aktivierung, `action=base` die bisherige Wahl, `copy` und `mtp` die Versuchsarme. `match` ist die Suffixlänge, `available` die auf maximal sieben begrenzte Kapazität und `requested` die gewünschte Kopierlänge vor dem Planer. Null bedeutet MTP. `ran_mtp` folgt dem zurückgekehrten Aufruf von MtpDraftLanes. `proposed` und `accepted` kommen aus dem Verifier. `emitted` zählt die tatsächlich veröffentlichten Selektionen inklusive Anker und ohne vorgehaltene Korrektur. `us` misst ab Feedback.Start nach Ankerwahl bis nach Runner-Finish. Für den Gesamtnutzen zusätzlich die Decodezeit vergleichen. `trained=1` setzt positive Zeit, Ausgabe und eine bestätigte Quelle voraus. MTP mit null Vorschlägen nach echter Berechnung zählt mit seiner Ausgabe und Zeit. Ein vor Finish abgebrochener Schritt liefert keinen Erfolgsdatensatz.

## Hostprüfung

Aus dem Studio-Verzeichnis mit einem unveränderten G86-Quellbaum ausführen.

```sh
python3 -B lab96/lookup/run.py /pfad/G86
python3 -B lab96/lookup/run.py /pfad/G86 --integrated /pfad/G87 --sanitize
```

Der zweite Aufruf extrahiert die Vorschlagslogik aus dem zusammengeführten Baum. Der Test kompiliert die echte Suche, Feedback, Begin, ProposeBatch, SampledDraftRow und BatchVerifyPlanner. GPU, Tokenizer und Zufallsquelle sind Testdoubles. Der Zielverifier und die Ausgabe werden nicht ausgeführt. Die Testfälle prüfen den Standard gegen G86, beide Versuchsarme, tatsächliche MTP-Aufrufe, ausgebliebene Ziehungen, Punktverteilungen, leere Vorschläge, Slot-Reset und Protokollierung. Im Labor kopiert die Hostfunktion isoliert 8–15 Tokens. Der reale Planer beschränkt diese Anfragen auf sieben. Für größere produktive Breiten müssten mindestens Verifikationsspeicher, Inline-IDs und die nur bis acht Zeilen befüllte Kostentabelle für eine Sitzung überprüft und erweitert werden.
