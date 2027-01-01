# OwnGufo · Stand 01.01.2027

[Bedienung](README.md) · [Pakete](PORTABLE.md) · [Roadmap](ROADMAP.md) · [Bau](BUILD.md)

## 01.01.2027 · G89 fertig gebaut und reproduziert

[OwnGufo-G89-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631/artifacts/18403694332) · 152.319.922 Byte · 539 Nutzdateien und `manifest.json` · [Paketcommit 565b9bbc](https://github.com/Griggelor/OwnGufo/commit/565b9bbc0b58986ec7078bdfa460adc3a8df46c3)

SHA-256 `593e932b033eeff8540ae5a25ddaeb498057a9b6fca23b8659a3a2d375bcec01`. Das direkte GitHub-Artefakt ist laut Aufbewahrungsfrist bis zum 31.01.2027 verfügbar.

[Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/53131156572) · [Herkunft und Binärprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/53143324816) · [Windows und Paket](https://github.com/Griggelor/OwnGufo/actions/runs/53143482884) · [Linux und Hostprüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/53143482906) · [Unabhängiger Nachbau](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631)

Windows bestand 1.255 von 1.255 Tests und weitere 38 ausgewählte Paketprüfungen. Unter Linux liefen 1.249 Tests erfolgreich durch, sechs wurden übersprungen. Der unabhängige Nachbau aus dem Windows-Adapter, der Engine und den neun Laborarchiven stimmt bytegenau mit dem fertigen ZIP überein. Zehn Laborprogramme wurden bereitgestellt, sechs beschädigte Paketvarianten abgewiesen und ein anschließender Qwen-Wiederanlauf geprüft. Die Ergebnisse enthalten keine Radeon-Messung mit Modellgewichten.

Die früheren nativen Läufe [53129524007](https://github.com/Griggelor/OwnGufo/actions/runs/53129524007) und [53129854038](https://github.com/Griggelor/OwnGufo/actions/runs/53129854038) wurden durch Folgecommits zur vollständigen Vorbelegung und zur Erkennung von Zeitrücksprüngen unter 1 µs automatisch abgelöst. Die ausgelieferte Engine entstammt ausschließlich Lauf 53131156572. Der erste Hosttest zum Rücksprung um 0,3 µs reproduzierte die fehlerhafte Annahme. Der korrigierte C++-Pfad erkennt ihn. Im Test mit zehn simulierten Ereignissen blieben vier absichtlich ungültige Fälle gesperrt. Die künstliche Abweichung der direkten Intervallmessung verursachte nur in G88 einen weiteren Ausschluss.

Die Hostprüfungen erfassten 1.536 Dispatches, 29 zurückgewiesene GPU-Mutationen und elf MTP-Szenarien in fünf Modi mit und ohne Profil. Der vierteilige Kontrollvergleich prüft gemischte Versionen, Energiepläne und die Übereinstimmung der aktiven Expertenmaske mit den beobachteten Breiten. Weitere Gegenfälle betreffen doppelte Schritte ohne Vorschlag, fehlende Marker und veränderte Dateien.

[G88-Feldanalyse und G89-Testplan](G89.md). 32/32 korrekte Felder in beiden älteren Modellläufen. Der frühere Markerabbruch bleibt dokumentiert. Ein Leistungsgewinn ist noch offen.

## 31.12.2026 · G88 gebaut und unabhängig zusammengesetzt

[OwnGufo-G88-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647/artifacts/18358312621) · [Paketcommit 607a54d6](https://github.com/Griggelor/OwnGufo/commit/607a54d62a43579a6aa81b2cfc94e0f3c49e631b) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/53034505504) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/53035264648) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647)

Der Standard behebt den Verlust des Nano-Expertenpuffers und räumt auch nach unvollständiger Initialisierung auf. Ein Slot, StrictVRAM, Nano mit MTP und der vollständige Q8-Zielkopf bleiben erhalten. Die neuen Versuche sind ausgeschaltet. G87 bleibt die letzte Messbasis auf der Radeon 8060S. Flash Next bleibt offline.

Unter Windows bestanden alle 1.217 Tests. Beim Bau des portablen Adapters bestanden zusätzlich 38 ausgewählte Prüfungen gegen die gebaute Fassung. Der vollständige Linux-Lauf auf GitHub meldete 1.211 bestandene und sechs übersprungene Tests. Die beiden lokalen Linux-Wiederholungen meldeten jeweils 1.217 Tests mit 1.211 erfolgreichen und sechs übersprungenen Fällen. Die Windows-Prüfung umfasst die beiden portablen Starter, die frisch entpackte Installation mit reduziertem Suchpfad und den nativen CLI-Einstieg. Die Hostprüfungen decken unter anderem Fehlerrücknahme, unterschiedliche Zeilenenden, Verifikationsverteilungen und falsche Messreihen ab. Die Prüfung per lokalem HTTP verwendet kontrollierte Antworten.

Der [erste Linux-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/53034505514) zeigte nach bestandenem G88-Hosttest eine veraltete Bindung der Offline-Serie an G87. Die [Korrektur](https://github.com/Griggelor/OwnGufo/commit/20ebf7b317e069cd3d257fddb819dd7ac823aae1) betrifft ausschließlich Offline-Auswertung und Tests. Beide Auswertungen prüfen 14 gültige Serien von G81R2 bis G88 und weisen alle sechs Vertauschungen zwischen G86, G87 und G88 zurück. Eine echte Ausführung der Modelle auf der Radeon steht aus.

Die Matrix ordnet jede der 52 Aufgaben nach dem stärksten bisherigen Nachweis ein. Eine Änderung ist im Standard aktiv. 15 Aufgaben sind als separate Versuche erfasst, 11 als Prüfwerkzeuge und 19 als Hostprüfungen. Sechs bleiben mit konkreter Voraussetzung zurückgestellt. Die Einteilung beschreibt den Arbeitsstand. Für viele Aufgaben fehlen Geräte- oder Qualitätsnachweise.

[Messung und Nachweise](G88.md) · [Aufgabenmatrix](lab98/README.md) · [Nächste Entscheidungen](ROADMAP.md)

## 31.12.2026 · Auswertung nach dem G87-Feldtest

[Backlog](BACKLOG.md) · [Aktive Roadmap](ROADMAP.md) · [Rechnung und Quellvergleich](lab97/README.md)

52 offene Aufgaben, davon 8 Voraussetzungen für den nächsten belastbaren Teststand, 23 vorrangige und 15 bedingte Untersuchungen sowie 6 zurückgestellte Optionen. Der rekonstruierte G87-Quellstand, die vorhandenen zehn Modellläufe und drei technische Detailprüfungen bilden die Basis. Die Berichtspaare ergeben bei 281 vergleichbaren Schritten rund 0,71–0,76 s Differenz im Rumpf. Für 100 Token/s fehlen im langen Serienlauf insgesamt 3,10 s. Bei 66 von 69 weiteren MTP-Aufrufen nach mindestens einem Vorschlag war die nächste Position rechnerisch erreichbar. Die Annahme der zusätzlichen Zeile ist unbekannt.

Die neue Dokumentation enthält eine reproduzierbare Feldrechnung, isolierte Hostprüfungen und Vorschläge für Geräteversuche. Kein geänderter Laufzeitpfad, kein neues Paket und keine neu gemessene Leistung auf der Radeon. Zu diesem Zeitpunkt blieb G87 Standard aktuell.

## G87 · 31.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G87-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310/artifacts/18338369563) · [Paketcommit f17b5a2b](https://github.com/Griggelor/OwnGufo/commit/f17b5a2b36645fdfffdd810c3e04b49aea147e9d) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52986839112) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52988400848) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310)

**SHA-256** `7e4b9d13a5b854a283eb0105800c5d728c603e872903883d11651141435c4eb2`

**Prüfstatus.** [G87](G87.md) ist als Windows-Testpaket gebaut und geprüft. Der [erste Test auf der 8060S](G87.md#feldmessung-auf-der-8060s) mit Modell ist bestanden. Der kontrollierte Vergleich gegen Lemonade mit Gufo 0.46 steht aus.

- [Native Anwendung](https://github.com/Griggelor/OwnGufo/actions/runs/52970373497) mit Anwendungsprüfung und Paketbau, [Prüfung der nativen Marker und Laufzeiten](https://github.com/Griggelor/OwnGufo/actions/runs/52986382123), [separater HIP-Gerätetest als Windows-EXE gebaut](https://github.com/Griggelor/OwnGufo/actions/runs/52972645359). Die vollständigen separaten Upstream-CPU- und Rust-Suiten sind im Bundle-Lauf ausgelassen.
- [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52988400848) und lokale Regression mit jeweils 1.144 erfassten Tests, davon 1.138 bestanden und sechs Windows-Fälle ausgelassen. [Labor 96](lab96/README.md) dokumentiert die C++-Prüfung mit simulierten Gerätegrenzen und separatem produktivem Rust-Sampler. Der Linux-Workflow prüft auch Letzteren. Lokal lief der C++-Vergleich ohne Rust. 480 Ziehungen mit Token- und Zustandsvergleich, sechs Planerprozesse mit je 3.000 Vergleichen, Sanitizer und gezielte Fehlereinspeisung in den Dreierkopf.
- [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52986839112) mit 1.144 bestandenen Adaptertests und fünf MCP-Szenarien. Speicher- und Rollbackprüfungen, beide Starter, entpackte CLI, isolierte Laufzeit und Archivprüfung.
- [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310) mit erneutem Zusammenbau und bytegleichem Ergebnis. Anschließend das direkte ZIP separat heruntergeladen, CRC, alle 510 Nutzdateien, Manifest, Engine, HIP, Startdateien und die Bereitstellung aller zehn Prüfprogramme kontrolliert. Auch die lokale Reproduktion ergab dieselbe SHA-256. Der frühere Fehler beim Auffinden des Manifests ist im entpackten G87-Verzeichnis für Qwen4 und Nano nicht aufgetreten.

**Prüfung am ausgelieferten Archiv.** Aus dem frisch entpackten Ordner wurden die sieben Module für Start, Konfiguration, Messungen, Geräteprüfung und Vergleich geladen. Die Tests aus [test_profile87.py](test_profile87.py), [test_head96.py](test_head96.py) und [test_compare87.py](test_compare87.py) bestanden dort erneut. Diese 17 Fälle sind in der Gesamtsuite enthalten. In einer unvollständigen Kopie wurde ein fehlendes Manifest erkannt. Eine absichtlich veränderte Versionsbindung des Head-Programms stoppte vor dem Kopieren. Alle neun Archive der zusätzlichen Laborsicherung stimmten mit den Eingabeprüfsummen überein.

**Korrektur am Prüfaufbau.** Der [erste Linux-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52986839103) brach beim isolierten Dreierkopf ab. Die lokale Quelldateiliste umfasste auch die Engine, im eingecheckten Overlay wurde diese separat geladen. Das Labor kopierte daher auf GitHub nur die drei Kerneldateien. Der Fehler ließ sich mit dem eingecheckten Stand lokal reproduzieren. Die [Testkorrektur](https://github.com/Griggelor/OwnGufo/commit/510bcaeb60a5af2b4d0e1b72631f47e84845a8ec) prüft die vier Eingaben und die Prüfsumme der geänderten Engine vor der Übergabe an das nächste Overlay. Der resultierende Nano-Quellbaum war bytegleich. Die Korrektur betrifft ausschließlich das Testprogramm des Linux-Laufs.

**Historische Berichte.** Der [zweite Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52987532008) bestätigte die neuen G87-Tests einschließlich Rust und stoppte anschließend beim Vergleich älterer Berichte. Beide Auswertetests hatten einer synthetischen G86-Serie die Prüfsumme der neuen Engine zugeordnet. Die Ablehnung war korrekt. [Korrektur und G87-Unterstützung](https://github.com/Griggelor/OwnGufo/commit/f72961b81c0a7191a1ae38d7216e7309ddd10cc3) in den getrennten Offlinewerkzeugen. Je 13 gültige Serien, beide Richtungen des G86/G87-Tauschs und weitere beschädigte Berichte geprüft. 1.024 Suffixgrenzen und 4.096 Vergleiche mit ausdrücklich erzeugten Folgen bestanden. Die Änderungen nach dem Paketcommit lassen Engine und Paketdateien unverändert.

Die [G87-Feldmessung](G87.md#feldmessung-auf-der-8060s) umfasst zehn verschiedene Modellläufe mit je 32 richtigen Feldern und einen bestandenen GPU-Vergleich. Standard kurz 74,8–74,9 Token/s und lang 69,8–69,9. Gegenüber den [G86-Feldwerten](G86.md#feldmessung-auf-der-8060s) ist kein stabiler Vorteil belegt. Die Langkombination erzeugte weniger Tokens bei 66,6 Token/s. Die drei Versuche bleiben optional.

## G86 · 31.12.2026 · Windows-Paket und erste Radeon-Läufe geprüft

[OwnGufo-G86-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250/artifacts/18292061218) · [Paketcommit 88faed85](https://github.com/Griggelor/OwnGufo/commit/88faed85ed95ad1050b46e87cf4f10951a2841dd) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52872025309) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250)

**SHA-256** `deccbdc43dcc507c4b61f3ed139d8df5094a2b6e2908262d8c7f2ffc14b1d011`

- [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52863192239) mit Anwendungstest, Plattformdiagnose, Tests für Warteschlangen, Bandbreitendiagnose und Allokationsbenchmark, Paketvalidierung und [Prüfung der nativen Marker](https://github.com/Griggelor/OwnGufo/actions/runs/52871948200). Der Bundle-Job überspringt die getrennten vollständigen Upstream-CPU- und Rust-Suiten.
- [Paketstand auf dem Linux-Host](https://github.com/Griggelor/OwnGufo/actions/runs/52872025379) mit 1.061 bestandenen Tests und sechs ausgelassenen Windows-Fällen. Lokal 1.067 Tests, davon 1.061 bestanden und sechs Windows-Prüfungen ausgelassen. [Labor 95](lab95/README.md) dokumentiert den separaten Test gegen den produktiven Rust-Sampler, CPU-Simulationen der HIP-Kernel, Sanitizer und G85-Vergleich.
- [Windows-Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/52872025309) mit 1.067 bestandenen Tests und fünf MCP-Szenarien. Außerdem Speicher- und Rollbackprüfungen, Kontrolle der frisch entpackten Starter, Prüfprogramme, CLI und Versionsgrenzen. Die beiden neuen Starter für den langen Sampling-Lauf und den Kontrollversuch sind enthalten.
- [Erneuter Paketbau](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250) aus den gebundenen Einzelarchiven. Das ZIP wurde bytegleich rekonstruiert. Anschließend die direkte Ausgabe nochmals unabhängig heruntergeladen, alle 502 Nutzdateien, CRC, Engine-Identität, HIP-Bindungen und die Bereitstellung aller neun Prüfprogramme aus dem entpackten Ordner kontrolliert. Auch Qwen4-Kernel fand manifest.json.

Die nachträgliche [Feldmessung](G86.md#feldmessung-auf-der-8060s) belegt fünf bestandene Nano-Einzeltests und acht vollständig beantwortete Studio-Anfragen. Bei der Langprobe mit 128.000 frischen Eingabetokens wurden alle 816 Zeilen wiederverwendet. Ein gepaarter Geschwindigkeitsnachweis für Argmax oder gegenüber Gufo 0.46 steht aus.

## G85 · 30.12.2026 · Windows-Paket, GPU-Abnahme offen

[OwnGufo-G85-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031/artifacts/18276278800) · [Paketcommit 8d15ecd0](https://github.com/Griggelor/OwnGufo/commit/8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52835410625) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031)

- [Native Anwendung und Windows-Bundle](https://github.com/Griggelor/OwnGufo/actions/runs/52823775134) und [Archiv- und Markerprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52834153502) bestanden. Bundle-Modus mit Anwendungsprüfung. Die separaten Komplettläufe aller nativen CPU- und Rust-Unit-Tests wurden in diesem Modus übersprungen.
- [Host- und Rust-Vergleich](https://github.com/Griggelor/OwnGufo/actions/runs/52834244435) bestand mit 86.895 identischen Wahrscheinlichkeiten, einschließlich der Tests für Draw, Anker und Residual. Qwen-Ablehnung im G84-Ausschnitt und erfolgreicher G85-Aufbau mit isoliertem Drafterkopf reproduziert. Das sind Hostnachweise.
- Beim [ersten Windows-Test](https://github.com/Griggelor/OwnGufo/actions/runs/52834244386) scheiterte die positive Modellprüfung. Der direkte Vergleich zwischen Dateipfad und offener Datei konnte wegen verschiedener Gerätekennungen eine unveränderte Datei abweisen. Jetzt werden beide Quellen jeweils vor und nach dem Lesen geprüft. Gegenproben mit abweichender Gerätekennung, veränderter Zeit und manipulierten Bytes. Der wiederholte Windows-Lauf bestand.
- Windows meldet 1.011 bestandene Tests ohne Überspringen und 38 Pakettests. Lokal unter Linux bestanden 1.005 Tests, sechs Windows-Prüfungen waren ausgenommen. Fünf MCP-Szenarien, elf synthetische Generationen in beiden Analysewerkzeugen sowie die Flash-Offlinereferenz geprüft. Die unabhängige Montage unter Linux ergab dieselben ZIP-Bytes. Alle 500 Nutzdateien und das Manifest geprüft.
- [Messbasis, Grenzen und Gerätetest](G85.md). Bisher keine G85-Durchsatzmessung und kein echter Q8-Chat auf der 8060S. Der CJK-Befund bleibt offen.

## G84 · 30.12.2026 · Windows-Paket geprüft, Radeon-Abnahme offen

[OwnGufo-G84-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016/artifacts/18255084560) · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8d95393c11adcce3bb4160d562c0e4ea872995eb) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486) · [Host](https://github.com/Griggelor/OwnGufo/actions/runs/52787647368) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016)

| Prüfung | Beobachtung |
|---|---|
| [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52767964348) und [Binärprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52787485138) | Anwendung und Testprogramme kompiliert. Anwendungs- und Paketprüfungen erfolgreich. Vollständige CPU- und Rust-Suiten im nativen Bundle-Profil übersprungen. Beide neuen Marker in der EXE, HIP-Referenz und Produktions-DLL geprüft. |
| Adapter | G83-Basis lokal 850 Tests, davon sechs Windows-Prüfungen ausgelassen. G84 unter Windows 944 von 944 bestanden, fünf isolierte MCP-Szenarien bestanden. Linux lokal und auf GitHub jeweils 938 bestanden, sechs Windows-Prüfungen ausgelassen. |
| Native Gegenproben | ASan/UBSan für Überlaufplanung und Baumverifikation. 644 synthetische Zeilen, 1.318.912 IDs, acht Prefill-Mutationen. 8.821 Baumaufrufe je Trace-Einstellung. Optimierter und neutraler Verlauf getrennt. LeakSanitizer bei den beiden neuen Hostproben aus. |
| Feldberichte | Je zehn synthetische Serien aus G81R2 bis G84. Sieben bzw. zwei ungültige Fälle abgelehnt. Die privaten G83-Seriendaten liefen auch durch caps, screen84 und suffix85. Keine privaten Rohdaten im Repo. |
| Windows-Installation | 38 zusätzliche Pakettests. 374 native Dateien, 39 Adaptermodule und 27 Starter im Archiv geprüft. Beide portablen Einstiege, Qwen-Vorschau, veraltete HIP-Datei, beschädigter Index, Diagnose und neun isolierte Laborprogramme einschließlich Qwen92 erfolgreich. Bei den Laboren wurden Laden und Abbruch geprüft. |
| Linux-Reproduktion | Das vollständige ZIP aus dem Windows-Adapter und zehn Eingangsarchiven rekonstruiert. Nach Anpassung von Reihenfolge, Manifest-Zeilenenden und ZIP-Plattformkennung stimmte SHA-256 überein. Sechs Transporttests, sechs PNGs mit zwei Übertragungen, Speicherstopp 503, A-B-A mit 18 Nutzlasten und Flash-Offlinevergleich erfolgreich. Drei Durchgänge je Loopback mit gleicher Zahl von Handles und Threads nach Ende. |

**Behobene Testlücken.** Die Gegenprüfung fand zwei unmögliche Aufteilungen von Überläufen. Beide wurden vor der Korrektur reproduziert. Einzelpässe und die Reihenfolge der ersten vier Abfragen werden jetzt berücksichtigt. Alte Auswertungen verwiesen noch auf die bisherige G83-Funktion. Der neue Vergleich hält G83 fest und bindet G84 an den tatsächlichen EXE-Hash. Bei der Studio-Kontrollabfrage bleiben die Frist und die exakte Antwortform Teil der Prüfung.

**Offen.** Der G83-Test Qwen92 scheiterte vor Abschluss der Dateivorbereitung. Das ursprüngliche Paket ließ sich hier vollständig vorbereiten. Die konkrete Ursache auf dem Zielgerät bleibt unbekannt. Für G84 fehlen die tatsächliche HIP-Ausführung mit Gewichten, der Vergleich der Modellantworten und der Durchsatz unter Windows. [Feldwerte und Recherche](G84.md).

## G83 · 30.12.2026 · Windows-Paket geprüft, Radeon-Lauf offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/artifacts/18242844186)** · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/a0b48b1983a25134f6a4b8839adddf9166abbe40/integrations/stock-studio) · [Technik und Feldtest](G83.md) · [Bau](BUILD.md) · [Prüfsummen](PORTABLE.md)

G82R3 bleibt als vollständige Vergleichsversion mit 786 Windows- und 38 Pakettests erhalten. Der isolierte Pfadtest aus e3774fe3 und die früheren Laborprogramme sind bytegleich übernommen. Die neuen Auswahlregeln für Nano und der dichte Qwen4-Kernel sind in der Engine aktiv, wenn ihre Voraussetzungen erfüllt sind. [Qwen92](lab92/hip/README.md) startet nur auf Wunsch. Der Server übernimmt keine Messwerte dieses Tests.

| Prüfebene | Ergebnis |
|---|---|
| [Native Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52740566807/job/163232474841) | Anwendung und Testprogramme gebaut, Anwendungs- und Paketprüfung erfolgreich. Die getrennten CPU- und Rust-Schritte sind im Bundle-Modus übersprungen. 47.499.776 Byte für gufo.exe, alle 54 erwarteten Kennungen und der Name des Qwen4-Kernels vorhanden |
| [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/job/163280786616) | 850 von 850 in 206,209 s. Zusätzlich fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen |
| [Windows-Paket](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/job/163283179939) | 38 von 38 in 77,796 s. Frisch entpackt mit minimalem Suchpfad, Versionsabweisung, beiden Startern, CLI, Diagnosen, Flash-Sperre und Abbruch der Laborstarter |
| [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52754873325/job/163280786048) | 844 bestanden, sechs übersprungen. Lokal dasselbe Ergebnis. Die plattformübergreifenden Tests überschneiden sich mit der Windows-Suite |
| [Sampling](lab92/sampling/README.md) | 12.000 synthetische Zeilen. Beide Rust-Einstiegspunkte liefern bei 6.715 kompakten Verteilungen mit Strafen und 1.299 ohne Strafen dieselben IDs, dieselbe Reihenfolge und bitgleiche Wahrscheinlichkeiten. Bei 3.986 Fällen wurde die Abkürzung abgelehnt. Kein Durchlauf des vollen Servers in diesen Ablehnungsfällen |
| [Suche](lab92/lookup/README.md) und [Qwen4](lab92/qwen/README.md) | Je 25.569 skalare und SSE2-Fälle mit 327 Treffern außerhalb der bisherigen Reichweite. 2.160 Auswahlfälle und 416.768 exakt verglichene FP32-Werte auf dem Host. [169 statische Compilereinträge](lab92/codegen/README.md) und [isolierter Windows-Test](https://github.com/Griggelor/OwnGufo/actions/runs/52749508181) mit CPU-Selbstprüfung |
| [Bestandsschutz](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/job/163280786409) | [Nano-Rollback](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/job/163280786036), Allokator, Speichergrenzen und ältere Operatoren bestanden. Lokal zusätzlich Grenzen, Auswertungen für neun synthetische Paketstände und sieben bzw. zwei Ablehnungen |
| [Paketvergleich](lab83/repack.py) | Aus zehn gebundenen Archiven und dem separaten Adapter neu zusammengesetzt. Alle Manifestfelder und 497 Nutzdateien identisch. Nach Angleichung von Sortierung, Zeilenenden und ZIP-Metadaten bytegleich. Kein zweiter Compilerlauf |
| Erneut entpacktes Vollpaket | 374 native Dateien, 39 Module und 27 Starter. Versionsmischung mit G82R3 abgewiesen. Alle neun Laborprogramme mit zugehörigen Bibliotheken in temporären Ordnern bereitgestellt, ohne GPU-Start. Sechs PNGs mit identischen Zähl- und Chatdaten, HTTP 200 und kontrolliert 503, sechs Transporttests, TCP-Abbruch und Wiederanlauf, A–B–A-Bildwechsel, lokale Diagnose und Flash-Plan bestanden |

**Früh erkannte Fehler.** Der neue Markerindex konnte mit langen Offsets über die frühere Längengrenze wachsen. Eine synthetische Gegenprobe prüft diesen Fall, der echte Index verwendet 485 Zeichen. Der [erste Qwen92-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52749104859) scheiterte beim Linken der Half-Konvertierung auf dem Host. Die ganzzahlige Referenz prüft jetzt die zwei zulässigen Skalencodes und lehnt andere ab. Die endgültige Prüfung verwendet den korrigierten Build und den zugehörigen Paketeintrag.

**Offen.** Weder ein Modelllauf auf der Radeon 8060S noch die Stabilität des langen Bildchats, die Wirkung auf 96 GiB Grafikspeicher oder ein Geschwindigkeitsgewinn sind belegt. Bei einer langen Suche ohne Treffer können die CPU-Kosten steigen. Die bestehende Qwen4-N-Gramm-Datei kann gelesen werden. Keine neue SSD-Auslagerung. Flash Next bleibt nach G64 über beide Adapterstarter gesperrt.

## G82R3 · 30.12.2026 · Windows-Paket geprüft, Radeon-Lauf offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52701743990/artifacts/18221046259)** · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8b54110b6a8db590b19751c3c6d5960623368d4f/integrations/stock-studio) · [Technik und Feldtest](G82R3.md) · [Bau](BUILD.md) · [Prüfsummen](PORTABLE.md)

Der Zwischenstand e3774fe3 lieferte den isolierten HIP-Test. Zusätzlich lag bereits ein erfolgreicher nativer Build 22b04afa vor. Beide Archive und ausführbaren Dateien wurden einzeln verifiziert und in den [Paketindex](engine67.json) aufgenommen. G82R2 mit 764 Windows-Tests und 38 Pakettests bleibt die Vergleichsbasis.

| Prüfebene | Ergebnis |
|---|---|
| [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52701743990/job/163102564589) | 786 von 786 in 212,574 s, fünf isolierte MCP-Szenarien einschließlich verlorener Antworten, Neustart und Rücklesen |
| [Paket](https://github.com/Griggelor/OwnGufo/actions/runs/52701743990/job/163104438806) | 38 von 38 in 77,932 s. Frisch entpackt mit minimalem Suchpfad, eingebetteter Diagnose, beiden Startern, nativer CLI, Versionsabweisung, Abbruch der Laborstarter und Flash-Sperre. Argumentprüfung für Nano MTP, Qwen4 Q4 MTP und DFlash2 sowie Q8 DFlash2 |
| [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52701744000) und [Fortsetzung mit Lab 91](https://github.com/Griggelor/OwnGufo/actions/runs/52702393358) | Je 780 bestanden und sechs Windows-Fälle übersprungen. Ergänzende native Gegenproben und [NPU-Hostvergleich](lab91/npu/README.md) im zweiten Lauf |
| [N-Gramm-Lasttest](lab90/rows/stress.inc) | Lokal je 5.000 Stapel mit 124.575 Zeilen bei 8 und 128 Lesethreads. Kollisionen, Leseausfälle und Wiederholung ohne Datenabweichung. Zusätzlich ThreadSanitizer mit 8 Threads ohne Befund |
| [Unabhängiger Zusammenbau](lab83/repack.py) | Neun native Eingangsarchive und separates Adapter-ZIP. Alle Manifestfelder und 494 Nutzdateien identisch. Nach Angleichung von Sortierung, Zeilenenden und ZIP-Metadaten bytegleiches Windows-ZIP. Kein zweiter Compilerlauf |
| Erneut entpacktes Vollpaket | 374 native Dateien, 38 Module und 26 Starter geprüft. Sechs PNGs mit identischen Zähl- und Chatdaten, HTTP 200 und kontrolliert 503, sechs Transporttests, TCP-Abbruch und Wiederanlauf, A–B–A-Bildwechsel, Diagnose, Flash-Plan und Ablehnung der R2-EXE bestanden |

**Gefundene Testlücken.** Ein Dateisystem-Doppel für die Flash-Offlineprüfung hing von der Implementierung von `Path.is_file` ab. Der Test simuliert nun die tatsächlich genutzte Dateiprüfung. Bei der C++-Prüfung konnte der Arbeitsordner einen Header des Referenzbaums verdecken. Eine Gegenprobe mit einem unpassenden Header sichert die Pfadwahl ab. Die frühen Fehlversuche und ein Lauf mit R2-Pins zählen nicht zur Freigabe. Lokal musste LeakSanitizer unter ptrace ausbleiben. ASan und UBSan liefen weiter. Externes Linux-Python mit `-I` allein fand das benachbarte Diagnosemodul nicht. Die Wiederholung mit dem Modulsuchpfad aus `python314._pth` bestand ebenso wie das eingebettete Windows-Python.

**Grenze des Nachweises.** Der [Geräteablauf](G82R3.md) bleibt offen. Die Tests messen weder die Wirkung auf den realen 96-GiB-Speicherhaushalt noch Modellqualität oder Tokenrate. Qwen4-RAM-Checkpoints bleiben aus. Keine neue SSD- oder Expertenauslagerung. Der Zugriff auf die bestehende separate Qwen4-N-Gramm-Datei kann weiterhin nötig sein. Flash Next bleibt gesperrt.

## G82R2 · 29.12.2026 · Qwen4, Checkpoints, Streaming

**[Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52624376914/artifacts/18187454262)** · [Details und Nachtest](G82R2.md) · [Prüfsummen](PORTABLE.md) · [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52624376914) · [Paketcommit](https://github.com/Griggelor/OwnGufo/commit/43ac5a5f741bc1b706c01f8bbe3167d02489b8ce) · [Neue Untersuchungen](lab89/README.md)

**Aktiv im Paket.** Neuer [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52603584926) mit nativer G82-Kennung. Qwen-Lookup behandelt nummerierte CRLF-Ansichten, DFlash2 rechnet bei der Sitzungsplatzierung mit der Heapgröße und räumt bei fehlgeschlagenem Eigentümerwechsel auf. Studio hält den letzten SSE-Marker bis zum vollständigen HTTP-Ende zurück. Die Diagnose berücksichtigt später gewachsene Cache-Seiten. Qwen4 ohne zusätzliche RAM-Checkpoints, Nano mit adaptiver Grenze und StrictVRAM. 4.096 MiB Shared bleiben die Schutzgrenze. Kein neues SSD-Streaming. Die separate Qwen4-N-Gramm-Tabelle kann weiter auf Dateien zugreifen.

**Nachgewiesen**

- 764 Tests auf Windows, darunter ein echter Windows-API-Test der Ereignisabfrage auf dem CI-Rechner. Dazu fünf isolierte MCP-Szenarien, beide nativen Prüfaufträge einschließlich fünf Rust-Tests des Textstarts und 38 Tests beim Adapterbau. Linux lokal 758 bestanden, sechs Windows-Fälle übersprungen.
- [Vorheriger Prüflauf](https://github.com/Griggelor/OwnGufo/actions/runs/52623336267) scheiterte beim Kompilieren einer C++-Gegenprobe. Das über stdin kompilierte Programm fand einen älteren Header im umgebenden Projekt. Ein absichtlich falscher Header reproduzierte den Fehler. Die Probe bezieht die Header jetzt aus dem geprüften Quellbaum und enthält den Negativfall. Bestätigt wurden die Korrektur von 1.503.232 Bytes Unterdeckung der Planung und der Wechsel von null auf 999 exakte Siebener-Fortsetzungen bei 999 synthetischen CRLF-Fällen. Keine physische Einsparung oder Geschwindigkeitsmessung.
- Beide entpackten Starter und die Server-CLI unter Windows mit minimalem PATH. Die Parser akzeptierten Nano MTP, Qwen4 Q4 mit MTP bzw. DFlash2 und Qwen4 Q8 mit DFlash2. Beide Qwen4-Vorschauen, die Flash-Sperre im Modellplan, die Installation und der Abbruch aller sieben optionalen GPU-Prüfprogramme sowie die Ablehnung der Ereignisabfrage bestanden. Kein Modellstart mit echten Gewichten.
- [TCP-Proben](lab89/transport/README.md) gegen die entpackten Laufzeiten. G82R1 verfehlte 17 Teilerwartungen der neuen Tests, G82R2 bestand alle sechs Testmethoden einschließlich Abbruch und Wiederanfrage. [Sechs synthetische PNGs](lab87/qwen_wire.py) mit vorgegebener Tokenzahl 123.644 und historischen Bytegrößen, 2.862.768 → 2.862.698 Bytes. Count- und Chat-Inhalt zweimal identisch, 200 im Normalfall und 503 mit Speicherwächter. Bildfolge A–B–A zweimal, 18 Originalnutzlasten und sechs Proben. Flash-Plan offline bytegleich mit der Referenz.
- 492 Archiveinträge mit Manifest, 374 Dateien im Gufo-Verzeichnis, 37 Laufzeitmodule und 25 Batchstarter. Lokaler Neuaufbau aus acht nativen Eingangsarchiven und dem Adapter. Die 491 Nutzdateien und das dekodierte Manifest sind identisch. Nach Wiederherstellung der Windows-ZIP-Metadaten und Manifestdarstellung stimmt der SHA-256 des kompletten ZIP bytegenau.

**Separat implementiert.** Der [HIP-Checkpointversuch](https://github.com/Griggelor/OwnGufo/actions/runs/52607763526) ist kompiliert und zum freiwilligen Aufruf über `Adapter\VRAM-Test.cmd` enthalten. Die vollständige CPU-Nachbildung mit bis zu 5.491.200.004 Bytes Puffer bestand. Das ist kein Transfer auf der 8060S. Keine Umstellung des Servers. Die [NPU-Speicherrechnung](lab89/npu/README.md) und die [Vorbereitung von DFlash-Zeilen](lab89/overlap/README.md) sind Versuche im Repository. Keine neue Modell- oder Qualitätsfreigabe.

**Offen.** Zuerst Qwen4 mit sechs Bildern und 123.644 gezählten Eingabepositionen, danach Folgefrage und erneutes Laden. Der Stopp bei 4.654 MiB Shared unter G82 und das nachfolgende Prozessende sind getrennt zu prüfen. Das kürzere Q4-StrictVRAM-Profil bis 131.072 ist kein Ersatz für die ursprüngliche Konfiguration mit 262.112. Nano lief laut Nutzer mit G82. Für R2 fehlen reale Messungen beider Modelle einschließlich eines frischen 130.000er Laufs mit Vision und Tools. Flash Next bleibt nach dem G64-Systemstillstand über beide Adapterstarter gesperrt. `Adapter\Flash-Ereignisse.cmd` liest nur mit Bestätigung die damaligen Windows-Systemereignisse.

## G82R1 · 29.12.2026 · Qwen4 und gemeinsame GPU-Speicherbelegung

**[Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52600184420/artifacts/18179176985)** · [Evidenz und Nachtest](G82R1.md) · [Prüfsummen](PORTABLE.md) · [Bauanleitung](BUILD.md) · [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52600184420)

**Feldbefund.** Nano lief laut Nutzer unter G82. Bei Qwen4 mit sechs Bildeinträgen und 123.644 gezählten Eingabepositionen forderte der Windows-Wächter bei 4.654 MiB Shared den Stopp an. Das native Modell lud im nächsten Versuch erneut. Warum dieser zweite Prozess nach der Modellabfrage beendet wurde, bleibt unklar.

**Aktiv.** Adapter G82R1 mit unveränderter G82-Engine. Qwen4 Q4 und Q8 ohne zusätzliche RAM-Checkpoints. Die 4.096-MiB-Grenze und beide Host-Grenzen bleiben unverändert. Diagnose für native Cache-Bestätigung und N-Gramm-Platzierung, gezielte 503 vor den HTTP-Headern bei bestätigtem Wächterstopp. Keine neue CPU- oder Disk-Auslagerung. Qwen4 mit 262.112 Positionen lief im automatischen Platzierungsmodus. Die N-Gramm-Tabelle war dateibasiert. Nano behält die G82-Cacheauswahl und StrictVRAM. Flash Next bleibt gesperrt.

**Geprüft an [eb91a3c2](https://github.com/Griggelor/OwnGufo/commit/eb91a3c223c985bf787fd6b4a648eab193d9e823)**

- 735 Windows-Tests, fünf isolierte MCP-Szenarien, beide nativen Prüfaufträge und 38 Pakettests bestanden. Der erste Windows-Lauf scheiterte an einer fest auf G82 gesetzten Testkennung im Host-Vergleich. Die Korrektur erhält die Ablehnung gemischter Revisionen. Auf Linux 730 bestanden und fünf Windows-Tests übersprungen.
- Echter Windows-CLI-Parser für Nano MTP, Qwen4 Q4 MTP und DFlash2 sowie Q8 DFlash2. Beide frisch entpackten Starter meldeten die korrekte Revision und verwendeten im Qwen4-Plan mit 262.112 Positionen bei automatischem und 6.144-MiB-Limit `off`. Kein Modellstart für diese Prüfungen.
- [Replay](checks/replay82r1.py) gegen beide Originalprotokolle lokal geprüft. Der Wächter akzeptiert 4.095 MiB und fordert bei 4.096 oder 4.654 MiB einen Stopp an. Der [C++-Gegenversuch](lab87/qwen_backing.py) bestand mit ASan und UBSan. LeakSanitizer konnte im lokalen ptrace-Umfeld nicht laufen.
- [Sechs synthetische PNGs](lab87/qwen_wire.py) mit den exakten Größen der Anfrage und der Bild-URIs in Summe über TCP und den entpackten Adapter gesendet. Je 2.862.768 Bytes hinein und 2.862.698 Bytes an den simulierten Server. Zählung und Chat in beiden Fällen bytegleich. Normalantwort 200 und injizierter Shared-Stopp 503. Die Tokenzahl wurde vorgegeben. Zwei weitere TCP-Durchläufe mit je 65 exakten Übertragungen und Wiederanlauf nach Abbruch, Bildwechsel A–B–A mit 18 Übertragungen und die Offline-Flash-Matrix bestanden.
- 487 ZIP-Einträge einschließlich Manifest, darin 374 native Dateien, 35 Laufzeitmodule und 23 Kommando-Starter. Alle 486 Nutzdateien und das Manifest stimmen beim unabhängigen Zusammenbau aus den sieben nativen Eingabearchiven und dem Adapter überein. Das Windows-ZIP wurde mit identischer Prüfsumme reproduziert.

**Noch offen.** Derselbe lange Qwen4-Bildchat mit G82R1, vollständige Antwort, Folgefrage, Entladen und erneuter Start auf der Radeon 8060S. Keine gemessene Qwen4-Speicherersparnis oder neue Leistungsfreigabe. Für Nano fehlen weiterhin Messwerte des vollständigen langen G82-Laufs.

## G82 · 29.12.2026 · Windows-Testpaket mit adaptivem Nano-Cache

**[Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/artifacts/18171075272)** · [Fehler und Messungen](G82.md) · [Prüfsummen](PORTABLE.md) · [Bauanleitung](BUILD.md) · [Roadmap](ROADMAP.md)

**Anlass.** Beim langen G81R5-Bildauftrag mit 120.557 Eingabepositionen stoppte der Windows-Wächter bei 8.176 MiB freiem RAM, beim nächsten Start in der Vorbereitungsphase bei 8.191 MiB. Zwei weitere Aufrufe scheiterten an den Vision-Argumenten. Ein Start wurde nach dem Laden der Engine durch die native Hostprüfung, der letzte vor dem Start durch die RAM-Prüfung abgewiesen. Ein externes Prozessende bleibt ungeklärt. [Sieben bereinigte Folgen](lab87/field82.json).

**Aktiv.** G82 wählt bei Nano die Obergrenze für RAM-Checkpoints vor dem Aufbau des Startbefehls. Im ersten Fall wären statt 1.811,25 MiB höchstens 903,8125 MiB für Cache-Seiten vorgesehen. Die vier weiteren protokollierten Speicherschnappschüsse führen zur Abschaltung des optionalen Pools. Dies sind nachgerechnete Entscheidungen. Die echten G82-Hardwarewerte fehlen. BF16-Vision und MTP bleiben verfügbar, expliziter Studio-Textbetrieb ohne Projektor ist möglich. Der schnelle Bildtransport greift zusätzlich bei passenden Anfragen von 2,5 bis 4 MiB. StrictVRAM und die RAM-, Commit- und Shared-Grenzen bleiben bestehen. Kein SSD-Streaming.

**Prüfungen.**

- [Native Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52568490137) und [Integration](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353) erfolgreich. Im nativen Bundle-Job waren die eigenständigen CPU- und Rust-Gesamtsuiten ausgelassen. Die Anwendung und ihr Archiv wurden geprüft.
- [721 Windows-Tests und fünf isolierte MCP-Szenarien](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/job/162693988731). Lokal ebenfalls 721 Tests, davon 716 bestanden und fünf an Windows gebundene Prüfungen übersprungen. Fünf MCP-Szenarien lokal bestanden.
- [38 Tests am verpackten Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/job/162696435584), darunter Zählung und Chat mit sieben synthetischen Bildwerten. Frische Installation mit eingeschränktem PATH, beide Starter, nativer CLI-Parser, sechs optionale Laborprogramme mit Laden und Abbruch, HIP-Kopien A/B, falsche DLL, beschädigter Index, Diagnose und Flash-Sperre geprüft.
- [Linux-Quell- und Allokatorprüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/job/162693988366), darunter fünf Rust-Textstarttests. Originale Seitenformel, CPU-Nachbildung der Windows-Prüfungen und erneuter Slot-Erwerb nach absichtlichem Allokationsfehler bestanden. [Wörterbuch und Rücknahme](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/job/162693988844) unter ASan/UBSan mit zwei getrennten Gufo-Ständen geprüft. Keine Ausführung der GPU-Kernel.
- 487 Paketdateien einschließlich Manifest, 374 native Dateien, 35 Laufzeitmodule und 23 Kommando-Starter geprüft. Der lokale Zusammenbau aus den Einzelartefakten stimmt für alle 486 Nutzdateien und das Manifest mit dem Windows-Archiv überein. Nach Nachbildung der Windows-ZIP-Metadaten stimmt das gesamte Archiv bytegenau. 26 native Dateien unterscheiden sich von G81R5. HIP-Referenz und Labore 82 bis 86 unverändert.
- Bereinigte Ausgabe der sieben Protokolle reproduziert. Die getrennte Flash-Offline-Matrix stimmt bytegenau. Linux-TCP-Gegenprobe mit Paketmodulen, je 65 exakten Übertragungen pro Grundlauf, provoziertem Abbruch und Wiederanlauf. Beim SSE2-Lauf war vor dem Herunterfahren zeitweise ein Deskriptor mehr sichtbar. Fünf Wiederholungen im selben Prozess endeten jedes Mal mit vier Deskriptoren und einem Thread wie vor dem Start. Keine Aussage über WDDM- oder HIP-Ressourcen auf dem Zielgerät.

**Offen.** Der Wiederanlauf mit den realen Modellgewichten und der kalte 130k-Bildtest samt Werkzeugen auf Windows 11 / Radeon 8060S sind noch zu qualifizieren. Die Ziele 2.500–3.000 t/s Prefill und 100–130 t/s Decode bleiben offen. Flash Next weiterhin gesperrt.

## G81R5 · Geprüftes Windows-Testpaket

**[Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816/artifacts/18129831282)** · [Prüfsummen](PORTABLE.md) · [Ergebnisse](G81R5.md) · [Bauanleitung](BUILD.md) · [Labor](lab86/README.md)

- [Windows x64](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816) mit 652 bestandenen Tests, danach 33 bestandene Tests im gebauten Adapter. Zählung und Chat mit 400 zusätzlichen Nachrichten und großem Bild, SSE2-Aufruf, Studio-Steuerfragen, lokale MCP-Fehlerfälle und Speicherwächter. Beide Starter unter eingeschränktem PATH geprüft. Alle sechs optionalen Programme geladen und Abbruch ohne GPU-Aufruf geprüft. Der Flash-Test bleibt eine Startverweigerung.
- Lokal 652 Tests, davon 647 bestanden und fünf plattformabhängig übersprungen. Fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen bestanden. Zwei TCP-Durchläufe mit je 65 exakten Übertragungen und Rückkehr nach Abbruch. Zwei verschiedene gleich große PNGs in A–B–A zweimal, 18 Originalanfragen und sechs Steuerproben. Flash-Inventur bytegleich.
- Paketprüfung von 487 Dateien einschließlich Manifest, 35 Laufzeitmodulen, 23 Startern und 374 nativen Dateien. Gegenüber G81R4 blieben 474 Nutzdateien gleich, neun Adapterdateien änderten sich und drei kamen hinzu. Keine Datei entfiel. Zweite Assemblierung einschließlich Inhaltsvergleich und binäridentischer Windows-ZIP-Reproduktion bestanden. Für alle sechs Versuche das isolierte Verzeichnis mit jeweils sieben Dateien geprüft.
- [HIP-Versuch](https://github.com/Griggelor/OwnGufo/actions/runs/52482967780) für gfx1151 kompiliert. 22 Wave32-Kernel ohne ausgewiesene Registerauslagerung. CPU-Referenz und fünf gezielte Defekte geprüft. [Wörterbuch](lab86/copy/VIEWS.md) und [Qwen4](lab86/qwen/README.md) unter ASan/UBSan, LeakSanitizer in dieser Umgebung nicht nutzbar. Neue Verfahren für Draft-Auswahl und Kontextkopien im Modell inaktiv.
- Reale 8060S, 130k kalt mit Vision und Tools, Tokenqualität, Streaming-Pausen, Speicher unter Last und der Auslöser des G64-Stillstands bleiben offen. StrictVRAM unverändert. Kein SSD-Streaming, Flash Next gesperrt.

## G81R4 · Geprüftes Windows-Testpaket für Nano 95B

**[Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/artifacts/18004240098)** · [Prüfsummen](PORTABLE.md) · [Ergebnisse](G81R4.md) · [Bauanleitung](BUILD.md) · [Labor](lab85/README.md) · [Roadmap](ROADMAP.md)

| Prüfung | Ergebnis |
|---|---|
| [Windows 2022](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/job/161347979473) | 636 Tests bestanden ohne Überspringen. Fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen bestanden. |
| [Linux-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/job/161347979369) | Vorherige Speicher- und Native-Prüfungen, G81-Overlay, 5 Rust-Tests und dichter Prefill-Vergleich bestanden. Lokal 631 von 636 Tests bestanden, fünf Windows-Fälle übersprungen. |
| [Windows-Paket](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/job/161349332590) | 32 Tests am gepackten Adapter, SSE2-Aufruf, frische Installation mit minimalem PATH, beide Starter, native CLI, Offline-Prüfungen und Sperren bestanden. Fünf separate Operatoren geladen und vor Rechenstart abgebrochen. |
| Unabhängige Prüfung | 484 Dateien einschließlich Manifest, 34 Module, 22 CMD-Starter. Alle 483 Nutzdateien und das rekonstruierte Manifest geprüft. 472 bisherige Nutzdateien bytegleich, darunter alle 374 unter `gufo/`. Acht geändert, drei ergänzt, keine entfernt. [Windows-ZIP binär reproduziert](lab83/repack.py). |
| Entpackter Adapter | Zweimal 65 exakte Übertragungen, Abbruch und Wiederanlauf. Elf SSE2-Prüfungen im zweiten Lauf. [Zusätzlich 18 exakte Übertragungen](lab85/loopback85.py) bei zwei gleich großen PNGs mit identischer Vorlage. Alle fünf Operatoren separat mit je sieben Dateien vorbereitet. Flash-Offlinedaten entsprechen der Referenz. |
| [HIP-Labor 85](https://github.com/Griggelor/OwnGufo/actions/runs/52177522689) | Zwölf gfx1151-Kernel für Windows gebaut. ASan/UBSan ohne Leckprüfung. 200.704 IDs je Arm, 1.204 simulierte Blöcke und zehn erkannte Fehler in zwei CPU-Versuchen. Die GPU-Ausführung steht aus. |
| [Drafter und Auswahl](lab85/README.md) | 4.096 Vergleiche der Verifikationsgrenzen, 4.608 Sortiervergleiche und 588 Abläufe der geführten Auswahl einschließlich 178 Rückfällen auf den Host. Offline, keine geänderte Produktsteuerung. |

**Feldstatus offen.** Zuerst `Adapter/Nano-Serie.cmd`. Für die kalte Bildanfrage mit 130.000 frischen Eingabepositionen, Vision und Tools liegen weder neue Raten noch ein Stabilitätsnachweis auf Windows 11 / Radeon 8060S vor. StrictVRAM aktiv. Kein SSD-Streaming. Flash Next bleibt nach dem ungeklärten G64-Stillstand gesperrt.

## G81R3 · Windows-Vollpaket freigegeben für den Nano-Test

**[Geprüftes Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/artifacts/18000670976)** · [Bericht und Messdaten](G81R3.md) · [Prüfsummen](PORTABLE.md) · [Labor](lab84/README.md) · [Übernahmeentscheidungen](lab84/upstream.md)

| Prüfung vom 27.12.2026 | Ergebnis |
|---|---|
| [Windows Server 2022](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/job/161324239665) | 609 von 609 Tests in 141,084 s. Reguläres Python meldet `scanner=python`. Fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen bestanden. |
| Arbeitsbereich | 604 bestanden, fünf Windows-Prüfungen lokal übersprungen, 67,085 s. Fünf MCP-Szenarien bestanden. Drei neue Testfehler wegen eines Booleschen Werts anstelle einer Rückruffunktion vor der abschließenden Wiederholung korrigiert. |
| [Linux-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/job/161324240071) | Bestehende native Prüfungen, MTP-, Wörterbuch-, Prefill- und KV8-Vergleiche, fünf Rust-Tests, 90.720 Scannerpositionen, 256 Byteklassen, sechs ungültige Bereiche und 56 JSON-Gegenproben bestanden. Vollständiger CPU-Vergleich des neuen Filters über 1.026 Zeilen mit sechs gewollten Überläufen und 2.088.960 IDs unter ASan und UBSan. |
| [Windows-Bau und frische Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/job/161325480012) | Weitere 26 Adaptertests in 44,429 s. `scanner=sse2` bei zwei großen Anfragen. Beide Starter, minimales PATH, Programmversionen, Nano-MTP, Qwen4 Q4 mit MTP und DFlash2, Qwen4 Q8 mit DFlash2, unpassende Laufzeit, Flash-Diagnose und Sperre geprüft. Ladetest und Abbruch aller vier optionalen Programme. |
| [HIP-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52169856967) | [Erster Versuch](https://github.com/Griggelor/OwnGufo/actions/runs/52169552681) durch Aufruf einer Gerätefunktion in der Host-Gegenprobe gescheitert. Separate skalare Ordnungsfunktion ergänzt. Elf Wave32-Kernel ohne gemeldete Registerauslagerung. Kein GPU-Lauf. |
| Archiv und Installation | SHA-256 und CRC geprüft. 481 Dateien mit 33 Laufzeitmodulen und 21 CMD-Startern. Alle 480 Nutzdateien unabhängig rekonstruiert. 374 native Dateien, Referenz und Labore 82/83 unverändert. Kein Wegfall gegenüber R2. [Windows-ZIP reproduziert](lab83/repack.py), für G81R2 ebenfalls wiederholt. Jedes Laborprogramm einzeln mit genau sechs Abhängigkeiten bereitgestellt. Beide Kernelberichte und alle 25 Offline-Flash-Szenarien bytegleich. |
| HTTP im entpackten Adapter | Linux-Test mit simuliertem Modellserver. Je 65 exakte Übertragungen, Abbruch nach 49,84 ms mit Python bzw. 50,07 ms mit neu kompiliertem SSE2-Helfer. Folgeanfrage erfolgreich und jeweils sechs offene Dateideskriptoren vor und nach dem Test. Elf SSE2-Meldungen aggregiert und fünf absichtlich fehlerhafte Meldungen zurückgewiesen. |
| Zusätzliche CPU-Prüfungen | 1.132 simulierte Blöcke und fünf erkannte Fehler. 19.440 geführte Einzelentscheidungen, 36.000 Baumabläufe, 56 zusätzliche Stoppfälle und sieben erkannte Fehler. 24.640 Kürzungsvergleiche sowie 1.024 Passfolgen, G81R2- und G81R3-Serien aus Testdaten und sieben Ablehnungen im neuen Auswerter. Keine Aussage zur Leckfreiheit bei deaktiviertem LeakSanitizer. |

**Getrennter historischer Lauf.** Die gemeinsame `host.cpp` löste auch das alte [G64-Paket](https://github.com/Griggelor/OwnGufo/actions/runs/52170486264/job/161325498210) aus. Dort waren beide Prüfjobs erfolgreich, das frühere Eingangsarchiv 17560916763 fehlte bei GitHub (HTTP 404). Der Lauf 51078662506 listete keine Artefakte. Die G64-Paketierung ist jetzt auf explizite historische Eingaben und manuellen Start begrenzt. Die Prüfungen bleiben erhalten. [Der aktuelle Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295) bestand alle drei Jobs.

**Zielhardware offen.** Kein Windows-11-Modelllauf, keine Aussage zum 130k-Durchsatz, zur GPU-Wirksamkeit oder zur Ursache des Systemstillstands. StrictVRAM aktiv, kein SSD-Streaming, Flash Next bleibt gesperrt.

## G81R2 · Vollpaket und identischer Wiederaufbau geprüft

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/artifacts/17998819151)** · [Prüfsummen](PORTABLE.md) · [Rundenbericht](G81R2.md) · [Übernahmeentscheidungen](lab83/upstream.md) · [GPU- und CPU-Versuche](lab83/README.md)

| Prüfung vom 27.12.2026 | Ergebnis |
|---|---|
| [Windows 2022](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/job/161312964397) | 597 von 597 Tests in 153,870 s. Fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen bestanden. |
| Arbeitsbereich | Vorher 569 Tests, davon 564 grün. Abschließende Wiederholung mit den endgültigen Pins in 71,506 s. 592 bestanden und fünf systemspezifische Prüfungen nur auf Windows ausgeführt. Alle fünf MCP-Szenarien bestanden. |
| [Linux-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/job/161312964733) | Kumulative native Prüfungen, MTP-Referenz, Prefill-Gegenprobe unter ASan und UBSan, drei absichtliche Adressfehler erkannt, KV8-Test, 25 Flash-Szenarien und fünf Rust-Tests bestanden. |
| [Windows-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/job/161314088048) | 26 zusätzliche Adaptertests in 46,251 s. Beide Starter tragen G81R2 und die erwartete G81-Engine. Nano-MTP, Qwen4 Q4 mit MTP und DFlash2, Qwen4 Q8 mit DFlash2, falsche Laufzeiten und Indexfehler geprüft. Flash offline und Sperre beider Starter bestanden. |
| Frische Installation | Prefill und Kompakt starteten den Ladetest. MTP führte die vollständige Hostprüfung ohne GPU durch. Alle drei CMD-Starter brachen bei negativer Antwort korrekt ab. Nativer CLI-Vertrag auf minimalem PATH geprüft. Kein Modellstart auf der Radeon. |
| [HIP-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52166633190) | Beide EXEs auf gfx1151 kompiliert. [14 Kernel](lab83/kernels.json) mit Wave32 und ohne gemeldete Registerauslagerung. Vorbauten [52165719354](https://github.com/Griggelor/OwnGufo/actions/runs/52165719354) und [52166477615](https://github.com/Griggelor/OwnGufo/actions/runs/52166477615) durch überarbeitete Adressierung und unterscheidbare Abfragezeilen ersetzt. |
| Unabhängige Paketprüfung | SHA-256 und CRC beider GitHub-Hüllen und innerer ZIPs geprüft. 478 Dateien, darunter 374 native Dateien, 32 Python-Module und 20 CMD-Starter. Alle 477 Nutzdateien aus den getrennten Eingaben bytegleich rekonstruiert. Mit Windows-Sortierung, Zeilenenden und ZIP-Kennung auch das gesamte Windows-ZIP [bytegleich reproduziert](lab83/repack.py). |
| Frisch entpackter Adapter | Alle drei Programme mit je sechs Laufzeitdateien separat bereitgestellt und gegen die Bindungen geprüft. 25 Offline-Flash-Szenarien bytegleich. [HTTP-Test](lab81r1/loopback.py) mit simuliertem Modellserver, 65 exakte Übertragungen, vorbereitete IDs, Abbruch in 50 ms, Folgeanfrage erfolgreich und unverändert sechs offene Dateideskriptoren. |
| Weitere lokale Prüfungen | [Wörterbuch](lab83/lookup83.md) mit 45.483 Vergleichen und 432 zusätzlichen Historien unter ASan und UBSan. [Kürzungsrechnung](lab83/check_caps.py) mit 24.640 exakten Vergleichen, synthetischer Serie und sechs Ablehnungen. Keine Aussage zur Leckfreiheit bei deaktiviertem LeakSanitizer. |

**Feldstatus.** Kein neuer G81R2-Lauf mit echten Gewichten auf der Radeon 8060S. StrictVRAM, der unveränderte native G81-Pfad, BF16-Vision und die Sperre von Flash Next bleiben erhalten. [Nächster Versuch](ROADMAP.md) ist eine normale Nano-Serie. Die früheren Ergebnisse folgen zur Einordnung.

## G81R1 · Vollpaket geprüft, Feldmessung offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/artifacts/17994362121)** · [Prüfsummen](PORTABLE.md) · [Entscheidungen und Messungen](G81R1.md) · [Upstream](lab81r1/upstream.md) · [Gegenprobe](lab82/README.md)

| Prüfung vom 27.12.2026 | Ergebnis |
|---|---|
| [Windows-Vertrag](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/job/161276818325) | 569 von 569 Tests in 136,371 s. Fünf isolierte MCP-Szenarien mit zwei verlorenen Antworten, Neustart und Rücklesen bestanden. |
| Arbeitsbereich | 569 Tests in 184,088 s. 564 bestanden und fünf systemspezifische Windows-Prüfungen ausgelassen. Alle fünf in der Windows-CI enthalten. Fünf MCP-Szenarien bestanden. |
| [Linux-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/job/161276818084) | Kumulative native Prüfungen, G81-Transformation mit CRLF- und Fehlerfällen, 25 Flash-Szenarien, fünf Rust-Tests des Textstarters und neuer CPU-Vergleich für Labor 82 mit ASan und UBSan bestanden. |
| [Windows-Bau und Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/job/161277809635) | 26 zusätzliche Adaptertests. Beide Starter melden G81R1 mit nativer G81-EXE. Nano-MTP, Qwen4-MTP/DFlash2, isolierte HIP-Kopien A/B, Negativfälle für Index und Laufzeit, Diagnose, Flash-Sperre, Laden und Abwählen der separaten EXE sowie native Hilfe bestanden. |
| Archiv und unabhängiger Zusammenbau | SHA-256 und CRC für beide Hüllen und beide inneren ZIPs geprüft. 472 Dateien, darunter 374 native Dateien, 30 Python-Module und 18 CMD-Starter. Alle 471 Nutzdateien bytegleich. Manifest als JSON identisch. ZIP-Hülle und Manifest-Zeilenenden sind plattformabhängig. |
| Frisch entpacktes Vollpaket | Import ausschließlich aus dem Paket. EXE und sechs Laufzeitdateien mit insgesamt 141.733.344 Bytes isoliert kopiert und geprüft. Erneut 25 Flash-Zeilen bytegleich. [HTTP-Test](lab81r1/loopback.py) auf Linux mit simulierter Engine und 65 geprüften Übertragungen. Abbruch nach 49,78 ms beim blockierten Senden, Folgeanfrage erfolgreich, offene Deskriptoren vor und nach dem Test jeweils sechs. |
| [HIP-Programm](https://github.com/Griggelor/OwnGufo/actions/runs/52154231515) | Für Windows gfx1151 kompiliert. [Zehn Wave32-Kernel](lab81r1/kernel-report.json) in einer separaten EXE. Nur der Lader wurde auf Windows ausgeführt. Der Vergleich von vollständiger und selektiver Nacharbeit steht auf der 8060S aus. |

Die vorangegangenen Versuche [52155314536](https://github.com/Griggelor/OwnGufo/actions/runs/52155314536) und [52155588936](https://github.com/Griggelor/OwnGufo/actions/runs/52155588936) blieben wegen der alten Flash-Testkennung bzw. des Windows-Umgebungsschlüssels rot. Nur der [abschließende Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288) ist Lieferstand. Für die Bedienung gilt die [Anleitung](README.md). StrictVRAM und die Flash-Next-Sperre bleiben aktiv. Weder der reale Nano-Durchsatz bei 130.000 frischen Eingabepositionen noch eine Behebung des G64-Stillstands ist nachgewiesen.

## G81 · Windows-Vollpaket geprüft, Messung mit Nano auf der 8060S offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/artifacts/17989408493)** · [Prüfsummen](PORTABLE.md) · [Änderungsbericht](G81.md) · [Versuchsprotokoll](lab81/README.md) · [Externe Befunde](lab81/upstream.md)

| Prüfung vom 27.12.2026 | Ergebnis |
|---|---|
| [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919) | Build für Windows x64 und gfx1151 erfolgreich. Anwendung, Testprogramme und HIP-Referenz stammen aus demselben Lauf. Die nativen Testprogramme wurden hier gebaut. Der Bundle-Auftrag überspringt die getrennten CPU- und Rust-Teststufen. |
| [Linux-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/job/161239626886) | Allokator, kumulative Transformation und native Hostvergleiche einschließlich ASan und UBSan bestanden. Fünf Rust-Tests im Textstart-Modul bestanden. 78.850 Fälle der geführten Tokenwahl stimmten mit der Referenz überein. |
| Arbeitsbereich | 535 Tests in 118,550 s, davon 530 bestanden und fünf Windows-Prüfungen ausgelassen. Fünf getrennte MCP-Szenarien bestanden. |
| [Windows-CI](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/job/161239627239) | 535 von 535 Tests in 136,910 s bestanden. Fünf isolierte MCP-Szenarien mit Antwortverlust, Neustart und Rücklesen bestanden. |
| [Frische Windows-Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/job/161240689108) | 25 zusätzliche Tests bestanden. Beide EXE-Starter melden G81 und OwnGufo-G81-4da5cd87. Feldstarter einschließlich Nano-Host, Offline-Prüfungen und Flash-Sperre bestanden. Native CLI mit minimalem Suchpfad gestartet. |
| Unabhängiger Wiederaufbau | Herkunft, ZIP-CRC und SHA-256 der Eingaben und Lieferarchive geprüft. 469 Dateien, 374 native Nutzdateien, 29 Module und 17 Feldstarter. Alle 468 Nutzdateien bytegleich, Manifest als JSON identisch. |
| Prüfung direkt aus dem entpackten ZIP | Identität, zwei Bildanfragen mit je 4 MiB Base64-Nutzlast, Streambündelung und synthetische Diagnose für Auswahl, Wartezähler, Handles und PAL bestanden. Linux weist den Windows-Start erwartungsgemäß ab. Alle 25 synthetischen Flash-Zeilen stimmen mit der Referenz überein. |
| [Prefill-Versuch](https://github.com/Griggelor/OwnGufo/actions/runs/52134932493) | Vier HIP-Kernel separat für Windows kompiliert und gelinkt. CPU-Vergleich über 72 Zeilen und sieben erkannte Mutationen. Keine Geräteausführung und kein Austausch der produktiven Prefill-Kernel. |
| [Geräteobjekte](lab81/images.json) | Alle 14 Nano-Objekte identisch. Zwei gemeinsam verwendbare Module weichen vom Vorgänger ab, darunter acht Spezialisierungen mit anderer Codelänge. Auswirkung offen. |

**Ausstehend.** Frische G81-Serie mit StrictVRAM, 130.000 frischen Eingabepositionen und Bild. Antwort, Rücklesen, Speicherverlauf und Durchsatz am selben Gerät prüfen. Der [Feldversuch](README.md) trennt Kapazität, neue Arbeit und Wiederverwendung. Ohne diese Daten ist weder der Gewinn der Hoständerungen noch das Erreichen der Zielraten belegt. Flash Next bleibt nach dem G64-Stillstand gesperrt. Nur `Flash-Plan.cmd` offline verwenden.

## G80R2 · Archivierter Vergleichsstand

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/artifacts/17984425673)** · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/de52b36b9b7d17c53b56ae1cd6b088600d4cbf37) · [CI](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326) · [Hash und Paketaufbau](PORTABLE.md) · [Befunde](G80R2.md) · [Messdaten](lab80/R2.md)

| Prüfung | Ergebnis vom 27.12.2026 |
|---|---|
| Linux im Arbeitsbereich | 483 Tests in 95,264 s, davon 478 bestanden und fünf Windows-Tests ausgelassen. Fünf isolierte MCP-Szenarien bestanden. |
| [Windows-Vertrag](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/job/161191774650) und [Linux-Allokator](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/job/161191774172) | 483 von 483 Tests in 118,789 s bestanden, darunter die fünf Windows-Prüfungen. MCP sowie separater Linux-Lauf mit Overlay und Speicherprüfungen erfolgreich. |
| [Windows-Paket](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/job/161192740267) | Weitere 25 Tests bestanden. Beide Starter melden G80R2 und die richtige native Identität, die entpackte Installation besteht die Offline- und Sperrprüfungen. Native CLI mit minimalem PATH geprüft. |
| Heruntergeladen und unabhängig zusammengesetzt | CRC und SHA-256 der äußeren und inneren Archive geprüft. 468 Dateien, 374 native Nutzdateien, 29 Module und 16 Starter gegen die Eingaben abgeglichen. Alle 467 Nutzdateien im zweiten Aufbau bytegleich, Manifest als JSON identisch. |
| Frisch entpackter Adapter | Identität, große Bildanfrage mit und ohne Umschreiben, Diagnose und Ereignisstrom bestanden. [Flash-Prüfung](lab80/flash_fixture_r2.py) mit virtuellen GGUF-Längen aus Quellstand, zweitem Aufbau und ausgeliefertem Paket ergibt dieselben zehn Zeilen ohne GPU-Zugriff. |
| Separates Labor | 347 Differenzfälle gegen G80 ohne Abweichung. 32.000 simulierte Verifikationssituationen, 16.366 Abbrüche mit erneutem Aufruf. Optimierter und instrumentierter C++-Lauf liefern gleiche Zähler. |

**Ausstehend** sind Nano mit echten Gewichten, 130.000 frische Eingabepositionen mit Bild, die physische Speicherbelegung, Qualitätskontrolle und beide Zielraten auf derselben 8060S. Der Offline-Planer beschreibt Teilkosten. Die Ursache des [Flash-Systemstillstands](FIELD64.md#7-flash-next-systemstillstand) ist offen. Keine Flash-Ausführung.

## G80R1 · Vollpaket geprüft, 8060S-Abnahme offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52123863662/artifacts/17981513576)** · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/3d53f93ed2b95ec82598bca1d88b0d60c6ed1b50) · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52123863662) · [Prüfsummen](PORTABLE.md) · [Übernahmen](G80R1.md) · [Rohdaten und Grenzen](lab80/R1.md)

| Ebene | Ergebnis am 27.12.2026 |
|---|---|
| Windows-CI | 466 Tests erfolgreich, fünf isolierte MCP-Szenarien und 25 Tests im gepackten Adapter. Die neue Bildanfrage und der nachfolgende Stream liefen mit künstlichem Backend durch den gepackten Host. Beide Starter meldeten G80R1 und die G80-EXE. Native CLI, separater HIP-A/B-Aufbau, Negativproben für DLL und Index, Offline-Diagnose und Abbruch vor Modellwahl bestanden. |
| Linux | Lokal 461 bestanden, fünf Windows-Fälle übersprungen, fünf isolierte MCP-Fälle bestanden. In CI je 45.483 Wörterbuchfälle mit 23.957 Treffern, fünf Rust-Tests des Textstarts, 1.232 strikte Filterfälle, zwölf simulierte HIP-Fehler, Kandidaten- und Q8-Kontrollen. Die bestehenden nativen Prüfungen liefen mit unverändertem Overlay. |
| Unabhängige Kontrolle | 347 identische Entscheidungen einschließlich Fehlerklasse gegen G80. 31 Q8-ABI-Mutationen erkannt. CPU-Grenztest mit 81.920 Soll-IDs. 32.000 simulierte Verifikationssituationen mit unveränderter Greedy-Planwahl bei vorgezogener Berechnung. Keine GPU-Messung daraus ableiten. |
| Download und Wiederaufbau | CRC und SHA-256 von Hülle und innerem Archiv, 468 Dateien, alle 374 nativen Nutzdateien, 29 Module und 16 Starter gegen die Eingaben geprüft. Unabhängiger Zusammenbau ergab identische 467 Nutzdateien und inhaltlich gleiches Manifest. Frisch entpackt mit isoliertem Linux-Python zusätzlich Enginebindung, 4-MiB-Bildwert, beide Schreibwege, Diagnose und Stream-Abschluss geprüft. |

**Unverändert offen** sind Windows-Laufzeit mit echten Nano-Gewichten auf der 8060S, physische Residenz, Bild- und Werkzeugqualität sowie beide Zielraten im selben kalten 130k-Bildfall. Nur `Adapter/Nano-Serie.cmd` als Einstieg. Die CPU-Prototypen und Binärprüfer gehören zum Labor. G80 bleibt als Vergleich des Adapters, G79 für den Vergleich der nativen Engine.

## G80 · Vollpaket geprüft, 8060S-Abnahme offen

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52116511470/artifacts/17979261441)** · [Prüfsummen](PORTABLE.md) · [Entwicklung](G80.md) · [Nächste Schritte](ROADMAP.md)

Der ältere [abgebrochene Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52103710944) ist überholt. Die [Adapterprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52109490640) bei `85bf837e` lief noch mit G79 als gebundener Engine. Die G80-Engine stammt aus dem erfolgreich abgeschlossenen Folgelauf für `53120555`. Die [Bindung](engine67.json) wurde erst nach erfolgreichem Abschluss und separater Prüfung der beiden Eingabearchive aktualisiert.

| Prüfung | Ergebnis und Grenze |
|---|---|
| [Nativer Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52109027057) | G80 aus 39 gebundenen Eingaben für gfx1151. Alle 31 erwarteten Marker der EXE gefunden. Vier geänderte Dateien gegenüber G79. Plattformdiagnose und Erstellung des nativen Archivs bestanden. Das Bundle-Profil überspringt die vollständigen CPU- und Rust-Suiten des separaten Testprofils. Die Linux-CI des Adapters prüfte beide Wörterbuchpfade mit je 45.483 Fällen und 23.957 Treffern sowie fünf Rust-Tests des Textstarts. |
| [Adapter und Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52116511470) | 452 Windows-Tests, fünf isolierte MCP-Szenarien und 24 Prüfungen im gepackten Adapter. Beide Starter, native CLI und frische Installation mit minimalem Suchpfad geprüft. Getrennte HIP-Kopien A/B, Negativkontrollen für Index und DLL, Feldstarter und Offline-Plan. |
| Lokale Integration | 447 bestandene Tests und fünf plattformbedingte Auslassungen unter Linux. Fünf isolierte MCP-Fälle. Synthetische HTTP- und Logdaten mit echten lokalen Verbindungen für die Bild- und Textprüfung. Der Dateivergleich G79/G80 mit echten EXE-Hashes und simulierten Messwerten erkennt den absichtlich zu kurzen Clientlauf. |
| [Filter](checks/prefill80_test.py) und [Kandidaten](checks/candidate80_test.py) | 1.232 Fälle im strikten Hostpfad, separater nicht-strikter Test, zwölf simulierte HIP-Fehler, sechs Wiederverwendungsproben und vier erkannte Mutationen. Zusätzlich fünf Mutationen der Kandidatenauswahl, fünf der Abzweigungen und sechs der Q8-Aufteilung erkannt. Fehlende, alte und überlappende Messwerte wurden mit Gegenbeispielen geprüft. |
| [Binärcode und Decode](lab80/README.md) | Sechs Q8-Vollkachelvarianten der EXE stimmen bytegenau mit den zugehörigen Laborvarianten überein. Vier Spezialisierungen melden je null VGPR-Auslagerungen, die beiden Kontrollen je 29. Sieben Tests des Auslesers. Hostkontrolle der Decode-Stichprobe und des Speicherbedarfs. Unter künstlicher Unterdeckung bleibt im schnellen Decode-Pfad eine ungeprüfte Annahme. Der Befund erfordert auf der GPU einen Abgleich von Stichprobe und Vollscan. |
| Erneute Prüfung nach Download | Hülle und inneres Archiv separat geprüft. 468 Dateien, davon 374 native Nutzdateien, 29 Adaptermodule und 16 Starter-Skripte. Alle Manifest-Hashes, EXE, HIP-Dateien und Adapterquellen geprüft. Frisch entpackt und die gebundene Engine mit den extrahierten Python-Modulen erkannt. Der unabhängige Zusammenbau unter Linux ergab dieselben 467 Nutzdateien mit identischen SHA-256-Werten. Einzige Inhaltsabweichung war die Serialisierung von `manifest.json` mit anderer Schlüsselreihenfolge und Zeilenenden. Das Linux-ZIP war dadurch 52 Byte kleiner. Ausgeliefert wird das unveränderte innere Windows-ZIP. |

**Feldabnahme.** Windows-CI und Hostversuche verwenden keine Nano-Gewichte auf der 8060S. Noch offen sind reale HIP-Ausführung und Parität, Zuwachs an Shared-Speicher, physische Residenz, Bild- und Werkzeugqualität sowie Prefill und Decode im selben korrekten 130k-Auftrag. `Adapter/Nano-Serie.cmd` ist der erste Test. StrictVRAM bleibt aktiv, Flash Next im Adapter gesperrt. [G79](G79.md) bleibt separat als Rückweg verfügbar.

## G79 · Vorherige Abnahme

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52098354360/artifacts/17971967327)** · [Prüfsummen](PORTABLE.md) · [Entwicklung](G79.md) · [Roadmap](ROADMAP.md)

| Prüfung | Ergebnis und Grenze |
|---|---|
| [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52091369502) | G79 aus 39 gebundenen Eingaben für gfx1151 kompiliert. Versions- und Plattformdiagnose sowie Bau und Validierung des nativen Archivs bestanden. Der Bundle-Job überspringt die vollständigen CPU- und Rust-Suiten des separaten Testprofils. Der Windows-Runner besitzt keine Ziel-GPU. |
| [Adapter und Testpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52098354360) | 383 Windows-Tests erfolgreich, fünf isolierte MCP-Szenarien und 24 Prüfungen der gepackten Startwege. Beide x64-Starter geprüft. Test an frischer Installation, native CLI, Versionsbindung, negative Kontrollen für Index und HIP sowie A- und B-Kopie mit eigenem Pin bestanden. |
| Host und Linux | 383 Tests lokal, 378 bestanden und fünf Windows-Prüfungen plattformbedingt übersprungen. Lauf aus dem Modulordner und aus dem Repository. Beide Wörterbuchpfade je 45.483 Fälle, davon 23.957 Treffer. In der lokalen Umgebung konnte LeakSanitizer unter Prozessüberwachung nicht starten. Der Wiederholungslauf verwendete ASan und UBSan ohne Lecksuche. Die reguläre Linux-CI lief mit der vorgesehenen Sanitizer-Konfiguration und fünf erfolgreichen Rust-Tests des Textstarts. |
| Native Kontrollfälle | Verifikation für 1–8 Zeilen, Speichergrenzen, Abzweigung und Rückwege. Indexprüfung mit Masken, Zeilenstart, Restblöcken und Kandidatenlisten bis 32.769. Absichtlich beschädigte Kopier-, Index- und Wartepfade wurden erkannt. Der FP8-Test widerlegt die allgemeine Ranggleichheit. Keine GPU-Durchsatzmessungen. |
| Feldtest und Diagnostik | Echte Studio-Verbindungen gegen simulierte Gufo-Antworten für die 65.536-Grenze sowie 6.001 Positionen, Abbruch nach 5.632 eingereichten Zeilen, direkte Folgefrage und Prozessende. Zehn Wiederholungen des Abbruchfalls bestanden. Im Testbackend wurde eine konkurrierend geteilte Logzeile auf einen Schreibvorgang umgestellt. |
| Archiv nach Download | Hülle und Nutzarchiv separat verifiziert. 459 Dateien, davon 374 native Nutzdateien, 23 Adaptermodule und 13 Starter-Skripte. EXE, beide DLLs, Manifest und Adapterquellen geprüft. |

**Behobene Prüflücken.** Ein bereits abgeschlossenes Prefill oder beobachteter Decode darf keinen positiven Abbruchnachweis liefern. Zwölf Gegenfälle machten die ursprüngliche Lücke sichtbar. Ein fehlender Modulnachweis stoppt den Feldversuch vor Freigabe. Frühere Speicher- oder Ladefehler bleiben vorrangig. Widersprüchliche Baumzähler dürfen keine Ein-Zeilen-Referenz erzeugen. Das Profil prüft die tatsächliche Form und die Quellensummen. Daten eines vorangegangenen Speicherintervalls dürfen keine neue Anfrage belegen.

**Offen auf der 8060S.** Reale Laufzeit und Genauigkeit der HIP-Kernel, vollständige Greedy-Folgen einschließlich Bild und Tool, physische Speicherbelegung sowie Treiber-, Takt- und Energieeinfluss. Die aktuelle Runde enthält kein neues Messergebnis mit Gewichten. Für die Abnahme zuerst `Adapter/Nano-Serie.cmd` und den vollständigen Sammelbericht auswerten. Bei einem Stopp zusätzlich den jüngsten Einzelbericht prüfen. Danach je nach Befund Grenz-, Wechsel-, Abbruch- oder HIP-Test. Flash Next weiterhin nur offline untersuchen.

## G73 · Nano auf Windows x64, Stand der Abnahme

[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52023191706/artifacts/17941527464) · [Nativer Build](https://github.com/Griggelor/OwnGufo/actions/runs/52015982327) · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52023191706) · [Technik und Übernahmegrenzen](G73.md) · [Prüfsummen](PORTABLE.md)

| Ebene | Geprüftes Ergebnis |
|---|---|
| Quellen | [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) einschließlich #2619. 35 an den Git-Stand gebundene Eingaben. Die allererste Overlay-Pipeline wurde nach einem Gegenbeispiel zur optionalen Speicherprobe und Korrekturen am Wartepfad ersetzt. Der ausgelieferte [native Stand](https://github.com/Griggelor/OwnGufo/commit/f0f7dda3de377dc5ddc80e4ca53f3ccf650d4035) enthält diese Korrekturen. |
| Windows-Engine | Anwendung, Prüfbinaries und benötigte NPU-Designs gebaut. GitHub hat das entpackte Bundle geprüft. Eigenständiger Download, SHA-256 und CRC aller 412 Einträge, 24 binäre Merkmale und HIP-DLL geprüft. |
| Windows-Adapter | Zwei ältere Kompatibilitätsläufe mit der vorherigen Engine [291](https://github.com/Griggelor/OwnGufo/actions/runs/52016608463) und [314 Tests](https://github.com/Griggelor/OwnGufo/actions/runs/52019272019). Der gebundene G73-Lauf besteht 315 Tests und fünf isolierte MCP-Szenarien mit unterdrückten Antworten, Neustart und Rücklesen. Python lokal unter Linux 312 bestanden, drei Windows-Tests ausgelassen. |
| Native Verfahren | Mit ASan und UBSan je 45.483 Wörterbuchfälle für SSE2 und skalaren Rückweg, jeweils 23.957 Treffer. Auswahl gegen G72 und Referenz, Grenzen, Präfixwechsel, Greedy und Sampling, Rückmeldung und Pufferlebensdauer mit Testdaten. 960 simulierte Wartefälle, fünf Wiederherstellungsfälle und fünf Rust-Tests. Elf absichtlich fehlerhafte Quellvarianten in getrennten Testkopien erkannt. |
| Speicher und Protokoll | Ein reproduzierter Übergang mit 800 MiB zusätzlicher Shared-Belegung wurde zuvor bei der Entscheidung über den nächsten Test übersehen. Neuer phasenübergreifender Spitzenwert und konservativer Rückweg. Der lokale HTTP-Verbund prüft den Abbruch vor erneutem langem Prefill bei 512 MiB Anstieg. Windows prüft über HTTP zusätzlich die Zählantwort für 130.000 und 262.144 Positionen. |
| Mehrere Dialoge | Echte lokale HTTP- und Dateivorgänge mit simulierten Modellantworten und Messwerten. Bildantwort, vollständige Codefolge, genau eine Notiz und Quittung, fehlende Bildausführung, Fehler bei einem Prefill-Token, getrennte Dialoge bei RAM-Treffer und vollständigem Miss. Kein LLM-Qualitätsnachweis. |
| Installation | Beide EXE-Starter melden `OwnGufo-G73-4da5cd87`. Zehn CMDs, fünf Abbrüche vor Modellwahl im unveränderten Paket, falscher Index, veraltete HIP-DLL, Flash-Sperre, isolierte Diagnose, Gufo-CLI und Argumentprüfung für Nano MTP sowie Qwen4 Q4 MTP, Q4 DFlash2 und Q8 DFlash2 bestanden. |
| Archive | Zwei Windows-Eingangsarchive und finales Paket heruntergeladen und verifiziert. 450 Einträge im inneren ZIP. Alle 449 Prüfsummen nach Entpacken bestätigt. 374 Engine-Dateien, 71 Nutzdateien des Adapters, drei neue Bindungsdateien und das ursprüngliche Engine-Manifest. Die 37 Dateien der Python-Laufzeit stimmen mit dem Kontrollbuild überein. Alle 449 Nutzdateien eines zweiten Zusammenbaus unter Linux sind byteidentisch. Nur das JSON-Manifest unterscheidet sich in Zeilenenden und Reihenfolge der Prüfsummenschlüssel. Die eingelesenen JSON-Werte sind identisch. |
| Identitätsprüfung | Fünf abwechselnde Messpaare auf demselben entpackten Paket im warmen Linux-Dateicache. Median mit vollständiger Merkmalssuche 242,728 ms, per Positionsindex 52,167 ms. Beide Wege berechnen die Datei-Prüfsummen neu. Das ist der Vergleich innerhalb von G73. G72 verwendete ebenfalls bereits einen Positionsindex. |

**Nächster Versuch.** [Eine Serie](README.md) mit einem frischen Verzeichnis. Den Bericht auf beide Speicherpläne, Anstieg nach Betriebsbereitschaft, Zählerabgleich, MTP- und Bildausführung, Antwort und Werkzeugwirkung prüfen. Die Mindestziele sind 2.000 frische Eingabetokens/s und 50 Ausgabetokens/s, zusammen in der ersten erfolgreichen Bildanfrage. Erst danach weitere Durchläufe und bei Bedarf den optionalen A–B–A-Wechsel planen. Physische Residenz, Geschwindigkeit, Bildqualität, die längere Stabilität der Treiber und die Ursache des Flash-Stillstands sind auf dem Zielgerät offen.

## G72 · Prüfung der gebundenen Engine

[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437/artifacts/17936190825) · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437) · [Build der Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52000564868) · [Technik](G72.md) · [Prüfsummen](PORTABLE.md)

| Ebene | Befund |
|---|---|
| Windows | 246 Tests im letzten Lauf bestanden. 24 weitere im Paketbau erneut ausgeführte Tests sind eine Teilmenge. Fünf isolierte MCP-Szenarien, beide MSVC-Starter, alle sechs CMDs, tatsächliche Gufo-CLI, vier Profil-/Drafter-Kombinationen sowie Ablehnung einer falschen HIP-Datei und eines defekten Merkmalsindex geprüft. [Vorprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52002220738) mit G71 diente nur dem Versionswechsel. |
| Linux | Lokal 246 Tests, davon 243 bestanden und drei Windows-Tests übersprungen. Diese drei liefen in der Windows-Pipeline. Fünf isolierte Werkzeugfälle mit Rücklesung. Fünf Rust-Tests des Launchers im CI. Im [ersten Endlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52008359918) scheiterte die Paarbildung unter Windows mit dem Fehlercode `metric`. Identische monotone Zeitticks reproduzieren das Problem. Der fehlgeschlagene Lauf zeichnete den Einzelwert nicht auf. Nach Umstellung auf den hochauflösenden Leistungszähler sind auch 0,401 ms unterscheidbar. Die vollständige Nix-Prüfung war lokal nicht verfügbar. |
| Native Kontrollfälle | 33 verifizierte Eingaben, Guard und Kapazitätsgrenzen, Linux- und Windows-Puffer mit nachgebildetem HIP und OS, 960 simulierte Wartefälle und fünf Wiederherstellungsfälle. 37.968 gleiche Lookup-Ergebnisse. ASan und UBSan im CI bestanden. Lokal war LeakSanitizer unter ptrace nicht ausführbar, deshalb dort zusätzlich ohne Leak-Erkennung geprüft. Alle neun gezielten Fehler in isolierten Kopien von Lookup, Windows-Puffer und Kapazität brachten die vorgesehenen Tests zum Scheitern. |
| Datenträger | Beide heruntergeladenen GitHub-Artefakte und das Innenarchiv verifiziert. 443 Einträge, 442 Prüfsummen im Manifest, 374 unverändert übernommene Engine-Dateien. Laufzeitmodule gegen den Quellstand, sechs x64-Programme bzw. DLLs auf PE-Architektur, sämtliche 18 Engine-Merkmale und Ablehnung von Byteänderungen an EXE und HIP-DLL geprüft. |
| Startkosten | Neun wechselnde Paare mit derselben G72-EXE und HIP-DLL im Linux-Dateicache. Median der Identitätsprüfung mit voller Merkmalssuche 213,521 ms, mit Index 57,654 ms. Beide lesen weiterhin beide Dateien für SHA-256. Kein Modellstart in dieser Messung. |

**Offene Gerätemessung.** Zuerst `Nano-Plus.cmd`. Bis zum vollständigen Nachweis von Geräteupload, MTP, Bild, Werkzeugrücklesung, Erholung und Speicherreserve keine Langlast. Kein Nachweis der physischen WDDM-Residenz, der echten Ladezeit oder der Tokenrate aus diesem Build. Flash Next bleibt offline. Gufo #2619 wurde nach dem Pin gemergt. Die spätere Änderung betrifft den Expertencache bei Streaming und ist in G72 nicht enthalten.

## G71 · Betriebsbedarf, Cache und Feldprüfung

[Technik und Quellen](G71.md) · [Native Windows-Pipeline](https://github.com/Griggelor/OwnGufo/actions/runs/51985145305) · [Adapterprüfung gegen die bekannte G70-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51986710427)

**[Vollpaket G71](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846/artifacts/17928908792) erfolgreich gebaut und geprüft.** [Windows-Endlauf](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846) auf [8acf596c](https://github.com/Griggelor/OwnGufo/commit/8acf596cf134ae5cae856dc656e607b5dd78ee68) mit beiden Startern, `OwnGufo-G71-3eeeacf6` und der realen HIP-Laufzeit. [Prüfsummen und Rückweg](PORTABLE.md).

- Windows-Endlauf mit 187 bestandenen Tests, 24 Tests am gepackten Adapter und fünf isolierten MCP-Fällen. Die Teilmengen überlappen sich. Die echte Gufo-CLI parste die Startargumente für Nano MTP, Qwen4 Q4 mit MTP oder DFlash2 und Q8 mit DFlash2. Ein ungültiger Kontext wurde erkannt. Alle fünf CMD-Dateien, der Flash-Offline-Ablauf, beide EXE-Einstiege und die Ablehnung einer falschen HIP-DLL auch bei `--list-devices` wurden geprüft.
- Die native Bundle-Pipeline hat den Plattformtest, Paket- und Abhängigkeitskontrollen bestanden. Die separate vollständige Upstream-CPU-Suite und die vollständige Rust-Workspace-Suite sind im Bundle-Job ausgenommen. Der geänderte Text-Launcher lief separat im Linux-Job. Der vollständige native Joblog war über den Connector nicht abrufbar. Die einzelnen Jobschritte und das tatsächlich verteilte Binärpaket wurden geprüft.
- Nach dem Download SHA-256 der Hülle und des inneren ZIP abgeglichen. Von 440 Einträgen deckt das Manifest alle 439 Nutzdateien ab. Alle 374 Dateien im Gufo-Ordner sind bytegleich mit den Eingaben des nativen Builds. Zusätzlich x64-Header, Windows-Version der HIP-DLL, leere Zertifikatstabelle, Adapter-Quellen, Starter und aktiven Build überprüft. Beschädigte Kopien von EXE und DLL wurden jeweils erkannt. Keine echten Gewichte oder GPU-Leistungsmessungen auf dem CI-Host.

Die native Basis ist 3eeeacf6 mit [Overlay 4e584692](https://github.com/Griggelor/OwnGufo/commit/4e584692656c774f9c530a649ba7e103a1afb7f2). Bei zwei vorläufigen Builds wurden nach der Gegenprüfung weitere Lücken geschlossen. Die Pipeline ersetzte die Läufe durch den endgültigen Quellstand. Kein Paket aus einem abgebrochenen Lauf verwenden.

- Ausgangsstand lokal 135 von 138 Tests bestanden, drei Windows-Fälle ausgelassen. In G71 lokal 184 von 187 bestanden, dieselben drei systemabhängigen Fälle ausgelassen. Unter Windows liefen alle 187 sowie 24 Prüfungen der gepackten Starter und fünf isolierte MCP-Szenarien mit dem G70-Pin. Beide EXE-Einstiege und fünf CMD-Starter berücksichtigt.
- Auf dem Host bestehen die C++17/20-Gegenproben mit simulierten HIP-, WDDM- und RAM-Werten, 960 Fälle mit zwei verschiedenen Wartezeiten und fünf Wiederanlauffälle. Cargo hat alle fünf Tests des angepassten `gufo-text-launch` bestanden, darunter geworfene Ladefehler. Der Nix-Formatlauf war im lokalen Bearbeitungscontainer nicht verfügbar.
- [Acht absichtliche Fehler](checks/mutations71.py) in verworfenen Testkopien wurden erkannt. Sechs lösten C++-Assertions aus, darunter weggelassenes Wachstum, falsche Heap-Rundung, fehlende Hostprüfung, Cache-Grenze um ein Byte, akzeptiertes Managed Memory und übergangene Direkt-Pins. Die fehlende Sitzungs-Hosttabelle wurde durch die Quellprüfung erkannt, ein geänderter Endhash der Launcher-Übernahme durch den Blob-Abgleich.
- Der Test über zwei lokale HTTP-Verbindungen beweist die Weiterleitung des Abbruchs an einen simulierten Server. Wiederkehrende und abgeschnittene Streams wurden getrennt geprüft. Das ist keine Messung der tatsächlichen Abbruchlatenz des Modells. Die echte GPU-Abnahme, 130k-Bildlast und Flash-Freigabe sind offen. Keine PR und keine Veröffentlichung.

## G70 · Gemeinsame Gewichtsprüfung vor dem Upload

[Technik, Fehler und Testplan](G70.md) · [Native Übersetzung](https://github.com/Griggelor/OwnGufo/actions/runs/51914267625) · [Adapter mit bisherigem G69-Pin](https://github.com/Griggelor/OwnGufo/actions/runs/51915586813)

Der Adapter mit altem Pin hat nach dem Zeitstempelfix 137 Windows-Tests, fünf MCP-Fälle, den Linux-Hosttest, 21 Tests am gepackten Adapter und die Modellvorschau mit beiden Startern bestanden. **[G70-Vollpaket](PORTABLE.md) verifiziert.** [Endlauf mit G70-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51920018410) erfolgreich. 138 Windows-Tests, fünf MCP-Fälle, 21 Tests am gepackten Adapter und beide Starter im frisch entpackten Paket. Nach Download alle 401 Einträge und die 341 nativen Dateien gegen die Eingänge geprüft. Die 137 Tests oben gehören zum früheren Zwischenlauf. Keine lokale 8060S-Abnahme. Kein Durchsatzvergleich. Flash bleibt auf die Offline-Prüfung beschränkt. Keine externe Veröffentlichung.

## G69 · Windows und Gufo #2560

[Technik, Eingrenzung und Tests](G69.md) · [G69-Adapter mit Referenz-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51860998035) · [G68 nativ](https://github.com/Griggelor/OwnGufo/actions/runs/51860553455) · [G69 nativ](https://github.com/Griggelor/OwnGufo/actions/runs/51860553591)

**G69 bleibt der [geprüfte Rückweg](PORTABLE.md).** Beide nativen Windows-Bauten und der [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/51866650360) sind erfolgreich. 108 Windows-Tests, 14 Prüfungen am gepackten Adapter, neue G69-EXE, beide Starter und Archiv verifiziert. Nächster Schritt ist der kurze Nano-Lauf nach [Geräteplan](G69.md#geräteabnahme). Die erste G68-Übersetzung scheiterte am Sprachstandard des HIP-Ziels. Die [Korrektur](https://github.com/Griggelor/OwnGufo/commit/fa33aedf363d2d45bbbcbe542d64e68f05cb0393) isoliert die C++20-Abfrage. Keine Geräteabnahme, kein Upstream-PR. Flash Next bleibt offline.

## G67 / G68 · Gemeinsame Speicherrunde

[G67 mit Original-Engine getestet](G67.md). Die angeforderte Platzierung dort ist schwächer als der native Modus. Den früheren [Fehlversuch](https://github.com/Griggelor/OwnGufo/actions/runs/51852904241) nicht als Download verwenden.

## G66 · 25.12.2026

[Technik und Tests](G66.md) · [Komplettpaket und Rückweg](PORTABLE.md) · [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776821964)

- Adapter 5a0fa562, Gufo-Entwicklungsbuild c8fe0858 mit #2512 und #2523. Vollständige Windows-CLI, zwei entpackte Starter, 71 Windows-Tests und 13 Pakettests bestanden. Steuerung über denselben Studio-Ordner. Mehrfachdiagnose, explizite Ladeübergabe, numerische Offload-Prüfung, bekannte EXE-Hashes, Queue- und Speicherdiagnose.
- Neue Geräteinferenz, Leistung und tatsächliche Stream-Parallelität offen. Der letzte schnelle Nano-Vergleich stammt von G65 mit 0.44. Flash Next auf dem betroffenen System weiter gesperrt. Kein geänderter G64-Speicherpfad und kein externer PR.

## G65 · Feldtest vom 24.12.2026

**[Nano-Regression bestätigt](FIELD65.md).** Mit G65 waren beide Engine-Versionen ladbar. Bei 6.001 frischen Positionen erreicht Gufo 0.45.0 im Decode 10,5 Tokens/s, nach dem Rückwechsel 0.44.0 wieder 49,1. Bis zur Klärung [0.44 für Nano](PORTABLE.md) verwenden. 0.45 wählt Streaming nach Host-RAM und lädt alle Experten in den GPU-Cache. Hohe Wartezeit beim Rücklesen der Routen, kein messbares laufendes Nachladen in den Intervallen. Der Anteil der Speicherentscheidung am Durchsatz ist noch offen.

- Drei Abbrüche vor dem Engine-Start. `--no-mmap` und die GPU-Layer-Prüfung am ausgelieferten Parser reproduziert. Der erste Fehler ist keiner Option eindeutig zuzuordnen. In beiden erfolgreichen Läufen BF16-Projektor, MTP und High-Reasoning angefordert.
- Beide Windows-Archive verglichen, HIP-Laufzeit und geprüfte BLAS-Dateien bytegleich. Lokaler Kapazitätstest und simulierte Grenzen bestanden. 0.45 mit angepasster Platzierung auf der 8060S noch nicht getestet. Keine neue Engine oder Adapterversion ausgeliefert.

## G65 · Lieferstand vom 24.12.2026

[Bestandsaufnahme](G65.md) · [Adapterstand b1428f59](https://github.com/Griggelor/OwnGufo/commit/b1428f59e70e163ca7dc985f7638d960442d3ddc) · [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235). Getrennte Ordner und neue Original-Engine. Studio und der native G64-Quellstand blieben unverändert.

| Prüfung | Ergebnis | Aussagegrenze |
| --- | --- | --- |
| [Erster Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51672840695) | 54 von 55 bestanden. Vergleich von langem und kurzem Windows-Temp-Pfad korrigiert | Gleicher Ordner, unterschiedliche Schreibweise. Test vergleicht jetzt Dateisystemidentität |
| [Windows Server 2022](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/job/159730996521) | 57 von 57, 23,16 s. Zusätzlich fünf isolierte MCP-Szenarien mit Wiederanlauf und Rücklesen | Einschließlich Windows-Prozessschutz und Betriebssystemzählern. Kein Nachweis der AMD-GPU-Zähler oder produktiver Werkzeuge |
| [Adapter-ZIP unter Windows](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/job/159731301710) | MSVC, eingebettetes Python, Versions- und Hilfeabfrage, 13 von 13 Tests in 22,64 s aus entpacktem Pfad mit Leerzeichen | Echte Starter, synthetischer Gufo-Prozess. Testserver fehlt absichtlich im Lieferpaket |
| Linux | 55 bestanden, zwei Windows-Tests ausgelassen, fünf MCP-Szenarien bestanden | Gegenprobe mit synthetischen Modellen |
| Ausgeliefertes Vollpaket | Alle 417 Dateien einzeln gegen Manifest und Eingangsarchive geprüft. Versionsabfrage erkennt 0.45.0. Studio-Ordnerwahl und 12 Startfälle je Variante der Reasoning-Erkennung bestanden | Geprüfte Studio-Ausschnitte und Ordnerwähler von 28affbc, keine vollständige Desktop-Sitzung |
| [Aktueller Studio-Zählcode](https://github.com/unslothai/unsloth/blob/9aa60f5bd8b5535c6ad2e6f791d0ea08f78b5f11/studio/backend/core/inference/llama_cpp.py#L74725-L74807) | Mit den entpackten Skripten und HTTPX 0.28.1 lieferten native Zählung, Render-Plus-Tokenize und Prompt-Rückruf jeweils die erwarteten 1.191 Positionen | Originale innere Zählfunktionen isoliert ausgeführt, Memo- und Tool-Hilfen sowie Gufo simuliert. Kein Nachweis echter Bild-Tokenzahlen |

Nullwerte anstelle von Token-IDs gibt es nur in der speziell markierten Studio-Längenabfrage. Ein zweiter Client, ein falscher Prompt, eine ungültige Länge und fehlende Identität dürfen diese Zählung nicht nutzen. Der realen Inferenz geht eine separate Zählung voraus. Für einen fremden Gufo-Build bleiben Starterkennung und Modellinferenz getrennte Prüfungen.

**Als Nächstes** die [G66-Prüfungen](ROADMAP.md) zu Startparametern und Nano-Decode ausführen, anschließend Bild, Folgefrage, Abbruch, Speicherfreigabe und Langkontext abnehmen. Flash-Startsperre beibehalten. Die Funktion begrenzt keine laufende fremde Engine.

## G64

- **[Flash Next · Systemstillstand am 23.12.](FIELD64.md#7-flash-next-systemstillstand)** Windows fror ein, der Bildschirm wurde schwarz und ein harter Neustart war erforderlich. Der Nutzer sah den Hänger beim Prefill. Das Serverlog zeigt vier abgeschlossene Chats und zwei Warnungen im Leerlauf. Ein anschließender Modell-Prefill ist nicht protokolliert. Im Task-Manager waren 95,2/95,8 GB dediziert und 15,7/15,9 GB gemeinsam belegt, bei 31,2 GB belegtem RAM und 100 % SSD-Aktivität. Flash-Tests auf dem betroffenen Rechner pausieren. Die allgemeine Sitzungsprüfung kann geteilten Speicher mitrechnen. Die konkrete Ursache bleibt offen. [G65 · Priorität 0](ROADMAP.md#priorität-0-für-flash-next-unter-windows).

- **[Flash Next über Lemonade mit MTP](FIELD64.md#lemonade-mit-mtp).** 262.144 Plätze, gut 5.500 tatsächlich genutzte Promptpositionen, 38,48 Tokens/s ab dem zweiten Token über zwei Antworten. Rulith Test60 erreichte bei vier Textantworten 38,46 Tokens/s. Nach dem Laden meldete HIP 14.065 MiB frei gegenüber 31.348 MiB in Rulith Test59. Entladen erfolgreich. Aufgaben und Builds unterscheiden sich. Kein Nachweis der Langkontextstabilität.

- **Referenz auf der 8060S bestätigt.** [G63d erreichte den ersten Chat](G64.md) mit 7.535 neuen Positionen, 2.005,5 Prefill-Tokens/s, 43,3 Ausgabetokens/s und 901 akzeptierten Vorschlägen. Das Vorladen aller Experten funktionierte. CPU-Ursache und Ausmaß einer möglichen Verbesserung sind offen.
- **Umgesetzt.** Nano entscheidet bei großem dediziertem Windows-Speicher nach HIP und DXGI über residente Gewichte. CPU-Zeiten für Engine und Adapter, kurze Geschwindigkeitszeile und exakte Token-IDs für die Studio-Zählung ergänzt. [Native Pipeline](https://github.com/Griggelor/OwnGufo/actions/runs/51078662506) · [Tests und Lieferstand](PORTABLE.md).
- **Lokal bestanden.** 132.651 Kombinationen plus Grenzfälle für die Speicherentscheidung, 33 Python-Tests und fünf isolierte MCP-Szenarien. Ein zusätzlicher Test setzt Windows voraus. Zwölf Startvarianten aus dem unveränderten Studio-Quellstand bestanden.
- **[Nativer Windows-Bau bestanden](https://github.com/Griggelor/OwnGufo/actions/runs/51078662506).** [Engine 9886d5d1](https://github.com/Griggelor/OwnGufo/tree/9886d5d175e40cac27d8c199f3ec2a4427e64595), HIP für gfx1151. Kapazitätstest, Kompilierung, Windows-Anwendungsprüfungen, Paketvalidierung und Digest erfolgreich. Der Workflow verwendete den Teil `bundle`. Die vollständigen separaten CPU- und Rust-Suiten wurden nicht ausgeführt.
- **[Windows-Paket bestanden](https://github.com/Griggelor/OwnGufo/actions/runs/51092380394).** 34 Tests einschließlich CPU-Zeitabfrage unter Windows, fünf isolierte MCP-Szenarien, CLI der eigenen Engine sowie zwölf weitere Prüfungen mit gepackten Startern und simuliertem Modellserver. Die Kurzzeile `event=studio_cpu` erschien für Lade- und Chatintervalle. Die Testprozesse liefern keine Aussage zur Last der realen Inferenz.
- **[Auslieferung geprüft](PORTABLE.md).** Nach erneutem Download beide ZIP-Prüfsummen, 395 Manifest-Einträge und Identität der Engine bestätigt. Ordnerwahl und zwölf Startkombinationen aus unverändertem Studio-Code bestanden. Die lokale Probe des Skriptpakets lieferte nur das geänderte Modul und verweigerte einen Stand mit zusätzlicher Änderung im Engine-Quellbaum. Der erste reguläre Skriptversand steht noch aus.
- **[G64 im Feld am 23.12.](FIELD64.md)** Nano startete mit `dedicated_vram`, `resident` und `allocation_fallback=0`. Erster Chat 1.963,0 / 45,5 Tokens/s bei 7.535 neuen Positionen. 2,181 mittlere logische Kerne für Gufo und 0,005 für den Adapter. Folgechat 37,5 Tokens/s bei 8.200 übernommenen Positionen. Beide HTTP 200. Die beiden anderen Startversuche endeten bereits in der Profil- bzw. Argumentprüfung.
- **[Zweiter Nano-Lauf](FIELD64.md#5-zweiter-nano-lauf).** Vier reguläre Antworten mit 44,8 / 76,8 / 122,1 / 136,0 Tokens/s und 40,9 bis 94,3 % Draft-Akzeptanz. In den Chatintervallen belegte die Engine im Mittel 2,49 logische Kerne, der Adapter 0,004. Bei den beiden Antworten mit je neun frischen Positionen sank die CPU-Zeit je Ausgabetoken von 36,11 auf 22,42 ms. Der genaue Anteil der Sampling-Änderung ist offen.
- **Noch offen.** MTP-Allokation, CPU-Zeit im Decode, effektives Sampling, zwei Positionen Differenz bei der Folgeanfrage, eindeutige Startdiagnose je Profil, tatsächliche Bild- und Werkzeugwirkung sowie 130k-Leistung. [Reihenfolge und Erfolgskriterien](ROADMAP.md).

## Historie bis G63d

- **PASS** für die [erste Windows-Prüfung im Fork](https://github.com/Griggelor/OwnGufo/actions/runs/51072404509). Studio bleibt unverändert.
- **FAIL im Feld mit G63c.** Die automatische Spekulationsvorgabe wurde korrekt verarbeitet. Gufo erreichte den Loader mit Nano, MTP und 262.144 Positionen. Der Projektor `mmproj-F16.gguf` scheiterte am ersten Query-Gewicht. Der alte Adapter gab BF16 aus, ohne den Tensor zu prüfen. Exitcode 1 vor der ersten Inferenz.
- **PASS lokal mit G63d.** 26 Tests bestanden. Eine Windows-Prüfung lief ausschließlich auf dem Runner. Modellordner mit F16 und BF16 sowie defekte, fehlende, umbenannte und mehrdeutige Projektoren geprüft. 345 Dateien der Referenz-Engine und Lizenzunterlagen mit G63c verglichen.
- **PASS für [G63d unter Windows](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578).** 27 Tests, neun weitere Prüfungen mit gepackten Startern und simuliertem Modellserver, fünf separate MCP-Szenarien und die echte Gufo-CLI. Nach erneutem Download [beide ZIP-Digests](PORTABLE.md), 395 Manifest-Einträge, isolierte Studio-Ordnerwahl und zwölf Startargument-Kombinationen bestätigt. Die Modell- und HTTP-Tests bestanden lokal auch mit den ausgelieferten Python-Modulen.
- G63d nutzte dieselbe Referenz-Engine wie G63c. Der eigene Windows-Bau beginnt mit G64.
- Modellstart und erste Antwort mit G63d sind bestätigt. Eine korrekte Bildauswertung oder Werkzeugwirkung ist aus diesem Log allein nicht ableitbar.

## G63c · Ursache und Korrektur

Gufo prüft in [Nano Vision](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/vision/nemochonk_vision_encoder.hip#L700-L755) für `v.blk.0.attn_q.weight` die Form 2048 × 2048, BF16 und gültige Daten. Auch ein fehlender oder falsch dimensionierter Tensor ergibt dieselbe Fehlermeldung. Der Dateiname F16 ist ein starker Hinweis. Die Originaldatei lag für eine direkte Untersuchung nicht vor. Die von G63c ausgegebene Bezeichnung BF16 war fest einprogrammiert. Der native Start hatte den expliziten Projektor aus der Kommandozeile verwendet.

[vision.py](vision.py) liest die begrenzte GGUF-Tabelle, prüft den ersten Query-Tensor und protokolliert die getroffene Auswahl. Für [Qwen](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/families/qwen/vision/encoder.hip#L484-L512) ist der kombinierte QKV-Tensor mit 1152 × 3456 maßgeblich. Eine automatische Ersetzung findet nur im Studio-Modus und bei einer F16-Standarddatei im ausgewählten Modellverzeichnis statt. Die Gewichte bleiben unverändert. Gufo prüft das vollständige Modell. Der direkte Modus, alternative Pfade und gültige BF16-Dateien bleiben erhalten.

## Speicherentscheidung

Die folgenden Angaben beziehen sich auf G63c vor der ersten Inferenz. [G63d und G64](G64.md) sind getrennt ausgewertet.

Beim Laden meldete der Prozess 89,52 GiB freie dedizierte GPU-Kapazität bei 95,83 GiB insgesamt und rund 18,24 GiB verfügbaren Host-RAM. Der [Nano-Lader](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/models/nemochonk_nano/nemochonk_engine.cpp#L847-L865) verglich 61.919 MiB für Gewichte, MTP, weitere Belegung und Reserve mit 19.123 MiB aus `HostAvailableBytes()`. Damit wurde automatisches Experten-Streaming gewählt. 6.506 MiB bezeichnen die dauerhaft geladenen Gewichte außerhalb der gestreamten Experten.

Der [Expertenspeicher](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/src/runtime/hip/expert_stream/store.cpp#L1228-L1243) prüft die dedizierte Kapazität getrennt für den Cache. Die hohe freie GPU-Kapazität und die Entscheidung für Streaming können deshalb gleichzeitig auftreten. [Gufo dokumentiert](https://github.com/Griggelor/OwnGufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/docs/models/nemochonk-nano.md#L45-L55) langsamere kalte Anfragen und höchstens 4.096 Promptpositionen pro Durchgang bei Streaming. Der konkrete Lauf endete vor dem Prefill. Ein Durchsatzverlust wurde hier nicht gemessen. `--expert-cache-bytes` würde das Streaming erzwingen. Es wird kein fiktiver RAM-Wert an Gufo gemeldet. G64 prüft die tatsächliche dedizierte Kapazität vor der Wahl des Expertenpfads.

## Verlauf und Quellen

23.12.2026 · [Nano hat im Leistungsvergleich Vorrang](ROADMAP.md#nano-und-flash-next-im-leistungsvergleich). Gufo #2350 für Nano-Prefill und #2366 für die Ausgabe von Flash Next und Qwen4 als offene Entwürfe geprüft. [Analyse im Rulith-Projekt](https://github.com/Griggelor/Qwen4-Rulith/blob/0e0b4207fd9b31a7728990574d51231f80b57516/docs/NANO_HW63.md) mit getrennten Kalt- und Warmwerten. Kein Engine- oder Adapterwechsel, neue Gerätemessungen **NOT_RUN**. G65 beginnt weiterhin mit dem Speicherschutz nach dem G64-Stillstand.

23.12.2026 · [Frühere Gegenüberstellung von Muse und Flash Next](ROADMAP.md#nano-und-flash-next-im-leistungsvergleich) ergänzt. Die Muse-Werte sind Fremdmessungen. Eigener Muse-Test und neue Flash-Messungen **NOT_RUN**. G64 und die Priorität der Speicherabsicherung bleiben unverändert.

[Integration und Chronik bis G63c](G63.md) · [Vorstudie](GUFO_STUDIO.md) · [Lemonade-Messreihen](FIELD62.md) · [Externe Benchmarks und Optimierungskandidaten](STRIX62.md)
