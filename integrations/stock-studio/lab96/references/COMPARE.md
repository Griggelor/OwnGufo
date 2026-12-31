# G87 mit lokalem Lemonade und Gufo 0.46 vergleichen

Ein Aufruf prüft genau eine synthetische Studio-Aufgabe. Das Programm startet weder einen Server noch ein Modell. Verwende einen bereits lokal geladenen Nano ohne Cloud-Weiterleitung und ohne externe Werkzeuge. Lemonade kann je nach Konfiguration beim Modellwechsel selbst Modelle laden. Gib deshalb die genaue ID des laufenden Modells an.

## Ablauf unter Windows

1. Vor dem Start von Lemonade in `Adapter` zuerst `Nano-Studio.cmd` ausführen. Für einen eigenen Langvergleich nach bestandener Kurzprüfung separat `Nano-Studio-Lang.cmd` verwenden. Bei Speicherstopp oder Fehler keine Last erhöhen. Die jeweiligen erfolgreichen Einzelberichte aufbewahren. Serien- und Laborberichte eignen sich dafür nicht.
2. OwnGufo beenden. Im lokalen Lemonade dieselben Nano-Gewichte, Q8_0-MTP, eine Sitzung, hohen Denkaufwand und Gufo 0.46 prüfen. Den Kontext für kurz auf 8.192 setzen, für lang auf 131.072. Vor jeder Messung den Promptcache leeren und alle anderen Anfragen beenden. Leistungseinstellungen, Treiber und Aufwärmzustand konstant halten.
3. `Nano-Referenz.cmd` öffnen. Den passenden lokalen JSON-Bericht ins Fenster ziehen, kurz oder lang wählen, Port, Pfad und Modell-ID prüfen. Der [Lemonade-Client](https://github.com/lemonade-sdk/lemonade#readme) zeigt Beispiele mit Port 13305 und den Pfaden `/v1` und `/api/v1`. Mit `ja` genau einen POST an die angezeigte lokale Adresse senden. Der Langlauf startet nie automatisch.
4. Neben dem Eingabebericht erscheint `Nano-G87-Referenz-*.json`. Nur diesen bereinigten Bericht und bei Bedarf den zugehörigen G87-Einzelbericht weitergeben. Bei HTTP 400 Kontext und Ausgabelimit kontrollieren. Bei 401 oder 403 ist der Endpunkt für diesen Client ungeeignet. Keine Schlüssel in Modell-ID oder Pfad eintragen. Nach einem Timeout kann der Server noch rechnen. Vor einem neuen Versuch den Serverzustand kontrollieren.

Alternativ aus dem Adapter-Ordner in der Windows-Eingabeaufforderung ausführen. Dateinamen und Modell-ID durch die lokalen Werte ersetzen. Der CLI-Aufruf mit allen Argumenten sendet ohne weitere Rückfrage.

```bat
runtime\python.exe -I -B runtime\compare87.py --check-install
runtime\python.exe -I -B runtime\compare87.py --report "Nano-G87-Studio-BERICHT.json" --port 13305 --api-prefix /v1 --model "NANO-ID"
runtime\python.exe -I -B runtime\compare87.py --report "Nano-G87-Studio-Lang-BERICHT.json" --port 13305 --api-prefix /v1 --model "NANO-ID" --long
```

## Was sich belegen lässt

Die Kurzaufgabe kommt aus `studio_payload()`. Für lang rekonstruiert der Client die synthetischen Zeilen und Füllwörter aus der Kalibrierung mit zuletzt 128.000 gezählten Positionen. Der SHA-256-Wert des ursprünglichen Anfragekörpers muss zum Bericht passen. Nur die Modell-ID wird für den Versand ersetzt. Angefordert werden Seed 85, Temperatur 1, Top-k 0, Top-p 1, Min-p 0,01, Präsenzstrafe 1 und höchstens 2.048 Ausgabetokens. Keine fremden Prompts, Antworten, Dateipfade oder Logs werden übernommen.

`fields_verified` bestätigt 32 richtige Werte in der geforderten Reihenfolge und reguläres Ende. `own` und `reference` enthalten die jeweiligen Messwerte. `client_ms` umfasst die synchrone HTTP-Anfrage bis zur vollständigen Antwort, ohne Serverstart. `ttft_ms` stammt bei der Referenz aus der Gufo-Telemetrie. Raten beruhen auf frischen Eingabe- bzw. erzeugten Ausgabetokens und der jeweiligen Phasendauer. Unbekannte Werte bleiben offen. `limitations` zeigt unter anderem Cachetreffer, fehlende Telemetrie, abweichende Tokenzahlen oder einen abweichenden Modellnamen.

`comparable` bleibt falsch. Der lokale HTTP-Endpunkt beweist weder Backendversion, Gewichtsidentität, Kontextlimit noch angewandte Samplingparameter. Gleiche sichtbare Felder beweisen keine gleichen Denktokens. Einzelwerte liefern deshalb keine Rangfolge. Bei `failed` oder `incomplete` keine Leistung ableiten.

Der Client verbindet sich ausschließlich per IPv4 mit `127.0.0.1`, ohne Proxy, Schlüssel, Weiterleitung oder Wiederholung. Verbindungsaufbau höchstens 5 Sekunden, gesamte Anfrage kurz 120 Sekunden oder lang 300 Sekunden, Antwort bis 1 MiB. `--check-install` prüft offline Adapterrevision und Kurzaufgabe. Die Regressionen im Quellbaum laufen mit `python -B -m unittest test_compare87` gegen einen lokalen Testserver.
