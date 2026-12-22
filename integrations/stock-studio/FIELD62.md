# Gufo in Lemonade · Feldmessungen auf der Radeon 8060S

> Historischer Stand vom 22.12.2026. [Aktueller Einstieg](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/README.md) · [Status](STATUS.md) · [Roadmap](ROADMAP.md).

[Ursprünglicher Vergleich mit Test62](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD62.md). Die folgenden Messungen stammen aus der Zeit vor dem eigenen Adapter. Die damaligen Profilnamen und die Cache-Nutzung sind für die Einordnung entscheidend.

## Nano-Sampling im Studio-Vergleich

22.12.2026 · Laut Nutzer stammten die Werte aus Studio. Alle drei Prozesse bestätigen dasselbe wirksame Profil. Kein Beleg für ein universelles Nano-Standardprofil in sämtlichen Studio-Versionen.

| Parameter | Test62 bisher | Vorerst für den Qualitätsvergleich |
| --- | ---: | ---: |
| Temperatur | 0,6 | 1,0 |
| Top-p | 0,95 | 1,0 |
| Min-p | 0 | 0,005 |
| Top-k | 20 | 0 (aus) |
| Präsenzstrafe | 1,5 | 0 |
| Häufigkeitsstrafe | 0 | 0 |
| Wiederholungsfaktor | 1 | 1 |

Die ersten drei Werte empfiehlt [Mistral für NemoChonk Nano Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview). Die restlichen Werte sind unsere Wahl für einen Vergleich ohne weitere Einschränkungen. Das bisherige Profil zieht bei jedem kürzlich gesehenen Token einmal 1,5 vom Logit ab, mit einem Fenster von 64 Tokens vor Top-k und Top-p. Gerade JSON, wiederkehrende Schlüssel und ähnliche Template-Zeilen erfordern Wiederholungen. Einen Zusammenhang mit dem früheren fehlgeschlagenen Schreibversuch belegen diese Logs nicht.

