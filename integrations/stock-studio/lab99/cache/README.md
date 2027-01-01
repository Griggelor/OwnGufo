# G89 · Zwei lange Nano-Verläufe

## Befund und Prüffrage

Im G88-Feldlauf mit 2.048 MiB blieben bei drei Folgefragen 18, 25 und 69 Positionen neu. Nach einer Änderung am Anfang des zweiten Textes musste die Rückkehr zum ersten Text alle 128.018 Positionen berechnen. Die Engine meldete 46 gemeinsame Positionen, keinen passenden Checkpoint und 48.588,671 ms bis zum ersten Token. Die separat erzwungene Neuberechnung dauerte bis zum ersten Token 49.630,579 ms. Ein früherer RAM-Treffer genügt daher nicht als Beleg für die Rückkehr.

Die Hypothese ist, dass das größere Budget zwei getrennte 128.000er-Präfixe halten kann. Die Gegenprobe verwendet zwei kürzere, ebenfalls getrennte Präfixe. Die Engine entscheidet über die tatsächliche Belegung, Rücknahme und Auswahl. Beide Läufe nutzen die gleiche G89-Engine mit G88-Protokoll, Nano MTP, einem Slot, 131.072 Positionen, Temperatur null, ohne Thinking und ohne Disk-Persistenz.

## Gerätetest

Studio und andere Modellprozesse beenden. Im selben frisch entpackten Adapter die folgenden Starter nacheinander ausführen. Jeweils mit `ja` bestätigen und den ersten Nano-Split wählen. Denselben Leistungsplan beibehalten.

| Starter | CLI nach `runtime\python.exe -I -B -u runtime\continuation88.py` | Freier RAM und Commit jeweils vor Start | Bericht |
|---|---|---:|---|
| `Nano-Cache-G89.cmd` | `--cache-pair --model DATEI` | mindestens 13.824 MiB | `Nano-G89-Cache-<ID>.json` |
| `Nano-Cache-G89-Plus.cmd` | `--cache-wide --model DATEI` | mindestens 15.872 MiB | `Nano-G89-Cache-Plus-<ID>.json` |

Den zweiten Lauf nur nach ordentlichem Ende des ersten mit Code 0 oder 2 starten. Bei Speicherstopp, auffälligem Anstieg, falscher Antwort oder unvollständiger Messung abbrechen. Die JSON-Berichte enthalten ausschließlich synthetische Messwerte, Dateikennungen und Statusangaben, keine Verläufe oder Antworttexte. Keine Rohlogs erforderlich.

Jeder Starter schickt zwölf serielle Anfragen. Jeweils für 65.528 und 128.000 Positionen gilt diese Reihenfolge.

1. A und B mit verschiedenen, früh platzierten Zahlengruppen auf die exakte Zielgröße kalibrieren. Für ALPHA zwei korrekte Kaltantworten ohne Wiederverwendung verlangen.
2. A und B mit der tatsächlich erhaltenen Antwort und einer neuen BRAVO-Frage fortsetzen. Pro Verlauf muss die eigene Zahlengruppe stimmen.
3. Beide Fortsetzungen mit deaktivierter Cache-Suche erneut berechnen. Die Anfragen behalten den gesamten Verlauf. Captures bleiben möglich. Der Kontrolllauf muss `disabled`, null wiederverwendete Positionen und identische Ausgabetexte sowie Tokenlängen zeigen.

## Wertung

