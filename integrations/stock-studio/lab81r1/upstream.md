# Vergleichsprojekte für G81R1

27.12.2026 gegen 19.57 Uhr MEZ. Weiterführung der [G81-Sichtung](../lab81/upstream.md). Angaben aus Pull Requests gelten für die dort benannten Modelle und Messbedingungen. Eigene Messungen stehen im [Rundenbericht](../G81R1.md). Die Auswahl orientiert sich an den Hinweisen auf Crucible, Plasm und den Gufo/Rulith-Vergleich aus den vorigen Sitzungen.

| Projekt und Stand beim Abruf | Befund | Konsequenz für OwnGufo |
|---|---|---|
| Gufo [2632](https://github.com/gufo-org/gufo/pull/2632), offen | Die Reihenfolge der RMS-Reduktion im Qwen4-Residualpfad ändert sich zwischen SDKs. Der Autor beobachtete auf der 8060S mit vier Nutzern abweichende Scores vor der Tokenwahl. | Im Nano-Einzelbetrieb keine Übertragung dieses Befunds belegt. Bei Abweichungen zuerst gleiche Binärdatei, gleichen Seed und beide Hostmodi vergleichen. Erst danach die rechnende Spezialisierung und die Reihenfolge der Additionen isolieren. |
| Gufo [2638](https://github.com/gufo-org/gufo/pull/2638), offen | Q4_K-Tabellen und Projektionen eines bestimmten Qwen4-Mischformats. | Vor einer Erweiterung exakt betroffene Tensoren im Inventar feststellen. Kein Grund für eine Änderung des laufenden Nano-Formats. |
| Gufo [2625](https://github.com/gufo-org/gufo/pull/2625), integriert | Die Expertenablage bei gestreamten Gewichten verfälschte die gemeldete Speicheranforderung. | StrictVRAM bleibt bei residenten Gewichten. Reale Reserven weiter vor Ort erfassen. Keine Aktivierung von `--stream-experts`. |
| ROCm [19145](https://github.com/ROCm/rocm-systems/pull/19145), offen | Fehlerbericht zur Freigabe von Windows-VMM bei ROCr mit `GPU_ENABLE_PAL=0` auf gfx1201. Der Treiberverbrauch wächst trotz ausgeglichener Poolzahlen. | Die beobachteten Handles und Reserven auswerten. Keinen Backendwechsel erzwingen. Es fehlt ein Nachweis dieses Pfads beim G64-Stillstand auf gfx1151. |
| Crucible [497](https://github.com/jaedync/crucible-strix-halo/pull/497), integriert | Berichtskennungen exklusiv reservieren, auch wenn zwei Prüfungen gleichzeitig starten. | Der optionale Prefill-Starter legt zuerst eine exklusive leere Datei an, schreibt einen Zwischenstand und ersetzt ihn atomar. Eine Kollision überschreibt keinen älteren Bericht. |
| Crucible [494](https://github.com/jaedync/crucible-strix-halo/pull/494), integriert | Formales Testmodell für ein gemeinsames Hostbudget und kostenbasierte Verdrängung in einem anderen KV-System. | Als Testidee für konkurrierende Checkpoints behalten. Die aktuelle Einzelsitzung und ihr Budget bleiben erhalten. |
| Basalt [5057](https://github.com/jesdga95/basalt/pull/5057), offen | Beim Normalisieren können strikte Werkzeugschemata verloren gehen. | Neuer Test für verschachtelte Chat-Werkzeuge und flache Responses-Werkzeuge bei kurzer und langer Historie. Er prüft das erhaltene Schema auf dem Draht. Die native Grammatik ist davon unabhängig. |
| Basalt [5047](https://github.com/jesdga95/basalt/pull/5047), offen | Mistral 5 kann bei knappem Speicher einen freien Teil einer bereits vergebenen Expertenreserve für Host-KV verwenden. | Keine solche Leihregion in unserem residenten Pfad. Ein weiterer Hostpuffer wäre hier zusätzlicher Druck auf RAM und Commit. |
| Basalt [4057](https://github.com/jesdga95/basalt/pull/4057), offen | CUDA/Qwen4 mit Kosten pro spekulativem Präfix, gemeinsamer Kontrolle mehrerer Folgepositionen und gesonderten Graphen für Draft und Commit. | Interessant ist der Vergleich von verifizierten Nutz-Tokens pro Gesamtzeit zu den tatsächlich verwendeten Präfixlängen. Vor einem Eingriff pro Quelle und Modus messen. CUDA-Synchronisation, TMA und ein aktives Warten des Hosts werden nicht übernommen. |
| llama.cpp [33816](https://github.com/ggml-org/llama.cpp/pull/33816), geschlossen ohne Merge | Separater Gerätepuffer für verborgene MTP-Zustände beim Einpassen eines Modells. | Beim Kapazitätsmodell temporäre und geteilte Puffer anhand ihrer jeweiligen Lebensdauer prüfen. Keine Addition nicht gleichzeitig aktiver Phasen. |
| llama.cpp [36064](https://github.com/ggml-org/llama.cpp/pull/36064), geschlossen ohne Merge | Ein erneuter Versuch mit verkürztem Werkzeugergebnis wurde für die Oberfläche vorgeschlagen. | Die Brücke verkürzt Werkzeugergebnisse nicht eigenmächtig. Bei abgewiesener Zählung bleibt der Chat aus. |

Bei [Rulith](https://github.com/rulith-dev/rulith-inference/pulls?q=is%3Apr+sort%3Aupdated-desc) betraf die letzte sichtbare Änderung der PR-Liste die Downloadoberfläche. Daraus folgt keine Aussage über andere Branches oder Releases. Die ursprünglichen Gerätewerte von [Crucible #465](https://github.com/jaedync/crucible-strix-halo/pull/465) und [Plasm #185](https://github.com/ROCm/plasm/pull/185) bleiben Orientierung. Weder die reine Textprobe noch die andere Quantisierung ersetzt die kalte Nano-Bildanfrage im eigenen Paket.

## Geprüfte Köpfe der Änderungen

- [2632](https://github.com/gufo-org/gufo/pull/2632) `dcfb974cf38b4c6af4c3857ac8ad78f8d9200e6c`
- [2638](https://github.com/gufo-org/gufo/pull/2638) `c8e33ce13691fd8428f2d8ef74b88864b7d25dff`
- [2625](https://github.com/gufo-org/gufo/pull/2625) `edc30ad14be208ccdee4e0a70c6237ad51dad730`
- [19145](https://github.com/ROCm/rocm-systems/pull/19145) `2fb167c1720de8640d4bc0b53261cbde7dd92eea`
- [497](https://github.com/jaedync/crucible-strix-halo/pull/497) `c37b17ea38249648d20aaae1ddf2931e1223ef74`
- [494](https://github.com/jaedync/crucible-strix-halo/pull/494) `c5fd8f7fb13d7b17e0e0e13f20204761f9ff1be4`
- [5057](https://github.com/jesdga95/basalt/pull/5057) `d0fed3d9fc2f16780938a928ebbd2c03a0aa4ca1`
- [5047](https://github.com/jesdga95/basalt/pull/5047) `caef7280e2af7b680b0bf3347ba075222009e89c`
- [4057](https://github.com/jesdga95/basalt/pull/4057) `830896313909164eb8cba9d21e52c533a37567ee`
- [33816](https://github.com/ggml-org/llama.cpp/pull/33816) `92de874d0d54d9e39c8dc06fc16959279ff52468`
- [36064](https://github.com/ggml-org/llama.cpp/pull/36064) `a52b7afb52a6f0c7c7e37a67b27c7e3d6d4ed0ec`
