# G88 · Nano-Rumpf und Experten

[Backlog](../../BACKLOG.md) · [Overlay](../../native88/gpu.py) · [Parser](../../gpu88parse.py) · [Messbasis G87](../../lab97/GUFO.md)

## A04 und K01 im nativen Pfad

Die Engine wertet beim Laden unter StrictVRAM die folgenden Variablen aus. Fehlende Variablen lassen die Versuche aus. Die Adapterfreigabe bleibt separat.

| Einstellung | Verhalten |
|---|---|
| `OWNGUFO_TRACE73=1`, `OWNGUFO_PROFILE87=1`, `OWNGUFO_GPU88=1` | Im einzelnen Slot pro gemessenem Zielschritt genau ein rotierender Block zusätzlich zu den bisherigen Rumpf- und Kopfmarken. |
| `OWNGUFO_MX88=0` | Normale residente Expertenzugriffe. |
| `OWNGUFO_MX88` als Dezimalzahl von 1 bis 63 | Bits 1 und 2 für Up einer Zeile, 4 und 8 für Up einer Gruppe, 16 und 32 für Down-Paare. Jeweils erstes Bit für Werte, zweites für Skalen einschließlich E2. Die Maske wirkt unabhängig vom Profil. |

Nur der residente Seitenpfad in `RunExperts` verwendet die neue Spezialisierung bei einer bis acht Zeilen. Auch ein passender MTP-Block kann sie wählen. Streamingtabellen, rekurrente Daten und die Zahlendarstellung bleiben unverändert. `used` zeigt die gewählte Spezialisierung im gemessenen Block. Für den eigentlichen Ladehinweis müssen gfx1151, Clang und der passende Builtin vorhanden sein. Andernfalls liest die vorhandene G83-Funktion regulär. Die tatsächlich erzeugte Geräteinstruktion braucht eine getrennte ISA-Prüfung.

## Interpretation der Messwerte

Der Pool enthält 21 zusätzliche HIP-Ereignisse. Die Engine setzt sie nur am gewählten Block und nach dem Embedding. Es gibt höchstens einen offenen Solo-Schritt. Erst am vorhandenen Leseort nach Abschluss der Arbeit wertet die Engine die Intervalle aus. `Reset88` beendet die Markierung auch bei Ausnahmen. Der Destruktor gibt angelegte Ereignisse frei. Es gibt keinen zusätzlichen Synchronisationsaufruf. Ein HIP-Fehler läuft über `Check`. Fehlende Marken oder unplausible Verschachtelung machen eine Probe ungültig. Ein fehlender kompletter Datensatz fällt nur durch Abgleich mit den erwarteten G87-Zielschritten auf.

| Gruppe | Bedeutung in Mikrosekunden |
|---|---|
| `width`, `transitions` | Gesamtzeit von Rumpf und Kopf je Breite und grober Kontextklasse. Embedding ist Teil des Rumpfs. Vorige Breite und keep sind Sitzungsdaten. Null steht bei fehlender Zuordnung. |
| `main`, `blocks` | Ein Block im Hauptstrom. `read` bis zum Experten-Fork, `mix` inklusive Projektionen und möglicher Überlappung, `bridge` bis FFN, `ffn` bei aktivem Nebenpfad bis zum Join-Beginn, `tail` für die Schlussarbeit. Fusionen und vorgezogene HC-Lesevorgänge können im Nachbarintervall liegen. |
| `experts` | `fork` vom Hauptstrom vor dem Fork bis hinter den Join, `wait` direkt um die vorhandene Warteoperation. `side` umfasst Router bis Expertenende samt eventueller Verzögerung. `latent` misst latent_down, `up` den Up-Start, `down` Down mit Norm und gegebenenfalls latent_up. |
| `attention` | `dense` bis einschließlich 2.048 sichtbarer Positionen, darüber `scores` oder erfolgreich gewähltes `filtered`. `splits` meldet 32 aus dem Split-Aufruf oder 0 für den regulären Rückfall. `index` misst die Indexgewichte im Nebenstrom, `iwait` das Warten darauf, `select` die nachfolgende Auswahl und `attn` die Attention einschließlich möglicher Startlücke. |
| `gdp` | `all` schließt den fusionierten Tail ein, `mega` bezeichnet den Mixer, `fused` die Kombination aus separater Projektion und GdpDecodeFused. `gdp` bezeichnet den sonstigen Pfad. `replay` zählt im aktuellen Pass übernommene Zeilen, `settled` eine zuvor eigenständig eingereihte Materialisierung. Deren Dauer wird nicht gesondert gemessen. |

