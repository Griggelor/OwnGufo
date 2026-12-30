# Windows · Compilervergleich für gfx1151

[Messdaten](resources.csv) · [erster Vergleich](https://github.com/Griggelor/OwnGufo/actions/runs/52745854209) · [erweiterte Messung](https://github.com/Griggelor/OwnGufo/actions/runs/52746889989) · [vier Varianten](https://github.com/Griggelor/OwnGufo/actions/runs/52747798294) · [Host-Gegenprobe](https://github.com/Griggelor/OwnGufo/actions/runs/52747798384)

Der [Windows-Workflow](../../../../.github/workflows/studio-gpu-lab92.yml) erzeugt Assembly direkt für gfx1151 mit TheRock 10.1.0, ohne GPU zu starten. [compare.py](compare.py) liest die Ressourcenangaben des Compilers pro Kernel. Die letzten beiden Läufe lieferten für alle drei gemeinsamen Varianten byteidentische JSON-Dateien. Der SHA-256-Wert des vier Varianten umfassenden Ergebnisarchivs ist `730d087b90c9bf8cb85a09e775fea770edaf4c0b185dc7976dc2d3575d4343af`. Die CSV enthält alle 169 Datensätze der vier Reihen mit Originalsymbol, Compilerwert für das nächste freie Vektorregister, festem privatem Speicher je Thread und festem Gruppenspeicher in Bytes. Die Auswahl beschränkt sich auf die in der Prüfroutine genannten Kernel.

## Nano

- Einzelentwurf mit 73 bzw. 88 statt 66 bzw. 81 VGPR, 26.248 statt 24.836 Byte LDS. Im Batch mit acht Spuren steigt der Bedarf von 72 auf 127 VGPR und von 51.232 auf 51.744 Byte LDS. In allen sieben Auswahlvarianten bleibt der feste private Speicher bei null.
- Bei 60 direkt gleichen Symbolnamen ändern sich nur zwei Registerwerte. Eine Q8-Variante benötigt 103 statt 104, eine GDP-Variante 138 statt 136. Vier GDP-Varianten melden schon in R3 und weiterhin in G83 12 bis 32 Byte privaten Speicher. Die Compilerwarnung zur verfehlten Belegung einer GDP-Batch-Variante gibt es in beiden Ständen.
- Der Test beschreibt die Codeerzeugung der einzelnen Quelldateien. Er erfasst weder Takt und Cache-Treffer noch die tatsächliche parallele Belegung. Er ersetzt keine Analyse der endgültig verlinkten Serverdatei.

## Qwen4

| K | Zeilen | G83 VGPR | LDS voll entrollt VGPR | LDS mit Schleife VGPR | LDS mit Schleife in Bytes |
|---|---:|---:|---:|---:|---:|
| 2048 | 1 | 82 | 106 | 106 | 3072 |
| 2048 | 2 | 109 | 157 | 68 | 6144 |
| 2048 | 3 | 135 | 207 | 68 | 9216 |
| 2048 | 4 | 132 | 228 | 41 | 12288 |
| 2048 | 5 | 157 | 256 | 45 | 15360 |
| 2048 | 6 | 182 | 256 | 45 | 18432 |
| 2048 | 7 | 207 | 256 | 97 | 21504 |
| 2048 | 8 | 232 | 256 | 121 | 24576 |
| 4096 | 1 | 104 | 151 | 151 | 6144 |
| 4096 | 2 | 154 | 250 | 63 | 12288 |
| 4096 | 3 | 203 | 256 | 65 | 18432 |

**Produktiv im G83-Testserver** ist der Registerpfad ohne neuen LDS-Bedarf. Die [Laborvarianten](lds.py) verteilen einmalige Eingabelesevorgänge über acht Waves innerhalb eines Blocks. Die voll entrollte Variante erhöht den Registerbedarf und belegt zusätzlich bis zu 676 private Bytes pro Thread. Sie scheidet für den Geräteversuch aus.

Die zweite Variante begrenzt die gleichzeitig benötigten Akkumulatoren mit einer Schleife über die Tokenzeilen. Sowohl sie als auch der G83-Registerpfad kommen laut Compiler mit null festem privaten Speicher aus. Für eine Zeile liegen beide LDS-Versuche ungünstiger. Für mehrere Zeilen rechtfertigt die zweite Form einen [isolierten A/B-Versuch](../hip/README.md). Dem geringeren Registerbedarf stehen die Barriere, die Lesezugriffe auf den Gruppenspeicher und weniger Gelegenheit zum Vorladen gegenüber. Vor einer produktiven Auswahl sind Modellqualität und Zeit pro bestätigtem Token auf der Zielhardware entscheidend.

Beide Versuche liefern in der CPU-Simulation je 416.768 bitgleiche FP32-Ergebnisse und verwerfen die absichtliche Wiederholung des ersten statt des zweiten Datenworts. Für die Simulation wird der Schreibteil vor der Barriere für alle Threads ausgeführt, danach der unveränderte Berechnungsteil mit erneutem Schreiben derselben Werte. Sie erfasst keine gleichzeitigen Hardwarezugriffe. Reproduzierbar mit Python 3.12, GCC, ASan/UBSan und `python3 -IB lab92/codegen/lds.py "$G83"` ab stock-studio.
