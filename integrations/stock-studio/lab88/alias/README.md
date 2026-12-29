# Labor 88 · Windows-Adressen im HIP-Cache

**Empfehlung am 29.12.2026.** [Gufo #2690](https://github.com/gufo-org/gufo/pull/2690) ist offen. Die Korrektur ist für den Windows-Cache relevant. Vor einer Übernahme den Rückfall unter dem bestehenden HostLock erneut gegen die eigenen Grenzen prüfen. Kein Eingriff in Engine, Paket oder Systemkonfiguration. Der Shared-Stopp bei Qwen4 und das spätere Prozessende sind dadurch nicht erklärt.

## Befund am Code

Beim [Pin 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/runtime/hip/committed_backing.cpp#L25-L56) registriert die Engine anonyme Seiten, ohne die vom Gerät verwendete Zweitadresse im Prozess zu reservieren. Segmentidentitäten verhindern Transfers über Registrierungsgrenzen, lassen aber eine Adresse für eine andere CPU-Zuteilung frei. Laut PR kann HIP diese dann irrtümlich dem Cache zuordnen. Eine passende Kopie überschreibt Daten, eine überlange endet mit ungültigem Argument. Fremdversuch unter Windows 11, gfx1151, HIP 10.1, Qwen4 Q4 mit Bildprojektor, 12 GB Cache und gezielt niedrigen Adressen. Vier von vier Läufen fehlerhaft vor dem Fix, null von vier danach. Normal startende Prozesse liefen in beiden Varianten fehlerfrei. Zwei GPU-Tests schlugen bereits auf der Vergleichsbasis fehl. Kein eigener Nachweis einer Fehlkopie.

[PR 1dcfdf5c](https://github.com/gufo-org/gufo/blob/1dcfdf5ce12c0704b677fb1f7d0aa254e2c9bd42/src/runtime/hip/committed_backing.cpp#L25-L90) fragt die Geräteadresse ab. Bei abweichender Adresse [reserviert Windows](https://github.com/gufo-org/gufo/blob/1dcfdf5ce12c0704b677fb1f7d0aa254e2c9bd42/src/platform/os/page_pin_windows.cpp) den Bereich ab der vorherigen 64-KiB-Grenze einschließlich Versatz. Bestehende Belegung auch im Präfix kann die Reservierung verhindern. Dann oder bei fehlgeschlagener Adressabfrage gibt der Code die Registrierung und Seiten auf und ruft hipHostMalloc. Eine fehlgeschlagene Registrierung selbst führt zum Abbruch. Bei erfolgreicher Registrierung mit identischer Adresse entfällt die Reservierung.

## Was OwnGufo zusätzlich braucht

- [G71](../../native71/apply.py) setzt in CommitPages unter StrictVRAM einen nicht rekursiven HostLock und prüft [CacheLimit](../../native71/cache.hpp). Das deckt das erste Anlegen und Wiederanlegen ab. Der Lock blockiert andere Teilnehmer derselben Sperre. Andere Prozesse und Speicherbewegungen können das Budget weiter verändern. Ein Aufruf von [strict71::Pin](../../native71/host.hpp) im Rückfall würde dieselbe Sperre erneut anfordern. Die Laborvariante prüft direkt vor hipHostMalloc nochmals CacheLimit(bytes) unter der vorhandenen Sperre. Der Aufrufer behält seine [G82-Marge](../../native82/apply.py). Die Marge wirkt außerhalb des isolierten Ausschnitts.
- [G72](../../native72/apply.py) wählt für HostAllocations unter Windows bereits direkte HIP-Pins. Die separate Segmentregistrierung in CommitPages bleibt relevant. Bei G82R1 entfallen für Qwen4 die optionalen RAM-Checkpoints. Mit Disk-Optionen kann der [RAM-off-Pfad](../../lab87/qwen_backing.py) noch 512 MiB Backing anfordern. Das allein belegt keine tatsächliche Registrierung. Nano kann weiterhin RAM-Checkpoints verwenden.
- Offen bleiben Fehler beim Abmelden. Der PR ignoriert im Rückfall das Ergebnis von hipHostUnregister und gibt die CPU-Seiten frei. Beim regulären Abbau bleibt bei Abmeldefehler die Adressreservierung stehen, die CPU-Seiten werden trotzdem freigegeben. Vor Übernahme Fehlerzustand und Eigentümerschaft klären, Rückfall bei ungeklärter Registrierung verhindern und Rückgabe separat messen. Die Probe unterstellt erfolgreiche Abmeldung.

## Gegenversuch

Ab `integrations/stock-studio` mit `python3 -I -B lab88/alias/check.py`. [Prüfprogramm](check.py) verifiziert die eingebetteten Quellausschnitte [Pin](pin.inc) und [PR](pr2690.inc) per SHA-256 und wendet die echte G82-Transformation auf beide an. Originalausschnitte von gufo contributors unter [MIT](../../../../LICENSE). [Testumgebung](harness.cpp.in) ersetzt HIP, Hostwerte, Ledger und Windows-API. Eine zweite Ausführungseinheit prüft die Sperre bei beiden Allokationen. Der Windows-Zweig der Cacheprüfung wird erzwungen. Keine echte Adressreservierung, kein Modell. Ein kurzes Segment von 128 KiB mit 4 KiB Versatz genügt.

| Variante | Fälle | Beobachtung |
| --- | ---: | --- |
| Pin und G82 | 26 | Die simulierte Konfliktadresse bleibt ungeschützt. |
| PR und G82 | 34 | Schutz oder Rückfall. Bei vier injizierten Veränderungen der Reserven erfolgen vier Allokationsversuche. |
| PR und zusätzliche Laborprüfung | 34 | Drei unzulässige Versuche abgefangen. Ein Rückgang des physischen RAM ohne StrictVRAM bleibt zulässig. |

Jeweils mit und ohne StrictVRAM. Prüfung genau an der Reserve und ein Byte darunter, Registrierungsfehler, gleiche und verschiedene Adressen sowie acht Lagen einer bereits belegten Adresse vom Byte vor dem Reservierungsanfang bis ein Byte hinter dem exklusiven Ende. Zusätzlich im PR Adressabfragefehler, gescheiterte Ersatzallokation und Abfall von freiem Commit oder physischem RAM um ein Byte nach Freigabe der kollidierenden Seiten. Kontrolliert werden Aufrufzahlen, Zuordnung der Freigaben, Lebensdauer der Reservierung und Nullsaldo. Das Weglassen des Versatzes in einer temporären Mutation fiel an der Endadresse auf.

Linux, Python 3.12.16, GCC 14.2.0, C++20 mit UBSan. 94 von 94 erwarteten Verhaltensweisen in 5,135 s, keine ausgelassen, keine Sanitizer-Meldung. Die Sollwerte für Pin und PR enthalten bewusst die nachgewiesenen Lücken. Vor einer Aktivierung bleiben der vollständige Windows-Bau, reale HIP-Rückgaben, synchroner Abbau, wiederholte Cache-Restores mit Inhaltsvergleich und die Spitzenwerte von Commit, RAM und Shared offen.
