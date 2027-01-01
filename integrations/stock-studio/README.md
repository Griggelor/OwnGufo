# OwnGufo G89 für Unsloth Studio

**Installation.** Das vollständige ZIP frisch entpacken. Im Hauptordner bleiben `manifest.json`, `Adapter`, `gufo` und die neun Laborordner zusammen. In Studio den Ordner `Adapter` wählen. Beide Starter zeigen `Gufo Studio G88, package G89` und `OwnGufo-G88-4da5cd87`. G88 bezeichnet das Protokoll. Die tatsächliche Paketversion steht in `manifest.json` unter `package_version`. Die neue Engine hat eigene Prüfsummen und einen eigenen Binärmarker. Keine Dateien aus früheren Paketen beimischen.

## Erste Messung auf der 8060S

1. Modelle entladen und laufende Server beenden. Im Ordner `Adapter` mit **`Nano-G89.cmd`** beginnen. Den ersten Split des unterstützten Nano mit MTP und BF16-Bildprojektor wählen. Pro Serie liest die Prüfung die vier Dateien einmal vollständig für den Inhaltsabgleich. Zwei Modellstarts mit je 65 Sekunden Leerlauf folgen. Der erste erfasst Schrittzähler, der zweite zusätzlich GPU-Zeiten und Verteilungen.
2. Nur nach `PASS` mit **`Nano-G89-Lang.cmd`** fortsetzen. Dieser Lauf zählt 128.000 frische Eingabepositionen bei 131.072 Kontextplätzen. Er kann höchstens 2.048 Tokens ausgeben. Beide Läufe müssen alle 32 Felder richtig beantworten.
3. Jeweils den Sammelbericht `Nano-G89-survey-Kurz-*.json` bzw. `Nano-G89-survey-Lang-*.json` aufheben. `PARTIAL` ist eine unvollständige GPU-Diagnose mit geprüftem Modellergebnis. Bei `PARTIAL`, `FAIL` oder Abbruch zunächst den Bericht auswerten. Keinen weiteren Lasttest starten. Falls der Sammelbericht unvollständig ist, auch den letzten Einzelbericht aufheben. Keine Rohlogs nötig.

## Gezielte weitere Tests

| Starter | Zweck |
|---|---|
| `Nano-Alltag-G89.cmd` | Ein kurzer Studio-Test ohne Schrittprotokoll und ohne zusätzliches GPU-Profil. Der Treiber, die Schrittbreiten und verdeckte Ausgaben sind damit nicht als identisch bewiesen. |
| `Nano-Analyse-G89.cmd` | Einen Studio-Einzelbericht mit `trial88=observe` auswählen oder auf den Starter ziehen. Untersucht Kopierlängen und verworfene MTP-Zeilen lokal. Keine automatische Umschaltung. |
| `Nano-Cache-G89.cmd` | Zwei getrennte Verläufe bei 65.528 und 128.000 Positionen je Chat. 2.048 MiB Host-Cache, zwölf Anfragen inklusive Neuberechnungen. |
| `Nano-Cache-G89-Plus.cmd` | Nur nach ordentlichem Ende des vorigen Cachetests und stabiler Speichermessung. Gleicher Test mit 4.096 MiB. Bei knapper Reserve auslassen. |
| `Nano-Vergleich-G89.cmd` | Optionaler kurzer Streuungs- und Profilvergleich in einem Prozess. 16 Starts mit je 65 Sekunden Leerlauf. Die zusätzliche Messung kann die Laufzeit erhöhen. |

`Nano-G89-Cache-*.json` enthält die Wiederverwendung je Rückkehr. Code 2 wegen `no_pair_reuse_128k` im Standardtest bezeichnet eine abgeschlossene Gegenprobe ohne zwei vollständige Treffer. Nur hier ist nach Kontrolle der Reserven der Plus-Versuch sinnvoll. Ein Speicherstopp beendet die Reihe. Vor Plus müssen RAM und Commit jeweils mindestens 15.872 MiB frei haben. Die Grenzen für Shared und dessen Zuwachs bleiben bei 4.096 und 512 MiB. Die 4.096 MiB Cache bezeichnen das Budget für den Hostspeicher, keine zusätzliche GPU-Speicherfreigabe.

Nano bleibt bei einer Sitzung, StrictVRAM und MTP. Die Auswahl der Experten-Lesevarianten, der neue Wörterbuchversuch und geänderte MTP-Tiefen bleiben aus. [G89 mit Versuchsplan und Referenzen](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/G89.md).

## Weiterhin verfügbare G88-Werkzeuge

Die bisherigen Starter laufen gegen die neue Engine. Einzelne Dateinamen und Ereignisse tragen weiterhin die Protokollversion. Die ursprüngliche G88-Engine gehört ausschließlich in ihren eigenen Ordner.

### Weitere Versuche nach Bedarf

| Starter in `Adapter` | Aussage und Grenzen |
|---|---|
| `Nano-Log.cmd` | Vorhandenes lokales Gufo-Log ablegen oder Pfad eingeben. Trennt Kontextfehler, vollständige Anfragen und warme Fortsetzungen. Die zeitliche Nachbarschaft belegt keine gemeinsame Nutzeraktion. |
| `Nano-Aufgaben.cmd` | Vier neue synthetische Anfragen an ein bereits lokal geladenes Nano über IPv4-Loopback ohne Anmeldung. Vergleicht Kopie, JSON, Programmtext und deutsche Rechensätze. Der Client führt keinen Antwortcode aus. Bei abweichendem Format wird die Aufgabe als Abweichung gewertet. |
| `Nano-G88-Streuung.cmd` | Acht lange Starts, identische Kontrolle in ABBA- und BAAB-Reihenfolge. Vor der Serie werden Modellteile, MTP und Projektor lokal vollständig gelesen und gehasht. |
| `Nano-G88-Vergleich.cmd` | Zwei profilierte Nachweise und acht lange Messläufe mit und ohne geänderte residente Expertendatenzugriffe. Der Profilanteil bleibt außerhalb der vier Vergleichspaare. |
| `Nano-G88-Auswertung.cmd` | Erst Streuung, dann Vergleich als Sammelbericht wählen. Vergleicht vollständige Sitzungen mit gleichem Treiber, Energieprofil, Arbeitsumfang und identischen Gewichten. Ein Wiederholungskandidat liegt nur vor, falls alle vier Paare sowohl beim Decode als auch beim Client die größte beobachtete Kontrollabweichung übertreffen. Eine automatische Freigabe ist ausgeschlossen. |
| `Qwen4-Sprache.cmd` | Optional für Q4 und Q8. Vier feste deutsche Aufgaben jeweils greedy und mit Sampling. Prüft die Revisionen lokal. Zählt Han-Zeichen im sichtbaren Text und im separat gelieferten Reasoning getrennt. |
| `Qwen4-Q8-Lang.cmd` | Nur nach kurzer Probe. Q8 Dynamic 3.5, DFlash2 und BF16-Projektor. Langer Text, separater Bildchat, Folgefrage und erneuter Start. Bei unzureichendem Speicher bleibt die Schutzfunktion aktiv. |

### Technische Steuerung

Kurze Serie beispielsweise im Ordner `Adapter` mit `runtime\python.exe -I -B -u runtime\probe70.py --lab88 noise` starten. Für langen Kontext `--long-context` ergänzen. `observe` ist ein einzelner Profilstart. `overhead` misst den zusätzlichen Profilaufwand. `mx`, `values`, `scales`, `single`, `group` und `pairs` trennen die Lesezugriffe. `head` fordert die frühere Dreierprojektion an. `worth`, `next1`, `next2`, `next3` und `lookup` verändern die Entscheidungsfolge und werden separat ausgewiesen. Für manuelle Studio-Versuche `--nano-trial88` mit genau einem Arm verwenden und den Schalter danach entfernen. Weitere Versuche dürfen nicht kombiniert werden.

Alle Feldserien behalten die bisherigen Schrittzähler. Nur das zusätzliche HIP-Profil wird bei den acht Zeitläufen des Variantenvergleichs abgeschaltet. `--nano-trace` und die älteren Profiltests erfassen in G88 auch die Wörterbuchsuche. Die optionale Einstellung `--image-survey88` zählt innerhalb einer Anfrage identische eingebettete Bild-URIs, begrenzt auf 64 Bilder. Sie spart keine Projektion ein und speichert keine Bilddaten. Schalter zum Zurücksetzen entfernen und Studio neu starten.

[Details, Regressionstests und Grenzen](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/G88.md)

## Bisherige Nano-Prüfungen

| Starter | Prüfung | Umfang |
|---|---|---|
| `Nano-Head.cmd` | Derselbe volle Q8-Kopf mit drei Eingaben, zunächst vier und dann drei Rechenplätze im Wechsel. Vergleich aller 786.432 Logits je Start. Kein Modell. | Ein Test mit fünf ABBA-Gruppen |
| `Nano-Studio.cmd` | Standardpfad mit Profilierung. 32 Zahlen, MTP und getrennte GPU-Zeiten | Ein Start |
| `Nano-Studio-Lang.cmd` | Standardpfad bei genau 128.000 frischen Eingabepositionen | Ein Start |
| `Nano-Labor.cmd` | Kurztests für Standard, volle Einzelzeile, Dreierkopf, MTP, Wörterbuch und Kombination. Modell einmal auswählen. | Sechs Starts |
| `Nano-Labor-Lang.cmd` | Standard und Kombination mit jeweils frischer langer Eingabe | Zwei Starts |
| `Nano-Referenz.cmd` | Gleiche synthetische Kurz- oder Langaufgabe an ein bereits lokal geladenes Nano in Lemonade | Eine Anfrage nach Bestätigung |

