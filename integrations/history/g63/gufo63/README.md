# G63 · Gufo über den normalen Studio-Ordnerwähler

Windows x64 · Radeon 8060S / gfx1151 · Einzelplatztest · Gufo v0.44.0

## Start in Unsloth Studio

1. Das Actions-Archiv und das enthaltene ZIP vollständig in einen **neuen Ordner** entpacken. Das bisherige Paket behalten. Die Dateien unter `hip` gehören zusammen. Keine DLLs austauschen.
2. Andere lokale Modellserver mit demselben großen Modell entladen, darunter Lemonade. Im vorhandenen Studio-Dialog für den benutzerdefinierten llama.cpp-Ordner **`hip`** wählen. Der darin enthaltene Starter heißt für Studio `llama-server.exe`. Die eigentliche Inferenz übernimmt `gufo/gufo.exe`. Es gibt keinen neuen Eintrag im Engine-Menü.
3. Das **lokale** Nano UD-Q4_K_XL auswählen. Einen parallelen Slot, GPU-Offload Auto oder vollständig, KV und Flash Attention Auto, Vision aktiv, keine eigenen Serverargumente, kein eigenes Template und keinen zusätzlichen Studio-Drafter einstellen. Gufo lädt Q8_0-MTP selbst. Für den Langtest 262144 Kontext explizit setzen. Die Automatik im Adapter wählt bei `-c 0` denselben Wert. Kleinere positive Vorgaben bleiben erhalten.
4. Zum Vergleich mit den Gufo-Vorgaben die tatsächlich gesendeten Werte prüfen. Temperatur 1, Top-k 0, Top-p 1, Min-p 0,005, Wiederholungsfaktor 1, Presence und Frequency jeweils 0. Der Adapter ersetzt keine gesetzten Samplingwerte.
5. Im Studio-Log auf `G63 ready` und `G63 input_tokens` achten. Bei Problemen das Modell entladen und den bisherigen Ordner wieder auswählen. Das Paket schreibt weder in Studio noch in dessen Einstellungen.

Vorhandene Dateien, jeweils aus demselben Nano-Repository, ohne Umbenennen verwenden. Der Projektor und das MTP-Modell dürfen neben den Teilen oder eine Ebene über dem Ordner `UD-Q4_K_XL` liegen.

- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00001-of-00002.gguf`
- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00002-of-00002.gguf`
- `mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf`
- `mmproj-BF16.gguf`

## Weitere lokale Modelle

Für den gleichen Ordnerwähler und den Direktstart erkennt der Adapter zusätzlich drei Profile aus den Gufo-Manifesten. Jeweils das erste Teilstück auswählen. Modell, alle Teile und der eigene BF16-Projektor müssen lokal vorhanden sein. DFlash2 wird im Modellordner, neben den Teilen oder in den Unterverzeichnissen `DFlash2` und `dflash` gesucht. MTP darf auch in `MTP` liegen. Fehlt DFlash2 und ist ein passender MTP-Kopf vorhanden, verwendet der Adapter bei den beiden Q4-Profilen diesen. Die Auswahl erscheint im Log. Ein fehlender oder mehrdeutiger Pflichtbestandteil führt zum Abbruch.

