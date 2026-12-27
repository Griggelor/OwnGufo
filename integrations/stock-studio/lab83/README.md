# Labor 83 · Entscheidung vor dem nächsten nativen Umbau

[Ergebnisse der Runde](../G81R2.md) · [MTP](MTP.md) · [AVX2-Suche](lookup83.md) · [Vergleichsprojekte und KV8](upstream.md) · [Kernel-Metadaten](kernels.json)

Die beiden Windows-Programme sind im G81R2-Vollpaket separat enthalten. Die normale Inferenz lädt sie nie. Sie prüfen nur isolierte Teile der geplanten Änderung. Die Untersuchung zu kürzeren Entwürfen läuft separat mit einem vorhandenen Serienbericht. Für Aufbau und Prüfbefehle siehe [BUILD.md](../BUILD.md).

## Prefill mit einer Liste auf dem Gerät

[Generator](compact.py) · [Versuchsaufbau](compact.inc) · [Fehlerinjektion](faults.py) · [Ausgangsversuch](../lab82/README.md)

Im [G81-Server](../native80/prefill.py) kann ein einziger Überlauf die erneute Berechnung einer ganzen Gruppe auslösen. Labor 82 vergleicht die gesamte Gruppe und die selektive Wiederholung. Hier rechnen beide Varianten genau dieselben sechs Zeilen nach. Der neue Vergleich beginnt nach dem Filter, mit identischen Zählern und Kandidaten. Der allgemeine Überlaufhinweis des Filters ist bereits bekannt.

| Gruppe | Ungültige Zeilen, nullbasiert | A liest vor der Entscheidung | B liest vor der Entscheidung |
|---|---|---:|---:|
| 512 Zeilen bis Position 65.536 exklusiv | 33 | 2.048 Byte | 0 Byte |
| 33 Zeilen bis Position 130.000 exklusiv | 0, 1, 16, 31, 32 | 132 Byte | 0 Byte |

**A** liest die Längen auf den Host, verbindet benachbarte Zeilen und startet den bisherigen dichten Scorer pro Bereich. Kleine Bereiche können die geteilte Top-K-Auswahl benutzen. **B** erstellt die Liste mit einem einzelnen GPU-Thread in aufsteigender Reihenfolge. Bis zu 512 Einträge halten den seriellen Anteil klein. `MappedScore83` liest Q und Gewichte an den ursprünglichen Positionen. Nur die Ausgabereihen liegen dicht hintereinander. `MappedTop83` schreibt die 2.048 ausgewählten IDs pro Zeile an die ursprünglichen Ziele zurück. Für B bleibt die Startgröße durch die ganze Gruppe vorgegeben, leere Blöcke kehren früh zurück. Der Vergleich umfasst die unterschiedliche Auswahlmethode und die Kosten der leeren Blöcke. Aus der Differenz lässt sich keine reine Kopierzeit ableiten.

Die Liste verwendet in derselben Warteschlange bereits freigegebenen Kandidatenspeicher hinter dem größtmöglichen Scorebereich. Zulässig sind höchstens 512 Zeilen, eine positive auf vier ausgerichtete Breite bis 131.072 und mindestens `rows * ld + rows + 1` Wörter zu je vier Byte. Eine volle 512er-Gruppe bei `ld = 131072` belegt die gesamten 256 MiB bereits ohne Liste. Das Labor lehnt sie für B ab. Bei einer späteren Integration dort den bisherigen Pfad erhalten. Länge null bedeutet erneut berechnen, 2.048 bedeutet fertig, jede andere Länge invalidiert die ganze Liste. Vor einer produktiven Übernahme auch bei Gerätefehlern einen definierten Abbruch mit ungültigem Ergebnis sicherstellen.

### Fehler, Gegenproben und Messumfang

