# Labor 96 · G87

[Ziele, Aktivierung und Auswertung](../G87.md) · [G86 auf der 8060S](../G86.md#feldmessung-auf-der-8060s) · [Vergleichsprojekte](references/README.md) · [Lemonade](references/COMPARE.md)

## Quellstände und Prüfungen

Der [Host-Workflow](../../../.github/workflows/studio-host.yml) erzeugt aus dem festgelegten Gufo-Stand und den früheren Overlays einen G86-Baum. Für G87 folgen auf einer Kopie `native87/lookup.py`, `head.py` und `verify.py` in dieser Reihenfolge. Jeder Schritt prüft die erwarteten Eingaben. Die produktive Windows-Folge steht in [windows-g87.yml](../../../.github/workflows/windows-g87.yml).

Im Verzeichnis `integrations/stock-studio` mit gesetzten Variablen G86 und G87 für die Quellverzeichnisse ausführen.

```sh
export ASAN_OPTIONS=detect_leaks=0
python3 -IB lab96/head/run.py "$G86"
python3 -IB lab96/head/device.py "$G86" --emit-hip before.hip
python3 -IB lab96/head/device.py "$G87" --emit-hip after.hip
cmp before.hip after.hip
python3 -IB lab96/lookup/run.py "$G86" --integrated "$G87" --sanitize
python3 -IB lab96/verify/run.py "$G87"
python3 -IB lab96/verify/sample.py "$G86" "$G87" --rust
python3 -B -W error::ResourceWarning -m unittest discover
```

Der lokale Linux-Prozess unterstützt LeakSanitizer unter der Prozessverfolgung nicht. Bei den entsprechenden Tests bleiben AddressSanitizer und UndefinedBehaviorSanitizer aktiv. Für die Rust-Gegenprüfung benötigt man rustc mit Edition 2024. Ohne `--rust` prüft das Skript die Schnittstelle syntaktisch und führt den unabhängigen C++-Vergleich aus. Im Workflow ist Rust Pflicht.

| Test | Beleg und Grenzen |
|---|---|
| [Verifikation](verify/run.py) | Originale Funktionen für Passbeginn, Einzelzeile, nächste Ziehung, HIP-Marken und Bericht. Gerät und Sampler simuliert. Sechs Prozesse mit verschiedenen Schaltern. Überlauf, ungültige Sieger, bereits ausstehende Bestätigung, einmaliger Verbrauch, Kontextgrenze, fehlende und fehlerhafte Zeitpaare, NaN, Wartefehler und Grenzwerte direkt neben 0,20 und 0,30 |
| [Sampling](verify/sample.py) | Dynamischer Aufruf der tatsächlichen G87-Methode gegen volle Auswahl. 240 erzeugte Zeilen mit je zwei Ziehungen, 200 kompakt und 280 voll. Gleichheit von Token und RNG-Zustand, 1 bis 1.025 Kandidaten, Gleichstände und wiederholte IDs. Die zweite Ziehung muss immer auf die volle Zeile zurückfallen. Der Geräteabruf wird simuliert |
| [Wörterbuch und MTP](lookup/README.md) | Sechs Prozesse mit je 3.000 Vergleichen zum bisherigen Verhalten, Rücksetzung, beide Zeitentscheidungen und Längen über sieben nur im Labor. Mit dem integrierten Planer zusätzlich fünf Entwurfsverteilungen bei drei Budgets. Im Grenzfall erreicht nur der aktivierte Versuch die Ziehung. Eine synthetische sehr sichere Folge liefert fünf Aufrufe in einer Runde |
| [Dreierkopf](head/README.md) | Simulierte HIP-Waves, echter Dispatch und skalare Gegenrechnung. Absichtliche Änderung der dritten Zeile muss auffallen. Auf dem Zielgerät prüft [Nano-Head.cmd](head/device.md) alle drei vollständigen Zeilen der synthetischen Testform |
| [Feldpfad](../test_profile87.py) | Echter lokaler HTTP-Kindprozess mit synthetischer Telemetrie, G87-Bericht und Rekonstruktion des Kurztests. Fehlende Zeiten, unsinnige Breiten, vermischte Schalter, Abbruch nach Zwischenbericht und nicht freigegebene Felder |
| [Referenz](../test_compare87.py) | IPv4-Loopback ohne Modell, zwei API-Pfade, Kalibrierung, Cache, Antwortqualität, fehlerhafter Bericht, falsche Tokenzahlen, Abbruch, Zeitlimit und abgeschnittene Antworten |

## Während der Entwicklung gefundene Fehler

- Bei fünf berechneten MTP-Vorschlägen wäre die anfängliche Grenze drei im Auswerter zu niedrig gewesen. Die feste Obergrenze ist jetzt sieben. Test deckt 4, 5, 7 und den unzulässigen Wert 8 ab.
- Die alte Zeichenfolge für das Head-Ereignis war auch Präfix des neuen Markers. Ein beschädigter G87-Index konnte damit zwei Nachweise aus derselben Stelle lesen. Der Generator und der Leser prüfen nun die Ereignisgrenze. Alte Indizes bleiben kompatibel.
- Ein Test reservierte G87 als unbekannte Generation. Er prüft jetzt die unerlaubte Mischung mit einem G82-Protokoll getrennt von einer unbekannten G88-Identität.
- Die Windows-Speicherbeobachtung liest in Intervallen. Ein schneller synthetischer Lauf könnte vor einem gültigen Gerätesample enden. Der finale Test hält die Puffer nach der Zeitmessung und der letzten Prüfung noch zwei Sekunden bereit. Bei fehlender Speicherbeobachtung bleibt der Lauf ungültig.
- Das Energieprofil in der G86-Serie war unbekannt. Eigene Windows-Profile werden im Controller getrennt, ohne die GUID zu exportieren. Bei nicht lesbarem Profil gibt es weiterhin keinen gepaarten Zeitvergleich. Die Ursache des alten Werts ist offen.

Die Tests mit simulierten Geräten belegen weder ein GPU-Ergebnis noch eine Beschleunigung. Die CPU-Gegenrechnung, die Erzeugung von gfx1151-Code, die tatsächlich ausgeführte Form und die Modellgeschwindigkeit sind getrennt zu bewerten.
