# G89 · Einzelversuche mit MTP und Wörterbuch

Im Adapterordner `python -B policy89.py` ausführen und einen Studio-Einzelbericht ins Fenster ziehen. Mehrere Dateipfade als Argumente sind möglich. Jeder Bericht wird getrennt ausgewertet. Für die Installationsprobe dient `python -B policy89.py --check-install`, für den Quelltest `python -B -m unittest -v test_policy89`. Das Werkzeug liest lokal und ändert weder Einstellungen noch Dateien.

Verwendbar sind kurze und lange Studio-Beobachtungen mit unveränderter Auswahl, einer abgeschlossenen Anfrage, 32 bestätigten Feldern und linearen MTP- und Kopierschritten. Der Adaptervertrag bleibt G88. Die Auswertung gleicht Anfrage, Quellen, Präfixe aus G83, Zielbreiten und Trefferklassen aus G87 sowie Einzeltiefen aus G88 ab. Fehlende oder widersprüchliche Belege sperren die Empfehlung. Der alte G88-Fehler `native88_marker` allein lässt die genaue Fehlerquelle offen. Beim neuen Teilprofil `trial88_gpu_coverage` muss auch die Zuordnung der ausgeschlossenen GPU-Proben zu den Schritten stimmen. Beide bleiben Diagnosen. GPU-Zeiten fließen in keine Entscheidung ein.

## Befund am 01.01.2027

Die beiden getrennten G88-Studio-Läufe hatten den Markerfehler. Alle Werte beziehen sich auf die bisherige Auswahl. Angenommene Vorschläge und gezogene Vorschläge sind keine unabhängigen Versuche.

| Beobachtung | Kurz | 128.000 frische Eingabetokens |
|---|---:|---:|
| Kopie 8–11, angenommen / angeboten | 34/48 | 58/78 |
| Kopie 12–15, angenommen / angeboten | 1/15 | 7/42 |
| Kopie 12–15, Ablehnung an Position 1 / dort geprüft | 4/5 | 9/14 |
| Kopie 16–32, angenommen / angeboten | keine | 70/70 |
| Bezahlte und verworfene MTP-Folgezeilen | 62 | 69 |
| Davon mit messbarer Überlappung | 60 | 66 |
| Mittlere Überlappung dieser Zeilen | 25,90 % | 13,89 % |
| Obergrenze für mögliche zusätzliche Übernahmen durch worth an diesen beobachteten Stellen | 18 | 17 |
| MTP jenseits von Tiefe drei, angenommen / berechnet | 2/9 | 1/7 |

## Reihenfolge für Einzeltests

1. **lookup** priorisieren, wenn alle Treffer der Klasse 12–15 drei Vorschläge liefern und mindestens die Hälfte der Prüfungen an Position eins scheitert. Diese Heuristik ordnet Versuche auch bei kleinen Stichproben. Erst im Versuch belegen `trials`, `via_mtp` und `dispatched` die Eignung, Auswahl und Ausführung. Andere Trefferklassen getrennt kontrollieren.
2. **worth** prüfen, wenn gültige verworfene Folgezeilen ab der Schätzklasse 0,20 vorkommen. Da die Reichweite höchstens eins ist, fallen kleinere Klassen sicher heraus. Die verbleibende Anzahl ist eine Obergrenze für die beobachteten Stellen. Weder das Produkt aus Reichweite und Schätzung noch Änderungen späterer Schritte lassen sich aus den Klassen rekonstruieren. Im Versuch tatsächlich erhaltene Zeilen über `choice.retain` belegen. Überlappung beschreibt eine Verteilung, keine erfolgte Annahme.
3. **next3** nachrangig prüfen, wenn jenseits der dritten Zeile bezahlte Arbeit ohne Annahme vorkommt. Die Auswertung zeigt auch die entsprechenden Zähler für **next1** und **next2**. Eine feste Tiefe kann vor der Grenze zusätzliche Berechnungen auslösen und bisherige Annahmen nach der Grenze verlieren.

Jeden Schalter getrennt mit unveränderter Kontrolle vergleichen. Bei geänderten Vorschlägen können sich Zufallsfolge, Ausgabelänge und Folgearbeit ändern. Qualität, Pfad, Streuung sowie Gesamtzeit für vollständige korrekte Antworten auf weiteren Aufgaben und Seeds prüfen. Kein automatischer Wechsel des Standards. Der Windows-Gerätetest bleibt offen.

## Genauere Gegenprobe in neuen Profilen

G89 zählt bei den schon bezahlten, gültigen und später verworfenen Folgezeilen das Produkt der vorherigen Reichweite mit der bedingten Schätzung. Das entspricht dem Kriterium der nativen Option `worth`. Beide Größen liegen im Ereignis auf Millionstel gerundet vor. Das Intervall 0,199998 bis 0,200002 bleibt für die Entscheidung unsicher. Eine einzelne Schätzung unter 0,20 kann bei einer Reichweite bis eins die Schranke nicht überschreiten. Die Gruppen über, unter und auf der Grenze bleiben getrennt. Ihre Summen müssen zur Anzahl gültiger Verwerfungen und zu den verwertbaren Verteilungen passen. Nur erreichte, auswertbare Ziele tragen zur Überlappung bei. Das ist eine Gegenprobe für den beobachteten Verlauf. Eine zusätzliche Ziehung würde nachfolgende Zufallszahlen und Modellzustände beeinflussen.

Mit dem Schalter `--experiment plain-worth` läuft der Test ABBA ohne Schrittprotokoll. Die Engine meldet den gewählten MTP-Modus einmal. Eine genaue Zahl tatsächlich geretteter Folgezeilen erfordert den gesonderten instrumentierten Versuch `--experiment worth`.
