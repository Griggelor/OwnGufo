# OwnGufo · Roadmap für Studio und Strix Halo

[Start](README.md) · [Stand](STATUS.md) · [Paket](PORTABLE.md) · [Bau](BUILD.md) · [Messreihen](FIELD62.md) · [Vergleichsprojekte](STRIX62.md)

**Ziel für Nano** sind mindestens 2.000 neu verarbeitete Positionen pro Sekunde und 50–70 generierte Tokens pro Sekunde im selben Durchlauf bei rund 130k Kontext mit korrektem Ergebnis. Die Agentenaufgabe endet erst mit einer geprüften Wirkung. Im [Lemonade-Vergleich](FIELD62.md) wurden die Zielraten in einzelnen warmen Läufen erreicht. Für den vollen Kaltstart mit Bildverlauf fehlt der Nachweis.

## 1 · G63d auf dem Zielgerät

- Stock Studio beibehalten, in der normalen Ordnerwahl `hip` auswählen. Nano mit Auto, einem Slot und 262.144 Positionen starten. Das Startprotokoll muss den geprüften BF16-Projektor und `ready` ausweisen. Echte MTP-Vorschläge im Gufo-Log prüfen. Ein Aktivierungswunsch im Adapter belegt die Ausführung noch nicht.
- Zuerst eine kurze Bildfrage mit überprüfbarem Inhalt. Danach lesender Werkzeugaufruf und Schreibtest nur an einer isolierten Testinstanz. Unabhängig zurücklesen, nach verlorener Antwort keinen blinden Wiederholungsversuch zulassen. Streaming, Abbruch, erneutes Laden und Freigabe des Speichers kontrollieren.
- Den direkten Gufo-Start und den Studio-Adapter mit identischer Engine und identischer Eingabe vergleichen. Die Studie zur [eigenen ServerEngine](GUFO_STUDIO.md) ist abgeschlossen. An Studio ist keine Änderung geplant.

## 2 · G64 vorbereiten und Speicherentscheidung messen

