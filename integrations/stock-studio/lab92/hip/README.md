# Qwen92 · isolierter Test auf der Radeon 8060S

[Compilervergleich](../codegen/README.md) · [Kernelauswahl](../qwen/README.md) · [HIP-Test](qwen92.hip) · [Berichtsprüfung](../../labcheck92.py)

**Nur auf Wunsch starten.** Alle Modelle entladen, Server beenden und `Adapter\Qwen4-Kernel.cmd` auf der Zielhardware ausführen. Erst die Eingabe `ja` startet den eigentlichen GPU-Lauf. Die Installationsprüfung rechnet ausschließlich einen kleinen CPU-Kontrollfall und prüft eine absichtlich veränderte Ausgabe. Keine Modellgewichte, kein Lesen von Gesprächsinhalten, kein automatisches Umstellen des Servers. Bei Auffälligkeiten keine weiteren Lastversuche.

Der Starter prüft das Paket, den Operator und die HIP-Bibliothek. Das Programm wird mit den gebundenen Bibliotheken in einem temporären Verzeichnis gestartet. Vorab mindestens 5 GiB freier GPU-Spielraum und 9 GiB freier RAM und Commit. Während des Versuchs gelten die bisherigen Live-Grenzen, ein eigener überwachter Prozess und 180 Sekunden Zeitlimit. Bei fehlenden zusammengehörigen GPU-Messwerten verweigert der Starter die Wertung. Ein sehr kurzer Prozess kann dadurch ohne Wertung enden.

## Versuchsaufbau

[prepare.py](prepare.py) extrahiert die vollständigen Kernelkörper des Registerpfads A und der LDS-Schleife B. Beide verwenden im Labor dieselben schlanken Q8-Strukturen und Hilfsfunktionen für DP4A, Skalen und Wave-Reduktion. Der Test misst keine vollständige Qwen-Schicht. Gleiche Gewichte wiederholen sich innerhalb jeder Gruppe. Kalte Speicherzugriffe, MoE, DFlash2 und reale Schichtübergänge sind damit nicht abgedeckt.

Für 2.048 Eingaben sind es 12.288, 11.264 und 9.216 Ausgaben bei einer, vier und acht Tokenzeilen. Für 4.096 Eingaben sind es jeweils 2.048 Ausgaben bei einer, zwei und drei Zeilen. Die größten drei expliziten GPU-Puffer zusammen belegen weniger als 26 MiB. Das System und die Laufzeit belegen zusätzlichen Speicher. Signierte Testwerte liegen zwischen −7 und 7. Die Skalen 0,5 und 1 erlauben einen unabhängigen ganzzahligen CPU-Vergleich ohne Rundungsunsicherheit. Der Versuch verlangt die gleichen FP32-Bits wie die Referenz. Die künstlichen Werte decken keine beliebigen realen Skalen oder Sonderwerte ab.

Je Form läuft die Folge A B B A B A A B. Vor jeder Gruppe erfolgt eine separate Berechnung mit Ergebnisprüfung. Die Zeit zweier HIP-Events umfasst anschließend 32 Kernelaufrufe und das letzte Ergebnis wird nochmals vollständig geprüft. Der Ausgabepuffer wird vor jedem Kontroll- und Zeitlauf mit einem ungültigen Wert initialisiert. Alle 16 Prüfungen pro Form sind erforderlich. Ein defekter zweiter Datenblock und fehlerhafte Ausgaben werden in den Hosttests bewusst eingespeist.

Die Datei `OwnGufo-G83-Qwen92-*.json` enthält die Gruppenzeiten in Nanosekunden aus der HIP-Millisekundenmessung, die separat berechneten Mediane in Mikrosekunden je Aufruf und die Anzahl von vier direkten Paaren, in denen B kürzer war. Die Umrechnung gibt keine Nanosekundengenauigkeit vor. Nur vollständige, erfolgreiche Versuche mit allen sechs Formen gemeinsam auswerten. Vor einer möglichen Übernahme auch unterschiedliche Taktraten, Wiederholungen und die tatsächlichen Häufigkeiten im Modell betrachten.

## Build und Kontrolle

Der [erste Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52749104859) konnte die Testanwendung unter MSVC wegen einer nicht aufgelösten Host-Konvertierung von Half zu Float nicht linken. Die ganzzahlige CPU-Referenz liest jetzt die beiden zulässigen IEEE-754-Half-Darstellungen explizit und verwirft alle anderen. Der [zweite Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52749508181/job/163262631272) hat kompiliert, gelinkt, die DLL-Abhängigkeiten ausgegeben und den kleinen CPU-Kontrollfall mit Fehlergegenprobe bestanden. Das separate ZIP hat SHA-256 `6c5a118f3923a8d89958b1d281033be005368e2c572e25615951cc6544f253c9`. Die enthaltene qwen92.exe umfasst 88.576 Bytes, SHA-256 `b8fb358fd13518dcc5e18e9ed99cc2207f418e6cd8e5b1576ab8a001173013e2`. Das schließt keinen GPU-Lauf ein.

Auf Linux kann der kleine Kontrollfall ohne HIP gebaut werden. Die zweite Abfrage muss den Gerätemodus mit Status 2 ablehnen.

```sh
g++ -std=c++20 -Wall -Wextra -Werror -x c++ lab92/hip/qwen92.hip -o /tmp/qwen92
/tmp/qwen92 --check-install
if /tmp/qwen92 --run-gfx1151; then exit 1; else test "$?" = 2; fi
```
