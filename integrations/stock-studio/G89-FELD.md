# G89 · Nano auf der Radeon 8060S

02.01.2027 · [Roadmap](ROADMAP.md) · [Backlog](BACKLOG.md) · [Paket und Messverfahren](G89.md)

**Stand nach sieben Berichten.** Vier eindeutige Studio-Läufe, zwei Sammelberichte mit denselben Läufen und ein Cacheversuch mit zwölf Anfragen. Alle vier Studio-Antworten bestanden. Beide Kontrollen tragen `pass`, die beiden Beobachtungen und Sammelberichte jeweils `partial` wegen `trial88_gpu_coverage`. Nano bleibt Hauptmodell, Muse ist zurückgestellt. Keine neue Entwicklung oder Freigabe.

## Erste kurze Kontrolle

Paket G89 mit kompatiblem G88-Protokoll. Engine und geladene HIP-Laufzeit stimmen laut Bericht mit [engine67.json](engine67.json) überein. Das vorhandene [Prüfprogramm](profile88.py) meldete bei erneuter Auswertung über `check(report, "control")` keine Fehler. Über Quell- und Breitenzähler stimmen Schritte, Vorschläge und Übernahmen überein. Rohberichte und private Kennungen bleiben außerhalb des Repositories.

| Merkmal | Kurze Kontrolle |
|---|---:|
| Frische Tokens / Slot | 1.585 / 8.192 |
| Antwort / geprüfte Felder | 405 Tokens mit stop / 32 von 32 |
| Prefill | 717,916 ms bei 2.207,8 Token/s |
| Zeit zum ersten Token | 751,4 ms |
| Decode | 5.425,478 ms bei 74,6 Token/s |
| Anfrage am Client | 6.170,465 ms |
| Modell laden, separat | 17.189 ms |
| Schritte / davon mit Vorschlag | 168 / 151 |
| Angenommen / vorgeschlagen | 237 / 297 (79,8 %) |
| Ergebnis je Schritt / mittlere Decodezeit je Schritt | 2,41 Tokens / 32,29 ms |
| Shared seit Bereitschaft | 2.103 MiB initial, 2.106 MiB Spitze |
| Kleinster freier RAM / Commit | 14.480 / 77.736 MiB |

Ein Slot, MTP bis sieben Vorschläge, Q8-Zielkopf, T=1, top_k=0, top_p=1, min_p=0,01, Präsenzstrafe 1, Seed 85. Unveränderter Energieplan während dieses Laufs. 2.048 MiB RAM-Cache, keine Disk-Kapazität. Der kalte Erstaufruf meldet `no_checkpoint`, null Wiederverwendung und eine Aufnahme. Daraus folgt keine Aussage über spätere Rückkehr oder den größeren Pool.

Die Kontrolle nutzt Schrittzähler ohne GPU-Profil. Null neue GPU-Proben sind hier vorgesehen. Sie belegen weder ein Problem noch den Erfolg der G89-Zeitkorrektur. Die 4.943,198 ms im äußeren Zielintervall enthalten Wartezeit und weitere Arbeit. Darin liegende Auswahlzeiten nicht addieren und nicht als reine Kernelzeit ausgeben. Die G87-Kurzwerte von 74,8–74,9 sind eine Orientierung. G88 kurz hatte 70,4 mit fehlerhaftem Profil. Dieser Einzelwert ergibt keinen gepaarten Geschwindigkeitsgewinn.

## Was sich für den nächsten Vergleich lohnt

| Quelle | Schritte | Übernommen / vorgeschlagen | Ausgaben | Rundenzeit je Ausgabe |
|---|---:|---:|---:|---:|
| MTP | 130 | 202 / 234 | 332 | 12,55 ms |
| Wörterbuch, Trefferlänge 8–11 | 16 | 34 / 48 | 50 | 10,44 ms |
| Wörterbuch, Trefferlänge 12–15 | 5 | 1 / 15 | 6 | 27,50 ms |
| MTP ohne Vorschlag nach Worth | 17 | 0 / 0 | 17 | 25,27 ms |