Jeder Modellstart mit Studio oder Labor enthält 65 Sekunden Leerlauf. Für den Langlauf zunächst den kurzen Test bestehen. Der Sammelbericht `Nano-G88-Labor-*.json` enthält die Einzelläufe und unter `evidence` die beobachteten Entscheidungen. Ein Abbruch erhält die vorherigen Ergebnisse. `pass` bestätigt Antworten und Messdaten. Eine Variante kann dabei ohne passenden Einsatzfall geblieben sein. Bei `three_row_submitted=3` hat die Engine den Dreierkopf eingereicht. `mtp_kept` zählt zusätzlich zur Verifikation zugelassene erste Vorschläge. `lookup_trained` zählt abgeschlossene Zeitvergleiche. `same_measured_work` prüft die beobachtete Arbeit gegenüber dem ersten Lauf. Verdeckte Tokenfolgen können auseinanderlaufen.

**Normaler Studio-Betrieb.** Bei Nano MTP mit StrictVRAM ist der bereits abgeschlossene Wartevorgang einmal wiederverwendbar. In geeigneten Schritten ohne Entwurf wird die Min-p-Auswahl direkt aus der vollständigen Kandidatenliste gezogen. Bei Überlauf bleibt die volle Zeile verfügbar. Kein zusätzlicher Schalter erforderlich. `--nano-trace` ergänzt Zähler und GPU-Ereignisse. Profilierung kann Laufzeit kosten.

**Versuche in Studio.** Nur bei Bedarf `--nano-trial87 head`, `--nano-trial87 mtp`, `--nano-trial87 lookup` oder `--nano-trial87 combined` setzen. Der Dreierkopf berechnet weiterhin den ganzen Wortschatz. Die MTP- und Wörterbuchvarianten können die konkrete Antwort bei gleichem Seed verändern. `dense` erzwingt die volle Einzelzeile. `profile` aktiviert nur die Messung. Ohne Schalter bleiben alle drei Experimente aus. Für den Vergleich mit einem anderen Server keine Versuchsvariante einschalten.

**Lemonade vergleichen.** Erst den passenden G88-Einzelbericht aus Nano-Studio oder Nano-Studio-Lang erzeugen. Danach OwnGufo beenden, denselben Nano mit Gufo 0.46 und MTP lokal in Lemonade laden, Cache leeren und den Bericht in `Nano-Referenz.cmd` auswählen. Port, API-Pfad und lokale Modell-ID kontrollieren. Der Client erzeugt die synthetische Aufgabe erneut und prüft ihre Prüfsumme. Er überträgt keine Chats aus dem Bericht. [Auswertung und Grenzen](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/lab96/references/COMPARE.md).

## Einrichtung und weitere Prüfungen

**Qwen4 einrichten.** In Studio K- und V-Cache auf Auto zurücksetzen, eine Sitzung, `--strict-vram`. Für Q4 und Q8 mit DFlash2 und BF16-Bildprojektor zunächst 131072 wählen. G88 lässt 8192 bis 262144 bei bestandener Speicherprüfung zu. Q4 mit MTP bleibt auf 131072 begrenzt. Q8 benötigt DFlash2. Für Q8 den ersten Teil `Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf` wählen. Daneben gehören Teil 2 sowie in den Modellordner `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` und `mmproj-BF16.gguf`. Der Q8_0-Drafter ist kein Q8-Hauptmodell.

**Bei unerwarteten Schriftzeichen** mit `Adapter\Qwen4-Modellcheck.cmd` einmal die Dateien prüfen. Die lokale SHA-256-Prüfung liest auch Teil 2, Drafter und Projektor. Revision `400b9113d44d` ist die ältere Fassung. `b068eeccbecf` bezeichnet Dynamic 3.5. Beide haben identische Dateinamen. Bei einem Vergleich jeweils einen eigenen Ordner verwenden. Die neue Q8-Fassung verwendet einen BF16-Zielkopf und eine separate Q8-Kopie für DFlash2. In der lokalen Diagnose bestätigt `studio85.qwen_bf16_draft_q8` die Anbindung. Die Ausgabe wird nicht nach Schriftzeichen gefiltert.

**Nano zuerst testen.** Modelle entladen, laufende Server beenden, `Adapter\Nano-Studio.cmd` starten und Teil 1 von Nano UD-Q4_K_XL wählen. Ein kurzer Lauf im 8192er Kontext prüft 32 Zahlen, MTP und den kompakten Pfad. Er verwendet Temperatur 1, Top-k 0, Top-p 1, Min-p 0,01, Präsenzstrafe 1 und hohen Denkaufwand ohne festes Denkbudget. Der Test endet mit 65 Sekunden Leerlauf. Bericht `Nano-G88-Studio-*.json`. `native85.compact` und `native85.full` sind einmalige Prozessmeldungen. Beide können gemeinsam auftreten. Aus ihnen lässt sich keine Trefferquote ablesen. Ein Fehler bei den Zahlen kann auch eine falsche Modellantwort sein. Für den Vergleich bei Temperatur 0 bleibt die Greedy-Serie bestehen.

**Nano mit langem Kontext.** Nach erfolgreichem Kurztest `Adapter\Nano-Studio-Lang.cmd` starten. Ein frischer Modellstart zählt die synthetische Eingabe auf genau 128.000 Positionen im Kontext von 131.072. Bis zu 2.048 Ausgabetokens einschließlich Denken. Dieselben 32 Zahlen werden über das lange Dokument verteilt und müssen in umgekehrter Feldreihenfolge stimmen. Die Eingabe wird bei der Kalibrierung nur gezählt. Der Test verlangt eine frische Berechnung ohne Cachetreffer und prüft nach der Antwort 65 Sekunden Leerlauf. Bericht `Nano-G88-Studio-Lang-*.json`. Bei einem Abbruch nach unvollständiger Ausgabe keine Geschwindigkeit ableiten.

**G88 messen.** `native87` erfasst abgeschlossene Schritte einschließlich der Schritte ohne Vorschlag. `timing87` enthält die Anzahl bezahlter MTP-Schritte ohne Vorschlag (`paid_zero`), deren Entwurfszeit und die mittleren GPU-Zeiten für Modell und Ausgabeprojektion je Quelle und Zeilenzahl. Die Zeitwerte überlappen sich. Die bisherige Aufschlüsselung bleibt erhalten.  `native86.total` zählt die protokollierten Einzelverifikationen. `reuse` zählt Zeilen, `reused_passes` die dadurch vermiedenen separaten Argmax-Aufrufe. `overflow` zählt Listen mit mehr als 1.024 Kandidaten. `compact` und `full` zählen tatsächlich geprüfte Entwürfe. Die separaten `bonus_compact` und `bonus_full` enthalten auch Zielziehungen ohne vorherigen Entwurf. Nach einer Ablehnung können berechnete Zeilen unbenutzt bleiben. `native86.sources` trennt MTP, Wörterbuch und Baumverfahren. `launch_top32` und `launch_top8` markieren den ersten Start der jeweiligen MTP-Auswahl. Sie sind keine Zeitmessung.

**Optionaler Kontrolllauf.** `Adapter\Nano-Verifikation.cmd` startet den kurzen Test viermal mit jeweils neuem Prozess und 65 Sekunden Leerlauf. Vorher alle Modelle entladen. Die äußeren Läufe erzwingen die zusätzliche Argmax-Abfrage, die inneren verwenden geeignete Kandidatenlisten erneut. Alle vier nutzen dieselbe G88-Engine und dieselben Samplereinstellungen. Der Bericht `Nano-G88-Verifikation-*.json` vergleicht je zwei benachbarte Starts. Positive Prozente bedeuten weniger Zeit. Bei wechselnder Last, fehlender Aktivierung oder unbekanntem Energieprofil entfällt der Vergleich. Die Hostzeit der Verifikation enthält GPU-Wartezeit und ist Teil der Decodezeit.

**Neue Messwerte.** In der Serie zeigt `native84` geänderte Planerentscheidungen und längere bestätigungspflichtige Kopiervorschläge. `filter80.reads84` zählt Längenabfragen, `selective84` teilweise nachberechnete Gruppen und `retained84` erhaltene Zeilen. Die lokale Logdiagnose führt unter `studio84` wiederverwendete und native Kontrollabfragen, sonstige Tokenizer-Antworten und Gründe für den normalen Bildversand. `vram_checkpoint84` ist eine Modellrechnung. Die Engine legt weiterhin keine zusätzlichen Checkpoints im VRAM an.

**Nano prüfen.** Bei entladenen anderen Modellen `Adapter\Nano-Serie.cmd` mit identischem Modell wie G85. Sie beginnt mit Nano-Plus. Die Serie arbeitet mit Temperatur 0. Für die zusätzliche Sampling-Prüfung in Studio eine frische Textanfrage mit Temperatur 0,6, Top-k 20, Top-p 0,95 und Presence Penalty 1,5 senden. Dazu keine Grammatik, Logprobs oder feste Denktokengrenze setzen. Das verändert keine Voreinstellungen.

**Pfadnachweis.** Die lokale Diagnose des Logs zeigt unter `native83` die beobachteten Wege. `draft_single` und `draft_batch` bezeichnen Einzel- und Gruppenentwürfe. `lookup_far` bedeutet Kopiervorschlag jenseits der alten 16k-Grenze. `penalty_compact` und `penalty_full` zeigen die kompakte Auswahl und den Rückfall bei unzureichendem Nachweis. Beide können im selben Lauf auftreten. Die Meldungen zählen weder Treffer noch akzeptierte Tokens. Ein fehlender Marker erlaubt keine Aussage über Geschwindigkeit oder Qualität.

