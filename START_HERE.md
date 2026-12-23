# OwnGufo · Einstieg für die nächste Sitzung

**Arbeitszweig [studio](https://github.com/Griggelor/OwnGufo/tree/studio).** Dieser Fork enthält das vollständige Projekt für Windows, die Studio-Integration, die eigene Gufo-Engine, Prüfszenarien, Build-Workflows und Messhistorie. Zur Fortsetzung reicht dieses Repo. Vorherige Chats, lokale Pfade und das frühere Entwicklungsrepo sind entbehrlich. Private Gewichte, der reale Chatverlauf sowie Feldlogs bleiben außerhalb des Repos.

[G64 als vollständiges Testpaket](integrations/stock-studio/PORTABLE.md) mit eigener Engine `9886d5d1` und Paketstand `69a14094` ist gebaut. Der [Feldtest vom 23.12.2026](integrations/stock-studio/FIELD64.md) bestätigt residente Nano-Hauptgewichte und sechs reguläre Antworten aus zwei Läufen. Im zweiten Lauf erreichten drei Folgeantworten zusammen rund 102,1 Tokens/s im Decode. Der 130k-Nachweis steht aus. Die genaue MTP-Zuteilung, CPU-Arbeit je Phase und zwei Startabbrüche im Adapter sind die nächsten Diagnosepunkte.

**Flash Next auf dem Windows-Testsystem vorerst nicht erneut starten.** Beim Betrieb mit G64 in Studio fror der gesamte Rechner ein. Nach vier erfolgreichen Antworten meldet Gufo Speicherdruck im Leerlauf. [Befund und offene Diagnose](integrations/stock-studio/FIELD64.md#7-flash-next-systemstillstand). Der Hinweis ist eine Vorsichtsmaßnahme. Das vorhandene Paket sperrt den Start technisch nicht.

1. [Status und offene Nachweise](integrations/stock-studio/STATUS.md) sowie [aktuelles Paket mit Commit und Prüfsummen](integrations/stock-studio/PORTABLE.md) lesen. Die letzten Commits und zugehörigen [Actions-Läufe](https://github.com/Griggelor/OwnGufo/actions?query=branch%3Astudio) prüfen. Eine ältere Paketnummer im Downloadbereich kann bedeuten, dass der neue Bau noch nicht verifiziert ist.
2. [G64 und erster erfolgreicher Studio-Lauf](integrations/stock-studio/G64.md), [Roadmap](integrations/stock-studio/ROADMAP.md) und [übertragbare Rulith-Erfahrungen](integrations/stock-studio/TRANSFER.md) lesen. Für G65 zuerst die effektiven Sampling- und Speicherpfade erfassen sowie die Modellstarts im Adapter klären. Der lange Agentenverlauf bleibt offen.
3. [Bedienung und Modellprofile](integrations/stock-studio/README.md), [Build- und Prüfverfahren](integrations/stock-studio/BUILD.md) und [AGENTS.md](AGENTS.md) verwenden. Zuerst `git status --short --branch`, `git remote -v` und `git log -5 --oneline` prüfen. Für einen frischen lokalen Checkout funktioniert `git clone --branch studio https://github.com/Griggelor/OwnGufo.git`. Bei vorhandenem Checkout Änderungen bewahren und den Arbeitszweig prüfen. Kein Zurücksetzen fremder Arbeit.

## Ziel und Grenzen

Windows x64, Ryzen AI MAX+ PRO 395, Radeon 8060S auf Strix Halo, gfx1151. Der Zielrechner hat 128 GiB gemeinsamen physischen Speicher, davon rund 96 GiB als dedizierter Grafikspeicher und 32 GiB für Windows. Die HIP-Gesamtangabe kann einen geteilten Anteil enthalten. Eine Sitzung, 262.144 Kontextplätze, lokale Modelle. Hauptfall ist NemoChonk Nano 95B A7B Preview UD-Q4_K_XL in zwei Teilen, Q8_0-MTP und BF16-Bildprojektor. Die ursprüngliche F16-Vorauswahl war inkompatibel. Die [Bedienung](integrations/stock-studio/README.md) nennt die Dateien und Samplingwerte. G64 ändert Sampling und Modellgewichte nicht.

Ziel ist ein verlässlicher lokaler Agent mit **mindestens 2.000 frischen Eingabetokens/s und 50–70 Ausgabetokens/s im selben korrekten Lauf bei rund 130k Kontext mit Bildern**. Die Zeit bis zur nachweislich erledigten Aufgabe zählt. Bei Werkzeugen immer den tatsächlichen Effekt zurücklesen. Präfix, Kürzungen, Bildreihenfolge, TTFT und Akzeptanz aus dem Log kontrollieren. Die frühere manuell bestätigte ausgebliebene Speicherung bei Nano konnte ohne die verlorenen Tool Calls nicht kausal zugeordnet werden. Simulation, erfolgreicher Template-Test und echter Schreibvorgang sind verschiedene Nachweise. Für Fehlerfälle ausschließlich synthetische oder isolierte Testdaten verwenden.

Nano hat Vorrang. Für Flash Next hat die Absturzdiagnose vor weiteren Leistungstests Vorrang. Qwen4 separat prüfen. Muse bleibt vorerst zurückgestellt. Der frühere Rulith-Pfad liefert Vergleichswerte und Experimente für Lookup, adaptive Draftbreiten, Verifikation, lange Präfixe und Werkzeugzuverlässigkeit. [Lemonade-Messungen](integrations/stock-studio/FIELD62.md) und [Quellenvergleich](integrations/stock-studio/STRIX62.md) sind Referenzen mit abweichenden Lasten. Archivierte Entwürfe und alte Downloadlinks sind keine Voraussetzungen.

## Architektur und Code

| Aufgabe | Stelle |
| --- | --- |
| Standard-Ordnerwahl im unveränderten Unsloth Studio | [Windows-Starter](integrations/stock-studio/host.cpp) unter dem Dateinamen `hip/llama-server.exe`, alternativ `hip/Gufo-Direct.exe` |
| Nur lokaler HTTP-Adapter, Authentifizierung, Studio-Parameter, Kontext, SSE und Abbruch | [bridge.py](integrations/stock-studio/bridge.py), [win_guard.py](integrations/stock-studio/win_guard.py) |
| GGUF-Profile, Drafter, Projektorauswahl | [gufo_model.py](integrations/stock-studio/gufo_model.py), [vision.py](integrations/stock-studio/vision.py) |
| Tatsächliche Inferenz in `hip/gufo/gufo.exe` | [Nano-Engine](src/models/nemochonk_nano/nemochonk_engine.cpp), [Platzierung](src/models/nemochonk_nano/nemochonk_residency.hpp), [Runner](src/models/nemochonk_nano/nemochonk_runner.cpp) |
| Modellkonforme Tokenzählung und Chat-Durchsatz | [InferenceBackend](src/serving/text/inference_backend.cpp), [OpenAI-Chat](src/serving/api/openai_chat.cpp) |
| Build, Verpackung und Diagnose | [Workflows](.github/workflows), [Paket](integrations/stock-studio/package.py), [Prüfprogramme](integrations/stock-studio/checks) |

Studio bleibt unverändert. Die Auswahl erfolgt über den vorhandenen benutzerdefinierten llama.cpp-Ordner. Gufo führt Modell, Scheduler, KV-Cache, Template und spekulative Dekodierung selbst aus. Der Direktstart eignet sich zum Eingrenzen. Die G63-Serie nutzte vorgebaute Engines. G64 ist der erste eigene native Windows-Bau. Bei späteren reinen Adapteränderungen nur die geänderten Skripte liefern. Bei Änderungen der Engine oder des Starters ein vollständiges, getrennt entpackbares Paket erzeugen.

## Zusammenarbeit und Nachweise

- Auf Deutsch arbeiten, bei umfangreichen Aufgaben unabhängige Teilprüfungen sparsam parallelisieren. Bevorzugt GPT-6 Luna oder GPT-6.1 Terra, GPT-6.3 Astra Mittel nur für besonders anspruchsvolle unabhängige Aufgaben mit klarem Vorteil. Keine rekursive Delegation, kein Sol oder Astra High und höher. Bei fehlenden geeigneten Modellen selbst bearbeiten. Architektur, Integration und Endkontrolle beim Hauptagenten belassen.
- Fragen nach Messwerten anhand der tatsächlich abgeschlossenen Anfragen beantworten. Erfolgreicher Build, synthetische Probe, echte Geräteinferenz und korrekte Werkzeugwirkung getrennt ausweisen. Keine privaten Chats, Logs, Zugangsdaten, Modellgewichte oder persönlichen Pfade veröffentlichen.
- Nach jeder Runde in diesem Repo Befund, Entscheidung, betroffene Pfade, Tests, offene Risiken, Paketstand und nächsten Schritt nachtragen. Erprobte Varianten und Rückwege erhalten. `main` trägt nur die Wegweiser in README und AGENTS.md und dient dem Abgleich mit Gufo. Beim Synchronisieren die beiden Verweise bewahren. Native Änderungen nur auf `studio` entwickeln. Übertragbare Änderungen nach technischer Prüfung separat für Upstream vorbereiten. Keine automatische PR-Eröffnung.