- Die dichte Ausgangsfunktion bildete für die zweite Hälfte unvollständiger Kacheln unter Umständen einen Zeiger hinter dem erlaubten Bereich. Bei 33 aktiven Zeilen konnte dies im zweiten Block vor der bedingten Schreiboperation auftreten. Die Schreibbedingung schützte die reale Adresse. Ein ungültiger Zugriff wurde nicht beobachtet. Beide Arme in Labor 83 bilden den Index erst innerhalb des gültigen Zweigs. Der G81-Server und Labor 82 sind unverändert. Die analogen Stellen dort vor dem nächsten nativen Bau separat prüfen.
- Der erste Versuch verwendete identische Query-Zeilen. Jetzt variieren die Abfragen um den exakten Faktor 16. Der Kehrwert im Gewicht hält die analytische Rangfolge konstant. Bewusst falsche Zeilen für Query, Gewicht oder Position führen jeweils zum erwarteten Fehler `mapped score`. Die unabhängige Erwartung prüft die sortierten IDs einschließlich deterministischer Gleichstände und der kausalen Grenze.
- Der CPU-Test prüft die generierte Scorelogik mit simulierter Blockausführung und skalarer Auswahl. Beide Arme lieferten dieselben 1.116.160 IDs. Zusätzlich wurden für beide Gruppen keine, verstreute und ausschließlich ungültige Zeilen sowie je eine fehlerhafte Länge geprüft. ASan und UBSan liefen mit deaktivierter Leckprüfung. WMMA, GPU-Synchronisation und die echte HIP-Auswahl sind nur im Geräteversuch abgedeckt.
- Die Windows-Programme wurden [für gfx1151 gebaut](https://github.com/Griggelor/OwnGufo/actions/runs/52166633190). Der erste [Compilerlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52165719354) benötigte für `MappedScore83` 252 VGPR. Die überarbeitete Variante legt die 32 kausalen Grenzen gemeinsam mit den Gewichten im LDS ab und verwendet die bestehende Barriere. Sie belegt 151 VGPR und 33.920 Byte LDS, der dichte Vergleich 166 und 33.792. Auch die Adressberechnung änderte sich. Die Ursachen für den Unterschied wurden nicht einzeln vermessen. Alle 14 Kernel beider EXEs weisen Wave32, keine gemeldeten Registerauslagerungen und null feste private Bytes auf. Diese Angaben belegen keine Laufzeitverbesserung.
- Das Windows-Protokoll verwendet nach A und B zum Aufwärmen vier Durchgänge A–B–B–A. Die Zeit umfasst die Arbeit ab den wiederhergestellten Eingaben bis zur Gerätesynchronisation. Rücklesen für Gleichheitsprüfung und Dichtetests liegt außerhalb. Die Entscheidung auf dem Gerät vermeidet nur den Zwischenabruf der Längen. Die Beobachtung des endgültigen Ergebnisses bleibt erforderlich.

## Adaptive Verifikation vor dem Feldtest

[Präfixprofil](../prefix83.py) · [Auswertung](caps.py) · [Tests](check_caps.py)

Bei gleichem Mittel von einem angenommenen Entwurf je Runde kann die Verteilung 1 und 1 oder 2 und 0 sein. Bei einer Begrenzung auf einen Vorschlag behält die erste Folge beide Treffer, die zweite verliert einen. Deshalb werden Kosten und Anzahl je akzeptierter Länge erfasst. Der Bericht hält die zeitliche Reihenfolge und die Tokens nicht fest.

`python3 -I -B lab83/caps.py PFAD_ZUR_SERIE.json` prüft die fünf Stufen der G81R2-Serie gegen die gebundene EXE, die Zähler, den Bildfall und die Langtests. Es wertet nur die jeweils erste kalte Anfrage für Text und Bild getrennt aus. Es prüft unverzweigte lineare MTP- und Wörterbuchvorschläge sowie unverzweigte Greedy-Bäume. Geführte Bäume, gekoppelte Auswahl, alternative Äste und rein erzwungene Vorschläge bleiben außen vor.

Für eine feste Gruppe sei A die Anzahl angenommener Entwürfe, T die gesamte gemessene Rundenzeit und L die Summe der Treffer jenseits der betrachteten Grenze. Alle Entwürfe werden zunächst unverändert erzeugt. Wenn das Kürzen nur Verifikationszeit spart, muss die eingesparte Zeit größer als `T × L / A` sein, damit die Zahl angenommener Entwürfe pro Mikrosekunde steigt. `min_recorded_us_to_save` ist die kleinste ganzzahlige Ersparnis dafür. `excluded_even_if_verify_free` bedeutet, dass auch der Wegfall der gesamten protokollierten Prüfzeit diese Grenze verfehlt. Bei fehlenden Treffern oder fehlender Zeit bleibt die Variantenliste leer.

Die Aussage gilt nur für die aufgezeichneten ganzzahligen Mikrosekunden, dieselbe Rundenauswahl und unveränderte frühere Vorschläge. Eine Änderung am Drafter selbst verändert auch dessen Zeit. Korrekturtokens, frühere Stopps und spätere Anfragen können die tatsächliche Entscheidung umkehren. Die Rechnung gibt deshalb keine neue Breite vor. Eine Prüfung mit exakten Brüchen über 24.640 Kürzungen, eine simulierte vollständige Serie und sechs Ablehnungsfälle bestanden.

## Nächster Vergleich auf der 8060S

Zuerst die [reguläre Serie](../README.md) mit echtem Nano und Bild durchführen. Bei null Überläufen entfällt der Nutzen der Nachberechnung für diesen Lauf. Bei null geeigneten Greedy-Übergängen entfällt der Nutzen der aktuellen MTP-Verkettung. Nur nach unauffälligem Lauf und mit entladenen Modellen den relevanten Einzeltest starten. Keine automatische Übernahme aufgrund eines positiven Einzelergebnisses.
