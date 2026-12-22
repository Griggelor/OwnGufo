# Rulith-Erfahrungen für OwnGufo

Diese Notiz überträgt frühere Rulith-Experimente auf die künftige OwnGufo-Arbeit. Sie ist eine Entscheidungshilfe und keine Freigabe für Laufzeitänderungen. Die Zahlen stammen aus unterschiedlichen Builds und Lasten. Sie dürfen nicht zu einem gemeinsamen Bestwert verrechnet werden. Für den aktuellen Einstieg gelten [Roadmap](ROADMAP.md), [Feldstatus](STATUS.md) und [Build-Notizen](BUILD.md).

## Was aus Rulith übertragbar ist

### Wörterbuch und Chat-Lookups

Rulith hatte neben MTP exakte Kopien und Wörterbuchtreffer als zusätzliche Draft-Quellen. Der Verifikator des Zielmodells prüft weiterhin jedes vorgeschlagene Token. Der Nutzen hängt davon ab, ob eine Suche Treffer rechtzeitig und billiger als die Modellvorschläge findet. Treffer dürfen nicht als MTP-Akzeptanz gezählt werden.

Für OwnGufo sind zwei getrennte Lookup-Versuche vorgesehen. Der erste ergänzt kürzere Treffer in der bestehenden Chat-Suche. Der zweite erlaubt die Suche auch im Verlauf vor den jüngsten 16.384 Tokens. Beide einzeln gegen Gufos vorhandene Suche und ohne Änderung der Generierung vergleichen. G64 ändert die Suche noch nicht. Erst eine gemessene Lücke rechtfertigt den zusätzlichen Aufwand pro Runde.

Messfälle müssen freie Prosa, Code, Werkzeugaufrufe, Wiederholungen und lange entfernte Kopien trennen. Erfassen, wie viele Tokens gesucht, vorgeschlagen, verifiziert, übernommen und verworfen wurden, außerdem Suchzeit, Verifikationszeit und Gesamtzeit bis zur bestätigten Antwort. Bei Werkzeugen gehören Argumente und Rücklesen zur Korrektheit. Ein bloßer exakter Treffer oder freigegebener Tool Call beweist keine erfolgreiche Wirkung.

### Adaptive Spekulation und Verifikator

Die Rulith-Regler wählten Draft-Breite anhand gemessener Kosten pro ausgegebenem Token. Sie sollten erst nach ausreichend Beobachtungen vergleichen und einen Vorteil oberhalb des Rauschens verlangen. Feste Breiten 1, 2 und 3 sowie direkter Zielmodelllauf bleiben notwendige Kontrollen. Bei Nano galt die automatische Auswahl nur unter den wirksamen Grenzen aus Profil, Anfrage, Tabellen, Laufzeit und Restbudget.

Ein wichtiger Feldbefund war die scheinbare Automatik, die gar nicht zugelassen wurde. In Test61 blieb Nano bei Breite 3, während `slots_set=1` und `sampled_slots_set=1` die neue Auswahl sperrten. Die Tabellenherkunft blieb ungeklärt. Ein gesetzter Testschalter allein war daher kein gültiger A/B-Beleg. Vor jeder Messung muss das Log die Zulassung, Vorschlagsquelle, angeforderte und tatsächlich ausgeführte Breite, angenommene Positionen, ausgegebene Tokens und Rücknahmen zeigen.

Gufo-Verifikation ist die kritische Kompatibilitätsgrenze. Getestet werden müssen Ziel-Logits, sichtbare K/V-Positionen, kausale Maskierung, IDs und Zustand nach Teilannahme oder Ablehnung. Ruliths direkte K/V-Zugriffe und F32-Zwischentensoren sind ein Vergleichskandidat, keine Annahme über Gleichheit. Für gesampelte Verläufe, Grammatik, Stopps, Rücknahme, Rekurrenz und Werkzeugfortsetzung braucht es eigene Fälle. Verzweigte Greedy-Entwürfe erst prüfen, wenn diese Zustände pro Elternzeile korrekt fortgeführt werden.

### Prefill

Der frühere Rulith-Langkontext zeigte, dass eine bessere Draft-Ausbeute die Gesamtlatenz nicht allein löst. Bei Nano muss zuerst der kalte Aufbau und die inkrementelle Verarbeitung langer Präfixe verstanden werden. Indexer, Top-k, Masken, Attention, Projektionen, Experten, GDP und MTP-Nachführung einzeln zeitlich abgrenzen. Geplante Graphknoten oder Tensorgrößen sind keine GPU-Zeitmessung. Diagnose mit Synchronisation gehört nicht in Durchsatzläufe.