Die letzte Zeile ist eine eigene Gruppe. 332 + 50 + 6 + 17 = 405. Die Zeiten verwenden die summierten Rundenintervalle, insgesamt 5.283,273 ms. Die gesamte Decodezeit enthält weitere 142,205 ms. Die beobachteten Gruppen unterscheiden sich in der Vorhersagbarkeit. Den MTP-Ersatz für 12–15 erst mit demselben Präfix und gleicher Aufgabe entscheiden. Die [G88-Daten](lab99/policy/README.md) zeigen dieselbe Schwachstelle. Die identischen kurzen Zähler können denselben Testinhalt wiedergeben und liefern keine breitere Aufgabenstichprobe.

## Abgleich beider Studio-Paare

Alle vier Einzelberichte stimmen nach JSON-Dekodierung mit dem jeweiligen Eintrag des Sammelberichts überein. Engine- und HIP-Prüfsummen passen zur Paketvorgabe. Die Gewichtskennungen stimmen zwischen beiden Serien überein. Innerhalb jedes Paares stimmen Plan, Eingabekonfiguration, Länge, Vorschlags- und Übernahmezahlen überein. Die zufälligen Planbezeichnungen sind nur innerhalb des jeweiligen Prozesses vergleichbar. Die 32 Felder belegen die Prüfaufgabe, keine vollständige Tokenidentität. Die [Profilprüfung](profile88.py), [Auswertung der Vorschlagsentscheidungen](policy89.py) und [äußere Kostenberechnung](bench89.py) wurden mit den vorhandenen Daten erneut ausgeführt und bestätigen die Ergebnisse.

| Studio | Prefill Token/s | Erstes Token | Decode Token/s | Decodezeit | Client gesamt |
|---|---:|---:|---:|---:|---:|
| Kurz Kontrolle | 2.207,8 | 0,751 s | 74,6 | 5,425 s | 6,170 s |
| Kurz Beobachtung | 2.173,8 | 0,749 s | 72,1 | 5,619 s | 6,424 s |
| Lang Kontrolle | 2.655,1 | 48,232 s | 69,6 | 10,322 s | 58,610 s |
| Lang Beobachtung | 2.632,9 | 48,654 s | 65,5 | 10,957 s | 59,654 s |

Kurz jeweils 405 Ausgaben, lang jeweils 718. Alle vier Anfragen endeten mit `stop` und 32/32 korrekten Feldern. Die Beobachtungen dauerten im Decode 3,57 % bzw. 6,15 % länger. Das sind Einzelpaare in fester Reihenfolge. Die [Serienauswertung](bench89.py) lässt daraus keinen Variantenvergleich zu. Die lange Kontrolle liegt nahe G87 mit 69,8–69,9 Token/s. Die 128.000 Eingabetokens wurden frisch berechnet. Der [lange Studio-Test](probe70.py) fordert den RAM-Cache ausdrücklich mit 0 MiB an, beide Berichte bestätigen dies. Beim Kurzlauf sind es 2.048 MiB. Der separate Cachetest ist eine andere Last.

**Zeitbudget.** Im langen Kontrolllauf beansprucht der frische Prefill 48,209 von 58,610 s Clientzeit (82,25 %). Für 100 Token/s müssten beim Decode der 718 Tokens rund 3,142 s entfallen, für 130 rund 4,799 s. 292 Zielschritte mit 426 Übernahmen aus 557 Vorschlägen liefern 2,46 Ausgaben je Schritt bei 35,35 ms je Schritt. Selbst 849 Ausgaben bei derselben Arbeit ergäben nur 82,25 Token/s. Das ist eine Grenzrechnung, keine Vorhersage. Der größte Zeitgewinn für wiederkehrende lange Anfragen liegt daher im Vermeiden einer erneuten Berechnung.

### Was G89 bei der GPU-Messung geklärt hat

| Profil | Zugeordnet | Gültig | Nativ ungültig | Zusätzlich verworfen | Fehlende Marker |
|---|---:|---:|---:|---:|---:|
| Kurz | 168/168 | 66 | 98 | 4 | 0 |
| Lang | 292/292 | 201 | 78 | 13 | 0 |

