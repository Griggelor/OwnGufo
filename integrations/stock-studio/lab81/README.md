# G81 · Nachweise und Grenzen

27.12.2026 · [Änderungsbericht](../G81.md) · [Plan](../ROADMAP.md) · [Windows-Paket](../PORTABLE.md)

Vergleichsbasis ist der native G80-Stand aus dem Vollpaket G80R2. Beide Varianten bauen auf [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) auf. Alle Befehle in diesem Dokument beginnen in `integrations/stock-studio`, `CLEAN` bezeichnet einen separaten unveränderten Checkout dieses Commits. Die Programme wenden die Transformationen in temporären Kopien oder im Arbeitsspeicher an. Die Ergebnisse sind Host-, Struktur- und Binärnachweise. Durchsatz und Stabilität mit Modell und Grafiktreiber sind offen.

## Welcher Weg wird bei Temperatur null benutzt?

Das Feldprotokoll setzt Temperatur null, deaktiviertes Denken und ausdrücklich `reasoning_budget_tokens=0`. Der [Rust-Parser](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/protocol/chat_request/src/reasoning.rs#L126-L145) behält eine vorhandene Null. Der [C++-Adapter](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/text/chat_request.cpp#L296-L300) setzt die Option. Bei automatischem Ausgabezustand kann die [Textverarbeitung](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/text/model/cpp/text_model_lanes.cpp#L148-L151) dafür auch bei null ein [Budget](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/ext/text.cpp#L119-L178) anlegen. Mit Nano-Kontrolltokens ist deshalb geführte Auswahl zu erwarten. Werkzeuge können eine zusätzliche Grammatik einführen. Der [Runner](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_runner.cpp#L269-L304) unterscheidet gekoppelte, geführte und reine Greedy-Auswahl.

Diese Prüfung hat den ersten Entwurf verworfen. Ein Prüfprogramm, das nur `greedy81` einspielt und dann ausschließlich Greedy verlangt, würde am echten Nullbudget vorbeimessen. In G81 laufen jetzt die langen HTTP-Gegenproben mit simulierten Guided-Ereignissen. Ein zusätzlicher Test vergleicht die echten C++-Picker. Weder Budget noch Temperatur oder Werkzeugschema werden für eine günstigere Pfadwahl geändert.

## Native Gegenproben

```bash
export ASAN_OPTIONS=detect_leaks=0
python3 -B checks/native81_test.py "$CLEAN"
for test in lookup settle guided gap
do
  python3 -B "checks/${test}81_test.py" "$CLEAN" --sanitize
done
```

Die C++-Tests liefen optimiert sowie mit AddressSanitizer und UndefinedBehaviorSanitizer. LeakSanitizer blieb im überwachten Prozess aus. Der erfolgreiche Speichervergleich kann daher keine Leckfreiheit belegen.

| Prüfung | Beobachtung | Grenze |
|---|---|---|
| [Quellstand](../checks/native81_test.py) | Genau fünf gegenüber G80 geänderte Nano-Dateien, CRLF erhalten, späte beschädigte Eingabe ohne Teiländerung abgewiesen, Doppelanwendung abgewiesen | Der exakte Pin bleibt Voraussetzung. |
| [Geführte Wahl](../checks/guided81_test.py) | 78.850 Fälle, 5.120 Rückfälle, 4.096 erzwungene Token, 7.690 injizierte Ausnahmen, 252.688 gleich geordnete Erlaubnisabfragen. Beide Kandidaten und die Float-Bits ihrer Wahrscheinlichkeiten stimmen überein. | Echte Kandidatenauswahl und Gumbel-Funktionen. Synthetischer Samplerzustand. |
| Allokationen in dieser Wahl | 73.730 Top-8-Fälle. Gemessene C++-Allokationen 559.972 → 0. Für andere Breiten bleibt die bisherige Funktion zuständig. | Nur die Auswahlfunktion. Speicher des Samplers, Modells und Treibers ist davon unabhängig. |
| [Baum und Wartepunkte](../checks/settle81_test.py) | Je Modus 32.000 Fälle über vier Auswahlwege, fünf Varianten. Je Variante 69.945 Top-Rückgaben und Baumformen 24.550 / 4.110 / 3.340. Insgesamt 64.000 ausgelassene Warteaufrufe in den beiden geeigneten Varianten, null in der Kontrolle. | Echte Baumfunktion, beide Picker, Rückruf und Wartebedingungen. GPU, Session, Grammatikzustand und Fehlersignale simuliert. |
| Fehler und Ausschlüsse | Je Modus 36 Fehlerinjektionen, 32 Ausschlüsse, 16 erzwungene Grammatikfälle und vier Grenzprüfungen. Auch bei einer vorab erzwungenen Folge ohne Top-Aufruf bleibt die Barriere. | Gilt für die geprüfte Reihenfolge im Quellstand. Neue GPU-Arbeit vor `BeginPass` erfordert erneute Prüfung oder Rücknahme der Freigabe. |
| [Greedy-Übergänge](../checks/gap81_test.py) | Je Variante 32.000 simulierte Situationen, 51.790 Aufrufe, 21.750 rechnerisch mögliche Übergänge. Sieben echte Kostenmeldungen bis zur Auswertung und ein gezielt ungültiger Messwert. | Kein Gerätelauf. Die Logit-Regel ist nur ein Beobachter für reine Greedy-Auswahl. Sie steuert keine Tokenwahl. |

Die Größen für die geführte Auswahl bleiben acht IDs und acht Werte. Eine Ablehnung entfernt genau den ersten passenden Eintrag. Übrige Kandidaten behalten ihre Reihenfolge. Das ist wichtig, weil ein noch ungeprüfter Kandidat den Nenner der Softmax beeinflussen kann. Eine Vorfilterung aller verbotenen Token hätte die Rechnung verändert. Die Rückleitung für andere Breiten erfolgt vor der ersten Zustandsabfrage. Ein früher Versuch fragte ein erzwungenes Token andernfalls zweimal ab.

## Wörterbuch

```bash
python3 -B checks/lookup81_test.py "$CLEAN" --bench
taskset -c 2 python3 -B checks/lookup81_test.py "$CLEAN" --bench
```

Die [Prüfung](../checks/lookup81_test.py) verwendet die bisherige Referenz und die vollständige Ausgabe. Je 45.483 Fälle mit 23.957 Treffern für SIMD und Skalar. Die Kurzprüfung fragt bei regulärer Tiefe nur nach einem Treffer ab acht gleichen Token. Die volle Auswahl sucht unverändert bis 32 und entwirft bis zu sieben Token. Das Suchfenster bleibt bei 16.384. Es wird keine vollständige 130k-Suche pro Runde angenommen.

[Messreihe](lookup-linux.txt), Linux-CPU, Mikrosekunden je Vorprüfung bei 131.072 Positionen. Drei Läufe auf derselben logischen CPU nach einem ungebundenen Lauf. Die folgende Tabelle nimmt den Median der drei an die CPU gebundenen Laufmediane.

| Fall | G80 | G81 |
|---|---:|---:|
| Ohne Treffer | 1,807 | 1,810 |
| Naher 32er-Treffer | 0,036 | 0,014 |
| Entfernter 16er-Treffer | 1,775 | 0,444 |
| Dichte Kandidaten | 3,751 | 3,653 |

Der ungebundene Lauf enthielt beim Fehlschlag eine deutliche Verschlechterung von 1,865 auf 4,837 µs. Auch gebunden schwankten einzelne Werte stark. Es gibt keinen pauschalen Zeitgewinn. Die Varianten mit Treffern rechtfertigen den Feldvergleich. Ein alternativer SIMD-Test mit gemeinsamem Maskenzweig wurde wegen schlechterer dichter Fälle verworfen.

## Prefill und echte Windows-Kompilierung

```bash
python3 -B lab81/prefill.py "$CLEAN"
python3 -B lab81/prefill.py "$CLEAN" --emit-hip /tmp/prefill81.hip
```

[Generator](prefill.py) und [Prüfkörper](prefill.inc) verwenden die unveränderten G80-Prefill-Kernel aus der kumulativen Transformation. Schlüsselzahlen 65.539, 130.000 und 131.109. Jeweils Einzelzeilen sowie Gruppen zu vier und acht. Der höchste Wert dient ausschließlich dem separaten Laborpuffer. Die Modellserie hat 131.072 Plätze.

Die CPU-Prüfung deckt 72 Zeilen mit 1.179.648 Stichprobenwerten, 1.053.342 Kandidaten und 147.456 ausgewählten IDs ab. Die vollständige Suche bestätigt die Top 2.048 jeder Zeile. Sieben absichtliche Fehler wurden erkannt. Für die exakt darstellbaren Fixtures ersetzen Skalarrechnung, lokale Ablagen und CPU-Auswahl die WMMA-, Gruppen- und Sortieroperationen. Andere Gleitkommadaten, Wellenreihenfolgen und Speicherzugriffe auf dem Gerät bleiben offen.

Der [erste Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52134582611) erkannte den fehlenden FP16-Header im eigenständigen Test. Der [zweite Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52134932493) kompilierte und linkte mit TheRock 10.1 für gfx1151. Der separate Prüfprozess hängt von `amdhip64_7.dll` ab. Beim Auslesen der Test-EXE wurden ein Geräteobjekt und genau die folgenden vier Kernel gefunden. Die Zahlen stammen aus Compiler-Metadaten.

| Operator im Test | VGPR | SGPR | LDS in Byte |
|---|---:|---:|---:|
| IndexerScoreMmaSampleKernel | 128 | 58 | 33.792 |
| TopKThresholdKernel | 24 | 20 | 18.576 |
| IndexerScoreMmaFilterKernel | 236 | 37 | 34.176 |
| TopKCandKernel | 91 | 46 | 59.744 |

Alle vier mit Wave32 und ohne in der Metadatenzeile ausgewiesene Registerauslagerung. Der Operator ist kein Teil des normalen Pakets. Der Windows-Runner führte ihn nicht auf einer GPU aus. Der separate Aufruf `python3 -B lab81/prefill.py "$CLEAN" --hip` erfordert hipcc und gfx1151. Produktive Geräteobjekte lassen sich mit [check_images.py](check_images.py) getrennt vom Testprogramm prüfen.

## Flash Next ohne Modellstart

```bash
python3 -I -B lab81/flash_fixture.py | cmp - lab81/flash_fixture.csv
python3 -I -B lab81/flash_fixture.py "$FRESH/Adapter/runtime" | cmp - lab81/flash_fixture.csv
```

[CLI-Gegenprobe](flash_fixture.py) und [25 Zeilen](flash_fixture.csv) basieren auf künstlichen GGUF-Verzeichnissen mit simulierten Dateilängen. Keine Gewichte, kein Mapping des Nutzdatenbereichs und kein Gerät. Vier CLI-Aufrufe und fünf Kapazitäten je verfügbarer Kombination. Mit falscher PLE-Breite bleiben die Teilsummen unbekannt. Die kombinierte Probe bei 131.072 Plätzen liefert diese Teilwerte in Byte.

| Teilbelegung | DFlash2 | MTP |
|---|---:|---:|
| Geräte-Workspace | 1.463.471.104 | 1.376.441.344 |
| Prefill einschließlich Bildwachstum | 89.319.631.680 | 89.943.630.656 |
| Host bei PLE-Vergrößerung | 27.156.300.616 | 27.156.291.592 |
| Über 24 GiB Hostreferenz | 1.386.496.840 | 1.386.487.816 |

Bei 262.144 Plätzen mit fünf künstlich auf Q8 umgestellten Expertentripeln überschreitet erst das Bildszenario die Gerätereferenz um 1.606.869.824 Byte. Bei sechs Tripeln liegt der Wert schon vor Bildwachstum um 20.374.272 Byte darüber. Die Größen beschreiben Rechenfälle. Für die realen Dateien ist der Offline-Bericht separat auszuwerten.

Auch bei DFlash2 reserviert der [Executor](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L1955-L2065) spekulative KV-Ressourcen. Die [Ausführung](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/rocm/executor_passes.cpp#L1510-L1557) und die Wiederherstellung müssen mitgeprüft werden. Ein leeres MTP-Ende allein ist kein ausreichender Grund, diese Region freizugeben. Beim Freigeben eines Vektors mit leerer Zuweisung kann seine Kapazität erhalten bleiben. Das Host-Modell führt dafür eine eigene Alternative.

## Statischer Vergleich beider ausgelieferter Engines

Benötigt werden Python mit `msgpack` und `zstandard`, die beiden nativen GitHub-Archive und optional das separate [Operatorarchiv](https://github.com/Griggelor/OwnGufo/actions/runs/52134932493). Das folgende Beispiel erwartet ausdrücklich den Rückgabewert 1 für den festgestellten Unterschied und prüft das vollständige [Ergebnis](images.json). Eine Ausnahme oder eine neue Abweichung würde die zweite Prüfung nicht bestehen.

```bash
rc=0
python3 -I -B lab81/check_images.py engine80.zip engine81.zip --lab lab81.zip >vergleich.json || rc=$?
test "$rc" = 1 && cmp vergleich.json lab81/images.json
```

Die beiden `gufo.exe` enthalten jeweils 127 Geräteobjekte und 4.925 Kernel-Einträge für gfx1151. Alle 14 ELF-Objekte mit zusammen 320 durch `nemochonk` gekennzeichneten Einträgen sind bytegleich. Die sechs untersuchten Q8-Varianten für volle Kacheln stimmen in Code, Ressourcen und ABI überein. Die erfassten Ressourcenfelder aller Kernel und die produktive HIP-DLL stimmen ebenfalls überein.

**Zwei gemeinsame Geräteobjekte weichen ab.** Von 213 bzw. 97 Einträgen haben 22 bzw. 6 geänderte Codebereiche. Bei 20 davon ändern sich die abweichenden 32-Bit-Werte genau entgegengesetzt zur Verschiebung der Symboladresse. Das ist ein Befund zu Bytes, keine Interpretation der Befehle. Bei acht Spezialisierungen von `SmallBatchKQuantExactFp32GEMMKernel` ändert sich die Codelänge um −8 bis +56 Byte. Für diese Abweichungen sind weder Ursache noch Wirkung nachgewiesen. Die Zuordnung nach Namen erfasst nicht alle Routinen, die Nano aufrufen kann. Deshalb den Vergleich gegen G80R2 bei abweichenden Antworten aufbewahren. Innerhalb des G81-Hostvergleichs bleibt die gesamte Binärdatei gleich.

[Vergleichsprojekte und Auswahl der nächsten Versuche](upstream.md)