Bei langen Kontexten die auswählbaren Positionen, Gleichstände, Masken, Indizes und Logits gegen einen geordneten Referenzpfad prüfen. Der kürzlich korrigierte Gufo-Grenzfall mit mehr als 4.096 gleichen Scores ist ein Regressionstest. Keine Auswahl darf kausale oder sichtbare Positionen verlieren. Eine Änderung ist nur dann ein Prefill-Erfolg, wenn sie die gesamte kalte oder inkrementelle Anfrage beschleunigt, korrekte Antworten erhält und Speichergrenzen einhält.

## Modellbezogene Grenzen

| Modell | Einsatz der Rulith-Erfahrung | Grenzen und Priorität |
| --- | --- | --- |
| Nano | Höchste Priorität für lange Prefills und getrennte MTP-/Lookup-Messungen. Frühere Agentenläufe belegen stabilen Langchatbetrieb, aber nicht die Korrektheit jeder Antwort. | Nicht vom einzelnen schnellen Feldlauf auf 130k, Bilder oder Werkzeugwirkung schließen. Die neun-Bilder-Messung hatte getrennte PP- und Decode-Versuche. Vorschlagsbreite erst nach bestätigter Zulassung bewerten. |
| Flash Next | Gemeinsamer Kontrollfall für Wörterbuch, MTP/DFlash2 und Bildhistorie. Der frühere Feldvergleich hielt den Bildaufbau ähnlich, führte aber unterschiedliche Drafter und Antworten aus. | Nicht den beobachteten Abstand als MTP-Kosten auslegen. Bild-Callback und MTP-Nachführung zeitlich trennen, Präfix und Mediengeometrie bewahren. EXL3 separat von GGUF vergleichen. |
| Muse | Als späterer Lookup- und DFlash2-Fall aufheben, mit Aufgaben gleicher Art und Länge. Frühere kurze Antworten lagen nahe beieinander, und Treffer waren stark in einzelnen Antworten gebündelt. | Zurückgestellt, bis ein passendes Windows-Modul und vergleichbare Aufgaben bereitstehen. Einzelne lange Treffer rechtfertigen keine breitere Verifikation. Freie Prosa, Bearbeitung und strukturierte Ausgabe getrennt messen. |

## Messbasis und frühere Fehlschläge

Die Rulith-Serie Test61 lief auf Windows x64 mit Ryzen AI MAX+ PRO 395 und Radeon 8060S, einem Slot, 262.144 Kontextplätzen, Batch und Microbatch 2.048. Nano nutzte MXFP4 mit integriertem MTP und Projektor. Der sichtbare Sampler war Temperatur 0,6, Top-k 20, Top-p 0,95, Min-p 0 und Präsenzstrafe 1,5. Diese Werte beschreiben den alten Lauf. Für Gufo verwenden wir eine eigene Vergleichsreihe.

| Beobachtung | Einordnung für OwnGufo |
| --- | --- |
| Nano verarbeitete im Agentenlauf 84.907 neue Positionen und erzeugte 17.920 Tokens in 22 Antworten. Gemessen wurden 37,92 TG/s über reguläre Ausgaben und ca. 65 ms je MTP-Runde. | Langchat und Präfixwiederverwendung funktionierten in dieser Serie. Die Raten belegen keine Qualität und sind nicht derselbe Lastfall wie ein kalter Aufbau bei 130k. |
| Nano verarbeitete in Test61 124.271 neue Positionen bei 2.048 vorhandenen in 188,972 s, rund 658 PP/s. Im späteren Test62 erreichten einzelne, nicht gepaarte Varianten 991,39 PP/s und separat 33,54 statt 32,21 TG/s. | Die Einzelwerte dürfen nicht kombiniert oder als reproduzierter Vorteil gelten. Roadmap-Ziel ist 2.000 PP und 50–70 TG im selben korrekten 130k-Lauf. |
| 18 HTTP-400-Antworten im Agentenlauf folgten dem Muster `max(Aufrufe − 2, 0)`. | Starke Erklärung ist die damalige Studio-Budgetanfrage mit mehreren aufeinanderfolgenden Assistentennachrichten. Das beweist weder einen Speicherfehler noch 18 fehlgeschlagene Tool-Ausführungen. Keine automatische Wiederholung. Werkzeugergebnis und persistierten Zustand gesondert verifizieren. |
| Ein früher Nano-Verlauf erzeugte eine lange Schleife im Thinking. Wiederholungsschutz pausierte die Kopiensuche und begrenzte später die Ausgabe. | Schutzmechanismen dürfen nicht mit dem Draft-Abschalten verwechselt werden. Schleifen aus dem Lernsignal ausschließen und Inhalt, Rücknahme sowie Folgefrage kontrollieren. |
| Flash Next war im Test61-PP mit neun Bildern langsamer als ein anderes Originalpaket, obwohl die Bildgeometrie übereinstimmte. | Builds, Draft-Methoden und Antwortinhalte waren nicht angeglichen. Der Vergleich isoliert keine einzelne Ursache. |
| Muse zeigte bei kurzen Aufträgen nur kleine Unterschiede und ungleich verteilte DFlash2-Treffer. | Keine globale Breitenempfehlung aus einem langen oder erfolgreichen Einzelfall ableiten. |

