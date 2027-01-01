# WarpGrid #486 und OwnGufo G89

01.01.2027 · [G89](../../../integrations/stock-studio/G89.md) · [Backlog](../../../integrations/stock-studio/BACKLOG.md) · [Hostprobe](run.py)

**Ergebnis.** Keine der drei vermuteten Fehlerursachen ist für den regulären Nano-MTP-Pfad nachgewiesen. Qwen4-DFlash2 besitzt einen ähnlich empfindlichen Regler und kann den Vorschlagswortschatz verkleinern. Bei ihm fehlt der zuverlässige Pfadnachweis. G89 bleibt unverändert. Die Untersuchung umfasst weder einen neuen Windows-Build noch Messungen mit den lokalen Gewichten auf der Radeon.

## Was die Referenz zeigt

[WarpGrid #486](https://github.com/cglab-public/warpgrid/pull/486), [Merge 98c8770](https://github.com/cglab-public/warpgrid/commit/98c8770764ab94531fb70ac06aeeb83033cd1695). Der Autor berichtet für Muse-Glimmer-1.5-30B-NVFP4 mit DFlash2 auf gfx1151 bei einem Coding-Auftrag mit Werkzeugen, ca. 15,3k bis 20,7k Kontext, einem Nutzer, T=1 und 15 Vorschlägen im ersten Turn 19,10 → 72,81 Token/s, mean_a 2,46 → 9,95 und TTFT 26,74 → 26,71 s. DFlash2 war bereits vorher aktiv. Der Vergleich isoliert die Änderungen nicht. Weder Nano mit MTP noch Qwen4 oder ein frischer 128k-Prompt wurden damit gemessen.

ROCm begrenzte unskalierte Scores mit einer tanh-Funktion bei 20. Dadurch unterschieden sich die besten 16 Scores kaum noch. Der Regler schätzte die Sicherheit der Vorschläge zu gering und kürzte die Prüfung. Hinzu kamen eine Vorauswahl von 65.536 aus 202.048 Zeilen und die Behandlung des Aufmerksamkeitsfensters. ROCm verwendete schon vorher Greedy-Vorschläge. Die Änderung der stochastischen Auswahl und der Stelle zur Konfidenzberechnung betraf CUDA. Die Zahl 65.536 bezeichnet hier Vokabeln, keine Kontextlänge.

## Nano 95B

Der [Studio-Test](../../../integrations/stock-studio/probe70.py) setzt T=1, top_k=0, top_p=1, min_p=0,01 und presence_penalty=1. Die Strafe schließt in `nemochonk_runner.cpp::NemoChonkCoupled` die gekoppelte Auswahl aus. Die normale stochastische Kette verwendet `SampledDraftRow` in `nemochonk_speculative.cpp`. Sie bildet Gewichte aus den Logitdifferenzen geteilt durch T. Eine falsche Skalierung vor dieser Funktion wäre nur durch einen Vergleich realer Rohwerte mit einer unabhängigen Modellreferenz auszuschließen.

Die Vorauswahl in `nemochonk_engine.cpp::BuildSignHead` berücksichtigt alle 262.144 Kopfzeilen über 128 Gruppen. Je 16 Kandidaten ergeben 2.048 Zeilen, die der Drafter in Q8 neu bewertet. Im getesteten Samplingpfad folgen 32 Kandidaten. Der volle Q8-Zielkopf bleibt für die Verifikation erhalten. Ein hoher Token kann in der Näherung verloren gehen, auch ohne feste ID-Grenze. Das ist eine eigene Messfrage.

Der lineare Planer erlaubt bei ausreichendem Budget sieben Vorschläge plus eine Zielzeile. Die Angabe zu `kDraftDepth` im Kommentar von `NemoChonkSpeculativeOptions` beschreibt diesen Pfad unvollständig. Verbindlich sind der Aufruf von `Begin` mit `kLookupDepth`, der Planer und das tatsächliche Budget. Der Baum ist separat zu betrachten.

[Felddaten G88](../../../integrations/stock-studio/lab99/policy/README.md) belegen MTP jenseits der dritten Tiefe. Kurz wurden 2 von 9 berechneten Zeilen übernommen, lang 1 von 7. Die Läufe hatten einen Markerfehler und die Stichproben sind klein. Im Langlauf über alle Vorschlagsquellen ergeben 718 Ausgaben in 292 Schritten ebenfalls 2,46 Ausgaben je Schritt. Die numerische Übereinstimmung mit WarpGrid belegt keine gemeinsame Ursache. Selbst wenn alle 131 abgelehnten Vorschläge zusätzlich ausgegeben worden wären, ergäben 849 Ausgaben bei unveränderten 10,820781 s nur 78,46 Token/s. Diese Rechnung hält die Arbeit künstlich fest und ist keine Leistungsprognose.

## Qwen4-35B-A3B mit DFlash2

- [RadixArk](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2/blob/main/config.json) nennt 248.320 Zeilen, Blockgröße acht, 16 Kandidaten, 2.048 Fensterpositionen und kein finales Softcapping. `dflash2_metadata.cpp` verlangt das passende Fenster und liest `dflash.final_logit_softcapping` mit Ersatzwert null. `rocm/dflash2.hip::k_select` nutzt den Score nach dem Selektor. Das lokale [Q4_K_M-GGUF](../../../integrations/stock-studio/model85.py) lag nicht vor. Der Ladebericht enthält den effektiven Softcap bisher nicht.
- `engine_draft_vocabulary.cpp`, `draft_vocab.hpp` und `Session::D2DraftSubset` erlauben 98.304 führende Zeilen plus 1.024 Tabellenplätze einschließlich Sondertokens. Ein noch unbekannter Anker oder zwei neue seltene IDs innerhalb von 32 bestätigten Tokens führen zum vollen Vorschlagswortschatz. Bei mindestens 1.024 Sondertokens außerhalb des Präfixes steht der kleine Pfad gar nicht zur Verfügung.
- `dflash2.cpp::Propose` entscheidet für den tatsächlichen Batch. Die Q2_K-Vorauswahl liefert 64 Kandidaten zur Nachbewertung. Im kleinen Pfad werden zusätzlich die Tabellenzeilen bewertet. Es bleiben 16 Kandidaten. Auch bei vollem Suchraum ist diese Vorauswahl approximativ. Die endgültige Zielverteilung bleibt getrennt. Damit ist die frühere Q4-Sprachauffälligkeit weder erklärt noch ausgeschlossen.
- **Diagnoselücke.** `engine.cpp::D2Request` schreibt `rq.subset`. Der DFlash2-Zweig verlässt die Vorbereitung vor der Zuweisung an `pending->draft_subset`. Genau dieses andere Feld erhöht in `FinishDecode` den Zähler `small_head_cycles`. Ein Nullwert ist kein Beleg für einen vollen DFlash2-Scan. Die G82-Fenster messen Angebot, Auswahl und Verwendung, aber keine tatsächliche Suchraumgröße.

## Reproduktion und Befunde

Ausgangsbasis war [studio 05236d77](https://github.com/Griggelor/OwnGufo/tree/05236d7724cbf3387df97793afec1589664ef5a8). Die beiden SHA-256-geprüften Archive aus [53143482906](https://github.com/Griggelor/OwnGufo/actions/runs/53143482906) lieferten G82R3 und den Prüfstand. G83 bis G89 wurden in [Windows-Baureihenfolge](../../../.github/workflows/windows-g88.yml) angewendet. Der folgende Aufruf erwartet diesen vollständig aufgebauten nativen Baum. GCC 14.2, C++20, Python 3.12 unter Linux.

```sh
python3 -IB docs/review/warpgrid486/run.py /pfad/zum/nativen/G89
```

[Qwen-Probe](probe.cpp) mit tatsächlicher Qwen4-Kostentabelle, Produktionsheadern, frischer Kalibrierung und synthetischen Eingaben. Die skalare Referenz bildet die Konfidenz nach, sie führt keinen HIP-Kernel aus. Für 16 Scores von 120 abwärts in Viererschritten fällt die maximale Wahrscheinlichkeit bei injiziertem Softcap 20 von 0,981684 auf 0,063643. In beiden Modi und bei 1.585, 15.300, 128.000 sowie 131.072 Positionen wählt die echte Breitenregel sieben bzw. null Vorschläge. Eine echte Gleichverteilung bleibt in beiden Fällen bei 1/16. Präfixgrenzen, seltene IDs, Sondertoken, Tabellenüberlauf, zeitliche Rückkehr und Reset bestanden.

[Nano-Probe](nano.cpp) mit dem [G88-Testgerüst](../../../integrations/stock-studio/lab98/mtp/host.py) und G89-Proposal-Schleife. Gerät, Tokenizer, Ziehung und Einstieg in die Kette sind simuliert. Sieben IDs einschließlich 65.536, 262.143 und ungültiger 262.144 jeweils mit Budget 0 bis 7 bestanden. Logitdifferenz 1 ergab bei T=0,5/1/2 die erwarteten 0,880797/0,731059/0,622459. Zwei getrennte Fehlereinspritzungen in temporären Kopien, eine Grenze bei 65.536 und ein wirkungsloses T, ließen die jeweiligen Tests scheitern. Die unveränderte Fassung bestand erneut.

Ergänzend bestanden lab98/mtp/host.py mit elf Szenarien in fünf Modi, sechs Grenzfällen und zwölf erkannten Mutationen, acht exakte MTP-Referenztests und zwölf Qwen-Adaptertests. lab94/qwen/run.py benötigt G84 als Negativkontrolle. Mit G89 als Ausgangspunkt schlug diese Vorbedingung erwartungsgemäß fehl. Mit rekonstruiertem G84 wurden die alte Ablehnung und anschließend die Trennung von BF16-Zielkopf und Q8_0-Drafter ab G85 bestätigt.

## Folgerungen für die nächsten Messungen

1. **Nano S02/S05 und H01.** Für eine Stichprobe identischer MTP-Zustände die 2.048er-Vorauswahl und die 32er-Auswahl gegen den dichten Q8-Vorschlagskopf messen. Getrennt zählen, wo der beste Kandidat und wie viel Wahrscheinlichkeitsmasse verloren gehen. Präsenzstrafe und spätere Zielprüfung separat bilanzieren. Keine Rohtexte oder Tokenfolgen protokollieren. Die teure Referenz aus der Geschwindigkeitsmessung heraushalten.
2. **Qwen Q01/Q02.** Effektiven Softcap, tatsächliche Zeilenzahl unmittelbar in Propose, Tabellengröße, Konfidenzverteilung und gewählte Breite aggregiert belegen. Auf gleicher Revision, gleichem Prompt und identischen Grenzen die bisherige Auswahl gegen den vollen Vorschlagswortschatz vergleichen. Deutsch, gemischte Schriften, Code und Werkzeuge getrennt prüfen. Zunächst greedy mit gleicher Tokenfolge, danach Sampling mit mehreren Seeds und gleicher Ergebnisqualität. Ausgabezeit und zusätzliche Speicherlast entscheiden.
3. Keine automatische Änderung der Tiefe, der Strafen oder der StrictVRAM-Grenzen. Bei einem Block von acht ist WarpGrids Breite 15 kein passender Schalter.