Alle Gruppen liefern Stichprobenzahlen und Summen. Fehlende Intervalle bleiben aus dem Aggregat. Überlappende Zeiten niemals zum Rumpf addieren. Die Profilierung liefert Messpunkte für Folgeversuche. Für A06 prüft [pairs.py](pairs.py) R gegen R+1 mit gemeinsamem keep, Folgeschritt und wiederhergestellter R-Kontrolle. Die aufrufende Versuchsumgebung muss Zustand, gemeinsames Präfix, Routerpfad, Einstellungen und Ergebnis unabhängig abgleichen. Der normale Chat liefert diese Garantien nicht. Cache-Restore löscht die Zuordnung zum vorigen Schritt. Ein Materialisieren außerhalb des Replay-Pfads schließt das Paar aus.

## Reproduktion und offene Prüfungen

Ab `integrations/stock-studio` mit einem vollständigen, bereits über `native88/apply.py` gepatchten Quellbaum und g++ mit C++20 unter Linux ausführen.

```sh
python3 -B lab98/gpu/host.py /pfad/zur/G88-Quelle
```

Der integrierte Lauf unter g++ 14.2 dauerte rund 10,5 s. Das Labor kompiliert die tatsächlichen Disponenten, die Lade-Templates und den Ereignisleser mit simulierten HIP-Aufrufen. Eine Hostspur und synthetische Uhren prüfen Verzweigungen und Feldzuordnung. Die Tests ersetzen weder parallele Arithmetik noch Treiber und Gerätecode.

- K01 umfasst alle 64 Masken bei Breiten 1–8 mit und ohne E2, also 1.024 residente Fälle und 512 Streaming-Kontrollen. Die Diagnose prüft sieben Ereignisse, darunter zwei ungültige, sowie 29 abgewiesene Mutationen. ASan und UBSan liefen mit deaktiviertem LeakSanitizer durch. Der erste LeakSanitizer-Abschluss wurde durch ptrace verhindert.
- A06 umfasst 28 synthetische Paare und 224 unpassende Gegenproben. K05 benötigt echte Folgewerte beim Übergang 7 auf 8, nach Teilübernahme und nach Sicherung.
- K02 prüft 3.009 vorberechnete Slotlisten gegen den echten kurzen Gruppenscan für zwei bis vier Zeilen. 5 Bytes je Slot ergeben bis zu 200 Bytes Listeninhalt. Das Hostmodell verwendet zusätzlich eine Besitzertabelle. Geräteaufwand und Nutzen bleiben offen.
- K04 prüft 144 Dispatchfälle, unzureichenden Puffer und Überlauf mit simulierten Starts. Zwölf unabhängige Referenzfälle mit Gleichständen und Masken prüfen stabile Auswahl sowie zwölf zu kleine Kapazitäten. Der dynamische Splitvergleich und der GPU-Gleichstandstest stehen aus.
- K08 belegt mit 80 Formen die tatsächliche Wahl des gepolsterten Dreierpfads einschließlich Restgrids. K09 prüft als eigenständige Hostreferenz 65.024 BF16-Muster, beide Vorzeichen der Null, 127/128/129 Ausnahmen, abgewiesene Exponenten 254/255 und den 12-Byte-Ausschluss des echten G83-Loaders. Beide Versuche ändern keine numerischen Gerätepfade.

Auf der Radeon zuerst G87 und G88 ohne experimentelle Ladezugriffe bei identischer Arbeit prüfen. Profilaufwand gesondert messen. Danach je Maske getrennt die erwartete Pfadwahl, alle Logits, Folgeausgaben, Wartefehler und Speicher prüfen. Bei Abweichung oder ungültiger Messserie stoppen. Den Nutzen an vollständigen korrekten Antworten ohne Profil in ABBA- und BAAB-Reihenfolge entscheiden.
