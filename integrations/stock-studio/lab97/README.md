# Labor 97 · Wo Nano nach G87 Zeit gewinnen kann

31.12.2026 · [Backlog](../BACKLOG.md) · [Roadmap](../ROADMAP.md) · [G87-Feldstand](../G87.md#feldmessung-auf-der-8060s) · [Crucible](CRUCIBLE.md) · [Gufo](GUFO.md) · [Sampling, Basalt und llama.cpp](SAMPLING.md)

**Empfehlung für G88.** Zuerst pro Zielschritt zwei Fragen beantworten. Wie viel kostet die nächste Verifikationszeile einschließlich ihrer Folgekosten? Wie oft hätte diese Zeile tatsächlich ein zusätzliches Token geliefert? Die Messungen müssen im selben Lauf zusammenpassen. Parallel lässt sich ein eng begrenzter Lastvergleich für die Expertengewichte vorbereiten. G87 bleibt die Referenz. In dieser Runde wurden keine Laufzeitoptionen aktiviert.

## 1. Vom Ziel rückwärts rechnen

Windows x64, Radeon 8060S, ein Slot, StrictVRAM, Nano 95B UD-Q4_K_XL mit Q8_0-MTP. Die beiden Standardläufe mit 128.000 frischen Eingaben bei Kapazität 131.072 liefern 69,8 und 69,9 Token/s, kurz 74,9 und 74,8. Der Prefill erreicht lang 2.665,7 und 2.694,5 Token/s und liegt für diese Aufgabe im Zielkorridor. Die Aussage gilt für die kontrollierte Aufgabe mit 32 Feldern. Ein langer freier Dialog stellt eine andere Last dar.

Bezug im Folgenden ist der **lange Standardlauf aus der Serie** mit Profil, Seed 85, T=1, Top-k 0, Top-p 1, Min-p 0,01, Präsenzstrafe 1. 718 Ausgaben, 292 Zielschritte, 557 Vorschläge und 426 Annahmen, 10,277522 s Decode. Rechnerisch 2,459 Tokens je Schritt bei 35,197 ms einschließlich anteiliger Restzeit. Die erste Zeile ist der Istwert. Die beiden rechten Spalten stellen getrennte Szenarien dar.

| Rate in Token/s | Sekunden für 718 Tokens | Zu sparen | Tokens je Schritt bei gleicher Zeit | ms je Schritt bei gleicher Ausbeute |
|---:|---:|---:|---:|---:|
| 69,86 | 10,278 | – | 2,459 | 35,20 |
| 100 | 7,180 | 3,098 s | 3,520 | 24,59 |
| 130 | 5,523 | 4,754 s | 4,576 | 18,91 |

- Selbst bei Annahme aller bisherigen Vorschläge ergibt die fixe Rechnung (292 + 557) / 10,277522 = **82,61 Token/s**. Ein anderer Verlauf ändert den Arbeitsumfang. Die Rechnung begrenzt nur diese fixierte Stichprobe.
- Der Modellrumpf belegt 8,229 s des markierten Zeitraums. Allein dort wären rechnerisch 37,6 % weniger Dauer für 100 Token/s nötig. Selbst ein vollständig kostenloser Zielkopf (1,081 s) ergäbe isoliert nur 78,07. Das Streichen der direkten 44,449 ms für 33 verworfene Erstentwürfe ergäbe 70,16. GPU-Intervalle enthalten Warteanteile. Host- und GPU-Zahlen überlappen.
- Ein überprüfbarer Kombinationspunkt wären 3,0 Tokens bei 30 ms für 100 Token/s. Bei 30 ms verlangen 130 bereits 3,9 Tokens. Mehr Zeilen erhöhen meist den Preis eines Schritts. Die Zahlen dienen als Prüfpunkte, nicht als Prognose.
- Bei 47,50 s Prefill und 57,84 s HTTP-Zeit würde selbst das Erreichen von 100 im Decode die gesamte kalte Anfrage rechnerisch nur um 5,36 % verkürzen. Bei identischer Eingabemenge würden 3.000 statt 2.694,5 Token/s im Prefill etwa 4,84 s sparen. Im warmen Folgeturn kann sich die Reihenfolge umkehren. Beide Wege getrennt ausweisen.

## 2. Welche Schritte kosten wie viel?

Aus `native87.by_rows`. Ausgaben entsprechen hier den Schritten plus Annahmen. Die letzte Spalte teilt die Summe der gemessenen Rundenzeiten durch die jeweiligen Ausgaben. Sie enthält nicht die gesamte Anfrage. Unterbrechungen, Bonusunterdrückung und EOS vor dieser Rechnung in neuen Datensätzen gesondert prüfen.

| Quelle | Zielzeilen | Schritte | angenommen / angeboten | Ausgaben | Runden gesamt in ms | ms je Ausgabe |
|---|---:|---:|---:|---:|---:|---:|
| MTP ohne Vorschlag | 1 | 33 | 0/0 | 33 | 943,15 | 28,58 |
| MTP | 2 | 82 | 54/82 | 136 | 2.611,02 | 19,20 |
| MTP | 3 | 99 | 163/198 | 262 | 3.575,93 | 13,65 |
| MTP | 4 | 26 | 67/78 | 93 | 1.010,35 | 10,86 |
| MTP | 5 | 1 | 3/4 | 4 | 42,51 | 10,63 |
| MTP | 6 | 1 | 4/5 | 5 | 45,67 | 9,13 |
| Kopie | 4 | 40 | 65/120 | 105 | 1.414,24 | 13,47 |
| Kopie | 8 | 10 | 70/70 | 80 | 436,84 | 5,46 |

Die ersten beiden Gruppen verbrauchen **3,554 s** der 10,080 s innerhalb der Runden für 169 von 718 Tokens. Die Differenz zur Decodezeit beträgt 197,826 ms. Die günstigen breiten Runden sind vorselektiert. Dieselben Breiten im schwierigen Teil zu erzwingen wäre kein zulässiger Schluss.

**Wie groß ist die Langkontextkomponente?** Verglichen wurden dieselben Quellen und Zeilenzahlen im kurzen und langen Standardlauf. Für jede gemeinsame Gruppe die mittlere Rumpfzeit kurz von der langen abziehen und mit der langen Schrittzahl gewichten. Auf 281 der 292 langen Schritte entfallen so +713 ms für das Serienpaar und +756 ms für das separate Paar. Die zehn großen Kopien und der einzelne MTP-Schritt mit sechs Zielzeilen haben kein kurzes Gegenstück. Die häufigen Einser bis Vierer liegen im Serienpaar jeweils rund 2,48 bis 2,71 ms auseinander. Aufgabe, Präfix, Expertenbelegung und thermischer Verlauf unterscheiden sich. Das ist weder ein isolierter Attentionpreis noch eine Obergrenze für Kernelgewinne. Selbst diese gesamte beobachtete Differenz ist wesentlich kleiner als die Lücke von 3,098 s. Deshalb auch die gemeinsamen Kosten kurz und lang untersuchen.

## 3. Ein zusätzlicher MTP-Aufruf kann bereits bezahlt sein

Die Überlagerungen der [Windows-Baukette](../../../.github/workflows/windows-g87.yml) wurden an der gebundenen Basis nachvollzogen. In `Engine::Cost79::EndDraft` wächst `depth` nach der Draftarbeit. Die [Präfixzähler](../prefix83.py) gruppieren nach Quelle, Zeilen, Tiefe d, Modus, Vorschlägen p und Annahmen a. Zusätzlich zählt G87 direkt die Aufrufe von `MtpDraftLanes`. Die Summen wurden je Lauf gegengeprüft. `d = p + 1` bedeutet hier einen Aufruf über die gezogenen Vorschläge hinaus. Die spätere Ursache, etwa ein ungültiges Angebot oder eine Entscheidung von `Worth`, wird bei p > 0 bisher nicht getrennt protokolliert.

| Gruppe im langen Standard | Schritte | Alle p angenommen | Was sich daraus lernen lässt |
|---|---:|---:|---|
| p = 0, ein Aufruf | 33 | entfällt | G87 erfasst den Grund bei der ersten Zeile |
| p = 1, d = 2 | 27 | 26 | Zielverteilung nach dem ersten Vorschlag oft erreichbar |
| p = 2, d = 3 | 38 | 36 | stärkste Gruppe für den ersten Versuch |
| p = 3, d = 4 | 4 | 4 | kaum Daten |
| p > 0, d = p | 140 | 71 | andere Auswahl durch den Planer |

469 Aufrufe minus 367 MTP-Vorschläge ergeben 102 weitere Aufrufe. Davon 33 ohne Vorschlag und **69 nach mindestens einem Vorschlag**. 66/69 haben das gesamte bisherige Präfix angenommen. Kurz sind es 60/62. Die separaten Standards bestätigen die Zähler, stammen jedoch aus den gleichen Aufgaben mit gleichem Seed. Die lange Kombination liegt bei 66/67 und einer anderen Antwort. Die 66/69 messen die Erreichbarkeit der nächsten Position. Ob die dort verworfene Verteilung gültig war oder auch nur ein einziges weiteres Token akzeptiert worden wäre, ist offen.

**Größenordnung.** Selbst wenn jeder der 66 erreichbaren Fälle kostenlos genau eine zusätzliche Ausgabe brächte, ergäbe die fixe Rechnung (718 + 66) / 10,277522 = 76,28 Token/s. Die nächste Zeile kostet reale Zeit und andere Tokens ändern den weiteren Verlauf. Dieser Hebel allein erklärt keinen Sprung auf 100.

**Günstigste Gegenprobe.** Vor dem Verwerfen der noch ungezogenen gültigen Vorschlagsverteilung q diese nur flüchtig für den aktuellen Schritt behalten. Ist der bisherige Pfad vollständig angenommen und existiert eine reguläre Bonusverteilung, deren Zielverteilung p mit exakt demselben Samplerzustand vor der Ziehung verwenden. Bei vollständigen normalisierten Verteilungen entspricht `Σ min(pᵢ,qᵢ)` der bedingten Annahmewahrscheinlichkeit. Für q außerhalb der Liste gilt null. Eine unvollständige Zielliste liefert dafür keine belastbare Normalisierung. Keine weitere Ziehung, kein Modellaufruf und keine Kopie des vollen Vokabulars allein für diese Diagnose. Fehlende, ungültige und durch ein Ende zensierte Fälle separat zählen. Für 33 Erstfälle den getrennten Einzelziehungspfad prüfen. Nur Summen und Klassen exportieren.

Für eine isolierte zusätzliche Zeile mit hypothetischen 2 ms Mehrkosten wären beim bisherigen Zeittakt im Mittel mehr als rund 0,14 zusätzliche Ausgaben pro ausgewähltem Schritt nötig. Mit vorheriger Ablehnung geht die Zusatzchance auf null. Auch ein angenommener Vorschlag liefert nur dann eine zusätzliche Ausgabe, wenn für den Bonus Platz bleibt und kein Stopp eintritt. Auch Mehrkosten der verworfenen Zeile und des nächsten Zustands müssen in den Nenner. Vor `Next` zusätzlich die Entwurfszeit einrechnen. Nach dem Aufruf ist sie für `Worth` bereits angefallen. Diese lokale Rechnung sortiert Experimente. Ein kompletter gepaarter Lauf entscheidet über Folgeeffekte.

## 4. Das Wörterbuch scheitert oft bereits am Anfang

Im langen Standard wurden bei drei Kopiervorschlägen 11-mal null, 11-mal einer, keinmal zwei und 18-mal alle drei angenommen. Das ergibt je erreichter Position 29/40, 18/29 und 18/18. Der letzte Wert beschreibt die stark ausgewählte Restmenge. Die getrennten Längenklassen sind aus den vorhandenen Randsummen **eingrenzbar**, wenn auch nicht eindeutig rekonstruierbar.

| Vorheriger Gleichlauf | Fenster | Annahmen | Ablehnung an Position 1 | Volle Fenster | ms je Ausgabe in der Gruppe |
|---|---:|---:|---:|---:|---:|
| 8–11 Tokens | 26 | 58/78 | 0–4 | 16–18 | 10,91 |
| 12–15 Tokens | 14 | 7/42 | 7–11 | 0–2 | 23,72 |
| 16–32 Tokens | 10 | 70/70 | 0 | 10 | 5,46 |

Beweis für die mittlere Gruppe mit x vollen, y einfach getroffenen und z leeren Fenstern. Aus 3x + y = 7 und x + y + z = 14 folgen für (x,y,z) genau (0,7,7), (1,4,9) und (2,1,11). Für die obere Tabellenzeile bleiben die jeweiligen Komplemente. Kurz bedeutet 1/15 bei fünf Dreierfenstern genau vier sofortige Ablehnungen. Ein pauschaler Mindesttreffer von zwölf würde die falsche Klasse bevorzugen. Es fehlen Merkmale für konkurrierende Fortsetzungen und für den Abstand zum früheren Vorkommen.

Den achten historischen Kandidaten vor der Verifikation festlegen und nach sieben Erfolgen mit der ohnehin erfolgenden Bonusziehung vergleichen. Er misst die Übereinstimmung an der nächsten Position. Das Bonustoken gehört bereits zur normalen Ausgabe. Erst ein zusätzlich erreichbares Folgetoken kann den Arbeitsertrag erhöhen. Weitere Kandidaten gegen die tatsächliche Fortsetzung bis zur ersten Abweichung prüfen. Überlappende Fenster nur einmal bewerten. Der Wechsel zwischen sieben und acht **Zielzeilen** ändert bereits den GDP-Pfad. Längere Kopien benötigen neue Speicher- und Zustandsprüfungen.

## 5. Referenzprojekte und Konsequenzen

Alle Fremdwerte sind Ergebnisse der jeweiligen Autoren. Die übertragbare Einheit ist jeweils der Mechanismus mit seiner Gegenprobe. Die drei Detailberichte dokumentieren Quellstellen, Messarten, Gegenbeispiele und verworfene Wege.

| Vergleich | Interessanter Befund | Konsequenz für Windows |
|---|---|---|
| [Crucible, Stand #718](CRUCIBLE.md) | 84,91 Token/s sampled bei C=1, ebenfalls 8060S, aber anderer Modellpack, Linux und anderer Test. Der Fortschritt von #274 bei 131K betrifft AR. | Geteilte Auswahl ist vorhanden. Kosten des dichten und gefilterten Pfads nach Breite messen. #155 liefert eine Idee für einen zweiten Ast, #409 für den Prefill. |
| [Gufo 0.46 und Hauptzweig](GUFO.md) | Einige Streaming-Ladevorgänge fehlen noch. 16 Kopierzeilen gelten nicht allgemein beim Sampling. Bei acht Zielzeilen wechselt der GDP-Pfad. | MXFP4-Werte und Skalen getrennt prüfen. Expertenlisten einmal pro Block vorbereiten. 12-Bit-Router erst nach Gegenproben zu Typgrößen und Exponenten. |
| [Basalt und llama.cpp](SAMPLING.md) | Entscheidungen je Tiefe und Zeilenkosten lassen sich getrennt prüfen. Einige Ideen sind offene PRs, mit anderen Samplern oder Hardware getestet. | Kausaler Stopp vor dem Ziehen. Grenzen für Zufallszustand, Präsenz und Residuum mit endlichen Gegenbeispielen absichern. |
| [hipEngine am 31.12.](https://github.com/shisa-ai/hipEngine/blob/f9689670043570f68f2448209b5699a4f41b62ef/benchmarks/results/2026-12-31-gfx1151-mtp/README.md) | Linux 8060S, Nano-Sondertest über die ganze Anfrage nach Laden, 24 greedy Ausgaben. Tiefe zwei 68,7 gegenüber adaptiv 68,2. Andere Modelle in der Tabelle haben ein anderes Protokoll. | Feste Tiefen gegen adaptiv mit gleichem Arbeitsauftrag. Eigene kurze Messung, längere Antworten und freier Chat müssen getrennt bestehen. |
| [hipEngine Modellkarte](https://github.com/shisa-ai/hipEngine/blob/f9689670043570f68f2448209b5699a4f41b62ef/docs/model-cards/MODEL-NEMOCHONK.md#L561-L605) | Sechs Aufgaben, Kontext 8.192, 49,46 ohne MTP, 59,74 mit drei, 62,77 adaptiv bei gleichen Tokens. Separater Graphversuch mit MTP-3 und 99,58 % gemeldeter GPU-Belegung verworfen. | Auslastung unter Windows eigenständig messen. Ein HIP-Ereignisabstand belegt keine volle Auslastung. Graphen nur bei nachgewiesenen Lücken verfolgen. |
| [Rulith im eigenen Projekt](../TRANSFER.md) | Zusätzliche Kopierquellen, wechselnder Bildpfad, Testideen für isolierte Vergleiche. | Die bestehende tiefe Suche berücksichtigen. Aufwand für einen neuen Index erst nach Messung der Suche rechtfertigen. |
| [Gufo 0.46 in Lemonade](../lab96/references/COMPARE.md) | Drei erfolgreiche warme Fortsetzungen bei rund 118k mit 10 bis 43 frischen Eingaben. Die längste Antwort liegt bei 56,0 Token/s. | Für den Vergleich kalte und warme Lasten trennen. Auch abgelehnte Anfragen und Zeit bis zur erfolgreichen Antwort ab erstem Versuch ausweisen. |

**Forschung.** [LightSpec](https://arxiv.org/abs/2612.17465) trennt Kosten und Auswahl unter veränderlicher Serverlast. Für einen Slot bleibt vor allem die Trennung von Entwurf und Verifikation interessant. [SAM Decoding](https://arxiv.org/abs/2411.10666) motiviert die Suche über wiederkehrende Folgen. Zuerst genügt ein sitzungsgebundener Vergleich mehrerer Treffer. [SpecDec++](https://arxiv.org/abs/2405.19715), SuffixDecoding, Sequoia und Block Verification werden mit ihren jeweiligen Voraussetzungen im [Detailbericht](SAMPLING.md) eingeordnet. Keine fremden Gewichte, Indizes oder Leistungsannahmen in den Produktionspfad übernehmen.

## 6. Nachweisgrenzen und kurze Reproduktion

Die Feldberichte bleiben privat. Zehn unterschiedliche Einzelläufe wurden mit ihren Profilzählern geprüft. Die acht Einträge der beiden Laborserien sind Teil dieser zehn. Wiederholungen mit identischer Aufgabe und gleichem Seed nicht als unabhängige Stichproben werten. Der nachstehende Python-Ausschnitt benötigt nur zwei bereits validierte Einzelberichte der G87-Standardserie als Argumente, kurz vor lang. Er gibt ausschließlich Summen aus. Für andere Profile gelten die festen Kontrollwerte nicht.

```python
import json
import re
import sys
from collections import Counter
from pathlib import Path

short, long = [json.loads(Path(p).read_text(encoding="utf-8-sig"))
               for p in sys.argv[1:]]
hist = Counter()
copy = Counter()
calls = 0
for key, cell in long["requests"][0]["prefix83"].items():
    match = re.fullmatch(r"(mtp|lookup)_r([1-8])_d([0-7])_m0_linear_p([0-7])_a([0-7])", key)
    assert match, key
    rows, d, p, a = map(int, match.groups()[1:])
    count = cell["rounds"]
    assert rows == p + 1 and 0 <= a <= p and count > 0
    if match[1] == "mtp":
        assert d - p in (0, 1)
        calls += d * count
        if d > p:
            hist[p, "extra"] += count
            hist[p, "full"] += count * (a == p)
    elif p == 3:
        copy[a] += count
n = long["native87"]
assert calls + n["by_rows"]["mtp_1"]["calls"] == n["total"]["calls"] == 469
assert [(hist[p, "extra"], hist[p, "full"]) for p in range(1, 8)] == [
    (27, 26), (38, 36), (4, 4), (0, 0), (0, 0), (0, 0), (0, 0)]
assert [copy[i] for i in range(4)] == [11, 11, 0, 18]
band = n["lookup"]["12_15_base_3"]
assert (band["rounds"], band["proposed"], band["accepted"]) == (14, 42, 7)
a, b = n["by_rows"], short["native87"]["by_rows"]
common = sorted(a.keys() & b.keys())
steps = sum(a[k]["steps"] for k in common)
delta = sum(a[k]["trunk_us"] - b[k]["trunk_us"] * a[k]["steps"] / b[k]["steps"]
            for k in common)
assert steps == 281
assert round(delta / 1000, 3) in (713.418, 755.646)
print(steps, round(delta / 1000, 3))
```

Erwartet werden 281 und 713,418 ms für die Serie sowie 281 und 755,646 ms für das getrennte Standardpaar. Die Zahlen sind beschreibend. Die ergänzenden Hostprüfungen des Planers, der Gruppierung und der Verteilungsrechnung stehen in den Detailberichten. Es gab in dieser Recherche keinen neuen Windows-Build, keine Messung veränderter Kernel auf der Radeon und keinen Nachweis höherer Geschwindigkeit.
