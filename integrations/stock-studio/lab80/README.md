# G80 · Messungen und offene Versuche

[Produktionsstand](../G80.md) · [Roadmap](../ROADMAP.md) · [Bauanleitung](../BUILD.md)

Die folgenden Versuche haben unterschiedliche Reichweiten. Der Bildpfad ist im Adapter enthalten. Die Compiler-Varianten und die neuen Indexformate bleiben ausschließlich in diesem Entwicklungsverzeichnis. Sie ändern weder das Modell noch die ausgelieferte HIP-Laufzeit. Stand 27. Dezember 2026.

**Aktuell [G80R2](R2.md)** mit konservativer Greedy-Entscheidung, Messpaaren für große Bilder und zehn synthetischen Flash-Szenarien.

**Fortsetzung [G80R1](R1.md)** mit Messpaaren zum Bildleser und zum Streaming, binärer Argumentprüfung, kausalen Indexgrenzen und einem MTP-Versuch mit verzögerter Rückgabe. Die folgenden G79/G80-Messungen behalten den ursprünglichen Leser in beiden Armen.

## Bildanfragen aus Studio

[Messprogramm](../checks/transport80_bench.py) · [Einzelmessungen](transport-linux.json)

Linux, Python 3.12.16, 15 Messpaare mit wechselnder Reihenfolge. Derselbe Aufruf von `bridge.translate` einschließlich JSON-Prüfung. Im Vergleichsarm wird genau der alte Writer eingesetzt. Ein eigener Durchlauf mit `tracemalloc` liefert die Python-Allokationsspitze, die übrigen Durchläufe den Median der Prozesszeit. Die Rückgabebytes wurden jeweils gegen das Soll geprüft. Der 8-MiB-Datenwert ist synthetisch. Kein Bilddecoder, Netzwerk, Modell oder GPU beteiligt.

| Fall | G79 ms | G80 ms | Python-Spitze in MiB, alt → neu |
|---|---:|---:|---:|
| ASCII und große Bild-URI, Umschreiben nötig | 66,32 | 27,60 | 26,00 → 16,64 |
| Unicode und Bild | 94,03 | 57,61 | 40,00 → 40,00 |
| Maskierte Zeichen und Bild | 63,66 | 26,78 | 32,01 → 16,64 |
| Längerer gemischter Verlauf | 105,36 | 66,36 | 44,22 → 44,22 |
| Unverändert weitergereichtes Bild | 52,17 | 52,39 | 40,00 → 40,00 |
| Viele Zahlen | 31,70 | 31,97 | 8,37 → 8,37 |
| Viele Felder | 75,16 | 79,00 | 22,97 → 22,86 |

Der erste Ansatz lief bei großen numerischen Listen auf einzelne Python-Aufrufe pro Element hinaus. Die Begrenzung auf große Daten-URIs, höchstens 1.024 Elemente im Vorabtest und Tiefe unter 64 hält diesen Fall beim Standardencoder. Die letzte Kontrolle bleibt in dieser Messung rund 5 % langsamer. Eine weitere Verkürzung der Vorprüfung wäre nur bei messbarem Anteil im realen Profil sinnvoll. Bei großen Unicode-Eingaben kann schon das Einlesen die Spitze festlegen. Das Protokoll `media_json80` zeigt im Feld den gewählten Pfad. Es meldet keine gemessene CPU-Zeit.

## Registerbelegung im Windows-Binary

