# Labor 95 · Prüfnachweise für Nano G86

[Technische Entscheidungen](../G86.md) · [Vergleichsprojekte](references/README.md) · [Workflow](../../../.github/workflows/studio-host.yml) · [Erster vollständiger Durchlauf der nativen Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52865048804)

## Reproduktion

Vom Ordner integrations/stock-studio aus. Als Argument dient ein vollständiger, durch native85/decode.py und native85/qwen.py bereits aktualisierter G85-Quellbaum. Die Prüfungen arbeiten auf temporären Kopien. Für die Kombination mit den echten Samplingfunktionen Rust mit Edition 2024 und g++ mit C++20 verwenden. Unter Linux mit ucontext, ohne externe Modellgewichte. Bei den Sanitizern ist die Leckerkennung im CI-Lauf deaktiviert.

```bash
export ASAN_OPTIONS=detect_leaks=0
python3 -IB lab95/verify/run.py "$G85" --rust --sanitize
python3 -IB lab95/mtp/run.py "$G85"
python3 -IB lab95/head/run.py "$G85"
python3 -IB lab95/verify/run.py "$G85" --rust --timing
python3 -IB lab95/lookup/run.py "$G85" --sanitize
```

| Prüfung | Beobachtung | Reichweite |
|---|---|---|
| [Verifikation](verify/run.py) | 4.000 Zeilen, 86.895 gleiche Wahrscheinlichkeiten, Ziehungen, Restverteilung, RNG-Folgezustände und Bonus | Echte Rust-Funktionen und extrahierte C++-Methoden. Engine, Stream und Picker als Ersatzobjekte. Wiederverwendung aktiv und deaktiviert |
| [Fehlerfälle](verify/probe.cpp) | Wartefehler und Fehler am Stream werden sichtbar. Kein Teilergebnis bei Überlauf, unvollständiger Liste oder abweichender Vokabulargröße | Einschließlich `ForwardVerificationChunk` und `ListRows`. Ein gezielt umgekehrter Gleichstand fiel im lokalen Gegenversuch auf |
| [MTP](mtp/README.md) | 1.608 Dispatchformen, 26 Zeilen mit je 1.024 simulierten Threads, IDs und Float-Bits gleich. Veränderte Gleichstandsregel erkannt | Extrahierter Kernel mit synchronen Wave-Shuffles und Blockbarrieren |
| [Zielkopf](head/run.py) | Acht Paare mit 2.048 Blöcken. Alte und neue Ausgabe stimmen für Anzahl, Maximum, Masse, Werte und IDs überein | Verschiedene Blockfolgen, 0 bis 7.000 Treffer, Grenzen 1.023/1.024/1.025, Padding und nicht endliche Werte. Zähler wieder null. Sichtbarkeit zwischen echten GPU-Blöcken bleibt auf der Karte zu prüfen |
| [Wörterbuch](lookup/README.md) | Je 28.643 Fälle für automatische Wahl, SSE2 und skalare Suche, darunter je 327 mit Treffern jenseits von 16k | Gegen unabhängige Suche, Grenzwerte und absichtlich verfälschte Varianten |

## CPU-Zeit ab synchronisierter Kandidatenliste

[Vergleichsprogramm](verify/order.cpp) mit echter C++-Listenbildung und Rust-Sampler. Die Eingaben wurden synthetisch erzeugt. Für beide Varianten gleiche Kandidaten, Vorgeschichte und RNG-Startwerte. Nach zwei Aufwärmrunden 22 Messrunden mit wechselnder Reihenfolge. Die Prüfung vergleicht das Ergebnis der Ziehungsfolge und den abschließenden RNG-Zustand. Mediane des GitHub-Linux-Runners in Mikrosekunden je Listenbildung und Ziehung.

| Kandidaten | G85 | G86 |
|---:|---:|---:|
| 1 | 0,3874 | 0,3740 |
| 16 | 0,9115 | 0,8749 |
| 128 | 6,1057 | 4,9682 |
| 1.024 | 64,9732 | 48,1584 |

Das spart in dieser Messung bis zu rund 17 µs bei sehr großen Listen. Bei kleinen Listen ist die Differenz gering. Keine HIP-Projektion, kein Kopieren oder Warten und keine gesamte Decoderunde in diesen Zahlen. Die [Wörterbuchzeiten](lookup/host.csv) stammen von einem anderen Linux-Host. Beide Zeitreihen getrennt lesen. Die Messung im Testpaket ist für die Auswirkung auf die Anwendung entscheidend.

Beim [zweiten Lauf am Paketstand](https://github.com/Griggelor/OwnGufo/actions/runs/52872025379) ergaben sich für G85 und G86 bei einem Kandidaten 0,2448 und 0,2452 µs, bei 16 Kandidaten 0,5168 und 0,5049 µs, bei 128 Kandidaten 3,1566 und 2,5664 µs und bei 1.024 Kandidaten 33,9504 und 23,8781 µs. Die beiden Läufe zeigen bei großen Listen dieselbe Richtung, aber stark unterschiedliche absolute Zeiten. Bei einem Kandidaten ist kein Vorteil erkennbar. Für den Nutzen im Chat fehlt insbesondere die Häufigkeitsverteilung der Listengrößen auf der 8060S.