**Qwen4 prüfen.** Mit `--strict-vram` Qwen4 Q4 oder Q8 mit BF16-Bildprojektor und DFlash2 in einer Sitzung. Zuerst eine kurze Anfrage, dann den bisherigen Bildchat, bei unauffälligen Speichermessungen eine Folgefrage und einmal neu laden. Den strikten Test bei 131.072 Kontextplätzen getrennt vom historischen automatischen Profil halten. Bei Speicherstopp oder Exit 82 abbrechen. Die lokale Diagnose zeigt unter `native82` gemeldete Bildgruppen, N-Gramm-Treffer, vollständige DFlash2-Fenster und Registrierungsfehler. Ein fehlender Abschnitt ist kein Nullwert.

**Optionaler Qwen4-Vergleich.** Modelle entladen, andere Server schließen und auf der Radeon 8060S `Adapter\Qwen4-Kernel.cmd` starten. Erst `ja` startet den GPU-Test mit sechs künstlichen Q8_0-Projektionen. Er vergleicht den G83-Registerpfad mit einer Variante mit gemeinsamem Speicher pro Block. Beide müssen dieselben Ergebnisse wie eine CPU-Referenz liefern. Der Bericht misst nur diese Projektionen. Der Server übernimmt weder das Ergebnis noch die experimentelle Variante automatisch.

**Optionaler Pfadtest.** Bei entladenen Modellen und geschlossenen Servern auf der 8060S `Adapter\Pfade-Test.cmd` starten. Nur `ja` startet den separaten HIP-Prozess. Er prüft synthetische Zeilen, das Übernehmen bestätigter Ringbereiche und einen 2-MiB-Transfer. Der Bericht `Adapter\OwnGufo-G88-Paths90-*.json` unterscheidet Erfolg, abgelehnte Registrierung und Fehler. Bei `denied` fehlt der Transfernachweis. Dieser Test aktiviert weder GPU-residente N-Gramm-Tabellen noch NPU- oder DFlash2-Vorberechnung im Server.

**Optionaler VRAM-Test.** Alle Modelle entladen, laufende Server beenden und auf der Radeon 8060S `Adapter\VRAM-Test.cmd` starten. Nur `ja` führt die GPU-Berechnungen aus. Der Test startet kein Modell. Er nutzt vorübergehend bis zu 5,12 GiB Testpuffer und verlangt vorab mindestens 10 GiB freien GPU-Spielraum sowie mindestens je 9 GiB freien RAM und Commit. Er prüft die Sicherung synthetischer Nano- und Qwen4-Zeilen, das Wiederherstellen eines älteren Präfixes und die Erkennung eines Kopierfehlers. Der Bericht `Adapter\OwnGufo-G88-VRAM88-*.json` enthält Zeitmessungen, Speicherzähler und Prüfergebnisse. Bei Abbruch bitte den Grund und den Bericht aufbewahren. Die Speichergrenzen gelten unverändert. Dieses Experiment aktiviert keine Checkpoints im Server. Auch bei Erfolg bleiben Speicherresidenz und Antwortqualität im echten Modell offen.

**Qwen4 und lange Bildchats.** Bei der enthaltenen G88-Engine schaltet der Adapter für Qwen4 Q4 und Q8 die zusätzlichen RAM-Checkpoints ab. Das gilt auch bei einer positiven Studio-Obergrenze. Im Log müssen `event=qwen_budget82`, `checkpoint_bytes=off` und vom nativen Cache `ram_cache=off` erscheinen. Laufende Sitzung, Kontext und Drafter bleiben erhalten. Bei einem Chatwechsel kann der Prefill länger dauern. Der Windows-Wächter stoppt weiterhin ab 4.096 MiB Shared. Keine automatische Kontextkürzung. Der Qwen4-Start mit 262.112 Positionen läuft im bisherigen automatischen Platzierungsmodus. Die gesonderte N-Gramm-Tabelle kann dateibasiert bleiben. [Feldbefund und Nachtest](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/G82R1.md).

