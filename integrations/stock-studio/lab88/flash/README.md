# Labor 88 · Flash Next bleibt gesperrt

Der [Feldbericht G64, Abschnitt 7](../../FIELD64.md#7-flash-next-systemstillstand) belegt hohen systemweiten Speicherdruck und einen harten Neustart. Die Ursache bleibt offen. Der [Adapter](../../bridge.py#L1172-L1182) beendet den Offline-Plan vor der Startprüfung und verweigert dem Flash-Profil den Modellstart. Ein direkter nativer Aufruf außerhalb dieses Adapters fällt nicht unter dessen Schutz. Kein Flash-Test auf dem betroffenen Rechner, auch mit kleinerem Kontext, anderem Drafter oder deaktivierten Checkpoints.

## Was die Reihenfolge ausschließt

Vier Chats endeten regulär, zuletzt um 00:59:36. Nach der Vorlagenverarbeitung bis 00:59:50 stehen nur noch die Warnungen um 01:00:19 und 01:00:22 im überlieferten Serverlog. Der [Scheduler](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_generation_scheduler.cpp#L2695-L2750) ruft bei leeren Listen [Idle](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/text_model_runner.cpp#L1869-L1881) auf. Die [Cache-Freigabe](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/serving/text/component_text_cache.cpp#L4316-L4368) berichtet die vorab entnommene Stichprobe. 3,995 und 3,422 GiB frei sind daher keine Messungen unmittelbar nach der jeweiligen Entlastung. Nach der zweiten fehlen Messpunkt und reguläres Prozessende. Die 15,7 GB Shared überlappen mit dem RAM. Die 100 % SSD-Aktivität identifizieren weder Auslagerung noch N-Gramm-Zugriffe.

Die Quellen belegen keinen weiteren Modell-Prefill, kein OOM und keinen Abbau unmittelbar vor dem Hänger. Verlorene Schlusszeilen sind möglich. Die Zuordnung beruht auf dem bereinigten Bericht und dem überprüften Code, ohne erneute Sichtung privater Rohprotokolle.

## Offline-Test

Ab diesem Ordner mit Python 3 und g++ unter Linux ausführen. Die zwei Varianten verwenden kleine statische CPU-Puffer und laden weder HIP noch GGUF.

```sh
python3 -I -B check.py
python3 -I -B check.py --g82
```

Optional gleicht `--source PFAD_ZUR_DFLASH2_CPP` die Ausschnitte mit dem jeweiligen unveränderten Quelltext ab. [G64](https://github.com/Griggelor/OwnGufo/blob/9886d5d175e40cac27d8c199f3ec2a4427e64595/src/families/qwen/qwen4exp_engine/dflash2.cpp#L138-L157) und die [G82-Quellbasis](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.cpp#L139-L160) unterscheiden sich im vorangestellten Zählzweig. Der Test betrachtet den Pfad mit echtem Allokationsauftrag. Der [Sitzungscode](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/families/qwen/qwen4exp_engine/dflash2.cpp#L391-L439) stimmt überein. Auszüge unter MIT, siehe LICENSE.

Den G82-Pin zusätzlich gegen das Manifest und die kumulative Transformation von `native82/apply.py` geprüft. Der transformierte Quelltext mit SHA-256 `9dc4b47bb6cafc4853fff80397fcb20b2020f78f4b326bd9460c6b806e6f29fb` enthält dieselben geprüften Abschnitte mit den Allokationsaufrufen über `strict68::Device` und `strict71::Pin`. Die Tests ersetzen deren Ergebnis durch simulierten Erfolg oder Fehler. Kein Binärnachweis.

| Beobachtung | Befund und Gegenprobe |
| --- | --- |
| `registry_orphans=1` | Bestätigter Ausnahmefehler im Ladepfad. `Dflash2::Open` ruft `Impl::Alloc` auf. Scheitert die erste Vektorallokation mit `std::bad_alloc` nach erfolgreichem Geräteauftrag, fehlt dem Destruktor der Zeiger. Die Gegenprobe gibt ihn vor dem erneuten Werfen zurück. Ein regulärer Erfolg und eine abgelehnte Geräteallokation bleiben ausgeglichen. Der G64-Ladevorgang war bereits erfolgreich und vier Antworten folgten. Dieser Fehler erklärt den späteren Stillstand nicht. |
| `stale_view=1` | Nach Fehler der Host-Tabelle gibt `NewState` den Geräteblock frei, lässt abgeleitete Zeiger im Ausgabestatus stehen. Das Zurücksetzen wie im Ereignisfehlerfall beseitigt die ungültige Sicht. Kein doppeltes Freigeben und kein belegter Zugriff auf diese Zeiger. Geräte-, Host- und Ereignisfehler sowie zweimaliges Aufräumen geprüft. |
| `pending_at_release=1` | Absichtlich unterstellte offene Arbeit erreicht den ersten Freigabeaufruf in `FreeState`. Bei zuvor bestätigtem Abschluss bleibt der Marker null. Diese Probe kennt weder implizite Treibersynchronisation noch sämtliche Aufrufer. Sie weist keine reale Überschneidung nach. `Impl` wartet separat auf Upload-Abschluss, der Executor auf ausstehende N-Gramm-Leser. Das ist keine umfassende Garantie für alle Streams. |

Ein grüner Test reproduziert die drei Ausgangsbeobachtungen und die drei Nullen der isolierten Gegenprobe. Die Varianten entstehen in temporären Ordnern. Für G82R2 ist die Absicherung der Vektorerweiterung in [revision2.py](../../native82/revision2.py) enthalten und [getrennt geprüft](../native/README.md). Der Test mit --g82 verwendet den Ausgangsstand vor der R2-Änderung. Die übrigen Eingriffe sind nur Gegenproben. Zusätzliche Synchronisation erst nach Prüfung der tatsächlichen Besitzer und Abhängigkeiten festlegen.

## Relevante Fremdänderungen am 29.12.2026

- [Gufo #2690](https://github.com/gufo-org/gufo/pull/2690/files) reserviert unter Windows die abweichenden Geräteadressen registrierter Cache-Seiten und weicht bei Konflikten auf Host-Allokation aus. Das gemeldete Fehlerbild betrifft fehlerhafte Checkpoint-Kopien und nicht endliche Logits. Keine solche Meldung in G64. Die [Simulation der Registrierung](../alias/README.md) prüft nun den Rückfall. Reales Rücklesen auf Windows bleibt offen.
- [Gufo #2688](https://github.com/gufo-org/gufo/pull/2688/files) ergänzt DFlash2-Gewichte und Host-Anteile in der Bilanz, rundet den Sitzungsbedarf auf die Geräteheap-Größe und ändert die Kandidatenauswahl. Bei Übernahme zuerst Kopfvariante und tatsächliche Zusatzkosten im Offline-Plan unterscheiden. Eine Bilanzkorrektur schafft keine physische Reserve. Inzwischen sind beide Änderungen upstream integriert. Die [Nachprüfung der Abmeldung](../../lab89/checkpoints/README.md) lässt die Freigabe offen.
- [Crucible #640](https://github.com/jaedync/crucible-strix-halo/pull/640/files) ergänzt Rücknahme bei fehlgeschlagenem Aufbau und Synchronisation vor Freigaben. Die dortige Engine unterscheidet sich von Gufo. Der harte Neustart garantiert keinen Destruktoraufruf. [#641](https://github.com/jaedync/crucible-strix-halo/pull/641/files) verweigert unter anderem negative Reserve- und Cachewerte. Die Eingangskontrolle löst keinen während der Laufzeit wachsenden Speicherdruck.

## Prüfergebnis und Grenzen

Linux x86-64, Python 3.12.16, g++ 14.2.0. Beide Quellabgleiche mit `--sanitize` und `ASAN_OPTIONS=detect_leaks=0` bestanden in 3,22 und 3,32 Sekunden. Pro Basis acht Szenarien je Ausgangsstand und Gegenprobe. Adress- und Undefined-Behavior-Sanitizer ohne Befund. Der erste Lauf scheiterte am in der Umgebung nicht nutzbaren LeakSanitizer. Die simulierten Ressourcen werden mit eigenen Zählern geprüft. Absichtliche Änderung des Vektoreintrags in einer Quellkopie wurde abgewiesen. Ab `integrations/stock-studio` bestanden zusätzlich alle 33 Tests von `python3 -B -m unittest test_flash70 test_flash72 test_flash73 test_flash80r test_flash81` in 1,770 s ohne Überspringen.

Für die Ursachenklärung nur vorhandene, bereinigte Windows-Ereignisse zu Speichererschöpfung und Anzeigeausfällen zeitlich abgleichen. Verfügbare Commit-Reserve, Shared- und dedizierte Belegung pro Prozess, Cache- und Seitenfreigaben vor und nach den Warnungen trennen. Falls diese Daten fehlen, bleibt die Zuordnung offen. Keine Freigabe ohne belegte Ursache, wirksame Abhilfe und gesonderte Entscheidung über einen kontrollierten Zieltest.
