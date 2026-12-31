# Nano G88 · Entwurfszeilen und Gegenproben

[Backlog A05, A09 und S01–S09](../../BACKLOG.md) · [Overlay](../../native88/mtp.py) · [Messlogik](../../native88/mtp.inc) · [Parser](../../mtp88parse.py) · [Vorbefund G87](../../lab97/SAMPLING.md)

## Produktionspfad und Abgrenzung

Ohne `OWNGUFO_MTP88` bleibt die Politik von G87 aktiv. Der Versuch gilt für den serialisierten StrictVRAM-Schritt mit genau einem aktiven Slot, zufälliger Vorschlagsziehung, vorhandenem Sampler und ohne übernommene Kopie. `DecodeStep` begrenzt das Budget, `ProposeBatch` ruft nach `Begin` den Planer auf. `Mtp88` gehört nur zu diesem Schritt. Eine gültige, wegen `Worth` verworfene Verteilung bleibt bis zur normalen Ziehung erhalten. Der Beobachter speichert höchstens sieben lokale Zeilen zu je 32 Kandidaten. Er fordert keine weiteren Logits, Modellaufrufe oder Zufallszahlen an.

| OWNGUFO_MTP88 | Wirkung |
|---|---|
| fehlt oder unbekannt | G87 ohne MTP88-Diagnose |
| observe | Unveränderte Auswahl. Messung bei `OWNGUFO_TRACE73=1` |
| worth | Ab der zweiten bezahlten Zeile zusätzlich behalten, falls die gültige Zeile R × p > 0,20 hat. Die erste Zeile bleibt beim G87-Verhalten |
| next1, next2, next3 | Nur die Vorauswahl bis zur jeweiligen Tiefe erzwingen. Ursprüngliches Worth, freie Plätze, ungültige Zeilen und früherer Stopp gelten weiter |

R ist die geschätzte Reichweite vor der angebotenen Zeile und p deren geschätzte bedingte Annahme. Der Schwellenwert 0,20 ist eine isolierte Hypothese. Die Versuche ersetzen keine Kalibrierung pro Lastklasse. Sie werden nur bei Min-p ohne weitere Filter außer Präsenz zugelassen. Bei ungeeigneter Konfiguration bleibt im Profil nur die Beobachtung. Die experimentellen Entscheidungen funktionieren auch ohne Trace. Die Messserie kann den älteren Trace selbst in Läufen ohne HIP-Profil setzen. In diesem Fall enthält ein aktiver MTP-Versuch weiter den Beobachter. Die Kosten des Beobachters sind kein Zeitgewinn. Ein Prozess liest seinen Schalter beim ersten Zugriff.

## Auswertung

Einmalig belegt `nano_mode88` den erreichten Modus. `nano_mtp88` enthält pro abgeschlossenem Schritt gruppierbare Zähler. Der Parser verwirft freie Felder, falsche Reihenfolge, ungültige Grenzen und widersprüchliche Zählungen. `add` behält nur Summen und Klassen. Keine Token-IDs, Texte, Verteilungen oder Pfade exportieren.

