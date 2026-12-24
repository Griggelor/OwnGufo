# G65 · Nano auf der Radeon 8060S am 24.12.2026

[Roadmap](ROADMAP.md) · [Paket und Rückweg](PORTABLE.md) · [Bisherige Messungen](FIELD64.md) · [Adapter und Engine](G65.md)

**Entscheidung für diesen Rechner.** G65 als Adapter behalten, Nano vorerst mit dem vollständigen Windows-Ordner von Gufo 0.44.0 betreiben. 0.45.0 als Vergleich aufheben. Das ausgelieferte Paket bleibt unverändert. Flash Next bleibt nach dem [Systemstillstand](FIELD64.md#7-flash-next-systemstillstand) gesperrt. Die folgenden Daten sind technische Aggregate aus fünf privaten Studio-Protokollen. Die zusätzliche Nutzerbeobachtung von höchstens 20 Tokens/s mit 0.45 über Lemonade stützt die Versionshypothese. Ein eigener Lemonade-Lauf ist in diesen fünf Protokollen nicht enthalten.

## Zwei abgeschlossene Antworten

G65 meldet zuerst 0.45.0, nach dem Wechsel 0.44.0. Der SHA-256-Anfang der gestarteten EXE stimmt jeweils mit dem offiziellen Windows-Archiv überein. Für 0.44 lautete die erste lokale Kennung `external`, die spätere Versionsabfrage ergab `0.44.0`. Beide Anfragen endeten mit HTTP 200 und `finish=stop`. Das spätere Beenden der Prozesse durch Studio lag nach dem Ende der Inferenz.

| Messgröße | 0.44.0 nach Rückwechsel | 0.45.0 |
| --- | ---: | ---: |
| Laden laut Engine | 19,846 s | 13,614 s |
| HIP belegt nach Laden | 77.746 MiB | 66.328 MiB |
| WDDM-Prozessmessung im Chat, maximal dediziert / geteilt | 73.300 / 2.513 MiB | 64.073 / 1.452 MiB |
| Niedrigster freier Host-RAM in den Chat-Stichproben | 11.485 MiB | 15.741 MiB |
| Frische Positionen / übernommene Positionen | 6.001 / 0 | 6.001 / 0 |
| Prefill in Tokens/s | 2.331,6 | 2.220,0 |
| Zeit zum ersten Token laut Engine | 2.610,9 ms | 2.733,0 ms |
| Ausgabetokens / Decode in Tokens/s | 2.071 / **49,1** | 318 / **10,5** |
| Übernommene Vorschläge | 896 von 2.099 (42,7 %) | 90 von 323 (27,9 %) |
| Gemeldete Draft-Runden | 1.175 | 211 |
| HTTP-Dauer | 44,768 s | 32,958 s |
| Zeit nach erstem Token geteilt durch Draft-Runden | 35,88 ms | 143,25 ms |
| Mittlere logische Kerne im Chat, Engine / Adapter | 1,092 / 0,007 | 2,980 / 0,003 |

Gleich waren gfx1151, Nano UD-Q4_K_XL in zwei Teilen, ein Slot, 262.000 Kontextplätze, MTP mit Limit 7 und die automatische Korrektur des F16-Projektors auf BF16. Beide Chat-Anfragen hatten 27.201 Bytes. Das Protokoll des Adapters meldet in beiden Fällen Temperatur 1, top_k 0, top_p 1, min_p 0,01, repeat_penalty 1, presence und frequency 0, Reasoning high und Budget 192.000. Das angeforderte min_p weicht vom Engine-Standard 0,005 ab. Der Inhalt, identische Zufallsfolgen und die Qualität sind nicht durch diese Metadaten gesichert. Je ein Lauf, verschiedene Ausgabelängen, kein kontrollierter Benchmark. Speicherstichproben können kurze Spitzen übersehen. HIP-Gerätesicht und WDDM-Prozesswerte haben verschiedene Bezugsgrößen.

Der Decode fiel um 78,6 %, der Prefill um 4,8 %. Der Quotient aus HTTP-Dauer abzüglich TTFT und gezählten Draft-Runden stieg auf das Vierfache. Er enthält alle Arbeiten im Zeitfenster und ist keine Kernelmessung. Die niedrigere Vorschlagsakzeptanz allein erklärt diesen Befund nicht. Die 211 Runden und 90 angenommenen Tokens decken bei Annahme eines weiteren Tokens je Runde nur 301 der 318 Ausgabetokens ab. Vor einer exakten Zerlegung auch Schritte ohne Vorschlag und Zählgrenzen klären.

## Entscheidender Unterschied im Loader

1. Im [Nano-Loader von 0.45](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/nemochonk_nano/nemochonk_engine.cpp#L887-L905) entscheidet nach [#2267](https://github.com/gufo-org/gufo/pull/2267) bei automatischer Auswahl `available != 0 && needed > available`. Die Auskunft stammt aus `HostAvailableBytes()`. Der Lauf meldet 61.954 MiB Bedarf gegen 17.572 MiB freien Host-RAM. Selbst vollständig freie 32 GiB auf der Windows-Seite lägen unter diesem Bedarf. Diese erste Entscheidung berücksichtigt den als dediziert ausgewiesenen Anteil des gemeinsamen Speichers nicht. Der [eigene G64-Eingriff](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_engine.cpp#L864-L902) gehört nicht zur Original-Engine.
2. Erst der [Experten-Cache](https://github.com/gufo-org/gufo/blob/v0.45.0/src/runtime/hip/expert_stream/store.cpp#L1248-L1260) meldet 89,52 von 95,83 GiB dediziert frei. Die Auskünfte stammen aus verschiedenen Ladephasen. 6.267 MiB feste Gewichte, alle 14.336 Experten aus 44,62 GiB vorgeladen, 44,70 GiB Cache belegt. Alle elf Intervalle zeigen 100,0 % Treffer und 0,00 MiB gelesene Daten je Position. Laufendes Nachladen von der SSD ist damit als Hauptursache wenig plausibel. Das HTTP-Feld `resident_at_admission=1` belegt keine direkte Platzierung der Experten.
3. Der [parallele Expertenpfad](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/nemochonk_nano/nemochonk_engine.cpp#L1721-L1726) scheidet für gestreamte Schichten aus. [PrepareExperts](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/nemochonk_nano/nemochonk_engine.cpp#L1782-L1800) übergibt den Routenmarker. Der [Store](https://github.com/gufo-org/gufo/blob/v0.45.0/src/runtime/hip/expert_stream/store.cpp#L1966-L1988) wartet darauf, liest die Routen von der GPU zurück und synchronisiert den Kopierstream. Auch ein vollständiger Treffer kann diese Kosten enthalten. 0.44 hat diesen neuen Nano-Streamingpfad nicht. Eine entsprechende Wartezeit ist dort nicht ausgewiesen.
4. Die [Optionen von 0.45](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/nemochonk_nano/nemochonk_runner.cpp#L1515-L1555) können Streaming einschalten. Eine positive Cachegröße erzwingt es ebenfalls. Es gibt keinen umgekehrten Schalter, der die Automatik für diesen Fall sicher deaktiviert. Ein größerer Prompt-Cache oder eine andere Studio-Offload-Zahl ersetzt diese Entscheidung nicht.

## Wartezeit und Gegenprobe

Die ausgewiesenen Intervallmittel jeweils mit der Zahl interner Positionen gewichten. In den zwei großen Intervallen (4.096 + 1.905) ergeben sich 0,276 ms Host-Wartezeit je Position. In den neun kleinen Intervallen mit zusammen 583 Positionen sind es 48,839 ms, davon 48,616 ms für Routen. Das sind interne Zeilen einschließlich Verifikation. Die 318 ausgegebenen Tokens sind kein geeigneter Nenner. Im Timer liegt auch die vor dem Marker eingereihte GPU-Arbeit. Eine direkte Aussage über GPU-Leerlauf oder sicher einzusparende Millisekunden ist nicht möglich.

[G63d](G64.md) erreichte bereits mit vollständig vorgeladenem Cache und Streaming 43,3 Tokens/s bei 9,910 ms Routenwartezeit je interner Position in kleinen Intervallen. Der ältere Lauf hatte andere Eingaben, einen anderen Build und andere Einstellungen. Die reine Wahl des Streamingpfads erklärt die Höhe des Einbruchs noch nicht. Die Abfolge aus Ereignis, Kopie und Synchronisation im Store findet sich bereits im älteren Stand. Vor dem Überspringen einer Synchronisation die tatsächliche Abhängigkeit und die davor gestartete GPU-Arbeit messen. [G64](FIELD64.md) erreichte im ersten kurzen residenten Lauf 45,5 Tokens/s.

**Lokal geprüft.** Den [G64-Kapazitätstest](checks/placement64.cpp) mit dem ursprünglichen Planer und den zugehörigen Schnittstellen aus 0.45 kompiliert. 132.651 Kombinationen und Grenzfälle bestanden. Das isoliert nachgebildete 0.45-Kriterium löst bei den protokollierten Werten aus. Mit beispielhaft 2.911 MiB Sitzung und 957 MiB zusätzlicher Vision-Reserve ergibt sich im G64-Planer eine simulierte Grenze von 65.822 MiB. Bei ausreichender dedizierter Kapazität geprüft mit 65.821, 65.822, 65.823 und 90.000 MiB DXGI-Rest sowie fehlender Auskunft. Der reale DXGI-Rest beim Start ist unbekannt. Kein angepasster 0.45-Build auf der 8060S getestet.

## Startabbrüche in G65

| Reihenfolge | Feldbeleg vor dem Laden, jeweils Exit 2 | Prüfung des ausgelieferten [Parsers](bridge.py) |
| --- | --- | --- |
| 1 | Allgemeiner Argumentfehler | Ungültige Werte für `--reasoning`, `--ctx-size` und `--load-mode` ergeben dieselbe Meldung. Verursachende Option im Feld unbekannt. |
| 2 | `--no-mmap` nicht unterstützt | Auch mit `--gufo-native-loading` abgewiesen. Dieser Modus behandelt bisher nur die Lade- und Lazy-Optionen. |
| 3 | Vollständiger GPU-Offload verlangt | Ein synthetischer Teilwert 42 reproduziert die Ablehnung. Der konkrete Feldwert fehlt. `-1`, `auto`, `all` und `999` wurden im Parser akzeptiert. |

**Bis zum Adapterupdate** in Studio für Nano GPU-Layer auf Auto oder `-1` und `--no-mmap` aus den zusätzlichen Startparametern entfernen. Keine beliebigen Parameter automatisch verwerfen. Die Korrektur des Projektors funktionierte in beiden erfolgreichen Läufen.

## Warum der Download kleiner ist

| Originalarchiv für Windows x64 | ZIP in Bytes | Dateien | `gufo.exe` entpackt in Bytes | SHA-256 der EXE, Anfang |
| --- | ---: | ---: | ---: | --- |
| [0.44.0](https://github.com/gufo-org/gufo/releases/tag/v0.44.0) | 372.295.370 | 395 | 227.736.064 | `cd66ac8f4bc83663` |
| [0.45.0](https://github.com/gufo-org/gufo/releases/tag/v0.45.0) | 131.014.309 | 368 | 42.929.152 | `d864fc35efa263c2` |

SHA-256 und ZIP-Einträge beider Windows-Releases verglichen. 31 entfernte DLLs erklären 209.549.562 der 241.281.061 eingesparten Bytes (86,85 %), insbesondere die beiden MIOpen-Dateien. Die EXE allein spart im Archiv 31.299.154 Bytes. [SDK-Auswahl](https://github.com/gufo-org/gufo/pull/2283), [GPU-Kompression und Debug-Informationen](https://github.com/gufo-org/gufo/pull/2284), [Windows-Korrektur](https://github.com/gufo-org/gufo/pull/2329). Die mitgelieferten `amdhip64_7.dll`, `amd_comgr.dll`, `hipblas.dll`, `libhipblaslt.dll`, `rocblas.dll` und alle 250 verglichenen rocBLAS- und hipBLASLt-Bibliotheksdateien sind bytegleich. Die EXE unterscheidet sich. Welche DLLs Windows wirklich geladen hat, ist nicht protokolliert. Keine gemischten Installationen herstellen.

[Prüfreihenfolge und Abnahme für G66](ROADMAP.md)