Die in G88 ungeklärten 9 bzw. 19 Ereignislücken traten hier nicht auf. Die äußeren Intervalle für Rumpf und Kopf summieren sich kurz auf 4.315,206 und 617,945 ms, lang auf 8.550,098 und 1.084,327 ms. Damit entfallen im langen Profil rund 78 % des Decodeintervalls auf den Rumpf. Diese vollständigen äußeren Zeiten bleiben von der unvollständigen Blockstichprobe getrennt.

Bei 94 kurzen und 60 langen Ausschlüssen war `missing_embed` der erste Fehler. Weitere erste Fehler über beide Profile sind `main_wait_gt_block` (12), `missing_read` (11), `missing_tail` (5), `missing_latent` (3), `side_gt_fork` (3), `read_fork_tail_gt_block` (3) und `experts_gt_side` (2). Der [Parser](gpu88parse.py) hält je Ausschluss den ersten Befund fest. Die 267 gültigen von 460 Profilen sind keine nachgewiesen repräsentative Stichprobe.

Der [G89-Patch](native89/apply.py) ändert die Intervallbildung. Im [ursprünglichen Messpfad](native88/gpu.py) wird die Eingabeprojektion weiterhin direkt aus `total[0]` und `EmbedEnd` gemessen. Eine fehlende Markierung, ein fehlendes Ereignis oder ein ungültiger Zeitwert können zum selben Befund führen. Null ist ein zulässiger Messwert. Als Erstes die Lebensdauer bis zum Auslesen, einen möglichen erneuten Aufruf ohne Messung, die Rohwertklasse und die Zeitordnung getrennt prüfen. Keine gelockerte Plausibilitätsprüfung und keine Hochrechnung auf alle Schichten.

### Wörterbuch und MTP im langen Kontrolllauf

| Quelle | Schritte mit Vorschlag | Angenommen | Ausgaben | Rundenzeit je Ausgabe |
|---|---:|---:|---:|---:|
| MTP | 209 | 291/367 | 500 | 14,61 ms |
| Trefferlänge 8–11 | 26 | 58/78 | 84 | 10,95 ms |
| Trefferlänge 12–15 | 14 | 7/42 | 21 | 24,01 ms |
| Trefferlänge 16–32 | 10 | 70/70 | 80 | 5,43 ms |

33 weitere Schritte ohne Vorschlag schließen die Bilanz auf 718 Ausgaben. In den Profilen scheiterten bei 12–15 schon 4/5 bzw. 9/14 Kopien an der ersten Position. Die [G89-Diagnose](lab99/policy/README.md) nennt in beiden Fällen zuerst `lookup`, dann `worth` und `next3`. Die Kontrollläufe führten diese Versuche nicht aus. Lang waren 66 von 69 bezahlten, verworfenen Folgezeilen auswertbar. Ihre mittlere Überlappung betrug 13,89 %. Jenseits der dritten MTP-Tiefe wurde eine von sieben berechneten Zeilen übernommen. Längere gute Wörterbuchtreffer schützen. Breiten und Quellen nur auf vergleichbaren Aufgaben gegeneinander entscheiden.

## Zwei Chats mit 2.048 MiB

[Cacheversuch](lab99/cache/README.md) mit einem Slot. Alle zwölf Anfragen korrekt, alle vier Rückkehrantworten laut Bericht identisch zur jeweiligen Neuberechnung einschließlich Tokenlänge. Die vier Rückkehrbefunde und Zeitdifferenzen wurden aus den Einzelzeilen nachgerechnet. `no_pair_reuse_128k` ist der [vorgesehene Abschluss mit Code 2](continuation88.py). Kein Modellabbruch und keine Freigabe.

| Verlauf | Aus RAM wiederverwendet | Frisch | Erstes Token bei Rückkehr | Bei Neuberechnung |
|---|---:|---:|---:|---:|
| 65.528 A | 65.528 | 18 | 0,608 s | 24,537 s |
| 65.528 B | 65.528 | 18 | 0,317 s | 24,447 s |
| 128.000 A | 0 | 128.018 | 53,534 s | 54,601 s |
| 128.000 B | 0 | 128.018 | 54,456 s | 55,170 s |

