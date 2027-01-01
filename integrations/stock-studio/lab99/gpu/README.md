# G89 · Diagnose der GPU-Zeitmessung

## Ausgangsbefund auf der Radeon 8060S

Die Einzelberichte sind jeweils inhaltsgleich mit der einzigen Messung ihres Sammelberichts. Das sind zwei unabhängige Modellläufe. Die sieben Schritte des Fortsetzungsberichts gehören zu einem eigenen Versuch.

| G88-Kontext | Korrekte Felder | Zielschritte mit Rumpf und Kopf | Gültige Blockprofile | Nativ ungültig | Ohne erfasstes GPU-Ereignis |
|---|---:|---:|---:|---:|---:|
| 8.192 | 32/32 | 168 | 86 | 73 | 9 |
| 131.072 | 32/32 | 292 | 176 | 97 | 19 |

Das bisherige Sammelurteil `trial88_launch` verdeckte den konkreteren Einzelbefund `native88_marker`. G88 speicherte für abgewiesene Marker nur ein gemeinsames Fehlerbit. Bei einer Gegenprüfung im Speicher blieb nach isoliertem Ausblenden dieses Bits in beiden Berichten nur noch die unvollständige GPU-Abdeckung. Die historischen Berichte bleiben fehlgeschlagen. Die Ursache der 9 und 19 Lücken lässt sich aus ihnen nicht rekonstruieren.

## Auswertung im neuen Lauf

Jeder einzelne `nano_gpu88`-Marker muss genau einem folgenden `nano_step87` mit identischer Breite und gleichen Rumpf- und Kopfzeiten entsprechen. Der Adapter prüft die Reihenfolge vor dem Aufsummieren. Danach gleicht er Anzahlen und Zeiten nach Breite und insgesamt ab.

- `native88.gpu.valid` zählt die verwertbaren Blockprofile. Nur diese gehen in die Zeitgruppen und `timing88.analysis88.target` ein.
- `native88.gpu.native_invalid` zählt strukturell vollständige Marker mit nativem `valid=0`. `timing_rejected` zählt zusätzlich vom Adapter verworfene Zeitprofile mit nativem `valid=1`. Bei fehlerfreien Läufen stehen beide Nullwerte in `timing88.gpu_coverage`.
- `native88.gpu.reasons` zählt die erste verletzte Zeitregel pro Ausschluss. Beispielsweise bedeutet `missing_up` ein fehlendes Up-Intervall, `side_gt_fork` einen zu langen Nebenstrom und `fork_span` eine unplausible Summe auf dem Hauptstrom. `excluded_paths` gruppiert Ausschlüsse nach Rechenpfad. `excluded_width` dient nur dem Abgleich äußerer Zeiten.
- `native88.rejected_markers` und `native88.gpu_rejected` gruppieren harte Parserfehler. `gpu_pair_error` kennzeichnet Zuordnungsfehler. Es werden weder Originalzeilen noch exakte Positionen oder Inhalte gespeichert.

`partial` ist nur bei einer einzelnen Beobachtung zulässig. Der Modelllauf mit allen 32 Feldern, G87, MTP und Wörterbuch müssen die Prüfungen bestehen. Alle GPU-Marker müssen vollständig gepaart sein und mindestens ein Blockprofil muss gültig sein. Die verbleibenden gültigen Profile können systematisch verzerrt sein. Sie erlauben keine Hochrechnung, Zeitrangfolge oder Freigabe. Fehlende, doppelte, unlesbare oder widersprüchliche Marker bleiben Fehler. Ein Vergleich benötigt auch in den vorgeschalteten Diagnosearmen lückenlose Messungen.

## Reproduktion

Im Verzeichnis `integrations/stock-studio` ausführen.

```sh
python -m unittest -v test_gpu89 test_profile88 test_series88 test_profile87
python lab99/gpu/replay.py
```

Der zweite Test kompiliert mit g++ die tatsächlichen G88- und G89-Ausgabemethoden und nutzt simulierte HIP-Zeitstempel. Sieben Ausgangsfälle erzeugen paarweise identische Marker, darunter ein fehlendes Intervall und ein zu langer Nebenstrom. Bei einem nur für eine direkte Intervallabfrage künstlich erzeugten Fehler von +10 µs meldet G88 `fork_span`. G89 misst die Grenzen vom gemeinsamen Ursprung des jeweiligen Streams und erzeugt denselben Marker wie im fehlerfreien Kontrollfall. Beide Fassungen verwerfen eine umgekehrte Zeitgrenze. Ein zusätzlicher Gegenfall erzwingt einen Rücksprung von 0,3 µs. Die erste G89-Fassung rundete beide Grenzen auf denselben Wert und akzeptierte ihn fälschlich. Die ausgelieferte Fassung prüft die Rohwerte vor der Rundung und verwirft auch diesen Fall. Das bestätigt die Wirkung für die gezielte Störung. Ob dieselbe Ursache auf der 8060S vorlag, bleibt offen.

Am Gerät zuerst den Einzeltest kurz ausführen. Für einen vollständigen Lauf müssen `valid == events == expected`, `matched == complete == true` und `missing == 0` gelten. Bei verbleibenden Ausschlüssen die Ursachen und Pfade aus dem bereinigten Bericht prüfen, bevor eine Vergleichsserie beginnt.
