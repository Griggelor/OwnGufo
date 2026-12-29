# Labor 88 · DFlash2 und die Vorauswahl

**Entscheidung am 29.12.2026.** Die Qwen4-Kandidatenwahl zunächst unverändert lassen. [Gufo #2688](https://github.com/gufo-org/gufo/pull/2688) ist zusammengeführt, geprüft am Stand `4f0f2e80`. Die Ersparnis betrifft DFlash2 nach dem Laden. Für Nano mit MTP oder einen Windows-Stopp bei 4.654 MiB Shared ist daraus keine Entlastung belegt. Flash Next bleibt gesperrt.

## Was die Skizze verliert

Prüffrage vor einer Übernahme ist, ob exaktes Nachrechnen der 64 Kandidaten immer den besten Kopfwert zurückholt. [shortlist.py](shortlist.py) widerlegt das im mathematischen Modell des [Encoders](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_mmq/head_sketch.hpp#L240-L310) und des [Schätzers](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_mmq/head_sketch_estimate.hip.cpp). Nur der erste Durchgang hat ein Bit pro Gewicht. Der zweite verfeinert ausgewählte Zeilen mit einem weiteren Bit. Die probabilistische Fehlerschranke des separaten Zielkopfverfahrens gilt für diese grobe Vorauswahl ohne Schranke nicht.

- Nach der Rotation sei die Eingabe überall eins. Der grobe Code 14 mit Schrittweite 1/14 bildet sie exakt ab. 128 gegensätzliche Zeilenpaare ergeben Mittelwert null. 127 Paare wechseln zwischen +1 und −1, ihre Skalarprodukte sind null.
- Der Gewinner wiederholt dreimal +3 und fünfmal −1 pro Achterblock. Exakt erzielt er K/2, nach dem ersten Vorzeichencode −4K/7. Der Gegenvektor erhält +4K/7. Von acht Gruppen zu 32 hat eine ein positives Maximum, sieben erreichen null. Das Histogramm mit 256 Klassen setzt die Schwelle auf null. Der Gewinner scheidet vor dem zweiten Code aus, obwohl dieser K/2 wiedergeben würde. Nach exakter Nachwertung bleibt als Bestwert null statt 1.024 bzw. 1.280. Eine durchweg positive Kontrollzeile gewinnt mit K.
- Das ist ein konstruiertes Beispiel für Vorschlagsverlust. Kein Nachweis falscher Ausgabetokens, einer Häufigkeit auf echten Gewichten oder eines Nachteils gegenüber Q2_K. Die [Vorschlagsroutine](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_engine/dflash2.cpp#L718-L761) kann weitere Vokabeln ergänzen. Zielverifikation, konkrete Rotation, GGUF, Rundungsfehler der GPU und Sampling sind nicht simuliert.

Ab `integrations/stock-studio` mit `python3 -I -B lab88/dflash/shortlist.py -v`. Linux, CPython 3.12.16, drei Tests bestanden, keine Fehlschläge oder Auslassungen, 0,062 s im Wiederholungslauf. Zwei Breiten, sechs zyklische Permutationen je Variante, Histogrammgrenzen und Heap-Rundung. Die isolierte Mutation von `a >= limit` zu `a > limit` scheitert an fehlenden Kandidaten. Kein HIP-, Windows-, GPU- oder Modelllauf.

## Laden und Dauerbelegung

Der [Pin 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine.cpp#L275-L294) öffnet DFlash2 vor `MakeHeadPlanar`. Seine [Zweibit-Skizze](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_mmq/head_sketch.hpp) hat ein anderes Layout. Ein isolierter Austausch des Schätzers würde unpassende Daten lesen. [#2688](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_engine/engine.cpp#L287-L302) ruft nach dem Öffnen erst `PrepareHead` und dann [UseHeadSketch](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_engine/dflash2.cpp#L388-L400) auf. Q2_K bleibt bis nach der Scratch-Allokation erhalten.

Rechenbeispiel mit 248.320 Zeilen, 84 Byte je 256 Gewichte und 186.112 Byte Scratch für 64 Eingaben. Nur die beiden Drafter-Allokationen, einzeln auf 2 MiB gerundet. Zielskizze, Treiber und alle übrigen Speicher fehlen in der Rechnung.

| K | Q2_K | Kurzzeitig zusammen | Danach bei Erfolg | Differenz zu Q2_K |
| --- | ---: | ---: | ---: | ---: |
| 2.048 | 160 MiB | 162 MiB | 2 MiB | 158 MiB |
| 2.560 | 200 MiB | 202 MiB | 2 MiB | 198 MiB |

Zusätzlicher Risikofall im PR. [AddHeadSketch](https://github.com/gufo-org/gufo/blob/4f0f2e804ba33da93cc4fdc21dd36729a93c7363/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L1936-L1966) plant bei unterstützter Form die Skizze. Bei Build-Status 1, etwa für einen Nullkopf, läuft der Loader ohne nutzbare Skizze weiter. Dann bleibt Q2_K erhalten. Der Plan kann den Dauerbedarf unterschätzen. Diesen Rückfall und die Überlappung vor einer Übernahme mit injiziertem Status und belegten Bytes je Phase prüfen. Kein beobachteter Feldfehler.

## Fremdmessungen und nächster Vergleich

Gufo meldet auf Gorgon Halo gfx1151, ROCm 10.1, bei einer Sitzung Qwen4 UD-Q4 mit DFlash2 greedy 129,1 → 130,4 Tokens/s und UD-Q8 111,2 → 111,7. Die 167 MB weniger für Qwen4 sind kein gemessener Spitzenwert. Der [zusätzliche CI-Bericht](https://github.com/gufo-org/gufo/pull/2688#issuecomment-8196196058) nennt bestandene Q4-Prüfungen. Windows auf Strix Halo bleibt offen. Die neue Kalibrierung für Stichproben und der Reader für unveränderte Gewichte sind Flash-Next-spezifisch.

[Crucible #612](https://github.com/jaedync/crucible-strix-halo/pull/612) ist zusammengeführt. [Der Regler](https://github.com/jaedync/crucible-strix-halo/blob/961df820cb2f232afdc6dfba414006c555da344d/engine/model/muse_glimmer/verify_plan.h) schätzt aus vier akzeptierten Präfixen und gemessenen Durchlaufzeiten die gemeinsame Breite 15, 7 oder 3. Für Muse-Glimmer EXL3 auf Strix Halo 85 W mit ROCm 10.2 gewinnt adaptive Prosa bei vier Nutzern 32,1 % gegenüber 15, bei einem Nutzer 19,60 statt 19,77 Tokens/s. Drei von zwölf gemischten Viernutzerantworten weichen ab. Der Regler ist im exakten Modus deaktiviert. Gufo hat bereits eigene Sitzungs- und Batchentscheidungen. Keine zweite Regelung hinzufügen.

Für einen späteren Qwen4-Vergleich erst den vorhandenen Regler festhalten. Gleiche Modell- und Kontextdaten, Cachezustände und Eingaben in A–B–B–A vergleichen. Gewählten Kopfpfad, Rückfall, tatsächliche Breite, akzeptierte Länge, Zeit pro verifiziertem Token, Greedy-Text, Folgezustand sowie HIP- und WDDM-Maxima getrennt beim Laden und im Betrieb erfassen. Bei verändertem Sampling zusätzlich die Verteilung prüfen. Keine Aktivierung aus diesem Hostversuch.
