# G82R2 · Native Gegenprobe

In `integrations/stock-studio` mit zwei lesbaren Quellbäumen ausführen. Links steht Gufo nach dem G82-Overlay, rechts derselbe Stand nach `native82/revision2.py`. Beide Bäume bleiben unverändert.

```sh
python3 -I -B lab88/native/check_native.py /pfad/zu/baseline82 /pfad/zu/r2
```

Der lokale Gufo-Ausgangsstand stimmte in allen sechs verwendeten Dateien bytegenau mit [4da5cd87](https://github.com/gufo-org/gufo/tree/4da5cd873eee8af0baa9ff267770fa9ea1119518/src) überein. G82 und G82R2 unterschieden sich nur in numbered_lines.hpp, engine.cpp und dflash2.cpp. Der Test erzeugt die drei Änderungen in einem temporären Verzeichnis mit LF und CRLF erneut und vergleicht die Bytes. Bei einer Mutation der letzten Eingabedatei sowie beim zweiten Anwenden muss die Vorprüfung ohne Schreibzugriff auf die Zieldateien abbrechen. Das belegt keine Atomarität bei späteren E/A-Fehlern.

| C++20-Gegenprobe | G82 | G82R2 |
|---|---:|---:|
| Windows-Zeilen korrekt normalisiert | nein | ja |
| Fehlbetrag pro spekulativer Qwen4-Sitzung in Bytes | 1.503.232 | 0 |
| Offene Geräteobjekte nach injizierter Ausnahme im Testmodell | 1 | 0 |

- **Copy-Ansicht.** Der Test verwendet den kompletten Header. Zwei Zeilen reichen nicht. Nummernsprünge, Tabulatoren, Pfeile, leere Zeilen, Einrückungen und gemischte Enden bleiben unterscheidbar. Ein letztes CR ohne LF bleibt erhalten. Zwei gültige CRLF-Blöcke im selben Aufruf erzeugen genau ein Ereignis. [ExtendLineView](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/engine_text.cpp#L74-L99) baut diese Ansicht aus dekodierten Tokens auf. Das Ereignis belegt die Erzeugung eines Blocks, die spätere Auswahl und Akzeptanz sind offen.
- **Heap.** Der Test kompiliert die Originalfunktionen StateBytes und SessionBytes, die CountingSink-Logik, den Aufruf beim Laden und die [Berechnung vor PlaceNgramTable](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/runner.cpp#L1230-L1251). Mit [Qwen4-Geometrie](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2_shape.hpp) ergeben sich 27.856.896 Rohbytes und 29.360.128 Heapbytes. Geprüft sind die Rundungsgrenzen, autoregressive und spekulative Sitzungen, fehlender Drafter, mehrere Sitzungen und Sättigung. Die präzisere Planung spart für sich genommen keinen Speicher. SessionBytes fließt auch in ResourceClaim und FitCopyRows ein.
- **Eigentum.** Originale Alloc- und Destruktorlogik, echte std::vector-Erweiterung mit gezielt werfendem Allokator. Geräteoperationen sind Zähler mit Identitätsprüfung. Das zweite Objekt muss bei std::bad_alloc sofort zurückgegeben werden. Erstes und nach der Ausnahme registriertes Objekt müssen bis zur regulären Freigabe bestehen bleiben. Getrennte Kontrollen für Zählpfad und fehlgeschlagene Geräteanforderung.

Linux, GCC 14.2, C++20, UBSan, 4,76 s vor Ergänzung des langen Kopiertests. Drei erwartete Abweichungen im Vergleichsstand, drei korrigierte Ergebnisse im R2-Lauf. Beide Zeilenendvarianten und die Ablehnungen bestanden. Keine Warnung, kein Abbruch. Kein HIP-, Windows-, Modell-, Logit- oder Flash-Next-Lauf. Executor, Vision, Hostreserve, Gerätezugriffe und Tokenisierung wurden nicht real ausgeführt.

## Kopie über Zeilengrenzen

[lookup.cpp](lookup.cpp) verwendet die unveränderte Klasse PromptLookup aus dem Pin und die jeweilige Variante von StripNumberedLines. 1.000 aufsteigend nummerierte Zeilen, vier Trennzeichen, eindeutige Schlüssel am Zeilenende. Die erwartete LF-Antwort entspricht 130.000 Bytes. Jedes Byte ist im Test eine synthetische Token-ID. Es gibt weder einen GGUF-Tokenizer noch einen akzeptierenden Verifizierer.

| Ansicht | Index vor R2 | Index R2 | Exakt passende nächste sieben Bytes vor R2 | Exakt passend R2 |
|---|---:|---:|---:|---:|
| LF | 129.999 | 129.999 | 999/999 | 999/999 |
| CRLF | 130.999 | 129.999 | 0/999 | 999/999 |

In allen vier Durchgängen fand die Suche 999 passende Schlüssel. Die ursprüngliche Windows-Ansicht schlug danach ein CR vor, wo die Referenz LF erwartet. Die zusätzliche Sperrprobe verbietet alle Quellen. Dann liefert die Suche keinen Vorschlag. Das Ergebnis gilt für diese konstruierten Zeilenübergänge und belegt weder eine Akzeptanzrate im Zielmodell noch einen Durchsatzgewinn.
