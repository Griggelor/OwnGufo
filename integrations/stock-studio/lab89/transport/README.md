# Labor 89 · Abschluss, Abbruch und Bilder

Ab `integrations/stock-studio` mit Python ab 3.11 ausführen. Für die beiden letzten Prüfungen unter Linux steht `RUNTIME` für den entpackten Ordner `Adapter/runtime`. Die TCP-Proben bleiben auf Loopback. Das Programm startet weder Gufo noch Studio oder ein Modell.

```sh
python -I -B lab89/transport/check.py -v
python -I -B lab89/transport/check.py --baseline -v
python -I -B lab89/transport/vision_rows.py
python -I -B lab89/transport/check.py --runtime "$RUNTIME" -v
python -I -B lab89/transport/drain.py "$RUNTIME"
```

## Ein abgerissener Abschluss sah vollständig aus

[Crucible #649](https://github.com/jaedync/crucible-strix-halo/pull/649/files) ordnet parallele Ausgabeelemente und gleicht Streaming und Einzelantworten ab. Daraus folgte eine eigene Gegenprobe unterhalb der Ereignisebene. [CPython 3.14.11](https://github.com/python/cpython/blob/v3.14.11/Lib/http/client.py#L556-L619) akzeptiert EOF nach der Nullgröße auch ohne vollständiges Zeilenende. Das ist die in [package.py](../../package.py) vorgesehene Python-Version.

Der Test führt über den echten [StudioServer und connect](../../bridge.py), zwei TCP-Verbindungen und einen simulierten Modellserver. Jede Chat-Anfrage wurde vorab mit identischen Nutzdaten gezählt. Der Server sendet einen Ping, ein vollständiges Schlussereignis und 0 bis 5 Bytes von `0\r\n\r\n`.

- Vor der Korrektur gingen bei 1 bis 4 Bytes jeweils Chat- und Responses-Abschluss durch. Acht falsche Erfolge. Zusätzlich akzeptierte der Adapter `response.completed` mit eingebettetem Status `failed`. Der reguläre [Gufo-Schreiber](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/protocol/chat_response/src/responses.rs#L292-L349) erzeugt passende Paare. Diesen Widerspruch haben wir absichtlich injiziert.
- In der neuen Fassung erhält der Client bei allen unvollständigen Enden nur den vorherigen Ping und einen Übertragungsfehler. Alle fünf Bytes lassen den Abschluss durch. Doppelte Abschlüsse werden zurückgehalten. Bei Clientabbruch nach übertragenem Ping und noch fehlendem HTTP-Ende erkennt der simulierte Server die Trennung. Die nächste Anfrage erreicht denselben Adapter erfolgreich.
- Eine weitere Gegenprobe betrifft gemischte Zeilenenden. Der Ereignistrenner erkannte LF/CRLF und CRLF/LF. Die [alte Erkennung des Schlussmarkers](https://github.com/Griggelor/OwnGufo/blob/84c8b6177ae65e27d8c3ce744a4cfaa2e30914c3/integrations/stock-studio/bridge.py#L569-L575) akzeptierte nur zwei gleiche Zeilenenden. Dadurch gelangte der Marker vor dem HTTP-Ende zum Client, gefolgt von einem Fehler. Jetzt ergeben beide Reihenfolgen mit und ohne Leerzeichen nach `data:` genau einen Abschluss bei vollständigem HTTP-Ende und keinen bei Abbruch. Alle acht Varianten teilen den Marker auf zwei HTTP-Blöcke auf.
- Linux, Python 3.12.16, sechs Tests bestanden in 1,113 s. Die historische Gegenprobe bestand in 0,829 s. Sie setzt im jeweiligen Test nur die Standard-Antwortklasse, die frühere Liste der Schlussmarker oder einen minimalen früheren Typvergleich ein. Zusätzlich stimmten alle sechs Erwartungen mit der originalen `bridge.py` aus 84c8b617 überein (Git-Blob `fea292eb04f8a057face80e001f36100db83e40f`, keine Ersetzung der drei Prüfstellen, aktuelle Hilfsmodule, 0,272 s). Weitere 17 Tests aus `test_chunk82r2`, `test_stream80r` und `test_cancel79` bestanden in 4,101 s. Keine Windows-, Modell- oder Werkzeugausführung. Die echte GPU-Abbruchlatenz bleibt offen.

**Direkter Paketvergleich.** Mit `--runtime` gegen das ausgelieferte G82R1 verfehlten 17 Unterfälle die neuen Erwartungen. Acht unvollständige Abschlussfolgen, acht Fälle mit gemischten Zeilenenden und ein widersprüchlicher Status. Beim G82R2-Adapter aus dem inneren Windows-ZIP bestanden alle sechs Testmethoden einschließlich aller Unterfälle. Ein separater Test mit sechs PNGs erbrachte für normalen Versand und erzwungenen Stopp die erwarteten Antworten 200 und 503.

Bei einem [Loopback mit SSE2](../../lab84/loopback84.py) waren vor dem Abschalten der beiden HTTP-Server vorübergehend acht statt sechs Dateideskriptoren geöffnet. Deshalb wiederholt [drain.py](drain.py) den regulären und den SSE2-Versuch im selben Linux-Prozess je dreimal einschließlich Verbindungsabbruch und Folgeanfrage. Nach jedem Schließen beider Server wieder vier Dateideskriptoren und ein Thread wie zu Beginn. Das prüft den beobachteten Abbau, keine Windows-Handlebilanz über viele Stunden.

## Welche Bildkosten sich übertragen lassen

[Crucible #643](https://github.com/jaedync/crucible-strix-halo/pull/643/files) führt explizite Bildlayouts ein. [OwnGufo](../../gufo_model.py) wählt bereits anhand des Profils. Die Gegenprobe mit synthetischen GGUF-Verzeichnissen akzeptiert die passende erste Attention-Matrix und weist vertauschte Nano-/Qwen-Projektoren ab. [vision.py](../../vision.py) prüft damit nur einen Ausschnitt. Die weiteren Tensoren und den Bildinhalt muss die Engine validieren.

[Basalt #5399](https://github.com/jesdga95/basalt/pull/5399/files) begrenzt temporäre Projektionen, verarbeitet Schichten gestreamt und dimensioniert für das größte Einzelbild. Bei Gufo [gruppiert der Qwen-Pfad](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/device_input.hip#L127-L142) bis [8.192 Patches](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/encoder.hpp#L63-L67), wobei das erste Bild auch allein größer sein darf. Der [Encoder](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/encoder.hip#L504-L570) teilt das Feed-forward-Netz bereits auf. QKV bleibt von der [gesamten gepolsterten Zeilenzahl](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/vision/kernels.hip.hpp#L13-L41) abhängig. Den Abschnitt zur Pufferplanung mit der kumulativen G82-Transformation abgeglichen.

| Synthetische Eingabe nach Skalierung | Gruppen | QKV je Gruppe | Arbeitsbereich je Gruppe |
| --- | ---: | ---: | ---: |
| 1 × 1024² | 1 | 30 MiB | 62.976.000 Byte |
| 6 × 1024² | 3 | 60 MiB | 125.906.944 Byte |
| 1 × 4096² | 1 | 480 MiB | 1.006.993.408 Byte |

Die Quellrechnung prüft zusätzlich 8.188, 8.192 und 8.196 Patches sowie getrennte Bildrundung. Bei sechs Bildern würde das größte Einzelbild den Bedarf unterschätzen. Für einen Versuch die größte reale Gruppe samt Rundung ermitteln und zugehörige Lebensdauer messen. Keine Aussage über die sechs Nutzerbilder, Cache-Treffer, Gesamtbelegung, Nano, Beschleunigung oder den G64-Stillstand.
