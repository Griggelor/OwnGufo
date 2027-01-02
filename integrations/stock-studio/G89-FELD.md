# G89 · Nano auf der Radeon 8060S

02.01.2027 · [Roadmap](ROADMAP.md) · [Backlog](BACKLOG.md) · [Paket und Messverfahren](G89.md)

**Zwischenstand.** Ein einzelner kurzer Kontrolllauf hat bestanden. Es liegen hier noch kein zugehöriges GPU-Profil, kein Langpaar und keine G89-Messung mit zwei Verläufen vor. Nano 95B bleibt Hauptmodell. Muse bleibt zurückgestellt. Produktstand, Build und Standardwerte bleiben unverändert.

## Was bisher gemessen wurde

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

Weitere Messungen werden je Lauf nur einmal gezählt. Das nächste zu prüfende Paar besteht aus Kontrolle und Beobachtung derselben Serie. GPU-Abdeckung, Antwortqualität, aktive Pfade und Profilkosten bleiben getrennte Aussagen.
