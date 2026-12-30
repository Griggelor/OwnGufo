# G83 · Sampling bei gesetzter Presence Penalty

[Änderung](../../native83/sampling.py) · [Test](check.py) · [C++-Gegenprobe](probe.cpp) · [erster grüner Lauf](https://github.com/Griggelor/OwnGufo/actions/runs/52742004763/job/163237290442)

## Entscheidung

Für Temperatur 0,6, Top-k 20, Top-p 0,95 und Presence Penalty 1,5 benötigt die CPU häufig nur einen Ausschnitt der vollständigen Logits. Die neue Regel lässt den GPU-Zielkopf für dieses Profil vollständig rechnen. Die vorhandene HIP-Sammlung meldet alle endlichen Einträge bis einschließlich neun Logit-Einheiten unter dem Maximum oder meldet Überlauf. Die Obergrenze beträgt 1.024 Kandidaten. Das Fenster beeinflusst die Trefferquote.

Die Regel gilt für gültige endliche Werte, positive Temperatur, positives Top-k, nichtnegative Frequenz- und Präsenzstrafen und Wiederholungsfaktor ab eins. Strafwerte können einen Score dann nur absenken. Zum Zeitpunkt der Auswahl liest der Sampler die **aktuelle** Historie. Mindestens das Maximum aus Top-k und min_keep Kandidaten müssen unverändert bleiben. Dann liegen selbst nach Anwendung der Strafen alle ausgelassenen Tokens strikt unter genügend Einträgen in der Liste. Die Rangfolge der bestraften Kandidaten innerhalb der Liste darf sich ändern. Der reguläre Rust-Sampler wendet die Strafen und die Filter an.

Der Versuch endet ohne kompakte Auswahl bei einer unvollständigen Liste, zu wenigen unveränderten Kandidaten oder einer nicht passenden Regel. Ein erzwungenes Token, ein aufgeschobener Zufallszug, eine Grammatik, ein aktives Denkbudget oder Logprobs schließen den neuen Strafpfad aus. Für Top-k 0 ist diese Schranke ungeeignet. Bestehende spezialisierte Auswahlwege behalten Vorrang. Unabhängig davon sammelt der Pfad ohne Strafen bei Top-k plus Top-p und Min-p einen tieferen Bereich wie in [Gufo #2704](https://github.com/gufo-org/gufo/pull/2704). Seine eigene Massenprüfung bleibt erhalten.

## Prüfung und Grenzen

Ab stock-studio mit einem G83-Buildbaum, rustc mit Edition 2024 und GCC C++20 ausführen.

```sh
python3 -IB lab92/sampling/check.py "$G83"
```

Der Test entnimmt die Auswahlfunktionen direkt der gepatchten Engine. Er verbindet die C-Schnittstelle des originalen Rust-Samplers mit zwei verschiedenen Eingaben, einmal der vollständigen Zeile und einmal der Kandidatenliste. Er vergleicht Anzahl, Reihenfolge, jede Token-ID und jedes Bit der double-Wahrscheinlichkeit. Die Historie, die Erfassung des Fensters und der Zustand des Aufrufers sind simuliert. Ein Grenzfall ändert die Historie nach dem Sammeln. Dabei verdrängt ein ausgelassener Wert 0,99 den neu bestraften Wert 1,0 und erzwingt die Ablehnung.

Von 12.000 reproduzierbaren synthetischen Zeilen mit 1.280 oder 262.144 Slots waren 6.715 kompakte Entscheidungen mit Strafen und 1.299 ohne Strafen bitgleich. In 3.986 Fällen wurde keine kompakte Verteilung freigegeben. Der Test zählt dann die Ablehnung, ohne den restlichen Server auszuführen. Die Verteilung der Testfälle ist gezielt konstruiert. Daraus folgt keine reale Trefferquote. GPU-Fenster, Transfers, Endzeit und vollständige Ausgaben auf Windows sind gesondert zu prüfen.

Ein 262.144er FP32-Vektor umfasst 1 MiB. Eine NearRow enthält 1.024 ID-Wert-Paare und drei Kopffelder, zusammen 8.204 Bytes vor möglicher zusätzlicher Ausrichtung. Beides sind Nutzdaten, keine gemessenen Busbytes. Die Reduktion kostet zusätzliche GPU-Arbeit und eine Synchronisation, der Rückfall kann teurer werden. Bei einem Praxisvergleich alle Versuche einschließlich Rückfällen einrechnen.
