# G84 · Was ein zusätzlicher Nano-Checkpoint-Pool kosten dürfte

[Rechnung](../../budget67.py) in `vram_checkpoint84(result)` nach [field64](../../checks/field64.py), [Gegenproben](../../test_vram84.py), [lokale Wiederholung](replay.py). Die Funktion liest ausschließlich zusammengefasste Zähler. Sie startet keine Engine, befragt keine Windows-API und ändert weder Plan, Gerätebelegung noch Schutzgrenzen. `allocation_enabled` bleibt falsch.

## G83 · 21 Chats, 262.000 Positionen, ein Slot, MTP

Aus dem privaten Lauf stammen nur die folgenden Summen. Unter identischen Bedingungen erscheint **eine zusätzliche Kopie des vollständigen Hostbudgets von 2.048 MiB** als möglicher Geräteversuch. Der Rechner liefert 8.996 MiB Spielraum, also rechnerisch vier solcher Budgets. Nach einer Kopie blieben 6.948 MiB für andere Verwendungen. Vier Budgets bedeuten keine vier einzelnen Checkpoints. Die Größe einer Momentaufnahme hängt unter anderem von Kontext, Komponenten und gemeinsamen Seiten ab. Als erste Hardwareprüfung reicht eine Kopie.

| Eingangsgröße | Byte oder MiB |
|---|---:|
| Vorstart, dedizierter Adapterbestand abzüglich globaler WDDM-Belegung | 101.234.769.920 Byte |
| Vorstart, verbleibendes DXGI-LOCAL-Budget des Adapters im Startprozess | 119.149.666.304 Byte |
| Native Prüfung vor Modellbelegung, bereits begrenztes `usable` | 102.823.075.840 Byte |
| Adapter-Schätzung für Modell, Zustand und Arbeitsbereiche | 81.761.883.872 Byte |
| Nativer Kapazitätsplan einschließlich Wachstum, späterer Arbeit und Fehlerzuschlag | 67.021.086.208 Byte |
| Separater Nano-Ladeplan einschließlich Zwischenpuffer | 60.017.714.916 Byte |
| Dedizierte Prozessbelegung, Minimum in Ready und Maximum über alle Phasen | 63.093 / 72.666 MiB |
| Dynamische Reserve | 9.574 MiB |
| Zusätzliches Gerätebudget nach Abrundung | 8.996 MiB |
| Hostbudget und davon vorbereitete Hostseiten | 2.048 MiB / 1.899.233.280 Byte |

## Rechenweg

1. Das Minimum aus beiden Vorstartwerten und dem nativen `usable` begrenzt das Szenario. Das native Gate berücksichtigt den dedizierten Anteil von HIP, den lokalen Etat und offene Zusagen. HIP-Gesamtspeicher und DXGI LOCAL können System-RAM umfassen. Weder HIP-Gesamtgröße noch Shared noch verfügbarer Host-Commit werden als zusätzlicher Gerätespeicher gewertet.
2. Vom Minimum wird der größte Betrag aus Adapter-Schätzung, nativem Kapazitätsplan, Ladeplan und beobachteter Prozessspitze abgezogen. Die Pläne überlappen sich. Die Prozessspitze erhält ein zusätzliches MiB, weil die Windows-Diagnose auf ganze MiB abrundet. Prozesswerte sind keine Messung der freien Adapterkapazität.
3. Die Reserve ist der größere Wert aus 4.096 MiB und einem weiteren vollständigen beobachteten Anstieg vom Ready-Minimum bis zur aufgerundeten Spitze. Dies ist eine konservative Versuchseinstellung. Sie bleibt auch dann bestehen, wenn der Modellansatz die gemessene Spitze bereits übersteigt. Der Rest wird bei null begrenzt und auf volle MiB abgerundet.
4. Eine Spiegelung wird mit dem gesamten ausgewählten Hostbudget bewertet. Die bereits vorbereiteten Hostseiten sind separat ausgewiesen. Hostseiten würden bei einer Spiegelung weiterhin belegt bleiben. Für einen deaktivierten Hostpool bleibt die Zahl möglicher Spiegelungen offen.

Bei fehlenden oder widersprüchlichen Plänen, unvollständiger Erfassung nach dem Laden, mehreren Starts oder ungeklärter Platzierung bleibt die Schätzung offen. In der Ladephase ist genau eine fehlende GPU-Paarmessung zulässig, da der Prozesszähler beim ersten Poll noch fehlen kann. Der G83-Lauf enthielt 67 Paare bei 68 Ladeproben. Der Summenzähler weist den Zeitpunkt der Lücke nicht nach. Beobachteter Speicherdruck oder ein fehlgeschlagener Lauf sperrt die Hochrechnung. Für andere Modelle gibt es keine Hochrechnung.

## Prüfung und Grenzen

Ab `integrations/stock-studio` mit einem einzelnen lokalen Protokoll ausführen.

```bash
python3 -I -B lab93/vram/replay.py "$LOG"
python3 -B -m unittest test_vram84 test_budget67 test_budget82 test_field64 test_field70 test_field72 test_field90
```

Linux, Python 3.12. Der G83-Replay ergab 9.432.989.696 Byte zusätzliches Budget. 91 Tests bestanden in 0,84 s, darunter sieben neue Prüfungen zu Rundung, Messdomänen, dynamischer Reserve, Spiegelungsgrenze, deaktiviertem Pool, Telemetrielücken, widersprüchlichen Angaben und Schutzstopps.

Die Proben sind zeitlich versetzt und können kurzzeitige Spitzen, andere Prozesse oder spätere Änderungen des Windows-Budgets verfehlen. Ein Liveversuch braucht eine erneute native Prüfung unmittelbar vor jeder Reservierung, einschließlich Metadaten, Ausrichtung, temporärer Kopien und Fragmentierung. Vor Freigabe auf der Zielhardware den Verlauf bei langer Bildanfrage, Folgefrage, konkurrierender Momentaufnahme, Rücknahme, Abbruch und Neuladen prüfen. Bei Druck oder fehlender Evidenz beim bisherigen Hostpfad bleiben. Der [Transfervergleich](../../lab89/checkpoints/README.md) beschreibt die noch offenen Anforderungen an Synchronisation und Veröffentlichung.
