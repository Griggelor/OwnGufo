# Labor 88 · Wie viele Zeilen ändern sich bei einer Sitzung?

**Empfehlung.** Qwen4-DFlash2 behält seinen Regler. Der aus [Crucible #612](https://github.com/jaedync/crucible-strix-halo/pull/612) übertragbare Teil ist der Vergleich von drei und sieben Vorschlägen. Die Stufe 15 ist mit diesem Drafter unerreichbar. Ein zusätzlicher Deckel kann den Zielaufruf verkürzen, den Aufwand für den schon abgeschlossenen Vorschlag spart er nicht. Im Labor bleibt der Produktpfad unverändert.

## Was Gufo tatsächlich auswählt

Der [G82-Pin 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L136-L164) weist mehr als sieben Vorschläge beim Laden zurück, obwohl die Fehlermeldung nur MTP nennt. Die Einzelanforderung gelangt bei einer Sitzung über DecodeStep zu [PrepareDecode](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L1907-L1958). Tokenbudget, Kontextrest, Sitzungslimit und gegebenenfalls YaRN-Grenze beschränken die Breite. Ein passender Kopiertreffer kann die neuronale Anfrage ganz ersetzen.

1. [Propose](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.cpp) bearbeitet im Drafterrumpf für eine aktive Sitzung acht Zeilen. Kopf und Selektor verarbeiten nur die angeforderten Vorschlagszeilen. Ein vorab von sieben auf drei reduzierter Auftrag kürzt somit diesen Teil. Der bestehende [Aufruf](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L2096-L2123) entscheidet erst danach.
2. [Die Qwen4-Tabelle](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/qwen4_35b_a3b/traits.cpp#L76-L108) aktiviert die langfristige Regel. [ChooseDflash2SessionWidth](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2_policy.hpp) summiert die geschätzte Überlebenswahrscheinlichkeit jedes Präfixes abzüglich des mit der laufenden Rate gewichteten Mehrpreises. Die Rate folgt den ausgegebenen Tokens je modellierter Zeit. Die [Aktualisierung](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L2471-L2489) lernt aus übernommenen Vorschlägen und gegebenenfalls der ersten Ablehnung. Greedy darf vorausschauen, Sampling hält beim ersten ausbleibenden Gewinn an. Tatsächliche Laufzeiten gehen hier nicht ein.
3. [D2Append](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L1721-L1752) begrenzt bis zum Stopp-Token und kann Treffer einer Kopiersuche anhängen. Danach sind noch Grammatikvorschläge möglich. Die [fertige Kette](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L2605-L2635) bestimmt den Aufruf. [Forward und ForwardBody](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor_passes.cpp) verwenden ihre Länge unter anderem für Rollback, Tokenübertragung und Embedding.

## Eigener Hostversuch

Eine Sitzung mit sieben vorbereiteten Vorschlägen, die bestehende Regel würde alle sieben prüfen. Der Deckel wirkt nach der Vorschlagsberechnung. Gemessen sind die an simulierte Schnittstellen übergebenen Größen.

| Fall | Zielzeilen bei Deckel 7 | Zielzeilen bei Deckel 3 | Bytes der Token-IDs |
| --- | ---: | ---: | ---: |
| Nur Anker und Vorschläge | 8 | 4 | 32 → 16 |
| Zweiter Vorschlag ist Stopp-Token | 3 | 3 | 12 → 12 |
| Simulierte Kopie füllt bis auf acht Zeilen | 8 | 8 | 32 → 32 |

Die Kopie ist eine kontrollierte Testannahme. Die echte Suche und Grammatik laufen hier nicht. Unterschiedliche Zeilenzahlen bedeuten unterschiedliche Aufrufgrößen. HIP-Graphen, Auslastung, tatsächliche Speichertransfers, Laufzeit und richtige Folgetokens bleiben ungeprüft.

**Gufo.** 21.870 Entscheidungen mit frischer Kalibrierung pro Fall gegen eine unabhängige ganzzahlige Rechnung. Alle Kombinationen aus 0,05, 0,65 und 0,999 an sieben Positionen, Greedy und Sampling, Kontext 0, 8.192, 123.644, 262.144 und 262.145. Letzteres prüft nur die Sättigung der Kostentabelle. Bei 123.644 folgen 297 von 2.187 Greedy-Fällen und 135 von 2.187 Sampling-Fällen einer Breite über drei. Alle Breiten von null bis sieben treten auf. Im Raster ergibt die früh auf drei begrenzte Entscheidung dasselbe wie die nachträglich gekappte Breite bei unveränderten Wahrscheinlichkeiten. Daraus folgt keine Gleichheit neu erzeugter Vorschläge.

**Gegenbeispiel zur Vorschau.** Bei 123.644 und den Spitzenwahrscheinlichkeiten 0,35 / 0,96 / 0,995 / viermal 0,999 wählt Sampling drei, mit unzulässiger Vorschau auf dieselben Daten sechs. Nach vier Ablehnungen im ersten Kalibrierungsintervall dieser Folge wählt die korrekte Regel null. Die Mutation, die das frühe Ende der Suche entfernt, scheitert an diesem Test.

**Crucible.** Der [Originalregler 961df820](https://github.com/jaedync/crucible-strix-halo/blob/961df820cb2f232afdc6dfba414006c555da344d/engine/model/muse_glimmer/verify_plan.h) nutzt die letzten vier akzeptierten Präfixlängen und gemessene Zeiten. Für diesen Vergleich sind die Zeiten ausschließlich durch die vorhandene Qwen4-Kostentabelle bei 123.644 ersetzt. Die Kombination ist eine hypothetische Übertragung. Die Tabelle stammt von Q4 auf gfx1151. Sie ist keine neue Messung für Windows oder Q8.

| Höchstzahl Vorschläge | Alle Viererhistorien | Davon kürzer geplant |
| ---: | ---: | ---: |
| 1–3 | 353 | 0 |
| 4 | 625 | 0 |
| 5 | 1.296 | 262 |
| 6 | 2.401 | 495 |
| 7 | 4.096 | 843 |

Bei vier statt drei Vorschlägen reicht die modellierte Kostenersparnis selbst bei gleichem Ertrag nicht über die 10-Prozent-Hürde. Bei Limit sieben und vier vollständigen Ablehnungen wählt der Regler drei. Nach acht kurzen Schritten verlangt er eine breite Probe. Sechs akzeptierte Vorschläge in der Probe starten die Historie neu. Die 8.771 Historien sind vollständig aufgezählte Kombinationen, keine Häufigkeitsmessung im Chat. Vor einer weiteren Entwicklung echte Breiten vor und nach Kopien, Stopps, akzeptierte Vorschläge und Verifikationsdauer im selben Durchlauf erfassen. Ein zeitabhängiger Regler würde die bisherige Reproduzierbarkeit gesetzter Seeds gesondert prüfpflichtig machen.

## Wiederholung

Ab `integrations/stock-studio` mit `python3 -I -B lab88/width/check.py`. Das Programm prüft den SHA-256 der [Gufo-Ausschnitte](gufo.inc) aus den oben verlinkten Dateien sowie [Dflash2](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.hpp) und [ModelTraits](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_model/model_traits.hpp). Gufo unter [MIT](../../../../LICENSE). [Testumgebung](harness.cpp.in) ersetzt die umliegenden Objekte und HIP-Aufrufe.

Den optionalen Originalvergleich mit `python3 -I -B lab88/width/check.py CRUCIBLE_ROOT` ausführen. Dafür genügen die beiden per Hash geprüften Dateien `geometry.h` und `verify_plan.h` aus [diesem Unterordner](https://github.com/jaedync/crucible-strix-halo/tree/961df820cb2f232afdc6dfba414006c555da344d/engine/model/muse_glimmer) an ihrer ursprünglichen Stelle. Ohne diese Quellen meldet das Skript den Teil als NOT_RUN. Keine Netzabfrage durch den Test.

Linux, Python 3.12.16, GCC 14.2.0, C++20 mit UBSan. Beide Läufe erfolgreich, 3,327 s ohne und 6,095 s mit Crucible. Keine Sanitizer-Meldung. Im ersten Entwicklungsversuch war der zweite Eingabewert des Gegenbeispiels mit 0,92 im falschen Kalibrierungsintervall. Nach Korrektur auf 0,96 bestehen die Sollwerte. Kein eigener Modell- oder Gerätelauf.