Bei 65.528 wurden pro Verlauf 787.596.096 Byte aus dem RAM restauriert. 14,23 und 11,36 ms reine Wiederherstellung sind nur ein Teil der Wartezeit. Beide langen Rückfragen melden `no_compatible_boundary`, 29 gemeinsame Positionen und keinen passenden Checkpoint. Der gesamte Versuch meldet 58 Captures. Das ist kein Beleg für eine volle 128er-Tabelle. Die beobachteten Fehltreffer passen zur bereits berechneten Kapazitätsgrenze. Die genaue Reihenfolge der Verdrängung ist nicht protokolliert.

**Anhaltspunkt für Dauerlast.** Über die sechs aufeinanderfolgenden langen Berechnungen sinkt der Prefill von 2.586,7 über 2.465,2, 2.419,9, 2.376,3 und 2.371,0 auf 2.346,6 Token/s. Aufgabenreihenfolge, Wiederholungen und Cachearbeit sind vermischt. Eine Drosselung ist daraus nicht ableitbar.

**Plus-Stufe offen.** Der vorbereitete Pool entsprach 28.980 Seiten. Shared maximal 2.109 MiB, freier RAM mindestens 12.989 MiB. Für den Plus-Test vor dem Start mindestens 15.872 MiB freien RAM und freien Commit sowie die separate GPU-Reserve verlangen. Die Momentaufnahme vor dem 2-GiB-Test lag beim RAM nur rund 499 MiB über diesem Plus-Grenzwert. Unter der konservativen Annahme voller zusätzlicher Shared-Anrechnung blieben rund 172 MiB bis zur 4.096-MiB-Grenze. Messstarter und Abbruchregeln unverändert lassen. Bei einem Stopp den Bericht sichern. Der Standard bleibt bei 2 GiB.

## Gufo und die beiden Update-Stände

