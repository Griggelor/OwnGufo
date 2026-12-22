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

Für [Flash Next](../../docs/models/qwen3.8-flash-next.md) alle vier Teile von `Qwen3.8-Flash-Next-UD-Q4_K_XL`, den dazugehörigen `mmproj-BF16.gguf` und vorzugsweise `Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf` bereithalten. Alternativ unterstützt G64 `mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf`. Immer das erste Teil wählen. Kein vollständiger Umstieg vor erfolgreichen Modell-, Langkontext-, Bild- und Werkzeugtests.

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
