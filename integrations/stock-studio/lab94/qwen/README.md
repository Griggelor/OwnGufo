# G85 · Qwen4 mit StrictVRAM

Für **Qwen4-35B-A3B mit DFlash2 und BF16-Bildprojektor** lässt der G85-Adapter mit der geprüften G85-Engine 8.192 bis 262.144 Positionen zu. Das gilt für UD-Q4_K_XL und UD-Q8_K_XL. Ein expliziter Wert wie 262.112 bleibt bis zum Startbefehl unverändert. Ohne Kontextangabe und bei `-c 0` setzt der Adapter wie bisher 262.144 an. Die Einstellung bezeichnet den gesamten Slot einschließlich Antwort, Vorlagen und Bildpositionen.

StrictVRAM in Studio explizit mit `--strict-vram` einschalten. Ein Slot, K und V auf Auto. Bei Q4 mit MTP bleibt die Obergrenze 131.072. Q8 erfordert DFlash2. Frühere Engines behalten ihre bisherigen Strict-Grenzen, maximal 131.072 für Q4 und 8.192 für Q8. Ohne StrictVRAM bleibt die bisherige Qwen-Automatik erhalten. Flash Next bleibt gesperrt.

## Modellauswahl

In Studio den ersten GGUF-Teil wählen. Für Q8 ist das `Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf`, für Q4 entsprechend `Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf`. Der zweite Split liegt daneben. Beide verwenden `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` (240.356.608 Byte) und `mmproj-BF16.gguf` (902.822.144 Byte). Ein Q4-Drafter ist beim Q8-Zielmodell vorgesehen.

| Profil | Teil 1 in Byte | Teil 2 in Byte | Frühprüfung für jeden GPU-Zähler in Byte |
|---|---:|---:|---:|
| Q4 bisher | 24.719.106.144 | 11.520.258.240 | 58.857.379.616 |
| Q4 Dynamic 3.5 | 25.096.552.544 | 11.520.258.240 | 59.234.826.016 |
| Q8 bisher | 40.530.169.952 | 21.760.487.616 | 84.908.672.800 |
| Q8 Dynamic 3.5 | 41.651.081.312 | 21.760.487.616 | 86.029.584.160 |