Die [native Basis](https://github.com/gufo-org/gufo/tree/4da5cd873eee8af0baa9ff267770fa9ea1119518) und die G89-Anpassungen sind vom aktuellen Gufo-Hauptzweig zu unterscheiden. Die folgenden Punkte sind Prüfaufträge, keine in dieser Runde eingebauten Änderungen.

| Bedingung | Primärquelle | Bedeutung für Nano |
|---|---|---|
| Eintragstabelle voll | [Gufo #2796](https://github.com/gufo-org/gufo/pull/2796), [Merge 02.01., 12:07 MEZ](https://github.com/gufo-org/gufo/commit/9e6b3387c146ea6dcc7f75eb882c990a16880877) | Eine optionale Sicherung soll möglichst eine ältere, abgedeckte Fortsetzung statt der letzten ungesicherten Kopie eines länger ruhenden Chats verdrängen. Keine allgemeine Garantie. Disk-Kopie, geschützte Einträge, aktive Verzweigungen und fehlender Ersatz beeinflussen die Entscheidung. |
| Speicher nach Druck wieder verfügbar | [Gufo #2755](https://github.com/gufo-org/gufo/pull/2755), übernommen | Zurückgegebene Seiten für nötige Sicherungen wieder zulassen, ohne sie doppelt zu zählen. Das betrifft den von G89 ebenfalls geänderten Ressourcenpfad. Speicherreserve, Vorbelegung und Fragmentierung separat prüfen. |
| Speicherdruck während Leerlauf | [Gufo #2756](https://github.com/gufo-org/gufo/pull/2756), übernommen | Nicht genutzte hintere KV-Seiten zuerst freigeben, geliehene und noch benutzte Bereiche schützen, unmittelbares Wiederauffüllen verhindern. |
| Live-Zustand vorhanden, stabile Rückfallkopie fehlt | [Gufo #2757](https://github.com/gufo-org/gufo/pull/2757), übernommen | Exakt passenden Live-Zustand nutzbar halten, ohne eine nicht gesicherte stabile Grenze zu behaupten. Hilft allein bei bereits verdrängtem Live-Zustand nicht. |

[Gufo-CI zu #2796](https://github.com/gufo-org/gufo/pull/2796#issuecomment-8303915851) bestätigt für Nano MTP 17 Standard-, zwei Einzelsitzungs- und einen Cache-Druck-Test. Die häufig zitierte Latenz von 12,8 auf 0,57 s stammt vom ersten PR-Stand mit DeepSeek, vier Sitzungen und etwa 19,6k Eingabetokens. In den Zufallstests nahm die Wiederverwendung leicht ab. Keine Prognose für unseren Windows-Slot.

**Schlüsselunterscheidung.** Die [bisherige Entscheidung](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/runtime/cache/retention.cpp#L643-L681) unterscheidet Tabellen- und Bytegrenze. Die Tabelle hat bis zu 128 Einträge. Für zwei eigenständige 128.000er-Präfixe ohne geteilte Seiten sind laut [Hostnachweis](lab99/cache/README.md) mindestens 46.060 Seiten erforderlich. 2.048 MiB liefern 28.980, 4.096 MiB 58.018. Bei 65.528 werden nur 24.100 benötigt. Die kleine Stufe kann beide langen Präfixe nicht gleichzeitig vollständig in getrennten RAM-Checkpoints halten. Die größere bietet rechnerisch Platz. Ob die Engine beide erhält und wiederfindet, muss sie zeigen. Der 48,59-s-Rückweg in G88 belegt keine volle Eintragstabelle.

**Drei getrennte Gegenproben.** Vorhandene G89-Paare A/B/A/B nach tatsächlicher voller Präfixlänge und echtem RAM-Restore bewerten. Zusätzlich für später eine längere Folge ruhender und aktiver Chats bis zur belegten Tabellengrenze planen. Als dritten Fall den Rücksprung nach einer großen Tool-Ausgabe im gleichen Chat prüfen. [WarpGrid #503](https://github.com/cglab-public/warpgrid/pull/503) liefert dafür den Testablauf. Dessen Ergebnis stammt von Muse, RTX PRO 6000 und 16 Clients. Größere Blöcke erhöhten dort auch Speicherbedarf und maximale Streamingpause. Die Blockgröße bleibt hier unverändert.

## Weitere Prioritäten

- [Studie zu spekulativer Verifikation, Abschnitt 4.2](https://arxiv.org/html/2612.47734v1). Bei Qwen3.6-35B-A3B mit MTP und allen Gewichten auf der GPU stieg beim Wechsel von vier auf acht Prüfpositionen die Ausbeute von 3,06 auf 4,06. Die Kosten stiegen von 2,26 auf 3,31 normale Schritte. Der Beschleunigungsfaktor sank um rund 10 %. Für Nano die Gesamtzeit je Ausgabe einschließlich verworfener Arbeit über kontrollierte Breiten vergleichen.
- [Gufo #2784](https://github.com/gufo-org/gufo/pull/2784), offen. Zweistufige 1-Bit-Vorauswahl mit gemeinsam genutzter Matrix, laut Autor 49 MiB weniger. Ein Nutzer, 2.048 Eingabetokens, 101,08 → 101,21 Token/s. Die [Prüfung der Kandidatenverluste](../../docs/review/warpgrid486/README.md) hat Vorrang. [WarpGrid #517](https://github.com/cglab-public/warpgrid/pull/517), offen, erst bei nachgewiesenem Aufwand für große CPU-Verteilungen prüfen. Bei den 151 Vorschlagsrunden hier waren 448/448 Zielzeilen gelistet und wiederverwendet, ohne Überlauf.
- [Gufo #2750](https://github.com/gufo-org/gufo/pull/2750) stellt bei aufgebrauchtem Reasoning-Budget während einer breiten Qwen-Kopie auf volle Zielzeilen um. Diesen Abbruchfall getrennt prüfen. [#2785](https://github.com/gufo-org/gufo/pull/2785) betrifft Qwen-MTP, [#2789](https://github.com/gufo-org/gufo/pull/2789) lange Kopien mit Qwen-DFlash2 über Prefill. Beide offen. Keine direkte Nano-Freigabe.

Weitere Berichte anhand der Laufkennungen nur einmal zählen. Die Alltagsmessung ohne Schrittzähler und die größere Cache-Stufe bleiben offen.
