# G88 · Qwen4-Sprachprobe und separater Q8-Langtest

[Q01 bis Q03](../../BACKLOG.md) · [Prüfprogramm](../../qwen88.py) · [SHA-256-Pins](../../model85.py) · [Hosttests](test_qwen88.py)

Alle anderen Modelle vor dem Test entladen. Das Programm prüft vor dem ersten Start beide GGUF-Teile, Drafter und BF16-Bildprojektor lokal mit SHA-256. Die Q4-Revisionen `400b9113d44d` und `b068eeccbecf` haben dieselben Dateinamen. Für Q8 ist ausschließlich die zweite Revision (Dynamic 3.5) mit DFlash2 zugelassen. Bei einem Speicherstopp, falschem Modell oder fehlendem Pfadnachweis keine größere Last starten.

**Sprachprobe.** `Adapter\Qwen4-Sprache.cmd` ausführen und Teil 1 auswählen. Dieselbe Probe für die zweite Konfiguration wiederholen. Die vier Aufgaben laufen zuerst greedy und dann mit Temperatur 0,6, Top-k 20, Top-p 0,95 und Seed 88. 8.192 Kontextpositionen, 512 Denktokens und höchstens 1.024 Ausgabetokens. Zum Vergleich der bereinigten Berichte im Adapter-Ordner ausführen.

```bat
runtime\python.exe -I -B runtime\qwen88.py --check-install
runtime\python.exe -I -B runtime\qwen88.py --compare A.json B.json
```

Der erste Aufruf läuft ohne Modellstart. Der zweite vergleicht dieselben synthetischen Aufgaben bei gleicher Engine, HIP-Bibliothek und Promptlänge. Er zeigt je Kanal und Aufgabe abweichende Zähler. Eine geänderte Konfiguration allein belegt keine Ursache. Q4 verwendet bei gemeinsam installierten Draftern DFlash2. Für einen isolierten MTP-Versuch ist der direkte Aufruf `runtime\python.exe -I -B runtime\qwen88.py --model "Teil1.gguf" --mtp-model "MTP.gguf"` möglich. Diese Form startet die Messung direkt. StrictVRAM setzt einen Drafter voraus. Ein echter Kontrolllauf ohne Drafter bleibt offen. Null Vorschläge in einer Antwort belegen keine Abschaltung.

Die Auswertung trennt sichtbare Antwort und `reasoning_content`. Sie zählt Han-Schriftzeichen, meldet den ersten unerwarteten Fund als nullbasierten Zeichenindex und zieht in der Zitatkontrolle genau ein verlangtes Vorkommen pro Kanal ab. Ersatzzeichen und wörtliche Unicode-Escapes sind separate Hinweise. Ungültige Unicode-Skalarwerte stoppen den Lauf. Han-Schriftzeichen sind kein eindeutiger Sprachbeleg. Der Prosatest prüft nur drei Schlüsselwörter. Die übrigen Aufgaben prüfen den erwarteten Text. Fehlende Denkbelege, abgeschnittene Antworten und echte Draft-Anfragen erscheinen getrennt. Es werden weder Antworttexte noch Tokenfolgen oder Modellpfade exportiert.

**Q8-Langtest.** Nach erfolgreicher Kurzprüfung separat `Adapter\Qwen4-Q8-Lang.cmd` starten. Ein Slot bei 131.072 Positionen. Der kurze Kontrollsatz muss stimmen und Vorschläge erreichen. Danach folgen ein auf 128.000 frische Eingabepositionen kalibrierter Zahlenabruf, ein eigener synthetischer Bildchat mit roter und blauer Hälfte, die Folgefrage, Prozessende und ein neuer Start mit Kontrollsatz. Der Test verlangt unter anderem den getrennten BF16-Zielkopf und Q8-Draftkopf, deaktivierte RAM-Checkpoints auf drei Protokollebenen, tatsächliche Bildkodierung und die Speicherzusammenfassung. Eine Bildfolge mit 128k Kontext ist damit nicht geprüft.

Die Dateien `Qwen4-G88-Sprache-*.json` und `Qwen4-G88-Lang-*.json` liegen neben dem Starter. `measured` steht für eine abgeschlossene Messung. `approved` bleibt falsch. Vor einer Änderung an Router, Engram oder Projektionen müssen die Gerätewerte, Antwortqualität und der [isolierte Qwen92-Test](../../lab92/hip/README.md) vorliegen.

**Hostprüfung.** Im Studio-Integrationsverzeichnis `python3 -B lab98/qwen/test_qwen88.py -v` ausführen. Acht Tests mit echtem Studio-HTTP-Adapter, kontrolliertem Kindprozess und simulierten Engine-Antworten bzw. Speicherzählern. Die Langkalibrierung verwendet einen synthetischen Zähler. Windows, echte Gewichte und Radeon bleiben separat zu prüfen.