Windows x64, ein lokaler Modellprozess und eine Sitzung. Im Vollpaket liegen **Adapter**, **gufo**, **reference**, **lab82**, **lab83**, **lab84**, **lab85**, **lab86**, **lab88**, **lab90**, **lab92** und **lab96** nebeneinander. Das Manifest und alle zwölf Ordner zusammen lassen. Studio bleibt unverändert. [Projekt und aktuelle Abnahme](https://github.com/Griggelor/OwnGufo/blob/studio/START_HERE.md).

**Flash Next nach dem Systemstillstand auf der betroffenen 8060S weiter pausieren.** G88 stoppt dieses Profil vor beiden Modellstarts. Die Diagnose ohne Modellstart steht unten. Die Sperre gilt für den Adapter, direkte Aufrufe von gufo.exe sind davon unabhängig. `inventory_complete=1` bestätigt den geprüften Dateiaufbau. Das ist keine GPU-Freigabe. Die Summen für unterschiedliche Puffergrößen oder Speicherpfade sind Alternativen.

**[G82](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/G82.md) passt die RAM-Checkpoints von Nano an den freien Arbeitsspeicher und Commit an.** Die Grenze des Wächters bleibt bei 8.192 MiB. `--memory-plan` zeigt die Obergrenze ohne Gerätezugriff. `--memory-check` zeigt die aktuelle Auswahl ohne Modellstart. Bei knappen Reserven kann `selected_mib=0` erscheinen. Die Engine verarbeitet weiterhin den angeforderten Kontext. Wiederholte Anfragen können mehr Prefill benötigen. Auch Vorgaben unter 44 MiB deaktivieren die Checkpoints.

Für den Bildtest Vision eingeschaltet lassen. `--no-mmproj-auto` ohne explizites `--mmproj` startet Nano in Studio mit `vision=off`. Bildanfragen liefern dann `vision_disabled`. Mit automatischer Auswahl oder explizitem Projektor gelten die bisherigen BF16-Prüfungen.

Bei einem Abbruch zuerst die letzte `memory_summary` und `host82` aus `Adapter/diagnose.py` prüfen. `counter_after_exit` kann zusätzlich zu einer früheren Ablehnung erscheinen. Vor einem neuen Versuch den vorigen Server vollständig schließen. Kein automatischer Wiederanlauf nach einem Speicherstopp.

**G81R5** überträgt große Bilder auch in langen Studio-Nachrichtenlisten direkt aus der ursprünglichen Anfrage. Bei einer dafür geeigneten Umschreibung meldet das Protokoll `media_history86`. Bis zu 1 MiB Begleitdaten, 32 große Bildwerte und 16.384 Einträge aus Nachrichten und Inhaltslisten sind für diesen neuen Pfad zulässig. Außerhalb dieser Grenzen bleiben die bisherigen Pfade erhalten.

**G81R4** erhält die Bildzählung, wenn Studio nach dem Rendern die Steuerzeichen des Tokenizers prüft. Das Protokoll nennt diese Zwischenfrage unter `studio_control85`. Der Speicherwächter prüft die Freigabe direkt vor dem Senden erneut. Eine beim Beenden bereits laufende Messung kann einen Grenzübertritt noch melden.

G81R5 verwendet dieselbe G81-Engine und die segmentierte Bildübertragung aus G81R1. Der Windows-Starter prüft große unveränderte ASCII-Bildsegmente ab 256 KiB in geeigneten Anfragen ab 1 MiB mit SSE2. Das Adapterprotokoll nennt bei erfolgreicher Medienaufbereitung den tatsächlich verwendeten Prüfpfad unter `media_scan84`. Vor dem Start müssen beide RAM- und Commit-Messungen die Reserven einhalten. Bei unvollständigen Shared-Werten verfällt die bisherige Startfreigabe früher. In der Nano-Serie weist `verification_profile[].prefix83` Runden, angenommene Präfixlängen und den Zeitaufwand einschließlich vollständig verworfener Entwürfe aus. Die Berichte behalten den Namen G81 und tragen `adapter_revision=G81R5`.

**Für die Nano-Leistungsmessung zuerst nur die Nano-Serie durchführen.** Bei Speicherstopp, auffälligem Shared-Anstieg oder Systemproblemen keine weitere Last starten. Die folgenden Einzeltests sind optional und laufen nie automatisch. Vor dem Einzeltest alle Modelle entladen, Server beenden und auf der 8060S nur einen Test zugleich mit `ja` starten. Sie laden keine Gewichte und ändern die Engine nicht.

| Starter unter Adapter | Vergleich mit künstlichen Eingaben | Bericht unter Adapter |
|---|---|---|
| `Nano-Head.cmd` | Synthetische Q8-Ausgabeprojektion. `padded_ms` und `three_ms` sind die Mediane aus je zehn GPU-Zeiten. | `Nano-G88-Head96-*.json` |
| `Qwen4-Kernel.cmd` | Register und Gruppenspeicher mit identischen Eingaben. `register_us` und `shared_us` sind Medianzeiten je Aufruf. | `OwnGufo-G88-Qwen92-*.json` |
| `VRAM-Test.cmd` | Sichern und Rücklesen von Nano- und Qwen4-Zeilen. Nur Transport. | `OwnGufo-G88-VRAM88-*.json` |
| `Nano-MTP.cmd` | Einzelübergaben und Verkettung von bis zu drei Greedy-Schritten. Nur bei `eligible_handoffs > 0` für die kalte Bildanfrage relevant. | `Nano-G88-MTP83-*.json` |
| `Nano-Shortlist.cmd` | Drei Aufteilungen des Nano-MTP-Wortschatzes. Vier konstruierte Fälle mit absichtlichen Fehltreffern. Ein Erfolg bestätigt die Referenzwerte und gibt keine Variante für Studio frei. | `Nano-G88-Short86-*.json` |
| `Nano-Register.cmd` | Dichte Eingaben mit drei Filtervarianten. C hält die Stichprobe in Registern. Das Zeitkriterium prüft C gegen A und B in beiden Reihenfolgen. | `Nano-G88-Held85-*.json` |
| `Nano-Reuse.cmd` | Bereits berechnete Indexwerte im Filter weiterverwenden. Bei aktivem Filter auch ohne Überläufe relevant. | `Nano-G88-Reuse84-*.json` |
| `Nano-Prefill.cmd` | Ganze Gruppe und selektive Neuberechnung bei Überlauf. | `Nano-G88-Prefill-*.json` |
| `Nano-Kompakt.cmd` | Selektive Neuberechnung mit Host-Auswahl und GPU-Liste. Nur bei Überläufen im Prefill relevant. | `Nano-G88-Compact83-*.json` |

`shorter_in_both_pairs` bezieht sich nur auf den jeweiligen Versuch. Bei `gpu_pair_observed=false` fehlt die gekoppelte GPU-Speicherbeobachtung während des Kurztests. Für den Leistungsvergleich zählt die kalte Bildanfrage der Nano-Serie.

**G81** verkürzt die Vorprüfung im Nano-Wörterbuch, spart unter nachgewiesenen Bedingungen einen doppelten Warteaufruf pro Baumrunde und verarbeitet die acht Kandidaten der geführten Tokenwahl in festen lokalen Puffern. Die Beschleunigung auf der 8060S muss gemessen werden. Der Speicherwächter aus G80R2 bleibt aktiv. Auch bei unvollständigen Messungen stoppt er, wenn gültige Werte allein eine Grenzverletzung belegen.

**Stillstand vom 23.12.2026 untersuchen.** Auf dem damals betroffenen Windows-Rechner optional `Adapter/Flash-Ereignisse.cmd` starten und mit `ja` bestätigen. Das Programm liest das lokale Systemprotokoll für das damalige Zeitfenster und prüft, ob davor und danach noch Einträge vorhanden sind. Es erfasst nur Ressourcenerschöpfung, Anzeigeereignis, Neustart und unerwartetes Herunterfahren. Die JSON-Datei `Flash-G64-Ereignisse-*.json` enthält keine Prozessnamen, Rechnernamen oder Ereignistexte. Es gibt keinen Upload, keinen Modellstart und keine Änderung der Sperre. Ein leerer Bericht und Ereignis 41 allein klären die Ursache nicht.

**Flash nur offline prüfen.** In `Adapter/Flash-Plan.cmd` den ersten der vier Teile auswählen. Die Datei `Flash-G88-*.json` enthält unter `context_scenarios` fünf Kapazitäten von 8.192 bis 262.144. Sind DFlash2 und MTP eindeutig vorhanden und prüfbar, erscheinen beide getrennt. `over_reference` überschreitet bereits mit dem berechneten Teilbedarf die 92 GiB nach Reserve. `over_with_vision_growth` überschreitet sie im zusätzlichen Bildszenario. Bei `partial_only` fehlen weiterhin Lastspitzen und der Nachweis der realen Speicherplatzierung. `unknown` und `outside_metadata` ergeben keine verwertbare Summe. Kein Ergebnis hebt die Sperre auf.

G81 ergänzt unter `phase_status` die Gerätesicht mit getrennten Werten für Umwandlung, Vision-Upload, Bereitschaft und Prefill einschließlich Workspace. Die Host-Szenarien betrachten unter anderem die Vergrößerung des PLE-Caches und die möglicherweise weiter gehaltene Kapazität seines bisherigen Puffers. Die Referenzen sind 92 GiB für das Gerät und 24 GiB für den Host. Verschiedene Phasen oder Speicherarten dürfen nicht zusammengezählt werden. Die lokale Einstellung `GPU_ENABLE_PAL` erscheint als `pal_override81` mit `unset`, `zero`, `one` oder `other`. Das tatsächlich geladene Backend bleibt unbekannt.

Große, unmaskierte Bild-URLs kann der Adapter beim JSON-Einlesen separat übernehmen. Die lokale Logauswertung zeigt für Chat-Anfragen unter `media_read80` Anzahl und Umfang dieser Treffer. `media_json80` zeigt getrennt, wie der Adapter die Ausgabe geschrieben hat. Bei Streams bündelt er bereits vollständig gelesene Ereignisse ohne auf weitere Tokens zu warten. Die Serie nutzt ein kleines Bild. Die Optimierungen für große Bilder und Streams betreffen vor allem den Studio-Alltag.

## Erster Test auf der 8060S

**Einmal auswählen und die Prüfungen nacheinander laufen lassen.** Dazu zuerst Schritt 1 erledigen. Dann `Adapter/Nano-Serie.cmd` öffnen und mit `ja` bestätigen. Den ersten Nano-Teil auswählen. Die Serie enthält Plus, die beiden Kapazitätsvergleiche und die beiden Langtests in dieser Reihenfolge. Fünf frische Modellstarts und insgesamt sechs Wartezeiten von je 65 Sekunden einplanen. Den Rechner in dieser Zeit für den Test frei halten. Das Programm stoppt vor der nächsten Stufe bei einem fehlenden Nachweis, einem erkannten Modellwechsel, einem geänderten Energieschema oder ab 512 MiB zusätzlichem Shared-Verbrauch gegenüber der ersten Chatprobe. Bei einem Abbruch den jüngsten Einzelbericht zusammen mit `Nano-G88-Serie-*.json` prüfen. Bei vollständigem Durchlauf reicht der Sammelbericht.

Im Sammelbericht zeigt `capacity_pair` die Unterschiede zwischen 8.192 und 131.072 Plätzen für identische 6.001 frische Positionen. Nur bei gleicher Serie und passender Ausgabe wird verglichen. `cold_image_sample` im letzten Einzelteil ist der Leistungstest mit 130.000 frischen Eingabepositionen und Bild. Eine bestandene Funktion bedeutet noch keine erreichte Zielrate. Die vier Zielstufen beziehen sich jeweils auf beide ungerundeten Raten dieser einen Anfrage. Unter `required_time_cut_pct` steht für jede Zielstufe, um wie viel Prozent die einzelne Phase bei gleicher Tokenzahl kürzer werden müsste. Null bedeutet, dass die Phase das jeweilige Ziel erreicht hat. Beide Prozentwerte getrennt betrachten.

Bei `request_clock` passen mindestens eine gemeldete Zeit und die Zeitmessung des Clients oder des Servers nicht zusammen. `shared_growth` erfasst auch die letzte Leerlaufphase. Bei `power_changed` oder `model_changed` entfällt die Leistungswertung. In allen vier Fällen den Sammelbericht und den jüngsten Einzelbericht behalten und vor höherer Last die Ursache prüfen.

**Einzelprüfung mit manueller Entscheidung vor höherer Last**

1. Das ganze ZIP in ein frisches, beschreibbares Verzeichnis entpacken. Das bisherige G83-Paket als Rückweg separat aufheben. Andere Modelle entladen, laufende Server schließen.
2. **`Adapter/Nano-Plus.cmd`** doppelklicken. Den ersten Teil des Nano-GGUF auswählen. Der Test findet den zweiten Teil, den MTP-Kopf und den BF16-Projektor bei der unten beschriebenen Ablage.
3. Der Test prüft den Start, eine Textantwort und 65 Sekunden Leerlauf. Bei Erfolg folgen Bild und Folgefrage, ein lokaler Testschreibvorgang in einem eigenen temporären Verzeichnis mit Rücklesung, ein abgebrochener Stream, eine neue Anfrage und nochmals 65 Sekunden Leerlauf. Der Prozessbaum wird beendet. Keine externen Werkzeuge, kein Upload.
4. Den Bericht `Adapter/Nano-G88-Plus-*.json` prüfen. Bei `fail`, `incomplete`, Speicherstopp oder auffälligem Shared-Anstieg keine längere Last starten. `reasons`, `stop_details`, `phases` und `cache_limits` helfen beim Eingrenzen. Bei vorzeitigem Abbruch zeigt `last_stage` im Zwischenstand die zuletzt begonnene Prüfung. Vor dem ersten erfolgreichen Schreibzugriff oder bei einem Datenträgerfehler kann der Bericht fehlen. Ein noch laufender Versuch trägt ebenfalls `incomplete`.

| Starter im Ordner Adapter | Zweck |
|---|---|
| `Nano-Studio.cmd` | Kurzer Sampling-Test mit 32 Feldern, Präsenzstrafe, Min-p und MTP. |
| `Nano-Studio-Lang.cmd` | Dieselben Antwortfelder, verteilt über 128.000 frisch gezählte Eingabepositionen. |
| `Nano-Verifikation.cmd` | Vier kurze Sampling-Läufe. Nur die Wiederverwendung des besten Tokens wechselt. |
| `Nano-Test.cmd` | Nur der kurze Einstieg mit 8.192 Plätzen. In Plus bereits enthalten. |
| `Nano-Plus.cmd` | Sieben serielle Anfragen bei 8.192 Plätzen, inklusive einer kontrollierten Unterbrechung. |
| `Nano-6001.cmd` | Nach bestandenem Plus genau eine Textantwort auf 6.001 frische Eingabepositionen mit 8.192 Plätzen. |
| `Nano-131k.cmd` | Nach bestandenem Plus und 6001 am selben Gerät die beiden Vorprüfungen mit `ja` bestätigen. Dieselbe Aufgabe bei 131.072 Plätzen. Tatsächlich eingegeben werden wieder 6.001 Positionen. |
| `Nano-Lang.cmd` | Nach bestandenem 131k-Vergleich genau 130.000 frische Texteingabepositionen und zwei weitere Fragen zu verschiedenen frühen Informationen. |
| `Nano-Agent.cmd` | Genau 130.000 frische Positionen einschließlich Testbild und Werkzeugbeschreibung. Prüft beide Bildhälften und 32 sechsstellige Zahlen mit vier Werten vom Kontextanfang. Danach folgt im selben Verlauf eine lokale Schreibaufgabe mit Rücklesen, Quittung und Aufräumen. |
| `Nano-Wechsel.cmd` | Optional nach der Serie. Unabhängiger Dialog zwischen zwei Anfragen an das lange Register. |
| `Nano-Serie.cmd` | Alle fünf Stufen in Reihenfolge, mit Bestätigung vor dem ersten Start. Kein Flash-Start. |
| `Nano-Grenze.cmd` | Optional nach der Serie. Beginnt bei 65.528 frischen Positionen. Die erste Antwort muss 65.536 überschreiten, dann folgen zwei Fragen mit Präfixwiederverwendung. |
| `Nano-Abbruch.cmd` | Optional nach bestandenem Kurztest. Zählt mit dem geladenen Tokenizer auf 6.001 frische Positionen, trennt während des Prefills die Verbindung und prüft unmittelbar danach eine neue Antwort. |
| `Nano-ROCm.cmd` | Optional nach bestandenem Kurztest. Vergleicht vier getrennte Kurzläufe mit derselben EXE und HIP 10.1, 10.2, 10.2, 10.1. |
| `Nano-Host.cmd` | Optional nach der Serie. Vergleicht den bisherigen und den optimierten Hostpfad mit demselben Nano-Modell in vier frischen Prozessen. |
| `Nano-Q8.cmd` | Optional nach der Serie. Vergleicht den bisherigen und den spezialisierten Q8-Kernel in vier frischen 130k-Textläufen. |
| `Nano-Filter.cmd` | Optional nach der Serie. Vergleicht einzelne und gebündelte Überlaufprüfungen in vier frischen 130k-Textläufen. |
| `Qwen4-Budget.cmd` | Separater Versuch mit Qwen4 35B Q4. Vier Paare aus Text-, Rechen-, JSON- und Werkzeugaufgaben. Ohne Werkzeugausführung. |
| `Nano-Auswertung.cmd` | Liest ausschließlich lokale G88-Vergleichsberichte. Schreibt bei einem auswertbaren Paar `Vergleich-G88-*.json`. Kein Serverstart. |
| `Flash-Plan.cmd` | Nur Dateien untersuchen. Für Flash Next den ersten von vier Teilen auswählen. Die JSON-Datei führt Host- und Geräteteile für alternative Puffergrößen separat auf. `plan_complete=0` bedeutet, dass weiterhin Grenzen fehlen. |

Die Langtests nutzen 131.072 Kontextplätze und bis zu 2 GiB RAM-Checkpoints. Die Kalibrierung ruft höchstens 16-mal die native Tokenzählung auf und dauert höchstens 120 Sekunden. Erst dann startet die Inferenz. Je Anfrage gilt ein Zeitlimit von 900 Sekunden. `prefix_analysis` zeigt die tatsächlich wiederverwendeten Positionen und unterscheidet fortgesetzte Sitzung und RAM-Restore. `draft_sources` ordnet die bestätigten Runden dem Baumplaner, der MTP-Kette, der Wörterbuchsuche oder erzwungenen Tokens zu. `prefill_passes` zählt eingereichte Arbeit, `prefill_finish` erfasst die abschließende Hostwartezeit. Der Agententest verlangt über 64 Ausgabetokens in derselben kalten Bildanfrage. Kurze Textantworten dienen der Funktionsprüfung. Für Durchsatzvergleiche mehrere gleichartige Läufe auswerten.

**Optionaler Dialogwechsel** nach der erfolgreichen Serie. `Nano-Wechsel.cmd` prüft einen dritten Langverlauf. Dialog A startet mit 130.000 Positionen. Dialog B beginnt ohne die vorigen Nachrichten und hat eine andere Aufgabe. Anschließend kehrt der Test mit der unveränderten ersten Antwort zu A zurück. Dabei kann erneut ein kompletter langer Prefill anfallen. Der Bericht `Nano-G88-Wechsel-*.json` trennt mit `switch_analysis` RAM-Treffer, aktive Sitzung und Neuberechnung. Ein funktionierender Rücksprung kann auch nach einem vollständigen Cache-Miss vorliegen.

Die beiden Vergleiche laufen in einem frischen Prozess. Höchstens 16 Zählaufrufe und 30 Sekunden für die Kalibrierung, dann eine Generierung mit Temperatur 0, 320 Tokens Obergrenze und deaktivierten RAM-Checkpoints. Alle 32 Zahlencodes müssen stimmen. Die JSON-Dateien enthalten Messwerte und feste Fehlercodes ohne Modellpfad, Schlüssel oder Chatinhalt. Nur Läufe mit gleichem Aufbau, gleicher Ausgabelänge und gleichem Leistungsprofil vergleichen. Cachetreffer oder unvollständige Zahlen gelten nicht als Durchsatzbeleg.

Bei Bedarf die Reihenfolge **6001, 131k** dreimal mit unverändertem Modell und Leistungsprofil wiederholen. Danach `Nano-Auswertung.cmd` starten. Ein neuer unvollständiger Lauf unterbricht den Vergleich. Die Auswertung liest die jüngsten zusammenhängenden Paare im selben Adapter-Ordner, höchstens zwölf. `boundary` erklärt die Grenze. `median_difference` ist 131.072 minus 8.192 je Paar, anschließend der Median. Die Liste `individual` erhält die Einzelzeiten. `slower_phases` markiert pro Paar längere Phasen ab 5 Prozent und mindestens 10 ms zur Prüfung. Ein einzelnes Paar oder ein unbekanntes Energieschema ergibt `exploratory`. Selbst `series` prüft weder Takt und Temperatur noch Geräteidentität. Der Dateivergleich nutzt nur einen Prüfwert aus Größen und Änderungszeiten. Die Prüfsumme der Eingabe betrifft allein die synthetische Testaufgabe. Es werden keine echten Chatverläufe gespeichert.

### Messungen in G88

Der Serienbericht zeigt unter `verification_profile[].host81` die tatsächlich erfassten Vorprüfungen, ausgelassenen Warteaufrufe und die Aufteilung der Baumaufrufe auf geführte, gekoppelte und reine Greedy-Auswahl. Ein Kopfaufruf ist kein ausgegebener Token. Ein Denkbudget von null kann die geführte Auswahl aktivieren. Dann ist ein reiner Greedy-Versuch selbst bei Temperatur null nicht aussagekräftig. Der Serienbericht trennt dies ausdrücklich.

`cold_image_sample.time_budget81` nennt die verbleibende Zeitersparnis pro Phase für beide Zielpaare in Millisekunden. `tree_wait_including_gpu_us` enthält auch die Rechenzeit der GPU. Die Wartezeit kann daher nicht einfach abgezogen werden. Die mögliche Bündelung von Greedy-Aufrufen wird nur beobachtet. Bei `no_greedy_calls` fehlt die Messbasis dafür. `inner_transitions_upper_bound` zählt benachbarte Kopfaufrufe innerhalb derselben Baumrunde. Bei geführter Auswahl können Grammatik und Budget jeden Übergang beeinflussen. Die Angabe für eine Einsparung an allen Übergängen ist eine optimistische Rechengrenze. `long_test.cold_image_answer_digest` erfasst nur die geprüfte erste Antwort auf das synthetische Bild. Der Aufruf und der zufällige Rücklesebeleg des Werkzeugs bleiben privat.

`Nano-Host.cmd` ist ein zusätzlicher Versuch, wenn der Serienbericht Baumrunden anzeigt. Vier Kaltstarts mit je 130.000 frischen Textpositionen, bestehender Pfad, optimierter Pfad, optimierter Pfad, bestehender Pfad. Die Serie selbst bleibt bei fünf Starts. Die Datei `Nano-G88-Host-*.json` vergleicht dieselbe G88-EXE mit unverändertem Filter, Q8-Kernel und HIP. Nur bei gleicher Textausgabe, gleicher Verteilung der Verifikationsarbeit und nachgewiesenen ausgelassenen Warteaufrufen in beiden optimierten Läufen werden Zeiten gegenübergestellt. Ein negativer Wert bei `summary.metrics.decode_ms.fast_change_pct` bedeutet kürzere Decode-Zeit. Das kurze Textfenster ersetzt die Messung mit Bild nicht.

### Prefill und Q8

Die Serie nutzt die gebündelte Prüfung automatisch. Ein langer Prefill kann mehrere Durchgänge haben. Erst wenn ein Durchgang bei Position 49.152 oder später beginnt, kommt der neue Pfad in Frage. `filter80.submitted` zählt angenommene Gruppen über alle acht Indexschichten. `checks` zählt abgeschlossene Rückkopien mit Wartevorgang, `saved_checks` die Differenz. Bei `overflows` oder `rejected` werden die betroffenen Zeilen vollständig nachgerechnet. Eine Verringerung der Wartevorgänge garantiert noch keinen Zeitgewinn.

G81 wählt für volle Q8-Kacheln mit FP32-Ausgabe getrennte Kernel für Addition und Schreiben. Das betrifft auch Nano UD-Q4_K_XL. `q8_dispatch80` zeigt den ersten Start pro Eingabeformat und Ausgabeart. `split=1` bedeutet Spezialisierung. In `first` kennzeichnet 0 einen Start außerhalb einer gemessenen Anfrage und 1 die erste Anfrage. Einträge fehlen, wenn der Pfad keine volle Kachel erreicht. Der Langtest erwartet `f16_add`, `f16_write` und `f32_write`. Bei `q8_dispatch` die Einträge im Bericht prüfen. Ein Marker belegt den versuchten Start. Das Ergebnis wird separat geprüft. Für beide Variantenvergleiche müssen alle drei Formen erstmals in der ersten gemessenen Anfrage erscheinen.

`Nano-Q8.cmd` vergleicht bei durchgehend gebündeltem Filter die alte Variante mit den spezialisierten Kerneln im selben Programm. Vier Neustarts in der Reihenfolge alt, spezialisiert, spezialisiert, alt. `Nano-G88-Q8-*.json` enthält bei identischen Antworten und passender Pfadwahl die Zeitänderungen. Ein negatives `split_change_pct` bei `prefill_ms` bedeutet eine kürzere Dauer. Es gelten dieselben Voraussetzungen und Laufzeiten wie für den Filtervergleich. Beide Versuche sind freiwillig. Für den ersten Gerätetest genügt `Nano-Serie.cmd`.

Für den gezielten Vergleich öffnet `Nano-Filter.cmd` nach Bestätigung viermal dasselbe Modell. Die Reihenfolge ist einzeln, gebündelt, gebündelt, einzeln. Andere Modelle vorher entladen. Die Serie muss zuvor mit diesem Modell und Gerät erfolgreich sein. Pro Start entstehen 130.000 frische Texteingabepositionen, zwei Folgefragen und 65 Sekunden Leerlauf. `Nano-G88-Filter-*.json` enthält bei Erfolg zwei gepaarte Änderungen je Messgröße und die beiden Mediane. Bei `prefill_ms` bedeutet ein negatives Vorzeichen kürzere Dauer. Verglichen wird nur die erste, kalte Anfrage. Geänderte Antwortbytes, ein anderer Modellstand, veränderte Rechenarbeit oder auffälliges Shared-Wachstum sperren die Wertung. Zwei Paare sind ein erster Hinweis. Der Einzellauf verwendet ebenfalls G88 mit den zusätzlichen Fehlerprüfungen.

`retention80` trennt Verdrängung bei Byte- oder Eintragsgrenzen, Ersatz, Aufräumen und abgelehnte Aufnahmen in den Checkpoint-Speicher. `ledger_drop_bytes` ist die Summe der beobachteten Abnahmen im internen Speicherzähler. Daraus lässt sich die physische RAM-Freigabe nicht ablesen. `absent` bedeutet fehlende Ereignisse. `invalid` kennzeichnet unvollständige oder widersprüchliche Daten.

### Weitere Messungen aus G79

`verification_profile` trennt die Anfragen, Quellen, Zeilenzahlen und tatsächlich aufgerufenen MTP-Tiefen. Bei `matched` stimmen die Vorschläge und Annahmen mit den nativen Summen und der Quellenaufteilung überein. Für `tree` steht der Faktor des Einzelsitzungsplaners neben dem Verhältnis der gemessenen Verifikationszeiten zur Ein-Zeilen-Verifikation derselben Anfrage. Ohne Referenz bleibt `observed_factor` leer. Das sind Zeiten auf dem Host bis zur Synchronisation. `partial`, `absent` und `excluded` eignen sich nicht zur Kalibrierung. `index_first_dispatch` belegt die erste eingereichte Kachel pro Typ und Breite. `identity_rows` ist Teil der dichten Zeilenzahl.

Bei vollständiger Zuordnung zeigt `verification_profile[].planner80` je Quelle Vorschläge und Annahmen sowie den Zeitbedarf je Verifikationsbreite und MTP-Aufruf. `tree_wait_us` ist in der Draftzeit enthalten. `other_us` ist die verbleibende Zeit der erfassten Runden. Die Faktoren dienen der späteren Kalibrierung. Sie ändern den Drafter im laufenden Versuch nicht.

Für den HIP-Vergleich das Netzteil, Energieprofil, Modell und den Treiber unverändert lassen. Mindestens Platz für eine vollständige weitere Paketkopie im temporären Verzeichnis freihalten. Jeder der vier Modellstarts enthält 65 Sekunden Leerlauf. Die Referenz-DLL liegt außerhalb des Standardpfads. Der Vergleich prüft die geladene Datei am laufenden Prozess und ändert ausschließlich temporäre Kopien. Die kurze Kontrollantwort genügt für eine erste Untersuchung. Numerische Gleichheit langer Antworten oder ein allgemeiner Geschwindigkeitsvorteil erfordern eigene Tests. Bei eindeutiger Zuordnung protokolliert der Test die Windows-Version des AMD-Grafiktreibers. Sonst bleibt sie `unknown`. Ein erkennbarer Wechsel oder eine byteweise Abweichung der synthetischen Antwort stoppt den Vergleich. `paired_deltas` zeigt für beide Paare jeweils HIP 10.2 minus HIP 10.1 in der Einheit der jeweiligen Messgröße.

Beim separaten Abbruchtest stehen `before_headers`, `native_cancelled` und `recovery_ok` für drei unterschiedliche Nachweise. `cancel_window_missed` bedeutet, dass die Verarbeitung beim Abbruch schon zu weit fortgeschritten sein kann. Die Zeiten enthalten Erkennung und Logzustellung. `gpu_stop_ms` bleibt ohne Gerätezeitstempel leer. Nach einem ungeklärten Fehler keine höhere Last starten.

## Nano auf Strix Halo

G88 basiert auf [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518). Vom AMD-Paket für ROCm 10.2.0 wird ausschließlich `amdhip64_7.dll` verwendet. Die Datei hat laut [Gufo #2604](https://github.com/gufo-org/gufo/pull/2604) keine Authenticode-Signatur. Der Build prüft das AMD-Archiv und der Adapter die zum Paket gehörende DLL und EXE per SHA-256. Der Compiler bleibt auf TheRock 10.1.0. Keine System-DLL austauschen.

Die Wörterbuchsuche arbeitet direkt auf der vorhandenen Nano-Historie. `event=nano_lookup hit=1` bezeichnet den ersten Treffer, die Annahme durch die Verifikation ist separat zu bewerten. `event=nano_mtp` folgt erst nach synchronisierter Berechnung, `event=nano_vision` nach dem Bildencoder. Abweichungen zwischen Antwortdaten und Engine-Log erscheinen im Testbericht. Das reine `--memory-plan` zeigt im gebundenen Nano-Paket die geplanten Standardwerte, die Live-Prüfung mit `--memory-check` prüft zusätzlich Engine und aktuelle Speichergrenzen.

Die Engine prüft vor dem Gewichtsupload Ziel, MTP und Staging gemeinsam. Eine zweite Prüfung umfasst die anhaltenden Belegungen, das Wachstum bis zum angeforderten Kontext, einen Fehleraufschlag und den Windows-Host. `event=nano_plan` und `event=capacity_plan` müssen vor `event=nano_upload` eine Freigabe melden. Nach dem Start die angeforderten Platzierungen mit den gemessenen WDDM-Werten vergleichen.

- Mit `OwnGufo-G88-4da5cd87`, `OwnGufo-G87-4da5cd87`, `OwnGufo-G86-4da5cd87`, `OwnGufo-G85-4da5cd87`, `OwnGufo-G84-4da5cd87`, `OwnGufo-G83-4da5cd87`, `OwnGufo-G82-4da5cd87`, `OwnGufo-G81-4da5cd87`, `OwnGufo-G80-4da5cd87`, `OwnGufo-G79-4da5cd87`, `OwnGufo-G73-4da5cd87`, `OwnGufo-G72-9f626137`, `OwnGufo-G71-3eeeacf6`, `OwnGufo-G70-cb2674bb`, `OwnGufo-G69-fbb2a8cb` oder `OwnGufo-G68-db9b741c` greift bei Nano automatisch die strikte Prüfung vor dem Start und an den instrumentierten HIP-Zuteilungen. Der angeforderte Modus ist resident. Das Log muss nach dem Upload `event=nano_upload allocator=device stream=0` mit positiven Größen beider Arenen zeigen. Das belegt den Gerätepfad für Gewichte und MTP. Physische Windows-Residenz ist separat zu messen.
- Mit `Gufo-ci-db9b741c` fordert G88 ebenfalls residente Nano-Experten an. Hier kann Gufo weiterhin Managed Memory verwenden. Für den isolierten Expertentest gibt es `--expert-mode auto|stream|resident`. Nur für Nano. Ein explizites `--strict-vram` lehnt den Start mit der Original-Engine ab.
- Die genannten Builds werden auch im Leerlauf überwacht. Bei weniger als 8 GiB freiem RAM oder Commit bzw. ab 4 GiB Shared im Gufo-Prozess beendet der Adapter seinen eigenen Server. Stichproben können kurze Spitzen übersehen. Bei fehlenden Zählern kann die strikte Variante den Start ablehnen. Die Grenzwerte sind vorsichtige Testwerte für diesen Rechner.
- Flash Next bleibt auch mit dem früheren Diagnoseschalter gesperrt. Qwen4 behält ohne zusätzliche Schalter den Gufo-Loader. Alte Engines behalten ihre alten Fähigkeiten. G80R2 in separatem Verzeichnis als Rückweg aufheben.

## Fehler und optionale Qwen4-Prüfung

Bei Nano meldet die Engine nach erschöpften GPU-Warteschleifen einen Fehler. Im Log steht dann `event=gpu_wait_gave_up`. Auch nach HTTP 200 kann der Stream mit einer Fehlermeldung enden. Eine Teilantwort verwerfen. Vor einer Wiederholung eines Werkzeugaufrufs dessen Wirkung prüfen. Die Diagnose listet `gpu_wait_gave_up`, `chat_failures` und `chat_run_status` separat. Die beiden Zähler können dasselbe Ereignis beschreiben.

Qwen4 lädt mit der Gufo-Automatik. Für die zusätzliche Prüfung mit G88 das Serverargument `--strict-vram` setzen. Ein Slot, BF16-Projektor und die im Gufo-Modellverzeichnis festgelegten Komponentengrößen sind erforderlich. Q4 und Q8 erlauben mit DFlash2 8.192 bis 262.144 Kontextplätze. Q4 mit MTP erlaubt 8.192 bis 131.072. Bei beiden Draftern im Q4-Ordner wählt Gufo über den Adapter DFlash2. Für MTP den vollständigen Pfad mit `--mtp-model` angeben. Bei Abweichungen bricht der strikte Start ab. `event=qwen_plan result=allow` bestätigt die Prüfung. Größe und Plan belegen weder Dateiinhalt noch dauerhafte physische Platzierung.

`Adapter/Qwen4-Budget.cmd` ist eine separate Qualitätsprobe. Andere Modelle entladen, mit `ja` bestätigen und Teil 1 von Qwen4-35B-A3B UD-Q4_K_XL oder UD-Q8_K_XL auswählen. Für 8.192 Plätze und eine Sitzung gelten die strikten Prüfungen. Vier synthetische Aufgaben laufen bei Temperatur 0 und hohem Reasoning-Aufwand in wechselnder Reihenfolge einmal mit unbegrenztem Denkbudget und einmal mit 128 Denktokens. Beide haben eine Gesamtgrenze von 1.024 Ausgabetokens. Modellantworten und Gedankentext bleiben aus dem Bericht. Ein Werkzeugargument wird nur geprüft. Der Test nimmt keine Studio-Einstellung vor.

`Qwen4-G88-Budget-*.json` zeigt richtige Antworten, Kürzungen, tatsächliche Denktokens, Cache-Treffer und die am Client gemessene Zeit. `cap_unobserved` bedeutet, dass die vier Paare keine bindende Obergrenze belegen. `budget_unverified` erhält die Einzelwerte, falls der begrenzte Arm mehr als 128 Denktokens meldet. Gufo darf ein begonnenes UTF-8-Zeichen abschließen. Die Wirkung bleibt dann ungeklärt. Cache-Wiederverwendung und neue Checkpoints sind abgeschaltet. Gemeldete Treffer sperren den Vergleich. Ein Fehler oder eine abgeschnittene Antwort sperrt die Qualitätsfreigabe. Die kleine Stichprobe erlaubt keine allgemeine Empfehlung für das Budget.

## Start in Studio

1. Vollpaket in einen neuen Ordner entpacken. Bei einem separaten Adapter-ZIP den vollständigen Windows-Releaseordner daneben als `gufo` ablegen. Das Ergebnis enthält `Adapter/llama-server.exe`, `Adapter/runtime/` und `gufo/gufo.exe`. Bei einem Assets-ZIP mit zusätzlicher Ordnerebene muss die EXE direkt in `gufo` liegen.
2. Andere große Modelle entladen. In Studio als benutzerdefinierten llama.cpp-Ordner **Adapter** wählen. Nano UD-Q4_K_XL laden, einen Slot, GPU-Offload Auto oder vollständig, KV und Flash Attention Auto, Vision aktiv, Spekulation Auto. Keine eigene Vorlage. Für den ersten kurzen Lauf 8.192 Kontextplätze wählen. 0 bedeutet weiterhin 262.144. Zum Vergleich Temperatur 1, Top-k 0, Top-p 1, Min-p 0,005, Wiederholungsfaktor 1, Presence und Frequency jeweils 0. Gesendete Werte bleiben erhalten.
3. Im Log `G88 engine=`, `event=engine_contract` und `G88 ready` prüfen. Bei einem anderen Build ist die Kennung abweichend. Mit einer kurzen Textfrage, einem eindeutigen Bild und einer Textfolgefrage beginnen. Erst nach Prüfung der Speicherwerte mit 131.072 Kontextplätzen neu laden und den langen Verlauf testen. Werkzeugwirkung nur an Testdaten prüfen und unabhängig zurücklesen. Bei Schleifen, vertauschten Bildern, Kürzung oder Speicherdruck abbrechen.

Vorhandene Dateien, jeweils aus demselben Nano-Repository, ohne Umbenennen verwenden. Der Projektor und das MTP-Modell dürfen neben den Teilen oder eine Ebene über dem Ordner `UD-Q4_K_XL` liegen.

- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00001-of-00002.gguf`
- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00002-of-00002.gguf`
- `mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf`
- `mmproj-BF16.gguf`

## Engine oder Adapter einzeln tauschen

Studio und beide Server beenden. Den alten Ordner umbenennen und den neuen **vollständigen** Ordner an seine Stelle legen. Keine alten DLLs oder Kernel übernehmen. Bei Problemen zurücktauschen. Alternativ wird das frühere Layout mit `hip/gufo/gufo.exe` unter dem Starter erkannt. Zwei Engines an den beiden Suchorten führen zum Abbruch. Das Liefermanifest gilt für die ursprünglichen Bytes. Nach einem Tausch die neue Release-Prüfsumme separat prüfen. Der Adapter bestimmt die Engine bei jedem Start neu über ihren EXE-Hash. Unbekannte Builds erscheinen als `external`. Das ist keine Echtheitsprüfung.

Der Stand im Liefermanifest gilt auch bei abweichender Versionsangabe der Basisengine. G64 kann mit seinem unveränderten kompletten Engine-Ordner zurückkehren. Nach einem Enginewechsel verlangt ein Adapter aus dem nativen Vollpaket für Nano eine ausdrückliche Ausweichwahl wie `--expert-mode auto`, falls die bekannte native EXE fehlt. Der Einstieg `native81/apply.py` wendet alle nötigen Änderungen auf den gepinnten Gufo-Quellstand an. Die Dateien unter `src` im Fork sind der historische G64-Stand.

## Ladeoptionen von Studio

Vor dem Start meldet G88 mehrere erkennbare Konflikte gemeinsam. Bei den GPU-Layern ist Auto der einfachste Wert. Für numerische Angaben liest der Adapter die Blockzahl aus der GGUF-Datei. Bei 40 Nano-Blöcken zählen 41 Schichten inklusive Ausgabe als vollständig. Der Wert 40 ist Teil-Offload. Bei fehlenden Metadaten Auto oder `-1` verwenden. Keine doppelte Vorgabe über Kurz- und Langform.

G88 meldet Modellprofil, Teilnummer und erkannte Ladeoptionen beim Start. Unsloth kann `--load-mode`, `--lazy-mode`, `--mmap` oder `--no-mmap` ergänzen. Auto wird an Gufo delegiert. Explizite llama.cpp-Ladevorgaben haben keine allgemeine Entsprechung. Bei einem Konflikt auf Auto zurückstellen. Wenn Studio die Werte weiterhin ergänzt, überträgt das zusätzliche Serverargument `--gufo-native-loading` die Ladeentscheidung ausdrücklich an Gufo. Der Adapter meldet dann `llama_settings=not_applied`. Das hebt die Flash-Sperre nicht auf.

## Warteschlangen

Für das mitgelieferte Gufo alle Queue-Einstellungen auf Standard lassen. Im Adapterlog ist `event=queue_policy engine=fixed policy=engine fix=present` zu erwarten. Das bestätigt die bekannte EXE. Über die gleichzeitige Ausführung der Streams entscheidet Gufo selbst. Bei `policy=inherited` stammt die Grenze aus der Umgebung. Keine systemweite Änderung erforderlich.

Nur zum isolierten Vergleich mit der ursprünglichen Windows-EXE 0.45.0 und Nano MTP lässt sich `--nano-queues 3` angeben. Andere GPU-Server vorher beenden. Das setzt die Grenze ausschließlich im Kindprozess. Bei vorhandener Umgebungsvariable oder anderer EXE wird der Vergleich abgelehnt. Zum Zurücksetzen die Option entfernen. `--nano-queues inherit` behält wie Auto die Umgebung und unterdrückt nur den Versionshinweis zu 0.45.0.

## Reasoning

Die Studio-Regler und `--chat-template-kwargs` funktionieren weiterhin. Alternativ in den zusätzlichen Serverargumenten z. B. `--reasoning-effort high --reasoning-budget 4096` eintragen. Das ist ein Beispiel, keine neue Vorgabe. Bei expliziten Reglern doppelte, widersprüchliche Startwerte vermeiden. Für Qwen4 schaltet `--reasoning off` das Denken ab. Bei Nano wird Aus zu **low**. Nano unterstützt low, high (Standard) und max, Qwen4 low, high (Standard) und xhigh. Die Stufe ist eine Modellvorgabe. Das Tokenbudget ist separat. Ein Einzelaufruf überschreibt das entsprechende Startfeld. Ein Reasoning-Budget von 0 veranlasst Gufo, die Denkphase sofort zu beenden. Das ist bei Nano etwas anderes als allein die Stufe low. Die vier Nano-Tests setzen dieses Budget nur für ihre eigenen Anfragen.

Chat, Template und Eingabezählung verwenden dieselben Einstellungen. Chat akzeptiert auch `reasoning.effort`, Responses verwendet dieses Feld nativ. Widersprüche werden abgewiesen. Das Protokoll unterscheidet Anfrageparameter von den unter `/props` gemeldeten Startwerten. Diese sind kein Beleg für die interne Samplerwahl. Der Direktstarter reicht CLI-Vorgaben an Gufo selbst weiter.

## Zählung und Grenzen

Vor der Chat-Generierung zählt Gufo den vollständigen Body samt Bildern und Werkzeugen. Unverändertes Studio kann zusätzlich einen gerenderten Prompt abfragen. Die Original-Engine liefert dazu lediglich Text. Bei der direkt anschließenden Studio-Längenabfrage auf derselben HTTP-Verbindung verwendet der Adapter Gufos Chat-Zählung. Das Feld `studio_count_only=true` markiert eine reine Positionsliste aus null-Werten, die nur für Studios `len(tokens)` bestimmt ist. Keine Token-IDs daraus entnehmen. Ungepaarte Tokenanfragen bleiben nativ. Ein Wechsel der Verbindung kann die zusätzliche Studio-Schätzung verhindern. G64 liefert für seinen eigenen Pfad vorbereitete IDs. Frühere Kürzungen durch Studio kann der Adapter nicht rückgängig machen.

Der Ordnerweg prüft den Studio-Schlüssel. Der interne Port und der Direktstart haben keine eigene Authentifizierung. Nur auf einem vertrauenswürdigen Einzelplatz verwenden. Der Adapter lässt einen laufenden POST zu, konkurrierende Aufrufe können 503 erhalten. Keine automatische Wiederholung. Slotdateien, vorgefertigte Antwortanfänge und eigene Templates bleiben ausgeschlossen.

## Speicher und Auswertung

Bei aktuellen nativen Ereignissen enthält die lokale Diagnose `nano_native` für das gesamte Protokoll. Sie summiert Prefill-Zeilen und Wartezeiten und nennt die erste Auswahl des Ausgabekopfs. Detailzähler für Entwürfe sind bei den kontrollierten Teststarts aktiv. Für eine kurze Diagnose mit den eigenen Sampling-Einstellungen unter Studio optional `--nano-trace` als Serverargument setzen. Nur für G88 mit Nano und MTP. Die zusätzliche Protokollierung kostet Zeit. Anschließend den Schalter wieder entfernen. `nano_native.observed_host81` erfasst im gesamten Log die kurze Wörterbuchprüfung (`probe81`), ausgelassene Warteaufrufe (`skip81`) und die geführte bzw. reine Greedy-Auswahl (`guided81`, `greedy81`). `issues` kennzeichnet unvollständige oder widersprüchliche Ereignisse. Eine Datei mit mehreren Prozessen getrennt auswerten. Nur die Feldtests vergleichen Anfragen einzeln mit der tatsächlich zurückgegebenen Antwort.

`phases.*.handles81` zählt unter Windows die offenen Handles des Engine-Prozesses. `first` und `last` sind die zeitlich ersten und letzten gültigen Stichproben der jeweiligen Phase. `samples` mit `window_samples81` vergleichen. Fehlende Messungen bleiben unbekannt. Ein Anstieg allein belegt kein Speicherleck. Es gibt keine automatische Umschaltung auf einen anderen Treiber.

Bei `--list-devices` prüft der G88-Adapter zuerst EXE und HIP-DLL. Bei einer eindeutig zugeordneten AMD-GPU begrenzt er die HIP-Angaben auf den dedizierten Speicher. Der freie Betrag berücksichtigt zusätzlich den globalen Verbrauch und das verbleibende DXGI-Budget. Die 4 GiB Startreserve werden erst bei der Freigabe abgezogen. `source=hip_unverified` bezeichnet Rohwerte ohne eindeutige Windows-Zuordnung. Bei fehlendem Verbrauchszähler meldet G88 für die erkannte GPU vorsorglich 0 frei. Die Startprüfung läuft unabhängig davon.

In PowerShell aus dem entpackten Hauptordner lässt sich die Konfiguration ohne GPU-Start prüfen. Den Beispielpfad an die erste lokale GGUF-Datei anpassen.

```powershell
.\Adapter\llama-server.exe --memory-plan -m "D:\Modelle\erste-Datei.gguf" -c 131072
.\Adapter\runtime\python.exe -I .\Adapter\diagnose.py "D:\Logs\studio.log"
```

Der zweite Befehl erzeugt eine bereinigte Zusammenfassung auf der Konsole. Die Phasen load, ready, prepare, chat und idle trennen Aufnahme, Zählung, Generierung und Leerlauf. Bei Direktbetrieb gibt es nur die grobe Phase direct. Fehlende GPU-Zähler sind unbekannt. Gemeinsamen GPU-Speicher nicht zum RAM addieren. In `memory_sampled` stehen die Extremwerte abgeschlossener Messfenster je Phase. `gpu_pairs` zählt Messpunkte mit beiden GPU-Zählern. Die Beobachtung ist kein garantierter Schutz vor einem Systemstillstand.

`--cache-ram-mib` begrenzt Checkpoints im Hostspeicher, 0 bedeutet hier aus. `--cache-reserve-mib` nur zusammen mit einer expliziten Obergrenze verwenden. Der Studio-Alias `--cache-ram` bzw. `-cram` akzeptiert auch auto. G89 wählt für Nano standardmäßig bis zu 2048 MiB und lässt mindestens 8192 MiB Hostreserve. Als einzige größere Stufe erlaubt das geprüfte Nano-MTP-Paket explizit 4096 MiB. Diese Stufe reserviert den vollen Seitenpool vor Bereitschaft. Studio für den Normalbetrieb auf auto lassen. Seit G82R1 deaktiviert der Adapter für Qwen4 die zusätzlichen RAM-Checkpoints mit und ohne Strict. Die automatische Platzierung ohne Strict bleibt unverändert. G88 mit Nano verlangt selbst bei abgeschaltetem Cache 1 GiB Zusatzreserve und vor dem Start 512 MiB weiteren Spielraum. G81 und Qwen4 mit StrictVRAM behalten ihre frühere Zusatzreserve von 2 GiB. Bei `event=backing_limited reason=commit_reserve` begrenzt die Engine den optionalen Cache. `event=strict_vram result=deny` bezeichnet dagegen eine abgelehnte Zuteilung.

Für eine strikte Vorschau `--memory-plan --strict-vram` verwenden. `--memory-check` statt `--memory-plan` prüft zusätzlich die Windows-Kapazität ohne Modellstart. Ein positives Ergebnis ist keine Speicherreservierung. Batch, Threads, Fit, KV-Typ und Flash Attention werden als Gufo-eigene Entscheidungen ausgewiesen. Gufo ignoriert die alte Draft-Tiefe, der Adapter lehnt deshalb feste Draft-Limits ab.

## Falls Studio mmproj-F16.gguf auswählt

Der häufigste Fall beim Wechsel von llama.cpp ist ein Ordner mit beiden Projektoren. G88 prüft den ersten Attention-Tensor. Bei der lokalen Standarddatei `mmproj-F16.gguf` mit echtem F16-Gewicht nutzt der Studio-Adapter automatisch die eindeutig passende `mmproj-BF16.gguf` aus dem Modellordner. Die Auswahl erscheint als `G88 projector=local attention=BF16`. Studio unterscheidet in der Kommandozeile keine manuelle und automatische Auswahl derselben Standarddatei. Anders benannte und externe Dateien sowie der Direktstart werden nicht umgeleitet.

Fehlt die Datei, [Nano-Projektor aus dem von Gufo festgelegten Unsloth-Stand herunterladen](https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF/resolve/25d0e9572ce7fec24a70273d1b1e745f5f052290/mmproj-BF16.gguf). Neben die MTP-Datei im zugehörigen Nano-Ordner legen. Die vorhandene F16-Datei kann bleiben. Umbenennen ändert das Format nicht. Die [Gufo-Vorgabe](https://github.com/Griggelor/OwnGufo/blob/studio/src/models/nemochonk_nano/models.lock.json) nennt 3.375.479.264 Bytes und SHA-256 `6bbdcc3e5c69bc909d19fbd9f7eaaf35096018354398ec723198d932b0b1087b`. Der Adapter lädt keine Gewichte herunter. Gufo prüft nach der Vorauswahl alle weiteren Tensoren.

## Weitere lokale Modelle

Für den gleichen Ordnerwähler und den Direktstart erkennt der Adapter zusätzlich drei Profile aus den Gufo-Manifesten. Jeweils das erste Teilstück auswählen. Modell, alle Teile und der eigene BF16-Projektor müssen lokal vorhanden sein. DFlash2 wird im Modellordner, neben den Teilen oder in den Unterverzeichnissen `DFlash2` und `dflash` gesucht. MTP darf auch in `MTP` liegen. Fehlt DFlash2 und ist ein passender MTP-Kopf vorhanden, verwendet der Adapter bei den beiden Q4-Profilen diesen. Die Auswahl erscheint im Log. Ein fehlender oder mehrdeutiger Pflichtbestandteil führt zum Abbruch.

| Profil und Direktalias | Hauptdateien | Drafter |
|---|---|---|
| [Flash Next](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/qwen38_flash_next/extension.json) · `gufo-flash-next` | Qwen3.8-Flash-Next UD-Q4_K_XL, vier Teile | `Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf` |
| [Qwen4](https://github.com/gufo-org/gufo/blob/v0.45.0/src/models/qwen4_35b_a3b/extension.json) · `gufo-qwen4-q4` | Qwen4-35B-A3B UD-Q4_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen4-35B-A3B-Q8_0.gguf` |
| `gufo-qwen4-q8` | Qwen4-35B-A3B UD-Q8_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` |

Die genauen Basenamen stehen in [gufo_model.py](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/gufo_model.py). Die Nummerierung lautet etwa `-00001-of-00004.gguf`. Pro Modellfamilie ein eigener Ordner für den jeweiligen Projektor. Ein vorhandenes EXL3-Modell kann so nicht geladen werden. Die oben beschriebenen Nano-Samplingwerte gelten nur für Nano.

## Optionaler Direktvergleich

Bei entladenem Modell `Adapter/Gufo-Direct.exe` doppelklicken. Das erste GGUF-Teilstück im Windows-Dateidialog wählen. Im normalen OpenAI-kompatiblen Anbieter von Studio `http://127.0.0.1:8091/v1` und Modell `gufo-nano` wählen. Gufo ignoriert den API-Schlüssel. Wenn die Oberfläche einen Wert verlangt, einen Platzhalter verwenden. Keine Zugangsdaten eintragen. Fenster zum Entladen schließen. Dieser Weg lässt Gufo HTTP selbst bedienen und umgeht die Übersetzung und die zusätzliche Zählung des Ordnerwegs.
