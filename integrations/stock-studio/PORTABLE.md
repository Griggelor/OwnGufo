# Windows-Pakete für Studio

Die [Windows-Pipeline für Studio](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio) prüft Engine und Adapter zusammen und erzeugt das ZIP für Windows x64. Erst nach bestandener Archivprüfung wird der jeweilige Download hier festgehalten. [Installationsanleitung](README.md).

## G89 · 01.01.2027 · Windows x64, StrictVRAM

[OwnGufo-G89-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631/artifacts/18403694332) · 152.319.922 Byte · 539 Nutzdateien und `manifest.json` · [Paketcommit 565b9bbc](https://github.com/Griggelor/OwnGufo/commit/565b9bbc0b58986ec7078bdfa460adc3a8df46c3)

SHA-256 `593e932b033eeff8540ae5a25ddaeb498057a9b6fca23b8659a3a2d375bcec01`. Das direkte GitHub-Artefakt ist laut Aufbewahrungsfrist bis zum 31.01.2027 verfügbar.

Das Paket startet weiter mit einem Slot, StrictVRAM und Nano MTP. Das Standardbudget für Checkpoints beträgt bis zu 2.048 MiB. 4.096 MiB, andere Expertenzugriffe, die neue Wörterbuchreihenfolge und MTP-Tiefen sind getrennte Versuche. Die Adapter- und Ereignisversion G88 bleibt aus Kompatibilitätsgründen erhalten. Paketkennung und Startbanner tragen zusätzlich G89.

Das gesamte ZIP in einen leeren Ordner entpacken und andere Modellserver beenden. Im Ordner `Adapter` zuerst `Nano-G89.cmd`, nur nach PASS anschließend `Nano-G89-Lang.cmd` ausführen. Die beiden `Nano-G89-survey-*.json` enthalten jeweils den Kontrolllauf und das Profil. Bei einem Teilprofil oder Fehler zunächst den Bericht auswerten. Ein Wechsel zu mehr Cache ist erst nach der separaten Gegenprobe `Nano-Cache-G89.cmd` und bei ausreichenden Reserven sinnvoll.

[Messplan und Grenzen](G89.md) · [Prüfprotokoll](STATUS.md) · [Nachbau](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631)

## G88 · 31.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G88-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647/artifacts/18358312621) · [Paketcommit 607a54d6](https://github.com/Griggelor/OwnGufo/commit/607a54d62a43579a6aa81b2cfc94e0f3c49e631b) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/53034505504) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/53035264648) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647)

**152.301.117 Byte** mit 530 geprüften Nutzdateien und `manifest.json`. SHA-256 `ebdf9e9f637c7f0bda600f3046b0cd865acd2719440325ca8992a61fdb9bf895`.

Der Standard behebt den Verlust des Nano-Expertenpuffers und räumt auch nach unvollständiger Initialisierung auf. Ein Slot, StrictVRAM, Nano mit MTP und der vollständige Q8-Zielkopf bleiben erhalten. Die neuen Versuche sind ausgeschaltet. G87 bleibt die letzte Messbasis auf der Radeon 8060S. Flash Next bleibt offline.

Alle Modelle entladen, laufende Server beenden und das vollständige ZIP frisch entpacken. Im Ordner `Adapter` nacheinander `Nano-G88.cmd`, `Nano-G88-Lang.cmd` und `Nano-Fortsetzung.cmd` ausführen. Beim ersten Fehler den letzten Bericht sichern und auf weitere Last verzichten. Die drei Sammelberichte für Kurzlauf, Langlauf und Fortsetzung getrennt auswerten.

[Einrichtung und weitere Starter](README.md) · [Paketnachweis und Grenzen](G88.md) · [52 Einzelstände](lab98/README.md)

## G87 · 31.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G87-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310/artifacts/18338369563) · [Paketcommit f17b5a2b](https://github.com/Griggelor/OwnGufo/commit/f17b5a2b36645fdfffdd810c3e04b49aea147e9d) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52986839112) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52988400848) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310)

**SHA-256** `7e4b9d13a5b854a283eb0105800c5d728c603e872903883d11651141435c4eb2`

152222458 Bytes, 510 Nutzdateien und manifest.json. GitHub meldet als Ablaufdatum 2027-01-30. Enthalten sind Engine, beide Starter mit eingebettetem Python, 35 Befehlsdateien, HIP-Laufzeit mit separater Kontrolle und zehn Prüfprogramme in neun Laborordnern. Modellgewichte sind separat erforderlich.

Das ZIP vollständig in einen leeren Ordner entpacken und in Unsloth Studio `Adapter` wählen. `manifest.json`, `Adapter`, `gufo`, Referenz und Laborordner zusammenlassen. Keine alten DLLs oder Starter übernehmen. [Startreihenfolge](README.md) · [G87](G87.md) · [Vergleich mit Lemonade](lab96/references/COMPARE.md).

## G86 · 31.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G86-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250/artifacts/18292061218) · [Paketcommit 88faed85](https://github.com/Griggelor/OwnGufo/commit/88faed85ed95ad1050b46e87cf4f10951a2841dd) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52872025309) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250)

**SHA-256** `deccbdc43dcc507c4b61f3ed139d8df5094a2b6e2908262d8c7f2ffc14b1d011`

152181204 Bytes, 502 Nutzdateien und manifest.json. Das direkte Artefakt ist laut GitHub-Metadaten bis 2027-01-30 verfügbar. Es enthält die native Engine, Studio-Adapter, die HIP-Laufzeit mit separater Referenz und acht Laborordner mit neun Prüfprogrammen. Keine Modellgewichte.

Vollständig in einen leeren Ordner entpacken. In Studio den Unterordner Adapter auswählen. Für Nano zuerst Nano-Studio.cmd, danach Nano-Studio-Lang.cmd, bei Bedarf Nano-Verifikation.cmd. [Messanleitung](G86.md) · [Prüfstatus](STATUS.md)

## G85 · 30.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G85-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031/artifacts/18276278800) · [Paketcommit 8d15ecd0](https://github.com/Griggelor/OwnGufo/commit/8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52835410625) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031)

Das ZIP enthält 152170307 Bytes und 500 Nutzdateien plus manifest.json. Es enthält keine GGUF-Dateien. Das GitHub-Artefakt ist laut Metadaten bis 2027-01-29 verfügbar. Vollständig in einen **neuen Ordner** entpacken. In Studio den Unterordner Adapter auswählen. Das Manifest bleibt im Hauptordner neben Adapter, gufo, reference und den Laborordnern.

| Datei | SHA-256 |
|---|---|
| OwnGufo-G85-StrictVRAM-Windows-x64.zip | 904c950f56940f607dda9911a383d89b41e11f1f684d7f931859c1f6ef151cc3 |
| gufo/gufo.exe | 33b8cd1a2b0b2393ecd555333f3dd168ff1b53182c29a9471d3d9cbbcfe267af |
| gufo/amdhip64_7.dll | 1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16 |
| reference/amdhip64_7.dll | 6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a |

Zuerst Nano-Studio.cmd bei entladenen Modellen. Für Qwen4 den ersten Split im Modellcheck wählen. Die Q8-Hauptgewichte heißen UD-Q8_K_XL. DFlash2 bleibt Q4_K_M. [Testfolge und offene Grenzen](G85.md) · [Profilgrößen](lab94/qwen/README.md)

## G84 · 30.12.2026 · Windows x64, StrictVRAM

[OwnGufo-G84-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016/artifacts/18255084560) · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8d95393c11adcce3bb4160d562c0e4ea872995eb) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486) · [Host](https://github.com/Griggelor/OwnGufo/actions/runs/52787647368) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016)

Das oben verlinkte Paket ist das **direkt entpackbare ZIP** mit 152.160.034 Bytes. Das [ursprüngliche Windows-Artefakt](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486/artifacts/18256357118) enthält dieselben Bytes als inneres `OwnGufo-Windows-x64.zip`. Die GitHub-Aufbewahrung des direkten ZIP endet planmäßig am 29.01.2027. Für spätere Vergleiche lokal aufheben.

| Datei | SHA-256 |
|---|---|
| OwnGufo-G84-StrictVRAM-Windows-x64.zip | `7eec7940febddf20a7e5f49add56043aced5625286a7e8840cc93f5abce38001` |
| gufo/gufo.exe | `c5a1b8e3d3423cf436291e66a946847047f367760ab55d3bbd86d7d80b1afe3b` |
| gufo/amdhip64_7.dll | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| reference/amdhip64_7.dll | `6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a` |

ZIP in einen neuen beschreibbaren Ordner entpacken. Alle elf Unterordner und das Manifest zusammenlassen. Studio auf `Adapter` setzen. Die Modellgewichte bleiben in der vorhandenen Ablage. Beide Starter müssen `Gufo Studio G84` und `OwnGufo-G84-4da5cd87` melden. G83 separat behalten. [Abnahme auf Windows und Vergleichswerte](G84.md). Flash Next bleibt gesperrt.

## G83 · 30.12.2026 · Windows x64, StrictVRAM

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276/artifacts/18242844186)** · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/a0b48b1983a25134f6a4b8839adddf9166abbe40/integrations/stock-studio) · [Technik und Feldtest](G83.md) · [Bau](BUILD.md) · [Prüfstatus](STATUS.md)