In der untersuchten Studio-Revision setzt der [Min-p-Regler](https://github.com/unslothai/unsloth/blob/af91a321bf72a52f74a64b58693544e9f333ad72/studio/frontend/src/features/chat/chat-settings-sheet.tsx#L1615-L1664) eine Schrittweite von 0,01. Das [Zahlenfeld](https://github.com/unslothai/unsloth/blob/af91a321bf72a52f74a64b58693544e9f333ad72/studio/frontend/src/features/model-picker/components/numeric-value-input.tsx#L108-L124) rundet neue Eingaben ebenfalls. Falls die installierte Version nur Hundertstel übernimmt, 0,01 als separat gekennzeichnete Annäherung testen. Der Filter ist damit strenger. Punkt als Dezimalzeichen benutzen und den am Server eingegangenen Wert kontrollieren. Die installierte Version ist hier nicht verifiziert.

**NOT_RUN** für das neue Profil. Zuerst bei konstantem Nano-PP nur die Präsenzstrafe entfernen, anschließend das vollständige Vergleichsprofil separat messen. Identische Eingaben, mehrere Wiederholungen, vollständige Argumente, isoliertes Schreiben und Rücklesen, Schleifen, MTP-Ausbeute und Zeit bis zum korrekten Ergebnis zählen. Keine neue Geschwindigkeitszusage und keine automatische Umstellung.

## Gufo unter Windows in Lemonade

22.12.2026 · **Lokale Gegenprobe des Nutzers** mit Nano UD-Q4_K_XL. Ein Textmodell auf gfx1151, eine Sitzung, MTP geladen und Vorschläge angenommen. Beide Streaming-Anfragen endeten mit HTTP 200 und regulärem Stopp. 262.144 ist die Kapazität der Sitzung. Die zwei Anfragen reichen einschließlich Ausgabe bis 4.070 und 5.037 Tokens. Keine 130k-, Bild- oder Werkzeugqualifikation.

| Messgröße | Erste Anfrage | Zweite Anfrage |
| --- | ---: | ---: |
| Prompt gesamt / aus Cache / frisch | 3.701 / 0 / 3.701 | 3.766 / 3.701 / 65 |
| Prefill frisch | 2.219,1 t/s | 489,0 t/s |
| Zeit bis zum ersten Token laut Gufo | 1.703,7 ms | 143,2 ms |
| Ausgabetokens / Decode laut Gufo | 369 / 50,5 t/s | 1.271 / 60,2 t/s |
| HTTP-Dauer | 8.992,0 ms | 21.290,4 ms |
| Angenommen / vorgeschlagen / Runden | 166 / 356 / 203 | 712 / 1.247 / 559 |
| Annahmequote | 46,6 % | 57,1 % |
| Vorschläge je Runde | 1,754 | 2,231 |
| Folgetokens je Runde | 1,813 | 2,272 |
| Geschätzte ms je Runde | 35,90 | 37,83 |

Die Cacheübernahme der zweiten Anfrage dauerte 5,7 ms. Der gleiche Präfix von 3.701 Tokens entspricht dem gesamten ersten Prompt. Ob die erste Antwort Teil des weiteren Verlaufs war, ist damit nicht belegt. Der neue Prefill umfasste nur 65 Tokens in rund 133 ms. Diese Rate eignet sich nicht für einen Vergleich mit einem langen kalten Prompt.

**Nachrechnung.** Beide Male gilt Ausgabe = Runden + angenommene Vorschläge. Für den Vergleich mit Rulith zählt die Ausgabe ab dem zweiten Token. Die Schätzung pro Runde verwendet (HTTP-Dauer − Zeit bis zum ersten Token) / Runden. Sie enthält Nebenkosten und kann von der internen Decode-Zeit abweichen. Als Gegenprobe ergeben die so gemessenen Folgetokens 50,49 und 60,06 t/s. Über beide Antworten wurden 878 von 1.603 Vorschlägen in 762 Runden angenommen. Der zweite Lauf gewinnt bei der Ausgabe vor allem durch mehr Folgetokens je Runde.

**Nächstliegende eigene Kurzläufe.** [Test60](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD60.md) verarbeitete zweimal 7.547 frische Positionen ohne Bildphasen mit MXFP4_MOE, geladenem Projektor und fest drei Vorschlägen. Bei Batch und Microbatch 1.024 waren es 998,60 PP, 32,58 TG und 51.232,409 ms / 838 Prüfungen. Bei 2.048 waren es 1.240,04 PP, 32,52 TG und 41.088,268 ms / 672 Prüfungen. Das ergibt je rund 61,14 ms und 1,99 Folgetokens je Runde. Gufo war im ersten Kurzlauf trotz geringerer Ausbeute schneller. Kurzläufe von Test62 mit gleichem Prompt fehlen. Die historischen Unterschiede bei Modellformat, Template, Eingabe, Sampling, Draft-Länge, Messgrenzen und Softwarestand verhindern eine Zurechnung an einen einzelnen Kernel.

**Speicher und Sampling.** Laden laut Gufo in 17,644 s. Gemeldete GPU-Belegung unmittelbar danach 74.468 von 110.505 MiB (72,72 von 107,92 GiB) für das Gerät. Das ist keine Prozessspitze oder Angabe zum festen BIOS-Speicher. Cachebudget im RAM rund 9,48 GiB, anfangs für die Host-Seiten rund 2,10 GiB zugesagt. Disk-Cache aus. Die beim Laden gemeldeten Vorgaben entsprechen dem [Nano-Vergleichsprofil](#nano-sampling-im-studio-vergleich). Effektive Parameter je Anfrage und installierter Gufo-Commit fehlen. Keine Evidenz für einen kausalen Sampling-Gewinn.

**Warum sieben kein Zielwert für die Draft-Länge ist.** Im untersuchten [Gufo-Quellstand](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/nemochonk_engine.hpp#L268-L277) erlaubt eine Prüfung acht Zeilen. Der einfache MTP-Pfad arbeitet mit Tiefe drei. Der [zusätzliche Planer](GUFO_STUDIO.md#rulith-erfahrungen-übernehmen) kann je nach Sampling und Aufgabe andere Prüfbreiten, Ketten oder Bäume wählen. Für Treffer aus dem Kontext sind bis zu sieben Vorschläge vorgesehen. Der [Vorschlagspfad](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/nemochonk_speculative.cpp#L599-L652) unterscheidet diese Quellen. Ein [gesampelter Pfad](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/nemochonk_speculative.cpp#L675-L712) nutzt eine Wahrscheinlichkeitsschwelle für weitere Vorschläge. Das Nutzerlog belegt weder die exakte Version noch den Quellenmix. Für Test63 daher Breite, Zeit und Ertrag nach Quelle trennen. Aus dem protokollierten Limit allein folgt keine Änderung des Rulith-Profils.

## Gufo Full im langen Studio-Chat

22.12.2026 · Unsloth Studio über Lemonade unter Windows. Der Nutzer startete den zurückgespulten Bildchat. Der Ausschnitt setzt bei einem bereits aufgebauten Zustand von 114.643 Positionen ein. **PASS** für drei abgeschlossene Antworten mit spekulativer Generierung. **FAIL** für sechs HTTP-Anfragen mit `context_length_exceeded`. **UNQUALIFIED** als gepaarter Kaltstart mit Test62. Der Alias endet diesmal auf `Full`. Die vorigen 262.144 Positionen, Gewichte, Projektion und Sampler des anderen Alias sind für diesen Prozess nicht belegt.

| Erfolgreicher Versuch | Prompt | Wiederverwendet | Frisch | Ausgabe | PP / TG in Tokens/s | Zeit bis zum ersten Token laut Gufo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 114.698 | 114.643 live | 55 | 50 | 436,8 / 60,9 | 158,8 ms |
| 2 | 115.880 | 114.748 live | 1.132 | 43 | 1.573,4 / 61,2 | 748,7 ms |
| 3 | 118.911 | 114.748 aus RAM | 4.163 | 805 | 1.984,0 / 49,4 | 2.157,6 ms |

Der lange Durchlauf endet bei 119.716 Positionen. 96,50 % des Prompts waren bereits vorhanden. Die Wiederherstellung aus dem RAM dauerte 20,3 ms. Der dritte Versuch setzt erneut am Zustand nach der ersten Antwort an. Zur unmittelbaren Vorgängergrenze von 115.923 fehlen 1.175 wiederverwendete Positionen. Das kann erneute Verarbeitung umfassen und belegt keinen Verlust dieser Inhalte. Ein identischer Präfix ist kein Beweis für identische Bilder oder den vollständigen Verlauf.

### Zeit je Prüfrunde

| Versuch | Angenommen / angeboten | Runden | Vorschläge je Runde | Folgetokens je Runde | Geschätzte ms je Runde |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 33 / 65 | 17 | 3,824 | 2,882 | 49,09 |
| 2 | 26 / 44 | 17 | 2,588 | 2,471 | 42,48 |
| 3 | 400 / 910 | 405 | 2,247 | 1,985 | 40,34 |

In allen drei Versuchen ist die Ausgabe gleich angenommene Tokens plus Runden. Für die Rate nach dem ersten Token zählen (Ausgabe − 1) / Runden. Die Schätzung (HTTP-Dauer − Zeit bis zum ersten Token) / Runden enthält Nebenkosten. Im langen Versuch (18.494,7 − 2.157,6) / 405 = 40,34 ms. Die beiden sehr kurzen Antworten haben zusammen nur 34 Runden. Die erste liegt mit den gezählten Vorschlägen über drei je Runde. Die Quelle der Vorschläge ist offen.

Zum Vergleich die jeweils letzte lange Antwort aus den drei lokalen Test62-Logs. Die Messgrenze dort ist `gen_ms / verifies`. Die Promptgrößen ergeben sich aus vorhandenen und neuen Positionen.

| Lauf | Prompt | Ausgabe | Folgetokens / Runde | ms / Runde | TG |
| --- | ---: | ---: | ---: | ---: | ---: |
| Test62 Studio | 142.361 | 820 | 2,089 | 68,83 | 30,35 |
| Test62 Nano-PP | 139.187 | 861 | 1,924 | 68,36 | 28,14 |
| Test62 Nano-MTP | 148.882 | 659 | 1,880 | 59,36 | 31,67 |

Ähnliche Ausbeute bei deutlich kürzeren Runden macht die Kosten im Zielmodell weiter zur Priorität. Der lange Gufo-Lauf hat gegenüber dem eigenen Kurzlauf mit 1.271 Tokens eine etwas längere Runde (40,34 gegenüber 37,83 ms) und eine kleinere Ausbeute (1,985 gegenüber 2,272). Der Kontext allein erklärt den Unterschied nicht nachweislich. Die Vergleiche sind wegen anderer Prompts, Kontextgrößen, möglicher Modell- und Samplerunterschiede sowie unterschiedlicher Zeitgrenzen keine Messung eines isolierten Engine-Vorteils.

### Sechs Kontextfehler vor drei Antworten

Alle drei Gruppen zeigen dasselbe Muster. Zunächst rund 7,0 MB mit HTTP 400, dann jedes Mal exakt 1.071.391 Bytes mit demselben Fehler, anschließend rund 1,90 bis 1,91 MB mit HTTP 200. Die Nutzlast schrumpft vom ersten zum erfolgreichen Request in den ersten beiden Gruppen um jeweils exakt 5.114.561 Bytes, in der letzten um 5.119.613 Bytes. Das spricht für eine systematische Änderung des Requests. Bytes verraten weder die Tokenzahl noch die Anzahl der übertragenen Bilder.

- Die sechs Fehler beanspruchen bei Gufo zusammen 455,3 ms. Vom jeweils ersten POST bei Lemonade bis zum Empfang der erfolgreichen Anfrage bei Gufo vergehen 1,721 / 1,789 / 1,805 s. Diese Zeit enthält auch Transport und Verarbeitung zwischen den Anfragen. In der letzten Gruppe ergeben sich rund 3,96 s bis zum ersten Token und 20,30 s bis zum Ende. Die Anzeige von 49,4 t/s beschreibt die Ausgabephase.
- [Gufo prüft die Promptlänge](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/serving/text/text_generation_scheduler.cpp#L3077-L3088) gegen das wirksame Kontextfenster und benötigt einen freien Platz. [Auch andere Längenfehler](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/serving/api/openai_chat.cpp#L1074-L1081) können den gleichen Fehlercode erhalten. Die konkrete Meldung fehlt. Ein Fenster von 131.072 würde bereits für Test62 mit 134.073 Positionen nicht reichen. Die tatsächliche Größe bei Full ist offen.
- Bei aktivierter automatischer Kontextkürzung kann Studio nach einem [Überlauf neu planen](https://github.com/unslothai/unsloth/blob/d2631274fab7e3ed200bd12d121e3d8777eee050/studio/backend/routes/inference.py#L36126-L36144), eine [Zusammenfassung anfordern](https://github.com/unslothai/unsloth/blob/d2631274fab7e3ed200bd12d121e3d8777eee050/studio/backend/routes/inference.py#L34500-L34536) und bei Bedarf [Werkzeugausgaben kürzen oder ältere Beiträge auslassen](https://github.com/unslothai/unsloth/blob/d2631274fab7e3ed200bd12d121e3d8777eee050/studio/backend/routes/inference.py#L34544-L34575). Das passt zur Abfolge. Der identisch große zweite Versuch könnte die Zusammenfassung sein. Die Logdaten enthalten weder den Inhalt der Anfragen noch einen Beleg für die verwendete Studio-Version oder den aktiven Modus.
- Für die Gegenprobe zuerst die Ladezeile von Full mit `context_tokens`, den ersten großen `cache=miss` und die anonymisierte 400-`error.message` prüfen. In Studio nach [`context_truncated`](https://github.com/unslothai/unsloth/blob/d2631274fab7e3ed200bd12d121e3d8777eee050/studio/backend/routes/inference.py#L1162-L1173), `dropped_messages`, `summary_failed` und `external_provider.summary_failed` suchen. Falls in der installierten Version verfügbar, [Gufo direkt vorab zählen lassen](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/docs/internal/server.md#L1002-L1023). Neben dem unveränderten Prompt auch Bildanzahl, Projektor und tatsächlich geladene Kapazität belegen. Keine Chat-Inhalte oder Rohlogs ins Repository übernehmen.

## Gufo Full im laufenden Agenteneinsatz

**Rückmeldung aus dem Einsatz.** Der Nutzer bestätigt, dass der Agent in diesem Lauf funktioniert und die Ausgabe im Vergleich zu Flash Next spürbar schneller ist. Der Vergleich ab dem zweiten Token ergibt rund 57,46 Tokens/s bei Nano über Gufo und 29,46 Tokens/s bei [Flash Next Test61 mit MTP und Bildhistorie](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61.md). Das entspricht rechnerisch rund 17,4 bzw. 33,9 Sekunden für 1.000 Folgetokens. Die Kontexte und Aufgaben unterscheiden sich. Für Aussagen über die Dauer bis zum geprüften Ergebnis fehlen gleichartige Aufgaben und unabhängige Kontrollen. Der frühere Home-Assistant-Schreibfall bleibt offen.

22.12.2026 · Neuer Ausschnitt aus Studio über Lemonade. Fünf vollständige Anfragen mit HTTP 200 und regulärem Stopp. Kein Kontextfehler in diesem Ausschnitt. Die sechste Anfrage hat beim Ende des Ausschnitts den Cache übernommen. Sie zählt nicht zur Auswertung. Der Verlauf setzt bei 84.270 vorhandenen Positionen ein und erreicht nach der fünften Antwort 100.669. Der vorherige [Kontextfehler](#gufo-full-im-langen-studio-chat) bei einer anderen Last ist damit weiterhin ungeklärt.

| Anfrage | Prompt | Frisch | Ausgabe | PP / TG in Tokens/s | Annahmen / Vorschläge | Runden | Zeit zum ersten Token |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| r31 | 91.432 | 7.162 | 1.449 | 2.048,9 / 55,8 | 816 / 1.510 | 633 | 3.530,8 ms |
| r32 | 100.110 | 8.678 | 167 | 2.091,1 / 70,6 | 112 / 151 | 55 | 4.210,7 ms |
| r33 | 100.409 | 132 | 36 | 646,7 / 65,4 | 23 / 38 | 13 | 242,1 ms |
| r34 | 100.563 | 118 | 61 | 643,8 / 73,2 | 42 / 59 | 19 | 223,9 ms |
| r35 | 100.640 | 16 | 29 | 201,4 / 66,5 | 19 / 30 | 10 | 126,3 ms |

**Raten und Grenzen.** 16.106 frisch verarbeitete Positionen und 1.742 Ausgabetokens. 1.012 von 1.788 Vorschlägen angenommen (56,6 %). Für jede Zeile gilt Ausgabe = Annahmen + Runden. Aus Summe Tokens geteilt durch Summe (Tokens / jeweilige Rate) folgen rund 1.985 PP und 57,8 TG. Die zwei großen Prefills allein erreichen zusammen 2.072 PP über 15.840 neue Positionen. Mit der bisherigen Vergleichsrechnung ab dem zweiten Token ergeben 1.737 Folgetokens in 30,2318 s rund 57,46 TG und 41,41 ms je Runde. Die kleine Differenz folgt aus der Messgrenze und den gerundeten Raten.

**Warum 70 TG hier möglich waren.** In r32 liefern 55 Runden 166 Folgetokens, also 3,02 je Runde bei geschätzt 43,33 ms. In r31 sind es 2,29 bei 41,04 ms. Die höhere Ausbeute trägt die Spitze. 83 % der gesamten Ausgabe stammen aus der langen Antwort r31. Auch dieser Einzelwert erreicht gleichzeitig das gewünschte Tempo für inkrementellen Prefill und Generierung. Eine dauerhaft mit 70 TG laufende lange Antwort und ein kalter Aufbau bei 131.072 stehen aus.

### Vergleich zweier langer Antworten bei rund 90k

| Messung | Prompt | Ausgabe | Folgetokens je Runde | ms je Runde | TG ab zweitem Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Rulith Test61, Antwort 17](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/docs/FIELD61B.md) | 89.923 | 1.711 | 2,308 | 65,70 | 35,13 |
| Gufo Full r31 | 91.432 | 1.449 | 2,288 | 41,04 | 55,74 |

Der Test61-Agentenlauf liefert bei 86.441 vorhandenen und 3.482 neuen Positionen 969 angenommene Vorschläge in 741 Runden. 48.680,344 ms Generierungszeit / 741. Für Gufo ergeben (29.509,6 − 3.530,8) ms / 633 rund 37,5 % weniger Zeit je Runde und rechnerisch 58,7 % mehr Durchsatz bei fast gleicher Ausbeute. Das passt auch zum früheren Gufo-Fall mit 805 Ausgabetokens und 40,34 ms je Runde. Das sind beobachtete Unterschiede. Aufgaben, Softwarestände, Modellformat, effektive Sampler, Draft-Breiten und Zeitgrenzen sind nicht angeglichen. Der Anteil einzelner Kernel bleibt offen.

### Cache und Zeit zwischen den Anfragen

- r32 verwendet den RAM-Stand nach dem Prompt von r31 mit 91.432 Positionen statt des späteren Stands mit 92.881. Die Differenz entspricht exakt 1.449 Ausgabetokens. Welche davon erneut verarbeitet wurden oder im nächsten Prompt fehlen, lässt sich ohne Präfixvergleich nicht entscheiden. Der Restore selbst brauchte 19,4 ms. Ab r33 wird jeweils der vorherige Endstand direkt weiterverwendet, auch beim Beginn von r36.
- Vom Empfang von r31 bis zum Ende von r35 vergehen 70,796 s. Gufo weist 38,566 s HTTP-Bearbeitung aus, davon rund 30,232 s nach dem ersten Token. 32,230 s (45,5 %) liegen zwischen den Anfragen. Die längsten Lücken betragen 12,471 und 15,007 s. Die interne Warteschlange summiert sich auf nur 211 ms innerhalb der Bearbeitung. Für die Lücken fehlen Client-, Werkzeug- und Wartezeiten. Der Ausschnitt belegt keine einzelnen Werkzeugwirkungen und keinen abgeschlossenen Gesamtauftrag.

## Gufo auf derselben GPU

[Öffentliche Tabelle](https://gufo.blog/benchmarks/nemochonk-nano) und [Versuchsaufbau](https://github.com/gufo-org/gufo/blob/ae1cae70b14c1ca371672586a46d194c8a4a609c/docs/internal/models/nemochonk-nano/BENCHMARKS.md), Messstand 20.12.2026 bei `c9d91a33`. Radeon 8060S, Linux, ROCm 10.1, UD-Q4_K_XL mit separatem Q8_0-MTP, Greedy, Seed 1, eine aufgewärmte Probe pro Punkt. 131.072 Positionen liegen bereits im Cache. Hinzu kommen 2.048 neue Texttokens und 128 Ausgabetokens.

| Gufo bei Tiefe 131.072 | PP | TG |
| --- | ---: | ---: |
| Ohne Spekulation | 1.927,73 | 36,09 |
| MTP, gemischter Text | 1.873,94 | 59,27 |

Die Repository-Tabelle fasst beim spekulativen PP das Maximum der Textarten zusammen (1.896,55). Oben steht durchgängig der gemischte MTP-Fall der Webseite. Ein [separater Experimentbericht](https://github.com/gufo-org/gufo/blob/ae1cae70b14c1ca371672586a46d194c8a4a609c/docs/internal/models/nemochonk-nano/EXPERIMENTS.md) nennt auch 2.134,3 t/s bei `pp131072` ohne Spekulation. Das belegt ein ernstes Potenzial bei langem Text. Ein Vorsprung von 77 % bei der Ausgabe ergibt sich nur als Quotient zwischen sehr unterschiedlichen Lastfällen. Ein entsprechender Gewinn im Bild- und Werkzeugchat bleibt ungemessen.

### Was sich übernehmen lässt

1. **Datenlayout und Rechenkerne.** Gufo nutzt ebenfalls [MXFP4-Experten](https://github.com/gufo-org/gufo/blob/ae1cae70b14c1ca371672586a46d194c8a4a609c/docs/internal/models/nemochonk-nano/README.md), ordnet sie beim Laden in Gruppen von 128 Werten an und hat eigene WMMA- und Rekurrenzpfade. [PR 2263](https://github.com/gufo-org/gufo/pull/2263) bündelt kleine GPU-Aufträge und überlappt Experten mit anderen Operationen. Die Änderung wurde nach der Tabelle integriert. Ihre Einzelgewinne lassen sich nicht auf die Tabellenwerte aufschlagen. Bei Rulith müssen diese Verfahren zu ggml-Graphen, den vorhandenen Gewichten, Direct-Read und dem Windows-Speicherbudget passen.
2. **Lange Attention.** [Gufo](https://github.com/gufo-org/gufo/blob/ae1cae70b14c1ca371672586a46d194c8a4a609c/src/models/nemochonk_nano/nemochonk_engine.cpp#L1416-L1446) schaltet ab 65.536 auf gefilterte Auswahl um, im Prefill hier mit 512er Teilstücken und beim Decode bis acht Zeilen. Test62 spart im PP bereits Maskenarbeit. Die Scores werden weiter großflächig geschrieben. Ein eigener kombinierter Score- und Auswahlpfad kommt nach der Kostenmessung infrage. [PR 2331](https://github.com/gufo-org/gufo/pull/2331) behebt bei Gufo eine fehlerhafte Auswahl bei mehr als 4.096 Gleichständen. Das ist ein wichtiger Regressionstest, kein Befund eines Absturzes in diesen Logs.
3. **Sampling hat Grenzen.** [Gufos Bedingungen](https://github.com/gufo-org/gufo/blob/ae1cae70b14c1ca371672586a46d194c8a4a609c/src/models/nemochonk_nano/nemochonk_runner.cpp#L145-L183) schließen bei unserem Profil sowohl `NemoChonkSampledScreen` (u. a. Min-p 0) als auch `NemoChonkCoupled` (u. a. Top-k 20) aus. Top-p 0,95 und aktive Strafen schließen beide aus. Das betrifft zwei spezielle Verfahren. Normale Spekulation ist weiter möglich. Der veröffentlichte Greedy-Lauf misst diese beiden Sampling-Verfahren gar nicht. Ihre Sperre erklärt den Abstand daher nicht quantitativ.
4. **Gegenprobe.** Einen reinen Textlauf nach Gufo-Protokoll und separat den echten Studio-Lastfall vergleichen. Gleiches Gerät, gleiche Gewichte soweit kompatibel, feste Leistungsgrenzen und Funktionstests. Abweichende Formate, Betriebssysteme und nicht unterstützte Medienpfade getrennt kennzeichnen. Keine Änderung von Sampling, Werkzeugvertrag oder Modell als verdeckter Geschwindigkeitsgewinn.

[Prioritäten für Test63](ROADMAP.md) · [Frühere Referenzen](STRIX62.md) · [Nachweise zur Geräteauswertung](https://github.com/Griggelor/Qwen4-Rulith/blob/926b18619b470071597a9d22560832a3f0ee789b/verification/analysis62/README.md)