[Prüfer](resources.py) · [Negativtests](selftest.py) · [Rohdaten für G73 und G79](compiler.json) · [Windows-Experiment](https://github.com/Griggelor/OwnGufo/actions/runs/52105767724) · [Workflow](../../../.github/workflows/studio-gpu-lab80.yml)

Die Eingaben sind die separat verifizierten nativen ZIPs. Der Prüfer liest PE- und COFF-Abschnitte, entpackt die Zstandard-Bundles und liest die AMDGPU-Metadaten der gfx1151-ELFs. Codefingerabdrücke beziehen sich ausschließlich auf den jeweiligen GPU-Abschnitt `.text`. Gleiche Symbolnamen aus verschiedenen Objekten bleiben als Mehrfachvorkommen erhalten. Beschädigte Dateigrenzen, ein falsches Ziel und unvollständige Ressourcenfelder brechen den Test ab.

G73 und G79 enthalten je 127 Geräteobjekte, davon 122 mit gleichem Code. Von 4.917 bzw. 4.921 Einträgen stimmen 4.915 in Name und erfassten Ressourcendaten überein. Die Zahl der Nano-Einträge steigt von 312 auf 316. Beide haben sechs Kernel mit gemeldeten VGPR-Auslagerungen, 37 mit SGPR-Auslagerungen und neun mit privatem Segment. Das ist kein Beleg für sechs ausgeführte Problemkernel. Die Zähler aus dem Compiler sind keine gemessenen Zugriffe auf Arbeitsspeicher.

Der erste Versuch scheiterte am nicht gefundenen AMD-Bitcode. Im zweiten ermittelt der Workflow den Pfad über `ockl.bc`. Der erste G80-Stand vor der zusätzlichen Top-K-Korrektur ist für diesen Vergleich geeignet. Alle vier separat übersetzten Basismodule stimmen im GPU-Code mit jeweils einem G79-Objekt überein. Alle 246 erfassten Einträge finden sich dort mit gleichen Ressourcen wieder. TheRock 10.1.0, Windows x64, gfx1151, gleicher Quellstand und gleiche Optionen außer der untersuchten Änderung.

| Modul | Kernel | Geänderte Ressourceneinträge ohne SLP | Geänderte Einträge mit O2 | Summe der VGPR-Spillzähler in allen drei Varianten |
|---|---:|---:|---:|---:|
| kernels | 121 | 3 | 0 | 0 |
| prefill | 92 | 2 | 20 | 58 |
| mega_gdp | 11 | 0 | 0 | 2 |
| mega_batch | 22 | 0 | 0 | 13 |

Ohne SLP sinkt `GdpConvFixKernel` von 94 auf 59 VGPR. Zwei MoE-Varianten steigen von 96 auf 101 und 95 auf 101. Eine weitere sinkt von 106 auf 104. Beide vollen Q8-Kernel bleiben bei 240 VGPR, 29 gemeldeten Auslagerungen und 120 Byte privatem Speicher. Keine globale Compilerumstellung. Ein lokaler Versuch für GDP setzt einen nachgewiesenen Laufzeitanteil voraus.

Auch das Q4-Modell nutzt [Q8-Projektionen](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_weights.cpp#L59-L126). [Ganze Kacheln ab 128 Zeilen](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/hip/nemochonk_prefill.hip#L2275-L2326) können die beiden `GemmQ8RegWKernel` mit FP32-Ausgabe erreichen. Der Vierzeilen-GDP-Pfad hängt unter anderem von gepackten Skalen ab. Die drei betroffenen Batch-Varianten setzen mehrere Sitzungen voraus.

## Nachweis an der Windows-EXE von G80

[Ergebnisse je Symbol](q8-binary.json) · [Prüfprogramm](q8_binary.py) · [Sieben Gegenproben und Referenztests](q8_binary_test.py) · [Compilerexperiment](https://github.com/Griggelor/OwnGufo/actions/runs/52106961742/artifacts/17975298352) · [Native Eingabe G80](https://github.com/Griggelor/OwnGufo/actions/runs/52109027057/artifacts/17978668924)

Der Vergleich liest die eingebetteten gfx1151-Objekte, ordnet Funktionen aus der ELF-Symboltabelle ihren Codebytes und Compilerangaben zu und prüft erst die G79-Basis, dann jede volle G80-Kachel. Alle sechs Funktionen stimmen in Codebytes und den sieben geprüften Ressourcenangaben mit der jeweiligen Laborreferenz überein. Das gesamte Prefill-Objekt muss sich unterscheiden, weil die EXE Kontroll- und spezialisierte Varianten gemeinsam enthält.

| Vollkachel | Codebytes | VGPR | SGPR | VGPR-Auslagerungen | Privates Segment in Byte |
|---|---:|---:|---:|---:|---:|
| FP16 · Kontrolle | 62.396 | 240 | 28 | 29 | 120 |
| FP16 · Addition | 15.576 | 235 | 54 | 0 | 0 |
| FP16 · Schreiben | 54.896 | 231 | 34 | 0 | 0 |
| FP32 · Kontrolle | 60.064 | 240 | 32 | 29 | 120 |
| FP32 · Addition | 13.184 | 220 | 54 | 0 | 0 |
| FP32 · Schreiben | 52.512 | 216 | 34 | 0 | 0 |

Alle sechs melden Wave32, 36.864 Byte gemeinsamen Speicher und keine SGPR-Auslagerung. Der SGPR-Bedarf der Additionsvarianten steigt auf 54. Über die ganzen EXEs hinweg stimmen 123 von 127 Geräteobjekten im Code überein. Die erfassten Einträge steigen von 4.921 auf 4.925, davon Nano von 316 auf 320. Die Zahl der Nano-Kernel mit VGPR-Auslagerungen bleibt bei sechs, da beide alten Varianten als Kontrollen mitgeliefert werden. Der statische Vergleich belegt weder die Pfadwahl im Betrieb noch gesparte Zeit. Für den direkten Zeitvergleich dient `Nano-Q8.cmd` mit identischer EXE und vier kalten Textläufen. Der Bildfall bleibt Aufgabe der vollständigen Serie.

## Verlustfreie Aufteilung der Indexschlüssel

[CPU-Experiment](index80.cpp) · [Rohdaten](index80.csv) · [G79-Gegenbeispiel für reines FP8](../checks/fp8_index79.py)

[Basalt #4963](https://github.com/jesdga95/basalt/pull/4963) schlägt für Qwen4 eine kompakte Vorauswahl mit exakter Nachbewertung vor. Die Ausgangslage weicht von unserer ab. Basalt vergleicht mit 512 Byte pro gepooltem Block. [Gufo Qwen4](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/kernels_select.hip.cpp#L15-L101) beginnt bei 256 Byte, vier Abfragen pro Position und 512 ausgewählten Viererblöcken. Bei 2.049 bis 2.051 sichtbaren Tokens reichen die vollständigen Blöcke noch nicht für einen echten Auswahlvergleich. Erst 2.052 ergeben 513 volle Blöcke. Der [Prefill](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/kernels_select.hip.cpp#L1091-L1136) hat bereits eigene Abkürzungen. Rerotation und Wiederherstellung erfordern konsistente Zusatzdaten.

Für [Nano](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_config.hpp#L52-L54) prüfen wir vier Köpfe mit je 128 FP16-Komponenten, vorzeichenbehaftete Gewichte und 2.048 ausgewählte Positionen. Der getrennte INT8-Versuch dient als Vergleich. Der eigene Ansatz zerlegt jeden FP16-Wert in zwei verlustfreie Teile. Eine erste Auswertung liest die oberen Bits und setzt die unbekannten unteren Bits auf die Intervallmitte. Die exakte Darstellung entsteht durch Zusammensetzen beider Teile. Hinzu kommt je Schlüssel eine nach oben gerundete FP32-Fehlergröße. Bei 131.072 Positionen über acht Hauptschichten sind das rechnerisch 4 MiB zusätzlich, gegenüber 160 MiB für einen separaten 160-Byte-Index. Das setzt den Ersatz des Layouts voraus. Eine parallele vollständige FP16-Kopie, temporäre Listen und MTP sind darin nicht enthalten.

Für Original x, Näherung y und Abfrage q wird die Differenz der skalaren FP32-FMA-Summen durch die Norm von q multipliziert mit `||x−y|| + γ128 · (||x|| + ||y||)` begrenzt. Es gilt `γ128 = 128u/(1−128u)` und `u = 2⁻²⁴`. Die Produkte endlicher FP16-Werte liegen im normalen FP32-Bereich oder sind null. Die Rechnung verwendet einen Sicherheitsaufschlag und weitet die Intervalle nach außen. Bei negativen Gewichten tauschen obere und untere Grenze ihre Rolle. Das Verfahren ist auf die hier geprüfte skalare Referenz beschränkt. WMMA-Rundung, Subnormale, Kompilereinstellungen und extreme Gewichte benötigen eigene Nachweise.

Die jeweils 2.048-größte Unter- und Obergrenze bilden ein Intervall für den Grenzwert. Nur Werte strikt außerhalb dieses Intervalls sind sicher. Gleichstände bleiben in der exakten Auswahl. Der Test vergleicht die vollständige aufsteigende ID-Liste einschließlich kleinerer IDs bei Punktgleichheit gegen eine unabhängige Vollsortierung. Die Referenz liest zu Prüfzwecken alle Originale. Im Produkt dürfte dieser Zugriff nur für die unklaren Kandidaten erfolgen.

**Eigene Simulation mit 131.072 Schlüsseln und acht kausalen Abfragen**. Die acht Abfragen ergeben zusammen 1.048.548 sichtbare Schlüsselpaare. Jede Spalte der beiden rechten Kostenangaben setzt 256 Byte je erneut gelesenem Schlüssel an.

| Vorstufe | Ohne Korrektur fehlende IDs | Exakte Nachbewertungen | Verschiedene Schlüssel dafür | Byte je Schlüssel bei getrennten Scans | Bei vollständig geteiltem Scan |
|---|---:|---:|---:|---:|---:|
| INT8 in 16er-Gruppen | 74 | 9.062 | 8.792 | 162,21 | 177,17 |
| 12 + 4 Bit | 53 | 7.745 | 7.551 | 197,89 | 210,75 |
| 10 + 6 Bit | 218 | 32.279 | 28.914 | 171,88 | 220,47 |
| 8 + 8 Bit | 826 | 252.467 | 115.869 | 193,64 | 358,31 |

Die Rechnung addiert zu den zuerst gelesenen Bytes den Anteil der Nachlesevorgänge mal 256. Bei geteiltem Scan zählt die Vereinigung der benötigten Schlüssel, bei getrennten Scans die Summe. Kein Cachemodell, keine Schätzung von Laufzeit, Hilfslisten, Speichertransaktionen oder Kosten der Bitextraktion. Bei acht gemeinsam ausgewerteten Zeilen ist 12+4 der aussichtsreichste der drei geteilten Ansätze, bei einer einzelnen Zeile 10+6. Die Form könnte eine einmal getroffene Layoutwahl nicht kostenlos ändern. Bei 8+8 gehen die Einsparungen im geteilten Fall verloren. Identische Schlüssel, Nullgewichte und exakte Auslöschung können einen vollständigen Rückfall **nach** dem ersten Scan verursachen. Die Spalten `below_bound_before_fallback` und `ambiguous_before_fallback` sind vor dieser Entscheidung gezählt.

**Prüfumfang**. Vier Varianten, acht endliche Szenarien, insgesamt 100 Auswahllisten bei 6.890.936 bewerteten Paaren, keine abweichende Liste nach der Korrektur. Alle 65.536 FP16-Bitmuster einschließlich Slot-Wiederverwendung durchlaufen die drei geteilten Formate. Nichtendliche Schlüssel werden separat vor dem Packen abgewiesen. Das ist kein Test eines GPU-Rückfalls. Eine absichtlich genullte Fehlergrenze wird erkannt. Zwei Builds, davon einer mit ASan und UBSan, ergaben bytegleiche CSVs. LeakSanitizer war deaktiviert. Reale Modellverteilungen, eine nachweislich konservative GPU-Grenze und Messungen gegen den vorhandenen Filter stehen aus. Kein Format ist für das Paket aktiviert.

## Decode ohne Rücklesen des Überlaufflags

[Ausführbarer Hostversuch](decode_guard.py) mit der transformierten Produktionsfunktion `IndexerTopKDecodeFiltered`, der realen Stichprobenauswahl und Baummaske. Die HIP-Aufrufe sind simuliert. Über die 63.489 ganzzahligen Präfixgrößen von 2.048 bis 65.536 vollständigen 16er-Kacheln steigen die ausgewählten Kachelindizes streng an und bleiben vor der ersten neuen Position. Das umfasst sowohl den 130k-Fall als auch die höheren Stichprobenstufen. Für 1.152 Aufrufe mit 1–8 Zeilen, neun Längen, vier Speichergrößen und vier Betriebs- bzw. Fehlerfällen stimmte die Verzweigung mit der unabhängig gezählten oberen Grenze je Teilbereich überein. Drei absichtliche Änderungen wurden erkannt.

Der Verzicht auf das Rücklesen setzt zwei Eigenschaften voraus. Erstens passt der schlimmste Fall an Kandidaten in die zugewiesenen Plätze. Zweitens müssen die in der Stichprobe gewählten Schlüssel im Vollscan mit identischen Bewertungen die Schwelle erreichen. Die erste Eigenschaft folgt für die geprüften Formen aus der Aufteilung. Die zweite setzt auch übereinstimmende GPU-Rechnung voraus. Der künstliche Fehler setzt trotz ausreichender Stichprobe die Ergebnisanzahl auf null und das Überlaufflag auf eins. Bei 216 Aufrufen mit hinreichendem Platz kehrt der Host ohne Prüfung des Flags erfolgreich zurück. In 72 Fällen mit kleinerem Puffer liest er das Flag und verwirft den Versuch. Das ist eine Grenze unter Fehlerinjektion. Ein regulärer Auslöser bei korrekten Gewichten ist bisher nicht belegt.

## Reproduktion aus integrations/stock-studio

Die Python-Abhängigkeiten für die Objektprüfung sind nur für dieses Offline-Labor erforderlich. Die nativen ZIPs vorab anhand ihrer SHA-256-Werte prüfen. Mit dem Workflow-Eingang `compiler` entstehen die vier Vergleichsmodule, mit `epilogue` die isolierten Varianten des Q8-Kernels. Der historische Compilervergleich verwendet den Quellstand aus dem verlinkten Lauf.

```bash
python3 -B lab80/decode_guard.py "$upstream"
python3 -B checks/transport80_bench.py --runs 15
python3 -m pip install msgpack==1.2.4 zstandard==0.25.0
python3 -B lab80/selftest.py engine73.zip engine79.zip
python3 -B lab80/resources.py engine73.zip engine79.zip --lab compiler.zip
python3 -B lab80/resources.py engine79.zip engine80.zip --epilogue epilogue.zip
python3 -B lab80/q8_binary_test.py engine79.zip epilogue.zip
python3 -B lab80/q8_binary.py engine79.zip engine80.zip epilogue.zip --sha256 b7dc4cf94e9b48441c0f787065bb6eaf9fad1c27a8fa1e7cba4bec9c3fbd6eb4 > /tmp/g80-q8.json
cmp /tmp/g80-q8.json lab80/q8-binary.json
g++ -std=c++20 -Wall -Wextra -Werror -O3 -march=native -ffp-contract=off lab80/index80.cpp -o /tmp/index80
/tmp/index80 > /tmp/index80.csv
cmp /tmp/index80.csv lab80/index80.csv
g++ -std=c++20 -O2 -march=native -ffp-contract=off -fsanitize=undefined,address -fno-sanitize-recover=all -no-pie lab80/index80.cpp -o /tmp/index80san
ASAN_OPTIONS=detect_leaks=0 /tmp/index80san > /tmp/index80san.csv
cmp /tmp/index80san.csv lab80/index80.csv
```
