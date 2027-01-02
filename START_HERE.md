# OwnGufo · Einstieg für die nächste Sitzung

**Arbeitszweig [studio](https://github.com/Griggelor/OwnGufo/tree/studio).** Dieser Fork enthält das vollständige Projekt für Windows, die Studio-Integration, die eigene Gufo-Engine, Prüfszenarien, Build-Workflows und Messhistorie. Zur Fortsetzung reicht dieses Repo. Vorherige Chats, lokale Pfade und das frühere Entwicklungsrepo sind entbehrlich. Private Gewichte, der reale Chatverlauf sowie Feldlogs bleiben außerhalb des Repos.

**02.01.2027 · [G89-Feldmessungen](integrations/stock-studio/G89-FELD.md)** · [Prioritäten](integrations/stock-studio/ROADMAP.md). Nano bleibt Hauptmodell. Beide Kontrollen und beide Beobachtungen lieferten 32/32 korrekte Felder. Kontrolle kurz 74,6 Token/s, lang 69,6 bei 128.000 frischen Eingabetokens und 2.655,1 Token/s Prefill. Beide GPU-Profile bleiben teilweise ungültig. Im separaten 2-GiB-Test gelangen beide Rückkehrvorgänge bei 65.528 und keiner bei 128.000. Der optionale [Plus-Test](integrations/stock-studio/lab99/cache/README.md) steht aus. Muse bleibt zurückgestellt. Keine neue Entwicklungsrunde.

**01.01.2027 · [G89](integrations/stock-studio/G89.md)** ist das aktuelle Windows-Testpaket für die Radeon 8060S.

[OwnGufo-G89-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631/artifacts/18403694332) · 152.319.922 Byte · 539 Nutzdateien und `manifest.json` · [Paketcommit 565b9bbc](https://github.com/Griggelor/OwnGufo/commit/565b9bbc0b58986ec7078bdfa460adc3a8df46c3)

SHA-256 `593e932b033eeff8540ae5a25ddaeb498057a9b6fca23b8659a3a2d375bcec01`. Das direkte GitHub-Artefakt ist laut Aufbewahrungsfrist bis zum 31.01.2027 verfügbar.

[Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/53131156572) · [Herkunft und Binärprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/53143324816) · [Windows und Paket](https://github.com/Griggelor/OwnGufo/actions/runs/53143482884) · [Linux und Hostprüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/53143482906) · [Unabhängiger Nachbau](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631)

Das Paket startet weiter mit einem Slot, StrictVRAM und Nano MTP. Das Standardbudget für Checkpoints beträgt bis zu 2.048 MiB. 4.096 MiB, andere Expertenzugriffe, die neue Wörterbuchreihenfolge und MTP-Tiefen sind getrennte Versuche. Die Adapter- und Ereignisversion G88 bleibt aus Kompatibilitätsgründen erhalten. Paketkennung und Startbanner tragen zusätzlich G89.

Windows bestand 1.255 von 1.255 Tests und weitere 38 ausgewählte Paketprüfungen. Unter Linux liefen 1.249 Tests erfolgreich durch, sechs wurden übersprungen. Der unabhängige Nachbau aus dem Windows-Adapter, der Engine und den neun Laborarchiven stimmt bytegenau mit dem fertigen ZIP überein. Zehn Laborprogramme wurden bereitgestellt, sechs beschädigte Paketvarianten abgewiesen und ein anschließender Qwen-Wiederanlauf geprüft. Die Ergebnisse enthalten keine Radeon-Messung mit Modellgewichten.

**Ursprüngliche Testreihenfolge für G89**

Das gesamte ZIP in einen leeren Ordner entpacken und andere Modellserver beenden. Im Ordner `Adapter` zuerst `Nano-G89.cmd`, nur nach PASS anschließend `Nano-G89-Lang.cmd` ausführen. Die beiden `Nano-G89-survey-*.json` enthalten jeweils den Kontrolllauf und das Profil. Bei einem Teilprofil oder Fehler zunächst den Bericht auswerten. Ein Wechsel zu mehr Cache ist erst nach der separaten Gegenprobe `Nano-Cache-G89.cmd` und bei ausreichenden Reserven sinnvoll.

[Bedienung](integrations/stock-studio/README.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Backlog](integrations/stock-studio/BACKLOG.md) · [Bauanleitung](integrations/stock-studio/BUILD.md)

## 31.12.2026 · [G88](integrations/stock-studio/G88.md) als Vorgänger

[OwnGufo-G88-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647/artifacts/18358312621) · [Paketcommit 607a54d6](https://github.com/Griggelor/OwnGufo/commit/607a54d62a43579a6aa81b2cfc94e0f3c49e631b) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/53034505504) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/53035264648) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647)

**152.301.117 Byte** mit 530 geprüften Nutzdateien und `manifest.json`. SHA-256 `ebdf9e9f637c7f0bda600f3046b0cd865acd2719440325ca8992a61fdb9bf895`.

Der Standard behebt den Verlust des Nano-Expertenpuffers und räumt auch nach unvollständiger Initialisierung auf. Ein Slot, StrictVRAM, Nano mit MTP und der vollständige Q8-Zielkopf bleiben erhalten. Die neuen Versuche sind ausgeschaltet. G87 bleibt die letzte Messbasis auf der Radeon 8060S. Flash Next bleibt offline.

**Nächster Schritt.** Alle Modelle entladen, laufende Server beenden und das vollständige ZIP frisch entpacken. Im Ordner `Adapter` nacheinander `Nano-G88.cmd`, `Nano-G88-Lang.cmd` und `Nano-Fortsetzung.cmd` ausführen. Beim ersten Fehler den letzten Bericht sichern und auf weitere Last verzichten. Die drei Sammelberichte für Kurzlauf, Langlauf und Fortsetzung getrennt auswerten. Die langen 128.000 frisch berechneten Positionen und die warme Fortsetzung aus dem Cache sind getrennte Versuche. Das langfristige Ziel von 100–130 Token/s bei langem Kontext ist offen.

[Start und Auswertung](integrations/stock-studio/README.md) · [52 Einzelstände und offene Nachweise](integrations/stock-studio/lab98/README.md) · [Entscheidungsfolge](integrations/stock-studio/ROADMAP.md) · [Prüfkriterien](integrations/stock-studio/BACKLOG.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Vergleichsprojekte](integrations/stock-studio/lab97/README.md)

### Ausgangsstand G87

**31.12.2026 · [G87](integrations/stock-studio/G87.md)** war das vorherige portable Windows-Testpaket für die Radeon 8060S.

[OwnGufo-G87-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310/artifacts/18338369563) · [Paketcommit f17b5a2b](https://github.com/Griggelor/OwnGufo/commit/f17b5a2b36645fdfffdd810c3e04b49aea147e9d) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52986839112) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52988400848) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310)

**Nano 95B hat Vorrang.** Im Standardpfad spart die Engine unter geprüften Bedingungen eine zweite Warteoperation und nutzt vollständige Min-p-Listen für die Einzelziehung. Der volle Q8-Kopf bleibt erhalten. Der Dreierkopf, die geänderte Auswahl zwischen Wörterbuch und MTP und die zusätzliche Verifikation der ersten MTP-Zeile sind einzeln oder zusammen zuschaltbar. Details und Rückfallpfade stehen in [G87](integrations/stock-studio/G87.md).

**[G87 auf der Radeon 8060S](integrations/stock-studio/G87.md#feldmessung-auf-der-8060s).** Der Gerätetest und zehn Modellläufe bestanden. Standard kurz 74,8–74,9 Token/s, lang 69,8–69,9 bei 128.000 frischen Eingabetokens. Kombination lang 66,6 bei kürzerer Ausgabe. Standard beibehalten. Als Nächstes den Modellrumpf mit rund 80 % der Decodezeit aufschlüsseln und die Ausgabetokens je Zielschritt erhöhen. [Lemonade mit Gufo 0.46](integrations/stock-studio/lab96/references/COMPARE.md) steht als kontrollierter Vergleich aus. Qwen4 Q8 im Feld und der Sprachwechsel unter Q4 bleiben offen. Flash Next bleibt offline.

Die [Referenzprüfung nach G87](integrations/stock-studio/lab97/README.md) war Grundlage für G88. Die gesicherte Laborsammlung ersetzt im G88-Paketbau den befristeten Einzeldownload.

**Anschluss.** [Stand](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Tests](integrations/stock-studio/lab96/README.md) · [Vergleichsprojekte](integrations/stock-studio/lab96/references/README.md)

### Ausgangsstand G86

**31.12.2026 · [G86](integrations/stock-studio/G86.md)** war das vorherige portable Windows-Testpaket für die Radeon 8060S. [OwnGufo-G86-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250/artifacts/18292061218) · [Paketcommit 88faed85](https://github.com/Griggelor/OwnGufo/commit/88faed85ed95ad1050b46e87cf4f10951a2841dd) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52872025309) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250)

**Hauptmodell Nano.** G86 prüft die exakte Wiederverwendung des besten Tokens aus einer synchronisierten Liste, sortiert die lineare Auswahl einmal und parallelisiert die MTP-Auswahl für 8 und 32 Kandidaten. Das Wörterbuch sucht auf geeigneten x64-Prozessoren mit AVX2. G84 erreichte 48,2 Token/s bei einer langen Antwort und 2.554,6 Token/s bei 118.317 frischen Eingabepositionen. Die [G86-Feldmessung](integrations/stock-studio/G86.md#feldmessung-auf-der-8060s) erreichte 70,4 Token/s im kontrollierten 128k-Test und 48,0 Token/s bei der längsten freien Nano-Antwort. Ein A/B-Vorteil der Argmax-Wiederverwendung bleibt offen.

**Nächster Lauf.** Für G86 und Gufo 0.46 identische Kurz- und Langprompts mit gleichen Einstellungen und Cachezuständen vergleichen. Die bisherige Argmax-Serie enthält nur A–B–B und ein unbekanntes Energieprofil. Bei Speicherstopp oder nicht bestandener Prüfung keine Last erhöhen. Qwen4 Q8 und Q4 bleiben im bisherigen Umfang unterstützt. Der Sprachwechsel bei Q4 ist weiterhin offen. Flash Next bleibt offline.

**Anschluss.** [Stand](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Messwerte und Referenzen](integrations/stock-studio/lab95/README.md)

### Ausgangsstand G85

**30.12.2026 · [G85](integrations/stock-studio/G85.md)** war das vorherige portable Windows-Testpaket für die Radeon 8060S. [OwnGufo-G85-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031/artifacts/18276278800) · [Paketcommit 8d15ecd0](https://github.com/Griggelor/OwnGufo/commit/8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52835410625) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031)

**Hauptmodell Nano.** G84 erreichte bei einer langen Antwort 48,2 Token/s, bei 118.317 frischen Eingabepositionen 2.554,6 Token/s. G85 beschleunigt die CPU-Auswahl bei Min-p plus Präsenzstrafe in der Hostprobe. Die Auswirkung auf den gesamten Decode ist offen. Zuerst Adapter/Nano-Studio.cmd, danach die Greedy-Serie und längere echte Chats prüfen. Flash Next bleibt für den Modellstart gesperrt.

**Qwen4.** UD-Q4_K_XL und UD-Q8_K_XL mit DFlash2 und BF16-Bildprojektor. Der alte und der neue Gewichtsstand haben identische Namen. Adapter/Qwen4-Modellcheck.cmd unterscheidet die beiden per SHA-256. K/V Auto, eine Sitzung, --strict-vram, zuerst 131072. Die obere Grenze von 262144 ist durch die Richtlinie zugelassen, auf dem Gerät noch offen. Keine vollständige Übernahme aller BF16-Optimierungen von Gufo. Der gemeldete Sprachwechsel ist ungeklärt.

**Anschluss.** [Stand](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Vergleiche](integrations/stock-studio/lab94/references/README.md)

### Ausgangsstand G84

**30.12.2026 · [G84](integrations/stock-studio/G84.md)** war das portable Windows-Testpaket für Nano und Qwen4. [OwnGufo-G84-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016/artifacts/18255084560) · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8d95393c11adcce3bb4160d562c0e4ea872995eb) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486) · [Host](https://github.com/Griggelor/OwnGufo/actions/runs/52787647368) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016)

**Geprüft.** Native EXE c5a1b8e3d3423cf4, Paketcommit 8d95393c, 944 Windows-Tests, fünf MCP-Szenarien, 38 Pakettests, 497 Nutzdateien plus Manifest. Unabhängige Montage unter Linux und Rekonstruktion des Windows-ZIP bytegleich. Die GPU-Prüfung steht aus. [Paket und Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Testbelege](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Reproduktion](integrations/stock-studio/BUILD.md)

**Aktiv.** Nano nutzt pro Slot die letzten geeigneten Verifikationen für die Entwurfstiefe und längere exakte Kopien. Bei Filterüberlauf kann die Engine gültige Zeilen erhalten. Der Studio-Adapter unterstützt zusätzliche gemischte Bildgrößen und merkt sich die statische Ablehnung einer identischen gebundenen Steuerabfrage. Die neue VRAM-Rechnung reserviert keinen Speicher. StrictVRAM bei Nano, deaktivierte Qwen4-RAM-Checkpoints und Flash-Next-Sperre beibehalten.

**Nächster Lauf.** Alle Modelle entladen. Zuerst `Adapter\Qwen4-Kernel.cmd`. Im Q4-Profil K und V auf Auto, BF16, DFlash2, ein Slot, Kontext explizit 131072 und `--strict-vram`. Kurze Textfrage, Bildchat, Folgefrage und Neuladen. Bei Speicherstopp oder Exit 82 abbrechen. Nano getrennt über `Adapter\Nano-Serie.cmd` mit G83 vergleichen. Messbasis im kalten G83-Bildlauf mit 130.000 frischen Eingabepositionen und 100 Ausgabetoken waren 2.655,2 Prefill und 76,0 Decode. Die langen Studio-Antworten ab 500 Token erreichten zusammengenommen rund 50,32 Token/s.

### Ausgangsstand G83

**30.12.2026 · [G83](integrations/stock-studio/G83.md)** war das vorherige portable Windows-Testpaket für Nano und Qwen4. [Paket und Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Testbelege](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Reproduktion](integrations/stock-studio/BUILD.md)

**Aktiv.** Native EXE fb9a05d8aae78d97, Paketcommit a0b48b19. Nano mit Cache-Hinweisen auf gfx1151, zweistufiger MTP-Vorauswahl, exakter Kopiersuche bis 262.144 Positionen und bedingter kompakter Top-k-Auswertung. Qwen4 mit einem neuen Kernel für ausgewählte dichte Q8_0-Projektionen. Qwen4-RAM-Checkpoints bleiben aus. Nano behält StrictVRAM und das adaptive Budget. Kein SSD-Streaming für Modellgewichte. Die getrennte Qwen4-N-Gramm-Datei kann weiterhin gelesen werden. Flash Next bleibt wegen G64 an beiden Adapter-Einstiegen gesperrt.

**Geprüft.** 850 Windows-Tests, fünf MCP-Szenarien und 38 Pakettests bestanden. 497 Nutzdateien und Manifest, ZIP unabhängig bytegleich reproduziert. Das ist noch kein Radeon-Nachweis. Zuerst Qwen4 Q4 mit BF16, DFlash2 und `--strict-vram` bei 131.072 Plätzen mit langem Bildchat und Neuladen prüfen. Bei Speicherauffälligkeit oder Exit 82 stoppen. Nano separat über `Adapter\Nano-Serie.cmd` gegen G82R3 messen. Die neue Sampling-Auswahl benötigt einen eigenen Textlauf mit Temperatur 0,6. Der optionale Vergleich `Adapter\Qwen4-Kernel.cmd` läuft nur bei entladenen Modellen. [Entscheidungen zu KI Updates 7](integrations/stock-studio/G83.md).

### Ausgangsstand G82R3

**30.12.2026 · [G82R3](integrations/stock-studio/G82R3.md)** war das vorherige portable Windows-Testpaket für Nano und Qwen4. [Paket und Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Testbelege](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Reproduktion](integrations/stock-studio/BUILD.md)

**Aktiv.** Native EXE 08cd512090cfd205, Generation G82. Windows schützt den virtuellen Adressbereich von HIP-Registrierungen. Qwen nutzt den größten benötigten Bildtransfer pro Gruppe und kann bei kleinen Anfragen freie N-Gramm-Plätze mitbenutzen. Die lokale Diagnose fasst die neuen Marker unter `native82` zusammen. Qwen4-RAM-Checkpoints bleiben aus. Nano behält StrictVRAM und das adaptive Budget. Kein zusätzliches SSD-Streaming. Qwen4 kann auf die separate N-Gramm-Datei zugreifen. Flash Next bleibt nach dem G64-Systemstillstand über beide Adapterstarter gesperrt.

**Offen.** Zuerst Qwen4 Q4 mit DFlash2 und BF16-Bildprojektor im strikten 131.072er Profil prüfen. Kurze Anfrage, langer Bildchat, Folgefrage, Neuladen. Den damaligen 262.112er Automatiklauf getrennt halten. Bei Stopp, auffälligem Speicheranstieg oder Exit 82 keine weitere Last. Nano separat mit `Adapter\Nano-Serie.cmd` messen. Der neue optionale Test `Adapter\Pfade-Test.cmd` läuft nur bei entladenen Modellen. [Nano-NPU-Eingaben](integrations/stock-studio/lab91/npu/README.md) sind ein Hostversuch. Für R3 liegt kein Radeon-Durchsatznachweis vor.

### Ausgangsstand G82R2

**29.12.2026 · [G82R2](integrations/stock-studio/G82R2.md)** war das vorherige portable Windows-Testpaket für Nano und Qwen4. [Vollpaket und Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Tests](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bau](integrations/stock-studio/BUILD.md) · [Neue Vergleichsprojekte](integrations/stock-studio/lab89/README.md)

**Aktiv.** Neue native EXE auf derselben G82-Basis, Windows-Zeilenenden im Qwen-Kopierindex, DFlash2-Speicherplanung und Eigentümerwechsel bei Ausnahmen. Der Adapter prüft den vollständigen HTTP-Abschluss. Der Schutzstopp bei Qwen4 mit sechs Bildern und 123.644 gezählten Eingabepositionen erfolgte bei 4.654 MiB Shared. Wie G82R1 deaktiviert R2 zusätzliche Qwen4-Checkpoints im RAM. Keine Lockerung des 4.096-MiB-Wächters. Nano lief laut Nutzer mit G82. StrictVRAM bei Nano und Flash-Next-Sperre beibehalten.

**Nächste Schritte.** Qwen4 zuerst mit demselben langen Bildchat, Folgefrage und erneutem Laden prüfen. 262.112 konfiguriert im Automatikprofil von der strikten Q4-Prüfung bis 131.072 trennen. Die dateibasierte N-Gramm-Tabelle ist offen. Separater HIP-Versuch für VRAM-Checkpoints nur bei entladenen Modellen. Windows-Ereignisse für den G64-Systemstillstand ohne Flash-Start abgleichen. NPU und vorgezogene DFlash2-Zeilen liegen als Hostversuche im Repo. Für keine der neuen Maßnahmen wurde ein Durchsatzgewinn auf der 8060S nachgewiesen.

### Ausgangsstand G82R1

**29.12.2026 · [G82R1](integrations/stock-studio/G82R1.md)** war das vorherige portable Windows-Testpaket für Nano und Qwen4. [Paket](integrations/stock-studio/PORTABLE.md) · [Prüfstatus](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bau](integrations/stock-studio/BUILD.md)

**Feldstand.** Nano lief laut Nutzer mit G82. Beide nachgereichten Protokolle zeigen Qwen4. Beim langen Bildchat mit 123.644 gezählten Eingabepositionen stoppte der Windows-Wächter den eigenen Prozess bei 4.654 MiB Shared. Der zweite native Ladevorgang gelang, die Ursache des späteren Prozessendes bleibt offen. G82R1 schaltet bei Qwen4 auf der gepinnten G82-Engine den optionalen RAM-Checkpoint-Pool aus. Die native Engine und die Nano-Regeln sind unverändert. Die Shared-Schwelle bleibt bei 4.096 MiB.

**Nächster Nachweis.** Dieselbe Qwen4-Eingabe mit dem neuen Paket, Folgefrage und erneutes Laden prüfen. `host82.qwen_cache_confirmed_off` zeigt die tatsächlich gemeldete Cache-Konfiguration. Der dateibasierte Pfad der separaten N-Gramm-Tabelle ist offen. Qwen4 bei 262.112 Positionen lief ohne die optionale StrictVRAM-Prüfung. Flash Next bleibt gesperrt. Die Überprüfung von 130.000 frischen Eingabepositionen mit Vision und Tools auf der 8060S steht weiter aus.

### Ausgangsstand G82

**29.12.2026 · [G82](integrations/stock-studio/G82.md)** war das vorherige portable Windows-Testpaket für Nano 95B UD-Q4_K_XL. [Prüfsummen und Download](integrations/stock-studio/PORTABLE.md) · [Prüfstatus](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bau](integrations/stock-studio/BUILD.md)

**Vorrang für Stabilität.** Sieben Studio-Protokolle aus G81R5 belegen zwei RAM-Stopps, zwei Konflikte beim Textstart, eine native Host-Ablehnung, eine RAM-Ablehnung vor Start und ein ungeklärtes Prozessende. Der lange Auftrag hatte 120.557 Eingabepositionen, kein bestätigtes Prefill-Ende. [Anonyme Ereignisfolgen](integrations/stock-studio/lab87/field82.json). Keine Belege für einen Treiberabsturz oder ein Leck. G82 reduziert zuerst die RAM-Checkpoints. Die 8-GiB-Grenzen, StrictVRAM, angeforderter Kontext und MTP bleiben erhalten. Flash Next weiterhin vor dem Laden gesperrt. Kein SSD-Streaming.

**Nächster Beleg auf der 8060S.** Studio mit BF16-Bildprojektor starten, vollständige Antwort im langen Bildchat, Folgefrage und erneutes Laden prüfen. `host82` aus `Adapter/diagnose.py` und die neue [Budgetprüfung](integrations/stock-studio/cache73.py) unterscheiden Auswahl, tatsächliche Kapazität und vorbereitete Seiten. Ein Server zur Zeit. Bei sicherem Verlauf gesondert `Adapter/Nano-Serie.cmd` verwenden und `Nano-G82-Serie-*.json` prüfen. [Auswertung](integrations/stock-studio/lab85/suffix85.py) liest auch G81R2 bis G81R5. Keine Leistungsaussage bei anderen Cache-Treffern oder anderer Antwort. Ziel bleibt der kalte multimodale Durchlauf mit 130.000 frischen Eingabepositionen und echter Werkzeugprüfung.

**Noch im Labor.** [Windows-Zeilen und Pfeilnummern](integrations/stock-studio/lab87/copy/README.md) und [64-Bit-Rücknahme](integrations/stock-studio/lab87/rollback/README.md) sind auf dem Host getestet. Die native Auswahl der Vorschläge wurde nicht umgestellt. [Fremde Ansätze und Grenzen](integrations/stock-studio/lab87/upstream.md). Vor weiteren Aktivierungen die Kosten der Verifikation, Indexgröße, GPU-Zustand und den tatsächlichen Prefill bis zum Ende prüfen.

### Ausgangsstand G81R5

**29.12.2026 · [G81R5](integrations/stock-studio/G81R5.md)** war das vorherige portable Windows-Testpaket für Nano 95B UD-Q4_K_XL. [Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816/artifacts/18129831282) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Teststatus](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Build](integrations/stock-studio/BUILD.md) · [Neue Funde](integrations/stock-studio/lab86/upstream.md)

**Zuerst die Feldlage klären.** Vollständige G81R2–G81R5-Serien ab `integrations/stock-studio` mit `python3 -I -B lab85/suffix85.py SERIE.json` prüfen. Wenn keine Serie vorliegt, G81R4 zum Vergleich erhalten und G81R5 in einen neuen Ordner entpacken. Alle acht Ordner und beide Manifestdateien beisammen lassen. Andere Modelle entladen, laufende Server schließen, `Adapter/Nano-Serie.cmd` starten, mit `ja` bestätigen und den ersten Nano-Teil auswählen. Der Sammelbericht `Adapter/Nano-G81-Serie-*.json` trägt `adapter_revision=G81R5`. Bei Abbruch auch den letzten Einzelbericht behalten. Nach einem Speicherstopp oder bei Auffälligkeiten keine weitere Last.

**Aktiv** ist der erweiterte Bildtransport im Studio-Ordnerbetrieb. Beim Umschreiben einer Anfrage mit 400 Nachrichten und 32 MiB Bilddaten sank der zusätzliche Python-Speicher im lokalen Adaptertest von rund 129 auf 2 MiB. Das kleine Bild der Serie löst diesen Pfad nicht aus. Alle 374 nativen G81-Dateien sind bytegleich. 652 Windows-Tests und 33 Pakettests bestanden. Das ZIP mit 487 Dateien ist unabhängig reproduziert.

**Prioritäten für die Fortsetzung.** [Wörterbuch und adaptive Verifikation](integrations/stock-studio/lab86/copy/VIEWS.md) sind CPU-Versuche im Repository. Den kompakten Index mit echtem Tokenizer, striktem Hostbudget, Wartezeiten bei Sampling und vollständiger Rücknahme prüfen. [Nano-Shortlist.cmd](integrations/stock-studio/lab86/README.md) ist ein isolierter Versuch nach unauffälliger Serie und bei entladenen Modellen. Die [Qwen4-Prüfung](integrations/stock-studio/lab86/qwen/README.md) zeigt eine späte F16-Anforderung im neuen Upstream-Pfad. Keine davon abgeleitete Standardumschaltung.

**Ziel** sind 2.500–3.000 t/s Prefill und 100–130 t/s Decode auf Windows 11 / gfx1151 bei der kalten Bildanfrage mit 130.000 frischen Eingabepositionen und Werkzeugen. Nachweis weiterhin offen. StrictVRAM aktiv, kein SSD-Streaming. Flash Next bleibt wegen des ungeklärten G64-Systemstillstands bis zum Abhilfenachweis gesperrt. Nur Offline-Inventur. Der Standardmotor bleibt bei G81, bis vergleichbare Gerätedaten oder ein konkreter Korrektheitsfehler vorliegen.

### Ausgangsstand G81R4

**27.12.2026 · [G81R4](integrations/stock-studio/G81R4.md)** war das vorherige portable Windows-Testpaket für Nano 95B UD-Q4_K_XL. [Endgültiges Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578/artifacts/18004240098) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Teststatus](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Weitere Funde](integrations/stock-studio/lab85/upstream.md)

**Zuerst den Feldstand klären.** Eine vollständige G81R2-, G81R3- oder G81R4-Serie ab `integrations/stock-studio` mit `python3 -I -B lab85/suffix85.py SERIE.json` auswerten. Sonst G81R3 separat behalten, G81R4 frisch entpacken und alle sieben Ordner samt Manifesten zusammen lassen. Andere Modelle entladen, laufende Server schließen, `Adapter/Nano-Serie.cmd` starten, mit `ja` bestätigen und den ersten Nano-Teil auswählen. Der Sammelbericht `Adapter/Nano-G81-Serie-*.json` trägt `adapter_revision=G81R4`. Bei Abbruch auch den letzten Einzelbericht behalten. Bei Speicherstopp oder auffälligem System keine weitere Last starten.

**Aktiv** sind die Zuordnung trotz einer zusätzlichen Steuerzeichenprobe von Studio, der schnelle HTTPX-Abgleich und strengere Kontrollen vor dem Senden und bei Prozessende. SSE2, segmentierte Bildübertragung, BF16-Projektor, Werkzeugfunktionen und native G81-Optimierungen bleiben erhalten. Alle 374 nativen Dateien sind bytegleich. 636 Windows-Tests und 32 Pakettests bestanden. Das ZIP mit 484 Dateien wurde unabhängig reproduziert.

**Labor 85** vergleicht [drei Prefill-Varianten](integrations/stock-studio/lab85/README.md) mit unterschiedlichen dichten Eingabezeilen. Erst nach unauffälliger Serie und mit entladenen Modellen optional `Adapter/Nano-Register.cmd`. Der frühere Integrationslauf 52177394610 mit periodischen Testzeilen ist überholt. Die andere [geführte Auswahl](integrations/stock-studio/lab85/guide/README.md) ist ein CPU-Versuch im Repo. Der Drafter und das Wörterbuch laufen weiter nach G81.

**Ziel und Grenzen.** 2.500–3.000 t/s Prefill und 100–130 t/s Decode auf Windows 11 / gfx1151 beziehen sich auf die erste kalte Bildanfrage mit 130.000 frischen Eingabepositionen und Werkzeugen. Der Nachweis steht aus. StrictVRAM bleibt aktiv, SSD-Streaming aus und Flash Next nach dem G64-Systemstillstand bis zur nachgewiesenen Ursachenbehebung gesperrt. Nur Offline-Inventur. Kein Wechsel der Standardengine ohne konkreten Korrektheitsfehler oder vergleichbare Gerätedaten.

### Ausgangsstand G81R3

**27.12.2026 · [G81R3](integrations/stock-studio/G81R3.md)** war das vorherige portable Windows-Testpaket für Nano 95B UD-Q4_K_XL. [Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295/artifacts/18000670976) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Teststatus](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bauanleitung](integrations/stock-studio/BUILD.md) · [Neue Funde](integrations/stock-studio/lab84/upstream.md)

**Zuerst den Feldstand klären.** Eine vollständige G81R2- oder G81R3-Serie ab `integrations/stock-studio` mit `python3 -I -B lab84/screen84.py SERIE.json` auswerten. Sonst G81R2 separat erhalten, G81R3 frisch entpacken und alle sechs Ordner zusammen lassen. Andere Modelle entladen, laufende Server schließen, `Adapter/Nano-Serie.cmd` starten, `ja` bestätigen und den ersten Nano-Teil auswählen. Der Sammelbericht `Adapter/Nano-G81-Serie-*.json` trägt `adapter_revision=G81R3`. Auch bei Abbruch aufheben. Bei Speicherstopp oder auffälligem System keine weitere Last starten.

**Aktiv** ist die SSE2-Prüfung großer Studio-Bildanfragen. Das kleine Bild der Serie löst sie nicht aus. Alle 374 nativen G81-Dateien sind bytegleich. 609 Windows-Tests und 26 Pakettests bestanden. Für 2.500 bis 3.000 t/s Prefill und 100 bis 130 t/s Decode auf der Radeon 8060S zählt die erste kalte Bildanfrage mit 130.000 frischen Eingabepositionen und Werkzeugen. Weiterhin kein Nachweis auf der Zielhardware.

**Labor 84** enthält den [optionalen Prefill-Vergleich](integrations/stock-studio/lab84/README.md) für gefilterte Pässe, auch ohne Überläufe. `Adapter/Nano-Reuse.cmd` erst nach unauffälliger Serie und mit entladenen Modellen ausführen. Die [geführte Auswahl und die zusätzliche MTP-Variante](integrations/stock-studio/lab84/guide/README.md) sind CPU-Versuche im Repo. Der Werkzeugkatalog begrenzt die Verkettung. Gerätelauf, Rücknahme und Modellqualität stehen aus.

**StrictVRAM bleibt aktiv, SSD-Streaming aus und Flash Next gesperrt.** Nur die Offline-Inventur verwenden. G64-Systemstillstand ungeklärt. Keine neue Standardengine ohne konkreten Korrektheitsfehler oder vergleichbare Gerätedaten.

### Ausgangsstand G81R2

**27.12.2026 · [G81R2](integrations/stock-studio/G81R2.md)** war der vorherige portable Windows-Teststand für Nano 95B Q4_K_XL. [Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271/artifacts/17998819151) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Status](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Bau](integrations/stock-studio/BUILD.md).

**Einstieg.** G81R1 vollständig getrennt aufheben. Das G81R2-ZIP frisch entpacken und alle fünf Ordner zusammen lassen. Andere Modelle entladen, laufende Server schließen, `Adapter/Nano-Serie.cmd` starten, `ja` bestätigen und den ersten Nano-Teil auswählen. Der Sammelbericht `Adapter/Nano-G81-Serie-*.json` trägt `adapter_revision=G81R2`. Auch bei einem Abbruch aufheben. Bei Speicherstopp oder Systemauffälligkeiten keine weiteren Lastversuche.

**Stand der Optimierung.** Der [Adapter](https://github.com/Griggelor/OwnGufo/commit/1de482aad87feeff56039cfac241ea41778b9bfd) verschärft die Speicherprüfung und erfasst die Kosten der tatsächlich angenommenen Präfixe. Alle 374 nativen Dateien sind gegenüber G81R1 bytegleich. Keine neue Modellmessung auf der 8060S. Für 2.500 bis 3.000 t/s Prefill und 100 bis 130 t/s Decode zählt nur die kalte Bildanfrage mit 130.000 frischen Eingabepositionen. `cold_image_sample`, `time_budget81`, `verification_profile[].prefix83`, `filter80` und `q8_dispatch80` auswerten. [caps.py](integrations/stock-studio/lab83/caps.py) prüft Verkürzungsgrenzen aus der Serie ohne Modellstart.

**Labor 83** enthält zwei [separate Windows-GPU-Programme](integrations/stock-studio/lab83/README.md). Erst nach fehlerfreier Serie und mit entladenen Modellen bei geeigneten Greedy-Übergängen `Nano-MTP.cmd` oder bei Überläufen `Nano-Prefill.cmd` und `Nano-Kompakt.cmd` verwenden. Die Programme laufen nie automatisch. [Vergleichsprojekte und KV8](integrations/stock-studio/lab83/upstream.md) sowie die [AVX2-Vorprüfung](integrations/stock-studio/lab83/lookup83.md) liefern zusätzliche Entscheidungsgrundlagen.

**StrictVRAM bleibt aktiv, SSD-Streaming aus und Flash Next gesperrt.** Nur `Adapter/Flash-Plan.cmd` für die Offline-Inventur verwenden. Der Systemstillstand G64 ist ungeklärt.

### Ausgangsstand G81R1

**27.12.2026 · [G81R1](integrations/stock-studio/G81R1.md)** war der vorige Teststand für Nano auf Windows und Radeon 8060S. [Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288/artifacts/17994362121) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Externe Funde](integrations/stock-studio/lab81r1/upstream.md)

**Zuerst den Feldversuch auswerten.** G81 als Rückweg getrennt aufheben, G81R1 frisch entpacken und andere Modelle entladen. `Adapter/Nano-Serie.cmd` mit `ja` bestätigen und den ersten Nano-Teil auswählen. Der Sammelbericht heißt weiter `Nano-G81-Serie-*.json`. Auf `adapter_revision=G81R1` achten. Bei Abbruch auch den letzten Einzelbericht prüfen. Die Zielraten sind für 130.000 frische Eingabepositionen mit Vision weiterhin offen.

G81R1 enthält die native G81-EXE unverändert. **Labor 82 ist keine neue Servergeneration.** Bei Bedarf nach einer unauffälligen Serie und entladenem Modell den isolierten Test `Adapter/Nano-Prefill.cmd` starten. Ein Überlauf im Labor beweist kein Problem im Feld. Die frühere G81-Abnahme und den großen Engine-Build nicht ohne Quelländerung wiederholen.

**StrictVRAM und die Flash-Next-Sperre bleiben aktiv.** Nur die Offline-Inventur über `Adapter/Flash-Plan.cmd` verwenden. Der G64-Stillstand ist weiter ungeklärt.

### Ausgangsstand G81

**27.12.2026 · [G81](integrations/stock-studio/G81.md)** war der vorherige Teststand für Nano auf der Radeon 8060S mit 96 GiB dediziertem Speicher. [Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261/artifacts/17989408493) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Prüfstatus](integrations/stock-studio/STATUS.md) · [Nächste Schritte](integrations/stock-studio/ROADMAP.md) · [Quellvergleiche](integrations/stock-studio/lab81/upstream.md). Der [native Build](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919) reduziert Arbeit bei der geführten Tokenwahl, beim Übergang zur Verifikation und im Wörterbuch. Der [Adapter](https://github.com/Griggelor/OwnGufo/commit/1a47ad40389be0f6fa74128a3d915e2dbd33e436) zeigt die tatsächlich gewählten Wege, das verbleibende Zeitbudget und zusätzliche Windows-Zähler. Der Nachweis auf der Zielhardware steht aus.

**Erste Geräteprüfung.** G80R2 als Rückweg behalten. G81 frisch entpacken und andere Modelle entladen. `Adapter/Nano-Serie.cmd` starten, `ja` bestätigen und den ersten Nano-Teil auswählen. `Nano-G81-Serie-*.json` auswerten, bei Abbruch zusätzlich den jüngsten Einzelbericht. Für die Leistung zählt die korrekte kalte Bildanfrage mit 130.000 frischen Eingabepositionen. Nur bei passenden Baumrunden den zusätzlichen Textvergleich `Nano-Host.cmd` wählen. Vor weiteren nativen Änderungen [Befunde und Grenzen](integrations/stock-studio/lab81/README.md) prüfen.

**StrictVRAM und die Flash-Next-Sperre beibehalten.** Der G64-Stillstand ist ungeklärt. Nur `Adapter/Flash-Plan.cmd` mit dem ersten von vier Teilen verwenden. `Flash-G81-*.json` beschreibt Teilsummen je Ladephase und Drafter. Keine direkte Ausführung über `gufo.exe`.

### Ausgangsstand G80R2

**27.12.2026 · [G80R2](integrations/stock-studio/G80R2.md)** ist der vorangegangene Teststand für Nano auf der Radeon 8060S. [Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326/artifacts/17984425673) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Abnahme](integrations/stock-studio/STATUS.md) · [Nächste Schritte](integrations/stock-studio/ROADMAP.md) · [Labor](integrations/stock-studio/lab80/R2.md). Der [Adapter](https://github.com/Griggelor/OwnGufo/commit/de52b36b9b7d17c53b56ae1cd6b088600d4cbf37) verbessert große Bildanfragen, schützt auch bei teilweise fehlerhaften Windows-Zählern und erweitert die Offline-Rechnung für Flash Next. [G80R1](integrations/stock-studio/G80R1.md) bleibt die Vergleichsbasis für den Adapter. Native G80-Engine und HIP bleiben unverändert.

**Erste Geräteprüfung** in einem frischen Verzeichnis mit `Adapter/Nano-Serie.cmd`. Andere Modelle entladen, `ja` bestätigen und den ersten Nano-Teil wählen. `Nano-G80-Serie-*.json` enthält `adapter_revision=G80R2`. Bei Abbruch zusätzlich den jüngsten Einzelbericht prüfen. Vollständige G80- oder G80R1-Serie zuerst auswerten, kein Doppeltest der unveränderten Engine. G79 bleibt der native Vergleich.

**Flash Next nach dem G64-Systemstillstand weiter gesperrt lassen.** Einzig `Adapter/Flash-Plan.cmd` für die Offline-Analyse mit der ersten von vier Dateien verwenden. Der Bericht `Flash-G80-*.json` kann DFlash2 und MTP getrennt zeigen. Keine Freigabe und kein direkter Start von `gufo.exe`. StrictVRAM beibehalten.

**Für die Entwicklung** zuerst `cold_image_sample`, `verification_profile`, `filter80` und `q8_dispatch80` auswerten. Im neuen CPU-Versuch sinkt die Zahl simulierter Übergaben im gemischten Fall um 42,2 % bei gleich vielen Köpfen. Der Versuch gilt nur für die ersten drei Greedy-Schritte und ist nicht im Paket aktiviert. Vor der Übernahme Speicherzustand, Rücksetzung, Stoppmenge und messbaren Zeitanteil auf gfx1151 prüfen.

### Ausgangsstand G80

**27.12.2026 · [G80](integrations/stock-studio/G80.md)** war der erste vollständige G80-Teststand für Nano auf der Radeon 8060S. [Geprüftes Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52116511470/artifacts/17979261441) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Status](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Build](integrations/stock-studio/BUILD.md). Die gebundene Engine heißt **OwnGufo-G80-4da5cd87**. Relevante Quellen sind das [kumulative Overlay](integrations/stock-studio/native80/apply.py), die [Bindung](integrations/stock-studio/engine67.json) und der [Adapter](integrations/stock-studio/bridge.py).

**Test des ursprünglichen G80 auf der 8060S** ist eine einzige Serie. G79 getrennt aufheben, G80 vollständig in einen frischen Ordner entpacken und andere Modelle entladen. `Adapter/Nano-Serie.cmd` öffnen, `ja` bestätigen und den ersten Nano-GGUF-Teil wählen. `Nano-G80-Serie-*.json` auswerten, bei Abbruch zusätzlich den jüngsten Einzelbericht. Das Paket enthält keine Gewichte. Studio bleibt unverändert. Flash Next bleibt im Adapter gesperrt.

G80 bündelt Wartepunkte im langen Prefill und trennt die Q8-Kernel für Addition und Schreiben. Die [Laborbefunde](integrations/stock-studio/lab80/README.md) und die Windows-Prüfung bestätigen noch keine Laufzeit auf dem Zielgerät. **Vorrang für neue Arbeit** hat die Auswertung einer echten Serie. Bei Bedarf anschließend einen Effekt mit `Nano-Q8.cmd` oder `Nano-Filter.cmd` getrennt untersuchen. Die nächste Planerkalibrierung braucht vergleichbare Messungen. Der Index bleibt vorerst in FP16. BF16-Projektor und StrictVRAM bleiben aktiv.

### Referenz G79

**27.12.2026 · [G79](integrations/stock-studio/G79.md)** bleibt der Rückweg für Nano auf der Radeon 8060S. **[Geprüftes Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52098354360/artifacts/17971967327)** · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Status](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md) · [Build](integrations/stock-studio/BUILD.md). Die gebundene Engine heißt **OwnGufo-G79-4da5cd87**. Grundlage sind der [native Einstieg](integrations/stock-studio/native79/apply.py), die [damalige Bindung](https://github.com/Griggelor/OwnGufo/blob/0b51ab44cba40d13c11902e9714f3247517279ab/integrations/stock-studio/engine67.json) und der [G79-Adapter](https://github.com/Griggelor/OwnGufo/blob/0b51ab44cba40d13c11902e9714f3247517279ab/integrations/stock-studio/bridge.py). Der historische Fork allein ergibt eine andere Engine.

**Für eine G79-Referenzmessung** die vollständige Nano-Serie verwenden. Das gesamte ZIP frisch entpacken, andere Modelle entladen, `Adapter/Nano-Serie.cmd` öffnen, mit `ja` bestätigen und den ersten Nano-Teil auswählen. Danach `Nano-G79-Serie-*.json` auswerten. Bei frühem Ende den letzten Einzelbericht mitnehmen. G73 separat halten. Flash Next bleibt nach dem früheren Stillstand im Adapter gesperrt. Die Datei `Flash-Plan.cmd` dient der Offline-Prüfung.

G79 ergänzt das Überspringen unnötiger Indexbewertungen, kleinere Kacheln beim Decode, direkte Tokenübergabe an die Verifikation und getrennte Messungen der MTP-Runden. Die HIP-Gegenprobe, der Abbruchtest und die 65.536-Grenze sind optional. FP16 bleibt aktiv. [Herkunft der Änderungen](integrations/stock-studio/NANO_OPTIMIERUNG_2026-12-27.md) und [offene Hardwarefragen](integrations/stock-studio/STATUS.md) vor einer weiteren Änderung des Planers, Speichers oder Compilers lesen.

### Frühere Referenz G73

**26./27.12.2026 · [G73](integrations/stock-studio/G73.md)** bleibt der vorige Teststand für Nano auf der Radeon 8060S. [Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52023191706/artifacts/17941527464) · [Prüfsummen und Rückweg](integrations/stock-studio/PORTABLE.md) · [Prüfergebnisse](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md). Die gebundene Engine heißt **OwnGufo-G73-4da5cd87**. Relevante Quellen sind der [native G73-Einstieg](integrations/stock-studio/native73/apply.py) auf [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) und der [Studio-Adapter](integrations/stock-studio/bridge.py). Der historische Quellbaum in diesem Fork allein ergibt eine andere Engine.

**Für eine G73-Referenzmessung** beide Ordner frisch entpacken, andere Modelle entladen und `Adapter/Nano-Serie.cmd` öffnen. Einmal mit `ja` bestätigen und den ersten Teil des Nano-GGUF auswählen. Nach Erfolg den Bericht `Nano-G73-Serie-*.json` auswerten. Bei Abbruch zusätzlich den jüngsten Einzelbericht prüfen. Der Kurztest ist bereits die erste Stufe der Serie. Nur bei Erfolg und Bedarf danach `Nano-Wechsel.cmd` für den Dialogwechsel starten. G72 getrennt als Rückweg behalten. **Flash Next bleibt gesperrt**, nur `Flash-Plan.cmd` ohne GPU verwenden.

Die Arbeiten G73 bis G78 bündeln die Speicherprüfung von Gufo #2619, die Wiederverwendung des MTP-Arbeitsbereichs, begrenzte Windows-Yields, schnellere exakte Wörterbuchsuche, adaptive Vorschlagslänge und eine getrennte Messung von Prefill, Verifikation und Cache. [G73](integrations/stock-studio/G73.md) beschreibt den Übertrag aus Crucible, die Nachweise und Grenzen. Die Windows-Paketprüfung verwendet keine Modellgewichte. Das 130k-Leistungsziel mit Bild und die physische Speicherbelegung stehen zur Messung aus.

### Bisherige Stände

**26.12.2026 · [G72](integrations/stock-studio/G72.md)** bleibt als Rückweg für Nano auf der 8060S verfügbar. [Geprüftes Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437/artifacts/17936190825) · [Prüflauf](https://github.com/Griggelor/OwnGufo/actions/runs/52008645437) · [Prüfsummen](integrations/stock-studio/PORTABLE.md) · [Status](integrations/stock-studio/STATUS.md) · [Roadmap](integrations/stock-studio/ROADMAP.md). Die gebundene Engine heißt **OwnGufo-G72-9f626137**. Studio unverändert lassen. Zuerst beide Ordner frisch entpacken, andere Modelle entladen und `Adapter/Nano-Plus.cmd` mit dem ersten Teil des Nano-GGUF starten. G71 getrennt als Rückfallversion behalten. Ohne bestandenen Kurz- und Alltagstest keine lange Last. Flash Next nur über den Offline-Plan. Diese Runde umfasst 246 bestandene Windows-Tests. Der Nachweis von GPU-Residenz, Leistung und Antwortqualität auf der Zielhardware steht aus.

**26.12.2026 · [G71](integrations/stock-studio/G71.md)** verwendet Gufo 3eeeacf6 mit Zählung der laufenden Sitzung und des Kontextwachstums. G71 bindet die HIP-DLL aus ROCm 10.2.0 an den Adapter, nutzt den Compiler 10.1.0, kontrolliert gepinnte Hostpuffer und begrenzt den Cache anhand des aktuellen Windows-Commits. Die [Roadmap](integrations/stock-studio/ROADMAP.md), [Prüfergebnisse](integrations/stock-studio/STATUS.md) und [verifizierten Pakete](integrations/stock-studio/PORTABLE.md) sind maßgeblich. Eine G71-Adapterkennung mit G70-Engine stammt aus der Kompatibilitätsprüfung. Für die neuen Feldtests wird die passende G71-Engine benötigt. **[Geprüftes G71-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846/artifacts/17928908792)** mit [Windows-Prüflauf](https://github.com/Griggelor/OwnGufo/actions/runs/51993603846) und 187 bestandenen Tests. Für die Abnahme zuerst `Adapter/Nano-Plus.cmd` starten. Die tatsächliche Leistung auf der 8060S steht aus.

**Rückweg · [G70](integrations/stock-studio/G70.md)** führt die native Nano-Prüfung für Hauptmodell, MTP und Uploadpuffer zusammen. [Geprüfte Pakete](integrations/stock-studio/PORTABLE.md) und [Stand](integrations/stock-studio/STATUS.md) zuerst lesen. [Verifiziertes G70-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51920018410/artifacts/17900538460) mit 138 Windows-Tests und 21 Pakettests verfügbar. Der G70-Kurztest benötigt das passende native G70-Paket. Zuerst über `Adapter/Nano-Test.cmd` den ersten Nano-Teil auswählen und den lokalen JSON-Bericht prüfen. Für Flash ausschließlich `Adapter/Flash-Plan.cmd` ohne GPU verwenden. Die 8060S-Abnahme steht aus.

**Rückweg · [G69](integrations/stock-studio/G69.md) für Nano.** [Windows-Vollpaket](https://github.com/Griggelor/OwnGufo/actions/runs/51866650360/artifacts/17880416396) verifiziert. [Stand und Nachweise](integrations/stock-studio/STATUS.md) und [verifizierte Pakete](integrations/stock-studio/PORTABLE.md) zuerst prüfen. G69 ergänzt die [G67/G68-Speicherarbeit](integrations/stock-studio/G67.md) um Gufo #2560, eine optionale Qwen4-MTP-Prüfung und Auswertung von Fehlern im Antwortstream. Studio verwendet den Ordner `Adapter`, daneben liegt der vollständige `gufo`-Ordner. Kein manuelles Queue-Limit. Nur die passend gebundene native Engine aktiviert den strikten Nano-Pfad. Keine neue Modellmessung auf der 8060S. Letzte schnelle Feldreferenz bleibt [G65 mit 0.44](integrations/stock-studio/FIELD65.md).

**Flash Next mit Gufo auf dem betroffenen Rechner weiter pausieren.** Der [Stillstand mit G64](integrations/stock-studio/FIELD64.md#7-flash-next-systemstillstand) folgte auf vier erfolgreiche Chats und zwei Warnungen unter Host-Speicherdruck. Ab G67 sperren beide Starter den Modellstart auch mit dem alten Freigabeschalter. Die Offline-Analyse bleibt möglich. Ein direkter Aufruf der fremden Engine umgeht diese Sperre. Für Flash Next bleibt Rulith mit EXL3 der Rückweg.

**Vergleichsbasis.** Der [G64-Feldtest](integrations/stock-studio/FIELD64.md) bestätigt residente Nano-Hauptgewichte und sechs reguläre Antworten in zwei kurzen Läufen. Das frühere native Paket mit eigener Engine `9886d5d1` ist weiter verfügbar. Sein Eingriff in die Speicherentscheidung, seine vorbereiteten Token-IDs und seine eigene Geschwindigkeitszeile sind kein Bestandteil der Original-Engine. Im neuen Paket den tatsächlich gewählten Pfad prüfen.

1. [Status und offene Nachweise](integrations/stock-studio/STATUS.md) sowie [aktuelles Paket mit Commit und Prüfsummen](integrations/stock-studio/PORTABLE.md) lesen. Die letzten Commits und zugehörigen [Actions-Läufe](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio) prüfen. Eine ältere Paketnummer im Downloadbereich kann bedeuten, dass der neue Bau noch nicht verifiziert ist.
2. [G64 und erster erfolgreicher Studio-Lauf](integrations/stock-studio/G64.md), [Roadmap](integrations/stock-studio/ROADMAP.md) und [übertragbare Rulith-Erfahrungen](integrations/stock-studio/TRANSFER.md) lesen. Bei G71 zuerst den Bericht von `Adapter/Nano-Plus.cmd` auswerten. Nur danach die getrennten Vergleiche mit 6.001 frischen Positionen bei 8.192 und 131.072 Plätzen. Streaming und Queue-Parallelität getrennt untersuchen. Kein globaler Queue-Eingriff.
3. [Bedienung und Modellprofile](integrations/stock-studio/README.md), [Build- und Prüfverfahren](integrations/stock-studio/BUILD.md) und [AGENTS.md](AGENTS.md) verwenden. Zuerst `git status --short --branch`, `git remote -v` und `git log -5 --oneline` prüfen. Für einen frischen lokalen Checkout funktioniert `git clone --branch studio https://github.com/Griggelor/OwnGufo.git`. Bei vorhandenem Checkout Änderungen bewahren und den Arbeitszweig prüfen. Kein Zurücksetzen fremder Arbeit.

## Ziel und Grenzen

Windows x64, Ryzen AI MAX+ PRO 395, Radeon 8060S auf Strix Halo, gfx1151. Der Zielrechner hat 128 GiB gemeinsamen physischen Speicher, davon rund 96 GiB als dedizierter Grafikspeicher und 32 GiB für Windows. Die HIP-Gesamtangabe kann einen geteilten Anteil enthalten. Eine Sitzung mit lokalen Modellen. Die aktuelle Abnahme verwendet 131.072 Kontextplätze. 262.144 sind eine getrennte Ausbaustufe. Hauptfall ist NemoChonk Nano 95B A7B Preview UD-Q4_K_XL in zwei Teilen, Q8_0-MTP und BF16-Bildprojektor. Die ursprüngliche F16-Vorauswahl war inkompatibel. Die [Bedienung](integrations/stock-studio/README.md) nennt die Dateien und Samplingwerte. Angeforderte Samplingwerte, gemeldete Vorgaben und den tatsächlich ausgeführten Sampler unterscheiden.

Ziel ist ein verlässlicher lokaler Agent mit **2.500–3.000 frischen Eingabetokens/s und 100–130 Ausgabetokens/s bei derselben korrekten Bildantwort mit 130.000 frischen Positionen**. Die früheren Schwellen 2.000 und 50 bzw. 70 bleiben Zwischenziele. Die Zeit bis zur nachweislich erledigten Aufgabe zählt. Bei Werkzeugen immer den tatsächlichen Effekt zurücklesen. Präfix, Kürzungen, Bildreihenfolge, TTFT und Akzeptanz aus dem Log kontrollieren. Die frühere manuell bestätigte ausgebliebene Speicherung bei Nano konnte ohne die verlorenen Tool Calls nicht kausal zugeordnet werden. Simulation, erfolgreicher Template-Test und echter Schreibvorgang sind verschiedene Nachweise. Für Fehlerfälle ausschließlich synthetische oder isolierte Testdaten verwenden.

Nano hat Vorrang. Für Flash Next hat die Absturzdiagnose vor weiteren Leistungstests Vorrang. Qwen4 separat prüfen. Muse bleibt vorerst zurückgestellt. Der frühere Rulith-Pfad liefert Vergleichswerte und Experimente für Lookup, adaptive Draftbreiten, Verifikation, lange Präfixe und Werkzeugzuverlässigkeit. [Lemonade-Messungen](integrations/stock-studio/FIELD62.md) und [Quellenvergleich](integrations/stock-studio/STRIX62.md) sind Referenzen mit abweichenden Lasten. Archivierte Entwürfe und alte Downloadlinks sind keine Voraussetzungen.

## Architektur und Code

| Aufgabe | Stelle |
| --- | --- |
| Standard-Ordnerwahl im unveränderten Unsloth Studio | [Windows-Starter](integrations/stock-studio/host.cpp) unter dem Dateinamen `Adapter/llama-server.exe`, alternativ `Adapter/Gufo-Direct.exe` |
| Nur lokaler HTTP-Adapter, Authentifizierung, [Studio-Parameter](integrations/stock-studio/launch_args.py), Kontext, SSE und Abbruch | [bridge.py](integrations/stock-studio/bridge.py), [win_guard.py](integrations/stock-studio/win_guard.py) |
| GGUF-Profile, Drafter, Projektorauswahl | [gufo_model.py](integrations/stock-studio/gufo_model.py), [vision.py](integrations/stock-studio/vision.py) |
| Speicherpolitik ab G67 | [Vorprüfung](integrations/stock-studio/budget67.py), [Modellregeln](integrations/stock-studio/policy67.py), [native Allokation](integrations/stock-studio/native68), [G69-Erweiterung](integrations/stock-studio/native69) |
| Native G80-Änderungen | [Transformation](integrations/stock-studio/native80/apply.py), [Filter](integrations/stock-studio/native80/prefill.py), [Q8-Kernel](integrations/stock-studio/native80/epilogue.py), [A/B-Vergleich](integrations/stock-studio/trials80.py), [Planerkosten](integrations/stock-studio/metrics79.py) |
| Native G73-Änderungen | [Transformation](integrations/stock-studio/native73/apply.py), [Speicher und Prefill](integrations/stock-studio/native73/prefill.py), [Host](integrations/stock-studio/native73/host.py), [Wörterbuch](integrations/stock-studio/native73/lookup.inc), [Annahme](integrations/stock-studio/native73/draft.inc) |
| Kontrollierte Langläufe | [Text und Dialogwechsel](integrations/stock-studio/long73.py), [Bild und Werkzeug](integrations/stock-studio/agent73.py), [Cache-Auswertung](integrations/stock-studio/cache73.py), [Kapazitätspaare](integrations/stock-studio/pairs72.py) |
| Native G71-Änderungen | [Transformation](integrations/stock-studio/native71/apply.py), [Kapazität](integrations/stock-studio/native71/capacity.hpp), [Cache](integrations/stock-studio/native71/cache.hpp), [Windows](.github/workflows/windows-g71.yml) |
| Gerätemessung | [Feldsteuerung](integrations/stock-studio/probe70.py), [Auswertung](integrations/stock-studio/field70.py), [Alltagstest](integrations/stock-studio/smoke71.py), [Vergleich](integrations/stock-studio/compare71.py) |
| Mit G66 ausgelieferte Engine in `gufo/gufo.exe` | [Windows-Build](https://github.com/gufo-org/gufo/actions/runs/51769541322), [Auswahl und Speicherplan](integrations/stock-studio/adapter_config.py), [Windows-Messung](integrations/stock-studio/memory_watch.py) |
| Eigenbau als Rückweg, G64 | [Nano-Engine](src/models/nemochonk_nano/nemochonk_engine.cpp), [Platzierung](src/models/nemochonk_nano/nemochonk_residency.hpp), [Runner](src/models/nemochonk_nano/nemochonk_runner.cpp) |
| Native G64-Sonderfunktionen für Zählung und Chat-Durchsatz | [InferenceBackend](src/serving/text/inference_backend.cpp), [OpenAI-Chat](src/serving/api/openai_chat.cpp) |
| Build, Verpackung und Diagnose | [Workflows](.github/workflows), [Zusammenbau ab G67](integrations/stock-studio/assemble67.py), [Prüfprogramme](integrations/stock-studio/checks) |

Studio bleibt unverändert. Die Auswahl erfolgt über den vorhandenen benutzerdefinierten llama.cpp-Ordner. Gufo führt Modell, Scheduler, KV-Cache, Template und spekulative Dekodierung selbst aus. Der Direktstart eignet sich zum Eingrenzen. Die G63-Serie nutzte vorgebaute Engines. G64 ist der erste eigene native Windows-Bau. G65 trennt beide Komponenten. Reine Adapterupdates als geprüften Adapterordner liefern. Bei einer neuen Kombination kann das Vollpaket die Erstinstallation vereinfachen.

## Zusammenarbeit und Nachweise

- Auf Deutsch arbeiten, bei umfangreichen Aufgaben unabhängige Teilprüfungen sparsam parallelisieren. Bevorzugt GPT-6 Luna oder GPT-6.1 Terra, GPT-6.3 Astra Mittel nur für besonders anspruchsvolle unabhängige Aufgaben mit klarem Vorteil. Keine rekursive Delegation, kein Sol oder Astra High und höher. Bei fehlenden geeigneten Modellen selbst bearbeiten. Architektur, Integration und Endkontrolle beim Hauptagenten belassen.
- Fragen nach Messwerten anhand der tatsächlich abgeschlossenen Anfragen beantworten. Erfolgreicher Build, synthetische Probe, echte Geräteinferenz und korrekte Werkzeugwirkung getrennt ausweisen. Keine privaten Chats, Logs, Zugangsdaten, Modellgewichte oder persönlichen Pfade veröffentlichen.
- Nach jeder Runde in diesem Repo Befund, Entscheidung, betroffene Pfade, Tests, offene Risiken, Paketstand und nächsten Schritt nachtragen. Erprobte Varianten und Rückwege erhalten. `main` trägt nur die Wegweiser in README und AGENTS.md und dient dem Abgleich mit Gufo. Beim Synchronisieren die beiden Verweise bewahren. Native Änderungen nur auf `studio` entwickeln. Übertragbare Änderungen nach technischer Prüfung separat für Upstream vorbereiten. Keine automatische PR-Eröffnung.