Die Größen stammen aus dem G84-Lock unter `src/models/qwen4_35b_a3b/models.lock.json` und [Gufo #2662](https://github.com/gufo-org/gufo/pull/2662). Gleiche Dateinamen und Längen beweisen keine inhaltliche Identität. Vor einem Vergleich die Gewichtsrevision über die Prüfsummen bestimmen.

## Was die Prüfungen abdecken

1. `--memory-plan --strict-vram` zeigt ein G85-Szenario ohne Geräteabfrage. `--memory-check` prüft zusätzlich Engine, HIP-Bindung und Windows-Zähler. Beide enden vor dem Modellstart.
2. Beim echten Start mit StrictVRAM müssen sowohl freier dedizierter Speicher als auch das freie DXGI-LOCAL-Budget die Dateisumme plus 16 GiB Arbeitsmarge und 4 GiB Reserve erreichen. Freies RAM und Commit müssen jeweils mindestens 10 GiB erreichen. Höhere explizite Reserven bleiben wirksam. Abweichende Komponentenlängen und unbekannte Zähler sperren den Start. RAM-Checkpoints bleiben aus.
3. Die Engine zählt vor dem Upload Gewichte, Puffer, Sitzungszustand, Wachstum, DFlash2, Vision, Hostbedarf und Fehlerreserve. Nur sie entscheidet auf Basis des konkreten Kontextes über den nativen Speicherbedarf. Im Protokoll auf `event=strict_vram phase=capacity_plan result=allow`, `event=capacity_plan profile=qwen result=allow`, erfolgreichen Ladeschluss und bestätigten Kontext achten. Die Frühprüfung reserviert keinen Speicher.
4. Die Planfelder `qwen_kv_pool_shape_bytes` und `qwen_vision_shape_bytes` beschreiben logische Teilgrößen. Für 262.112 Positionen ergeben sich 6.089.388.800 und 2.150.366.912 Byte. Die KV-Rechnung umfasst zehn Attention-Schichten und eine spekulative Region mit je zwei KV-Köpfen, 256 Werten je Kopf und komprimiertem Index. Vision umfasst 2.048 Float-Werte und drei 32-Bit-Zahlen pro Position plus 64 Byte. Diese Werte zeigen weder den Speicherhöchststand noch zusätzliche, separat zu addierende Reservierungen. Quellen sind `Executor::DeclareSessionState` und `Model::VisionStateBytes` im nativen Qwen-Pfad.

## BF16 im nativen Loader

G84 konnte einen separaten BF16-Ausgabekopf zwar laden, plante ihn aber als Q8_0. Beim Anhängen verlangte DFlash2 einen Q8_0- oder Q6_K-Kopf und brach ab. G85 behält für Qwen4 ohne MTP den separaten BF16-Kopf im Zielmodell. Der normale dichte Ausgabepfad liest diese Zeilen. Die planare Q8/Q6-Vorauswahl bleibt für diesen Kopf aus. Für den Entwurf legt der Loader zusätzlich eine Q8_0-Kopie an. Beide Gewichte zählen schon im Messdurchlauf. Die zusätzliche Kopie kostet bei 2.048 Spalten 2.176 Byte pro Vokabularzeile zuzüglich 4.096 Byte Rand und Allokatorrundung. Beim Upload benötigt der Konverter vorübergehend auch Platz im RAM. Die Modelleingabedateien bleiben unverändert.

Der Marker `event=qwen_head85 target=bf16 draft=q8_0` erscheint nach erfolgreichem Anhängen mit separatem BF16-Zielkopf. Er belegt die Bindung der beiden Formate. Erst Anfrage und Antwort belegen eine erfolgreiche Inferenz. Bei bisherigem Q8_0- bzw. Q6_K-Kopf ist dieser Marker nicht zu erwarten. G85 enthält weder die BF16-Vorauswahl aus [Gufo #2662](https://github.com/gufo-org/gufo/pull/2662) noch die dortigen Änderungen der Mixer.

Die Quantisierung bezeichnet das Zielmodell. Einzelne Tensoren können andere Formate haben. Der Loader in `qwen4exp_model/weights.cpp` akzeptiert BF16 für die Hyper-Connection-Mixer, auch für kombinierte Down-/Inject-Tensoren. In `qwen4exp_engine/rocm/device_model.cpp` kodiert `Mixer` BF16-Down- und Up-Projektionen intern neu als Q8_0. `CopyF32` erweitert den BF16-Inject-Anteil exakt auf F32. `HalfProjection` kann andere geeignete BF16-Projektionen nach F16 wandeln und zusätzlich eine komprimierte Dekodierkopie anlegen. `ProbeQwen4Gguf` prüft die gerouteten Experten im Hauptmodell separat und akzeptiert dort kein beliebiges BF16-Modell.

## Nachweis und nächster Gerätetest

`python -B lab94/qwen/run.py /pfad/zum/nativen/G84` benötigt Python und g++ mit C++20. Der Test kompiliert zuerst den G84-Pfad und reproduziert die Ablehnung im echten `Model::OpenDflash2`. Anschließend wendet er `native85/qwen.py` in einem temporären Verzeichnis an. Dieselbe Eingabe mit zwei synthetischen BF16-Zeilen prüft die Trennung von Ziel und Entwurf, die gezählte zusätzliche Allokation, Q8-Codes beider Vorzeichen sowie die Ablehnung einer fehlenden oder falsch dimensionierten Kopie. Bestehende Q6_K- und Q8_0-Köpfe bleiben direkt gebunden. Der Test extrahiert die relevanten C++-Abschnitte einschließlich der echten BF16-zu-Q8_0-Konvertierung. Hostspeicher, synthetische Metadaten und ein Ersatz für `Dflash2::Open` ersetzen HIP, Gewichtsdateien und Drafter-Ausführung. GPU-Logits, Durchsatz und Stabilität bleiben offen.

`python -B -m unittest test_qwen85 test_qwen84.Studio test_g69 test_g71 test_qwen82r1.Launch test_generation83.QwenLaunch83 test_budget67` prüft den Adapter. Der G85-Test verwendet den echten Studio-Einstieg mit synthetischen GGUF-Dateien und ersetzt Dateilängen, Engine-Identität, Windows-Zähler und Prozessstart. Er prüft die Argumente an der Prozessgrenze, einschließlich der Größe 262.112, der oberen und unteren Grenzen, geänderter Splits und knapper Speicherwerte.

Auf der Radeon zuerst alle Modelle entladen. Q4 bei 262.112 und Q8 zunächst mit kleinerem explizitem Kontext getrennt testen. Jeweils kurze Textfrage, Bildauftrag, Folgefrage und Neuladen prüfen. Bei unauffälligem Q8-Lauf den gewünschten größeren Kontext separat prüfen. Bei Ablehnung, auffälligem Speicheranstieg oder Exit 82 stoppen. Der Windows-Wächter behält die Grenzen von 8.192 MiB für RAM und Commit sowie 4.096 MiB Shared. Ein erfolgreicher kurzer Chat belegt noch keine volle Kontextbelegung.
