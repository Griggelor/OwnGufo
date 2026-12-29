# Labor 90 · Qwen-Bildupload

[Änderung](../../native82/vision3.py) am gepinnten [Encoder](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/encoder.hip) nach G82R2. `PinnedUpload::Copy` wartet nach jedem Block auf den Stream. Deshalb genügt für den gemeinsamen Hostpuffer das Maximum aus dem größten Einzelraster und der vollständigen Positionsliste der Gruppe, gedeckelt wie bisher bei 16 MiB. Zuvor bestimmte der mit Schutzseite gerundete Geräteoffset der Positionen die Größe. Die Pixel aller Bilder liegen weiter gleichzeitig auf dem Gerät. Gruppen, Kernel, Reihenfolge, Daten und Synchronisationspunkte bleiben gleich.

**Zwei Gruppengrenzen.** [DeviceInput](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/device_input.hip#L127-L142) reicht zusammenhängende fehlende Bilder nach ungepolsterten Patches ein. Der Encoder teilt nochmals nach je Bild auf 64 gerundeten Zeilen. Bei 129 Bildern mit 32 × 32 ergeben sich intern 128 + 1 Bilder. Die [Quellrechnung aus Labor 89](../../lab89/transport/vision_rows.py) nimmt hier nur die äußere Grenze. Schon für 128 Bilder sind 32.768 Bytes Positionen größer als die 3.072 Bytes des größten Bildes.

Beide Encode-Einstiege prüfen Zeiger, Raster, 64-Bit-Fläche und Payload vor der Gruppierung bzw. dem ersten Upload der übergebenen Bilder. Maximal 16.777.216 Pixel begrenzen jedes Bild auf 65.536 Patches und 32.768 Patches je Achse. Mehrbildgruppen umfassen höchstens 8.192 gepolsterte Zeilen. Der Check vor der Offsetberechnung sichert diese Schranke zusätzlich ab. Kein Kürzen. Die Vorprüfung gilt pro Aufruf, nicht für künftige Aufrufe, frühere Modellinitialisierung oder RoPE.

| Eingabe | Gruppen | Host vorher je Gruppe | Host jetzt je Gruppe | Gerätescratch je Gruppe |
| --- | ---: | ---: | ---: | ---: |
| 1 × 1024² | 1 | 3.149.824 B | 3.145.728 B | 62.976.000 B |
| 6 × 1024² | 3 | 6.295.552 B | 3.145.728 B | 125.906.944 B |
| 1 × 4096² | 1 | 16.777.216 B | 16.777.216 B | 1.006.993.408 B |

`event=qwen_vision82` nach erfolgreicher Gruppensynchronisation zeigt `images`, `patches`, `padded`, `scratch_bytes`, `upload_bytes` und das rechnerische `prior_upload_bytes`. Der Puffer wird gruppenweise freigegeben. Keine Addition der Gruppen zur Spitzenbelegung. Auf der 8060S die Marker beim normalen Qwen4-Bildtest mit den Speicherzählern zeitlich abgleichen. Fehlende Marker erlauben keine Aussage zum Speicherbedarf. Angeforderte Bytes belegen weder physische Residenz noch eine Ursache des Shared-Stopps.

## Host-Gegenprobe

Ab `integrations/stock-studio` mit dem bereits auf G82R2 transformierten Quellbaum als Argument. Nur die Encoder-Datei wird gelesen. Die Probe ändert ausschließlich temporäre Kopien.

```sh
python3 -I -B lab90/vision/check.py "$R2"
```

[Prüfer](check.py) und [Hostersatz](probe.cpp) kompilieren beide echten Encode-Einstiege, den EncodeBatch-Abschnitt bis einschließlich Bildtransfer, die neue Meldung und PinnedUpload. Die HIP-Kopie erfolgt im Test erst bei Synchronisation. Jeder Pixel und jede Positionskoordinate einschließlich Padding werden auf dem Host geprüft. Größen und Transferzahl werden separat aus 32er Zellen und Kacheln berechnet. HIP, Gewichte, Geräteallokation und Embeddings sind simuliert, die Kernel ausgelassen. Operator-Konstanten und Typen entsprechen dem gepinnten Header. Kein Modell-, Windows- oder Leistungstest.

Linux, GCC 14.2, C++20 mit UBSan. Je 17 reguläre Gruppen, darunter Grenzraster und 48-MiB-Uploads in drei Blöcken, zusätzlich leere Eingabe, Abbruch, Übergröße, fehlende oder überzählige Bytes, nicht teilbare und extreme Dimensionen, beim Kandidaten auch Nullzeiger. Bei ungültigem Folgebild in einer zweiten Gruppe startete R2 bereits einen Upload, der Kandidat keinen. Doppeltes Overlay wird abgelehnt, CRLF bleibt erhalten. Eine Mutation behält die korrekte Meldung bei und fordert heimlich die alte Puffergröße an. Der Prüfer muss den falschen Allokationswert erkennen. Beim ersten Mutationslauf war im Test der Scratch-Sollwert für zwei quadratische Bilder statt des einzelnen 2048 × 1024-Rasters hinterlegt. Die längere Rotary-Achse benötigt 16.384 zusätzliche Bytes. Sollwert nach unabhängiger Gegenrechnung berichtigt.

Abschlusslauf einschließlich Kompilierung und Mutation in 18,96 s. Beide Fassungen erfüllten ihre Sollwerte. Die Mutation wurde erkannt. Keine UBSan-Meldung, kein Timeout.
