# G86 · Nano auf gfx1151 im Vergleich

Für die Windows-8060S zuerst je Verifikationszeile messen, wie viele Kandidaten nach der exakten Zielprojektion verbleiben und wie oft eine vollständige Zeile zum Host muss. Beim MTP-Entwurf lässt sich unabhängig davon prüfen, ob eine kleinere Vorschlagsverteilung die Zahl ausgegebener Tokens je Millisekunde erhöht. Die folgenden Werte stammen aus Fremdversuchen. Sie belegen keinen eigenen Gewinn.

## Messbasis vom 30.12.2026

Die [Gufo-Tabelle](https://gufo.blog/benchmarks/nemochonk-nano) hat sich seit [Labor 94](../../lab94/references/README.md) geändert. Bei 131.072 Positionen, 2.048 neuen Eingabetokens, 128 Ausgabetokens und einem Nutzer meldet sie für UD-Q4_K_XL mit Q8_0-MTP im gemischten Profil 2.329,13 Token/s Prefill und 80,35 Token/s Decode. Repetitiver Text erreicht 83,65 Token/s Decode. Laut [Messprotokoll #2717](https://github.com/gufo-org/gufo/pull/2717) sind die Strix-Zeilen Kopien der Messung auf **8065S**, Linux 7.3.7, ROCm 10.1, Gufo `5efa445e7`. Weder die Differenz zu den früheren 72,91 Token/s auf der 8060S noch die Differenz zu einem kalten Windows-Bildlauf mit 130.000 frischen Positionen isoliert eine Softwareänderung.

## Zielkopf und Verifikation

[Crucible #669](https://github.com/jaedync/crucible-strix-halo/pull/669) berichtet auf der 8060S für DeepSeek und Qwen4 von 86,39 Prozent weniger übertragenen Ziel-Logitdaten. Die GPU verdichtet native EXL3-Werte, der Host prüft die ausgelassene Masse. Die gemeldeten 13.920 übereinstimmenden Token-IDs prüfen Stichproben. Sie beweisen keine Gleichheit aller Wahrscheinlichkeiten. Im dortigen exakten Modus bleibt die Optimierung aus.

G85 hat mit [LinearRule85 und CollectNear](../../lab94/decode/README.md) bereits eine kompakte Auswahl für Min-p und positive Präsenzstrafe. Sie spart weder die vollständige Q8-Projektion noch garantiert sie, dass jede Zeile in 1.024 Einträge passt. Als nächster Versuch bietet sich die getrennte Auswertung jeder Zeile an. Bei höchstens C ausgelassenen Werten mit Obergrenze U und Temperatur T ist ihre gesamte unnormierte Masse relativ zum Maximum M höchstens `C × exp((U − M) / T)`. Dafür müssen die Grenzen nach allen Strafen gelten. Ein sicherer Top-p-Schnitt erfordert beides.

- Selbst bei maximaler Restmasse erreicht das gewählte Präfix die Schwelle. Selbst bei Restmasse null bleibt sein Vorgänger darunter.
- Kein ausgelassener Wert kann vor dem letzten Präfixtoken stehen. Bei Gleichstand, unklarer Rundung, unvollständiger Liste ohne gültige Schranke oder verändertem Samplerzustand bleibt die volle Zeile maßgeblich.

Die tatsächliche Filterreihenfolge und die Normalisierung müssen zusätzlich mit dem Referenzsampler übereinstimmen. Testfälle mit Präsenzwechsel nach einem akzeptierten Token und Überlauf in nur einer von mehreren Zeilen prüfen die Übergabe.

[Crucible #672](https://github.com/jaedync/crucible-strix-halo/pull/672) meldet für Nano bei T = 1 und Min-p = 0,005 in fünf Vergleichspaaren auf gfx1151 6,989 Prozent mehr Durchsatz gegenüber dem früheren Screening. Die PCA-Projektion mit anschließender Ein- und Zweibitprüfung schließt Mehrzeilenaufrufe aus. Die statistische Grenze z = 8,5 und null beobachtete Auslassungen im Audit sind kein deterministischer Beweis. Auch G85s `hip/nemochonk_head_screen.hip` beschreibt eine statistische Schranke je Zeile und Eingabe. Die sichere Min-p-Grenze der Hostauswahl allein rechtfertigt daher keine Erweiterung dieses Gerätepfads auf bisher vollständig berechnete Zeilen.

## MTP und Wörterbuch

[Basalt #5513](https://github.com/jesdga95/basalt/pull/5513) ersetzt bei Mistral 5 Nano auf zwei CUDA-Karten ohne festen Seed den besten Einzelvorschlag durch Ziehen aus vier Kandidaten. Der Autor meldet 7,1 Prozent mehr Tokens je Fenster im kurzen ABBA-Vergleich und 4,1 Prozent in einem langen Paar. Die Zeit pro Fenster kann sich dabei ändern. G85 zieht im entsprechenden Samplingpfad bereits aus bis zu 32 Kandidaten (`SampledDraftRow` in `nemochonk_speculative.cpp`). Auf denselben Präfixen zunächst die Überlappung `Σ min(pᵢ,qᵢ)` von Ziel p und tatsächlich normalisiertem Entwurf q für 4, 8 und 32 Kandidaten vergleichen. Diese Größe beschreibt die erwartete Annahme eines Schritts bei Rejection Sampling. Ein kürzerer Ausgabepuffer spart erst dann Projektionsarbeit, wenn auch die vorgelagerte Auswahl weniger Werte berechnet. Kopien mit Vorschlagswahrscheinlichkeit 1 separat zählen.

[llama.cpp #35200](https://github.com/ggml-org/llama.cpp/pull/35200) liefert einen Gegenversuch zur Vergrößerung des Wörterbuchs. In älteren Quokka-40B-Messungen auf einer RTX 3090 Ti traf der Skip-Gram-Ersatz 31 von 31 Vorschlägen, griff aber nur in 31 von 569 Runden. Suffixsuche mit diesem Ersatz erreichte 33,09 gegenüber 37,44 Token/s mit einfacher N-Gramm-Suche. Für G85 sucht `Find81` bereits über bis zu 262.144 Positionen nach 8 bis 32 übereinstimmenden IDs. Neue Indexformen zuerst auf den verfehlten Fällen bewerten. [Die Windows-Gegenprobe](../../lab92/views/README.md) zeigt verdrängte Treffer bei doppelten Zeilenansichten. Getrennte Kontrollen für deutsche Prosa, JSON, nummerierten Quelltext, CRLF und identische Wiederholungen verhindern, dass häufige Kopien eine Regression im normalen Chat verdecken.

## Nächster Vergleich

Bei jedem neuen Gufo-Messstand Commit, wirkliche Maschine, Eingabelänge, Kontexttiefe, Sampling und Cachezustand dokumentieren. Im Windows-Vergleich G85 und Kandidat abwechseln. Pro Quelle und Tiefe Versuche, akzeptierte Präfixlänge, ausgegebene Tokens, Entwurfszeit, Verifikationszeit, Rückfälle und Wandzeit auswerten. Greedy gegen autoregressive Ausgabe prüfen, Sampling gegen die vollständige Ziel- und Restverteilung. Bei weniger übertragenen Bytes ohne bessere Gesamtdauer bleibt der Leistungsgewinn offen.