- `calls` zählt zurückgekehrte Angebote, `attempts` die offenen Entscheidungen vor einem möglichen Aufruf einschließlich des letzten negativen Entscheids. `proposed` und `accepted` kommen aus der Verifikation, `emitted` aus den veröffentlichten Auswahlen des Runners. Das Korrektur- oder Bonustoken wird erst im nächsten Schritt veröffentlicht. Ohne Vorschlag kann trotzdem ein Aufruf vorliegen. Direktschritte und Kopien bleiben in den bestehenden getrennten Zählern.
- `depth` zählt ab eins. `verified` braucht eine gezogene und tatsächlich erreichte Zeile. Nach früher Ablehnung bleiben weitere bezahlte Zeilen ungetestet. `tested` nimmt terminale EOS-Fälle aus der Kalibrierung. `calibration` gruppiert nach Tiefe und Zehnteln der Schätzung. Die Klassen tragen Auswahleffekte. In der 7er-Begrenzung hat `limit` Vorrang, bei kleineren Grenzen wird der engere Runner-Wert als `budget` oder `context` gemeldet. Ein explizit kleineres konfiguriertes Draftmaximum muss separat berücksichtigt werden.
- `discarded.first` kommt aus der einmaligen Einzelziehung, `discarded.later` aus der Bonusziehung nach vollständiger Annahme. `usable` erfordert vollständige, normalisierte Verteilungen. Zielrückfall auf die volle Zeile, ungültige Verteilung und nie erreichte Zeile sind unterschiedliche Fälle. Abgebrochene Schritte liefern keine Schätzung. Die Summe `overlap_ppm` geteilt durch 1.000.000 und `usable` schätzt die bedingte Annahme an den gemessenen Positionen. `mass_ppm` begrenzt diese durch die Zielmasse auf der 32er-Menge. Eine Annahme garantiert keine weitere Ausgabe.
- Auf derselben Position verwendet die Gegenprobe `SamplerState::Distribution(logits, ids)` mit der aktuellen Historie einschließlich aller bis dahin angenommenen Vorschläge. Der Sampler ordnet die Strafen nach globaler ID zu und liefert lokale Indizes. Bei `paired` gelten `before_ppm` und `adjusted_ppm` für dieselbe Teilmenge. `generated` zählt im bereits generierten Text enthaltene Kandidaten, `repeated` Treffer in früheren Vorschlägen des Schritts. Die Mengen können sich überschneiden. `prompt_best` prüft nur den ursprünglichen Sieger bei bekannter Historie und positiver Strafe. `observer_ns` erfasst Angebot und Auswertung, keine vollständigen Profilkosten oder Logausgabe.
- G87 zieht q in double, übergibt float an die Verifikation. Das Laborbeispiel p=(¼,¼,½), q=(⅓,⅓,⅓) erhält nach float-Rundung die erlaubte Summenabweichung. Die idealisierte kontinuierliche Ziehung mit gerundetem Nenner und Residuum weicht maximal um 1/67.108.866 ab. Das ist eine mathematische Gegenprobe. Ein Fehler im Feld ist damit nicht vermessen. Die Präsenzvariante zieht nie aus dem alternativen q. Für S06 muss die Kopplung vor einer Aktivierung numerisch nachgewiesen werden.

## Reproduktion unter Linux

Aus dem Studio-Verzeichnis mit dem nach G88 überlagerten Quellbaum als Argument. Python 3.12 und g++ 14, C++20. Stand 31.12.2026.

```sh
python -B lab98/mtp/host.py /pfad/zur/G88-Basis
python -B lab98/mtp/exact.py -v
python -B lab98/mtp/syntax.py /pfad/zur/G88-Basis
```

- Host, 16,22 s. Die installierten Funktionen ProposeBatch, BatchVerifyPlanner, SampledDraftRow und Mtp88 durchliefen elf Szenarien in fünf Modi jeweils mit und ohne Profil. Sechs Randfälle und zwölf abgewiesene Mutationen. Der Host ersetzt Gerät, Slot, Tokenizer, Zufallsquelle und Rust-Verteilung. Die Baseline ist derselbe Quellstand mit deaktivierter Option.
- Exakte Rechnung, 0,71 s. Acht Tests bestanden. 1.800 p/q/Präsenz-Kombinationen, 72 Varianten ganzer linearer Folgen und 18 Blockvergleiche einschließlich EOS, Budget und Boni. Der Blockvergleich verwendet alle hypothetischen Zielfolgen als Referenz. Ein Test zeigt einen falschen Geschwisterzustand mit identischer erster, aber abweichender zweiter Folgeentscheidung. S07–S09 sind ausschließlich Laborgegenproben. Kein GPU-Baum, keine serielle KV-/GDP-Gegenprüfung und kein produktiver Blockalgorithmus.
- Optionaler Syntaxlauf, 42,09 s. Alle drei vollständigen geänderten C++-Übersetzungseinheiten mit echten Projekt-Headern und Ersatzdeklarationen für HIP bestanden. Kein Link- oder Windows-Nachweis. Die drei abgeschlossenen Prüfungen hatten keine übersprungenen Fälle. Frühere Fixture-Fehler bei Rückgabetyp und Geschwisterbeispiel wurden korrigiert.
- Zielhardware offen. Für die Referenz mit Seed 85 pro Schritt die G87-Aufrufe und Annahmen abgleichen, zuerst unveränderte Ausgaben und Folgezustand prüfen. Danach je einzeln wirksame Schalter, Ausschlüsse, Abbruch, Neustart und Zeit pro vollständiger korrekter Antwort messen. Bei unvollständiger Abdeckung oder widersprüchlichen Zählern keine Aktivierung.
