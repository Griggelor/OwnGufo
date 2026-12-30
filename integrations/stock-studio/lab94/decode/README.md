# Nano G85 · Min-p mit Präsenzstrafe

Im Studio-Verzeichnis gegen den vollständig gepatchten G84-Baum ausführen, bevor G85 angewendet wird.

```sh
python3 -B lab94/decode/run.py /pfad/zu/G84
python3 -B lab94/decode/run.py /pfad/zu/G84 --sanitize
python3 -B lab94/decode/run.py /pfad/zu/G84 --rust
```

Der erste Lauf kompiliert den neuen Selektor mit den nativen Sampler-Typen und einer C++-Referenz. Die Rust-Anbindung wird dabei syntaktisch geprüft. Der zweite Lauf ergänzt ASan und UBSan. Der dritte Lauf benötigt den aktuellen Rust-Compiler des Projekts und verwendet die echte Rust-Numerik aus dem Buildbaum einschließlich Ziehung mit `sample_row`, Verifikationsverteilung und Restverteilung. HIP-CollectNear und die Verwaltung des Anfragestatus bleiben Host-Nachbildungen. Die Probe ändert den Eingabebaum nicht.

G84 verwirft die Kandidatenliste bei Top-k 0 mit Präsenzstrafe. Bei Temperatur 1, Min-p 0,01 und Präsenzstrafe 1 kann das Maximum nach Strafe höchstens um 1 sinken. Daher reichen alle Rohwerte bis etwa 5,6052 unter dem Rohmaximum mit zusätzlichem Rundungsspielraum. Der bestehende HIP-Kollektor erfasst sie nach Berechnung des vollständigen Heads. Bei Überlauf über 1024 Kandidaten bleibt die vollständige Zeile maßgeblich. Der kompakte Pfad stellt die Vokabularreihenfolge wieder her, übernimmt den aktuellen Präsenzstatus und verwendet dieselbe FP64-Berechnung und denselben Zufallszustand wie die vollständige Auswahl. Grammatik, explizites Denkbudget, Logprobs, weitere Strafen und Greedy bleiben ausgeschlossen. Die Einstellung high allein setzt kein Budget.

`event=nano_minp85 result=compact` belegt einmal pro Prozess eine berechnete kompakte Verteilung, `event=nano_minp85 result=full` einen Rückfall aufgrund einer unvollständigen oder unbrauchbaren Liste. Marker sind keine Trefferquote. Auf der Zielhardware G84 und G85 mit identischem Prompt, Seed, Verlauf, Kontext, Einstellungen und warmem Zustand abwechseln. Tokenfolge, Akzeptanz und Decode-Zeit getrennt prüfen. Der Aufwand für die zusätzlichen HIP-Aufrufe und die Trefferquote bestimmen den tatsächlichen Nutzen. Ein Hosttest belegt keinen Durchsatzgewinn.

## Messgrenze

`python3 -IB lab94/decode/run.py /pfad/zu/G84 --rust --timing` misst separat, wie lange die Auswahl auf der CPU nach Bereitstellung der jeweiligen Eingabe dauert. Der Test erzeugt eine vollständige Zeile mit 262.144 Logits und Listen mit 16, 128 oder 1.024 Kandidaten. Je Fall werden zwei Aufwärmpaare und 20 Paare in wechselnder Reihenfolge mit jeweils 20 Ziehungen gerechnet. Jeder Durchgang vergleicht die Tokenfolgen per Prüfsumme. Der Gleichheitstest davor bzw. danach vergleicht die einzelnen Token und Wahrscheinlichkeiten direkt.

Die 8.204 Byte große `NearRow` wird im Test außerhalb des Messintervalls erzeugt. Eine vollständige FP32-Zeile belegt 1.048.576 Byte. Die Größen beschreiben die beiden Eingabeformate und keine Messung des realen Speicherverkehrs. GPU-Auswahl, Synchronisation, echte Promptverteilung, Grammatik, Aufbau der bisherigen Tokenhistorie und die Überlaufrate sind nicht im Zeitvergleich enthalten. Das Testprogramm ersetzt die History-Verwaltung und emuliert die Kandidatensuche. Die Rust-Variante verwendet die originale numerische Implementierung aus der Gufo-Basis.

`Nano-Studio.cmd` prüft die Anforderung mit dem realen Adapter und einem festen Datensatz. Nur ein Marker während der aktiven Anfrage zählt. Schon der erste Anker kann den Marker erzeugen. Das belegt keine bestimmte Zahl kompakter Entwurfsprüfungen. Die separate Greedy-Serie bleibt unverändert.
