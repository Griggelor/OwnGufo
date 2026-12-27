# Labor 85 · Studio prüft vor der Bildzählung den Tokenizer

27.12.2026, Abgleich bis 21.45 UTC. Im [Adapter G81R3](https://github.com/Griggelor/OwnGufo/blob/5c85df76c10ab3459d995ed9249a1164a48b5060/integrations/stock-studio/bridge.py#L668-L694) kann eine Zwischenfrage von Studio die Zuordnung zwischen Vorlage und Eingabe lösen. Der Fehler ist am HTTP-Einstieg reproduzierbar. Er betrifft auch Text. Die konkrete Auslösung mit dem GGUF des Zielgeräts ist offen.

## Welcher Aufruf betroffen ist

1. Unsloth liest [Trennzeichen aus dem GGUF](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py#L40124-L40131). Kommt mindestens eines davon in der aktiven Vorlage vor, sendet [die Erkennung](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py#L22706-L22742) beim ersten Versuch nach dem Rendern eine Anfrage mit `parse_special=false`, `add_special=false` und `with_pieces=true`. Der Text besteht aus der Wiederholung von `a \n` und jeweils einem [Trennzeichen](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/chat_template_helpers.py#L193). Der Probeaufruf kann sich wiederholen, da eine Ausnahme das Speichern des Erkennungsergebnisses verhindert.
2. [Gufo 4da5cd87](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/protocol/chat_request/src/completion.rs#L166-L188) lehnt bereits `parse_special=false` mit [HTTP 400](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/protocol/chat_request/src/error.rs#L52-L60) ab. [Studio fängt das ab](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py#L78190-L78266) und zählt den gesamten gerenderten Prompt mit `add_special=true`. G81R3 hatte das Paar bei der Probe freigegeben und die Verbindung geschlossen. Gufo lehnt auch diesen zweiten Aufruf ab. Direkte erfolgreiche native Zählung mit `prefer_native` ohne Prompt-Rückruf umgeht den Fehler. Ein Aufruf mit `on_prompt` muss rendern.
3. Gufo [rendert und zählt getrennt](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/api/router/src/text.rs#L310-L354). Der [Nano-Runner](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_runner.cpp#L532-L597) benötigt beim Zählen die Bildraster und die ursprünglichen Nachrichten. Das [Bildraster](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/text/nemochonk_chat_template.cpp#L477-L501) bestimmt die Zahl der Bildpositionen. Die Zählung führt keine GPU-Bildkodierung durch. Der [Pixelcache](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_runner.cpp#L1340-L1358) kann bereits CPU-Dekodierung vermeiden. Eine weitere Zählung ist daher kein zweiter Vision-Prefill.

**Vertrag.** Die native Ablehnung der Probe erhalten. Nur einmal beim selben authentifizierten HTTP/1.1-Client innerhalb der ursprünglichen Frist zulassen, dann ausschließlich die unveränderte vollständige Vorlage zur Zählung der eigenen Originalanfrage nutzen. Kein übergreifender Cache nach Prompttext. Gleich gerenderte Nachrichten können verschiedene Bilder enthalten.

## Gegenprobe

Unter Linux mit dem echten Adapterprozess, HTTPX 0.28.1 und [synthetischem Kindprozess](../fake_backend.py) die vier Funktionen `_control_tokens`, `_count_by_parts`, `_tokens` und `_tokenize` des oben genannten Studio-Stands isoliert ausgeführt. Die Testvorlage enthält `<s>`. Der simulierte Zähler liefert für die Bild- und Werkzeuganfrage mit Seed 47 genau 130.000. Ohne bekanntes Trennzeichen erhielt G81R3 130.000, mit passendem Zeichen im toleranten Modus 0 und im strikten inneren Aufruf einen RuntimeError. Kein vollständiger Studio-Lauf, keine Modellinferenz.

[Regressionstest](../test_control85.py) ab Studio-Verzeichnis mit `python -B -m unittest -q test_control85`. Vor der Korrektur scheiterten zwei der drei Testmethoden am vorzeitigen Verbindungsschluss. Der HTTP-Test prüft zusätzlich 7.381 Positionen bei gleichem Anzeigetext, falsche Optionen und Inhalte, eine zweite Probe, einen fremden Socket, fehlende Authentifizierung und den Verbrauch des Paars. Die Zählwerte stammen aus der Testvorgabe. Auf dem Zielgerät dieselbe Bildanfrage mit Werkzeugen per direkter Zählung und über den Studio-Rückruf vergleichen. Die unveränderte sichtbare Vorlage allein belegt keine korrekte Bildzählung.

## Nachprüfung am korrigierten Adapter

Alle drei Varianten ergeben 130.000. Die zwei bisherigen Paarungstests und drei neuen HTTP-Tests bestanden in 5,047 s. Der [Gufo-Router](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/api/router/src/text.rs#L54-L59) leitet Status und Meldung unverändert an [die JSON-Antwort](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/serving/api/router/src/reply.rs#L159-L174) weiter. Der [Referenzfall](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/tests/serving/api/text_request_expected.inc#L230) enthält vor der eigentlichen Meldung die Route, 400 und den Fehlercode. Dieses Präfix gehört nicht zu `error.message`.

**Reproduktion.** Im Studio-Integrationsordner mit HTTPX 0.28.1 und dem geprüften [Originalskript](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py) aus genau diesem Commit folgenden Ausschnitt über `python -B - /pfad/zu/llama_cpp.py` als Standardeingabe ausführen. Die Zeilengrenzen gelten nur für diesen Stand. Der Test verwendet den lokalen Testserver und führt die vier Originalfunktionen aus. Für den Vorher-Vergleich nur die Adapterimplementierung aus G81R3 einsetzen, die korrigierte Simulation behalten.

```python
import sys, textwrap, httpx
from types import SimpleNamespace
from typing import Optional
from test_bridge import launch, AUTH, BODY
lines = open(sys.argv[1], encoding="utf-8").readlines()
exec("".join(lines[22705:22762]))
exec(textwrap.dedent("".join(lines[78189:78212])))
with launch() as port, httpx.Client(headers=AUTH, trust_env=False) as client:
    for marks, strict in [([], False), (["<s>"], False), (["<s>"], True)]:
        self = SimpleNamespace(_process=object(), _chat_template="<s>", _markup_tokens=marks,
                               base_url=f"http://127.0.0.1:{port}")
        r = client.post(self.base_url+"/apply-template",
                        json=dict(BODY, seed=47, reasoning={"effort":"max"}))
        r.raise_for_status()
        print(marks, strict, _tokenize(r.json()["prompt"]))
```

**Übertragungsformat.** Ein zusätzlicher HTTPX-Hook (`event_hooks={"request": [lambda r: print(repr(r.content)) if r.url.path == "/tokenize" else None]}` nur im synthetischen Test) bestätigte für alle drei Fälle exakt `{"content":"stock ☀ <image>","add_special":true}` als UTF-8. Die Probe sendet die Schlüssel in der Reihenfolge `content`, `add_special`, `parse_special`, `with_pieces`. Abweichende gültige JSON-Schreibweisen müssen dieselbe fachliche Antwort liefern. Außerhalb dieser Testdaten keine Inhalte protokollieren.

**Grenze der Bildzählung.** Bei der internen [Kontextplanung](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py#L78076-L78094) kann Studio [Bilder durch wiederholte Textstücke ersetzen](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/context_window.py#L50-L87). Die [Preisfunktion](https://github.com/unslothai/unsloth/blob/2a8a041729bb9fa683b93e8ffe9ddcb2b903b840/studio/backend/core/inference/llama_cpp.py#L4109-L4139) nutzt bekannte Maße oder eine Obergrenze. Deshalb nur identische tatsächliche Anfragen miteinander vergleichen. Für die Abnahme zählt die native Prüfung des vollständigen Chatbodys mit Bildern und Werkzeugen. Die interne Planung kann bereits vorher Verlauf kürzen.

## Weitere Änderungen seit Labor 84

- [Unsloth #27568](https://github.com/unslothai/unsloth/pull/27568) parallelisiert UI-Anfragen vor dem Modellstart. Ohne Netzverzögerung lag der Effekt laut Autor im Messrauschen. Für lokale Prefill- und Decoderaten kein belastbarer Gewinn.
- [Crucible #499](https://github.com/jaedync/crucible-strix-halo/pull/499) prüft nun auch gepufferte Werkzeugaufrufe auf Schleifen unter `/v1/messages`. Bei Studio mit OpenAI-Chat nur die Testidee übernehmen. Eine wiederholte Übertragung eines bereits wirksamen Aufrufs könnte doppelt schreiben. [#500](https://github.com/jaedync/crucible-strix-halo/pull/500) prüft Speicherverkleinerung bei Linux-Speicherdruck. Windows-Commit und dedizierten Grafikhaushalt weiterhin getrennt messen.
- [llama.cpp #35981](https://github.com/ggml-org/llama.cpp/pull/35981) zeigt an Qwen3.5 auf Apple M5, warum ein langer gemeinsamer Textpräfix ohne wiederherstellbaren Zustand vor der Abzweigung wertlos sein kann. Für Nano beim Wechsel A–B–A ein gleich großes, inhaltlich geändertes Bild einsetzen und kontrollieren, dass die Wiederverwendung spätestens vor dem geänderten Bild endet. [Gufo bindet Position, Raster und Bilddigest](https://github.com/gufo-org/gufo/blob/4da5cd873eee8af0baa9ff267770fa9ea1119518/src/models/nemochonk_nano/nemochonk_runner.cpp#L288-L312) bereits in die Identität ein. Kein zusätzlicher Host-Snapshot ohne Speicher- und Zeitnachweis.
- [Plasm 3b03768f](https://github.com/ROCm/plasm/commit/3b03768f4359a5279783aedc728b8568bac76f68) meldet 42,7 % weniger Kernelzeit für Sliding-Window Attention auf gfx1250. Andere Architektur und anderer Rechenpfad als der Nano-Index auf gfx1151. Bei [Rulith](https://github.com/rulith-dev/rulith-inference/commit/4b745dfd5561c013fd9359bc6f1fa624a79342cf) und [dessen Engine](https://github.com/rulith-dev/llama.cpp/commit/e71cd5c6621f51f473b5ebb1e2b0bc5daf2a7944) bleiben die geprüften Standardzweigspitzen gegenüber Labor 84 gleich.

## Gegenprüfung am endgültigen Code

Die sechs HTTP-Fälle in [test_control85.py](../test_control85.py) prüfen zusätzlich beide Schreibweisen der Anfrage, den Austausch der Vorlage auf demselben Socket und einen normalen Tokenizer-Aufruf mit 5,3 Sekunden Verzögerung nach den Headern. In einem Zwischenstand galt das Fünf-Sekunden-Limit auch für das Lesen gewöhnlicher Anfragen und lieferte HTTP 502. Jetzt beendet es nur die Zuordnung. Ein normaler Aufruf darf weiterhin die übliche Lesezeit nutzen. Die ursprüngliche Frist verlängert sich durch die Zwischenfrage nie. Ein langsamer Client kann den einzigen Zuordnungsplatz dennoch bis zum Abschluss oder Abbruch des Lesens belegen.

Im [zusätzlichen TCP-Test](loopback85.py) haben A und B dasselbe Format, dieselbe Größe, denselben Werkzeugkatalog und dieselbe gerenderte Vorlage. Der synthetische Zähler unterscheidet die Originalanfragen absichtlich durch verschiedene Rückgaben. Die tatsächlichen Tokenzahlen zweier Bilder gleicher Abmessungen können beim Modell gleich sein. Alle 18 an den simulierten Server übertragenen Nutzdaten einschließlich der übersetzten Budgetoption stimmten bytegenau. Es gibt keinen Beleg für die KV-Wiederverwendung des Modells. Die muss separat mit einem inhaltlichen Bildwechsel geprüft werden.

## Weitere Fehlermeldungen aus den Primärprojekten

Diese Berichte bilden Prüfhypothesen. Weder Plattform noch Fehlerursache lassen sich direkt übertragen.

- [Crucible #392](https://github.com/jaedync/crucible-strix-halo/issues/392) meldet ungültige Nano-Werkzeugargumente als sichtbaren Text. [llama.cpp #36078](https://github.com/ggml-org/llama.cpp/issues/36078) meldet einen abgebrochenen Strom bei einer schrumpfenden Werkzeugliste. Bei uns sind vollständige Antwort, zulässige Argumente und ein bestätigter Zustand getrennte Nachweise. Den Text nicht als Werkzeugbefehl interpretieren. Die [synthetischen MCP-Prüfungen](../checks/mcp61.py) simulieren auch verlorene Antworten. [tool79.py](../tool79.py) prüft vollständige Antworten in den eigenen Tests. Der Studio-Adapter führt selbst keine Werkzeuge aus.
- [Crucible #489](https://github.com/jaedync/crucible-strix-halo/issues/489) beschreibt ein wiederholt ausgewertetes Linux-Drucksignal. Auf Windows können positive RAM-Werte eine knappe Commit-Reserve verdecken. Eine einzelne späte Messung kann einen Stopp begründen. Freigabe und Zurücksetzen brauchen gesonderte Kriterien. Kein automatischer Umbau des KV-Pools.
- [Gufo #2636](https://github.com/gufo-org/gufo/issues/2636) betrifft den Qwen4-Test auf gfx1150 unter Linux. [Rulith #42](https://github.com/rulith-dev/rulith-inference/issues/42) nennt einen Abbruch bei LoRA, einer 6er-Schwelle und Batches von sieben bis acht Tokens. Beide liefern keinen Ursachennachweis zum Windows-Stillstand mit Flash Next. Die Sperre bleibt bestehen.
- [Basalt #5097](https://github.com/jesdga95/basalt/issues/5097) beschreibt verspätete Schreibzugriffe nach fehlerhaftem CUDA-Warten. Vor einer HIP-Verkettung Abbruch und Fehler des letzten Warteaufrufs injizieren. Erst nach beendeter GPU-Arbeit dürfen Scratch und KV-Zeilen für die nächste Anfrage frei werden.
