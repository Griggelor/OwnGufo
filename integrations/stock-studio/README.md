# G64 · OwnGufo in unverändertem Unsloth Studio

Windows x64 · Radeon 8060S / gfx1151 · Einzelplatztest · Engine-Stand im Paketmanifest

[Paket und Prüfsummen](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/PORTABLE.md) · [Roadmap](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/ROADMAP.md) · [Teststand](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/STATUS.md)

G64 ist das erste Paket mit eigener Windows-Engine aus OwnGufo. Die neue Speicherprüfung betrifft Nano auf Strix Halo. Die kurze Durchsatzzeile und die Tokenzählung betreffen den Studio-Betrieb. BF16-Auswahl, automatisches `--spec-default` und der Nano-Langkontext-Fix [#2331](https://github.com/gufo-org/gufo/pull/2331) bleiben erhalten. [Was G64 ändert und wie wir es prüfen](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/G64.md).

**Flash Next auf dem Windows-Testsystem vorerst nicht erneut starten.** Beim Betrieb mit G64 in Studio fror der gesamte Rechner ein. [Befund und offene Diagnose](FIELD64.md#7-flash-next-systemstillstand). Der Hinweis ist eine Vorsichtsmaßnahme. Das vorhandene Paket sperrt den Start technisch nicht.

## Start in Unsloth Studio

1. Das Actions-Archiv und das enthaltene ZIP vollständig in einen **neuen Ordner** entpacken. Das bisherige Paket behalten. Die Dateien unter `hip` gehören zusammen. Keine DLLs austauschen.
2. Andere lokale Modellserver mit demselben großen Modell entladen, darunter Lemonade. Im vorhandenen Studio-Dialog für den benutzerdefinierten llama.cpp-Ordner **`hip`** wählen. Der darin enthaltene Starter heißt für Studio `llama-server.exe`. Die eigentliche Inferenz übernimmt `gufo/gufo.exe`. Es gibt keinen neuen Eintrag im Engine-Menü.
3. Das **lokale** Nano UD-Q4_K_XL auswählen. Einen parallelen Slot, GPU-Offload Auto oder vollständig, KV und Flash Attention Auto, Vision aktiv, keine eigenen Serverargumente, kein eigenes Template und keinen zusätzlichen Studio-Drafter einstellen. Gufo lädt Q8_0-MTP selbst. Für den Langtest 262144 Kontext explizit setzen. Die Automatik im Adapter wählt bei `-c 0` denselben Wert. Kleinere positive Vorgaben bleiben erhalten.
4. Zum Vergleich mit den Gufo-Vorgaben die tatsächlich gesendeten Werte prüfen. Temperatur 1, Top-k 0, Top-p 1, Min-p 0,005, Wiederholungsfaktor 1, Presence und Frequency jeweils 0. Der Adapter ersetzt keine gesetzten Samplingwerte.
5. Im Studio-Log auf `G64 ready` und `G64 input_tokens` achten. Bei Nano mit ausreichend VRAM erwarten wir `event=expert_placement build=G64 source=dedicated_vram mode=resident` und `allocation_fallback=0`. Nach der Antwort nach `event=studio_speed` und `event=studio_cpu phase=chat` suchen. `engine_cores` und `adapter_cores` zeigen die mittlere Zahl belegter logischer Kerne. Die Kennzahlen gelten nur für diesen Aufruf.
6. Bei Problemen das Modell entladen und den bisherigen Ordner wieder auswählen. Das Paket schreibt weder in Studio noch in dessen Einstellungen.

Vorhandene Dateien, jeweils aus demselben Nano-Repository, ohne Umbenennen verwenden. Der Projektor und das MTP-Modell dürfen neben den Teilen oder eine Ebene über dem Ordner `UD-Q4_K_XL` liegen.

- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00001-of-00002.gguf`
- `NemoChonk-Nano-95B-A7B-Preview-UD-Q4_K_XL-00002-of-00002.gguf`
- `mtp-NemoChonk-Nano-95B-A7B-Preview-Q8_0.gguf`
- `mmproj-BF16.gguf`

## Updates

Für G64 ist ein kompletter Wechsel nötig. Spätere reine Skriptupdates kommen separat. Dann bei entladenem Modell die angegebene Vollversion kopieren und das kleine Archiv darüber entpacken. Es enthält nur geänderte Skripte unter `hip/runtime`. Bei einem Fehler zum unveränderten Ordner zurückwechseln. Die Vollversions-Prüfsummen gelten für den ursprünglichen Stand.

## Falls Studio mmproj-F16.gguf auswählt

Der häufigste Fall beim Wechsel von llama.cpp ist ein Ordner mit beiden Projektoren. G64 prüft den ersten Attention-Tensor. Bei der lokalen Standarddatei `mmproj-F16.gguf` mit echtem F16-Gewicht nutzt der Studio-Adapter automatisch die eindeutig passende `mmproj-BF16.gguf` aus dem Modellordner. Die Auswahl erscheint als `G64 projector=mmproj-BF16.gguf attention=BF16`. Studio unterscheidet in der Kommandozeile keine manuelle und automatische Auswahl derselben Standarddatei. Anders benannte und externe Dateien sowie der Direktstart werden nicht umgeleitet.

Fehlt die Datei, [Nano-Projektor aus dem von Gufo festgelegten Unsloth-Stand herunterladen](https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF/resolve/25d0e9572ce7fec24a70273d1b1e745f5f052290/mmproj-BF16.gguf). Neben die MTP-Datei im zugehörigen Nano-Ordner legen. Die vorhandene F16-Datei kann bleiben. Umbenennen ändert das Format nicht. Die [Gufo-Vorgabe](https://github.com/Griggelor/OwnGufo/blob/studio/src/models/nemochonk_nano/models.lock.json) nennt 3.375.479.264 Bytes und SHA-256 `6bbdcc3e5c69bc909d19fbd9f7eaaf35096018354398ec723198d932b0b1087b`. Der Adapter lädt keine Gewichte herunter. Gufo prüft nach der Vorauswahl alle weiteren Tensoren.

## Weitere lokale Modelle

Für den gleichen Ordnerwähler und den Direktstart erkennt der Adapter zusätzlich drei Profile aus den Gufo-Manifesten. Jeweils das erste Teilstück auswählen. Modell, alle Teile und der eigene BF16-Projektor müssen lokal vorhanden sein. DFlash2 wird im Modellordner, neben den Teilen oder in den Unterverzeichnissen `DFlash2` und `dflash` gesucht. MTP darf auch in `MTP` liegen. Fehlt DFlash2 und ist ein passender MTP-Kopf vorhanden, verwendet der Adapter bei den beiden Q4-Profilen diesen. Die Auswahl erscheint im Log. Ein fehlender oder mehrdeutiger Pflichtbestandteil führt zum Abbruch.

| Profil und Direktalias | Hauptdateien | Drafter |
|---|---|---|
| [Flash Next](https://github.com/gufo-org/gufo/blob/v0.44.0/src/models/qwen38_flash_next/extension.json) · `gufo-flash-next` | Qwen3.8-Flash-Next UD-Q4_K_XL, vier Teile | `Qwen3.8-Flash-Next-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen3.8-Flash-Next-shared-Q8_0.gguf` |
| [Qwen4](https://github.com/gufo-org/gufo/blob/v0.44.0/src/models/qwen4_35b_a3b/extension.json) · `gufo-qwen4-q4` | Qwen4-35B-A3B UD-Q4_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` oder `mtp-Qwen4-35B-A3B-Q8_0.gguf` |
| `gufo-qwen4-q8` | Qwen4-35B-A3B UD-Q8_K_XL, zwei Teile | `Qwen4-35B-A3B-DFlash2-Q4_K_M.gguf` |

Die genauen Basenamen stehen in [gufo_model.py](https://github.com/Griggelor/OwnGufo/blob/studio/integrations/stock-studio/gufo_model.py). Die Nummerierung lautet etwa `-00001-of-00004.gguf`. Pro Modellfamilie ein eigener Ordner für den jeweiligen Projektor. Ein vorhandenes EXL3-Modell kann so nicht geladen werden. Die oben beschriebenen Nano-Samplingwerte gelten nur für Nano.

## Optionaler Direktvergleich

Bei entladenem Modell `hip/Gufo-Direct.exe` doppelklicken. Das erste GGUF-Teilstück im Windows-Dateidialog wählen. Im normalen OpenAI-kompatiblen Anbieter von Studio `http://127.0.0.1:8091/v1` und Modell `gufo-nano` wählen. Gufo ignoriert den API-Schlüssel. Wenn die Oberfläche einen Wert verlangt, einen Platzhalter verwenden. Keine Zugangsdaten eintragen. Fenster zum Entladen schließen. Dieser Weg lässt Gufo HTTP selbst bedienen und umgeht die Übersetzung und die zusätzliche Zählung des Ordnerwegs.

## Was G64 beim Start übernimmt

- Studio kann im Modus Auto [`--spec-default` ohne Wert senden](https://github.com/unslothai/unsloth/blob/28affbc99932c51de59b0bb4809c0f0a12edd060/studio/backend/core/inference/llama_cpp.py#L57553-L57557). Bei Nano erscheint dann `G64 studio_spec=default draft=mtp`. Wenn die Option ausbleibt, gilt weiterhin das native Profil. Die Abwesenheit des Schalters signalisiert dem Adapter kein verlässliches Abschalten von MTP. Die Auswahl der spekulativen Dekodierung in Studio auf Auto lassen. Explizite llama.cpp-Strategien wie `--spec-type ngram-simple` sind inkompatibel.
- Startwerte aus [`--chat-template-kwargs`](https://github.com/unslothai/unsloth/blob/28affbc99932c51de59b0bb4809c0f0a12edd060/studio/backend/core/inference/llama_cpp.py#L16127-L16138) gelten für die Chat-Eingabe und deren Zählung. Zulässig sind `enable_thinking`, `preserve_thinking` und `reasoning_effort` gemäß [Gufo](https://github.com/gufo-org/gufo/blob/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa/docs/internal/server.md#L446-L475). Angaben im einzelnen Aufruf haben Vorrang. Der Direktstart reicht HTTP unmittelbar an Gufo.
- Die neue Versionskennung muss im Log auftauchen. Bei `G63 Unsupported Studio option` läuft noch ein alter Starter oder eine alte Laufzeit. Den ausgewählten Ordner kontrollieren und das Modell neu laden.

## Grenzen des Tests

- Beide Wege binden nur an die lokale IPv4-Adresse. Der Studio-Ordnerweg verlangt den pro Start von Studio gesetzten Schlüssel. Der interne Gufo-Port und der direkte Vergleichsport haben keine eigene Authentifizierung. Nur auf einem vertrauenswürdigen Einzelplatz nutzen. Die Echtzeitprüfung des Kindprozesses schützt vor einer Portverwechslung.
- Die Zählung betrifft genau die an den Adapter übergebene Eingabe. Was Studio vorher zusammenfasst oder entfernt, kann der Adapter nicht rekonstruieren. Für den Vergleich Kontextanzeige, Bilder und Werkzeugergebnisse kontrollieren. Die Zählzeit wird separat ausgewiesen. Gufo begrenzt die Ausgabe auf den freien Kontext. Kein automatischer Neuversuch durch den Adapter.
- Ein aktiver Logit-Bias, angefangene Assistentenantworten, Slot-Dateien, `/detokenize`, mehrere parallele Nutzer und eigene Vorlagen werden nicht unterstützt. Gufo entscheidet über Batch, Threads, KV-Format, GPU-Fit und Template. Studio kann automatisch eine temporäre Vorlage übergeben. Dann meldet der Adapter die Verwendung der eingebauten Gufo-Vorlage im Log. Studio-Anzeigen für llama.cpp-Spezialoptionen sind keine Messung ihres Einsatzes in Gufo.
- Modellnamen und GGUF-Kopf werden vor dem Start geprüft. Die vollständige Kompatibilität der Gewichte prüft die Engine. Für Muse und nicht aufgeführte Profile vorerst den bisherigen Ordner wieder auswählen.
- Windows-Tests mit simulierten Antworten prüfen die Schnittstellen. Reale Studio-, HIP-, Agenten-, Vision- und Langkontextläufe bleiben gesonderte Abnahmeschritte. Keine produktiven Schreiboperationen als Ersttest.

[OwnGufo-Quellen](https://github.com/Griggelor/OwnGufo/tree/studio) · [Windows-Prüfung](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio)
