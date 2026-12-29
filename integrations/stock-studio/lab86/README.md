# Labor 86 · Wie die Auswahl des Nano-Drafters auf die Token-Reihenfolge reagiert

[Stand G81R5](../G81R5.md) · [Windows-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52482967780) · [CPU-Sollwerte](cpu.txt) · [Kernelinventar](kernels.json) · [Kontextkopien](copy/README.md) · [Qwen4](qwen/README.md) · [Quellvergleich](upstream.md)

**Der MTP-Kopf darf sich bei der Vorauswahl irren.** Jede Ausgabe muss weiterhin durch das Zielmodell bestätigt werden. Eine bessere Auswahl könnte die Zahl akzeptierter Entwürfe erhöhen. Der hier isolierte Schritt prüft, welche Vorschläge überhaupt für die exakte Q8-Bewertung zur Verfügung stehen. Ob sich mehr nutzbare Tokens je Sekunde ergeben, muss getrennt im Modell gemessen werden.

## Drei Aufteilungen desselben Wortschatzes

[shortlist.py](shortlist.py) liest [die beiden Draft-Head-Dateien](https://github.com/gufo-org/gufo/tree/07845ea9b080a8cc385db3e0661faa05cd445d28/src/models/nemochonk_nano/hip) nach Prüfsummenvergleich ein. Die erzeugte HIP-Datei verwendet dieselben Kernel mit drei Zuordnungen. A belässt die Reihenfolge wie bei G81. B übernimmt `SignRow` aus [Gufo #2652](https://github.com/gufo-org/gufo/pull/2652). C mischt die Gruppennummer per XOR mit den unteren sieben Bits der lokalen Position. Die Rückabbildung wird für jede der 262.144 Zeilen geprüft.

Jede der 128 Gruppen liefert 16 aus 2.048 Zeilen. Die Vorauswahl liest die Vorzeichen der 1.536 geraden Spalten und eine Zeilenskala. Die genaue Auswertung der 2.048 Kandidaten liest alle 3.072 Q8-Werte pro Zeile. Der Test trennt Nutzbreite und physischen Abstand von 3.328 Bytes. Die Skalen sind 1 oder 2. Alle Teilsummen der konstruierten Eingaben sind exakt in FP32 darstellbar. Eine Ganzzahlreferenz bewertet den gesamten Wortschatz, sortiert die Gruppen nach der inversen Abbildung und vergleicht jeden Platz mit einer unabhängigen Vorwärtssuche. Gleichstände folgen dem Platz in der Gruppe.

| Eingabe | Exaktes Maximum | A fortlaufend | B verzahnt | C XOR |
|---|---:|---:|---:|---:|
| 32 benachbarte IDs | 1031 | 1000 | 1031 | 1031 |
| Abstand 128 | 8064 | 8064 | 4096 | 8064 |
| Gleiche XOR-Gruppe | 12255 | 12255 | 12255 | 8256 |
| Dichte Anfrage | 12255 | 215596 | 215596 | 215596 |

Bei den ersten drei Eingaben gewinnt jeweils ein Kandidat durch eine bei der Vorauswahl ausgelassene Spalte. Die Tabelle enthält gezielte Gegenbeispiele. Daraus lässt sich keine Trefferquote für echte Prompts ableiten. A ist eine isolierte Zuordnung, kein Lauf der gesamten G81-Engine.

## Messgrenze und Bedienung

`Adapter/Nano-Shortlist.cmd` nur auf einer freien 8060S nach unauffälliger Nano-Serie separat mit `ja` ausführen. `Adapter/Nano-G81-Short86-*.json` enthält die Eingabebindungen und nach einem vollständigen Lauf die vier Fälle mit je zwei Zeiten pro Variante. Der Versuch fordert 1.536 MiB freien GPU-Spielraum über der bisherigen Reserve an. Die drei Signaturmatrizen samt Skalen, Q8-Daten und kleineren Puffern belegen zusammen etwas über 1 GiB. Ein Gerät mit falscher Architektur oder Wellengröße wird abgewiesen. Der Wächter kann unabhängig vom Ergebnis abbrechen.

Jeder Fall startet mit ABC zum Aufwärmen. Es folgen ABCCBA und ein Abgleich nach jedem Aufruf. 24.576 Referenzplätze, 49.152 im Zeitvergleich und 73.728 insgesamt mit Aufwärmen. Gemessen wird die Hostzeit für `SignScoresChunkTop`, `GatherGemvQ8` und `ShortlistPick` einschließlich Abschlusssynchronisierung. Das Vorbereiten der Matrizen, die Ergebniskopie und die Prüfung von IDs, Logits, Auswahl und Wahrscheinlichkeit liegen außerhalb des Zeitfensters. Die letzten beiden Aufrufe sind in allen Armen identisch. `ShortlistPick` entspricht dem Greedy-Pfad. Geführte Top-K-Auswahl, Grammatik, GPU-Verkettung und Zielverifikation sind eigene Schritte. Zwei Zeitpaare dienen der Vorprüfung. Ein positives Prozent bedeutet längere Laufzeit.

**Geprüft** wurden die CPU-Sollwerte, ASan/UBSan ohne LeakSanitizer, fünf gezielte Defekte, Windows-Bau, statische GPU-Metadaten und die Installationsprüfung. Der erste dichte Test akzeptierte sogar eine genullte Anfrage. Die gemeinsame Referenz verlangt nun sämtliche festen Voll- und Entwurfs-IDs. [faults.py](faults.py) erkennt außerdem doppelte Slots, umgedrehte Gleichstände, übersprungene exakte Korrektur und erneutes Wählen desselben Platzes. [kernel_report.py](kernel_report.py) bindet das Archiv und alle 22 Wave32-Kernel, ohne die EXE zu laden. Keine im Objekt verzeichneten VGPR- oder SGPR-Spills. Der erste HIP-Bau 52482625414 mit einheitlichen Skalen und älterem Zähler ist überholt. Die GPU-Ausführung auf der Zielhardware steht aus.

[history.py](history.py) ist die separate Messung der tatsächlich aktiven Studio-Änderung. Befehle und Versionen stehen in [BUILD.md](../BUILD.md).