Beim ersten Gerätetest von G63c traf die [Host-RAM-Prüfung](STATUS.md#speicherentscheidung) die Streaming-Entscheidung trotz passender dedizierter Kapazität. Ein vorzeitiger Wechsel der Speicherstrategie würde den Nachweis der Projektorkorrektur erschweren.

1. Unveränderte Referenz mit GPU-Gesamtgröße, freiem dediziertem Speicher, Host-RAM, Größe und Auslastung des Experten-Caches, kalten Lesevorgängen, Ladezeit und Modus erfassen. Den früheren Lemonade-Start mit identischer Gufo-Revision und gleichen Parametern abgleichen.
2. Vor dem Eingriff Allokationsart der Gewichte und tatsächlichen Speicherbedarf von MTP, Projektor, KV-Cache, Prefill-Arbeitsbereich und Langkontext bestimmen. Eine Windows-Variante mit vollständig residenten Experten nur bei belegter dedizierter Reserve gegen den bisherigen Streaming-Pfad prüfen. Geteilten Speicher nicht doppelt zählen. Bei unklarer Kapazität den sicheren Pfad erhalten. Explizites Streaming respektieren.
3. Jeweils frischen Start, warmen Prefix und Wiederherstellung aus RAM getrennt ausweisen. Kein automatischer Wechsel im laufenden Chat. Keine Optimierung ohne Speicherreserve, Modellparität und erfolgreiche Bild- und Werkzeugtests.

## 3 · Langkontext und Modellprofile

- 131.072 frische Textpositionen und separat den zurückgespulten Verlauf mit neun Bildern testen. Kontrollfragen zu frühen und späten Inhalten, Bildwechsel und Rückspulen. Den vom Client tatsächlich übertragenen Verlauf prüfen. Gufos Tokenzahl, zusätzliche Zählzeit, Zeit bis zum ersten Token, Ladezeit, angebotene und akzeptierte Tokens, Zeit pro Runde, Gerätefehler und Gesamtdauer bis zum bestätigten Ergebnis protokollieren. Vorgelagerte Kürzungen und HTTP 400 separat zählen.
- Für den Qualitätsvergleich Nano-Sampling und Vorlagen konstant halten. [Frühere Werte](FIELD62.md#nano-sampling-im-studio-vergleich). Getrennt mit und ohne Drafter testen, sobald die Engine beide Modi gezielt abbildet. Studio „Aus“ ist beim bisherigen Adapter kein verlässlicher Kontrolllauf.
- Flash Next und Qwen4 folgen mit den [unterstützten Profilen](gufo_model.py). Bei gleicher Quantisierung MTP und DFlash2 einzeln vergleichen. EXL3 separat ausweisen. Muse bleibt zurückgestellt. Von Nano abgeleitete Leistungsaussagen sind unzulässig.

## 4 · Übernahme aus Rulith und spätere Beiträge

Zuerst Werkzeugqualität und Erholung nach Abbruch prüfen. Anschließend Vorschlagsquelle, Ausbeute und verworfene Prüfpositionen messen. Kurze statistische Treffer und Treffer vor den jüngsten 16.384 Positionen getrennt gegen Gufos Suche testen. Nur vom Zielmodell verifizierte Vorschläge verwenden. Die Kosten pro abgeschlossener Aufgabe entscheiden über eine adaptive Draft-Länge.

Für jeden unabhängigen Effekt einen eigenen kleinen Commit mit Vorher-Nachher-Messung, reproduzierbarer Eingabe ohne private Daten und Regressionstest auf dem Gufo-Hauptzweig vorbereiten. Mindestens drei wechselnde Paare je Variante. Bei unklaren Messungen oder schlechterer Schreibzuverlässigkeit, Vision oder Rückspulfunktion zurückstellen. Noch kein externer PR.

## Historische Entscheidungsgrundlage

**Kriterien für die Auswahl.** Exakt gezählte Eingabelänge, keine verdeckte Kürzung im Vergleichslauf, korrekte Werkzeugwirkung nach Rücklesen und gleiche oder bessere Zeit bis zum bestätigten Ergebnis. Beim Chat-Wörterbuch zwei Varianten einzeln gegen Gufos vorhandene Suche messen. Die erste ergänzt kürzere Treffer, die zweite durchsucht auch den Verlauf vor den jüngsten 16.384 Tokens. Einen eigenen Gufo-Bau nur für belegte Lücken in der Engine prüfen. Die folgenden Test63-Arbeiten bleiben der getrennt bewertbare Rulith-Pfad.

**Praxiskontrolle.** Der Nutzer bestätigt den [funktionierenden Nano-Agenten über Gufo](FIELD62.md#gufo-full-im-laufenden-agenteneinsatz). Für den nächsten Vergleich mit Flash Next denselben Ausgangsstand und ein überprüfbares Aufgabenziel verwenden. Jeweils Zeit bis zum bestätigten Ergebnis, Korrekturen und vollständige Kontextübernahme erfassen.

**Agentenlauf bei 90k bis 100k.** [Gufo Full und Rulith bei ähnlicher Ausgabelänge](FIELD62.md#vergleich-zweier-langer-antworten-bei-rund-90k) liefern je rund 2,3 Folgetokens pro Runde bei 41 bzw. 66 ms. Für 63A/B daher bei ca. 90k eine lange Kontrollantwort mit gleichem Prompt, identischem Sampling und festen Vorschlagsbreiten ergänzen. Ziel- und Draftarbeit sowie Synchronisation getrennt messen. Zusätzlich pro Folgeanfrage übernommenen Präfix, veränderte Antwortteile und Zeit zwischen zwei HTTP-Aufrufen von der Modellzeit trennen. Die beobachteten Pausen belegen keine bestimmte Ursache.

**Neue Messung mit Gufo Full.** [Studio über Lemonade](FIELD62.md#gufo-full-im-langen-studio-chat) erreicht 49,4 TG über 805 Tokens bei 118.911 Promptpositionen und 1.984 PP über 4.163 neue Positionen. Rund 40,34 ms je Runde bei 1,985 Folgetokens als Orientierung. Vor dem Leistungsvergleich je Backend den effektiven Kontext, gleiche Bild- und Nachrichtenfolge, Kaltstart und eventuelle Kürzungen prüfen. Sechs 400-Antworten vor drei erfolgreichen Anfragen separat erfassen. Zeit bis zum ersten Token auch ab dem allerersten Aufruf messen. Ein erfolgreicher verkürzter Versuch zählt nicht als Vollvergleich.


**Zusätzliche Windows-Gegenprobe.** [Gufo in Lemonade](FIELD62.md#gufo-unter-windows-in-lemonade) erreicht 2.219,1 PP und 50,5 TG in derselben kurzen, ungecachten Textanfrage. Folgelauf mit RAM-Cache 60,2 TG. Vor dem 130k-Vergleich einen identischen 4k-Textprompt mit mindestens 512 Ausgabetokens kalt wiederholen. Danach 131.072 frische Textpositionen, dann den Bildchat separat. Effektive Sampler, genaue Version, Gewichte, Leistungsprofil und MTP-Konfiguration festhalten. Pro Quelle angenommene und vorgeschlagene Tokens sowie Zeit je Runde und je korrektem Ausgabetoken messen. Für eine isolierte Engine-Aussage zuerst identische Modell- und MTP-Dateien auf Kompatibilität prüfen. Die beobachteten rund 36–38 ms pro Runde sind eine Kurzkontext-Referenz.
