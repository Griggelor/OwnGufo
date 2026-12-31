# Optionaler Gerätetest für die Q8-Projektion

Der Test vergleicht auf einer gfx1151 mit Wave32 die beiden Formen des Nano-Zielkopfs. A führt den bisherigen Kernel mit vier Tokenplätzen und drei Ausgaben aus. B nutzt genau drei Plätze. Beide verwenden dieselben Q8-Gewichte, Skalen im FP16-Format und drei verschiedene FP32-Eingaben. Die Matrizen entstehen synthetisch. Der Test lädt weder ein Modell noch Nutzerdaten. Nach dem letzten Vergleich bleiben die Puffer außerhalb der Zeitmessung zwei Sekunden für die Windows-Speicherbeobachtung sichtbar. Die vier Gerätepuffer beanspruchen rund 896 MiB zuzüglich Laufzeit und Treiber.

## Build und Start

Aus dem Studio-Ordner auf einem G86- oder G87-Quellbaum erzeugen. Das Programm prüft vier LF-normalisierte Quellhashes vor dem Schreiben. Der unveränderte Upstream enthält die in G83 eingeführte Gewichtsladung `LoadOnce` noch nicht.

```powershell
python -IB lab96/head/device.py <Quellbaum> --emit-hip build/kernel-lab/head96.hip
```

Der erzeugte Quelltext enthält die produktiven Funktionen einschließlich `GemvQ8Kernel`, `GemvQ8Rows` und `WaveSum`. Er benötigt nur die Standardbibliothek und das HIP-SDK. Wie im Studio-GPU-Labor 86 mit TheRock 10.1, clang-cl, C++20, `/DNOMINMAX`, `/clang:-O2`, `/clang:-ffp-contract=off` und `/clang:--offload-arch=gfx1151` übersetzen. Die Importbibliothek von amdhip64 einbinden. G86 und G87 ergeben denselben HIP-Quelltext mit SHA-256 `e8669c61c1c717209a9128b685ff36699082b17791f3ff04dcbb54b48429c510`. Die fertige EXE hat eine eigene Prüfsumme.

- `head96.exe --check-install` gibt `HEAD96 READY` aus. Der Testcode ruft dafür keine HIP-Funktion auf.
- `head96.exe --run` wählt das erste als gfx1151 mit Wave32 gemeldete Gerät. Für vergleichbare Zeiten andere GPU-Last vorher beenden. Alle anderen Argumentfolgen enden mit Fehlercode 2.
- Geräte-, Rechen- oder Zeitfehler führen zu Fehlercode 1 und einer Diagnose auf stderr. Nur ein erfolgreicher Lauf liefert eine einzelne JSON-Zeile auf stdout mit dem Marker `OWNGUFO_HEAD96_GFX1151_ABBA_V1`.

## Prüfung und Auswertung

Ein ungemessener ABBA-Durchgang wärmt beide Formen auf. Fünf weitere Durchgänge liefern je zehn GPU-Zeiten in Millisekunden. Für Durchgang i ab null gilt die Reihenfolge `a_ms[2*i]`, `b_ms[2*i]`, `b_ms[2*i+1]`, `a_ms[2*i+1]`. Ein HIP-Ereignispaar umschließt jeweils einen Kernel. Initialisierung, Vergleiche und Rückkopien liegen außerhalb. Die vier Ziele eines Durchgangs sind getrennt und vorab mit NaN-Bitmustern gefüllt. Jede Form verwendet 16.384 Blöcke mit je 256 Threads.

Alle 24 Ergebnisse müssen je 786.432 endliche Logits enthalten. Der Test vergleicht die Bits aller drei Zeilen mit dem ersten A-Ergebnis und prüft unabhängig pro Zeile den ersten und letzten Vokabeleintrag sowie eine unbeschriebene vierte Zeile. Im ersten B-Ergebnis kippt er anschließend in der Hostkopie das niedrigste Bit des letzten Werts der dritten Zeile. Genau eine Abweichung muss auffallen. `checked` gibt die Zahl der geprüften Logits je Start an. `mismatches` bezeichnet Unterschiede vor der absichtlichen Mutation.

Der Vergleich isoliert die beiden Kernel mit festem Datensatz. Er belegt weder die Pfadwahl in Studio noch eine schnellere Gesamtausgabe. Die Generierung und der Ablauf mit simulierten HIP-Aufrufen wurden lokal geprüft. Die [Kompilierung unter Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52972645359) ist bestanden. `Adapter/Nano-Head.cmd` im [G87-Paket](../../PORTABLE.md) startet das Programm. Im [ersten 8060S-Lauf](../../G87.md#feldmessung-auf-der-8060s) wurden alle 24 Durchgänge bestätigt. Null Abweichungen vor der erkannten Mutation. Median A 3,699 ms und B 3,619 ms. Den möglichen Einfluss der Reihenfolge bei Bedarf mit BAAB als Gegenprobe testen.
