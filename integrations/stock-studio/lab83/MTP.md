# Labor 83 · Abhängige Greedy-Schritte auf gfx1151

**Entscheidung vom 27.12.2026.** [MtpChain83](mtp83.hip) bleibt ein isolierter Versuch mit synthetischen Kandidaten. Der Testprozess lädt keine Gewichte und ändert keinen Modellzustand. Die [G81-Engine](../G81.md) bleibt unverändert. Temperatur null genügt nicht als Nachweis, dass eine Anfrage den reinen Greedy-Pfad nimmt. Ein gesetztes Denkbudget oder Werkzeugregeln können [geführte Auswahl](../lab81/README.md) erfordern.

## Versuchsfrage

Kann die GPU für die ersten drei tatsächlich benötigten Greedy-Köpfe die nächste Token-ID selbst einsetzen und Zwischenergebnisse gesammelt zurückgeben? Der Versuch muss die Zahl der Übergaben gegenüber einer Einzelrückgabe senken, ohne zusätzliche Köpfe, andere Reihenfolge, veränderte Wahrscheinlichkeiten oder eine andere Baumentscheidung. Erst ein Gerätevergleich kann zeigen, ob die zusätzlichen Bytes und der Kontrollaufwand den Zeitgewinn aufzehren.

- [Gufo 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_engine.cpp#L3612-L3663) erzeugt pro Kopf verborgenen Zustand und eine Shortlist, wählt Top-K nach Wert und bei Gleichstand nach kleinerer Listenposition, synchronisiert und kopiert IDs und Logits vom Hostpuffer. Im Versuch ersetzt ein von der vorigen Gewinner-ID abhängiger Generator das Netz. 32 Einträge mit acht verteilten Gewinnern und 24 Ablenkern bilden die kleine Testliste. Je eine Lane berechnet einen Eintrag und dessen Rang. Die Rangbildung ist für diese kleine Liste ausgelegt.
- [chain83.hpp](chain83.hpp) verwendet die konservative Schranke aus [G80R2](../lab80/gap80r2.cpp). Nur in der ersten Gruppe und bei vollständiger Stoppmenge darf der Kernel nach dem ersten Schritt ab 45 Prozent und nach dem zweiten ab 4.000 Hundertstelprozent fortfahren. Reihenlimit, Stopp-ID 0, eine weitere frei gewählte Stopp-ID und die Obergrenze von drei Köpfen gelten zuerst. Die Weitergabe innerhalb der Wave benötigt keine Rückfrage an den Host. Unbekannte Stoppmenge führt zu Einzelrückgaben. Geführte, gekoppelte und andere Auswahlverfahren sind im Versuch nicht zugelassen.
- Die [unabhängige skalare Testfunktion](../lab80/draft80r.cpp) berechnet die erwarteten acht Kandidaten unmittelbar. [oracle83.hpp](oracle83.hpp) enthält die aus dem geprüften Quellstand extrahierten Funktionen `GreedyDraftPick`, `DraftAcceptance`, `VerifyPlanner` und `RunNemoChonkTreeStep`. Sie behalten die Entscheidung über Entwurfszahl, Alternativen, Reihenfolge, Positionen, Annahme und Ausgabe. Die Hauptmodellvorhersage und `AcceptTree` sind Testdoubles. [check_source.py](check_source.py) vergleicht den eingebetteten Stand mit einer erneuten Extraktion und prüft die Schrankenintervalle.
- [suite83.hpp](suite83.hpp) prüft jedes Eingabetoken, acht geordnete IDs und alle 32 Float-Bits pro Logit, auch für verworfene Vorschläge. Der vollständige Ergebnisvergleich umfasst Verifikationszeilen, Positionen, Modus, akzeptierte Zeile, Anzahl der Vorschläge, Aufrufe und Ausgabetoken. Unerwartete übrige Vorschläge machen den Test rot.
- Jede Gruppe erhält eine neue laufende Nummer. Der Host prüft Fehler, Nummer, Startschritt, Anzahl, Verkettung und Stopps vor der ersten Nutzung. Bei Fehler oder simuliertem Abbruch wird die Gruppe verworfen. Ein neuer Versuch beginnt ohne gültige Restzeilen. Ein echter HIP-Fehler beendet die Prüfung. Der Versuch hat keinen produktiven KV-Cache, keine echte MTP-Rücksetzung und keinen asynchronen Abbruch im laufenden Kernel.

## Reproduktion

Befehle ab `integrations/stock-studio/lab83`. Für die optionale Quellprüfung zeigt `CLEAN` auf Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518 mit unveränderten LF-Dateien. Die Builds verwenden den lokalen Header.

```bash
python3 -B check_source.py "$CLEAN"
g++ -std=c++20 -ffp-contract=off -pedantic -Wall -Wextra -Werror -O3 -DNDEBUG host83.cpp -o host83
./host83
g++ -std=c++20 -ffp-contract=off -pedantic -Wall -Wextra -Werror -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie host83.cpp -o sanitize83
ASAN_OPTIONS=detect_leaks=0 ./sanitize83
```

Windows mit HIP-SDK und der gebundenen Laufzeit. Ohne expliziten Modus bricht die EXE ab. `--host` ruft keinen HIP-Operator auf. Der separate Gerätemodus `--run-gfx1151` prüft Architektur und Wave32 vor der Allokation. Für den Feldversuch den überwachten Paketstarter verwenden.

```powershell
hipcc -std=c++20 -O3 -ffp-contract=off --offload-arch=gfx1151 mtp83.hip -o mtp83.exe
.\mtp83.exe --host
```

## Nachweise und Grenzen

Linux, GCC 14.2.0. Der ursprüngliche G80R2-Test und die erneute Extraktion bestanden. Je 32.000 simulierte Fälle pro Variante über 100 Verteilungen, acht Fenster, acht Stoppkonfigurationen und fünf Vorhersagemuster. Release etwa 0,09 s und ASan/UBSan etwa 1,67 s für den Hosttest ohne Compiler. Ein erster Sanitizer-Lauf brach in LeakSanitizer unter Prozessverfolgung ab. Der Wiederholungslauf erlaubt keine Aussage zur Leckfreiheit.

| Hostprüfung | Einzelabruf | Verkettung |
|---|---:|---:|
| Berechnete Köpfe | 51.790 | 51.790 |
| Simulierte Übergaben | 51.790 | 30.040 |
| Unverbrauchte Köpfe | 0 | 0 |

Die Reduktion um 42,0 % gilt für das gesamte synthetische Korpus. Zusätzlich zehn gezielte Fehler und drei Rückfälle bei unbekannter Stoppmenge je geprüfter Umgebung. Die Fehler betreffen die drei Kopfgrenzen, Abbruch vor Veröffentlichung, alte Nummer, falschen Schritt, falsches Folgetoken, zu große Anzahl, NaN und nachträglich eingesetztes Stoppzeichen. Nach jedem Fehler wird derselbe Speicherpfad erneut geprüft. Vier lokale Mutationen der Gleichstandsregel, Folgetokenwahl, zweiten Schwelle und Stoppprüfung schlugen wie erwartet fehl. Eine einmalige Nachbildung der Kernelbarrieren mit 32 CPU-Threads prüfte 80 weitere Fälle, 148 Köpfe, 80 Übergaben und die Fehlerfälle. Diese Nachbildung ersetzt keine HIP-Ausführung.

**Sollwerte je Gerätepass.** Eine kleinere Teilmenge mit den ersten acht Verteilungen hält den Windows-Lauf kurz. A und B verwenden denselben Kernel und dieselbe Eingabereihenfolge. Nach je einem vollständigen Aufwärmlauf folgen A–B–B–A. Jede Übergabe ist ein Kernelstart mit einer synchronen D2H-Kopie. Die Baseline im Versuch unterscheidet sich damit vom gemappten Ausgabepuffer in Gufo.

| Soll für 2.560 Fälle | Köpfe | Übergaben | D2H-Bytes |
|---|---:|---:|---:|
| A · einzeln | 4.150 | 4.150 | 348.600 |
| B · verkettet | 4.150 | 2.440 | 444.320 |

Der Host reserviert die maximale Rückgabegröße jeder Gruppe vor dem Start. Daher stehen 41,2 % weniger Übergaben rund 27,5 % mehr übertragenen Bytes gegenüber. Die Ausgabe ist eine JSON-Zeile mit Schema `mtp83.v1`. Erfolg erfordert Exitcode 0 und `ok=true`. `cases`, `heads`, `single` und `chained` beziehen sich immer auf die Hostprüfung. Nur bei `backend=gfx1151` stehen die Geräteergebnisse in `gpu_*` und die vier Einzelmessungen in `runs`. `us` ist die Laufzeit des gesamten Testpasses einschließlich Hostreferenz und Vergleichen. Die Zeitwerte sind weder Modellgeschwindigkeit noch reine GPU-Zeit.

**Nächste Entscheidung.** Vor einer Übernahme müssen die kalte Bildanfrage ausreichende Greedy-Beteiligung und tatsächlich mögliche Übergänge zeigen und beide Messpaare einen Vorteil ergeben. Auch dann erfordert die Modellintegration separate Nachweise für echten Hidden-State, KV und MTP-Zeilen, vollständige Stoppmengen, alle Rücknahmetiefen, Fehler nach Teilfortschritt, Abbruch, Fortsetzung und Zeit bis zur korrekten Antwort. Das Labor erteilt keine Freigabe für diese Integration.
