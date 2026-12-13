# Immich-Diashow für Kodi

[English](README.md) · **Deutsch**

Ein Kodi-Add-on, das deine [Immich](https://immich.app)-Bilder zeigt, immer einen Tag
nach dem anderen. Es läuft als normaler Bildschirmschoner oder als **Bilderrahmen**, der
von selbst startet und auf die Fernbedienung hört: vor, zurück, Pause und Löschen in den
Immich-Papierkorb.

Beruht auf [smfontes/screensaver.immich.slideshow](https://github.com/smfontes/screensaver.immich.slideshow).

## Funktionen

### Welche Bilder
- **Tage statt einzelner Bilder**: Ein zufälliger Tag wird gewählt und eine Gruppe seiner
  Bilder in zeitlicher Reihenfolge gezeigt. So siehst du ein ganzes Ereignis, nicht ein
  zufälliges Einzelfoto.
- **Faire Auswahl der Tage**: Jeder Tag hat innerhalb seines Jahres dieselbe Chance, und
  Jahre mit sehr vielen Bildern werden gedämpft. Ein fleißiges Handy-Jahr verdrängt also
  nicht alles andere.
- **Heute vor … Jahren zuerst**: Bilder vom heutigen Datum aus früheren Jahren kommen
  zuerst und danach ab und zu wieder, jeder solche Tag höchstens alle 3 Stunden, mit dem
  Hinweis „Heute vor 3 Jahren“.
- **Weniger Wiederholungen**: Gezeigte Tage und Bilder werden über Neustarts hinweg
  gemerkt (die letzten 500 Tage, jedes Bild). Ein Tag, dessen Bilder alle schon liefen, wird
  übersprungen. Wenn alles einmal lief, kommen die am längsten nicht gezeigten Bilder zuerst.
- **Über den Tag verteilt**: Die Bilder eines Tages werden über seine Stunden verteilt
  ausgewählt, Bilder innerhalb derselben Minute werden ausgedünnt.
- **Filter**: nur Favoriten, nur gewählte Alben; winzige Bilder und Filmstreifen-Scans
  werden ausgelassen.
- **Eingescannte Dias**: optional ein Jahr, vor dem Daten als geschätzt gelten (siehe unten).

### Bilderrahmen
- Startet von selbst nach 1 bis 60 Minuten ohne Tastendruck, auch über einem angehaltenen Video.
- Steuerung mit der Fernbedienung: vor, zurück, Pause, Löschen, Ende (siehe Tabelle unten).
- **Löschen mit Code**: legt das Bild in den Immich-Papierkorb, dort lässt es sich 30 Tage
  lang wiederherstellen. Der Code wird einmal pro Lauf abgefragt.
- Die Tasten fängt eine eigene Tastenbelegung ab, damit Play, Stop und Skip nie bei einem
  angehaltenen Video im Hintergrund ankommen.
- Eine Pause endet nach einer einstellbaren Zeit von selbst, damit ein vergessenes Pausieren
  den Bilderrahmen nicht dauerhaft anhält.

### Anzeige
- Aufnahmedatum und -uhrzeit, in Sprache und Format der Kodi-Regionaleinstellungen.
- Überschrift, Beschreibung, Ort, Stadt und Land aus Immich und aus der Bilddatei.
- Namen der Personen, die Immich auf dem Bild erkannt hat.
- Uhr, Musikinfo bei Audiowiedergabe, Abdunkeln, Albumname.
- Unscharfer Hintergrund statt schwarzer Balken, weiche Überblendungen.
- Ken-Burns-Effekt, Schwenk über Panoramen, schnellere Serienbilder.

### Qualität und Tempo
- Originale werden im Hintergrund in hoher Qualität (Lanczos, JPEG-Qualität 95) auf die
  echte Bildschirmgröße verkleinert, auch für 4K, bevor sie eingeblendet werden. Kein
  Flackern und keine halb geladenen Bilder, auch bei großen Originalen.
- Downloads liegen nach Möglichkeit im RAM (`/dev/shm`). Auf die Festplatte kommen nur die
  Einstellungen und die Listen der gezeigten Tage und Bilder.

### Sprachen
- Englisch und Deutsch, je nach Spracheinstellung von Kodi.

## Installation

1. Dieses Repository als Zip herunterladen (Code → Download ZIP).
2. In Kodi: Einstellungen → Add-ons → Aus ZIP-Datei installieren. Falls gefragt, unbekannte
   Quellen erlauben. Kodi holt die nötigen Module (`iptcinfo3`, `dateutil`, `requests`) aus
   seinem Repository.
3. Zum Verkleinern nutzt das Add-on Pillow. LibreELEC bringt es mit, auf einem
   Desktop-Linux `python3-pil` installieren.

## Einrichtung

1. In Immich die Benutzereinstellungen → API-Schlüssel öffnen und einen Schlüssel mit diesen
   Rechten anlegen: `asset.read`, `asset.view`, `asset.download`, `album.read`. Zum Löschen
   im Bilderrahmen zusätzlich `asset.delete`.
2. In den Add-on-Einstellungen die Immich-Adresse (mit `http://` oder `https://`) und den
   Schlüssel eintragen.
3. Eine Betriebsart wählen:
   - **Bildschirmschoner**: Einstellungen → Benutzeroberfläche → Bildschirmschoner → Immich Slideshow.
   - **Bilderrahmen**: in den Add-on-Einstellungen „Bilderrahmen-Modus“ einschalten und den
     Kodi-Bildschirmschoner auf „Keiner“ stellen.

## Tasten im Bilderrahmen

| Taste | Wirkung |
| --- | --- |
| Rechts, Skip vor | nächstes Bild |
| Links, Skip zurück | voriges Bild, sofort wieder da |
| OK, Play/Pause, Leertaste | Pause und weiter („❚❚ Pause“ oben rechts) |
| Runter, Menü, Entf | Bild in den Immich-Papierkorb (fragt nach dem Code) |
| Zurück, Stop, Esc | Bilderrahmen beenden |
| Lautstärke, Stumm | wie gewohnt, der Bilderrahmen läuft weiter |
| jede andere Taste | beendet den Bilderrahmen (abschaltbar) |

Ein laufendes Video beendet den Bilderrahmen immer. Endet er ohne Tastendruck, etwa nach
einem Immich-Fehler, wartet er bis zum nächsten Tastendruck oder 30 Minuten, bevor er
wieder startet.

## Einstellungen

| Bereich | Einstellung | Standard |
| --- | --- | --- |
| Allgemein | Immich-Adresse, API-Schlüssel | |
| | Sekunden pro Bild | 10 |
| | Höchstens so viele Bilder pro Tag (0 = alle) | 10 |
| | Abdunkeln | 0 % |
| Anzeige | Datum und Uhrzeit, Bildtexte und Ort, Musikinfo, Uhr | aus |
| | Serienbilder schneller, Panorama-Schwenk, Ken Burns | aus |
| | Nur Favoriten, nur Alben, Albumname | aus |
| | Immich-Vorschaubilder statt Originale | aus |
| | Daten vor diesem Jahr sind geschätzt (0 = aus) | 0 |
| Erweitert | Tage direkt aus der Immich-Datenbank lesen | aus |
| Bilderrahmen | Bilderrahmen-Modus | aus |
| | Start nach Minuten ohne Taste | 3 |
| | Auch über angehaltenem Video | an |
| | Andere Tasten beenden den Bilderrahmen | an |
| | Pause endet von selbst nach Minuten (0 = nie) | 15 |
| | Bilder zum Zurückblättern | 50 |
| | Speicher zum Zurückblättern (MB) | 200 |
| | Code zum Löschen von Bildern (leer = aus) | |

### Eingescannte Dias und geschätzte Daten

Alte Dias und Abzüge bekommen beim Einscannen oft ein geschätztes Datum. Stell „Daten vor
diesem Jahr sind geschätzt“ auf das Jahr, ab dem deine Daten stimmen, zum Beispiel 2000.
Bilder vor diesem Jahr dann:
- bekommen fest 10 % der ausgewählten Tage (außerhalb von „Heute vor … Jahren“), weil ihre
  wenigen geschätzten Tage jeweils viele Bilder enthalten,
- kommen nicht als „Heute vor … Jahren“,
- zeigen nur Monat und Jahr, wenn der Tag der 15. ist (ein üblicher Schätzwert für „irgendwann in dem Monat“),
- werden nicht nach ihrer Uhrzeit ausgedünnt, weil eine geschätzte Uhrzeit nichts über ähnliche Bilder sagt.

## Dateien

| Was | Wo |
| --- | --- |
| Einstellungen, gewählte Alben | `userdata/addon_data/screensaver.immich.slideshow/` |
| Liste der Tage (wöchentlich neu) | derselbe Ordner, `days.json` |
| Gezeigte Tage und Bilder | derselbe Ordner, `shown.json` |
| Heruntergeladene Bilder | `/dev/shm/screensaver.immich.slideshow/`, sonst der Add-on-Datenordner; beim Beenden gelöscht |

## Lizenz

GPL-2.0-only, wie das ursprüngliche Add-on.