- `pairs[].returns.A` und `B` trennen Quelle, Wiederherstellung aus dem RAM, neue und wiederverwendete Positionen. `full_prefix` bedeutet mindestens die jeweilige Länge der Kaltanfrage. `both_full_prefix` und `both_ram_restored` getrennt prüfen. Ein kleiner Treffer, ein angelegter Checkpoint oder eine bloße Kandidatentiefe zählen nicht als vollständige Rückkehr.
- `measured` (0) erfordert volle Wiederverwendung bei **beiden** langen Rückfragen. `no_pair_reuse_128k` (2) ist ein vollständiger Lauf ohne diesen Beleg. `failed` oder `incomplete` (1) sperren den Vergleich. `approved` bleibt falsch.
- Für den Budgetvergleich gleiche Engine-, HIP- und Modellkennungen, gleiche Kalibrierungsdigests, Antwort- und Eingabelängen prüfen. Je A und B `ttft_ms`, `client_ms`, `cache_restore_ms` und `prefill_tokens` einzeln vergleichen. Positive Werte von `recompute_minus_return_*` bedeuten einen schnelleren Rückruf im betreffenden Lauf. Vor einer Standardänderung Wiederholungen in umgekehrter Reihenfolge und freie Chats prüfen. Die Kontrollen belegen keine Logitgleichheit.
- Die ältere Sieben-Schritt-Messung liefert jetzt zusätzlich `comparison.return_reuse`. Ihr bisheriges `measured` bezieht sich weiterhin auf Folgefragen.

## Speicher und Rückfall

Automatisch gelten unverändert maximal 2.048 MiB. Nur explizit angeforderte 4.096 MiB bei verifizierter nativer Nano-MTP-Engine erhalten die größere Stufe. Die reguläre Auswahl reduziert bei Druck auf 2.048, 1.024, 512 oder 0 MiB. Die Messstarter stoppen bei einer Abweichung vom Sollbudget vor der Last. Sie prüfen vor Prozessstart RAM, Commit, dedizierten Speicher und DXGI-Budget, danach den gemeldeten Plan, die native Zulassung, die effektive Kapazität und alle vorbereiteten Host-Seiten. Beim Plus-Lauf ist auch das native Eintrittssignal erforderlich.

Die Reserven von 8.192 MiB RAM und Commit bleiben verbindlich. Shared ab 4.096 MiB sowie Zuwachs ab 512 MiB seit Bereitschaft stoppen die Messung. Die Plus-Engine fordert den ganzen Seitenpool vor Bereitschaft an. Damit fällt die Registrierung in den überwachten Ladeabschnitt. Die Differenz der Seitenpools beträgt 1.814,875 MiB. Würde sie vollständig zusätzlich als Shared zählen, läge der G88-Spitzenwert von 2.109 MiB rechnerisch bei rund 3.924 MiB. Die knappe Reserve ist ein Risiko. Die Rechnung ist keine Gerätemessung.

## Hostnachweis

Im Adapter-Quellverzeichnis ausführen.

```sh
python3 -B -Werror -m unittest -v test_cache89 lab98.continuation.test_continuation
python3 -I -B -Werror lab99/cache/layout.py "$G89_ROOT"
```

Der zweite Befehl erwartet die gepatchten nativen Quellen mit `src/`, `include/` und einen C++20-fähigen G++. Er kompiliert die Originalmethoden für Layout, Positionen, Seitenplanung und Budget sowie den Vorbereitungsaufruf mit einem Aufzeichner. Er verwendet die Nano-Geometrie mit 32 GDP-, acht MQA-Blöcken und MTP. Der erste Befehl prüft die Adapterübergabe und beide Starter-Optionen mit lokalem HTTP-Ersatz für die Engine. Die CPU-Proben führen keine HIP-Registrierung aus.

| Positionen je Verlauf | Nutzdaten eines Checkpoints | Minimale Seiten für zwei Verläufe | Seiten bei 2.048 / 4.096 MiB |
|---|---:|---:|---:|
| 65.528 | 787.596.096 B | 24.100 | 28.980 / 58.018 |
| 128.000 | 1.507.273.536 B | 46.060 | 28.980 / 58.018 |

Die Untergrenze rundet jede Komponente auf ganze 64-KiB-Seiten auf. Sie setzt getrennte Präfixe ohne gemeinsam genutzte Seiten voraus. Zusätzliche Checkpoints, Nutzungsreihenfolge und Fragmentierung können mehr Platz beanspruchen. Der errechnete Einzelwert bei 128.000 stimmt mit den wiederhergestellten Bytes der ersten G88-Folgefrage überein.