Die häufigsten methodischen Fehler waren, UI-Anzeigen statt tatsächlicher Engine-Ausführung zu verwenden, gesperrte Anpassung als Automatik zu behandeln, Diagnosezeiten in Leistungswerte zu mischen und Teilmengen verschiedener Antworten zu vergleichen. Bei Antworten außerdem die Zeit zwischen HTTP-Anfragen, Wiederaufnahme und Modellzeit trennen. Dieselbe Eingabe heißt nicht dieselbe effektive Last, wenn Kontext gekürzt oder ein Präfix anders wiederverwendet wird.

## Nächste Experimente

1. **Werkzeugvertrag zuerst.** Auf einer isolierten Testumgebung eine harmlose Zustandsänderung mit unabhängigem Rücklesen nach Neustart ausführen. Unveränderte Nachbarfelder, genau eine Wirkung, Wiederaufnahme nach Fehler und keine doppelte Ausführung bestätigen. Den Platzschätzungsfehler separat vom Generierungs- und Schreibpfad messen.
2. **Lookup isolieren.** Dieselbe gespeicherte Chat-Historie mit Basissuche, kürzeren Treffern und älterem Verlauf ausführen. Pro Variante gleicher Prompt, Modell, Sampling, Ausgabelimit und Cachezustand. Treffer vor und nach dem 16.384-Token-Fenster eigens markieren. Erst wenn die Basissuche eine konkrete Lücke lässt, die Varianten aktivieren.
3. **Draftkosten vergleichen.** Direkter Zielpfad und feste Breiten 1, 2 und 3, danach adaptive Wahl. Die Lookup-Quelle separat zuschalten. Decodergebnis und Korrektheit kontrollieren. Zeit je Runde und je korrekt ausgegebenem Token, angenommene Positionen und verschwendete Prüfpositionen messen.
4. **Nano-Prefill lokalisieren.** Kalt 131.072 frische Textpositionen, 131.072 vorhandene plus 2.048 neue und einen echten Bild-/Werkzeugchat getrennt ausführen. Zusätzlich 16k und 64k für Skalierung. Greedy und Studio-Sampling separat. Direkten Lauf ohne Draft mitführen.
5. **Flash Next als Gegenprobe.** Gleiche Medienfolge und Präfix, dann MTP und DFlash2 einzeln. Bildcallback und Nachführung getrennt erfassen. Änderungen an Medienautomatik, Präfixübernahme oder Speicherbudget nur bei belegtem Nutzen und bestandener Rückkehr zwischen Text- und Bildpfad erwägen.
6. **Muse später.** Sobald passendes Windows-Modul vorliegt, identische Aufgaben für freie Prosa, Bearbeitung und strukturierte Ausgabe mit Zielmodell allein und DFlash2 vergleichen. Keine Übernahme aus Nano-Messwerten.

## Empfohlenes Messprotokoll für Optimierungen

- Mindestens drei wechselnde A/B-Paare je Lastfall, Median und Streuung berichten. Kaltstart, warmes Präfix, Diagnose und Normalbetrieb nicht vermischen.
- Modell-, Drafter-, Projektor-, Quantisierungs-, Engine- und Samplerstände, Kontextlänge und effektive Eingabetoken dokumentieren. Kürzung, Cache und Präfixübernahme explizit nachweisen.
- Mindestens fünf Seeds für gesampelte Produktionsfälle. Auffällige Unterschiede mit zwanzig Seeds nachprüfen. Greedy-Kontrolle separat halten.
- Korrekte Textausgabe, frühe und späte Kontextfragen, Bilder, Tool-Aufruf, Rücklesen und Fortsetzung prüfen. Keine doppelte oder verlorene Wirkung. Ein Werkzeugfehler oder falsche Antwort sperrt die Freigabe unabhängig von Geschwindigkeit.
- Ein Vorteil zählt nur, wenn die Zeit bis zur bestätigten vollständigen Antwort sinkt und nicht bloß ein Teilkernel schneller ist. Unter rund fünf Prozent oder innerhalb der Streuung zurückstellen.
- Lookup-Treffer, MTP-Vorschläge, angenommene und ausgegebene Tokens sowie Zielverifikation separat zählen. Beleg des tatsächlichen Dispatches und der Modellvariante ist Pflicht.
- Jede Änderung einzeln abnehmen und zurückrollbar halten. Erst einzeln qualifizierte Änderungen kombinieren. Keine generierten Texte im Adapter ergänzen oder umschreiben.

Weiterführende Details stehen in [Roadmap](ROADMAP.md), [Feldmessungen](FIELD62.md), [Build-Notizen](BUILD.md) und [Status](STATUS.md).
