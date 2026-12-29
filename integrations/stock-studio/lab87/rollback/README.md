# Labor 87 · Nano-Rücknahme mit 16 Zeilen

**Getrennte Hostversuche für [#2652](https://github.com/gufo-org/gufo/commit/07845ea9b080a8cc385db3e0661faa05cd445d28) und [#2664](https://github.com/gufo-org/gufo/commit/a85d75bc34a789f894503493b0f59585882da2fc).** Das Labor ergänzt [Labor 86](../../lab86/copy/) um die Übergabe der akzeptierten Zeilen aus der Engine an das GDP-Replay. Der 64-Bit-Pfad erhält in dieser Probe alle 16 Zeilen. Der Batch bleibt auf acht Zeilen je Sitzung und 16 insgesamt begrenzt. Es gibt keine Änderung an der Produktion.

## Reproduktion

Vom Verzeichnis `integrations/stock-studio` aus, mit Python 3.12 und g++ 14.2 unter Linux. `GUFO2652` und `GUFO2664` zeigen auf separate Quellbäume von gufo-org/gufo.

| Option | Commit | Aufrufmitschnitte pro Lauf |
|---|---|---:|
| `--revision 2652` (Standard) | `07845ea9b080a8cc385db3e0661faa05cd445d28` | 72 |
| `--revision 2664` | `a85d75bc34a789f894503493b0f59585882da2fc` | 108 |

```sh
python3 lab87/rollback/check.py "$GUFO2652" --revision 2652
python3 lab87/rollback/check.py "$GUFO2664" --revision 2664
ASAN_OPTIONS=detect_leaks=0 python3 lab87/rollback/check.py "$GUFO2652" --revision 2652 --sanitize
ASAN_OPTIONS=detect_leaks=0 python3 lab87/rollback/check.py "$GUFO2664" --revision 2664 --sanitize
```

[check.py](check.py) prüft SHA-256 nach CRLF-Normalisierung für `nemochonk_engine.cpp`, `nemochonk_engine.hpp`, `hip/nemochonk_kernels.hpp`, `hip/nemochonk_kernels_common.hpp` und `hip/nemochonk_kernels.hip` unter `src/models/nemochonk_nano`. Für #2652 stammen die ersten drei Pins aus [run.py](../../lab86/copy/run.py). Bei #2664 stimmt nur der gemeinsame Kernel-Header unverändert überein. Dieser Stand benötigt zusätzlich `nemochonk_batch.hpp`. Beide Gegenproben mit vertauschten Quellbäumen brechen bei `nemochonk_engine.hpp` ab. Alle Auszüge und das Programm entstehen in einem temporären Verzeichnis.

## Vergleich und Ergebnis

[probe.cpp](probe.cpp) schreibt synthetische Zeilenkennungen und Koeffizienten direkt in zwei GDP-Blöcke. Der Referenzpfad errechnet aus der vorgegebenen Tokenfolge seriell die letzten drei Eingaben und 16 Zustandswerte ohne Pfadbits, Log-Leser oder Zeilenindex der Engine. Die Probe vergleicht Kanal 16895 und die letzte Gruppe von 16 Schlüsseln in Kopf 23, Wert 63, über alle drei Aktualisierungsschritte exakt. Sie prüft zusätzlich Position, Tokenverlauf und Freigabe der Protokollseiten.

- Eine Kette enthält eine feste Zeile und 15 Vorschläge. Der Test behält alle Präfixlängen von 1 bis 16. Bei sieben akzeptierten Vorschlägen endet der Pfad in Bit 31. Der achte benötigt die nächste Vierergruppe. Bei 15 akzeptierten Vorschlägen wird die oberste Vierergruppe gelesen. Nach jedem Präfix folgen ein neuer Zweierdurchlauf mit Abweisung der zweiten Zeile und ein Einzelaufruf. Auch bei voller Annahme wird dieser Folgedurchlauf geprüft.
- Zwei Sitzungen zu je acht Zeilen akzeptieren in umgekehrter Reihenfolge acht bzw. sieben Zeilen. Der nächste Batch liest beide Protokollabschnitte. Fehlerfälle umfassen 0 und 17 Einzelzeilen, ungültige Annahme, neun Zeilen einer Sitzung, 8+8+1 insgesamt, doppelte Sitzung und ungültige HIP-Zeilenzahlen.
- Der Test vergleicht zusätzlich explizites Abschließen und Wiederverwendung einer Protokollseite bei 15 behaltenen Zeilen. Die Übergabe erfolgt jeweils genau einmal.
- Nach dem Aufrufmitschnitt löscht die Negativkontrolle die oberen 32 Bits. Sie erzeugt genau ab neun behaltenen Zeilen eine Abweichung. Acht betroffene Präfixe und zwei Abschlussfälle ergeben bei je zwei Blöcken 20 erkannte Fehler. Der Vergleich benutzt dafür die Eingabehistorie und die Zustandswerte.

## Geänderte Batch-Schnittstelle in #2664

Beide Programme prüfen den exakten Typ von `VerifyBatch` beim Übersetzen. Mit #2664 kommt ein optionaler fünfter Parameter `std::span<bool> lora_failed` hinzu. [batch2664.inc](batch2664.inc) prüft diese Variante mit den ursprünglichen Funktionen `CollectLaneFailures`, `RejectVerification` und `TakeVerification`. Die markierte Sitzung wird verworfen. Ihre bereits erfasste spekulative Historie darf laut Schnittstelle nicht wiederverwendet werden.

- Bei 8+8 Zeilen wird jede der 16 Positionen einzeln als fehlerhaft eingespeist. Zwei weitere Fälle verwerfen nach der Prüfung je eine Sitzung explizit und prüfen, dass der normale Pfad vorbesetzte Fehlerbits löscht. Alle 18 Fälle prüfen die Abweisung eines zweiten Verwerfens und einer Annahme der verworfenen Sitzung.
- Die verbleibende Sitzung übernimmt acht Zeilen und liest beim nächsten Schritt ihre ursprünglichen Logdaten. Das ergibt 36 zusätzliche Mitschnitte für zwei Blöcke. Bei einem zu kurzen Ergebnisfeld greift die Größenprüfung. Bei gemeldetem Fehler ohne Ergebnisfeld erreicht der Test die Fehlerweiterleitung.
- Die Probe ersetzt den LoRA-Plan durch einen Platzhalter für die An- oder Abwesenheit des Plans. Sie injiziert die Fehlerbits anstelle des Rechenergebnisses und ersetzt die Fehlerweiterleitung durch eine Testausnahme. Reale Adapterkompatibilität und die Erzeugung der Fehlerbits auf dem Gerät bleiben offen.

Mit `-O3` und separat mit `-O1`, AddressSanitizer und UndefinedBehaviorSanitizer bestanden für beide Stände alle Prüfungen mit jeweils 20 erwarteten Abweichungen. LeakSanitizer musste unter ptrace deaktiviert werden. Ein zusätzlicher Versuch mit aktivierter Leckprüfung brach nach den fachlichen Prüfungen in LeakSanitizer ab.

## Reichweite

Original sind unter anderem `Verify`, `VerifyBatch`, der lineare Teil von `AcceptTree`, `Accept`, `AcceptBatch`, `KeepRows`, `TakeReplay`, `NextLog`, `Session::SettleRollback`, `RowLog`, `ReplayOf`, die relevanten Abschnitte aus `Pass` und `LanesPass` sowie die Struktur `GdpReplay` und ihre Zeilendekodierung. Die Probe ruft die HIP-Prüfbedingungen und Argumentübergabe aus `GdpDecodeFused` mit der originalen Kernel-Signatur als Hostfunktion auf. Ein Mitschnitt ersetzt den Start und Kernelrumpf. `GdpReplayedInput` und `GdpReplayRows` laufen auf der CPU. Die vierteiligen Vektorladungen erfolgen per `memcpy`, um fremde Aliasing-Annahmen zu vermeiden.

Der Host ersetzt Speicherverwaltung, Stream und Geräteaufruf für das Abschließen. Die Probe verbindet die entnommenen Replay-Daten selbst mit den Rechenfunktionen. Offen bleiben der vollständige Layerpfad, reale Log-Erzeugung, HIP-ABI, Gerätearithmetik, Synchronisation, MTP, verzweigte Bäume, Modellqualität und Laufzeit. Vor einer Übernahme müssen auf Zielhardware identische Sitzungen mit serieller Verarbeitung verglichen werden, einschließlich GPU-Zustand und Logits des Folgeschritts.
