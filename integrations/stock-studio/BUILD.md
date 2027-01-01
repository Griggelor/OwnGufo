# OwnGufo für Windows x64 bauen

[Projektstart](../../START_HERE.md) · [Aktuelles Paket](PORTABLE.md) · [Feldversuch](G89.md) · [Prüfstatus](STATUS.md)

## G89 · 01.01.2027

[OwnGufo-G89-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631/artifacts/18403694332) · 152.319.922 Byte · 539 Nutzdateien und `manifest.json` · [Paketcommit 565b9bbc](https://github.com/Griggelor/OwnGufo/commit/565b9bbc0b58986ec7078bdfa460adc3a8df46c3)

SHA-256 `593e932b033eeff8540ae5a25ddaeb498057a9b6fca23b8659a3a2d375bcec01`. Das direkte GitHub-Artefakt ist laut Aufbewahrungsfrist bis zum 31.01.2027 verfügbar.

[Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/53131156572) · [Herkunft und Binärprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/53143324816) · [Windows und Paket](https://github.com/Griggelor/OwnGufo/actions/runs/53143482884) · [Linux und Hostprüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/53143482906) · [Unabhängiger Nachbau](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631)

1. Für den binärgleichen Nachbau den Paketcommit `565b9bbc0b58986ec7078bdfa460adc3a8df46c3` und dessen [engine67.json](engine67.json) verwenden. Der native Commit [91624cae](https://github.com/Griggelor/OwnGufo/commit/91624cae478bb1f3f5703268d01b4b43bd2d4777) nutzt `studio-g88.yml` und `windows-g88.yml` mit Protokoll 88. Nach G88 wendet [native89/apply.py](native89/apply.py) auf den festgelegten Quellstand fünf hashgeprüfte Änderungen an.
2. [studio-g89-digests.yml](../../.github/workflows/studio-g89-digests.yml) verifiziert beide Archive, die Herkunft und den neuen Marker. Die Engine-ZIP hat SHA-256 `5beccc7407dcbfcf6f78752166a32c7eb141b0f571c09fbe24a9d709b25a4bca`. Für `gufo.exe` gilt `a9f9da0c618567a151363486236ee015bb9694c96cd00e934a8a5340f6d0b5cb`, für die mitgelieferte HIP-Bibliothek `1742ada70fb013062b062f03d7720e7bddcf42c548388d1bb07c32f9ad5f7b16`.
3. [studio-adapter.yml](../../.github/workflows/studio-adapter.yml) baut beide Starter, prüft das vollständige Manifest und testet die frische Installation mit kleinem Suchpfad. Die Zwischennamen tragen weiterhin G88. Der [Nachbau](../../.github/workflows/studio-g89-reproduce.yml) prüft 539 Nutzdateien und den SHA-256-Wert des gesamten Windows-ZIP. Die [neue Sammlung der neun Labore](https://github.com/Griggelor/OwnGufo/actions/runs/53144898631/artifacts/18403866644) hat SHA-256 `ac18cf3b2ccf60e909bf423513eb01a06d8e16fe6c2fd67dff9cd24edce6525e`. Die Herkunft im Paketcommit bleibt unverändert.
4. Zum lokalen Nachweis an einem unveränderten, frisch entpackten Paket mit dem nachgetragenen G89-Eintrag aus [lab83/repack.py](lab83/repack.py) im Studio-Quellordner `python3 -IB lab83/repack.py /pfad/zum/entpackten/Paket` ausführen. Für die Arbeitskopie mit G89-Quellen siehe den letzten nativen Prüfschritt in [studio-host.yml](../../.github/workflows/studio-host.yml). Ein neuer Compilerlauf kann andere Binärdateien erzeugen. Die Bytegleichheit gilt für die geprüften Eingabearchive.

## G88 · 31.12.2026

[OwnGufo-G88-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647/artifacts/18358312621) · [Paketcommit 607a54d6](https://github.com/Griggelor/OwnGufo/commit/607a54d62a43579a6aa81b2cfc94e0f3c49e631b) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/53034505504) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/53035264648) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647)

**152.301.117 Byte** mit 530 geprüften Nutzdateien und `manifest.json`. SHA-256 `ebdf9e9f637c7f0bda600f3046b0cd865acd2719440325ca8992a61fdb9bf895`.

1. Für einen Bau der nativen Engine die [G88-Pipeline](../../.github/workflows/studio-g88.yml) und [Windows-Schritte](../../.github/workflows/windows-g88.yml) am Quellcommit `f23ac774ab4d8b7a09a54ebd37e7dfcc92329a93` verwenden. Auf Gufo `4da5cd873eee8af0baa9ff267770fa9ea1119518` die Folge bis G87, dann [native88/apply.py](native88/apply.py) anwenden. Die [Quellanker](native88/sources.json) kontrollieren sieben Dateien. Für die automatisierten [Hostprüfungen](../../.github/workflows/studio-host.yml) den zusammengesetzten G87-Baum an [lab98/run.py](lab98/run.py) geben. Es erstellt selbst seine veränderte Kopie.
2. [Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/53023574616) aus [Commit f23ac774](https://github.com/Griggelor/OwnGufo/commit/f23ac774ab4d8b7a09a54ebd37e7dfcc92329a93) mit [separater Herkunftsprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/53034427354). Das Engine-Archiv hat SHA-256 `fa8406bb7abb9193fb5f5e458013ddaf9e0c37e69d54715a1c1ff2e2a8a6d9fe`, `gufo.exe` hat `9f6af77a4287eb7ffa222412e54d3accfa113daa57080a8bd9c73e27efee0cb4`. Der [Paketcommit](https://github.com/Griggelor/OwnGufo/commit/607a54d62a43579a6aa81b2cfc94e0f3c49e631b) bindet auch die HIP-Bibliothek, die Kontrolle und die Labore über [engine67.json](engine67.json). Ein Neubau hat eine eigene Identität. Vor einer neuen Bindung die [Prüfung der Eingaben](../../.github/workflows/studio-g88-digests.yml) für den betreffenden Lauf wiederholen.
3. [Adapter](../../.github/workflows/studio-adapter.yml) vom Paketcommit `607a54d62a43579a6aa81b2cfc94e0f3c49e631b` verwenden. [archives.py](lab98/archives.py) holt die neun geprüften Eingaben aus dem gesicherten G87-Sammelarchiv einschließlich Labor 96. Falsche Herkunft, fehlende oder doppelte Einträge und abweichende Hashes stoppen den Bau. Der ursprüngliche Download von Labor 82 ist dafür entbehrlich.
4. [Reproduktion](../../.github/workflows/studio-g88-reproduce.yml) am Commit `ddc0d1340a77a40e871f616880acd80911249ebd` rekonstruiert das Paket aus denselben Binärbausteinen und prüft die transportierten Module. [G88-lab-inputs](https://github.com/Griggelor/OwnGufo/actions/runs/53035829647/artifacts/18359216118) enthält die neun erneut geprüften Laborarchive. SHA-256 `5db36d62b6abfc05f1adfdeb4b1c31b148a4eb2669ca83b357f9e4a84a2606a2`. Die Aufbewahrung reicht laut GitHub bis 31.03.2027. Das entpackte Paket läuft unabhängig von der Aufbewahrungsfrist der Downloads. Vor Ablauf der aktuell gebundenen Sammlung den Nachfolger erst nach gleicher Herkunftsprüfung, Einzelabgleich und erneuter Reproduktion fest eintragen.
5. Die ZIP-Prüfung funktioniert zusätzlich direkt mit einem unveränderten ausgepackten Paket. Im Studio-Quellordner `python3 -IB lab83/repack.py /pfad/zum/frischen/G88` ausführen. Erwartet wird `G88 binary reproduction PASS` mit obigem SHA-256. Vor dieser Kontrolle keine Diagnoseberichte in den Ordner schreiben. Danach mit `python3 -IB lab83/packed88.py /pfad/zum/frischen/G88` die Einrichtung der zehn Labortests und sechs defekte Kopien ohne Geräteausführung prüfen.

[Tests und Grenzen](G88.md) · [Geräteablauf](README.md)

## G87 · 31.12.2026

[OwnGufo-G87-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310/artifacts/18338369563) · [Paketcommit f17b5a2b](https://github.com/Griggelor/OwnGufo/commit/f17b5a2b36645fdfffdd810c3e04b49aea147e9d) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52986839112) · [Linux](https://github.com/Griggelor/OwnGufo/actions/runs/52988400848) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310)

1. [Native Pipeline](../../.github/workflows/windows-g87.yml) auf Commit `da6b427b1a2edaf914718b5d339f3f2665e8b6fd` mit Upstream `4da5cd873eee8af0baa9ff267770fa9ea1119518`. Nach allen G86-Schritten folgen die drei Dateien in [native87](native87) in der Reihenfolge lookup, head, verify. [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52970373497) und [Kontrolle von Herkunft, HIP und EXE](https://github.com/Griggelor/OwnGufo/actions/runs/52986382123). SHA-256 von `gufo.exe` ist `7ac6af460f32e319ba5a0c01f2bebb16ec5d2e98fed66e3d19b2b962452bddd0`.
2. Der [isolierte Kopftest](../../.github/workflows/studio-head96.yml) verwendet denselben Kernelquelltext wie der Enginevergleich. [Build](https://github.com/Griggelor/OwnGufo/actions/runs/52972645359) auf Commit `8641519927431ff9b8fb4bfceed3f4ff855105be`. Die gebundene EXE hat SHA-256 `3482efc190dba2b4d9094914df8f4b0078fda40e53a1d0ad33f292e27b34227f`. [Hostprüfungen samt Rust](lab96/README.md).
3. [Adapter](../../.github/workflows/studio-adapter.yml) am Paketcommit `f17b5a2b36645fdfffdd810c3e04b49aea147e9d` bauen. [engine67.json](engine67.json) bindet Engine, HIP-Kontrolle und die neun Labore. Die [unabhängige Reproduktion](../../.github/workflows/studio-g87-reproduce.yml) baut aus diesen Eingaben und dem Adapter das ZIP erneut. [repack.py](lab83/repack.py) kann an einem frisch entpackten, unveränderten Paket die gleiche Bytefolge prüfen.
4. Das ursprüngliche Laborarchiv 82 läuft am 03.01.2027 ab. [G87-lab-inputs](https://github.com/Griggelor/OwnGufo/actions/runs/52988460310/artifacts/18340026236) bewahrt die neun geprüften Laborarchive bis 2027-03-31 auf. SHA-256 des Sammelarchivs `cad3a6a0dd9648b4dc9609da3454c40a71361b03ad57d57071555c057e417e96`. Für einen späteren Neuaufbau nach Verfall der Einzelartefakte die Herkunft des Sammelarchivs am Reproduktionslauf prüfen, die inneren Dateien mit den neun `lab*_zip_sha256` des Paketcommits abgleichen und anschließend die bestehenden EXE-Prüfungen verwenden. Die aktuellen Workflows laden weiterhin die ursprünglichen IDs. Der Betrieb des fertigen Pakets benötigt keine GitHub-Artefakte.

## G86 · 31.12.2026

[OwnGufo-G86-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250/artifacts/18292061218) · [Paketcommit 88faed85](https://github.com/Griggelor/OwnGufo/commit/88faed85ed95ad1050b46e87cf4f10951a2841dd) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52872025309) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52873519250)

1. [Native Pipeline](../../.github/workflows/windows-g86.yml) am Commit 87d16e6b12ab5ba797f5f66950583ea7da5f8336 auf Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518. Die vorhandene Folge bis einschließlich G85 beibehalten. Die G86-Overlays in der Reihenfolge lookup, mtp und verify anwenden. Die Kandidatenprüfung erwartet ausdrücklich den bereits geänderten Suchcode. [Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52863192239).
2. [Artefaktprüfung](../../.github/workflows/studio-g86-digests.yml) vergleicht Herkunft, Archivhash, HIP und EXE-Marker. Engine SHA-256 `a9aac5f463dca0576e224249734a2e5b4975801861315494a7648b67c02b7da9`. Der Pin in [engine67.json](engine67.json) bindet auch die vorhandenen Labore und die Kontrolllaufzeit. Das früheste Ablaufdatum betrifft lab82 am 03.01.2027. Vor einem späteren Neuaufbau dessen Verfügbarkeit prüfen. Das vollständige G86-Paket enthält das gebundene Programm bereits.
3. [Hostprüfungen](lab95/README.md) auf einem G85-Quellbaum. Der [Adapter-Workflow](../../.github/workflows/studio-adapter.yml) auf Commit 88faed85ed95ad1050b46e87cf4f10951a2841dd erstellt beide Starter und prüft das neu entpackte Windows-Paket.
4. [Reproduktion](../../.github/workflows/studio-g86-reproduce.yml) bezieht Adapter, Engine, Referenz, Labore und Vergleichs-ZIP getrennt. Das rekonstruierte ZIP muss denselben SHA-256 erreichen. Aus dem entpackten Vollpaket ist die Hülle auch nach Ablauf der einzelnen CI-Eingaben mit `python3 -IB lab83/repack.py /pfad/zum/frischen/G86` prüfbar. Vorher kein Modell und keine Diagnose starten, damit keine zusätzlichen Dateien entstehen.

**SHA-256** `deccbdc43dcc507c4b61f3ed139d8df5094a2b6e2908262d8c7f2ffc14b1d011`

## G85 · 30.12.2026

[OwnGufo-G85-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031/artifacts/18276278800) · [Paketcommit 8d15ecd0](https://github.com/Griggelor/OwnGufo/commit/8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d) · [Windows-Prüfungen](https://github.com/Griggelor/OwnGufo/actions/runs/52835410625) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52836797031)

1. Für die native Engine den Stand 5e658f51749f337d750a2de4f11e1be66f244a65 verwenden. [Windows-Workflow](../../.github/workflows/windows-g85.yml) setzt auf Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518 auf. Nach den bisherigen Overlays bis einschließlich native84 folgen native85/decode.py und native85/qwen.py. Beide prüfen die Eingabe-Hashes. Keine System-DLL austauschen.
2. [Native CI](https://github.com/Griggelor/OwnGufo/actions/runs/52823775134) und [Pin-Prüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52834153502) binden Engine, HIP und Referenz. Bei einem Neubau neue IDs und Hashes in engine67.json übernehmen. Für das Original den Paketcommit 8d15ecd0da8ab27cc0c42eee2579aabbfd79d92d verwenden. Die dort hinterlegten Eingabeartefakte müssen noch verfügbar oder lokal archiviert sein.
3. [Adapter-Pipeline](../../.github/workflows/studio-adapter.yml) baut beide Starter, prüft Windows-Start, Ablehnungen und installierte Komponenten. Die modellspezifischen Dateien liegen in getrennten Verzeichnissen. Das ZIP enthält keine Modellgewichte.
4. [Unabhängige Montage](../../.github/workflows/studio-g85-reproduce.yml) verwendet beide Windows-Ausgaben, die Engine, die Referenz und die acht Labore. Das Skript prüft alle Archivpfade, Inhalte und die Windows-ZIP-Hülle. Erst nach Übereinstimmung und den isolierten Laufzeitprüfungen wird die direkte ZIP-Datei veröffentlicht. SHA-256 `904c950f56940f607dda9911a383d89b41e11f1f684d7f931859c1f6ef151cc3`.

Quelltests mit vollständig gepatchtem G84-Baum aus integrations/stock-studio ausführen. Den Baum vor diesen Tests noch nicht mit G85 verändern.

```sh
python3 -B -W error::ResourceWarning -m unittest discover
python3 -IB checks/mcp61.py
python3 -IB lab94/decode/run.py /pfad/zu/G84 --rust --sanitize
python3 -IB lab94/decode/run.py /pfad/zu/G84 --rust --timing
python3 -IB lab94/qwen/run.py /pfad/zu/G84
python3 -IB lab84/check_screen.py
python3 -IB lab85/check_suffix.py
```

## G84 · 30.12.2026

[OwnGufo-G84-StrictVRAM-Windows-x64.zip](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016/artifacts/18255084560) · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8d95393c11adcce3bb4160d562c0e4ea872995eb) · [Windows](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486) · [Host](https://github.com/Griggelor/OwnGufo/actions/runs/52787647368) · [Reproduktion](https://github.com/Griggelor/OwnGufo/actions/runs/52789167016)

[Windows-Engine](https://github.com/Griggelor/OwnGufo/actions/runs/52767964348) · [Eingangsprüfung](https://github.com/Griggelor/OwnGufo/actions/runs/52787485138) · [Exakte Paketquellen](https://github.com/Griggelor/OwnGufo/tree/8d95393c11adcce3bb4160d562c0e4ea872995eb/integrations/stock-studio) · [Unabhängige Montage](../../.github/workflows/studio-g84-reproduce.yml)

Der [Windows-Build](../../.github/workflows/windows-g84.yml) verwendet den nativen Commit 70cc64d2df29337842ace84b35b03f4db93e049b und Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518. Für eine unabhängige Prüfung zuerst den G83-Quellbaum aus dem folgenden historischen Abschnitt bis einschließlich des Qwen-Overlays herstellen. CLEAN bleibt unverändert. G84 ist eine neue, entbehrliche Kopie. Alle Befehle ab `integrations/stock-studio` mit Python 3.12+, GCC C++20 und Rust Edition 2024.

```bash
set -euo pipefail
export ASAN_OPTIONS=detect_leaks=0
python3 -IB lab93/prefill/operator84.py "$CLEAN"
python3 -IB lab93/prefill/check.py "$G83"
python3 -IB lab93/decode/run.py "$G83" --sanitize
cp -a "$G83" "$G84"
python3 -IB native84/prefill.py "$G84"
python3 -IB native84/decode.py "$G84"
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -IB checks/mcp61.py
python3 -IB lab84/check_screen.py
python3 -IB lab85/check_suffix.py
```

Die [Pins](engine67.json) beziehen sich auf die äußeren Archive. Das innere Windows-Adapter-ZIP aus dem [Adapter-Artefakt](https://github.com/Griggelor/OwnGufo/actions/runs/52787647486/artifacts/18255738976) neben engine.zip, reference.zip sowie lab82.zip, lab83.zip, lab84.zip, lab85.zip, lab86.zip, lab88.zip, lab90.zip und lab92.zip legen. BUNDLE bezeichnet das vollständige direkt entpackbare Windows-ZIP. Der Paketcommit ist für Quellen und Eingänge maßgeblich. Den nachgetragenen Eintrag aus [repack.py](lab83/repack.py) für den letzten Vergleich verwenden.

```bash
REV=8d95393c11adcce3bb4160d562c0e4ea872995eb
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py OwnGufo-Adapter-G84.zip engine.zip fresh84 rebuilt84.zip "$REV" \
  f18c7eb8328430b74dea45574e17710d8c7ebdf3acb8b6cefbebb96a0e4255d4 \
  84:70cc64d2df29337842ace84b35b03f4db93e049b
python3 -IB lab83/repack.py fresh84
runtime=fresh84/Adapter/runtime
python3 -IB lab87/qwen_wire.py "$runtime"
python3 -IB lab89/transport/check.py --runtime "$runtime" -v
python3 -IB lab89/transport/drain.py "$runtime"
python3 -IB lab85/loopback85.py "$runtime"
python3 -IB lab81/flash_fixture.py "$runtime" | cmp - lab81/flash_fixture.csv
```

Das ursprüngliche Linux-ZIP hat andere Plattformfelder und Manifest-Zeilenenden. Der Abgleich reproduziert den Windows-Container aus unabhängigen Eingängen mit denselben Regeln für diese Metadaten. Das belegt die Reproduktion aus geprüften Binäreingängen. Ein neuer Compilerlauf kann andere Binärdateien erzeugen. GitHub-Artefakte laufen ab. Neue Buildläufe erfordern aktualisierte Pins.

## G83 · 30.12.2026

[Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52740566807) · [Paketcommit](https://github.com/Griggelor/OwnGufo/tree/a0b48b1983a25134f6a4b8839adddf9166abbe40) · [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276) · [Hostlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52754873325) · [Eingangsarchive](engine67.json)

Die [Windows-Pipeline](../../.github/workflows/windows-g83.yml) verwendet den nativen Commit 1c105b4a und Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518. [Qwen92](../../.github/workflows/studio-qwen92.yml) stammt aus 73738165. Für die unabhängige Prüfung die folgenden Befehle ab `integrations/stock-studio` auf Linux mit Python 3.12+, GCC C++20 und Rust Edition 2024 ausführen. CLEAN ist der unveränderte Gufo-Checkout. R3 und G83 sind zwei neue, entbehrliche Verzeichnisse außerhalb des Projekts. Die Skripte prüfen Quellstände, können aber bei Fehlern bereits Teile geändert haben. Fehlerhafte Arbeitskopien verwerfen.

```sh
set -euo pipefail
cp -a "$CLEAN" "$R3"
for part in apply revision2 revision3; do
  python3 -B "native82/$part.py" "$R3"
done
cp -a "$R3" "$G83"
for part in memory draft sampling lookup qwen; do
  python3 -IB "native83/$part.py" "$G83"
done
python3 -IB lab92/memory/check.py "$R3"
python3 -IB lab92/lookup/run.py "$R3" --sanitize
python3 -IB lab92/qwen/check.py "$R3" --sanitize
python3 -IB lab92/draft/check.py "$G83"
python3 -IB lab92/draft/check.py "$G83" --mutate
python3 -IB lab92/sampling/check.py "$G83"
python3 -IB lab92/codegen/lds.py "$G83"
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -IB checks/mcp61.py
python3 -IB lab84/check_screen.py
python3 -IB lab85/check_suffix.py
```

Die zehn in engine67.json gebundenen äußeren Archive als `engine.zip`, `reference.zip`, `lab82.zip` bis `lab86.zip`, `lab88.zip`, `lab90.zip` und `lab92.zip` ins Arbeitsverzeichnis legen. Dazu das innere Adapter-ZIP aus dem [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52754873276). BUNDLE bezeichnet das innere vollständige Windows-ZIP. Für den binären Vergleich das nach Veröffentlichung ergänzte [Reproduktionsregister](lab83/repack.py) verwenden. Der Eingangsstand bleibt der Paketcommit. GitHub-Artefakte laufen ab. Neue Builds erfordern eigene Prüfsummen.

```sh
REV=a0b48b1983a25134f6a4b8839adddf9166abbe40
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py OwnGufo-Adapter-G83.zip engine.zip fresh83 rebuilt83.zip "$REV" \
  f020aac07f3b42df5b4cfde8d71bfe7bb7e9764738b58b1c696b27b950edae15 \
  83:1c105b4add670fcb79f24bf8dd4656eb8c3e19cb
python3 -IB lab83/repack.py fresh83
runtime=fresh83/Adapter/runtime
python3 -IB lab87/qwen_wire.py "$runtime"
python3 -IB lab89/transport/check.py --runtime "$runtime" -v
python3 -IB lab89/transport/drain.py "$runtime"
python3 -IB lab85/loopback85.py "$runtime"
python3 -IB lab81/flash_fixture.py "$runtime" | cmp - lab81/flash_fixture.csv
```

Siehe [Windows-Compilervergleich](lab92/codegen/README.md), [HIP-Test](lab92/hip/README.md) und [Geräteablauf](G83.md) für die Grenzen des Nachweises.

## G82R3 · 30.12.2026

[Windows-Paketcommit](https://github.com/Griggelor/OwnGufo/tree/8b54110b6a8db590b19751c3c6d5960623368d4f) · [Eingangsarchive](engine67.json) · [Vergleich und Tests](G82R3.md) · [Hostlauf mit Lab 91](https://github.com/Griggelor/OwnGufo/actions/runs/52702393358)

Für den Server frischen Gufo-Checkout 4da5cd873eee8af0baa9ff267770fa9ea1119518 verwenden. [Windows-Workflow](../../.github/workflows/windows-g82.yml) am nativen Commit 22b04afa, [Lab 90](../../.github/workflows/studio-gpu-lab90.yml) an e3774fe3 und [Zusammenbau](../../.github/workflows/studio-adapter.yml) an 8b54110b. Nach jedem Overlay auf Fehler prüfen. Ein später Hashfehler kann bereits bearbeitete Dateien zurücklassen. Bei einem Fehler den temporären Buildbaum verwerfen und neu beginnen. Keine Anwendung im Arbeitsbaum mit Nutzeränderungen.

Linux ab `integrations/stock-studio` mit GCC und Python 3.12 oder neuer. `CLEAN` bleibt unverändert. `R2` ist ein neuer, entbehrlicher Pfad außerhalb des Projekts. Für die neueren Gegenproben und das Reproduktionsregister den Stand nach der Auslieferung verwenden. Die Einträge in der Paketdatei bleiben an 8b54110b gebunden.

```sh
set -euo pipefail
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
cp -r "$CLEAN" "$R2"
python3 -B native82/apply.py "$R2"
python3 -B native82/revision2.py "$R2"
for probe in registration rows verify vision; do
  python3 -I -B "lab90/$probe/check.py" "$R2"
done
for mode in --stress --large --tsan; do
  python3 -I -B lab90/rows/check.py "$R2" "$mode"
done
python3 -B native82/revision3.py "$R2"
python3 -I -B lab91/npu/check.py "$CLEAN"
```

Die neun äußeren Archive aus dem Pin als `engine.zip`, `reference.zip`, `lab82.zip` bis `lab86.zip`, `lab88.zip` und `lab90.zip` nebeneinander ablegen. `adapter.zip` ist das innere Adapter-ZIP. `BUNDLE` ist das vollständige innere Windows-ZIP. Die Linux-Reproduktion prüft zusätzlich die Windows-Sortierung, ZIP-Metadaten und Manifestzeilenenden.

```sh
REV=8b54110b6a8db590b19751c3c6d5960623368d4f
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh82r3 rebuilt82r3.zip "$REV" \
  50008c9326e8cffb95c1bff94792039fa35a471bdbdd6e8a8b128c4787610682 \
  82:22b04afae6353d2609c42741333fb81ae1bbd5d1
python3 -I -B lab83/repack.py fresh82r3
runtime=fresh82r3/Adapter/runtime
python3 -I -B lab89/transport/check.py --runtime "$runtime" -v
python3 -I -B lab89/transport/drain.py "$runtime"
python3 -I -B lab87/qwen_wire.py "$runtime"
python3 -I -B lab85/loopback85.py "$runtime"
python3 -I -B lab81/flash_fixture.py "$runtime" | cmp - lab81/flash_fixture.csv
```

## G82R2 · Windows-Build und Gegenproben

[Native Quellen](https://github.com/Griggelor/OwnGufo/commit/34ac42ea67d00b620c88ee7e6a0d1dd3d5538629) · [HIP-Operator mit Verzweigung](https://github.com/Griggelor/OwnGufo/commit/e15748f3bfdb070d1795fb8c80a10546d89c157c) · [Adapter und Tests](https://github.com/Griggelor/OwnGufo/commit/43ac5a5f741bc1b706c01f8bbe3167d02489b8ce) · [Artefakte und Prüfsummen](PORTABLE.md)

Für die zusätzlichen Prüfungen in `lab89` den Stand der Dokumentation nach der Paketierung verwenden. Der Quellstand für das Paket ist separat gebunden. Der native Workflow wendet auf den unveränderten Checkout `4da5cd873eee8af0baa9ff267770fa9ea1119518` zuerst `native82/apply.py` und danach `native82/revision2.py` an. Die Reihenfolge und die Hashes der drei zusätzlichen Eingaben sind fest. Die [Windows-Kompilierung](../../.github/workflows/windows-g82.yml) und der [HIP-Build](../../.github/workflows/studio-gpu-lab88.yml) verwenden getrennte Jobs. Die auszuliefernde Laufzeit bleibt gegenüber G82R1 unverändert. Der [Adapterworkflow](../../.github/workflows/studio-adapter.yml) prüft zusätzlich Ursprung, Abschlussstatus, Artefaktkennung, Hash und ausführbare Datei der neuen Vergleichsrechnung. Der Test der Windows-Ereignisabfrage läuft nur im explizit dafür gekennzeichneten, von GitHub bereitgestellten Windows-Job.

Unter Linux ab `integrations/stock-studio`. `CLEAN` bezeichnet den unveränderten Gufo-Checkout. `BASE` und `R2` sind neue, noch nicht existierende Verzeichnisse außerhalb des Checkouts. `CRUCIBLE` bezeichnet den Quellstand e9bb8744c819bb3552bb990a9bfa42ce7c05636f. Der zusätzliche Vergleich benötigt nur die zwei im Skript gebundenen Header. Bei der CI ohne dieses Argument entfällt der Crucible-Teil. In der lokalen Umgebung unter ptrace war LeakSanitizer nicht verfügbar. Adressprüfung und UBSan liefen weiter.

```sh
set -eo pipefail
export ASAN_OPTIONS=detect_leaks=0
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -I -B lab87/qwen_backing.py "$CLEAN"
python3 -I -B lab88/layout/check_layout.py "$CLEAN"
python3 -I -B lab88/rows/check.py "$CLEAN"
python3 -I -B lab88/private/check.py "$CLEAN"
python3 -I -B lab88/flash/check.py --sanitize
python3 -I -B lab88/flash/check.py --g82 --sanitize --source "$CLEAN/src/families/qwen/qwen4exp_engine/dflash2.cpp"
python3 -I -B lab88/alias/check.py
python3 -I -B lab88/dflash/shortlist.py -v
python3 -I -B lab88/width/check.py "$CRUCIBLE"
cp -r "$CLEAN" "$BASE"
python3 -B native82/apply.py "$BASE"
cp -r "$BASE" "$R2"
python3 -B native82/revision2.py "$R2"
python3 -I -B lab88/native/check_native.py "$BASE" "$R2"
python3 -I -B lab89/overlap/check.py "$R2"
python3 -I -B lab89/npu/q8.py "$CLEAN"
python3 -I -B lab89/checkpoints/check.py
python3 -I -B lab89/nano/check.py
python3 -I -B lab89/transport/check.py -v
python3 -I -B lab89/transport/check.py --baseline -v
python3 -I -B lab89/transport/vision_rows.py
g++ -x c++ -std=c++20 -Wall -Wextra -Werror -O1 -no-pie -fsanitize=address,undefined -fno-sanitize-recover=all lab88/vram/vram88.hip -o /tmp/vram88
/tmp/vram88 --check-install
```

Zusätzlich nur auf einem Testsystem mit mindestens 7 GiB freiem RAM und entsprechendem Prozessbudget für den vollständigen CPU-Ersatzlauf `python3 -I -B lab88/vram/host_transfer.py --full`. Das Skript ersetzt HIP, verwendet die vollen Puffer und erzeugt keinen GPU-Bericht.

Für die Rekonstruktion aus [engine67.json](engine67.json) am Adaptercommit die acht unveränderten äußeren Artefakte nebeneinander als `engine.zip`, `reference.zip`, `lab82.zip` bis `lab86.zip` und `lab88.zip` ablegen. Die innere Adapterdatei heißt hier `adapter.zip`. `BUNDLE` ist das innere vollständige Windows-Archiv. Das Register für G82R2 in `lab83/repack.py` stammt aus dem Dokumentationscommit nach dem Bau.

```sh
REV=43ac5a5f741bc1b706c01f8bbe3167d02489b8ce
python3 -I -B lab89/npu/check.py engine.zip
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh82r2 rebuilt82r2.zip "$REV" \
  ee8d3dfcbd6df0374f7dbf50ca075003ef35e305f661fd64aba6d4b1aa2bd770 \
  82:34ac42ea67d00b620c88ee7e6a0d1dd3d5538629
python3 -I -B lab83/repack.py fresh82r2
runtime=fresh82r2/Adapter/runtime
python3 -I -B lab89/transport/check.py --runtime "$runtime" -v
python3 -I -B lab89/transport/drain.py "$runtime"
python3 -I -B lab81/flash_fixture.py "$runtime" | cmp - lab81/flash_fixture.csv
python3 -I -B lab81r1/loopback.py "$runtime"
python3 -I -B lab84/loopback84.py "$runtime"
python3 -I -B lab85/loopback85.py "$runtime"
python3 -I -B lab87/qwen_wire.py "$runtime"
python3 -I -B lab83/check_caps.py
python3 -I -B lab84/check_screen.py
python3 -I -B lab85/check_suffix.py
```

## G82R1 · Qwen4 und Studio-Fehlerbehandlung

[Adapter-Quellen eb91a3c2](https://github.com/Griggelor/OwnGufo/tree/eb91a3c223c985bf787fd6b4a648eab193d9e823/integrations/stock-studio) · [Windows-Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52600184420) · [Prüfsummen](PORTABLE.md)

Die native G82-Generation und alle Binär-Pins aus `engine67.json` bleiben erhalten. Der Adapter heißt G82R1. Das native Indexformat, die Dateinamen der Feldberichte und der Protokollpräfix bleiben bei G82. Zum Vergleich der Berichte zusätzlich `adapter_revision` beachten.

Die folgenden Befehle ab `integrations/stock-studio` ausführen. `CLEAN` zeigt auf Gufo 4da5cd873eee8af0baa9ff267770fa9ea1119518 vor den Overlays. Der C++-Test verwendet nur drei per SHA-256 geprüfte Quelldateien. Für die Paketprüfung die inneren Dateien `OwnGufo-Adapter-G82R1.zip` als `adapter.zip` und `OwnGufo-Windows-x64.zip` als `BUNDLE` nutzen. Daneben die ursprünglichen äußeren Artefakte `engine.zip`, `reference.zip` und `lab82.zip` bis `lab86.zip` bereitstellen. Die unten aufgeführten Ziele müssen neu sein.

```sh
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -B checks/replay82r1.py
python3 -I -B lab87/qwen_backing.py "$CLEAN"
REV=eb91a3c223c985bf787fd6b4a648eab193d9e823
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh82r1 rebuilt82r1.zip "$REV" \
  fb7983dca78a76dbe5ea95de3b62c3951b1caebc29cf48dbca624c6ee8564c49 \
  82:92cd0a8e05654b5895fe3a465603512beaec3908
python3 -I -B lab83/repack.py fresh82r1
python3 -I -B lab81/flash_fixture.py fresh82r1/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab81r1/loopback.py fresh82r1/Adapter/runtime
python3 -I -B lab84/loopback84.py fresh82r1/Adapter/runtime
python3 -I -B lab85/loopback85.py fresh82r1/Adapter/runtime
python3 -I -B lab87/qwen_wire.py fresh82r1/Adapter/runtime
```

`lab83/repack.py`, `lab87/qwen_wire.py` und `lab87/qwen_backing.py` stammen aus dem Dokumentationsstand nach dem Paketbau. Für die lokale Nachprüfung unter ptrace war bei `qwen_backing.py` die Umgebungsvariable `ASAN_OPTIONS=detect_leaks=0` nötig. ASan und UBSan liefen weiter. Die beiden ursprünglichen Feldprotokolle sind optional und können dem Replay in zeitlicher Reihenfolge als Pfade übergeben werden. Für G82 ohne R1 die damaligen Paketquellen verwenden.

## G82 · Windows-Engine und Studio-Adapter

Der [native Workflow](../../.github/workflows/studio-g82.yml) verwendet [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) und die kumulativen Änderungen bis [native82](native82/apply.py). Im [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52568490137) von [92cd0a8e](https://github.com/Griggelor/OwnGufo/commit/92cd0a8e05654b5895fe3a465603512beaec3908) wurden die Anwendung, der CLI-/Plattformtest und das Validierungsarchiv gebaut bzw. geprüft. Der Job lief in der Variante `bundle`. Die eigenständigen nativen CPU- und Rust-Suiten dieses Workflows wurden übersprungen. Die separate Adapterprüfung enthält die Python-Tests unter Windows, Linux-Quellprüfungen, die Rust-Textstarttests und die beiden Hostversuche zur Verifikation. Kein Radeon-Modelllauf auf den CI-Runnern.

Die vier Kennungen aus `WAVE82`, die ältere Markerkette und die gebundenen SHA-256-Werte werden bei der Paketbildung kontrolliert. Für G82 ein frisches `native82.index` erzeugen. Den alten G81-Index niemals übernehmen. Die getrennte 10.1-Referenz und die Versuche 82–86 bleiben unverändert. Die Nummer des ersten Laborprogramms ist unabhängig von der Engine-Generation.

### Lokale Vorprüfung

Ab `integrations/stock-studio`. `CLEAN` ist ein unveränderter Quellbaum von Gufo 4da5cd87. `OLD` ist ein Checkout des OwnGufo-Commits 09386eac. Die beiden separaten Quellstände und Schritte für das Wörterbuch stehen in [Labor 87](lab87/copy/README.md) und im [Rücknahmetest](lab87/rollback/README.md).

```sh
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -I -B lab87/pages.py "$CLEAN"
python3 -B checks/native82_test.py "$CLEAN"
python3 -I -B lab87/medium.py "$OLD/integrations/stock-studio/transport80.py"
python3 -I -B lab84/check_screen.py
python3 -I -B lab85/check_suffix.py
```

`checks/native82_test.py` prüft Quellabweichungen vor dem ersten Schreibzugriff, die vier Änderungen über G81, CRLF, den eingefrorenen Prozessplan, Grenzwerte beider Windows-Zähler mit simulierten Abfragen, die Qwen-Reserve und den Erwerb nach einer fehlgeschlagenen Allokation. Unter Prozessüberwachung war für die lokalen ASan/UBSan-Läufe `ASAN_OPTIONS=detect_leaks=0` nötig. Im Linux-CI bleibt die Standardeinstellung erhalten. Für eigene Protokolle derselben G81-Version erzeugt `python3 -I -B checks/replay82.py LOG1 LOG2` die bereinigten Ereignisse in Eingabereihenfolge. Keine Originalprotokolle einchecken.

### Vollpaket nachbauen

Im [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52579957353) die inneren Dateien `OwnGufo-Adapter-G82.zip` als `adapter.zip` und `OwnGufo-Windows-x64.zip` als `BUNDLE` verwenden. Daneben die unveränderten äußeren GitHub-Artefakte aus [engine67.json](engine67.json) unter `engine.zip`, `reference.zip` und `lab82.zip` bis `lab86.zip` ablegen. Vor dem Entpacken die Hashes prüfen. Die Zielpfade `fresh82` und `rebuilt82.zip` müssen neu sein.

```sh
REV=41587873003a7d030a7d9b4801c94ed83d7364da
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh82 rebuilt82.zip "$REV" \
  fb7983dca78a76dbe5ea95de3b62c3951b1caebc29cf48dbca624c6ee8564c49 \
  82:92cd0a8e05654b5895fe3a465603512beaec3908
python3 -I -B lab83/repack.py fresh82
python3 -I -B lab81/flash_fixture.py fresh82/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab81r1/loopback.py fresh82/Adapter/runtime
python3 -I -B lab84/loopback84.py fresh82/Adapter/runtime
python3 -I -B lab85/loopback85.py fresh82/Adapter/runtime
```

`lab83/repack.py` aus dem abschließenden Dokumentationsstand verwenden. Der Vergleich prüft das ZIP aus denselben Binärartefakten. Er belegt keinen bitidentischen Neuaufbau des HIP-Compilers aus Quellcode.

## G81R5 · Reproduktion des Windows-Vollpakets und der CPU-Versuche

[Paketquellen](https://github.com/Griggelor/OwnGufo/commit/27b956d1a042d91e177641ff0a519cff49c493a1) · [Windows-Pipeline](https://github.com/Griggelor/OwnGufo/actions/runs/52483586816) · [HIP-Pipeline](https://github.com/Griggelor/OwnGufo/actions/runs/52482967780) · [Ergänzende Versuche](https://github.com/Griggelor/OwnGufo/commit/4399d66d940a00333e083668d51015310f207aa6) · [Paket und Prüfsummen](PORTABLE.md)

Die [Adapter-Pipeline](../../.github/workflows/studio-adapter.yml) baut beide Starter und überprüft die gebundenen Archive. [Labor 86](../../.github/workflows/studio-gpu-lab86.yml) verwendet Gufo `07845ea9` mit TheRock 10.1.0, clang-cl und Ziel gfx1151. Der R5-Adapter benutzt für reale Anfragen weiterhin die festgelegte Engine von G81. Der neue Versuch benötigt den getrennten HIP-Bau `318eceeae92f4c088dacd44ab75cbd87f75d36bd`. Die frühere Labor-Hülle mit gleichförmigen Skalen ist ungeeignet.

Die folgenden Befehle ab `integrations/stock-studio` mit aktuellem `studio` einschließlich der Offline-Skripte ausführen. `CLEAN` und `NEW` bezeichnen Gufo `4da5cd873eee8af0baa9ff267770fa9ea1119518` und `07845ea9b080a8cc385db3e0661faa05cd445d28`, `QWEN` ist `c887aed93682f3b84e4b3d00aef66142ed498e41`, `VIEWS` bezeichnet [diesen PR-Stand](https://github.com/neuvoai-org/gufo/tree/99cc94f650adbfdc3a46bf5f49ddbe1de2b00158). Getestet mit LF, Python 3.12.16 und GCC 14.2 auf Linux x64. Keine Gewichte erforderlich. Bei der Überwachung dieser Umgebung scheiterte LeakSanitizer. Außerhalb dieser Einschränkung den Export weglassen.

```bash
set -eo pipefail
REV=27b956d1a042d91e177641ff0a519cff49c493a1
export ASAN_OPTIONS=detect_leaks=0
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -I -B lab84/check_screen.py
python3 -I -B lab85/check_suffix.py
python3 -I -B lab86/shortlist.py "$NEW" | cmp - lab86/cpu.txt
python3 -I -B lab86/shortlist.py "$NEW" --sanitize | cmp - lab86/cpu.txt
python3 -I -B lab86/faults.py "$NEW"
python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW" --bench
python3 -I -B lab86/copy/run.py "$CLEAN" "$NEW" --sanitize
python3 -I -B lab86/copy/views.py "$CLEAN" "$NEW" "$VIEWS"
python3 -I -B lab86/copy/views.py "$CLEAN" "$NEW" "$VIEWS" --sanitize
python3 -I -B lab86/qwen/probe.py "$CLEAN" "$QWEN"
python3 -I -B lab86/qwen/probe.py "$CLEAN" "$QWEN" --sanitize
```

`BUNDLE` ist das innere Windows-ZIP. Das innere Adapter-ZIP als `adapter.zip` verwenden. Daneben die in [engine67.json](engine67.json) angegebenen GitHub-Hüllen als `engine.zip`, `reference.zip` und `lab82.zip` bis `lab86.zip` bereitlegen. Am Paket-Commit der Windows-Pipeline orientieren. Die folgenden Kontrollen prüfen die Eingaben, Assemblierung, Reproduktion und Kommunikation der entpackten Module. `R4` ist ein getrennt entpacktes G81R4-Paket. Ohne den letzten Parameter vergleicht `history.py` den G81R5-Code mit derselben Fassung bei abgeschalteter Erweiterung.

```bash
python3 -I -B lab86/kernel_report.py lab86.zip | cmp - lab86/kernels.json
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh rebuilt.zip "$REV" \
  63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4 \
  81:07a7c55c5005ae3f83aae07803eeb4d0fea5c423
python3 -I -B lab83/repack.py fresh
python3 -I -B lab81/flash_fixture.py fresh/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab81r1/loopback.py fresh/Adapter/runtime
python3 -I -B lab84/loopback84.py fresh/Adapter/runtime
python3 -I -B lab85/loopback85.py fresh/Adapter/runtime
python3 -I -B lab86/history.py fresh/Adapter/runtime "$R4/Adapter/runtime"
```

Das direkt unter Linux erzeugte ZIP hat eine abweichende Hülle. `repack.py` stellt Sortierung, Manifest-Zeilenenden und ZIP-Erstellerkennung von Windows unabhängig wieder her. Der Vergleich betrifft die Assemblierung aus geprüften Binäreingaben. Ein zweiter Quellbau aller Windows-Binärdateien ist damit nicht belegt.

## G81R4 · Reproduktion mit zeileneindeutigen Eingaben

[Endgültige Paketquellen](https://github.com/Griggelor/OwnGufo/commit/806761f1cf87722996cb0c143ba984ad83650097) · [Paketpipeline](https://github.com/Griggelor/OwnGufo/actions/runs/52177818578) · [HIP-Quellen](https://github.com/Griggelor/OwnGufo/commit/75c976b1e7d05677f61347e1ffc87eea6e60199e) · [HIP-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52177522689) · [Weitere Offline-Prüfungen](https://github.com/Griggelor/OwnGufo/commit/1e45c0a4a6aee4ab2d36a7a38199f84e7b3e106a)

Die [Windows-Pipeline](../../.github/workflows/studio-adapter.yml) baut beide MSVC-Starter, prüft die Python-Distribution und holt die per SHA-256, Herkunft und Laufnummer festgelegten Komponenten. Die separate [HIP-Pipeline](../../.github/workflows/studio-gpu-lab85.yml) verwendet TheRock 10.1.0, ausschließlich gfx1151. Der frühere Integrationslauf 52177394610 verwendet noch die wiederholten Laborzeilen. Ausschließlich die Eingaben des endgültigen Pakets aus [engine67.json](engine67.json) verwenden.

Für die folgenden Linux-Prüfungen ab `integrations/stock-studio` den aktuellen Zweig einschließlich der Offline-Skripte verwenden. `CLEAN` ist ein unverändertes Gufo-Checkout `4da5cd873eee8af0baa9ff267770fa9ea1119518` mit LF. `BUNDLE` ist das innere Vollpaket. Neben `adapter.zip` aus dem finalen Adapter-Artefakt sechs unveränderte GitHub-Hüllen als `engine.zip`, `reference.zip`, `lab82.zip`, `lab83.zip`, `lab84.zip` und `lab85.zip` bereitstellen. `fresh` und `rebuilt.zip` müssen unbenutzte Ziele sein. Linux x64, CPython 3.12.16 mit msgpack und zstandard, GCC 14.2 und C++20. CPU-Nummer bei Bedarf anpassen. ASan und UBSan liefen ohne Leckprüfung.

```bash
set -eo pipefail
REV=806761f1cf87722996cb0c143ba984ad83650097
export ASAN_OPTIONS=detect_leaks=0
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -I -B lab84/check_screen.py
python3 -I -B lab85/check_suffix.py
taskset -c 6 python3 -I -B lab85/pair85.py
python3 -I -B lab85/held.py "$CLEAN" | cmp - lab85/dense-linux.txt
python3 -I -B lab85/held.py "$CLEAN" --sanitize | cmp - lab85/dense-linux.txt
python3 -I -B lab85/faults.py "$CLEAN" | cmp - lab85/faults-linux.txt
python3 -I -B lab85/wave85.py "$CLEAN" | cmp - lab85/wave-linux.txt
python3 -I -B lab85/guide/guide85.py "$CLEAN" --sanitize
(ulimit -c 0 && LC_ALL=C python3 -I -B lab85/guide/faults.py "$CLEAN")
python3 -I -B lab85/kernel_report.py lab85.zip | cmp - lab85/kernels.json
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh rebuilt.zip "$REV" \
  63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4 \
  81:07a7c55c5005ae3f83aae07803eeb4d0fea5c423
python3 -I -B lab81/flash_fixture.py fresh/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab83/repack.py fresh
python3 -I -B lab81r1/loopback.py fresh/Adapter/runtime
python3 -I -B lab84/loopback84.py fresh/Adapter/runtime
python3 -I -B lab85/loopback85.py fresh/Adapter/runtime
```

`repack.py` reproduziert aus dem eigenständig zusammengesetzten Baum die Windows-Sortierung, den Zeilenumbruch des Manifests und die ZIP-Erstellerkennung. Die direkte Linux-Hülle weicht ab. Die Prüfung gilt für vorliegende Binäreingaben und Kompressorversion. Die vollständige Neuerstellung von HIP und MSVC kann andere Bytes erzeugen. Für den separaten Test der ursprünglichen Studio-Methoden siehe [Unsloth-Nachweis](lab85/upstream.md).

## G81R3 · Reproduktion des Windows-Vollpakets

[Quellen des Pakets](https://github.com/Griggelor/OwnGufo/commit/dfd62c6e1b2a3f7f9fa60aa3e04aee0c53aab328) · [Ergänzende Offline-Prüfungen](https://github.com/Griggelor/OwnGufo/commit/c78acb7072aa4eb6989aacc1c80aa073c316e438) · [HIP-Bau](https://github.com/Griggelor/OwnGufo/actions/runs/52169856967) · [Paketpipeline](https://github.com/Griggelor/OwnGufo/actions/runs/52170486295)

Die aktuelle [Windows-Pipeline](../../.github/workflows/studio-adapter.yml) kompiliert den eingebetteten x64-Host mit MSVC 2022 frisch. Das exportierte Symbol `OwnGufoAscii84` ist Teil der EXE. Die Importbibliothek liegt außerhalb des Pakets. Den früheren Wiederverwendungsweg mit G64 für diesen geänderten Host nicht benutzen. Der dortige Vergleich mit `host.cpp` verlangt absichtlich Quellgleichheit. Beide Windows-Starter aus dem neuen Paket starten im Integrationstest denselben gepinnten G81-Modellserver oder das isolierte Testdouble je nach Prüfphase. Echte Gewichte werden in CI nicht geladen.

Für die folgenden Linux-Prüfungen den aktuellen `studio`-Stand einschließlich Offline-Werkzeugen verwenden. Ab `integrations/stock-studio` ausführen. `CLEAN` ist der absolute Pfad zu einem unveränderten Gufo-Checkout `4da5cd873eee8af0baa9ff267770fa9ea1119518` mit LF. `BUNDLE` ist das innere Windows-Vollpaket. Fünf unveränderte Actions-ZIPs nach [engine67.json](engine67.json) als `engine.zip`, `reference.zip`, `lab82.zip`, `lab83.zip` und `lab84.zip` nebeneinanderlegen. Das innere Adapter-ZIP heißt hier `adapter.zip`. `fresh` und `rebuilt.zip` müssen unbenutzte Ziele sein. Verwendet wurden Linux x64, Python 3.12.16 mit msgpack und zstandard, GCC 14.2 und C++20. ASan und UBSan liefen ohne Leckprüfung.

```bash
set -eo pipefail
REV=dfd62c6e1b2a3f7f9fa60aa3e04aee0c53aab328
export ASAN_OPTIONS=detect_leaks=0
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -I -B lab83/check_caps.py
python3 -I -B lab84/check_screen.py
python3 -I -B lab84/host84.py --bench
python3 -I -B lab84/reuse_budget.py
python3 -I -B lab84/reuse.py "$CLEAN" --sanitize
python3 -I -B lab84/wave84.py
python3 -I -B lab84/guide/guide84.py "$CLEAN" --sanitize
(ulimit -c 0 && LC_ALL=C python3 -I -B lab84/guide/faults.py "$CLEAN")
python3 -I -B lab84/kernel_report.py lab84.zip | cmp - lab84/kernels.json
python3 -I -B lab83/kernel_report.py lab83.zip | cmp - lab83/kernels.json
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh rebuilt.zip "$REV" \
  63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4 \
  81:07a7c55c5005ae3f83aae07803eeb4d0fea5c423
python3 -I -B lab81/flash_fixture.py fresh/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab83/repack.py fresh
python3 -I -B lab81r1/loopback.py fresh/Adapter/runtime
python3 -I -B lab84/loopback84.py fresh/Adapter/runtime
```

Der Wiederaufbau aus den geprüften Binäreingaben erfordert keine Modellgewichte. [repack.py](lab83/repack.py) prüft alle Nutzdateien und rekonstruiert Windows-Sortierung, CRLF und ZIP-Erstellerkennung. Die unveränderte Linux-Hülle hat einen anderen Hash. Die Windows-Hülle des inneren ZIPs wurde samt SHA-256 reproduziert. Ein neuer Compiler- oder Kompressorlauf kann andere Bytes liefern.

[studio-gpu-lab84.yml](../../.github/workflows/studio-gpu-lab84.yml) erzeugt und kompiliert den Einzelversuch mit TheRock 10.1.0 für gfx1151. Bei Neubau Commit, Lauf, Artefakt-ID, Digest und EXE-Hash in `engine67.json`, `labcheck84.py` und dem statischen Bericht gemeinsam prüfen und aktualisieren. Die [historische G64-Paketierung](../../.github/workflows/studio-package.yml) wird nur noch bei Änderungen an `engine64.json` oder `package.py` bzw. manuell angefordert. Das frühere G64-Archiv fehlt. Die alte Anleitung weiter unten gilt für den damaligen Quellstand. Keine Herkunftsprüfung umgehen.

## G81R2 · Reproduktion des Windows-Vollpakets

[Quellstand des Pakets](https://github.com/Griggelor/OwnGufo/commit/1de482aad87feeff56039cfac241ea41778b9bfd) · [Vorheriger HIP-Bau für Labor 83](https://github.com/Griggelor/OwnGufo/actions/runs/52166633190) · [Paketpipeline](https://github.com/Griggelor/OwnGufo/actions/runs/52166995271)

Die vier unveränderten Actions-Archive nach [engine67.json](engine67.json) in ein Arbeitsverzeichnis als `engine.zip`, `reference.zip`, `lab82.zip` und `lab83.zip` legen. Das Adapter-Artefakt einmal öffnen und sein inneres ZIP als `adapter.zip` verwenden. `BUNDLE` ist der Pfad zum inneren Vollpaket. `CLEAN` ist das unveränderte Gufo-Checkout `4da5cd873eee8af0baa9ff267770fa9ea1119518`. Die folgenden Befehle ab `integrations/stock-studio` ausführen. `fresh` und `rebuilt.zip` müssen unbenutzte Ziele sein. Für den statischen Kernelbericht werden die in [resources.py](lab80/resources.py) verwendeten Python-Pakete benötigt.

```bash
set -eo pipefail
REV=1de482aad87feeff56039cfac241ea41778b9bfd
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -B checks/native81_test.py "$CLEAN"
export ASAN_OPTIONS=detect_leaks=0
python3 -B lab83/check_source.py "$CLEAN"
g++ -std=c++20 -ffp-contract=off -Wall -Wextra -Werror -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie lab83/host83.cpp -o /tmp/mtp83
/tmp/mtp83
python3 -I -B lab83/compact.py "$CLEAN" --sanitize
python3 -I -B lab83/faults.py "$CLEAN"
python3 -I -B lab83/kv83.py
python3 -I -B lab83/check_caps.py
python3 -I -B lab83/kernel_report.py lab83.zip | cmp - lab83/kernels.json
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh rebuilt.zip "$REV" \
  63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4 \
  81:07a7c55c5005ae3f83aae07803eeb4d0fea5c423
python3 -I -B lab81/flash_fixture.py fresh/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab83/repack.py fresh
python3 -I -B lab81r1/loopback.py fresh/Adapter/runtime
```

[repack.py](lab83/repack.py) reproduziert das Windows-ZIP aus den erneut zusammengesetzten Nutzdateien mit Windows-Pfadsortierung, CRLF im Manifest und Windows-Kennung im ZIP. Python 3.12.16 lieferte hier denselben Archivhash. Unterschiedliche Kompressorversionen können andere ZIP-Bytes erzeugen.

`check_caps.py`, [caps.py](lab83/caps.py) und `repack.py` sind nachgelagerte Offline-Werkzeuge im Zweig `studio`. Für diese Aufrufe den aktuellen Dokumentationsstand verwenden. Für die isolierte AVX2-Prüfung auf einem geeigneten Host zusätzlich `python3 -B lab83/lookup83.py "$CLEAN" --sanitize` ausführen. Die Leckprüfung ist wegen des Prozessmonitors deaktiviert.

**Neue HIP-Archive erzeugen.** [studio-gpu-lab83.yml](../../.github/workflows/studio-gpu-lab83.yml) erzeugt den GPU-Code aus geprüftem Gufo-Quelltext und dem lokalen G80-Transformationsschritt. Die Windows-CI verwendet TheRock 10.1.0, gfx1151, C++20 und deaktivierte FP-Kontraktion. Die fertigen Bilder in einer eigenen Pipeline prüfen. Bei einem neuen Build Quellstand, Lauf, Artefakt-ID, beide EXE-Hashes und Archivhash neu ermitteln. Die Bindungen in `engine67.json` und `labcheck83.py` sowie den geprüften Bericht gemeinsam aktualisieren. Ein erneuter Link kann trotz identischer Gerätedaten andere EXE-Hashes ergeben. Bei abgelaufenen Artefakten nur identisch geprüfte Kopien verwenden oder neu bauen und erneut qualifizieren. Keine Prüfung entfernen.

Die nachfolgenden historischen Befehle beziehen sich jeweils auf die dort verlinkte Revision.

## G81R1 · Windows-Adapter mit separatem Operatorversuch

[Adapterrevision](https://github.com/Griggelor/OwnGufo/commit/655e4c1f7c502a6b4fa6ebf3d7388bd6fcc3f3c4) · [Native Eingabe G81](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919) · [Operator-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52154231515) · [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52155723288) · [Prüfsummen](PORTABLE.md)

Für die exakte Auslieferung die angegebene Adapterrevision verwenden. Die Berichte und Hilfsprogramme in `lab81r1` stammen aus der nachfolgenden Dokumentation. Der Ablauf im [Workflow](../../.github/workflows/studio-adapter.yml) prüft Quelle, Branch, erfolgreiche Läufe und gebundene Artefakte. Ein neuer HIP-Build braucht eine neue Prüfung der EXE, des Quellstands und der Bindung in `engine67.json` und `prefill82.py`. Eine geänderte Prüfsumme nicht blind ersetzen.

In `integrations/stock-studio` mit einem sauberen Gufo-Checkout unter `$CLEAN` wie bei G81. Für den Vergleich zeigt `$BASE` auf das Unterverzeichnis `integrations/stock-studio` aus [G81](https://github.com/Griggelor/OwnGufo/commit/93ccc5e98d62acad56df56a5c0ed3068b9b2af74). Die Befehle setzen Python 3.12 oder neuer für die Werkzeuge, G++ mit C++20 und für die Codeobjektprüfung die Module msgpack und zstandard voraus.

```bash
set -eo pipefail
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -B checks/native81_test.py "$CLEAN"
ASAN_OPTIONS=detect_leaks=0 python3 -I -B lab82/prefill.py "$CLEAN" --sanitize
python3 -I -B lab81/flash_fixture.py | cmp - lab81/flash_fixture.csv
python3 -I -B lab81/flash_fixture.py "$BASE" --g81 | cmp - lab81/flash_fixture.csv
python3 -I -B checks/wire81r1_bench.py "$BASE"
```

Zum unabhängigen Zusammenbau das innere Adapter-ZIP als `adapter.zip` verwenden. Die drei unentpackten Actions-Eingaben im gleichen Verzeichnis speichern. `engine.zip`, `reference.zip` und `lab82.zip` stammen aus den in [engine67.json](engine67.json) angegebenen Builds. `fresh` und `rebuilt.zip` müssen neue Ziele sein. `$BUNDLE` bezeichnet das innere Windows-Vollpaket. Diese Prüfungen benötigen weder Modell noch laufende GPU.

```bash
set -eo pipefail
REV=655e4c1f7c502a6b4fa6ebf3d7388bd6fcc3f3c4
python3 -I -B lab81r1/kernel_report.py lab82.zip | cmp - lab81r1/kernel-report.json
python3 -B checks/archive73.py "$BUNDLE" engine.zip "$REV"
python3 -B assemble67.py adapter.zip engine.zip fresh rebuilt.zip "$REV" \
  63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4 \
  81:07a7c55c5005ae3f83aae07803eeb4d0fea5c423
python3 -I -B lab81/flash_fixture.py fresh/Adapter/runtime | cmp - lab81/flash_fixture.csv
python3 -I -B lab81r1/loopback.py fresh/Adapter/runtime
```

Die letzte Probe verwendet Linux mit `/proc`, einen echten HTTP-Server und eine simulierte native Gegenstelle. Beim Archivvergleich die Nutzdateien byteweise und das Manifest als JSON vergleichen. ZIP-Zeitstempel und Textzeilenenden des Manifests können sich unterscheiden. Windows prüft über [installed67.py](checks/installed67.py) zusätzlich den Ladevorgang der isolierten EXE und den Abbruch vor dem GPU-Aufruf.

## G81 · Quellstand für das geprüfte Archiv

[Engine](https://github.com/Griggelor/OwnGufo/commit/07a7c55c5005ae3f83aae07803eeb4d0fea5c423) · [Windows-Build](https://github.com/Griggelor/OwnGufo/actions/runs/52136086919) · [Adapter](https://github.com/Griggelor/OwnGufo/commit/1a47ad40389be0f6fa74128a3d915e2dbd33e436) · [Paketlauf](https://github.com/Griggelor/OwnGufo/actions/runs/52144116261) · [Bindung](engine67.json) · [Labor und Gegenproben](lab81/README.md)

Für die Reproduktion des ausgelieferten Pakets die Adapterrevision aus dem Manifest auschecken. Die später ergänzten Vergleichsskripte aus `lab81` gehören zur Dokumentation. Aus `integrations/stock-studio` mit einem separaten, sauberen Checkout von [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) in `$CLEAN` arbeiten. Die [CI](../../.github/workflows/studio-checks.yml) enthält auch die Regressionen früherer Generationen.

```bash
set -e
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
python3 -B checks/native81_test.py "$CLEAN"
export ASAN_OPTIONS=detect_leaks=0
for test in lookup settle guided gap
do
  python3 -B "checks/${test}81_test.py" "$CLEAN" --sanitize
done
python3 -B lab81/prefill.py "$CLEAN"
python3 -I -B lab81/flash_fixture.py | cmp - lab81/flash_fixture.csv
python3 -B native81/apply.py "$CLEAN"
(cd "$CLEAN" && cargo test --locked -p gufo-text-launch)
```

Der letzte Python-Aufruf verändert die Arbeitskopie kumulativ. Kein älteres Overlay voranstellen. Der [native Einstieg](../../.github/workflows/studio-g81.yml) beauftragt den vollständigen [Windows-Build](../../.github/workflows/windows-g81.yml). Engine und Referenz-HIP müssen aus demselben erfolgreichen Lauf stammen. Bei einem Neubau nach Ablauf der Artefakte zuerst alle Werte in `engine67.json` neu bestimmen und die [Paketprüfung](../../.github/workflows/studio-adapter.yml) erneut durchführen. Der [isolierte Operator](../../.github/workflows/studio-gpu-lab81.yml) ist ein eigener Test ohne Einfluss auf diese Bindung.

Zur unabhängigen Kontrolle des bestehenden Pakets beide **unveränderten** nativen GitHub-Archive als `engine.zip` und `reference.zip` nebeneinander ablegen. Aus den zwei Hüllen des Adapterlaufs jeweils das innere ZIP holen. Keine DLL austauschen. Frisches Ausgabeverzeichnis wählen.

```bash
ADAPTER_COMMIT=1a47ad40389be0f6fa74128a3d915e2dbd33e436
NATIVE_COMMIT=07a7c55c5005ae3f83aae07803eeb4d0fea5c423
NATIVE_SHA256=63e3d3948f582f1b83d755a6e810603a9cca690f07151d2987162da99f3791c4
python3 -B checks/archive73.py OwnGufo-Windows-x64.zip engine.zip "$ADAPTER_COMMIT"
python3 -B assemble67.py OwnGufo-Adapter-G81.zip engine.zip neu lokal.zip "$ADAPTER_COMMIT" "$NATIVE_SHA256" "81:$NATIVE_COMMIT"
python3 -I -B lab81/flash_fixture.py neu/Adapter/runtime | cmp - lab81/flash_fixture.csv
```

Beim Vergleich die Manifeste als JSON lesen und alle übrigen Nutzdateien einzeln abgleichen. ZIP-Zeitstempel können abweichen. Erst bei vorliegenden Serien optional `python3 -B checks/compare79.py "$G80R2_SERIE_JSON" "$G81_SERIE_JSON"` ausführen. Die Messdaten privat halten.

## G80R2 · Wiederaufbau des Windows-Pakets

[Code](https://github.com/Griggelor/OwnGufo/commit/de52b36b9b7d17c53b56ae1cd6b088600d4cbf37) · [CI](https://github.com/Griggelor/OwnGufo/actions/runs/52129188326) · [Prüfsummen](PORTABLE.md)

Die folgenden G80-Schritte mit `ADAPTER_COMMIT=de52b36b9b7d17c53b56ae1cd6b088600d4cbf37` und dem Adapter-ZIP aus Lauf 52129188326 durchführen. Bei der unabhängigen Archivprüfung diesen Commit angeben, auch nach späteren Dokumentations-Commits. Die Quellbindung des nativen Eingangs bleibt bei `53120555c728575bec91f545abe9564c0b7e6347`. Beide Starter müssen `Gufo Studio G80R2` und `OwnGufo-G80-4da5cd87` melden. Die ergänzenden [CPU-Prüfungen einschließlich der Flash-Dateisätze](lab80/R2.md#reproduktion-unter-linux) laufen separat. Reproduzierbar sind Nutzdateien und Manifestinhalt. Die Zeitstempel im Archiv können den ZIP-Hash eines Neuaufbaus ändern.

## G80R1 · Wiederaufbau mit unverändertem nativen Eingang

Den [Adapter-Commit](https://github.com/Griggelor/OwnGufo/commit/3d53f93ed2b95ec82598bca1d88b0d60c6ed1b50) aus [Lauf 52123863662](https://github.com/Griggelor/OwnGufo/actions/runs/52123863662) für die Prüfung des ausgelieferten ZIP verwenden. Die Bindung bleibt auf G80. Für den Wiederaufbau die folgenden G80-Schritte mit `ADAPTER_COMMIT=3d53f93ed2b95ec82598bca1d88b0d60c6ed1b50` durchführen. Im inneren Archiv muss `--version` für beide Starter `Gufo Studio G80R1` und `OwnGufo-G80-4da5cd87` enthalten. Die [zusätzlichen CPU- und Binärprüfungen](lab80/R1.md) laufen separat. Der [Paketnachweis](PORTABLE.md) führt beide Hüllen und beide inneren ZIPs.

## G80 · Native Engine, Referenz und Vollpaket

[Overlay](native80/apply.py) · [Einstieg](../../.github/workflows/studio-g80.yml) · [Windows-Build](../../.github/workflows/windows-g80.yml) · [Regressionen](../../.github/workflows/studio-checks.yml) · [Paket](../../.github/workflows/studio-adapter.yml) · [Binärvergleich](lab80/README.md)

1. Die unveränderte Basis `gufo-org/gufo` bei `4da5cd873eee8af0baa9ff267770fa9ea1119518` in einem separaten Verzeichnis bereitstellen. In `integrations/stock-studio` zeigt `upstream` auf dessen absoluten Pfad. Vor der Änderung den vollständigen [CI-Prüfplan](../../.github/workflows/studio-checks.yml) berücksichtigen. Die folgenden Befehle decken die G80-spezifischen Fälle ab.

```bash
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I -B checks/mcp61.py
for check in edges80 native80 prefill80 candidate80 epilogue80
do
  python3 -B "checks/${check}_test.py" "$upstream" || exit 1
done
python3 -B lab80/decode_guard.py "$upstream"
python3 -B native80/apply.py "$upstream"
(cd "$upstream" && cargo test --locked -p gufo-text-launch)
```

2. Der Einstieg wendet alle vorherigen Transformationen einmal an und prüft die 39 Eingaben vor dem Schreiben. Keine zweite Anwendung auf bereits verändertem Baum. Die nativen Windows- und Adapter-Workflows laufen auf `studio` bei unterschiedlichen Pfaden. Für eine unveränderte Engine kann das passende erfolgreich gebaute Artefakt weiterverwendet werden.
3. Der vollständige native Workflow muss erfolgreich sein. `windows-gufo-*` und `reference-hip101-*` stammen aus demselben Lauf. Die [Bindung](engine67.json) enthält `generation=80`, `native=true`, native Commit-ID, Lauf, Artefakt-IDs, äußere ZIP-Prüfsummen und innere Hashes von EXE, Standard-HIP und Kontroll-HIP. Bei einem Neubau nach Ablauf der Artefakte diese Werte neu bestimmen. Kein manueller DLL-Tausch im Hauptordner.
4. Eine Änderung der Bindung startet die Adapter-CI. Die Windows-Prüfung validiert die Herkunft, baut beide Starter, entpackt das Paket frisch und testet die native Hilfe mit minimalem Suchpfad. Erst die Stufe für `OwnGufo-G80-4da5cd87` veröffentlicht das Vollpaket. Vor Auslieferung das unveränderte innere ZIP gegen die gebundene native ZIP und den Commit des **Adapterlaufs** prüfen. Für einen unabhängigen Zusammenbau liegen das entpackte Adapter-ZIP und die unveränderten Eingaben `engine.zip` und `reference.zip` im selben Arbeitsverzeichnis. Der Ausgabeordner muss neu sein.

```bash
python3 -B assemble67.py OwnGufo-Adapter-G80.zip engine.zip neu lokal.zip "$ADAPTER_COMMIT" "$NATIVE_SHA256" "80:$NATIVE_COMMIT"
python3 -B checks/archive73.py "$BUNDLE_ZIP" engine.zip "$ADAPTER_COMMIT"
python3 -B checks/compare79.py "$G79_SERIE_JSON" "$G80_SERIE_JSON"
```

Die letzte Zeile ist optional, sobald zwei vollständige Serien mit übereinstimmenden Gewichten vorliegen. Für das ausgelieferte Archiv sind die [genauen Eingaben und Hashes](PORTABLE.md) maßgeblich. Eine spätere Änderung von Bedienungsanleitung oder Quellen kann den Archivvergleich beeinflussen. Im Zweifel die im Manifest genannte Revision verwenden.

## G79 · Engine, Referenzlaufzeit und Adapter

[Overlay](native79/apply.py) · [Nativer Start](../../.github/workflows/studio-g79.yml) · [Windows-Build](../../.github/workflows/windows-g79.yml) · [Regressionen](../../.github/workflows/studio-checks.yml) · [Zusammenbau](../../.github/workflows/studio-adapter.yml)

1. Das Repository `gufo-org/gufo` unter `4da5cd873eee8af0baa9ff267770fa9ea1119518` mit sauberer Arbeitskopie verwenden. Der Build übernimmt die native Basis von G73 und ergänzt vier geprüfte Quelldateien. Für G79 direkt den neuen Einstieg auf der sauberen Basis ausführen. Die älteren Generationen werden darin bereits angewendet.
2. In `integrations/stock-studio` vor dem Overlay die folgenden Prüfungen ausführen. `upstream` zeigt auf den absoluten Pfad der frischen Gufo-Kopie. Die Prüfungen der historischen Stände auf ihren jeweiligen Revisionen sind im Workflow aufgeführt.

```bash
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I checks/mcp61.py
python3 -B checks/native79_test.py "$upstream"
python3 -B checks/mtp79_test.py "$upstream"
python3 -B checks/index79_test.py "$upstream"
python3 -B checks/fp8_index79.py
python3 -B checks/lookup73_test.py "$upstream" --sanitize
python3 -B checks/feedback73_test.py "$upstream"
python3 -B checks/prefill73_test.py "$upstream"
python3 -B checks/host73_test.py "$upstream"
python3 -B checks/wait69_test.py "$upstream"
python3 -B checks/mutations73.py "$upstream"
python3 -B native79/apply.py "$upstream"
(cd "$upstream" && cargo test --locked -p gufo-text-launch)
```

3. Der native Windows-Workflow kompiliert für gfx1151. Er sichert zuerst die Originaldatei `amdhip64_7.dll` aus dem geprüften 10.1-SDK als eigenes Artefakt. Für das normale Paket kommt wie bei G73 die 10.2-Datei zum Einsatz. Erst nach Erfolg des vollständigen Laufs beide IDs und ZIP-Hashes desselben Laufs sowie die inneren Prüfsummen von EXE und beiden DLLs in [engine67.json](https://github.com/Griggelor/OwnGufo/blob/0b51ab44cba40d13c11902e9714f3247517279ab/integrations/stock-studio/engine67.json) eintragen. Dazu gehören die native Commit-ID, Laufkennung und `generation=79`. Die Verifikation der Referenz allein genügt nicht.
4. Der Adapter-Workflow prüft die Verträge, kompiliert beide Starter und prüft das ZIP. Er lädt die beiden gebundenen Archive binär als `engine.zip` und `reference.zip` in dasselbe Verzeichnis. Der separate Referenzordner bleibt außerhalb des normalen DLL-Suchpfads. Die echte Paketprobe erzeugt je eine isolierte A- und B-Kopie, ruft die Installationsprüfung und die native Hilfe auf und kontrolliert danach das Original. Der Feldtest selbst benötigt Modell und Hardware.
5. Mit der zum Paket passenden Revision und der SHA des **Adapterlaufs** das innere ZIP gegen die gebundene native Eingabe prüfen. Die letzte Zeile ist optional, sobald zwei vollständige echte Serien vorliegen. Die Dateien lokal halten.

```bash
python3 -B checks/archive73.py "$BUNDLE_ZIP" "$NATIVE_ZIP" "$ADAPTER_COMMIT"
python3 -B checks/compare79.py "$G73_SERIE_JSON" "$G79_SERIE_JSON"
```

Bei einer späteren Revision des Adapters für die Archivprüfung den im Manifest genannten Commit in einem getrennten Arbeitsverzeichnis auschecken. Native Quellrevision, Adapterrevision und die spätere Dokumentation haben verschiedene Aufgaben. Der folgende G73-Abschnitt beschreibt den damaligen Stand.

## G73 · Bau und unabhängige Prüfung

[Aufrufer](../../.github/workflows/studio-g73.yml) · [Windows-Build](../../.github/workflows/windows-g73.yml) · [Verträge und native Hosttests](../../.github/workflows/studio-checks.yml) · [Paket](../../.github/workflows/studio-adapter.yml)

Der Windows-Build nimmt [Gufo 4da5cd87](https://github.com/gufo-org/gufo/commit/4da5cd873eee8af0baa9ff267770fa9ea1119518) und den [G73-Overlay](native73/apply.py) aus OwnGufo. Die vollständige Liste der erwarteten Eingaben steht in [blobs.json](native73/blobs.json). Frühere Schritte werden von G73 aufgerufen. Keine zusätzliche manuelle Anwendung. Für lokale Hosttests mit Linux eine frische, unveränderte Arbeitskopie des genannten Gufo-Commits verwenden. Der letzte Schritt verändert seine Kopie und darf dort nur einmal laufen.

```bash
cd integrations/stock-studio
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I checks/mcp61.py
upstream=/path/to/clean-4da5cd87
python3 -B checks/native73_test.py "$upstream"
python3 -B checks/count73_bench.py
python3 -B checks/feedback73_test.py "$upstream"
python3 -B checks/prefill73_test.py "$upstream"
python3 -B checks/host73_test.py "$upstream"
python3 -B checks/lookup73_test.py "$upstream" --sanitize
python3 -B checks/lookup73_test.py "$upstream" --bench
python3 -B checks/wait69_test.py "$upstream"
python3 -B checks/mutations73.py "$upstream"
python3 -B native73/apply.py "$upstream"
cd "$upstream"
cargo test --locked -p gufo-text-launch
```

Der Windows-Workflow kompiliert für gfx1151. Das SDK ist TheRock 10.1.0, die mitgelieferte HIP-Laufzeit kommt aus dem ROCm-10.2.0-Wheel. Die Hardwaretests im Eingangsarchiv sind Programme für die Zielhardware. Ihr Bau bedeutet keinen lokalen GPU-Lauf. Nach erfolgreicher Bundle-Prüfung in [engine67.json](engine67.json) die Artefakt-ID, Laufkennung, Quellrevision, Archiv- und HIP-Prüfsummen mit `native=true` und `generation=73` setzen. Der Adapter prüft die tatsächliche Herkunft über den GitHub-Workflow. Mit älteren Generationen ist ein Kompatibilitätstest möglich. Der Upload eines Windows-Vollpakets erfolgt ausschließlich mit der G73-Kennung.

Die Windows-Paketierung testet beide Adapterstarts und den nativen Parser aus einem neu entpackten Verzeichnis, darunter den Abbruch vor Modellwahl in den neuen CMD-Startern. Die [unabhängige ZIP-Prüfung](checks/archive73.py) braucht den Quellstand des Adapter-Commits, das innere unveränderte Paket und die ursprüngliche ZIP des nativen Windows-Laufs. Die GitHub-Hülle des Adapterlaufs enthält ein zweites Archiv. Dieses zuerst entnehmen. Der optionale Zeitvergleich liest die Dateien bei warmem Systemcache, ohne die Windows-Programme auszuführen.

```bash
cd integrations/stock-studio
python3 -B checks/archive73.py /path/to/OwnGufo-Windows-x64.zip /path/to/windows-gufo-1.zip "$ADAPTER_COMMIT"
python3 -m zipfile -e /path/to/OwnGufo-Windows-x64.zip /path/to/unused-folder
python3 -B checks/identity73_bench.py /path/to/unused-folder --runs 5
```

GitHub-Artefakte haben eine begrenzte Lebensdauer. Bei Ablauf einen frischen Build mit identischen Eingaben erzeugen und erneut alle Zuordnungen und Prüfsummen ermitteln. Die Prüfung erwartet exakt die im jeweiligen Lauf gebauten Bytes. Gleiches Verhalten verschiedener Builds setzt keine Byteidentität der PE-Dateien voraus.

## G72 · Reproduzierbare Prüfung und Paketierung

[Windows-Aufrufer](../../.github/workflows/studio-g72.yml) · [Native Pipeline](../../.github/workflows/windows-g72.yml) · [Adapter](../../.github/workflows/studio-adapter.yml) · [Prüfungen](../../.github/workflows/studio-checks.yml)

Der Fork enthält historische Quellen. Für G72 maßgeblich sind [Gufo 9f626137](https://github.com/gufo-org/gufo/commit/9f6261379c770427c89c20dbbfa8837af3118571), [native72](native72/apply.py) und die von dort eingebundenen früheren Transformationen. Alle 33 in [blobs.json](native72/blobs.json) gebundenen Eingaben vor dem Schreiben prüfen. Für jeden Lauf von `apply.py` eine unveränderte Arbeitskopie verwenden. GitHub Actions prüft zusätzlich frühere Generationen auf ihrem jeweils eigenen Pin.

```bash
cd integrations/stock-studio
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I checks/mcp61.py
python3 -B checks/native72_test.py /path/to/clean-9f626137
python3 -B checks/pins72_test.py /path/to/clean-9f626137
python3 -B checks/lookup72_test.py /path/to/clean-9f626137 --sanitize
python3 -B checks/lookup72_test.py /path/to/clean-9f626137 --bench
python3 -B checks/wait69_test.py /path/to/clean-9f626137
python3 -B checks/adapter_bench72.py --g71 /path/to/trusted-G71 --runs 9
# Optional unter Linux in getrennten Testkopien
python3 -B checks/mutations72.py /path/to/clean-9f626137
python3 -B native72/apply.py /path/to/disposable-9f626137
cd /path/to/disposable-9f626137
cargo test --locked -p gufo-text-launch
```

1. Das Bundle für `gfx1151` aus dem nativen Workflow bauen. Der Compiler bleibt auf TheRock 10.1.0. Nur die HIP-Laufzeit kommt wie bei G71 aus dem gepinnten AMD-Wheel 10.2.0. Quell-Commit, Lauf-ID, Artefakt-ID, Digest und die mitgelieferte DLL vor Übernahme vergleichen.
2. In [engine67.json](engine67.json) die geprüften Werte mit `native=true` und `generation=72` eintragen. Der Windows-Paketlauf prüft Branch, Quell-Commit, Workflow-Pfad und Digest. Die Paketierung erzeugt zusätzlich zum EXE-Pin und zur HIP-Prüfsumme einen Positionsindex aus der Originaldatei. Kein manuelles Neuerstellen im installierten Paket.
3. Das innere `OwnGufo-Windows-x64.zip` isoliert entpacken. Alle Einträge gegen das Manifest sowie EXE und DLLs gegen das native Eingangsarchiv prüfen. Mit `python3 -B checks/identity72_bench.py /path/to/extracted-G72` lässt sich der Aufwand beider Identitätsprüfungen am selben unveränderten Paket vergleichen. Die [Windows-Installationsprüfung](checks/installed67.py) verwendet beide EXE-Starter, alle sechs CMDs, die echte Gufo-Argumentverarbeitung, falsche Pins und ungültige Modelle ohne GPU-Start.

## G71 · Windows-Vollpaket

Der [Aufrufer](../../.github/workflows/studio-g71.yml) baut über den [Windows-Workflow](../../.github/workflows/windows-g71.yml) ein Bundle auf [Gufo 3eeeacf6](https://github.com/gufo-org/gufo/commit/3eeeacf6a1f974599e2a107c0fa2f1bc203a47d3). Der Quellstand im Fork unter `src` ist historisch. Das aktuelle Overlay besteht aus [native71](native71/), der wiederverwendeten G68-Basis und dem G70-Uploadplan. Eine saubere Kopie der Gufo-Basis verwenden. Die über GitHub Actions bezogene Kopie wird nur einmal verändert.

```bash
cd integrations/stock-studio
python3 -B -W error::ResourceWarning -m unittest discover -v
python3 -I checks/mcp61.py
python3 -B checks/native71_test.py /path/to/clean-3eeeacf6
python3 -B checks/wait69_test.py /path/to/clean-3eeeacf6
# Optional unter Linux, acht Änderungen in getrennten Testkopien
python3 -B checks/mutations71.py /path/to/clean-3eeeacf6
python3 -B native71/apply.py /path/to/disposable-3eeeacf6
cd /path/to/disposable-3eeeacf6
cargo test --locked -p gufo-text-launch
```

Die Umformung verifiziert 30 Quellpfade vor dem Schreiben und die vier Endstände aus Gufo #2615 gegen die jeweiligen Git-Blobs. Die Testkopie für den Hostcompiler bleibt getrennt. Für Wiederholungen neues Checkout verwenden. Das Windows-Bundle übernimmt aus dem per SHA-256 gebundenen AMD-Wheel 10.2.0 ausschließlich `amdhip64_7.dll`. Beim Staging vergleicht der Job die Laufzeit mit der tatsächlich kopierten DLL. Die TheRock-Toolchain bleibt auf 10.1.0.

1. Das native Artefakt erst nach erfolgreichem Lauf übernehmen. Workflowpfad, `studio`, Commit, Laufkennung, Artefakt-ID, Ablaufstatus und äußeren SHA-256 abgleichen. Den SHA-256 der HIP-DLL zusätzlich aus dem verifizierten Archiv bestimmen.
2. [engine67.json](engine67.json) bindet `generation=71`, `native=true`, `source`, `run`, `id`, `sha256` und `hip_sha256`. Die [Paketpipeline](../../.github/workflows/studio-adapter.yml) prüft den Herkunftsnachweis erneut, baut beide MSVC-Starter mit eingebettetem Python, kontrolliert die neuen Merkmale in der EXE und verifiziert jede Datei.
3. [checks/installed67.py](checks/installed67.py) prüft die frische Installation mit Pfaden mit Leerzeichen und Umlauten, alle fünf CMD-Starter, beide EXE-Einstiege, die offline gesperrte Flash-Ausführung und bei G71 auch die reale Gufo-Argumentverarbeitung mit synthetischen Pfaden und einem fehlerhaften Kontext als Gegenprobe. Die Parserprüfung endet mit `--help`. Kein Modell wird geladen. Eine absichtlich falsche HIP-DLL muss beim Versions- und Geräteabruf scheitern.
4. Das Nutzpaket ist das innere `OwnGufo-Windows-x64.zip`. Vor Weitergabe das äußere Artefakt und den inneren Hash aus dem Joblog, das Manifest, die gebundenen EXE- und DLL-Hashes, die Adapterquellen und den Quellstand aller verteilten Gufo-Dateien unabhängig abgleichen. Die Umbenennung zur Versionskennzeichnung verändert keine Bytes.

## G70 · Windows-Vollpaket

[Aufrufer](../../.github/workflows/studio-g70.yml) mit `joint-nano: true`, [Windows-Workflow](../../.github/workflows/windows-g69.yml) und [Integration](../../.github/workflows/studio-adapter.yml) verwenden. Der Quellstand für die Engine ist `cb2674bb1f97d36104388cda9d2dc96724650e48`. Der Aufrufer verwendet die Overlay-Dateien des auslösenden Commits. Änderungen an gemeinsamem Code in native68 oder native69 erfordern auch einen neuen G70-Lauf. Die Prüfung in Checks ändert die Originalquellen nicht.

```bash
cd integrations/stock-studio
python3 -B -m unittest discover -v
python3 -I checks/mcp61.py
python3 -B checks/native70_test.py /path/to/clean-cb2674bb
python3 -B checks/wait69_test.py /path/to/clean-cb2674bb
python3 -B native70/apply.py /path/to/disposable-cb2674bb
```

Der letzte Befehl bearbeitet ein eigenes, frisches LF-Checkout einmalig. Die G70-Transformation wendet die früheren Schritte selbst an. Bei unbekannten Quellen erst Unterschiede untersuchen. Nach erfolgreichem Windows-Bau Run, Commit, Artefakt-ID und SHA-256 des ZIP-Eingangs in [engine67.json](engine67.json) mit `native=true` und `generation=70` binden. Der Adapterlauf prüft den Ursprung und verwendet `70:<Overlay-Commit>` für assemble67.py. Ein reiner Adapterlauf mit vorherigem Pin ist ein Kompatibilitätstest. Zur Übergabe G70 im Manifest, beide Starter, installierte Skripte und innere ZIP-Prüfsumme verifizieren. Die Programme in `Adapter/runtime` brauchen kein lokal installiertes Python. Für die automatisierte Feldprüfung im Vollpaket kann `Adapter\runtime\python.exe -I -B -u Adapter\runtime\probe70.py --model "PFAD"` verwendet werden. `--check-install` prüft die Zuordnung ohne Modell. Mit `--flash-plan --model "PFAD"` läuft ausschließlich die Offline-Prüfung.

## G69-Adapter und beide nativen Stände

Der [G69-Workflow](../../.github/workflows/studio-g69.yml) verwendet den [Windows-Bau](../../.github/workflows/windows-g69.yml) auf fbb2a8cbff2c55736bdd16848766d9540a48b1d0. Die getrennten Arbeitsverzeichnisse enthalten jeweils den vollständigen Quellstand von gufo-org/gufo. Der Test-Merge enthält db9b741 und PR-Kopf 1948bc2f. Falls der temporäre Merge nicht mehr abrufbar ist, diese beiden Eltern lokal zusammenführen und vor Anwendung den Git-Tree 4b0e10adf90b3e3978a8a87121ae17b449f0aa03 prüfen. Die endgültige Upstream-Version cb2674bb enthält außerdem #2563. Keine automatische Änderung der Grundlage.

```bash
cd integrations/stock-studio
python3 -B checks/native69_test.py /path/to/clean-g69
python3 -B checks/wait69_test.py /path/to/clean-g69
python3 -B native69/apply.py /path/to/disposable-g69
```

Der G69-Patch verwendet das G68-Modul. Änderungen an der gemeinsamen Basis müssen bei einem neuen Bau in beiden Ständen getestet werden. [Loom](native69/loom69.py) übernimmt die DLL und die zugehörige Lizenz aus dem unveränderten db9b741-Eingangsarchiv nur nach Abgleich aller drei Prüfsummen. Falls das Artefakt nicht mehr abrufbar ist, bleibt der vollständige Quellbau möglich. Beim Basiswechsel auch die Identität des Loom-Quellbaums prüfen.

### G68-Basis und gemeinsame Prüfungen

Der native Stand ist ein reproduzierbarer Eingriff auf gufo-org/gufo db9b741ccb37098e477e6093410e9ef6f51df41e. Das unveränderte Quellverzeichnis wird für den CPU-Test nur gelesen. Für den eigentlichen Bau ein frisches, entbehrliches Checkout verwenden. [Windows-Ablauf](../../.github/workflows/windows-g68.yml) und [Aufrufer](../../.github/workflows/studio-g68.yml) enthalten SDK, Kompilierung und Zusammenstellung. Automatischer Start bei Änderung des nativen Overlays. Die Testdatei unter checks darf die laufende native Übersetzung nicht neu starten.

```bash
cd integrations/stock-studio
python3 -B -m unittest discover -v
python3 -I checks/mcp61.py
python3 -B checks/native68_test.py /path/to/clean-gufo
python3 -B native68/apply.py /path/to/disposable-gufo
```

[Adapterbau und Paketprüfung](../../.github/workflows/studio-adapter.yml) verwenden die in [engine67.json](engine67.json) angegebenen GitHub-Artefakte. Die Herkunft und die äußere Prüfsumme werden gegen die API verifiziert. Bei nativer Engine muss der erfolgreiche Lauf zum dort eingetragenen Commit im eigenen Repository gehören. Die unveränderte Engine ist zusätzlich über den Hash des EXE-Inhalts festgelegt. Für einen lokalen Wiederaufbau aus den geprüften ZIPs den zu den Eingabedateien passenden Projektstand verwenden.

```powershell
python -B integrations/stock-studio/build65.py staging OwnGufo-Adapter-G69.zip
$pin = Get-Content integrations/stock-studio/engine67.json | ConvertFrom-Json
$overlay = if (!$pin.native) { 'stock' } elseif ($pin.generation -eq 69) { '69:' + $pin.source } else { $pin.source }
python -B integrations/stock-studio/assemble67.py OwnGufo-Adapter-G69.zip engine.zip final OwnGufo-Windows-x64.zip (git rev-parse HEAD) $pin.sha256 $overlay
python -m zipfile -e OwnGufo-Windows-x64.zip fresh
python -B integrations/stock-studio/checks/installed67.py fresh
```

Das native Vollpaket enthält die passende EXE-Prüfsumme im Adapter. Das separat erzeugte Adapter-ZIP alleine enthält diesen Bezug noch nicht. Die historische G66-Assemblierung nur auf dem damaligen Commit ausführen.

## G66 · Windows x64

[Adapterlauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776197607) · [Vollpaket](../../.github/workflows/studio-g66.yml) · [Eingangsdaten](PORTABLE.md)

Vom Stand 97367f00 aus die verifizierten Archive verwenden. Die letzte Zeile verlangt das innere Adapter-ZIP aus dem G66-Adapterlauf und das unveränderte äußere Actions-Archiv von Gufo. Der unabhängige MSVC-Neubau in Zeile 3 kann durch Zeitstempel einen neuen Hash haben. Das Paketprogramm akzeptiert ausschließlich die dokumentierten Eingänge.

```powershell
python -B -m unittest discover -s integrations/stock-studio -v
python -I integrations/stock-studio/checks/mcp61.py
python -B integrations/stock-studio/build65.py staging-new rebuilt-adapter.zip
python -B integrations/stock-studio/assemble66.py OwnGufo-Adapter-G66.zip upstream.zip staging OwnGufo-G66-Gufo-c8fe0858-Windows-x64.zip
```

Der erste [kombinierte Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776638653) scheiterte beim gemeinsamen Downloadschritt. Die genaue Ursache ließ sich aus den verfügbaren Laufdaten nicht bestimmen. Der [zweite Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/51776821964) trennte beide Eingänge mit binärer Umleitung unter cmd und individueller Hashprüfung. Nach der Extraktion prüfte er die EXE-Kennung und die echte Gufo-CLI mit auf Windows-Systemverzeichnisse reduziertem PATH. Die Modellinferenz ist separat.

Nach Ablauf der GitHub-Aufbewahrung nur aus archivierten Originaleingängen nachbauen oder neue Eingänge gesondert prüfen und pinnen. Für einen Adapterwechsel bleibt der eigenständige Bau unabhängig. Die Option --gufo des alten Paketprogramms ist ausschließlich für das unveränderte 0.45.0-Archiv bestimmt.

## G65 · eigenständiger Adapter

Historischer Stand vor G66. Für die folgenden Befehle den [damaligen Zweigstand](https://github.com/Griggelor/OwnGufo/tree/8c47bfb6c4d3a67ac13ee9fa40d4557b3c52f33e) verwenden.

[Windows-Workflow](../../.github/workflows/studio-adapter.yml) · [Paketprogramm](build65.py) · [verifizierte Eingangsarchive](PORTABLE.md). Ab der Repo-Wurzel auf dem Zweig `studio` ausführen. Für jeden Lauf einen frischen Arbeitsordner und einen freien ZIP-Namen verwenden. Python ab 3.11 mit `hashlib.file_digest`, für den Neubau MSVC x64 Developer Prompt und Internetzugang zum eingebetteten Python. Die Binärdateien im ausgelieferten Paket benötigen keine lokale Python-Installation.

```powershell
python -B -m unittest discover -s integrations/stock-studio -v
python -I integrations/stock-studio/checks/mcp61.py
python -B integrations/stock-studio/build65.py staging OwnGufo-Adapter-G65.zip
python -B integrations/stock-studio/build65.py staging-full OwnGufo-G65.zip --gufo gufo-v0.45.0-windows-x86_64.zip
```

Der Windows-Bau prüft die CPython-Prüfsumme, baut die beiden Starter, verifiziert alle archivierten Dateien und testet aus einer entpackten Kopie mit simuliertem Kindprozess. Ohne `--gufo` entsteht ausschließlich der Adapter. Das Paketprogramm akzeptiert für die Aufnahme einer Engine nur das geprüfte 0.45.0-Archiv. Das manuelle Tauschen des kompletten Ordners bleibt für andere kompatible Versionen möglich.

Für den ausgelieferten Stand wurden der [CI-Adapter](https://github.com/Griggelor/OwnGufo/actions/runs/51673382235) und der [Gufo-Windows-Bau](https://github.com/gufo-org/gufo/actions/runs/51650661623) nach Prüfung beider interner ZIP-Hashes zusammengeführt. Der zweite Hash stimmt mit dem veröffentlichten Release überein. Das kombinierte Manifest ergänzt `adapter_zip_sha256`, Engine und Engine-Prüfsumme sowie alle Nutzdateien. `write_checked` prüft Dateiliste und jeden Hash nach dem Packen. Ein neuer MSVC-Bau kann abweichende EXE-Hashes erzeugen.

Separat geprüfte Offline-Alternative mit den identischen Starterquellen aus G64 und dessen verifiziertem Python. Auf einem System ohne MSVC den folgenden Weg unter Linux verwenden. Die Windows-Laufprobe entfällt dann.

```sh
python -B integrations/stock-studio/build65.py offline OwnGufo-G65-offline.zip --g64 Gufo-Studio-G64-Windows-x64.zip --gufo gufo-v0.45.0-windows-x86_64.zip
```

Für die beiden Studio-Prüfungen weiter unten bei G65 die Pfade `Adapter/runtime` und `Adapter` im entpackten Gesamtpaket verwenden. Der ältere Workflow für den eigenen nativen G64-Bau bleibt als Rückweg getrennt. Für einen reinen G64-Nachbau den damaligen Stand auschecken.

## G64 · historisches Verfahren

Arbeitszweig `studio` in [Griggelor/OwnGufo](https://github.com/Griggelor/OwnGufo/tree/studio). Für G64 werden Engine und Starter aus diesem Fork gebaut. Unsloth Studio, Lemonade, ein anderes Entwicklungsrepo, eine alte Installation und Gewichte werden zum Paketbau nicht benötigt. Die nativen Windows-Tools laden ihre üblichen externen Abhängigkeiten. Gewichte und Nutzerprotokolle gehören nicht ins Repo.

## Welche Lieferung passt zur Änderung?

| Änderung | Verfahren |
| --- | --- |
| Ausschließlich `bridge.py`, `gufo_model.py`, `vision.py` oder `win_guard.py` | Kumulatives Skriptarchiv gegen die veröffentlichte Vollversion |
| `host.cpp`, eingebettetes Python oder Paketlayout | Neues Vollpaket. Das vorhandene eigene Engine-Artefakt darf nur mit identischen nativen Quellen und passendem Digest weiterverwendet werden |
| Native Quellen oder Bauvorgaben | Eigene Engine neu bauen, den geprüften Eingang festlegen und ein vollständiges Paket erzeugen |
| Nur Dokumentation | Kein Binärbau |

## Eigene Engine und Paket

1. Änderungen auf `studio` vorbereiten. [studio-portable.yml](../../.github/workflows/studio-portable.yml) startet für Änderungen an `src`, `include`, CMake oder dem nativen Workflow und ruft [windows-build.yml](../../.github/workflows/windows-build.yml) mit `part=bundle` auf. Dieser Job verwendet den SHA des auslösenden Commits. Für einen notwendigen Neubau nach Ablauf des Eingangs kann der Workflow erneut ausgeführt werden. Falls der Workflow im Hauptzweig nicht vorhanden ist, lässt er sich durch eine dokumentierte Änderung an der Workflowdatei auf `studio` starten. Keine leeren Versionsbehauptungen aus einem älteren Build übernehmen.
2. Die CPU-Probe prüft die Speicherentscheidung ohne GPU. Der Windows-Runner baut die Anwendung für gfx1151 samt Laufzeitbibliotheken und validiert die extrahierte Windows-Distribution. Der Job `attest` protokolliert Artefakt-ID und SHA-256. Der native Windows-Zwischenstand hat eine kurze Aufbewahrung. Die Diagnoseprogramme und die Paketprüfung ersetzen keinen HIP-Modelltest und keine vollständige Upstream-Testsuite.
3. Nach grünem Lauf in `integrations/stock-studio/engine64.json` genau `commit`, `run_id`, `artifact_id`, `sha256` und `exe_sha256` des erfolgreichen nativen Laufs eintragen. `sha256` erfasst das vollständige Actions-ZIP, `exe_sha256` die darin enthaltene `gufo.exe`. Die Werte werden ohne Präfix eingetragen. Bei geänderten Engine-Kennungen auch die geprüften Marker und Versionsnamen aktualisieren. Erst jetzt das Paket auf `studio` auslösen. Bei gemeinsamer Änderung der Laufzeitskripte im Commit `[full-package]` angeben, damit kein paralleles Skriptarchiv entsteht.
4. [studio-package.yml](../../.github/workflows/studio-package.yml) startet bei Änderungen an Pin, Workflow, Host oder Paketprogramm. Es prüft Repo, Lauf, Quellzweig, Erfolg, Artefakt, Digest und den Stand der nativen Quellen. Das Eingangsarchiv muss aus OwnGufo stammen. [package.py](package.py) prüft Größen, Dateisatz, enthaltene native G64-Kennungen und Lizenzen, bindet CPython 3.14.11 mit festgelegter Prüfsumme ein und kompiliert den Windows-Starter mit MSVC 2022 x64. Die zwei Startnamen verwenden denselben Host. Das Test-Backend bleibt in einem separaten Prüfverzeichnis.
5. [Windows-Vertragstests](../../.github/workflows/studio-checks.yml), CLI-Optionen der echten Engine, gekapselte HTTP- und Prozessproben, synthetische MCP-Schreib- und Rückleseproben sowie erneutes Öffnen und Hashen des fertigen ZIP abwarten. Der abschließende Download ist als Actions-Artefakt für 30 Tage geplant. Nach erneutem Download beide ZIP-Digests und jeden Eintrag in `manifest.json` kontrollieren. `engine` ist die native Revision, `adapter` der Paketcommit. Die Zeitpunkte dürfen voneinander abweichen. Die gepackte EXE muss bytegleich mit dem nativen Eingangsarchiv sein.
6. Erst nach bestandener Prüfung [Paketliste](PORTABLE.md), [Status](STATUS.md), [Roadmap](ROADMAP.md) und `adapter-base.txt` aktualisieren. Letztere enthält den vollen SHA des geprüften Paketcommits. Neue Produktionstests mit realer GPU als eigenen Schritt dokumentieren. Rückweg ist ein unveränderter zweiter Ordner.

## Kleine Adapterupdates

[studio-adapter.yml](../../.github/workflows/studio-adapter.yml) wird bei Änderungen der vier Laufzeitmodule aktiv. [pack_adapter.py](pack_adapter.py) vergleicht den veröffentlichten Paketcommit mit dem aktuellen Stand und packt nur geänderte Module in `hip/runtime`. Unbekannte Änderungen sperren diesen Weg. ZIP und Modulhashes stehen im Jobprotokoll. Kein Austausch von Engine, DLLs oder Starter. Neue Kundenordner auf Basis der angegebenen Vollversion erstellen und bei gestopptem Server das kleine ZIP darüber entpacken. Bei voneinander abweichenden Patchständen wieder vom benannten Vollpaket ausgehen. Der ursprüngliche Quellordner und das Manifest belegen weiterhin den Stand des Vollpakets.

## Lokale Prüfungen ab Repo-Wurzel

```sh
python -B -m unittest discover -s integrations/stock-studio -v
python -I integrations/stock-studio/checks/mcp61.py
g++ -std=c++20 -Wall -Wextra -Werror -I. integrations/stock-studio/checks/placement64.cpp -o placement64
./placement64
python -I integrations/stock-studio/checks/field64.py studio.log
```

Der letzte Befehl benötigt ein privates Protokoll. Die folgenden zwei optionalen Gegenproben lesen nur die unveränderten Dateien des [Studio-Stands 28affbc](https://github.com/unslothai/unsloth/tree/28affbc99932c51de59b0bb4809c0f0a12edd060/studio/backend) und das entpackte Paket. Beide Skripte prüfen vor Ausführung jeweils die erwartete Prüfsumme. Die ersten beiden Dateipfade an den lokalen Checkout anpassen.

```sh
python -I integrations/stock-studio/checks/stock_launch63c.py llama_cpp.py final/package/hip/runtime
python -I integrations/stock-studio/checks/stock_folder63.py llama_cpp_path_settings.py final/package/hip
```

Bei vorhandenem Windows-Eingangsarchiv ist der lokale Paketbau in einer x64 Developer PowerShell mit ausgechecktem Paketcommit und vollständiger Git-Historie möglich. `final` darf noch nicht existieren.

```powershell
$pin = Get-Content -Raw integrations/stock-studio/engine64.json | ConvertFrom-Json
python -u integrations/stock-studio/package.py engine.zip $pin.sha256 $pin.commit final
```

Die [ServerEngine-Probe](checks/gufo_studio_probe.py) und [G63-Rezepte](../history/g63/README.md) sind historisch. Der aktuelle Bau ruft sie nicht auf.
