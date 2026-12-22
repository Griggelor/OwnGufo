# Portable Windows-Version von OwnGufo bauen

Die Quelle für die Studio-Integration ist [OwnGufo, Zweig studio](https://github.com/Griggelor/OwnGufo/tree/studio/integrations/stock-studio). Die Windows-Pipeline benötigt weder einen Checkout noch ein Artefakt aus Qwen4-Rulith. `main` bleibt für Upstream-Updates frei.

## Eingänge und Prüfung

1. [Studio portable](../../.github/workflows/studio-portable.yml) startet beim Push der überwachten Python-, Host-, Workflow- oder Engine-Dateien auf `studio`. Reine Dokumentationsänderungen erzeugen kein neues Windows-Paket. Die [Windows-Prüfungen](../../.github/workflows/studio-checks.yml) laufen im Fork. Das umfasst einen Test mit echten Windows-Prozessen, simuliertem Modellserver, Authentifizierung, SSE, Beendigung, Portbesitz, MTP/DFlash2 und eine separate synthetische MCP-Probe mit Schreibvorgang und Rücklesen.
2. Für den ersten Vergleich mit G63c prüft die Pipeline die Quellstände der Engine und die Verfügbarkeit des [Windows-Eingangsarchivs](https://github.com/gufo-org/gufo/actions/runs/51052066626/artifacts/17545885841) von [0c2b935](https://github.com/Griggelor/OwnGufo/tree/0c2b9356f51c1a3fa84124d604e5b51604bdd6fa). Die SHA-256 lautet `9f4234ceb876d2a1e820a52972aef0dcc395e953be1ff92933bdf8f8abb76f42`. Dieser Eingang stammt von Gufo, die bisherigen Studio-Pakete werden nicht benötigt.
3. Sobald die Referenz abgelaufen ist oder sich die geprüften Quellbäume bzw. CMake-Dateien ändern, ruft die Pipeline den [nativen Windows-Bau des Forks](../../.github/workflows/windows-build.yml) mit `part: bundle` auf. Dieser erzeugt Gufo für gfx1151 aus dem aktuellen Zweig. Der Paketjob prüft den Zweigstand, die Artefakt-ID und den von GitHub gemeldeten Digest. Wenn sich der Zweig währenddessen verschiebt, muss der Lauf auf dem aktuellen Commit wiederholt werden. Die Quelle der Engine steht im Manifest und in `hip/runtime/gufo-revision.txt`. Einen Quellenwechsel bei Leistungsmessungen gesondert ausweisen.
4. [package.py](package.py) prüft Eingangsdigest, Dateiliste, Dateigrößen, Lizenzen und die eingebettete Python-Laufzeit 3.14.11. Der Workflow kompiliert den [Windows-Starter](host.cpp) mit MSVC 2022 x64. Die beiden Startwege verwenden dieselbe Binärdatei. Nur ein separates Testverzeichnis erhält das simulierte Backend. Die tatsächliche Gufo-CLI bestätigt die benötigten Optionen. Der Build öffnet das fertige Archiv erneut und prüft alle Dateihashes. Artefaktaufbewahrung 30 Tage.
5. [Paketliste](PORTABLE.md) nach erneutem Download abgleichen. [Gerätetests](ROADMAP.md) folgen separat. Die Auslieferung umfasst keine Gewichte, Benutzerkonfiguration oder Studio-Installation.

## Lokale Reproduktion für Entwickler

Auf Windows x64 im VS-2022-Entwicklerterminal ab Repository-Wurzel mit Python ab 3.11. Für die Referenz das vollständige oben genannte Gufo-Eingangsarchiv als `engine.zip` verwenden. Eine frische Ausgabe angeben.

```bat
python -m unittest discover -s integrations/stock-studio -v
python -I integrations/stock-studio/checks/mcp61.py
python -u integrations/stock-studio/package.py engine.zip 9f4234ceb876d2a1e820a52972aef0dcc395e953be1ff92933bdf8f8abb76f42 0c2b9356f51c1a3fa84124d604e5b51604bdd6fa final
```

Der direkte Quellbau benötigt den Commit des ausgecheckten Forks statt der letzten SHA sowie den zugehörigen Eingangs-Digest. Kein automatischer Rückfall auf eine ältere Release-Version. Für die zwei isolierten Studio-Proben die unveränderten Dateien von [28affbc](https://github.com/unslothai/unsloth/tree/28affbc99932c51de59b0bb4809c0f0a12edd060/studio/backend) verwenden. Die Skripte prüfen vor Ausführung jeweils die erwartete Prüfsumme.

```bat
python -I integrations/stock-studio/checks/stock_launch63c.py llama_cpp.py final/package/hip/runtime
python -I integrations/stock-studio/checks/stock_folder63.py llama_cpp_path_settings.py final/package/hip
```

Die [ältere ServerEngine-Probe](checks/gufo_studio_probe.py) bleibt als historische Studie verfügbar. Die [früheren Rezepte für G63 bis G63c](../history/g63/README.md) sind auf ihren Originalstand festgelegt. Sie werden im aktuellen Ablauf nicht aufgerufen.
