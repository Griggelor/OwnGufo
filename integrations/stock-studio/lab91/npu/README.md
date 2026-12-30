# Nano Q8 · Zwei gemeinsame Eingabebereiche

30.12.2026 · [G82R3](../../G82R3.md) · [Vorversuch zu Speicherbedarf und Rundung](../../lab89/npu/README.md)

**Ergebnis auf der CPU.** Im Gufo-Plan für Nano werden dieselben zwei Teile der Eingabe auf je acht Streams kopiert. Ein gemeinsamer Bereich pro Teil genügt im geprüften Adressmodell. Bei Qwen4 mit nur einem Teil teilt Gufo die Eingabe bereits. Der Versuch ändert weder die installierte Dispatch-Bibliothek noch den Server.

| Eine Projektion mit 4.096 Zeilen | Eingabe A vorher → Versuch | Ausgabe C | Summe A + C vorher → Versuch | Geplante Aufrufe |
|---|---:|---:|---:|---:|
| Nano MQA, K 3.072, N 4.736 | 204 → 25,5 MiB | 296 MiB | 500 → 321,5 MiB | 19 → 19 |
| Nano ohne Q, K 3.072, N 640 | 204 → 25,5 MiB | 40 MiB | 244 → 65,5 MiB | 13 → 3 |
| Qwen4, K 2.048, N 9.216 | 17 → 17 MiB | 288 MiB | 305 → 305 MiB | 19 → 19 |

Gezählt werden die summierten Bereiche der Host-Synchronisation über alle Aufrufe. Die beiden vorhandenen 16-MiB-Puffer bleiben gleich groß. Die 16 Streams lesen weiterhin ihre Daten. Bei der vollständigen Nano-Projektion begrenzt die Ausgabe die Gruppierung. Weder ein um 178,5 MiB geringerer VRAM-Bedarf noch eine entsprechend geringere Buslast oder bessere Tokenrate folgen daraus.

## Umsetzung und Gegenprobe

[check.py](check.py) prüft beide Quellen aus Gufo 4da5cd87 per Hash. Der Versuch verwendet den tatsächlichen [Hostplan und Datenpacker](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/platform/npu/q8_gemm.cpp) und extrahiert die Adressformel aus der [IRON-Beschreibung](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/platform/npu/kernels/q8gemm/q8gemm.py). Der Versuch ersetzt die 16 Kopien durch zwei, unterbindet die Replikation und bildet zur Entwurfszeit Stream 0–7 auf die erste und 8–15 auf die zweite Eingabe ab. Bei einem Teil bleibt der Abstand null. Die Variante weist mehr als zwei Teile vor dem Packen ab.

[Der Prüfer](fanout.cpp.in) vergleicht bei 1, 7, 8, 9, 511, 512, 513 und 4.096 Zeilen alle adressierten Eingabebytes und Skalen, Gewichtsarena, Reihenfolge, Ausgabegrößen und Grenzen beider Puffer. Die Daten enthalten unterschiedliche Skalen und Nullzeilen. Kontrolliert werden auch zwei absichtlich falsche Zuordnungen. Die bisherige Schrittweite überschreitet bei Nano den verkleinerten Bereich. Die gemeinsame Adresse für alle Streams liefert falsche Daten für die zweite Hälfte. Eine bloße Änderung am Host wäre fehlerhaft.

Lokaler Lauf mit GCC, ASan und UBSan in 11,85 s einschließlich Kompilierung, 24 Kombinationen und Ablehnung von K 4.128. LeakSanitizer lokal unter ptrace abgeschaltet. Für den GitHub-Hostlauf gilt die Standardeinstellung.

```sh
python3 -I -B lab91/npu/check.py "$CLEAN"
```

**Vor einer Übernahme.** Einen eigenständig gekennzeichneten Satz aus Host, Dispatch-DLL und XCLBIN erzeugen. Ein fehlerhaft gemischter Satz muss vor dem ersten Aufruf abgewiesen werden. Die generierten Adressen prüfen, danach getrennte Referenzrechnungen mit wechselnden Eingaben und echtem XRT unter Windows. Auch konkurrierende GPU-Arbeit, Synchronisation, gepinnte Hostseiten und Ergebnisqualität messen. Die bekannte Skalenrundung beim Q8-Packen bleibt erhalten. Bytegleichheit mit diesem Packer belegt keine numerische Gleichheit mit der reinen GPU. Kein zweiter kompletter Gewichtssatz und kein SSD-Streaming.
