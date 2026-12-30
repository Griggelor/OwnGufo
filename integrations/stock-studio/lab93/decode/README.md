# G84 · Adaptive Nano-Entwürfe

[Overlay](../../native84/decode.py) auf dem G83-Baum für Gufo `4da5cd873eee8af0baa9ff267770fa9ea1119518`. Die sechs geprüften Quellen liegen unter `src/models/nemochonk_nano`. Das Overlay lässt sich nach `native84/prefill.py` anwenden. Alle Eingänge werden vor dem ersten Schreiben geprüft. Nur auf eine entbehrliche Arbeitskopie anwenden.

## Auswahl und Grenzen

G83 verwendet in einer einzelnen Guided-Anfrage den Baumplaner. Für den nächsten noch unbekannten MTP-Schritt setzt dieser die Annahmewahrscheinlichkeit mit 0,60 an. G84 erprobt in der StrictVRAM-Einzelspur ab dem dritten Schritt die Werte 0,50 und 0,70. Diese Werte sind Versuchseinstellungen. Die Entscheidung beruht weiter auf der geschätzten Wahrscheinlichkeit, die nächste Zeile zu erreichen, und den bisherigen Zeilen- und Draftkosten.

| Letzte zwei aufeinanderfolgende Baumrunden mit je mindestens zwei Vorschlägen | Annahme für den nächsten unbekannten Schritt |
|---|---:|
| Jeweils weniger als zwei Vorschläge angenommen | 0,50 |
| Jeweils alle Vorschläge angenommen | 0,70 |
| Sonst, auch nach einer Unterbrechung | 0,60 |

Eine volle Zweierkette zählt als Erfolg. Das Ende der Kette gilt nicht als Ablehnung eines unbeobachteten dritten Vorschlags. Erzwungene Fortsetzungen, andere Vorschlagsquellen und zu kurze Ketten löschen die Baumserie. Die beiden ersten MTP-Schritte, das Kostenmodell für die Auswahl der fertigen Kette oder Verzweigung und die Grenze von acht Zeilen bleiben erhalten. Die Erweiterung kurzer exakter Kopien von drei auf bis zu sieben Vorschläge ist bei Guided und Coupled nach zwei vollständig bestätigten Kopien mit mindestens je drei Vorschlägen möglich. Der Batchplaner entscheidet weiterhin über die tatsächlich übernommenen Zeilen. Die Rückmeldung gehört dem jeweiligen Slot und wird an den bestehenden G73-Grenzen verworfen.

Die Steuerung liest weder Uhr noch Tokeninhalte. Sie wirkt bei Greedy, Guided und Coupled ohne Logprobs im seriellen StrictVRAM-Pfad. Der direkte p/q-Samplingpfad, erzwungene Token, die Berechnung der Zielvorhersage, Ablehnung, Korrektur und Rücknahme bleiben unverändert. Mehrere Sitzungen und die übrigen Modi erhalten keine Erweiterung. Das ist eine Hypothese zur Laufzeit bei unverändertem Zielverfahren. Der vollständige numerische Vergleich auf der Radeon steht aus.

## Reproduktion

Ab `integrations/stock-studio` mit einer G83-Quellkopie in `G83` ausführen. Die Prüfung erstellt und entfernt ihre eigene Arbeitskopie.

```bash
python3 -B lab93/decode/run.py "$G83"
ASAN_OPTIONS=detect_leaks=0 python3 -B lab93/decode/run.py "$G83" --sanitize
```

[Prüfer](run.py) und [C++-Gegenprobe](probe.cpp) kompilieren die tatsächlichen G83- und G84-Baumplaner, die Baumverifikation, die G84-Einstiegsentscheidung, Rückmeldung und Kopiersuche einschließlich `Begin`. Modell, GPU, Zielvorhersage, Sampler, Sitzung und die erzwungene Folge sind Testdoubles. Die Zielvorhersage liefert die nächste Position und an einer veränderlichen Stoppstelle ein Ende. Geprüft werden Ausgabepräfix, Rücknahmezeile, Zeilenbudget, Veränderungsrichtung, neutrale Übereinstimmung der Aufruf- und Zeilenzahlen mit G83, Kopierlänge, p/q-Kopiergewichte, erzwungene Kette und Rücksetzung. Veränderte Quellen und doppelte Anwendung scheitern vor dem Schreiben. CRLF-Eingaben funktionieren.

Linux x86-64, GCC 14.2.0, C++20. Optimiert 2,75 s und ASan/UBSan 2,70 s einschließlich Kompilierung, jeweils mit und ohne Trace. Beide bestanden. Der erste Sanitizer-Versuch mit LeakSanitizer scheiterte unter Prozessüberwachung, die Wiederholung schloss die Lecksuche aus. Pro Trace-Einstellung 49 Konfidenzen × 5 Zeilenbudgets × 9 Stoppstellen, jeweils G83, neutral, ungünstig und günstig sowie eine erzwungene Fortsetzung, zusammen 8.821 Baumaufrufe. Gegenüber G83 in 342 der 2.205 Fälle weniger MTP-Aufrufe bei ungünstiger Vorgeschichte und in 342 Fällen mehr bei günstiger. In 162 bzw. 72 Fällen sank bzw. stieg auch die Anzahl verifizierter Zeilen. Die neutrale Einstellung stimmte überall mit G83 überein. Alle drei separat eingebauten Mutationen scheiterten erwartungsgemäß. Geprüft wurden ein abgeschaltetes Signal, eine gesperrte Guided-Kopiererweiterung und ein zu früher Einsatz vor dem zweiten MTP-Schritt. Die Häufigkeiten hängen vom künstlichen Raster ab und erlauben keine Durchsatzprognose.

## Geräteprüfung

Mit `OWNGUFO_TRACE73=1` meldet `event=nano_decode84 action=shorter|longer|copy proposed=… accepted=…` eine abweichende Entscheidung nach abgeschlossener Runde. Kürzer oder länger betrifft die MTP-Berechnung. Die fertige Kette kann bei der abschließenden Auswahl trotzdem gleich lang bleiben. `copy` setzt mehr als drei tatsächlich vorgeschlagene Tokens einer erweiterten kurzen Guided- oder Coupled-Kopie voraus. Über `nano_cost79` Tiefe, Zeilen und Zeit je Runde zuordnen. Der normale Betrieb benötigt kein Trace.

G83 und G84 abwechselnd mit gleichem Modell, Kontext, Cache, Seed und Budget vergleichen. Kurze freie Antwort, exakte Wiederholung, Guided mit Werkzeug, erzwungene Ausgabe, EOS, erneutes Laden und Folgefrage einbeziehen. Greedy und gekoppelte Ausgabe tokenweise, p/q-Sampling separat mit gleichem Seed vergleichen. Bei Abweichung die erste veränderte Zielzeile prüfen und die Optimierung nicht freigeben. Messgröße sind Millisekunden je korrektem Ausgabetoken ohne Trace. Akzeptanzquote und Vorschlagslänge allein belegen keinen Vorteil.