Das GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G83-StrictVRAM-Windows-x64.zip` ist dieses innere ZIP mit 152.151.552 Bytes. Es umfasst 497 Nutzdateien und das Manifest. Modellgewichte und Studio bleiben separat. Die zehn gebundenen Eingangsarchive einschließlich Lab 92 stehen im [Paketindex](engine67.json).

| Gegenstand | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `cfe0fa4a00bfb0fe849f693fceab89a97384992db631a2a1da4e29171989df83` |
| GitHub-Artefakt, äußeres ZIP | `494122726cd062c6d1715169f7aa4620580c7c328c399fae06b72a34dce421f0` |
| Windows-Engine, Eingangsarchiv | `f020aac07f3b42df5b4cfde8d71bfe7bb7e9764738b58b1c696b27b950edae15` |
| gufo.exe | `fb9a05d8aae78d972e9112d1e61330f71459e5bd5513f9e750077369b7199aa6` |
| amdhip64_7.dll | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| qwen92.exe | `b8fb358fd13518dcc5e18e9ed99cc2207f418e6cd8e5b1576ab8a001173013e2` |

G82R3 separat aufbewahren. G83 vollständig in einen leeren Ordner entpacken und in Studio den Unterordner `Adapter` wählen. Beide Starter müssen `Gufo Studio G83` und `OwnGufo-G83-4da5cd87` melden. Nano verwendet StrictVRAM automatisch. Das strikte Qwen4-Profil mit `--strict-vram` getrennt vom automatischen Profil testen. `Adapter\Qwen4-Kernel.cmd` ist ein optionaler Vergleich bei entladenen Modellen. Flash Next bleibt gesperrt. [Prüfreihenfolge und Abbruchkriterien](G83.md).

## G82R3 · 30.12.2026 · Windows x64, StrictVRAM

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52701743990/artifacts/18221046259)** · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8b54110b6a8db590b19751c3c6d5960623368d4f/integrations/stock-studio) · [Technik und Feldtest](G82R3.md) · [Bau](BUILD.md) · [Prüfstatus](STATUS.md)

Das äußere GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G82R3-StrictVRAM-Windows-x64.zip` ist dieses innere ZIP mit 152.064.263 Bytes. Es enthält 494 Nutzdateien und das Manifest. Die Modellgewichte bleiben separat.

