# G88 · Kalte und warme Chatfolgen aus lokalen Gufo-Logs

[A07, A08, P03, P04](../../BACKLOG.md) · [Vergleichsprotokoll](../../lab96/references/COMPARE.md) · [Frühere Chatmessungen](../../G86.md#chatmessungen-und-lemonade-mit-gufo-046) · [Auswerter](../../warm88.py)

Der Auswerter liest ein bereits vorhandenes, lokal gespeichertes Gufo-Serverprotokoll im normalen Info-Format. Die nativen HTTP-Zeilen dürfen in einem Lemonade- oder Adapterprotokoll eingebettet sein. Protokolle mit ausschließlich Client-Telemetrie oder SSE-Nutzdaten reichen dafür nicht. Kein Serverstart, keine neue Anfrage und kein inhaltliches Tracing. Für Vergleiche pro Modell und Messserie eine eigene Datei verwenden.

Im Adapter-Verzeichnis unter Windows starten. Ohne Argument die Logdatei ins Fenster ziehen und Enter drücken. Eine Eingabedatei als erstes Argument ist ebenfalls möglich.

```bat
runtime\python.exe -I -B runtime\warm88.py --check-install
runtime\python.exe -I -B runtime\warm88.py
runtime\python.exe -I -B runtime\warm88.py "C:\Messung\Gufo Chat.log"
```

Der bereinigte Bericht `G88-Warm-*.json` entsteht neben der Eingabe. Alternativ hinter dem Eingabepfad `--stdout` für reine JSON-Ausgabe oder `--out "Bericht.json"` angeben. Bestehende Zieldateien bleiben erhalten. Nur den bereinigten Bericht weitergeben. Im Bericht stehen Zahlen und feste Kategorien. Request-IDs, Zeitstempel, Modellnamen, Pfade, Tokenfolgen, Antworttexte und Bilddaten werden nicht exportiert.

## Messgrenzen

- Die Analyse verbindet `event=received` mit `event=completed` für POST auf `/v1/chat/completions` bzw. `/api/v1/chat/completions`. Andere Endpunkte wie Tokenisierung zählen nicht. `counts.http_400` enthält alle entsprechenden Abweisungen. `context_400` verlangt zusätzlich `error_code=context_length_exceeded`. Ein vom Adapter gezählter Prompt ohne verbleibenden Platz erscheint getrennt unter `adapter_no_room`.
- Nur unmittelbar aufeinanderfolgende Kontextablehnungen am gleichen Endpunkt mit höchstens zehn Sekunden belegbarer Pause und anschließender erfolgreicher Antwort bilden eine mögliche Wiederholungsfolge. Der Prozesswechsel, andere Fehler, parallele Anfragen und widersprüchliche Uhrzeiten unterbrechen die Zuordnung. Gleiche Benutzerabsicht, gleiches Modell, Kürzung oder unveränderte Bilder sind damit nicht belegt. Bei fehlender Empfangszeile bleibt nur die einzelne HTTP-Dauer verfügbar.
- `before_success_ms` bezeichnet das Intervall vom ersten serverseitigen Empfang bis zum Empfang der erfolgreichen Anfrage. `first_to_http_end_ms` reicht bis zum Abschluss ihres HTTP-Transfers. Beide Grenzen berücksichtigen die Zeitauflösung der Logzeilen und die auf 0,1 ms gerundeten Serverdauern. Der innere Zeitstempel hat Vorrang. Gufo schreibt typischerweise nur volle Sekunden. Eine externe Protokolluhr kann zusätzlich verzögert sein. `failed_engine_ms` summiert die gemeldete Serverzeit der Ablehnungen ohne die Pausen.
- `ttft_ms` ist die Zeit der erfolgreichen Anfrage bis zur ersten Tokenwahl laut Engine. Sie startet an einer anderen Stelle als die HTTP-Messung. Nur explizite `client_ms` und `client_ttft_ms` auf der Abschlusszeile gelten als Clientmessung. Sie fehlen im üblichen Serverprotokoll. Weder der erste gesendete Netzwerkblock noch die sichtbare erste Ausgabe lässt sich aus der Enginezeit ableiten.
- `by_class` trennt Ladevorgang, Promptumfang bis 8.192, ab 65.536 und dazwischen, Wiederverwendung, Antwortlänge unter bzw. ab 256 Ausgabetokens sowie Stoppgrund. `memory` lässt Live-Fortsetzung und RAM-Wiederherstellung offen. Erst `cache_reuse` unterscheidet beides. Die Summe aus `prefill_tokens` und `cached_tokens` muss exakt zum Prompt passen. Der Adapterzähler kann wegen des abgeglichenen Sitzungspräfixes abweichen. Medien, Ausgabebudget, reale bzw. reservierte Cachebytes und Snapshotzeiten werden nur bei vorliegenden Feldern übernommen. `requested_minus_capacity` ist ein rechnerischer Überhang, keine Vorhersage des HTTP-Status.
- `malformed` und `incomplete` führen zu Exitcode 2. `ambiguous` bezeichnet unter anderem parallele oder zeitlich widersprüchliche Vorgänge. Abbrüche und Streamfehler bleiben von den erfolgreichen Antworten getrennt. Es werden höchstens 65.536 Zeichen je Zeile und 10.000 Chatvorgänge verarbeitet. Die Datei wird zeilenweise gelesen. Die Beurteilung einer gültigen Rückmeldung ist unabhängig vom Erfolg der ursprünglichen Anfragen.

## Gegenprobe und offene Prüfungen

`python3 -B lab98/warm/test_warm.py -v` im Studio-Integrationsverzeichnis führt zehn lokale Tests aus. Aus den veröffentlichten Einzelzahlen, mit künstlichen IDs und Zeitstempeln, ergeben sich folgende Werte. Die sechs synthetischen Kontextfehler haben zusammen 458,2 ms Serverzeit. Dies ist eine Nachrechnung und kein erneuter Gerätetest.

| Größe | G86 | Gufo 0.46 |
|---|---:|---:|
| Letzte drei erfolgreiche Antworten | 791 Tokens | 614 Tokens |
| Summe Ausgabe geteilt durch rekonstruierte Decodezeit | 59,1 t/s | 62,7 t/s |
| Angenommen je Ausgabe, letzte drei | 416 / 791 = 52,6 % | 337 / 614 = 54,9 % |
| Angenommen je Ausgabe, längste der letzten drei | 182 / 482 = 37,8 % | 206 / 432 = 47,7 % |

Jede rekonstruierte Dauer ist Ausgabe geteilt durch gerundete Einzelrate. `totals`, `last_three` und `longest_last_three` haben unterschiedliche Nenner. Eine einzelne Ausgabe ohne messbare Rate bleibt enthalten und sperrt die betreffende Ratenrechnung. `comparable` bleibt falsch. Die Fallzahlen belegen weder ein gemeinsames Präfix noch einen Geschwindigkeitsvorteil. Offen bleiben gepaarte Warmstarts mit 10, 19, 43 und längeren neuen Abschnitten, der echte Clientzeitpunkt, identische Medien und Gewichte, die ersten beiden Folgeprüfungen und der reale Grenzversuch mit 131.071, 131.072 und 131.073 angeforderten Positionen.
