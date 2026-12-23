# G64 · Feldtest vom 23.12.2026

[Status](STATUS.md) · [Roadmap](ROADMAP.md) · [G63d und Änderungen in G64](G64.md) · [Paket](PORTABLE.md)

Der erste Feldtest umfasste drei Startversuche unter Windows. Ein Nano-Prozess hat zwei Anfragen abgeschlossen. Die beiden anderen Prozesse endeten mit Code 2 im Studio-Adapter. Ihre Kurzprotokolle nennen weder das Modell noch die Werte der Optionen. Im Test waren laut Nutzer auch DeepSeek und Qwen4 dabei. Eine feste Zuordnung der Fehler zu den beiden Modellen ist anhand der Logs nicht möglich. Der [zweite Nano-Lauf](#5-zweiter-nano-lauf) brachte vier weitere Antworten. Private Pfade, Anfragen und Rohprotokolle bleiben außerhalb des Repos.

## 1. Nano hat den residenten Pfad genommen

G64 meldet Revision `9886d5d175e4`, gfx1151, BF16-Projektor, eine Sitzung, 262.144 Kontextplätze und MTP mit Limit 7. Der Ladevorgang dauerte 18,384 s. In Zeile 7 stehen `source=dedicated_vram mode=resident` und `allocation_fallback=0`. Keine Experten-Cache-Intervalle in diesem Lauf. Das bestätigt die Auswahl für die Hauptgewichte. Die Behauptung, damit sei jede einzelne GPU-Allokation physisch im dedizierten Bereich, wäre zu weitgehend.

| Messpunkt | Wert | Bedeutung |
| --- | ---: | --- |
| Freier dedizierter Speicher | 97.959 MiB | Freier HIP-Wert nach Abzug des geteilten Anteils |
| Verbleibendes DXGI-Budget | 113.465 MiB | Obergrenze des Prozesses, zählt nicht zusätzlich zum HIP-Betrag |
| Geplanter Bedarf | 65.822 MiB | Einschließlich 2.911 MiB Sitzungszustand und 957 MiB zusätzlicher Vision-Reserve |
| Freier Host-RAM bei der Entscheidung | 20.443 MiB | Hätte nach der alten Regel Streaming ausgelöst |
| Abstand zur Planungsgrenze | 32.137 MiB | Vor dem Laden. Keine garantierte freie Kapazität nach dem Start |
| Hauptgewichte im Log | 52.225 MiB | Separat von MTP und Vision erfasst |
| HIP-Nutzung bei Ladeabschluss | 67.888 von 110.505 MiB | Laufzeitmessung über den HIP-Pool. Kein Einzelbeleg für die Platzierung des MTP-Kopfes |
| RAM für Prompt-Checkpoints | 9,54 GiB freigegeben, 2,11 GiB anfänglich hinterlegt | Das ist ein Host-Cache für die Wiederaufnahme. Der letzte ausgewiesene Ledger-Wert beträgt rund 2,25 GiB |

Die [Speicherentscheidung](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_residency.hpp) nimmt den kleineren der beiden freien GPU-Werte. Die aus dem Log gerundeten Größen wurden gegen die C++-Funktion geprüft. Mit den GPU-Werten ergibt sich resident, mit dem Host-Wert allein Streaming. `ram_admission` gehört zur zweiten Entscheidung über Checkpoints. Bei G63d war das automatische Budget im Streaming-Betrieb auf 1 GiB begrenzt. [Ressourcen des Runners](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_runner.cpp#L429-L457).

**Weiterhin mögliche Abweichung in Studio.** Die Geräteauskunft des [Adapters](win_guard.py#L164-L202) reicht für `--list-devices` die rohen HIP-Werte weiter. Die native Nano-Prüfung behandelt den geteilten Anteil gesondert. Wenn die Studio-Schätzung abweicht, beide Anzeigen mit gleichem Zeitpunkt und derselben GPU vergleichen. Im Feldprotokoll fehlt der von Studio angezeigte Wert.

## 2. Leistung und CPU

| Messung | G63d, erster Chat | G64, erster Chat | G64, Folgechat |
| --- | ---: | ---: | ---: |
| Frisch / übernommen | 7.535 / 0 | 7.535 / 0 | 5 / 8.200 |
| Prefill in Tokens/s | 2.005,5 | 1.963,0 | 82,8 |
| TTFT in ms | 3.788,6 | 3.859,5 | 66,4 |
| Ausgabetokens | 1.751 | 665 | 115 |
| Decode in Tokens/s | 43,3 | 45,5 | 37,5 |
| Angenommen / vorgeschlagen | 901 / 1.976 | 358 / 771 | 48 / 149 |
| Runden | 850 | 307 | 67 |
| Ausgabetokens je Runde | 2,060 | 2,166 | 1,716 |
| Geschätzte ms je Runde | 47,58 | 47,61 | 45,77 |
| Mittlere logische Kerne des Gufo-Prozesses | unbekannt | 2,181 | 2,498 |
| Mittlere logische Kerne des Adapters | unbekannt | 0,005 | 0,000 gerundet |

Die geschätzte Rundendauer ist `1000 × Ausgabetokens / Decode-Rate / Runden`. Das ist eine Normierung der gesamten Decode-Zeit einschließlich weiterer Arbeit. Bei 7.535 frischen Positionen liegt die Rate um 5,1 % höher und der Prefill um 2,1 % niedriger. Die mittlere Rundendauer blieb praktisch gleich. Die höhere Ausgabe pro Runde erklärt rechnerisch die höhere Rate. Die Messungen haben unterschiedliche Antwortlängen und sind kein kontrollierter Nachweis eines Geschwindigkeitsgewinns. Beim Folgechat kosten fünf neue Positionen rund 60 ms. Die kleine Rate erlaubt keine Aussage zum 130k-Prefill.

Die gemeldeten 15–25 % bei der Generierung ernst nehmen. G64 erfasst Prozesszeit vom Beginn der Chat-Weiterleitung bis zu deren Ende einschließlich Prefill. In 18,518 s Wandzeit meldet die Engine 40,391 CPU-Sekunden. Die Werte einzelner Windows-Messfenster, Gesamtlast aller Prozesse und reine Decode-Zeit sind damit nicht direkt vergleichbar. Die Messung belegt relevante CPU-Arbeit in Gufo. Sie schließt Adapter-Weiterleitung als wesentlichen CPU-Verbraucher im gemessenen Intervall aus. Vorverarbeitung in Studio und GPU-Treiberarbeit außerhalb des Prozesses bleiben separat zu prüfen.

## 3. Liegt der Drafter im VRAM?

Der MTP-Kopf wird separat [geladen](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_engine.cpp#L940-L969). Die im Manifest genannte Datei ist rund 3,29 GiB groß. Für die Zuteilung zählt das intern geplante `M.total()`. Der [Gewichtsallocator](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/managed_alloc.hpp#L66-L103) verwendet den freien HIP-Pool einschließlich Berücksichtigung zugesagter Sitzungsseiten und eine [Reserve von 4 GiB](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/heap_placement.hpp). Die bevorzugte Wahl ist `hipMalloc`. Eine fehlende Messung, unzureichende Reserve oder ein Speichermangel bei diesem Versuch kann zur Nutzung von `hipMallocManaged` führen. Der freie Platz im Log spricht für die erste Wahl. Ein Beleg des tatsächlichen Rückgabepfads fehlt. Auch eine verwaltete Zuteilung wäre kein Beweis für CPU-Inferenz.

- [MTP-Berechnung](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_engine.cpp#L2927-L2975) verwendet HIP-Kernel. Für Kandidaten und Entscheidungen gibt es Synchronisation und Datenaustausch mit dem Host. [Kontexttreffer](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_speculative.cpp#L607-L640) können den Aufruf des MTP-Kopfes in einer Runde ersetzen. `draft_accepted` ist kein reiner MTP-Zähler.
- [Gekoppeltes Sampling](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_runner.cpp#L139-L190) ist bei Top-k ungleich 0, Top-p unter 1 oder aktiven Strafen gesperrt. Die frühere Studio-Kombination aus Top-k 20, Top-p 0,95 und Presence Penalty 1,5 würde den schnellen Pfad ausschließen. `event=defaults` meldet nur Standardwerte. Ob diese oder Request-Overrides wirksam waren, ist offen.
- Beim [Auswahlpfad auf dem Host](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_runner.cpp#L1182-L1238) und bei [Verifikation mit angeforderten Logits](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_speculative.cpp#L248-L288) können ganze Ergebniszeilen zur CPU gehen. Eine Zeile mit 262.144 float-Werten umfasst 1 MiB. Diese Übertragung betrifft die Tokenbewertung. Sie sagt nichts darüber aus, ob Gewichte ausgelagert sind. Noch fehlen Zähler für Anzahl, Volumen und Dauer.
- Beide Anfragen endeten mit HTTP 200 und regulärem Stopp. Kein HTTP 400. `source=prepared count=3068` bezieht sich auf einen kleineren Render-Aufruf. Die vollständige erste Anfrage stimmt mit 7.535 Positionen überein. Bei der Folgeanfrage stehen 8.203 in der Vorzählung und 8.205 in der Ausführung. Ein möglicher Grund ist die [Ausrichtung am bisherigen Tokenverlauf](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_generation_scheduler.cpp#L1126-L1141) beim Wiederverwenden der gesampelten Antwort. Die konkreten zwei Positionen lassen sich ohne Vorher/Nachher-Zähler nicht zuordnen. Das abschließende `killed` folgt beiden Antworten und einem erfolgreichen Tokenizer-Aufruf.

## 4. Zwei Abbrüche vor der Inferenz

| Protokollende | Nachgestellte Ursache | Konsequenz |
| --- | --- | --- |
| `Select the first supported Nano, Flash-Next or Qwen4 GGUF split` | [Profilauswahl](gufo_model.py#L25-L36) prüft den vollständigen Namen des ersten Teils. Ein DeepSeek-V4.1-Flash-1214-Startteil und ein abweichender Qwen4-Name erzeugten beide denselben Fehler. | DeepSeek hat in G64 kein Adapterprofil. Qwen4 muss dem benannten Zweiteiler entsprechen. Bloßes Umbenennen sichert keine Kompatibilität. |
| `Unsupported Studio arguments: --lazy-mode, --load-mode` | Der [Argumentparser](bridge.py#L63-L99) stoppt vor der Modellerkennung. Der Fehler ließ sich mit mehreren Profilnamen identisch reproduzieren. | [Studio kann diese Optionen selbst setzen](https://github.com/unslothai/unsloth/blob/28affbc99932c51de59b0bb4809c0f0a12edd060/studio/backend/core/inference/llama_cpp.py#L51610-L51630). Werte und Herkunft wurden im Log nicht erfasst. Kein Nachweis einer manuellen Einstellung. |

Für [Qwen4](../../docs/models/qwen4-35b-a3b.md) unterstützt G64 die zweiteiligen 35B-A3B-Varianten UD-Q4_K_XL und UD-Q8_K_XL mit eigenem BF16-Projektor. Q4 kann DFlash2 oder MTP verwenden, Q8 benötigt im Adapter DFlash2. Der Direktstarter umgeht die von Studio erzeugten Argumente, behält aber die Profilprüfung. [DeepSeek V4.1 Flash](../../docs/models/deepseek-v4.1-flash.md) benötigt bei den dokumentierten 128-GiB-Profilen einen eigenen SSD-Streaming-Pfad. Keine ungeprüfte Übernahme der Nano-Speicherlogik.

**Nachtrag zum [Systemstillstand](#7-flash-next-systemstillstand).** Die folgende Liste dient nur der Identifikation. Flash Next auf dem betroffenen System vorerst nicht starten.

Zum [Flash-Next-Profil](../../docs/models/qwen3.8-flash-next.md) gehören alle vier Teile von `Qwen3.8-Flash-Next-UD-Q4_K_XL`, der dazugehörige `mmproj-BF16.gguf` und standardmäßig `Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf`. Alternativ unterstützt G64 `mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf`. Kein vollständiger Umstieg vor erfolgreichen Modell-, Langkontext-, Bild- und Werkzeugtests.

## 5. Zweiter Nano-Lauf

Nach der Anpassung der Samplingwerte in Studio lief dieselbe G64-Engine mit MTP. Der Start dauerte 18,533 s. Wieder meldet Nano `source=dedicated_vram mode=resident` und `allocation_fallback=0`. Bei 65.822 MiB Bedarf standen 97.959 MiB dediziert und 22.456 MiB auf dem Host zur Verfügung. Beim Ladeabschluss waren laut HIP 67.880 MiB belegt, 8 MiB weniger als zuvor. Die vier Chats endeten jeweils mit HTTP 200 und regulärem Stopp. Die vollständige Vorzählung stimmte viermal mit der Promptlänge überein.

| Antwort | Frisch / übernommen | Ausgabe | TTFT in ms | Decode in Tokens/s | Draft angenommen | Ausgabe je Draft-Runde | Gufo in logischen Kernen | Gufo-CPU-ms je Ausgabetoken |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 5.763 / 0 | 472 | 2.998,5 | 44,8 | 198/484 (40,9 %) | 1,80 | 2,343 | 67,23 |
| 2 | 9 / 6.235 | 457 | 62,8 | 76,8 | 303/423 (71,6 %) | 3,07 | 2,730 | 36,11 |
| 3 | 9 / 6.701 | 407 | 61,6 | 122,1 | 330/378 (87,3 %) | 5,36 | 2,675 | 22,42 |
| 4 | 317 / 7.117 | 336 | 277,9 | 136,0 | 280/297 (94,3 %) | 6,11 | 2,442 | 20,23 |

**Durchsatz.** Der erste Prefill erreichte 1.945,6 Tokens/s. Die erste Antwort blieb mit 44,8 Tokens/s nahe den 45,5 des ersten Feldtests. Über alle vier Antworten ergeben sich rund 75,0 Tokens/s im Decode, über die drei Folgeantworten mit Live-Präfix rund 102,1. Dafür die 1.672 bzw. 1.200 Ausgabetokens durch die Summe der jeweiligen Decode-Zeiten teilen. Die Zeit je Antwort ergibt sich näherungsweise aus Ausgabelänge geteilt durch die gerundete Rate. Einschließlich Prefill ergeben sich über die vier HTTP-Laufzeiten rund 65,0 Ausgabetokens/s.

**CPU.** Gufo verbrauchte 64,156 CPU-Sekunden in 25,786 s gemessener Chatzeit, entsprechend 2,49 logischen Kernen oder rechnerisch 7,8 % bei 32 logischen Prozessoren. Auf den Adapter entfielen 0,109 CPU-Sekunden. Alle CPU-Werte umfassen die gesamte Weiterleitung samt Prefill. Sie erlauben keine Aussage zur Lastspitze im Decode. Bei den Antworten 2 und 3 mit je neun frischen Positionen blieb die mittlere Last fast gleich. Die CPU-Zeit je ausgegebenem Token fiel von 36,11 auf 22,42 ms.

**Einordnung.** Die 262, 149, 76 und 55 gezählten Draft-Runden entsprechen rechnerisch 40,21 / 39,94 / 43,86 / 44,92 ms pro Runde. Der [Runner](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/nemochonk_nano/nemochonk_runner.cpp#L1050-L1061) zählt nur Schritte mit Vorschlägen. Die gesamte Decode-Zeit je gezählter Runde enthält also auch andere Arbeit. Der hohe Durchsatz geht hier mit mehr Ausgabe pro Runde einher. Der Anteil von MTP und Kontexttreffern, die Platzierung des MTP-Kopfes sowie die CPU-Anteile von Planung, Sampling und HIP-Synchronisation bleiben offen. Die Daten liefern keinen Hinweis auf erneutes Experten-Streaming.

`event=defaults` zeigt in beiden Läufen dieselben Startwerte, darunter Min-p 0,005. Damit lässt sich weder der aus Studio übermittelte Min-p-Wert noch der tatsächlich gewählte Samplingpfad belegen. Die Aufgaben und Antwortlängen unterscheiden sich. Der Spitzenwert von 136,0 bei 7.434 Promptpositionen ist kein belastbarer Wert für den 130k-Bildchat. Korrektheit und Wiederholungen lassen sich aus den Laufzeiten allein nicht beurteilen.

## 6. Nächste Messung

Den zurückgespulten Bildchat mit unveränderter Medienfolge zuerst kalt und dann mit wiederverwendetem Präfix messen. Vollständigkeit des Kontexts und der Antwort, Wiederholungen und Werkzeugwirkung prüfen. Für den Sampler-Vergleich dieselbe Aufgabe mit identischem Modell, Kontext, Bildern und MTP verwenden. Temperatur 1, Top-k 0, Top-p 1, Min-p 0,005 (bei Hundertstelschritten 0,01 gesondert kennzeichnen), Wiederholungsfaktor 1 sowie Presence und Frequency jeweils 0 gegen das frühere Profil testen. Mindestens drei wechselnde Paare anstreben.

Unter [G65](ROADMAP.md) die effektiven Parameter je Anfrage, Auswahlpfad, Quelle der Vorschläge, CPU-Zeit je Phase und MTP-Zuteilung erfassen. Danach dieselbe Engine mit und ohne MTP bei gleichem Sampler vergleichen. Das Entfernen des Studio-Auto-Schalters schaltet MTP in G64 nicht zuverlässig ab. Ladeparameter und Nutzerinhalte nicht ungefiltert protokollieren.

## 7. Flash Next Systemstillstand

Am 23.12.2026 fror Windows beim Betrieb von Flash Next mit OwnGufo G64 direkt in Unsloth Studio ein. Die Maus reagierte nicht mehr, der Bildschirm wurde schwarz. Der Nutzer musste den Rechner hart neu starten. Er ordnete den Hänger dem Prefill zu. **Korrektur nach Eingang des Serverlogs:** Die letzten Warnungen stammen aus dem Leerlauf des Gufo-Text-Schedulers. Im vorliegenden Log beginnt nach vier abgeschlossenen Antworten kein weiterer Modell-Prefill. Eine Vorbereitung in Studio, weitere Prozesse und ein verlorenes Logende beim Neustart bleiben möglich.

### Task-Manager unmittelbar vor dem schwarzen Bildschirm

Das Foto zeigt die systemweite Leistungsansicht. Die Werte sind wie angezeigt gerundet. Das Foto selbst bleibt privat.

| Messgröße | Beobachtung |
| --- | --- |
| Dedizierter GPU-Speicher | 95,2 von 95,8 GB |
| Gemeinsamer GPU-Speicher | 15,7 von 15,9 GB, steiler Anstieg während der Aufzeichnung |
| GPU-Speicher insgesamt | 111 von 112 GB |
| Arbeitsspeicher | 31,2 GB belegt, nahe am Anschlag. Exakter Nenner im Foto abgeschnitten |
| SSD | 100 % aktive Zeit |
| CPU / GPU | 25 % / 6 % zum Zeitpunkt der Aufnahme |
| GPU-Temperatur | 38 °C |

Beide GPU-Speicherbereiche und der Windows-Arbeitsspeicher waren gleichzeitig nahezu ausgeschöpft. Der [gemeinsame GPU-Speicher stammt aus dem System-RAM](https://devblogs.microsoft.com/directx/gpus-in-the-task-manager/). Die 15,7 GB dürfen deshalb nicht nochmals zu den 31,2 GB addiert werden. Die globale Ansicht erlaubt keine Zuordnung aller Belegungen zum Gufo-Prozess.

Das Foto belegt starken systemweiten Speicherdruck. Es enthält keine sekundengenaue Zuordnung zu den Serverereignissen. Es unterscheidet weder Seitenwechsel und Modellzugriffe auf der SSD noch die einzelnen Verursacher des Speicheranstiegs. Ein bestimmter Treiberfehler oder eine fehlgeschlagene Zuteilung sind bislang nicht nachgewiesen.

**Bis zur Klärung auf dem betroffenen Windows-Rechner keine erneute Flash-Ausführung.** Auch ein kleinerer Kontext oder ein anderer Drafter ist allein kein geprüfter Schutz. Kein Versuch, den Hänger zum Sammeln von Diagnosedaten zu wiederholen.

### Abgleich mit dem Flash-Serverlog

169 Zeilen, G64 mit Engine `9886d5d175e4`, Flash Next UD-Q4_K_XL, DFlash2 mit Limit 7, BF16-Projektor, eine Sitzung, 262.000 konfigurierte Kontextplätze. Alle 34 protokollierten HTTP-Anfragen haben einen zugehörigen Abschluss mit Status 200. Die folgenden Zeiten sind die Zeitangaben des Servers.

| Zeitpunkt | Vorgang | Ergebnis |
| --- | --- | --- |
| 00:57:45 bis 00:58:11 | Laden | 25,946 s, HIP belegt 94.581 von 110.505 MiB (92,36 von 107,92 GiB) |
| 00:58:44 bis 00:59:05 | 6.992 frische Positionen | 1.590,3 Prefill-Tokens/s, 637 Ausgabetokens bei 37,3 Tokens/s |
| 00:59:06 bis 00:59:13 | 7.629 übernommen, 19 frisch | 528 Ausgabetokens bei 73,3 Tokens/s |
| 00:59:13 bis 00:59:18 | 8.176 übernommen, 19 frisch | 387 Ausgabetokens bei 82,0 Tokens/s |
| 00:59:28 bis 00:59:36 | 8.582 übernommen, 18 frisch | 275 Ausgabetokens bei 38,1 Tokens/s |
| 00:59:36 bis 00:59:50 | Tokenisierung und zwei Aufrufe von `/apply-template` | 8.598 und 6.992 vorbereitete Positionen. Keine weitere Chat-Anfrage im Log |
| 01:00:19 | Erste Warnung `host_pressure_release` | 3,995 GiB verfügbar bei der Stichprobe, 13 Checkpoints entfernt, 2,113 GiB freigegeben in 456 ms |
| 01:00:22 | Zweite Warnung und letzte Zeile | 3,422 GiB verfügbar bei der Stichprobe, drei Checkpoints entfernt, 0,746 GiB von angestrebten 2,578 GiB freigegeben in 1.677 ms |

**Zeitliche Einordnung.** Die erste Warnung folgt 43 Sekunden nach dem Abschluss der letzten Generierung und 29 Sekunden nach dem letzten Template-Aufruf. Alle vier Antworten enden mit `finish=stop`. Es gibt keinen protokollierten 130k-Lauf, keinen gemeldeten GPU-Verlust, keine explizite OOM-Meldung und keinen regulären Prozessabschluss. Das harte Ausschalten kann die letzten Protokollzeilen gekostet haben.

**Warum die Warnungen aussagekräftig sind.** [Der Adapter](https://github.com/Griggelor/OwnGufo/blob/69a1409496deb3dab9e664d4dbdc3a378fa2e055/integrations/stock-studio/bridge.py#L350-L389) trennt das Aufbereiten und Zählen vom Start der Generierung. [Der Template-Endpunkt](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/api/openai_chat.cpp#L1140-L1162) liefert Text und Token-IDs. Den [Leerlaufpfad](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_generation_scheduler.cpp#L2695-L2750) betritt der Text-Scheduler mit leeren Prefill- und Decode-Listen. [TextRunnerPool::Idle](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_model_runner.cpp#L1869-L1881) misst den Host-Speicher und ruft die [Cache-Freigabe](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/component_text_cache.cpp#L4316-L4368) auf. Die Warnung am Ende der Freigabe enthält die Messung **vor** dem jeweiligen Versuch. Die beiden Freigaben ergeben aus den Bytewerten zusammen rund 2,858 GiB. Ein Messwert nach der letzten Freigabe fehlt. Die zweite Zielmenge enthält 2 GiB zusätzlichen Puffer. Der tatsächliche Abstand zur 4-GiB-Reserve betrug bei der zweiten Stichprobe 592,3 MiB. Eine solche Warnung löst für sich noch keine [generelle Ablehnung neuer Anfragen](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_model_runner.hpp#L187-L204) aus.

**Speicher beim Start.** Das erste Sitzungsbudget zählt 26,79 GiB HIP-Rest, 9,57 GiB je Anfrage und 2,16 GiB zurückgestellten Arbeitsbereich. Diese Planwerte dürfen nicht ein zweites Mal auf die HIP-Belegung nach dem Laden addiert werden. Der Host meldet bei der Cache-Planung 20,75 GiB verfügbar. Der Checkpoint-Cache erhält 10,38 GiB Kapazität, davon sind anfangs 2,11 GiB hinterlegt. Die 26,82 GiB große N-Gramm-Tabelle wird mit `reason=probe_fast resident=false` geführt. Über die vier Antworten meldet Gufo 111.881 N-Gramm-Lesezugriffe. Der letzte Zähler endet vor den Warnungen. Daraus lässt sich die spätere SSD-Last nicht zuordnen.

**Folgerung.** Der Speicherverbrauch beim Laden ist hoch. Offen bleibt, wer nach dem letzten Kurzchat den verfügbaren RAM verbrauchte und wann der gemeinsame GPU-Speicher anstieg. Eine alleinige Begrenzung der Prefill-Blöcke erfasst den beobachteten Leerlauf nicht. Aufnahme, Modellwechsel, Datenaufbereitung und Leerlauf gehören in dieselbe Messreihe.

### Was G64 tatsächlich prüft

1. Der [ausgelieferte Adapter](https://github.com/Griggelor/OwnGufo/blob/69a1409496deb3dab9e664d4dbdc3a378fa2e055/integrations/stock-studio/bridge.py#L117-L119) ersetzt Kontext 0 durch 262.144. Eine explizite kleinere Einstellung bleibt erhalten. Die Startzeile bestätigt für diesen Lauf 262.000 Kontextplätze und DFlash2.
2. [Flash Next](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/qwen38_flash_next/runner.cpp) läuft über die Qwen4exp-Engine. Der [Uploader](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L1750-L1781) misst die hochzuladenden Tensoren. Der [Allocator](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/managed_alloc.hpp#L66-L103) entscheidet anhand des HIP-Pools über Geräte- oder verwalteten Speicher. Der eigene G64-Check für die Nano-Hauptgewichte wird hier nicht aufgerufen. Die Summe der vier GGUF-Dateigrößen wäre als VRAM-Schätzung irreführend. Die [N-Gramm-Tabelle](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/engine.cpp#L486-L526) hat eine separate Speicherentscheidung.
3. Der [Runner](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/runner.cpp#L424-L449) bestimmt das Sitzungsbudget nach dem Laden und zieht zurückgestellten Arbeitsbereich ab. [AdmissionFreeBytes](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/admission_memory.hpp#L44-L58) verwendet bei vollständigen Messwerten `max(HIP_frei, min(DXGI_Rest, Host_frei_nach_Reserve))`. Das Ergebnis kann über dem [dedizierten Rest](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/admission_memory.hpp#L70-L83) liegen. Auf dem Zielsystem hat HIP bei Nano und Flash Next 110.505 MiB gesamt gemeldet, die Firmware reserviert etwa 96 GiB für die GPU. Dies sind zwei Sichtweisen auf Speicher, keine addierbaren Kontingente.
4. Die [Referenzmessung auf Strix Halo](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/docs/internal/models/qwen3.8-flash-next/BENCHMARKS.md#L327-L336) meldet mit 133.121 Kontextplätzen, einer Sitzung und ohne Drafter 90,79 bzw. 96,16 GiB HIP-Spitze. Der [Nix-Build](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/docs/internal/models/qwen3.8-flash-next/BENCHMARKS.md#L1-L11) ist kein Messwert für dieses Windows-System. Insbesondere gibt [Windows](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/platform/os/pages_windows.cpp#L108-L110) den [Seitenpool](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/state_page_pool.cpp#L25-L30) für bedarfsweises Mapping nicht frei. Ohne diesen Pool fehlt die [zusätzliche Scratch-Arena](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/scratch_arena.cpp#L23-L34) und der [Executor](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L670-L687) begrenzt die Prefill-Breite. Eine pauschal angenommene zusätzliche Spitze von 4,6 GiB aus dem breiten Prefill wäre für diesen Pfad unbegründet.

### Isolierter Rechentest

C++20 mit den originalen Funktionen aus G64, ohne GPU-Allokation. Synthetische Eingaben in MiB mit HIP gesamt 110.505, dediziert 98.304, Belegung 92.160, DXGI-Budget 113.465, DXGI-Nutzung 92.160, Host frei 20.480 und Hostreserve 5.632. Für die Rechnung ergibt sich vor Abzug des Arbeitsbereichs folgende Differenz.

| Größe | MiB |
| --- | ---: |
| HIP frei | 18.345 |
| Ergebnis von `AdmissionFreeBytes` | 18.345 |
| Ergebnis von `DedicatedFreeBytes` | 6.144 |
| Differenz | 12.201 |

Beide Funktionswerte per Assertion bestätigt. Bei vollständig belegtem dediziertem Anteil blieb das allgemeine Budget im zweiten Test positiv. Das ist bei erlaubter Nutzung von geteiltem Speicher möglich. Der Test belegt die fehlende dedizierte Obergrenze in dieser Rechnung. Er simuliert weder den kompletten Start noch die Ursache des Systemstillstands.

### Vorhandene Spuren sichern

Vorhandene Studio-Protokolle sowie weitere Modellprozesse ab 00:59:36 bis zum Neustart zeitlich abgleichen. In Windows das Systemprotokoll besonders um 01:00:19 bis 01:00:22 und danach auf [Ressourcenerschöpfung (2004)](https://learn.microsoft.com/en-us/troubleshoot/windows-server/performance/troubleshoot-application-service-memory-leaks) und [Grafiktreiber-Timeouts](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/timeout-detection-and-recovery) prüfen. [Kernel-Power 41](https://learn.microsoft.com/en-us/troubleshoot/windows-client/performance/event-id-41-restart) allein erklärt den Auslöser nicht. Keine personenbezogenen Pfade, Anfragen oder Speicherabbilder ins Repo übernehmen.

## 8. Flash Next mit Lemonade und Rulith im Vergleich

Am 23.12.2026 meldete der Nutzer nach dem Neustart einen kurzen erfolgreichen Flash-Next-Lauf mit Gufo über Lemonade. Der Windows-Task-Manager zeigt bei 1 % GPU-Auslastung **91,3 von 95,8 GB dediziert**, also 95,3 % belegt und rund 4,5 GB übrig. Gleichzeitig sind 14,2 GB Host-RAM belegt, die SSD zeigt 2 % aktive Zeit. Der gemeinsame GPU-Speicher liegt laut Kurve weit unter der Obergrenze, der genaue Wert ist abgeschnitten. Das unterscheidet den Moment vom [Stillstand](#7-flash-next-systemstillstand). Die hohe Grundbelegung tritt auch ohne G64-Adapter auf. Der Auslöser des Stillstands bleibt ungeklärt.

### Welche Messwerte sind vergleichbar?

| Lauf auf der 8060S | Messpunkt | Freier Speicher |
| --- | --- | ---: |
| [Rulith Test59](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD59.md#L39-L56) mit Flash Next, MTP und DFlash2 | HIP nach Laden beider Drafter | 31.348 MiB |
| [Rulith Test61](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md#L71-L84) mit EXL3 4,05 Bit | Nutzbares GPU-Budget nach dem Laden, DFlash2 bei Bildern geparkt | 31.348 MiB |
| [OwnGufo G64](#abgleich-mit-dem-flash-serverlog) mit UD-Q4_K_XL und DFlash2 | HIP nach dem Laden, 110.505 minus 94.581 MiB | 15.924 MiB |
| Gufo über Lemonade, Flash Next mit MTP | HIP nach dem Laden, 110.505 minus 96.440 MiB | 14.065 MiB |
| Gufo über Lemonade, kurzer Verlauf | Task-Manager, systemweit dediziert | rund 4,5 GB |

Die beiden HIP-Messungen aus Test59 und G64 liegen **15.424 MiB bzw. 15,06 GiB** auseinander. Die Starts unterscheiden sich bei Formaten, Programmen und Drafterkonfiguration. Aus der Differenz folgt keine exakte Speicherrechnung pro Prozess. Der Windows-Wert in der letzten Zeile erfasst nur den dedizierten Bereich und ist nicht von einem HIP-Wert abzuziehen. Das nachgereichte Serverlog nennt Kapazität, Drafter und HIP-Ladewert. Die genaue Engine-Revision unter Lemonade ist weiterhin offen.

### Lemonade mit MTP

Nachtrag vom 23.12.2026 zum kurzen Flash-Next-Verlauf. Eine Sitzung, 262.144 konfigurierte Positionen, `speculative=mtp`, Draft-Limit 7. Nach 25,427 s Ladezeit meldet HIP 96.440 von 110.505 MiB belegt (94,18 GiB), 13,74 GiB frei. Das sind 16,88 GiB weniger HIP-Spielraum als nach dem Rulith-Start in Test59. Gegenüber G64 mit DFlash2 waren beim Laden 1.859 MiB mehr belegt. Ein Drafterwechsel allein erklärt die Differenz nicht nachweislich. Die 91,3 GB des Screenshots sind die systemweite dedizierte Belegung zu einem späteren Messpunkt.

| Messwert | Erste Antwort | Zweite Antwort |
| --- | ---: | ---: |
| Eingabe / davon frisch | 5.509 / 5.509 | 5.663 / 159 |
| RAM-Präfix / Wiederherstellung | 0 / 0 ms | 5.504 / 8,9 ms |
| Ausgabetokens | 184 | 709 |
| TTFT | 3.403,2 ms | 324,1 ms |
| Prefill in Tokens/s | 1.630,6 | 555,9 |
| Decode laut Gufo in Tokens/s | 41,6 | 37,9 |
| Draft angenommen / angeboten | 95 / 156 | 287 / 500 |
| Draft-Runden | 89 | 310 |

Beide Anfragen endeten mit HTTP 200 und regulärem Stopp. Das Entladen gelang gut fünf Minuten nach Ende der zweiten Antwort, ohne sichtbare Druckwarnung im Auszug. 10,19 GiB genehmigter RAM-Cache, anfangs 2,10 GiB für Host-Seiten zugesagt. Ein kurzer erfolgreicher Chat bei großer Kapazität ist kein Nachweis für eine lange Anfrage. Keine Wiederholung des Systemstillstands anfordern.

**Textvergleich.** Gufo erzeugte 893 Tokens. Vom jeweils ersten Token bis zum HTTP-Ende ergeben sich 4.427,3 und 18.725,3 ms. Über beide Antworten somit 891 Folgetokens / 23,1526 s = **38,48 Tokens/s**. Mit den getrennt gerundeten Gufo-Raten wäre das Ergebnis leicht anders. Die [Rulith-Serie Test60](https://github.com/Griggelor/Qwen4-Rulith/blob/e575de127d10297a2bf4d2c1f76370f75d9634ed/docs/FIELD60.md#L45-L57) ergab 38,46 Tokens/s über vier Textantworten und 37,01 über die ersten zwei. Kein belastbarer Decode-Vorsprung in diesen Stichproben. Bei kaltem Text stehen 1.630,6 bei 5.509 neuen Positionen rund 1.117,2 bei 8.920 Positionen gegenüber. Ein Vorteil beim Prefill bleibt plausibel. Inhalte, Quantisierung, Drafter und Messgrenzen unterscheiden sich, ein direkt vergleichbarer langer Bildlauf fehlt.

Für den laufenden Einsatz bleibt Flash Next mit Rulith/EXL3 die Wahl mit mehr beobachtetem Speicherpuffer. Nano liefert den stärksten bisherigen Anlass für [gezielte Gegenproben in Rulith](https://github.com/Griggelor/Qwen4-Rulith/blob/e575de127d10297a2bf4d2c1f76370f75d9634ed/docs/ROADMAP.md#test63--frühere-rulith-varianten-als-vergleich). Die Messwerte lassen keine allgemeine Rangfolge für Qwen4 oder Muse zu.

### Woher kann der Unterschied kommen?

- **Modellformat.** Die vier [GGUF-Dateien](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/models/qwen38_flash_next/models.lock.json) umfassen 103,69 GiB. Nach Abzug der laut G64-Log 26,82 GiB großen, separat gelesenen N-Gramm-Tabelle verbleiben 76,87 GiB Dateidaten. [Rulith Test57](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/VRAM59.md#L9-L18) meldete 61.575,93 MiB bzw. 60,13 GiB für den ROCm-Modellpuffer des EXL3-Ziels. Damit ist das Gewichtsformat eine plausible große Einflussgröße. Dateigröße und GPU-Puffer messen verschiedene Dinge. Beim [Upload](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/rocm/device_model.cpp#L1386-L1415) können sich Formate und Kopien ändern. Der tatsächliche Beitrag erfordert getrennte Messungen der hochgeladenen Daten.
- **Kontext.** Ein kurzer Chat kann mit einem großen konfigurierten Fenster laufen. G64 legt unter Windows für die [Sitzung](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L1495-L1529) die [Speicherregionen](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/session_state.cpp#L53-L62) ohne bedarfsweises Mapping [in voller Größe](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/runtime/hip/state_region.cpp#L130-L144) an. Für den G64-Lauf belegt das Log 262.000 Plätze. Die folgende Rechnung gilt für dessen Zielmodell und DFlash2.
- **Weitere Kosten.** Arbeitsbereiche, Bildprojektor, Drafter, rekurrenter Zustand und Grafiktreiber separat erfassen. Das [Sitzungsbudget](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/engine.cpp#L535-L548) enthält bei 262.000 Plätzen rund 2,50 GiB rechnerische Vision-Vorsorge. [Bildvektoren](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/vision/device_input.hip#L105-L122) werden nach Bedarf erzeugt. Eine kleinere Vision-Schätzung entspricht deshalb nicht automatisch ebenso viel freigegebenem VRAM.

### Kontextrechnung für G64

Aus [48 Schichten](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_model/config.hpp#L34-L36), [der geprüften Geometrie](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_model/config.cpp#L295-L309) und [der Speicherdeklaration](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/rocm/executor.cpp#L2014-L2050) ergeben sich für zwölf Attention-Schichten 12 × 2 (K und V) × 2 Köpfe × 256 Werte × 2 Byte = 24.576 Byte je Position. Der gepoolte Index benötigt zusätzlich 12 × 128 × 2 Byte je Viererblock einschließlich einer zusätzlichen Zeile pro Schicht. Die Tabelle enthält ausschließlich diese beiden größenabhängigen Anteile, ohne Allokatorrundung und weitere Puffer.

| Konfigurierte Plätze | KV und gepoolter Index | Minderbedarf gegenüber 262.000 |
| ---: | ---: | ---: |
| 262.000 | 6,18 GiB | – |
| 131.072 | 3,09 GiB | 3,09 GiB |
| 32.768 | 0,77 GiB | 5,41 GiB |

Die Werte sind Rechenbeispiele. 131.072 Plätze können für den vollständigen Bildchat samt Werkzeugdefinitionen und Antwort zu klein sein. Kein erneuter Belastungstest auf dem betroffenen Rechner. Für bestehende lange Flash-Verläufe bleibt Rulith mit EXL3 der Referenzpfad. Nano bleibt der Schwerpunkt von OwnGufo.