| Profil und Direktalias | Hauptdateien | Drafter |
|---|---|---|
| [Flash Next](https://github.com/gufo-org/gufo/blob/v0.44.0/src/models/qwen38_flash_next/extension.json) · `gufo-flash-next` | Qwen3.8-Flash-Next UD-Q4_K_XL, vier Teile | `Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf` |
| [Qwen4](https://github.com/gufo-org/gufo/blob/v0.44.0/src/models/qwen4_35b_a3b/extension.json) · `gufo-qwen4-q4` | Qwen4-35B-A3B UD-Q4_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen4-35B-A3B-Q8_0.gguf` |
| `gufo-qwen4-q8` | Qwen4-35B-A3B UD-Q8_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` |

Die genauen Basenamen stehen in [gufo_model.py](gufo_model.py). Die Nummerierung lautet etwa `-00001-of-00004.gguf`. Pro Modellfamilie ein eigener Ordner für den jeweiligen Projektor. Ein vorhandenes EXL3-Modell kann so nicht geladen werden. Die oben beschriebenen Nano-Samplingwerte gelten nur für Nano.

## Optionaler Direktvergleich

Bei entladenem Modell `hip/Gufo-Direct.exe` doppelklicken. Das erste GGUF-Teilstück im Windows-Dateidialog wählen. Im normalen OpenAI-kompatiblen Anbieter von Studio `http://127.0.0.1:8091/v1` und Modell `gufo-nano` wählen. Gufo ignoriert den API-Schlüssel. Wenn die Oberfläche einen Wert verlangt, einen Platzhalter verwenden. Keine Zugangsdaten eintragen. Fenster zum Entladen schließen. Dieser Weg lässt Gufo HTTP selbst bedienen und umgeht die Übersetzung und die zusätzliche Zählung des Ordnerwegs.

## Grenzen des Tests

- Beide Wege binden nur an die lokale IPv4-Adresse. Der Studio-Ordnerweg verlangt den pro Start von Studio gesetzten Schlüssel. Der interne Gufo-Port und der direkte Vergleichsport haben keine eigene Authentifizierung. Nur auf einem vertrauenswürdigen Einzelplatz nutzen. Die Echtzeitprüfung des Kindprozesses schützt vor einer Portverwechslung.
- Die Zählung betrifft genau die an den Adapter übergebene Eingabe. Was Studio vorher zusammenfasst oder entfernt, kann der Adapter nicht rekonstruieren. Für den Vergleich Kontextanzeige, Bilder und Werkzeugergebnisse kontrollieren. Die Zählzeit wird separat ausgewiesen. Gufo begrenzt die Ausgabe auf den freien Kontext. Kein automatischer Neuversuch durch den Adapter.
- Ein aktiver Logit-Bias, angefangene Assistentenantworten, Slot-Dateien, `/detokenize`, mehrere parallele Nutzer und eigene Vorlagen werden nicht unterstützt. Gufo entscheidet über Batch, Threads, KV-Format, GPU-Fit und Template. Studio kann automatisch eine temporäre Vorlage übergeben. Dann meldet der Adapter die Verwendung der eingebauten Gufo-Vorlage im Log. Studio-Anzeigen für llama.cpp-Spezialoptionen sind keine Messung ihres Einsatzes in Gufo.
- Modellnamen und GGUF-Kopf werden vor dem Start geprüft. Die vollständige Kompatibilität der Gewichte prüft die Engine. Für Muse und nicht aufgeführte Profile vorerst den bisherigen Ordner wieder auswählen.
- Die Windows-Version v0.44.0 erschien vor [Gufo #2331](https://github.com/gufo-org/gufo/pull/2331). Die Korrektur eines möglichen Gerätefehlers bei langen Nano-MTP-Anfragen fehlt in diesem Vergleichsstand. Zuerst kurz mit Text, dann Bild und einem ungefährlichen Testwerkzeug prüfen. Für die spätere Langkontextfreigabe einen korrigierten Stand und nachweislich vollständigen Verlauf verlangen.
- Windows-Tests mit simulierten Antworten prüfen die Schnittstellen. Reale Studio-, HIP-, Agenten-, Vision- und Langkontextläufe bleiben gesonderte Abnahmeschritte. Keine produktiven Schreiboperationen als Ersttest.

[Gufo](https://github.com/gufo-org/gufo/releases/tag/v0.44.0) und [CPython](https://www.python.org/downloads/release/python-31411/) werden vollständig mit ihren Lizenzdateien verpackt. Gufo- und Studio-Quellcode werden im Vergleichspaket nicht verändert. Modellgewichte sind nicht enthalten. Die Adapterquellen und die Datei `manifest.json` liegen im inneren Archiv.
