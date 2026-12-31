# G88 · Nano-Wörterbuch im Einzelslot

[Backlog L01–L06](../../BACKLOG.md) · [Overlay](../../native88/lookup.py) · [C++](../../native88/lookup.inc) · [Parser](../../lookup88parse.py)

Der Standard nutzt die bisherige Suche und Auswahl. Nur der serielle StrictVRAM-Pfad ohne Guided-Sampling und Logprobs kann den Versuch ausführen. Für einen isolierten Lauf alle übrigen experimentellen Schalter entfernen. Die Schalter werden beim Prozessstart bzw. ersten Gebrauch eingelesen.

| Lauf | Umgebungsvariablen | Erwartung |
|---|---|---|
| Referenz | keine | G87-Auswahl, keine G88-Profilmessung |
| Beobachtung | `OWNGUFO_PROFILE87=1`, `OWNGUFO_TRACE73=1` | `event=nano_lookup88` bei abgeschlossener Suche oder Weiterverfolgung eines Schattenfensters |
| Versuch | `OWNGUFO_LOOKUP88=1` | Nur positive Draft-Temperatur, 12–15 Treffer und volle kurze Breite 3. Die erste geeignete Gelegenheit kopiert, danach MTP, MTP und Kopie. Nur gültige abgeschlossene Schritte trainieren. |
| Pfadkontrolle | Versuch mit beiden Profilvariablen | `trial=1` und `via_mtp=1` belegen die Entscheidung, `ran_mtp=1` den echten Aufruf. Ein Aufruf kann ohne Vorschlag enden. |

Bei gleichzeitigem G87-Wörterbuchversuch hat G87 Vorrang. Die Entscheidung fällt in `LookupDrafts` vor der ersten Draft-Ziehung. Sie nutzt den G87-Vergleich je ausgegebenem Token mit Abklingen 0,875, Wechsel bei mindestens rund 5 % Vorteil und Gegenprobe bei jeder achten Gelegenheit. Die Kopie bleibt hier drei Zeilen breit. 8–11 und 16–32 dienen als Kontrollen. Die zusätzliche Suche und der Schattenvergleich laufen ausschließlich mit Profil. Der Bericht kommt vor dem Abschluss der G87-Zeitmessung. Diagnosezeiten können daher auch die Regelung beeinflussen. Die Gesamtgeschwindigkeit separat ohne Profil messen.

## Auswertung

`parse(line)` prüft die feste Feldfolge und Querbedingungen. Fremde Zeilen werden übersprungen, fehlerhafte G88-Marker lösen `ValueError` aus. `add(result, event)` in Protokollreihenfolge mit eigenem leerem Dictionary pro Lauf aufrufen. Nur gezählte Werte exportieren. Der native Code hält zusätzlich zur bestehenden Historie lediglich Offsets, Klassen, Zähler und Zeiten.

- **L01.** `search_ns` misst die originale Suche einschließlich Fehlschlägen. `survey_ns` misst die zusätzliche Gruppierung. `available` ist der historische Vorrat einschließlich des bereits feststehenden aktuellen Tokens, bei 15 gedeckelt. `gap` kodiert Abstände bis 32, bis 1.024, bis 16.384 und darüber. `region` bezeichnet das Viertel der bisherigen Sitzung, in dem der Treffer beginnt. `first_reject` ist einsbasiert und bei Stopp oder fehlender Ablehnung null. `depth` zählt erreichte Zeilen getrennt von ungetesteten. Stopps sind zensiert. Die Grenzen des G87-Feldlaufs gelten nur bei exakt gleicher Arbeitsfolge.
- **L02.** Bis zu 32 jüngste gleich lange Fundstellen innerhalb der letzten 262.144 Positionen werden nach identischen Fortsetzungen der Länge bis sieben gruppiert. Längere Präfixe zählen bei 32 als gleich lang. `capped` zeigt weitere Fundstellen an. Unterschiedliche Restlängen bilden eigene Gruppen. `branch` zählt nur wirkliche Tokenunterschiede. `lead` und `recent` geben die führende und die vom Standard gewählte Gruppenstärke an. Bei Gleichstand gewinnt die jüngste. Der Vergleich der führenden Gruppe umfasst auch die schon bestimmte Korrektur oder den Bonus, solange diese Auswahl nicht stoppt.
- **L03.** Die bedingte Annahme je Tiefe ergibt sich aus `accepted / reached` bei positivem Nenner. Für einen neuen Planer fehlen gepaarte Feldkosten. `Found` bleibt bei 0,88. Die A/B-Regel kann die Zufallsfolge verändern. Getrennte Standardläufe mit identischem Seed prüfen, danach mehrere Aufgaben und Reihenfolgen ABBA und BAAB gegen die aktivierte Variante.
- **L04.** Nach sieben Annahmen entspricht Position 8 dem schon gezogenen, noch ausstehenden Bonus. `bonus=1` bedeutet Gleichheit und 2 Abweichung. Erst spätere Auswahllisten des Runners zählen für die fortlaufende Auswertung ab Position 8. Das erste abweichende Token beendet das Fenster. `first_difference` enthält absolute Positionen 8–15. `complete` bedeutet Übereinstimmung bis zum verfügbaren Ende. `pending` am Laufende und `censored` kennzeichnen nicht abgeschlossene Fenster, `broken` unvollständige Protokolle. Ein überlappendes zweites Fenster bleibt ausgeschlossen. `follow_us` umfasst berührte Folgeschritte und ist keine Einsparprognose. Ein längeres Verifikationsfenster wurde nicht aktiviert.
- **L06.** Erst bei relevanter Suchzeit lohnt ein separater Index. Es gibt bisher keinen Nachweis dafür. JSON-Escape-Alternativen und eine zweite Indexstruktur sind zurückgestellt.

## Hostprüfung

Aus dem Studio-Integrationsverzeichnis auf einem x86-64-Linux-Host mit g++ und einer durch `native88/apply.py` bereits geprüften G88-Quellkopie ausführen.

```sh
python3 -B lab98/lookup/host.py /pfad/zur/g88-quellkopie
```

Der Test extrahiert die tatsächliche Suche, Auswahl und Rückmeldung. Er ersetzt Engine-Konstanten und die Übergabe der veröffentlichten Auswahl durch kleine C++-Fixtures. Vier Schalterkombinationen, 44 Profilereignisse, Parser-Mutationen, Stopp, Überschreiten des Suchfensters, Gruppenlimit, abweichende Werte hinter demselben Präfix, Bonus und Ausgabe bis Position 15 werden geprüft. Eine unabhängige skalare Suche prüft 500 Historien einschließlich längerer Wiederholungen und über 250 Bonuswerte. Offene Nachweise sind reale Runner-Übergabe, Verteilung und Durchsatz auf der Radeon 8060S sowie repräsentative kalte und warme Chats.
