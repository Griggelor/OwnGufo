# G84 · Selektive Nachberechnung im Nano-Prefill

Im G83-Feldlauf meldete ein Pass mit 32.768 Zeilen unter 512 Gruppen einen Überlauf. Die Engine berechnete 512 von 262.144 Zeilen erneut. Die Zahl der wirklich betroffenen Zeilen ist unbekannt. Das begrenzt die Aussagekraft für den Gesamtdurchsatz.

## Entscheidung im Server

Der [Patch](../../native84/prefill.py) prüft beide G83-Eingabedateien per SHA-256. Er verwendet die bestehende, atomar gesetzte Gruppenmeldung und die bereits geschriebenen Längen von `TopKCandKernel`. Nach Abschluss der Gruppenprüfung liest die Engine bei Bedarf bis zu 512 Längen im selben Stream. Das Ziel gehört zum Scratch der Engine und belegt 2.048 zusätzliche Hostbytes je Scratch zuzüglich möglicher Ausrichtung. Der 64-KiB-Kopf und die VRAM-Belegung bleiben gleich. Ohne Überlauf entfällt die Abfrage.

Die Nachberechnung beginnt erst nach vollständiger Prüfung des Plans. Länge 2.048 bedeutet fertig, null erfordert dichte Neuberechnung. Bis zu vier zusammenhängende Fehlerbereiche und höchstens die Hälfte der Gruppe werden selektiv wiederholt. Pro Pass einschließlich aller Schichten sind höchstens vier Zusatzabfragen erlaubt. Diese Grenzen sind konservative Annahmen für den Gerätetest. Bei überschrittenem Budget, Einzelzeilengruppen, fehlender Null, ungültigen Längen oder abgelehnter Gruppe greift die bisherige vollständige Nachberechnung. HIP-Fehler bei Abfrage, Warten oder selektivem Start brechen ab.

Pro Bereich bleiben die absoluten Positionen und Zieladressen erhalten. Auch sehr kurze Reparaturen verwenden den gewöhnlichen dichten Top-K-Kernel mit eigener Startkontrolle. Der dichte WMMA-Scorer bildet die Zieladresse nur für vorhandene Zeilen, auch für die letzte Teilkachel. Rechenfolge und Vergleichsregel bleiben unverändert.

## Nachweise

Im Ordner `integrations/stock-studio` mit einem unveränderten Gufo-Checkout 4da5cd87 und einem separaten, bis einschließlich G83 angewendeten Buildbaum ausführen.

```bash
python3 -B -m unittest -q test_selective84 test_filter80 test_baseline79
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab93/prefill/check.py "$G83"
python3 -I -B lab93/prefill/operator84.py "$CLEAN"
```

- 29 Python-Tests bestanden. Die Prüfung umfasst die alten Zählregeln, Teilgruppen, unzulässige Kombinationen, gespeicherte Summen und den Vergleich.
- [Hosttest](check.py) mit ASan und UBSan bestanden. LeakSanitizer war unter ptrace nicht verfügbar. Der Test extrahiert die Einreichung und `run_dense` aus der gepatchten Engine. Er ersetzt HIP, verzögert Kopien bis zur Synchronisation, überschreibt Geräteflags nach der ersten Reparatur und prüft Zielbereiche, 129 Gruppen, Rückfälle und vier injizierte Fehler. In der synthetischen 512er-Gruppe mit einer defekten Zeile blieben 511 Ergebnisse erhalten. Im folgenden Pass entfiel die Zusatzabfrage.
- [Operator](operator84.py) mit der unabhängigen [Labor-82-Referenz](../../lab82/README.md) und geändertem dichtem Scorer bestanden. 644 Zeilen, 6 Fehlerzeilen, 1.318.912 IDs und acht Mutationen. Der CPU-Test ersetzt WMMA und GPU-Auswahl. Er prüft die Werte getrennt von der Ablaufprüfung.

## Gerätetest

Auf gfx1151 die gleiche Nano-Serie mit G83 und G84 vergleichen. Kaltstart, Präfix, Bild, Antworten, Cache und Speicher kontrollieren. `nano_filter80.reads84` zählt zusätzliche synchronisierte Abfragen, `selective84` selektiv behandelte Gruppen und `retained84` deren erhaltene Zeilen. Die ursprüngliche Zeilenzahl der Überlaufgruppen ergibt sich im 131k-Profil aus `fallback_rows + retained84`. Die bisherigen `checks` zählen weiterhin nur Gruppenprüfungen. Für alle Wartepunkte zusätzlich `reads84` berücksichtigen. Keine Qualitäts- oder Geschwindigkeitsaussage ohne abgeschlossene Geräteanfrage. Ein Lauf ohne Überlauf prüft nur den Normalfall.
