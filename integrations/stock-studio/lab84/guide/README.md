# Geführte Auswahl in Nano mit G81 · CPU-Labor 84

**Für den 130k-Bildtest bleibt die Grammatik aktiv.** [agent73.py](../../agent73.py) sendet den Werkzeugkatalog bereits zum Bild und danach weiter, mit `auto`, `required`, `auto`. Die Bitte im Text, kein Werkzeug aufzurufen, hebt die Bindung nicht auf. In Gufo [ConstrainChatRequest](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/text/text_model_runner.cpp#L76-L219) baut auch ohne strenges Funktionsschema die Sprachbeschränkung für Werkzeuge auf und bindet sie an den Sampler. [PrepareChat](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/text/model/cpp/text_model_lanes.cpp#L130-L152) berücksichtigt auch einen gesetzten optionalen Wert null, wenn der initiale Zustand kein reiner Inhalt ist. [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_runner.cpp#L197-L209) entscheidet über geführte Auswahl anhand der Samplerkonfiguration. Aus diesen Bedingungen folgt keine Berechtigung, die nächsten MTP-Köpfe blind zu verbinden.

## Versuch für diesen Fall

[PickNear84](near84.inc) optimiert eine Zielauswahl im Hostspeicher. G81 sortiert für [GuidedPick](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_coupled.cpp#L309-L373) zunächst die gesamte unsortierte Liste. Bei ungekuppelter Greedy-Auswahl ist der erste erlaubte Kandidat das Ergebnis. Ein linearer Durchlauf findet den ersten Rang nach demselben Vergleich `Scored` (höherer Wert, dann kleinere ID). Nur bei Ablehnung folgt ein zweiter Durchlauf ohne den bereits abgefragten **Index**. Erst nach zwei Ablehnungen wird der Rest sortiert. Bis 16 Einträge reicht dafür ein lokales Array. Der zweite Durchlauf vermeidet auch für Rang zwei die anfänglich versuchte sofortige Restsortierung.

Gleiche Vergleichsschlüssel haben dieselbe ID. Damit ist sogar die Reihenfolge der Aufrufe von `AllowsToken` identisch, einschließlich Wiederholungen wie 4, 4, 9. Ein Abfragefehler bricht am selben Rang ab. Die Prüfung des Maximums bleibt erhalten. Bei gekoppelter Auswahl, leerer oder überlaufender Liste und nicht endlichen Einzelwerten übernimmt der alte Pfad. Voraussetzung sind gültige Zeilendaten einschließlich nichtnegativer Länge und verfügbarer Speicher. Allokationsfehler haben wegen der veränderten Speicheranforderungen keinen Gleichheitsnachweis. Die Reihenfolge der **MTP**-Kandidaten richtet sich bei Gleichstand nach der Shortlist-Position und bleibt unangetastet.

[Messprotokoll](linux.txt) unter Linux, AMD EPYC 9V74, CPU 3, g++ 14.2, C++20, `-O3 -ffp-contract=off`. Median in ns je Aufruf mit Testgrammatik, jeweils G81 → Kandidat.

| Kandidaten | Rang 1 erlaubt | Erst Rang 2 erlaubt | Alle gesperrt |
| ---: | ---: | ---: | ---: |
| 8 | 56,66 → 15,64 | 54,29 → 23,39 | 72,48 → 74,51 |
| 32 | 210,07 → 40,13 | 213,59 → 69,54 | 309,23 → 351,74 |
| 1024 | 51516,80 → 1188,19 | 52378,80 → 2116,46 | 53649,15 → 56861,62 |

[bench.inc](bench.inc) verwendet 32 deterministisch gemischte Zeilen pro Breite, Aufwärmen beider Varianten und vier ABBA-Runden. Die beiden Tripel zeigen Minimum, Median und Maximum von acht Durchgängen mit je `calls` Aufrufen. Modus 0 hat nur das Nullbudget nach normalem Text. Modi 1–3 entsprechen den drei Tabellenspalten, bei nur einem Kandidaten scheitert auch Modus 2. Die reale Verteilung von Listenbreite, erlaubtem Rang und Überläufen bei 130k fehlt. Vor Übernahme diese Größen aggregiert messen. Bei vielen Ablehnungen kann die Änderung schaden. Die Zahlen sagen nichts über die Dauer von Prefill, GPU-Synchronisation oder Modellgenerierung aus.

## Engere Möglichkeit für Anfragen ohne Grammatik

[Plan84](chain84.inc) betrachtet den Zustand **nach** Annahme des Ankertokens. Im [Sampler](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/runtime/sampling/sampling.cpp#L698-L807) kann ein explizites Nullbudget nach Leerraum weiter auf den Öffner warten. Dieser erzwingt im Test den Abschluss 35, gewöhnlicher Inhalt beendet das Warten. Nach dem erzwungenen Abschluss ist das Budget erledigt.

* Nur ungekuppelt, Temperatur null, keine Strafen oder Logprobs, keine Grammatik, explizit null und genau ein erzwungenes Abschlusstoken. Eine vollständige unveränderliche Stoppmenge muss bekannt sein. Unbekannte oder zustandsabhängige Stopps schließen die Gruppierung aus.
* Ohne erzwungenes Token sind alle gültigen IDs zulässig. Beim möglichen Öffner endet die Gruppe sofort. Ist anfangs ein Abschluss erzwungen, gilt dessen ID auch außerhalb der Shortlist. Die Wahrscheinlichkeiten 1 und 0 liefern dann mindestens 82 Prozent für die erste Fortsetzungsprüfung. Ein Stopp beendet die Gruppe vor dem nächsten Kopf.
* Höchstens die ersten drei Köpfe, gültige absteigende Top-8, Zeilenlimit und konservative Untergrenzen aus Labor 83. Das G81-Verfahren prüft und akzeptiert weiterhin selbst. Kein Gerät führt hier MTP aus.

Bei je 2000 synthetischen Fällen mit bekannter Stoppmenge sinkt die Zahl **simulierter** Übergaben nach normalem Text von 3650 auf 2125, nach Leerraum von 4084 auf 2844 und nach Öffner von 4608 auf 2288. Varianten 3–8 (positives Budget, mehrteiliger Abschluss, Grammatik, Werkzeugpräfix vor bzw. nach dem ersten Entwurf, gekoppelte Auswahl mit Grammatik) und alle 18000 Fälle mit unbekannter Stoppmenge bleiben einzeln. Für die drei Werkzeuganfragen ist diese zweite Idee daher ausgeschlossen.

## Reproduktion

Aus diesem Ordner mit einem unveränderten Gufo-Checkout `CLEAN` bei `4da5cd873eee8af0baa9ff267770fa9ea1119518` mit LF-Zeilenenden unter Linux ausführen. Die Extraktion prüft die Quellstände und wendet den G81-Umbau im Speicher an.

```sh
taskset -c 3 python3 -I -B guide84.py "$CLEAN" --bench
ASAN_OPTIONS=detect_leaks=0 python3 -I -B guide84.py "$CLEAN" --sanitize
(ulimit -c 0 && LC_ALL=C python3 -I -B faults.py "$CLEAN")
```

[guide84.py](guide84.py) verwendet unter anderem den echten Sampler für Budget, Erlaubnis, Annahme und Grammatikentwurf, `GuidedForced`, `GuidedDraftPick81`, `GuidedPredict`, Baumsteuerung und Verifikationsplaner. [tests.inc](tests.inc) vergleicht 19440 Einzelentscheidungen einschließlich 6484 ausgelöster Abfragefehler und 960 Überläufe mit endlichem Maximum sowie 36000 Baumabläufe. Geprüft werden Kopfargumente und -werte, Anfragen, Positionen, Zeilen, Modus, Ausgabe, Annahme und Verlauf. 400 Fälle stoppen am erzwungenen Abschluss und 1600 beginnen direkt mit Werkzeugmarken. [faults.py](faults.py) verlangt für sieben gezielte Fehler jeweils einen Abbruch durch eine verletzte Zusicherung. Alle sieben wurden erkannt. Für [Quicksilver #241](https://github.com/quicksilver-ai/qwen4/pull/241) ergänzen 56 weitere Abläufe die Baumprüfung. Es gibt je einen Treffer und eine Kontrolle ohne Treffer am Ende einer Liste mit 1, 63, 64, 65, 66, 257 und 1025 Stopp-IDs, mit und ohne erzwungenen Abschluss sowie mit bekannter und unbekannter Stoppmenge. Eine absichtliche Begrenzung auf 64 Einträge erzeugte eine unerlaubte weitere Kopfauswertung und wurde erkannt. Das Zeitprotokoll entstand vor dieser separaten Erweiterung. Der ASan/UBSan-Lauf erfolgte ohne Leckprüfung.

[Grammatik, Tokenisierung](state.inc), neuronale Köpfe, Verifikation auf dem Gerät und Übertragung sind Testdoubles. Keine echten Tool-Effekte, keine Integration in `GuidedSelect`, kein Vollvokabularvergleich, kein HIP-, KV-, Abbruch- oder Rollback-Nachweis. Beide Kandidaten bleiben außerhalb des Modellpfads.