| Gegenstand | SHA-256 |
|---|---|
| Vollpaket für Windows x64 | `8973f87146649b74793b3d83109de97949cd09672ed10492cb1ef0d154ec69d4` |
| Äußeres GitHub-Artefakt 18221046259 | `4532a136a41d022ea81a638348372bd8404900c868af4805aa5d86985373916f` |
| [Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/52701743990/artifacts/18219534179), inneres `OwnGufo-Adapter-G82R3.zip` | `c65fe3ad91e5f89237350770681208fefd395aa8541ff5626b4e20a925e757c3` |
| [Natives Eingangsarchiv](https://github.com/Griggelor/OwnGufo/actions/runs/52630087840/artifacts/18194888309) | `50008c9326e8cffb95c1bff94792039fa35a471bdbdd6e8a8b128c4787610682` |
| `gufo/gufo.exe` | `08cd512090cfd205e0d6b30d611afa5040d26fac3e2dfa2008e28d2cafde9a42` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| [Lab 90, äußeres Archiv](https://github.com/Griggelor/OwnGufo/actions/runs/52632137079/artifacts/18191244932) | `8ca80b38de393d6f3d9d5f370a286777d8c0f167659cf3ab59a4330a8c545f57` |
| `lab90/paths90.exe` | `f82750b93353e02d6207492fd20ca169f976a1e729227aab85ca97ac0c8ba93c` |

In ein neues Verzeichnis entpacken und in Studio `Adapter` wählen. G82R2 unverändert als Rückweg behalten. Beide Starter sollen `Gufo Studio G82R3` mit dem EXE-Präfix `08cd512090cfd205` anzeigen. Die [optionale HIP-Probe](G82R3.md) über `Adapter\Pfade-Test.cmd` nur separat bei entladenen Modellen und beendeten Servern ausführen. Flash Next bleibt gesperrt. Die NPU-Studie aus Lab 91 ist nicht Teil dieses Pakets.

## G82R2 · 29.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket bei GitHub Actions](https://github.com/Griggelor/OwnGufo/actions/runs/52624376914/artifacts/18187454262)** · [Paketquellen](https://github.com/Griggelor/OwnGufo/tree/43ac5a5f741bc1b706c01f8bbe3167d02489b8ce/integrations/stock-studio) · [Bau](BUILD.md) · [Prüfstatus](STATUS.md) · [Technik und Feldtest](G82R2.md)

Das äußere GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G82R2-StrictVRAM-Windows-x64.zip` ist dasselbe innere ZIP. 152.031.542 Bytes, 492 Einträge einschließlich Manifest. Die Modellgewichte bleiben separat.

| Gegenstand | SHA-256 |
|---|---|
| Vollpaket für Windows x64 | `e1442ea5cb414396b60a776e3270f90c092364efcec6c543dadd4446088b9b44` |
| Äußeres GitHub-Artefakt 18187454262 | `d565b52fb2c0a31b5767f329ab664540086fb01a085fad417f023f903c753c8c` |
| Innere Adapterdatei `OwnGufo-Adapter-G82R2.zip` | `008ca362a58cc3b57506097b17ffd56a51325ffff8d07b09cb0a0bd329d3f019` |
| [Native G82R2-Artefaktdatei](https://github.com/Griggelor/OwnGufo/actions/runs/52603584926/artifacts/18188390210) | `ee8d3dfcbd6df0374f7dbf50ca075003ef35e305f661fd64aba6d4b1aa2bd770` |
| `gufo/gufo.exe` | `37d22e485f388852c9b2fc10590d6539de376c0898897897d7927ba935cf02f6` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| [Separates HIP-Testprogramm im äußeren Laborarchiv](https://github.com/Griggelor/OwnGufo/actions/runs/52607763526/artifacts/18181386983), Hash des Laborarchivs | `eaeb1beb12cf5c2783d0a39c435f400a6a5929c446bec7edef2a2739c3061a39` |

**Installation.** Das innere ZIP vollständig in einen neuen, beschreibbaren Ordner entpacken. G82R1 getrennt aufheben. In Studio den neuen Ordner `Adapter` auswählen. `gufo`, `reference` und die Laborordner daneben lassen. Beide Starter melden `Gufo Studio G82R2` und `OwnGufo-G82-4da5cd87`. Der Anfang des neuen EXE-Hashs lautet `37d22e485f388852`.

**Erste Prüfung.** Qwen4 Q4, DFlash2 und BF16-Bildprojektor. Zuerst eine kurze Anfrage, dann denselben langen Chat mit sechs Bildern. Bei `checkpoint_bytes=off` und `ram_cache=off` und unauffälligem Verlauf eine Folgefrage und das Neuladen prüfen. Bei einem Schutzstopp abbrechen und die Diagnose sichern. 262.112 konfigurierte Positionen nutzen die bisherige automatische Platzierung. Strikte Qwen4-Q4-Prüfung mit höchstens 131.072 Kontextplätzen gesondert beurteilen. Die separate N-Gramm-Tabelle kann dateibasiert bleiben. Nano bleibt standardmäßig strikt.

**Getrennte Diagnosen.** `Adapter\VRAM-Test.cmd` nur bei entladenen Modellen und beendeten Servern. Es ist ein isolierter Versuch mit synthetischen Daten. `Adapter\Flash-Ereignisse.cmd` liest nach Bestätigung nur das Zeitfenster des früheren Vorfalls auf dem betroffenen Rechner. Beide Programme legen ihre Berichte lokal ab. Flash Next bleibt blockiert.

## G82R1 · 29.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket bei GitHub Actions](https://github.com/Griggelor/OwnGufo/actions/runs/52600184420/artifacts/18179176985)** · [Paketquellen](https://github.com/Griggelor/OwnGufo/tree/eb91a3c223c985bf787fd6b4a648eab193d9e823/integrations/stock-studio) · [Feldbefund und Nachtest](G82R1.md) · [Prüfstatus](STATUS.md) · [Bau](BUILD.md)

Das äußere GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G82R1-StrictVRAM-Windows-x64.zip` entspricht diesem inneren ZIP. 152.009.215 Bytes, 487 Einträge einschließlich Manifest. Modellgewichte werden nicht mitgeliefert.

| Gegenstand | SHA-256 |
|---|---|
| Vollpaket für Windows x64 | `3d75306e12e14fdb020aeabb0b052033fd3da4255ae61cb4a96ae55d293a5f3e` |
| Äußeres GitHub-Artefakt 18179176985 | `4409fe2ed31e1f3af12dae99872fbe0b02f6cf298240cebb129520e8a9cc771c` |
| Innere Adapterdatei `OwnGufo-Adapter-G82R1.zip` | `0028496fc19fe7ecc03ec68a89833f79a23495519db1db0b3f45b17742554a59` |
| [Native G82-Artefaktdatei](https://github.com/Griggelor/OwnGufo/actions/runs/52568490137/artifacts/18168793039) | `fb7983dca78a76dbe5ea95de3b62c3951b1caebc29cf48dbca624c6ee8564c49` |
| `gufo/gufo.exe` | `2071dbf0253dcf6fcf12f687ff0d9b853750a69371decc6f9d2c95cf28fc7597` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

**Installation.** Das innere ZIP vollständig in einen neuen, beschreibbaren Ordner entpacken. G82 getrennt behalten. In Studio den neuen Ordner `Adapter` auswählen. `gufo`, `reference` und die Laborordner daneben lassen. Die Versionsabfrage beider Starter muss `Gufo Studio G82R1` und `OwnGufo-G82-4da5cd87` enthalten.

**Erster Test.** Qwen4 Q4 mit DFlash2, BF16 und unveränderter Kontextwahl starten. `event=qwen_budget82` und die native Bestätigung `ram_cache=off` prüfen. Nach einem kurzen Vorlauf den langen Bildverlauf, eine Folgefrage und das erneute Laden testen. Bei Schutzstopp abbrechen. Die N-Gramm-Tabelle kann weiterhin aus der Datei gelesen werden. Nano bleibt standardmäßig strikt. Die zusätzliche StrictVRAM-Prüfung für Qwen4 Q4 ist für 8.192 bis 131.072 Kontextpositionen vorgesehen. Flash Next bleibt gesperrt.

## G82 · 29.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Vollpaket bei GitHub Actions](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353/artifacts/18171075272)** · [Paketquellen](https://github.com/Griggelor/OwnGufo/commit/41587873003a7d030a7d9b4801c94ed83d7364da) · [Prüfstatus](STATUS.md) · [G82](G82.md)

Das äußere GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Das innere ZIP entspricht der separat gelieferten Datei `OwnGufo-G82-StrictVRAM-Windows-x64.zip` mit 152.007.833 Bytes. Alle 487 Einträge wurden geprüft. Modellgewichte gehören nicht zum Programmarchiv. GitHub-Artefakte können nach ihrer Aufbewahrungsfrist entfallen.

| Gegenstand | SHA-256 |
|---|---|
| Vollpaket für Windows x64 | `a31bb9a320b2c445bfeea02d0e6c20fafb1132b6c88ddbd68f919a6d2b209a34` |
| Äußeres GitHub-Artefakt 18171075272 | `ce41db9d8bbd1c3b9a3aec2df46699f2a8edf4bcea2d6f6e90d3bcb9e11698b8` |
| Innere Adapterdatei `OwnGufo-Adapter-G82.zip` | `348484fe061963b382c31f0a20f4f702208d3dd6a2e3f51638800b3458762f98` |
| [Engine-Artefakt 18168793039](https://github.com/Griggelor/OwnGufo/actions/runs/52568490137/artifacts/18168793039) | `fb7983dca78a76dbe5ea95de3b62c3951b1caebc29cf48dbca624c6ee8564c49` |
| `gufo/gufo.exe` | `2071dbf0253dcf6fcf12f687ff0d9b853750a69371decc6f9d2c95cf28fc7597` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

**Benutzung.** Komplett in einen neuen, beschreibbaren Ordner entpacken. G81R5 getrennt behalten. Den neuen Ordner `Adapter` in Studio auswählen, die übrigen Ordner daneben lassen. Erwartet werden `Gufo Studio G82` und `OwnGufo-G82-4da5cd87`. BF16-Projektor, MTP und beide Nano-Teile aus dem vorhandenen Modellordner verwenden. Für den Bildchat die Vision-Funktion eingeschaltet lassen. `--no-mmproj-auto` ohne explizites `--mmproj` wählt Textbetrieb. `--cache-ram` auf Auto belassen. Keine alte EXE, DLL oder Indexdatei kopieren.

Zunächst den langen Bildchat, eine Folgefrage und den Neustart prüfen. Bei einem Speicherstopp keine weiteren Lasttests starten. Der Bericht aus `Adapter/diagnose.py` zeigt unter `host82` den gewählten Cache und gegebenenfalls den Stoppgrund. Bei stabilem Betrieb Studio entladen und `Adapter/Nano-Serie.cmd` starten. Mit `ja` bestätigen und den ersten Nano-Split wählen. Für die Auswertung den Sammelbericht `Adapter/Nano-G82-Serie-*.json` aufheben, bei Abbruch zusätzlich den jüngsten Einzelbericht. Flash Next bleibt gesperrt.

## G81R5 · 29.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816/artifacts/18129831282)** · [Build und Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816) · [Paketquellen](https://github.com/Griggelor/OwnGufo/commit/27b956d1a042d91e177641ff0a519cff49c493a1) · [Änderungen](G81R5.md)

Das GitHub-Artefakt enthält genau `OwnGufo-Windows-x64.zip`. Das innere ZIP entspricht der separat gelieferten Datei `OwnGufo-G81R5-StrictVRAM-Windows-x64.zip` mit 152.000.863 Byte. Die [Adapterdatei](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816/artifacts/18129491580) allein reicht nicht aus. Actions-Artefakte laufen ab. Das separat archivierte Vollpaket aufbewahren.

| Datei oder Archiv | SHA-256 |
|---|---|
| Inneres Vollpaket | `dcb65926c942006d6734a95cc6e8843d0fd67b2951b4fea1b5a612dd85f91e0f` |
| GitHub-Hülle 18129831282 | `1891572adacfafac17a858c8008870888f0a00183d1ac2feec59096b4cec288f` |
| Adapter-ZIP | `265286968f0f6e5d42950c770303cc4d43fb497289ccab7bc7f3f9f3755caa43` |
| GitHub-Hülle 18129491580 | `8a8eeadb3caf518c15b2a7aea7b1c5b9423d8a71c2e57e07b744b7991f30809d` |
| [HIP-Hülle 18127334128](https://github.com/Griggelor/OwnGufo/actions/runs/52482967780/artifacts/18127334128) | `e2afd13b9213a8bed22b70fca45be0b55aaec872265f67849d833312d1cf4b18` |
| `lab86/short86.exe` | `e9623ef810c4a61b5da6cf3b5b84099ea75cd66b34e17b0b036c6a5e9ffd9df3` |

In ein neues beschreibbares Verzeichnis entpacken. `Adapter`, `gufo`, `reference`, `lab82` bis `lab86` sowie `manifest.json` und `upstream-input-manifest.txt` zusammen lassen. Keine Dateien aus älteren Paketen beimischen. Bestehende Modelle und Projektor lokal verwenden. Ohne parallelen Server zuerst `Adapter/Nano-Serie.cmd`. Flash Next bleibt gesperrt. Siehe [Bedienung](README.md) und [gebundene Eingaben](engine67.json).

## G81R4 · 27.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/artifacts/18004240098)** · [Build und Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578) · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/806761f1cf87722996cb0c143ba984ad83650097) · [Ergebnisse](G81R4.md) · [Anleitung](README.md)

Die endgültige GitHub-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das innere Windows-ZIP entspricht der separat bereitgestellten Datei `OwnGufo-G81R4-StrictVRAM-Windows-x64.zip`, 151.958.095 Byte. Das [Adapter-Artefakt](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/artifacts/18004085873) allein reicht für den Modelltest nicht aus. Den früheren Integrationslauf 52177394610 mit demselben Revisionsnamen wegen der überholten Labor-Eingaben nicht zur Abnahme verwenden.

| Datei oder Archiv | SHA-256 |
|---|---|
| Inneres Vollpaket | `e29a8b6037769d576b7731480579e1d556193a1b02a69bc990daf0505b4e690c` |
| GitHub-Hülle 18004240098 | `7833243510cf23235216cb1fa072b289064c9f770d8324d1317bb9b071aaf799` |
| Adapter-ZIP im Artefakt 18004085873 | `a7716157978637df56811f4431836980ca870936090babd878fe82315ebb8103` |
| GitHub-Hülle 18004085873 | `bede0fbd8fd6202fa4bf82cc318dce3f92363c83d70164c03782259277c620c4` |
| [HIP-Hülle für Labor 85](https://github.com/Griggelor/OwnGufo/actions/runs/52177522689/artifacts/18001759345) | `635f5a17f36d7aabf6d5cc3c750961d9b05f4d4a1af4bfe44ec4dd4abac346e6` |
| `lab85/held85.exe` | `4bb20d03ff2ce763b40cf2f8b79cbe0bae028b9c0582dc0d5f8b80a05123bbe1` |

[Alle gebundenen Eingaben](engine67.json) · [Wiederaufbau](BUILD.md). Die Aufbewahrungsfrist von GitHub Actions ist begrenzt. G81R3 getrennt erhalten. Frisch entpacken und alle sieben Ordner mit `manifest.json` und `upstream-input-manifest.txt` zusammen lassen. Keine Modellgewichte enthalten. Zuerst `Adapter/Nano-Serie.cmd`. Flash Next bleibt gesperrt.

## G81R3 · 27.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/artifacts/18000670976)** · [Build und Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295) · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/dfd62c6e1b2a3f7f9fa60aa3e04aee0c53aab328) · [Ergebnisse](G81R3.md) · [Anleitung](README.md)

Die Actions-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das innere Windows-ZIP entspricht der separat bereitgestellten Datei `OwnGufo-G81R3-StrictVRAM-Windows-x64.zip`, 151.874.050 Byte. Das [Adapter-Artefakt](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/artifacts/17999912660) allein reicht für den Modelltest nicht aus.

| Datei oder Archiv | SHA-256 |
|---|---|
| Inneres Vollpaket | `f24cb03d2768c79c3b5a4a7ec65cae1e8bac152086aa631fa2da667ed2cb021d` |
| GitHub-Hülle 18000670976 | `85699eb1995e3c0f9765a7b64d23601adcd67d0b2b70e62a8844712e5c8d0b37` |
| Adapter-ZIP im Artefakt 17999912660 | `c37d25c08f6c8f00cc7a0755ad3e4807ed51425ad9df7894f665e098b6e38bfb` |
| GitHub-Hülle 17999912660 | `2635739cdbe17f6e81fcc7237311171b3604f5a46a66631b20e5085d6ca2b779` |
| [Labor 84, Archiv 18000066390](https://github.com/Griggelor/OwnGufo/actions/runs/52169856967/artifacts/18000066390) | `e7ba52aa85ba06e79d63611c79509cabcac24ade332411b3df424641f275bee2` |
| `lab84/reuse84.exe` | `d3978e7e7d1889fc6a646b311a76c4740d4558d54a962aff631c8aa3d24c17fa` |
| `gufo/gufo.exe` | `d8d839faeed94ad3557363323d74e6a8a4c79a67c46aebf7b1563ff31da80c29` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

[Alle gebundenen Eingaben](engine67.json) · [Wiederaufbau](BUILD.md). Die Aufbewahrungsfrist der Actions-Artefakte ist begrenzt. G81R2 und G81R3 getrennt sichern. In ein neues beschreibbares Verzeichnis entpacken. `Adapter`, `gufo`, `reference`, `lab82`, `lab83`, `lab84` und beide Manifestdateien beisammen lassen. 481 Dateien. Die Gewichte bleiben separat. Die bestehende Studio-Installation bleibt unverändert.

Zuerst nur `Adapter/Nano-Serie.cmd` verwenden. Bei Fehlern oder auffälligem System abbrechen. Die zusätzlichen GPU-Versuche erfordern eine gesonderte Bestätigung und entladene Modelle. `Nano-Reuse.cmd` ist nur ein Vergleich ohne Gewichte. **Flash Next bleibt gesperrt.**

## G81R2 · 27.12.2026 · Windows x64, StrictVRAM

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/artifacts/17998819151)** · [Build und Installation](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271) · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/1de482aad87feeff56039cfac241ea41778b9bfd) · [Ergebnisse](G81R2.md) · [Anleitung](README.md)

Die Actions-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Dieses innere ZIP entspricht bytegenau der separat bereitgestellten Datei `OwnGufo-G81R2-StrictVRAM-Windows-x64.zip`. Größe 151.790.644 Byte. Das [Adapter-Artefakt](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/artifacts/17999180901) allein ist kein vollständiges Testpaket.

| Datei oder Archiv | SHA-256 |
|---|---|
| Inneres Vollpaket | `0f2d1e7bf8434e20e2d65e3f201d66cea83c4f2ccdf783a7c40e305ba1b7c043` |
| GitHub-Hülle 17998819151 | `11f7eb5760cb09f76acddbe3e541d3112ca6cc1c93bb9a7d485c9b3f5eab28bf` |
| Adapter-ZIP im Artefakt 17999180901 | `72ab61bbe306881625305146fe763e439440343651f2189dc72e230f89a29412` |
| GitHub-Hülle 17999180901 | `a7fdc9064dfe97a90e4928d43b33bbd6df14642031e7baec09464fc0df41689f` |
| [Labor 83, Archiv 17999295499](https://github.com/Griggelor/OwnGufo/actions/runs/52166633190/artifacts/17999295499) | `1bc69baa975bc12affb76a8a0a903ea49e528254288b42586294559ac61dfd47` |
| `lab83/mtp83.exe` | `6080ee1bb95328fba891c4fdfaa095eeec770a83880462ce88a867770a3c3f47` |
| `lab83/compact83.exe` | `e2fbf25d5826d25ce55f05bc657982e17b906d920b3a539a1b2000bee4a3e32a` |
| `gufo/gufo.exe` | `d8d839faeed94ad3557363323d74e6a8a4c79a67c46aebf7b1563ff31da80c29` |
| `gufo/amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

[Alle gebundenen Eingaben](engine67.json) · [Wiederaufbau](BUILD.md). Die Actions-Artefakte haben eine begrenzte Aufbewahrungsdauer. Für Vergleiche das geprüfte ZIP aufbewahren. G81R1 getrennt erhalten.

Das gesamte ZIP in ein neues beschreibbares Verzeichnis entpacken. `Adapter`, `gufo`, `reference`, `lab82` und `lab83` sowie beide Manifestdateien zusammen lassen. Modellgewichte sind nicht enthalten. Die Studio-Installation bleibt unangetastet. Zuerst `Adapter/Nano-Serie.cmd` verwenden. Bei Fehler keine Folgeversuche starten. Die Zusatzprogramme laufen nur mit ausdrücklicher Bestätigung und ausschließlich ohne geladenes Modell. **Flash Next bleibt gesperrt.**

## G81R1 · 27.12.2026 · Vorheriges Windows-Vollpaket

**[Geprüftes Windows-Archiv](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/artifacts/17994362121)** · [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288) · [Bericht](G81R1.md) · [Testanleitung](README.md)

Bei GitHub die Hülle einmal öffnen. Das enthaltene `OwnGufo-Windows-x64.zip` ist bytegleich mit der unter `OwnGufo-G81R1-StrictVRAM-Windows-x64.zip` übergebenen Datei. Das innere ZIP hat 151.677.005 Bytes und 472 Dateien. In einen neuen beschreibbaren Ordner entpacken. `Adapter`, `gufo`, `reference`, `lab82` und die zwei Dateien im Stamm zusammenlassen. Modelle und GPU-Treiber separat bereitstellen. Die vorhandenen Nano-Gewichte, der BF16-Projektor und MTP bleiben erforderlich.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `7ebe55714d407df9441f0d8a20b351ab4a8dc1455bdef36feae78f6f93225b3f` |
| [GitHub-Hülle 17994362121](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/artifacts/17994362121) | `88a347d46bbdbe95367e00568a94d960b609b40083f87670bdd694978f25ec43` |
| Adapter, inneres ZIP | `6c0ce7b25a8121817a79914bbc4b60db1609f070c7588921263443d2d220bf3e` |
| [Adapter-Hülle 17994637032](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/artifacts/17994637032) | `323539754a1496f51f6486d49b691ba46ee7096e819dc8663b44d16be4dbe701` |
| [G81-Engine 17989657573](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919/artifacts/17989657573) | `63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4` |
| gufo.exe | `d8d839faeed94ad3557363323d74e6a8a4c79a67c46aebf7b1563ff31da80c29` |
| HIP 10.2 Standard | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| HIP 10.1 Referenz | `6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a` |
| [Operator-Archiv 17993848216](https://github.com/Griggelor/OwnGufo/actions/runs/52154231515/artifacts/17993848216) | `7cbf1ee8ecf3dfd765d632b427173287c22c86c4d3252928650de2766dff7a17` |
| lab82/prefill82.exe | `e272c367ad53ab46d12d1027a858d47e76b12b370a9a1bab6114826a02cf3cb7` |

Der erste Lauf erfolgt über `Adapter/Nano-Serie.cmd`. Die optionale GPU-Probe `Adapter/Nano-Prefill.cmd` bleibt ein separater Versuch ohne Modell. Kein automatischer Wechsel auf eine andere HIP-Laufzeit. **Flash Next bleibt gesperrt.** Das vorangegangene G81-Paket getrennt aufbewahren.

## G81 · 27.12.2026 · Vorheriges Windows-Vollpaket

**[Geprüftes Archiv bei GitHub](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/artifacts/17989408493)** · [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261) · [Adapter](https://github.com/Griggelor/OwnGufo/commit/1a47ad40389be0f6fa74128a3d915e2dbd33e436) · [Nativer Quellstand](https://github.com/Griggelor/OwnGufo/commit/07a7c55c5005ae3f83aae07803eeb4d0fea5c423) · [Änderungen](G81.md) · [Bedienung](README.md)

Die äußere Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das innere ZIP entspricht bytegenau `OwnGufo-G81-StrictVRAM-Windows-x64.zip` mit 151.596.674 Byte und 469 Dateien. Modellgewichte bleiben lokal. Das Manifest sowie `Adapter`, `gufo` und `reference` zusammen entpacken. G80R2 separat lassen. Andere Server schließen und Modelle entladen. Zuerst `Adapter/Nano-Serie.cmd` starten. Flash Next bleibt nach G64 gesperrt. Dafür nur `Adapter/Flash-Plan.cmd` ohne Modellstart verwenden.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `d339c8392fd561b5b1351f2f8daec75c9db50ce189741c4a4f83df761e3e8734` |
| [GitHub-Hülle 17989408493](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/artifacts/17989408493) | `8df9342c23061a5f4d395701e5313de868f7d3aeaa666ef74bff3c0c5afb23bc` |
| Adapter, inneres ZIP | `6e22c6e19a0ec7a4acf5548c781c03134ee201917242d8050838bc618e9b3897` |
| [Adapter-Hülle 17989987973](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/artifacts/17989987973) | `73045538930f2a826d0d9c0f3d06cf2d15422ce63dbc197d6743077064ddf898` |
| [Native Eingabe 17989657573](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919/artifacts/17989657573) | `63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4` |
| gufo.exe | `d8d839faeed94ad3557363323d74e6a8a4c79a67c46aebf7b1563ff31da80c29` |
| Standard-HIP 10.2 | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| [Referenzarchiv 17987260427](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919/artifacts/17987260427) | `7c34bcb3d6dab7f5b88c78c86840dbf2f4fb3ad4f2eea0a7426cf37982d2d4cb` |
| Referenz-HIP 10.1 | `6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a` |

Der Compiler ist TheRock 10.1. Die Referenz-DLL liegt außerhalb des normalen Suchpfads. Keine Dateien aus Vorgängern einmischen. [Wiederaufbau](BUILD.md) nach Ablauf der GitHub-Artefakte. Die Geräteabnahme bleibt offen.

## G80R2 · 27.12.2026 · Vergleichsstand

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/artifacts/17984425673)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326) · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/de52b36b9b7d17c53b56ae1cd6b088600d4cbf37) · [Bedienung](README.md) · [Änderungen](G80R2.md)

Die GitHub-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das innere Windows-ZIP wird bytegleich als `OwnGufo-G80R2-StrictVRAM-Windows-x64.zip` weitergegeben. 151.584.605 Byte und 468 Dateien einschließlich beider Manifeste. Die Modellgewichte bleiben lokal. Alle drei Verzeichnisse zusammen in einen frischen beschreibbaren Ordner entpacken. Mit `Adapter/Nano-Serie.cmd` beginnen. `Adapter/Flash-Plan.cmd` ist optional und arbeitet nur offline.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `238e6c3acea41b691fd1a65e51ea771a645bdd059ed06cc1f443b5d35014e2d9` |
| GitHub-Hülle 17984425673 | `0fb105a3264bfbea719b6e2d8b4fdbef3366dece8ceaffeda36c8b32e7ef66d8` |
| Adapter vor Bindung, inneres ZIP | `96f67e86d5a8ac500d17117c78099e3fbebbad2bf199c8907b753c2527a0dd73` |
| [Adapterhülle 17983863971](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/artifacts/17983863971) | `6a2fe9b2b1041bb16c1fa2a209d7e63cf5b6bce582b4a721411c6fbc4cb11427` |

`manifest.json` enthält unter `source` den Adapter-Commit `de52b36b9b7d17c53b56ae1cd6b088600d4cbf37`. Die Generation bleibt G80, beide Starter nennen G80R2. [Native Engine, HIP und Referenz](engine67.json) wie bei G80. Die GitHub-Artefaktnamen bleiben über Adaptergenerationen gleich. Quelle und Hash sind maßgeblich.

## G80R1 · 27.12.2026 · Vorheriger Adapter

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52123863662/artifacts/17981513576)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52123863662) · [Quellstand](https://github.com/Griggelor/OwnGufo/commit/3d53f93ed2b95ec82598bca1d88b0d60c6ed1b50) · [Bedienung](README.md) · [Änderungen](G80R1.md)

Die GitHub-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das innere Windows-ZIP wird bytegleich als `OwnGufo-G80R1-StrictVRAM-Windows-x64.zip` weitergegeben. 151.580.736 Byte, 468 Dateien, alle drei Ordner und beide Manifeste. Die Modellgewichte liegen separat. Das komplette Archiv in ein neues beschreibbares Verzeichnis entpacken und `Adapter/Nano-Serie.cmd` starten. Bisherige Ordner getrennt lassen.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `c7ff998ee7c007d8348b0d870be2e90cff17b0e48c778939d23aa99913399e51` |
| GitHub-Hülle 17981513576 | `7b14340d2519804c7cbc907745cc825768917e58ea81d8da064b5ac8d510e055` |
| Adapter vor Bindung, inneres ZIP | `e01810aa3a756bd1ec666afebb6d2064194e7a36a5b9fbafceffa7f50dccaa2d` |
| Adapterhülle 17982530373 | `a63b2bc0774e821e361d071e7b7e73ac73104dd99eeaf9e756d9d38af9108e45` |

[Native Eingaben und beide HIP-Dateien](engine67.json) wie bei G80 unten. Kein nativer Neubau. `manifest.json` führt weiterhin die Generation G80 und unter `source` den Adapter-Commit `3d53f93ed2b95ec82598bca1d88b0d60c6ed1b50`. Beide Starter zeigen mit `--version` die Adapterrevision G80R1. Der GitHub-Artefaktname allein trennt die beiden Stände nicht. Für die spätere Zuordnung Lauf und Hash mitführen.

## G80 · 27.12.2026 · Nano für Strix Halo

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52116511470/artifacts/17979261441)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52116511470) · [Nativer Build](https://github.com/Griggelor/OwnGufo/actions/runs/52109027057) · [Bedienung](README.md) · [Technik](G80.md)

GitHub liefert eine Hülle mit genau einem inneren Archiv `OwnGufo-Windows-x64.zip`. Das unveränderte innere ZIP heißt bei der Übergabe `OwnGufo-G80-StrictVRAM-Windows-x64.zip` und umfasst 151.578.285 Bytes in 468 Dateien. Es enthält `Adapter`, `gufo`, die getrennte HIP-Referenz unter `reference` und beide Manifeste. Alle Bestandteile in einen frischen beschreibbaren Ordner entpacken. Keine Modellgewichte enthalten. G79 separat halten. Den ersten Test mit `Adapter/Nano-Serie.cmd` starten. Ein Adapter-ZIP allein genügt nicht.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `dbc4d60e828e797b72f1a808524c80aff4925a5ed30d894f7ff1fe254d18ec57` |
| GitHub-Hülle 17979261441 | `7ee1892252a82aad56c7893d57a740bdb0c09b23e7923966418e9014440845ee` |
| Native Eingabe 17978668924 | `b7dc4cf94e9b48441c0f787065bb6eaf9fad1c27a8fa1e7cba4bec9c3fbd6eb4` |
| HIP-Kontrollarchiv 17975858604 | `7c34bcb3d6dab7f5b88c78c86840dbf2f4fb3ad4f2eea0a7426cf37982d2d4cb` |
| Adapter vor Bindung, inneres ZIP | `2dcbb8002b6ad21c0cd5de5f17a1da074a06ab581f40d0877c7869692c6de644` |
| gufo.exe | `ee612231d5820c9e642ae509024ee3f42cf4af42e4426b93e633680cab0ec2e7` |
| amdhip64_7.dll im normalen Gufo-Ordner | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| amdhip64_7.dll im Referenzordner | `6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a` |

[Integration und Bindung](https://github.com/Griggelor/OwnGufo/commit/0775dab8c1024c75327bcdd439ada0ea462c7a23) · [Native Anpassungen](https://github.com/Griggelor/OwnGufo/commit/53120555c728575bec91f545abe9564c0b7e6347) · [Kontrollarme und Adapter](https://github.com/Griggelor/OwnGufo/commit/85bf837eb4f5a90a251ee1ff87470b5636131054). Die GitHub-Artefakte haben eine begrenzte Lebensdauer. Die [Buildanleitung](BUILD.md) beschreibt die erneute Bindung nach einem Neubau.

## G79 · 27.12.2026 · Nano für Strix Halo

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52098354360/artifacts/17971967327)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52098354360) · [Nativer Build](https://github.com/Griggelor/OwnGufo/actions/runs/52091369502) · [Bedienung](README.md) · [Technik](G79.md)

GitHub liefert eine Hülle mit `OwnGufo-Windows-x64.zip`. Die Datei `OwnGufo-G79-StrictVRAM-Windows-x64.zip` ist das unverändert umbenannte innere Archiv mit 151.541.443 Bytes und 459 Dateien. Das vollständige Archiv in einen frischen Ordner entpacken. `Adapter`, `gufo`, `reference` und beide Manifeste zusammen lassen. Die Referenz-DLL wird ausschließlich für die getrennten Testkopien verwendet. G73 separat behalten. Modellgewichte sind nicht enthalten.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `f4b36e1ab3a470ce7f134ca3554163688a9dde84c828b946ef02252027fa1f85` |
| GitHub-Hülle 17971967327 | `a411046a882e8ab56e4def543f8bad634dbcb3ff69cfb4f9da941e8342fd20f2` |
| Native Eingabe 17970964309 | `c643c88829dcf0c8ee9f5c31d919617a096974d2786c41bd4bad3c69cf87d6ef` |
| HIP-Kontrollarchiv 17968663706 | `7c34bcb3d6dab7f5b88c78c86840dbf2f4fb3ad4f2eea0a7426cf37982d2d4cb` |
| Adapter vor Bindung, inneres ZIP | `708d2d1e71727658ed94c2b49b3632d0065fb5b1f044bceee46edc7ef382ad5c` |
| gufo.exe | `8c313c9a4581f790378ade3f8c29f42955dead9058fa9a615456ca1ff86de7dd` |
| amdhip64_7.dll im normalen Gufo-Ordner | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |
| amdhip64_7.dll im Referenzordner | `6fba9cc7a96d778037b4e43215ee18500eef82fa78eac48ba86c097ac631358a` |

[Integration und Bindung](https://github.com/Griggelor/OwnGufo/commit/0b51ab44cba40d13c11902e9714f3247517279ab) · [Native Anpassungen](https://github.com/Griggelor/OwnGufo/commit/b0f0ab22c6ede4a3f599aabee1094e919a230915) · [Verträge und Vergleich](https://github.com/Griggelor/OwnGufo/commit/fff8e099b67b7f27b2eced571c69069782a9886f). Der ältere vorläufige Adapter allein ist kein vollständiges Testpaket. Nach Ablauf der Actions-Artefakte bleiben die Quellen und [Buildanleitung](BUILD.md) erhalten.

## G73 · 26./27.12.2026 · Nano für Strix Halo

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52023191706/artifacts/17941527464)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52023191706) · [Nativer Build](https://github.com/Griggelor/OwnGufo/actions/runs/52015982327) · [Engine-Commit](https://github.com/Griggelor/OwnGufo/commit/f0f7dda3de377dc5ddc80e4ca53f3ccf650d4035) · [Adapter-Commit](https://github.com/Griggelor/OwnGufo/commit/3e399f72a2292ccfa7e81d2c52973501ab49aa23)

GitHub liefert eine Hülle mit `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G73-StrictVRAM-Windows-x64.zip` ist das unveränderte innere Archiv mit 146.540.585 Bytes. Es enthält `Adapter`, `gufo`, das Paketmanifest und das Manifest des ursprünglichen Engine-Builds. Die beiden Ordner bleiben nebeneinander. Studio über den benutzerdefinierten llama.cpp-Ordner auf `Adapter` verweisen. Den isolierten Test zuerst ohne Studio durchführen.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `a6346828f414becba69ecce28be00c9edc6b1be79c68da0e925e729b1acac1d7` |
| GitHub-Hülle 17941527464 | `c05addd2807cf518cdc499184a19d7c2a52d75b0b52e8bf970c67c1fe061e8fa` |
| Native Eingabe 17941411286 | `04907d28feae26d9a92b3127a192f6efb404d1eb28356a28382dddd6df3bae2e` |
| Adapter vor Bindung, inneres ZIP | `738a8ffdf5722ed0efc3e2d5bb7b587b90d3fc873e342a57024890b27c4a7c9d` |
| `gufo.exe` | `ce99bd7f5198539806bffa74384e5ea0ee65e69d63eef2ba05f1e2601abae3bb` |
| `amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

**Test und Rückweg.** Andere Modelle entladen, frisches beschreibbares Verzeichnis verwenden. `Adapter/Nano-Serie.cmd` mit `ja` bestätigen und den ersten Teil des Nano-GGUF wählen. Der [Ablauf](G73.md) prüft in fünf Stufen nacheinander. Nur der optionale Dialogwechsel hat einen eigenen nachgelagerten Starter. Kein Flash-Start. Bei Problemen die Server schließen, den unveränderten G72-Ordner auswählen und den G73-Sammelbericht samt letztem Einzelbericht sichern. Keine einzelnen DLLs oder Ordner aus verschiedenen Versionen kombinieren. Die Archive enthalten keine Gewichte.

## G72 · 26.12.2026 · Nano und Studio

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437/artifacts/17936190825)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437) · [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52000564868) · [Anleitung](README.md) · [Technik](G72.md)

GitHub liefert eine Hülle mit `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G72-StrictVRAM-Windows-x64.zip` ist das unveränderte innere Archiv mit 146.489.545 Bytes. Nach dem Entpacken liegen **Adapter** und **gufo** nebeneinander. Studio auf den Ordner **Adapter** verweisen. Die Version des gebundenen Paares ist `OwnGufo-G72-9f626137`. G71 separat aufheben. Das frühere Kompatibilitätspaket mit G71-Engine ist für die G72-Feldtests ungeeignet.

| Bestandteil | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `318fc06ba9d4830a7331c22483ae1ad464c50c7554da17e82bfec5d6b4b6965c` |
| GitHub-Hülle 17936190825 | `58973b593a6d6d6df2cbec24ac916d21eeb5193d567102872f790044962d5ab8` |
| Native Eingabe 17935069283 | `e3a412af583ebeee6b834d3b0f48e87cba9448583ab6469f86d36fca21b2f052` |
| `gufo.exe` | `37fec58f6cd01bf2fcde7596acba2a6674ba197161305fd61b771f4d1a5104e0` |
| `amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

[Integration aaa261df](https://github.com/Griggelor/OwnGufo/commit/aaa261dfadb11ad59e9398e99316df7adeb72aa4) · [Overlay 20067bc9](https://github.com/Griggelor/OwnGufo/commit/20067bc9a5b3e6f39165cf9d7f443a4d413cb5cf) · [Gufo 9f626137](https://github.com/gufo-org/gufo/commit/9f6261379c770427c89c20dbbfa8837af3118571). AMD-HIP-DLL aus dem 10.2.0-Wheel ohne eingebettete Authenticode-Signatur, mit SHA-256-Bindung. Compiler TheRock 10.1.0. GitHub-Artefakte haben eine begrenzte Lebensdauer. Gewichte und private Protokolle sind nicht Teil des Archivs.

## G71 · 26.12.2026 · Windows-Commit und Kontextwachstum

**[Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846/artifacts/17928908792)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846) · [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51985145305) · [Anleitung](README.md) · [Details](G71.md)

Die GitHub-Hülle enthält genau `OwnGufo-Windows-x64.zip`. Das separat übergebene `OwnGufo-G71-StrictVRAM-Windows-x64.zip` enthält dieselben 146.452.798 Bytes. Nach dem Entpacken liegen `Adapter` und `gufo` nebeneinander. Studio auf `Adapter` zeigen lassen. Für die Abnahme zuerst `Adapter/Nano-Plus.cmd` verwenden und den ersten Nano-Teil auswählen. G70 in einem eigenen Ordner behalten. Flash Next ausschließlich mit `Flash-Plan.cmd`.

| Datei oder Archiv | SHA-256 |
|---|---|
| Vollpaket, inneres ZIP | `c96a8a4e98c95fc9c7c8577e6707df40f19c651c86a0abad1f539964d4de27df` |
| GitHub-Hülle 17928908792 | `ac98d3570873745266287693f339325df35ce7462bef88c602dabfb0e7d233e4` |
| Native Eingabe 17929409363 | `5b680dbafc3a51f3ea5796305f89489434beb65ccb4bc889e8a12a28caec31f4` |
| `gufo.exe` | `e6d3df5f29176e44c1b813e75dc7cfda8c9e878b73a2a09239007d6767a6de3d` |
| `amdhip64_7.dll` | `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16` |

[Integration 8acf596c](https://github.com/Griggelor/OwnGufo/commit/8acf596cf134ae5cae856dc656e607b5dd78ee68) · [Overlay 4e584692](https://github.com/Griggelor/OwnGufo/commit/4e584692656c774f9c530a649ba7e103a1afb7f2) · [Gufo 3eeeacf6](https://github.com/gufo-org/gufo/commit/3eeeacf6a1f974599e2a107c0fa2f1bc203a47d3). Die Laufzeitdatei aus dem AMD-Wheel 10.2.0 meldet Version `10.0.3686.0` und hat keine eingebettete Authenticode-Signatur. Den vollständigen Satz aus EXE, DLLs und Adapter zusammenhalten. Die GitHub-Artefakte haben eine begrenzte Lebensdauer.

## G70 · 26.12.2026 · Gemeinsame Prüfung für Nano und MTP

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51920018410/artifacts/17900538460)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/51920018410) · [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51914267625) · [Geräteabnahme](G70.md)

Das GitHub-Artefakt enthält `OwnGufo-Windows-x64.zip`. Die separat bereitgestellte Datei `OwnGufo-G70-StrictVRAM-Windows-x64.zip` ist dieses innere ZIP mit 144.504.198 Bytes. Frisch entpacken, `Adapter` und `gufo` nebeneinander belassen. Andere große Modelle entladen. Zuerst `Adapter/Nano-Test.cmd` verwenden. Der reine Adapter-Download enthält die gebundene Engine nicht. G69 als Rückweg in einem eigenen Ordner belassen. Der Flash-Plan führt keinen GPU-Test durch.

| Eingang oder Ergebnis | SHA-256 |
| --- | --- |
| Vollpaket, inneres ZIP | `713bdca7407feea6d6dd525c21361c7bda958d4e132d581f2cbdf16a175cc1cc` |
| GitHub-Hülle 17900538460 | `dc36df5007beaf3d753eca99add75cf4e3cf3be8efc83d34966ec18337d8e4c2` |
| Native Eingabe 17901077741 | `bb1e9dfb7570779a8fa80eac078356d0ff7dc75b833c88dfd6fd84464ac51d7e` |
| gufo.exe | `da83581026c1c49b440fb03d2b89926cff21eab9dfc8e9d5c5f9a6f7338bce95` |

[Integration 46c71b2c](https://github.com/Griggelor/OwnGufo/commit/46c71b2ca16ab5d1c22e0aa8176b2dbe5c08bad1) · [Overlay b841c711](https://github.com/Griggelor/OwnGufo/commit/b841c711034c16264e4d219998b4b75b7cc9bbcf) · [Basis cb2674bb](https://github.com/gufo-org/gufo/commit/cb2674bb1f97d36104388cda9d2dc96724650e48). Bei Ablauf der zeitlich befristeten Actions-Artefakte mit [BUILD](BUILD.md) neu erzeugen, die Prüfsummen eines Neubaus neu bestimmen.

## G69 · 26.12.2026 · Strict VRAM für Nano

**[Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51866650360/artifacts/17880416396)** · [Paketprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/51866650360) · [Native Engine](https://github.com/Griggelor/OwnGufo/actions/runs/51860553591) · [Details zur Prüfung](G69.md)

Nur das Vollpaket installieren. Im GitHub-Download liegt ein zweites Archiv `OwnGufo-Windows-x64.zip`. Die direkt bereitgestellte Datei `OwnGufo-G69-StrictVRAM-Windows-x64.zip` ist dieses innere ZIP mit eindeutigem Namen. Beide haben 144.486.367 Bytes und denselben Inhalt. In einen neuen Ordner entpacken, in Studio `Adapter` wählen. Kompletten Ordner `gufo` daneben lassen. Prüfausgabe mit `Adapter/llama-server.exe --version` muss `OwnGufo-G69-fbb2a8cb` und `117e50668882e6a9` enthalten. Rückweg getrennt aufheben. Flash Next ausschließlich offline.

| Eingang oder Ergebnis | SHA-256 |
| --- | --- |
| Vollpaket, inneres ZIP | `9cb7fbf82c80ce9fd847e93f088a2d539dd66bb0a2d40bc298a73b4b48958729` |
| GitHub-Hülle | `38c499bf3bb4081f0dc8460934f07afb6ecd90e94836b4384395791c6897e7ea` |
| Native EXE | `117e50668882e6a97c2f407d48ac12a68ebaadbd2d426ce89fe758b762d926af` |
| [Windows-Eingangsarchiv G69](https://github.com/Griggelor/OwnGufo/actions/runs/51860553591/artifacts/17878809373) | `5cc93da67489bd70c6f0178d011cbe437ff67876c168db5af850bcd6295ec7c2` |

Der separate Adapter im Lauf ist für unveränderte Engines gedacht. Die EXE-Bindung entsteht beim Zusammenbau. Ein nackter Austausch der nativen EXE darf die Prüfung nicht bestehen. GitHub-Artefakte haben eine begrenzte Vorhaltezeit. Nach Ablauf den nativen Build erneuern und den neuen Lauf samt Hash in engine67.json festhalten.

## G67 · Referenz mit unverändertem Gufo db9b741

[Windows-CI](https://github.com/Griggelor/OwnGufo/actions/runs/51853847826) · [Komplettpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51853847826/artifacts/17874464081) · [Testergebnisse](G67.md)

Das äußere Archiv enthält OwnGufo-Windows-x64.zip. Innere Datei mit 144.463.977 Bytes und SHA-256 `76d7a4d0701cce9275d8dad53fb41fd2a0ccf69a0cf38bd5147fc81027b28604`. Separat entpacken. Nano fordert die komplette Expertentabelle an. Diese Original-Engine bietet keine Sperre gegen Managed Memory. Nur als Vergleich. Für Flash Next ausschließlich --memory-plan.

## G66 · 25.12.2026 · Windows x64

**[Vollständiges Paket auf GitHub](https://github.com/Griggelor/OwnGufo/actions/runs/51776821964/artifacts/17845161242)** · [Nur der Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/51776197607/artifacts/17845070991) · [Prüfbericht](G66.md) · [Anleitung](README.md)

Das äußere GitHub-Archiv einmal entpacken. Darin liegt `OwnGufo-G66-Gufo-c8fe0858-Windows-x64.zip`. Das innere ZIP in einen frischen Ordner entpacken und in Unsloth Studio **Adapter** auswählen. Der direkte Download enthält das innere Paket ohne zusätzliche Hülle. Nur ein Paket erforderlich. Die alte Installation und den Rückweg auf 0.44 behalten. Flash Next auf dem betroffenen Rechner weiter pausieren.

| Gegenstand | SHA-256 |
| --- | --- |
| Direkt bereitgestelltes Vollpaket, 144.389.154 Bytes | `4a28cd6db85090e85c6c5ee05efd3a4f34ff79b8cc47d9fd606c2d39933154c2` |
| Windows-Vollpaket innerhalb von Actions, 144.389.190 Bytes | `2e5cc9a1db17123c8aceab1a4f56687f647a039aa98d3e8ba8d05c170f2dc44a` |
| Äußeres Actions-Archiv vom [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776821964) | `0826fc48ee67e91a3f5f586e6e681cf0b52eb93edf4766c6eb0604ec524cbf34` |
| Adapter im [Adapterlauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776197607), inneres ZIP | `a29d3d0ef8b50a34850499042ad867e7001747bf381642936f483baf45e6b453` |
| [Gufo-Hauptzweig c8fe0858](https://github.com/gufo-org/gufo/actions/runs/51769541322/artifacts/17842098554), Windows-Eingangsarchiv | `7ad9684498ad684bfa0e798a4a3f6c0def73d2be724757447462a417c2e08d16` |
| Unveränderte gufo.exe | `af89140170e1c4faac77ef2759ae699a0d16d5edca372ed6830d0167c5c0a79b` |

Nach erneutem Download alle 393 Einträge verglichen. 392 bytegleich. Nur manifest.json hat plattformspezifische Sortierung und Zeilenenden bei identischem JSON-Inhalt. 50 Dateien im Adapter und 341 in gufo. Enthalten sind die Lizenztexte des Upstreams, alle mitgelieferten Laufzeitbibliotheken und Kerneldaten. Die zusätzlichen CI-Testprogramme, die Importbibliothek und Testdaten sind ausgelassen. Der [Paketstand](https://github.com/Griggelor/OwnGufo/tree/97367f004f8e47b9636c18d90a28fb373dc2a493) pinnt die Eingangsarchive. Das Engine-Eingangsarchiv ist laut GitHub bis 28.12.2026 vorgesehen, der G66-Download bis 24.01.2027.

## G65 · getrennte Lieferung vom 24.12.2026

**Empfehlung nach dem [Nano-Feldvergleich](FIELD65.md).** Den G65-Ordner `Adapter/` behalten. Für die Radeon 8060S den Server beenden und den vollständigen Nachbarordner `gufo/` durch das entpackte [Originalarchiv 0.44.0 für Windows x64](https://github.com/gufo-org/gufo/releases/download/v0.44.0/gufo-v0.44.0-windows-x86_64.zip) ersetzen. SHA-256 des ZIPs `36ee1a76cc6a70cbde8e1ea41032901c100d9664d5b5d91f253a23b87e8a4d3f`. Keine DLLs mischen. Im Startlog `event=engine_contract version=0.44.0` prüfen. GPU-Layer Auto oder `-1`, kein `--no-mmap`. Diese Kombination hat einen kurzen Chat bestanden. Die Langkontext-Abnahme steht aus.

Das ausgelieferte Vollpaket `OwnGufo-G65-Gufo-0.45.0-Windows-x64.zip` hat 143.709.816 Bytes und SHA-256 `7e00c79766c18ca47291470d4bb7b295eed3d062064914e17ff1aa4aff651188`. Es verbindet den [geprüften Windows-Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/artifacts/17803192676) mit der [Original-Engine 0.45.0](https://github.com/gufo-org/gufo/releases/tag/v0.45.0). Das Vollpaket wurde separat bereitgestellt. Mit den beiden folgenden Eingängen lässt sich derselbe Ordnerinhalt herstellen.

| Eingang | SHA-256 des inneren bzw. veröffentlichten ZIPs | Ziel |
| --- | --- | --- |
| [OwnGufo-Adapter-G65.zip](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235/artifacts/17803192676) | `3e2e78ee1a99d6a1c7d67f88f2db4eaf7fd8470a36ff1491588d3c1965a4c1a6` | `Adapter/` aus dem inneren Archiv übernehmen |
| [gufo-v0.45.0-windows-x86_64.zip](https://github.com/gufo-org/gufo/releases/download/v0.45.0/gufo-v0.45.0-windows-x86_64.zip) | `1d8f2193460ba5c84a8084939678a6407b8c58aff5b09f45ad4773dcd93ebcec` | Vollständig nach `gufo/` entpacken |

Alle 49 Adapterdateien und 368 Gufo-Dateien sind bytegleich mit den Eingängen. Das gemeinsame Manifest ersetzt das reine Adaptermanifest. Der GitHub-Download des Adapters enthält eine weitere ZIP-Ebene. Der SHA-256 des äußeren Actions-Archivs ist `b7ecb3cda9102c5f824da9bb441e6f37a76dbc7390e6ee87074173b95106d033`. Das Artefakt ist laut GitHub bis 23.01.2027 vorgesehen. Ein frischer [Build](BUILD.md) ist jederzeit aus dem Quellstand möglich.

Im Vollpaket direkt `Adapter` als Studio-Ordner wählen. Für einen späteren Enginewechsel nur das vollständige Verzeichnis `gufo` ersetzen, die EXE liegt direkt darunter. Für einen Vergleich mit der eigenen Engine G64 aus `hip/gufo` übernehmen. Auf diesem Rechner Flash Next weiterhin pausieren. Das Manifest beschreibt nur den Auslieferungszustand. [Anleitung und Grenzen](README.md) · [Prüfstatus](STATUS.md)

## G64 · Rückweg für die Radeon 8060S

**[OwnGufo-Studio-G64 herunterladen](https://github.com/Griggelor/OwnGufo/actions/runs/51092380394/artifacts/17561816385)** · [Windows-Paketbau](https://github.com/Griggelor/OwnGufo/actions/runs/51092380394) · [Nativer Bau](https://github.com/Griggelor/OwnGufo/actions/runs/51078662506) · [Gerätetest](G64.md) · [Prüfstatus](STATUS.md)

22.12.2026 · Das Paket enthält die neue eigene Engine, die Starter, das eingebettete Python, die vier Adaptermodule und alle Laufzeitbibliotheken. Zum Download der Actions-Artefakte bei GitHub anmelden. Das aktuelle Archiv ist laut GitHub bis zum 21.01.2027 vorgesehen. Nach Ablauf aus dem [Fork neu bauen](BUILD.md). Keine Gewichte enthalten.

1. Modell entladen, beide ZIP-Ebenen in einen neuen Ordner entpacken und in unverändertem Studio dessen `hip` als benutzerdefinierten llama.cpp-Ordner auswählen. G63d unverändert als Rückweg behalten. Alte und neue Laufzeitdateien getrennt lassen.
2. Nano UD-Q4_K_XL, Q8_0-MTP, BF16-Projektor, ein Slot, 262.144 Kontextpositionen und Spekulation Auto. [Detaillierte Einrichtung](README.md).
3. Zuerst den identischen Kurzchat testen. `event=expert_placement`, `event=studio_speed` und `event=studio_cpu` im Protokoll suchen. Der [erste G64-Feldtest](FIELD64.md) bestätigt den residenten Pfad für Nano. Die Prüfung weiterer Modelle ist noch offen.

| Datei | Bytes | SHA-256 |
| --- | ---: | --- |
| Actions-Download | 143505894 | `e3d4c5b7a32b52419ea21e7483f8922fc03278f665afab757e2a561bd38f9a89` |
| `Gufo-Studio-G64-Windows-x64.zip` | 143505718 | `fcf7335263f47ec20d6e1569f4e2a197a8b2005e179b60a574baa5c0c47b5871` |
| `hip/gufo/gufo.exe` | 42231808 | `bf2a359093c3db5b4d6256697fcc03270db9202610b28eabe767d879e48e790b` |

[Engine 9886d5d1](https://github.com/Griggelor/OwnGufo/tree/9886d5d175e40cac27d8c199f3ec2a4427e64595) · [Paket und Starter 69a14094](https://github.com/Griggelor/OwnGufo/tree/69a1409496deb3dab9e664d4dbdc3a378fa2e055/integrations/stock-studio) · [Eingang und Digests](engine64.json)

396 Dateien inklusive Manifest, davon 39 DLLs. Beide ZIP-Ebenen und alle 395 Manifest-Einträge nach dem Download geprüft. Die ausgelieferte EXE stimmt bytegenau mit dem nativen Build überein. Für reine Skriptänderungen ist dieses Vollpaket die [Bezugsrevision](adapter-base.txt). Das spätere kleine ZIP enthält nur die gegenüber dieser Basis geänderten Dateien unter `hip/runtime`.

## G63d · Referenz und Rückweg

**[OwnGufo-Studio-G63d herunterladen](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578/artifacts/17551434506)** · [Windows-Prüflauf](https://github.com/Griggelor/OwnGufo/actions/runs/51073481578) · [Quellstand](https://github.com/Griggelor/OwnGufo/tree/12a70c87f31dcbce15ba4833fbc2d915b09b9801/integrations/stock-studio) · [Teststand](STATUS.md)

22.12.2026 · Beide Archivebenen vollständig in einen neuen Ordner entpacken. In Studio `hip` als benutzerdefinierten llama.cpp-Ordner wählen. Spekulative Dekodierung auf Auto lassen. Für Nano den passenden BF16-Projektor lokal bereithalten. **Keine Dateien aus Rulith oder einem früheren Paket hinzukopieren.**

| ZIP | Bytes | SHA-256 |
| --- | ---: | --- |
| Actions-Download | 143480846 | `cb2993f1ac49c61e60f6d9fd5d5001e13c5ae2dd9df570b034d402c4b90ce0ed` |
| `Gufo-Studio-G63d-Windows-x64.zip` | 143480668 | `9ed48e91ed8800571c30adbe89d1eaf2c987b84d0de4ab23de678241540df15c` |

Die Paketprüfung ergab 396 Dateien einschließlich Manifest, davon 39 DLLs. Gufo `0c2b935` enthält den Nano-Langkontext-Fix. Die Binärdatei und der gesamte Ordner `hip/gufo` sind identisch zu G63c. Die Starter wurden neu kompiliert. Das Actions-Artefakt ist für 30 Tage vorgesehen.

## Frühe Vergleichsstände

Die folgenden Artefakte wurden vor dem Umzug gebaut. G63 und G63b können an `--spec-default` scheitern. G63c kann den F16-Projektor an Gufo weiterreichen. Frühere Actions-Artefakte laufen ab. [Prüfprotokoll](G63.md).

[G63c · Korrektur des automatischen Spekulationsschalters](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51070844816/artifacts/17551822411) · [Prüflauf](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51070844816)

[G63b · bisheriger Vergleich mit korrigiertem Nano-Langkontext](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51066154916/artifacts/17550881801) · [Nachweis](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51066154916) · Gufo-Windows-Prüfbau `0c2b935` vom 22.12.2026. Über denselben Ordnerwähler wie G63 starten. Keine Dateien der Pakete mischen.

[G63 mit Gufo v0.44.0](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51065394016/artifacts/17549701900) · [Prüfprotokoll](G63.md) · [Git-Export mit vollständiger Historie](https://github.com/Griggelor/Qwen4-Rulith/actions/runs/51065394016/artifacts/17549437264)

Beide ZIP-Ebenen in ein eigenes Verzeichnis entpacken. In Studio den bestehenden benutzerdefinierten llama.cpp-Ordner auf `hip` stellen. `hip/gufo` und `hip/runtime` müssen darunter bleiben. Für den optionalen Direktvergleich gibt es `hip/Gufo-Direct.exe`. Vor dem Wechsel das geladene Modell entladen.

| Datei im Actions-Archiv | Bytes | SHA-256 |
|---|---:|---|
| `Gufo-Studio-G63c-Windows-x64.zip` | 143476058 | `b84572f1c2e1eb2809fd7fe26c434170213a4520a2f7b1e4c5c2c35663064efa` |
| `Gufo-Studio-G63b-Windows-x64.zip` | 143474135 | `6972e1961acd08c09729e33215aba4db3030b1541ef2912dcfcfc0c36cd41dff` |
| `Gufo-Studio-G63-Windows-x64.zip` | 390958214 | `36b5933cdfe6b887cea52553864753644832e6f441c23af9e37c7632b2a6a525` |

Der Vergleichsstand v0.44.0 enthält [#2331](https://github.com/gufo-org/gufo/pull/2331) noch nicht. Für die Abnahme langer Nano-MTP-Verläufe den separaten korrigierten Stand verwenden.
