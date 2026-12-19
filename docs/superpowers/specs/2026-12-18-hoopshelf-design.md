# Hoopshelf: Design

Stand: 18.12.2026

Punkte mit "(Vorschlag)" sind Entscheidungen, die im Gespräch noch nicht vorkamen. Alles andere ist besprochen.

## Warum

Eine Stickerin hat über die Jahre viele Stickmuster gekauft und kostenlos heruntergeladen, aus vielen verschiedenen Shops. Jedes Muster kommt als ZIP-Datei. Heute liegen die entpackten ZIPs in einem gemeinsamen Ordner, und der ist unübersichtlich: Die Dateien haben selten sprechende Namen, jedes Muster liegt in mehreren Formaten bei, mal mit PDF-Anleitung, mal mit Word-Dokument, mal mit Bild, mal ohne.

Hoopshelf ersetzt diesen Ordner. Sie lädt ein ZIP hoch, die App packt es aus, erkennt den Inhalt, schlägt einen Titel vor und legt einen Eintrag an. So entsteht eine bequeme Übersicht über alle Muster, mit Bild, Kategorien und Tags: ein Muster schnell finden, sehen, wie es aussieht, und die Datei im Format der eigenen Maschine herunterladen.

Die App läuft per Docker auf dem NAS des Haushalts. Andere sollen sie genauso leicht selbst hosten können.

## Ziele

### Hochladen und Erkennen

- Sie zieht ein ZIP ins Browserfenster oder wählt es aus. Hoopshelf nimmt nur ZIP-Dateien an. Einen Import bestehender Ordner gibt es nicht: Sie lädt ihre vorhandenen Muster neu als ZIP aus den Shops herunter.
- ZIPs werden einzeln nacheinander hochgeladen. Der erste Schwung sind etwa 50 ZIPs, dafür reicht das.
- Die App packt das ZIP aus und sortiert den Inhalt in Stickdateien, Bilder, Anleitungen (PDF, Word) und Sonstiges.
- Liegen weitere ZIPs im ZIP, packt die App sie mit aus. Viele Shops legen jedes Format als eigenes ZIP bei. (Vorschlag)
- Hoopshelf speichert eine Prüfsumme jedes ZIPs und jeder Datei darin. Lädt sie ein ZIP hoch, das schon da ist, zeigt die App einen Hinweis mit Link zum vorhandenen Eintrag und legt keinen zweiten an. Manche Shops packen das ZIP bei jedem Download neu, dann passt die Prüfsumme des ZIPs nicht mehr. Stimmen Stickdateien mit denen eines vorhandenen Eintrags überein, warnt die App deshalb ebenfalls, lässt das Hochladen aber zu. (Vorschlag für das Verhalten und die Prüfsummen pro Datei. Besprochen ist, dass doppelte ZIPs per Prüfsumme erkannt werden.)
- Nach dem Hochladen kommt eine Prüfseite mit Titelvorschlag, Titelbild, Kategorie, Tags und den erkannten Motiven. Sie korrigiert, was nicht stimmt, und speichert.
- Verlässt sie die Prüfseite, ohne zu speichern, bleibt der Eintrag mit der Markierung "Zu prüfen" erhalten. Sie kann ihn später fertig prüfen oder verwerfen. So kann sie am Smartphone hochladen und am MacBook prüfen. (Vorschlag)

### Eintrag und Motive

- Ein ZIP ergibt genau einen Eintrag. Ein Set, etwa ein Alphabet mit 26 Buchstaben, ist ein Eintrag mit 26 Motiven. Bei solchen Sets liegt meist ein Beispielbild bei, das zum Titelbild wird.
- Ein Motiv fasst alle Dateien mit gleichem Namen und verschiedenen Endungen zusammen, zum Beispiel `A.exp`, `A.pes` und `A.jef`. Verschiedene Rahmengrößen eines Motivs haben meist verschiedene Dateinamen und werden deshalb eigene Motive. (Vorschlag)
- Jedes Motiv hat eine Stichvorschau, Maße, Stichzahl, Farbanzahl, einen eigenen Kommentar und alle mitgelieferten Formate. Ein Kommentar wie "mit wasserlöslichem Vlies sticken" gilt so für alle Formate des Motivs.
- Der Eintrag hat einen Titel, genau eine Kategorie, beliebig viele Tags und ein Textfeld für eigene Anleitungen und Notizen. Dazu gehören die Bilder aus dem ZIP, die Anleitungen und das Original-ZIP.
- Die automatische Zuordnung von Dateien zu Motiven wird manchmal danebenliegen. Beim Prüfen und auch später kann sie deshalb eine Datei einem anderen Motiv zuordnen, Motive umbenennen, Dateien zwischen einem Motiv und "Sonstiges" verschieben und einzelne Dateien löschen. Zwei Motive legt sie zusammen, indem sie die Dateien des einen ins andere verschiebt. Ein Motiv ohne Dateien verschwindet. Das Original-ZIP bleibt dabei unverändert.
- Damit sie Fehler in großen Sets nicht suchen muss, markiert die App Motive als "Needs a look", wenn ihnen ein Format fehlt, das die anderen Motive des Eintrags haben, oder wenn ein Format doppelt vorkommt. Typischer Fall: Ein Shop benennt eine Datei anders, etwa `ABC_O.pes` statt `Schul_ABC_O.pes`. Dann entsteht ein eigenes Motiv nur mit PES, und dem Buchstaben O fehlt die PES-Datei. Prüfseite und Eintrag zeigen die markierten Motive gesammelt in einem Filter. (Vorschlag)
- Alles lässt sich nach dem Speichern weiter bearbeiten. Ein Eintrag lässt sich nach einer Rückfrage samt Dateien löschen. (Vorschlag)

### Bilder und Vorschau

- Bilder aus dem ZIP gehören zum Eintrag. Eins davon ist das Titelbild, und sie kann es jederzeit wechseln.
- Zusätzlich zeichnet Hoopshelf aus jeder Stickdatei, die es lesen kann, eine Stichvorschau. Vorbild ist Printables: Dort gibt es neben den hochgeladenen Fotos immer die 3D-Ansicht des Modells.
- Liegt ein Bild im ZIP, wird es beim Anlegen das Titelbild. Gibt es keins, ist es die Stichvorschau.
- EXP und DST speichern keine Garnfarben. Für die Vorschau nimmt die App deshalb eine Datei des Motivs mit Farben (etwa PES, JEF oder VP3), wenn es eine gibt, auch wenn ein anderes Format bevorzugt ist.
- Stickdateien, die die App nicht lesen kann (etwa Berninas ART), bleiben trotzdem beim Motiv, nur ohne Vorschau. (Vorschlag)

### Formate und Downloads

- In den Einstellungen legt man ein bevorzugtes Format fest, im eigenen Haushalt EXP. Dateien in diesem Format stehen beim Motiv oben und sind hervorgehoben.
- Alle anderen Formate bleiben gespeichert, damit die Muster auch mit einer anderen Maschine nutzbar bleiben.
- In der Übersicht zeigt jede Kachel, ob der Eintrag das bevorzugte Format enthält. (Vorschlag)
- Herunterladen lassen sich das unveränderte Original-ZIP und jede einzelne Datei jedes Motivs in jedem Format.
- Zusätzlich lassen sich alle Motive eines Eintrags im bevorzugten Format als ein ZIP herunterladen. Ein Alphabet mit 26 Buchstaben braucht so einen Klick statt 26. (Vorschlag)

### Übersicht, Suche und Ordnung

- Die Übersicht zeigt alle Einträge als Raster mit Titelbild oder als Liste. Man kann umschalten.
- Filter nach Kategorie und Tags, Sortierung nach Datum und Titel. (Vorschlag)
- Die Suche durchsucht Titel, Notizen, Kommentare, Tags, Kategorie, Motivnamen und den Text der Anleitungen. Text liest die App aus PDF- und DOCX-Dateien, alte DOC-Dateien gibt es nur zum Herunterladen. (Vorschlag für DOCX)
- Kategorien sind eine flache, alphabetisch sortierte Liste ohne Hierarchie. Beim Erfassen wählt sie eine Kategorie aus oder legt direkt eine neue an. In den Einstellungen lassen sich Kategorien umbenennen und löschen. Löscht man eine Kategorie, haben ihre Einträge danach keine. (Vorschlag für das Löschen)
- Tags sind frei. Beim Tippen schlägt die App vorhandene Tags vor. (Vorschlag)
- PDFs lassen sich im Browser ansehen, Word-Dokumente nur herunterladen.

### Titelvorschlag und KI

- Ohne KI, und das ist der Standard, schlägt die App den bereinigten ZIP-Namen oder die Überschrift aus der PDF-Anleitung als Titel vor. Das läuft komplett offline.
- Optional lässt sich eine OpenAI-kompatible API anbinden. In den Einstellungen trägt man Endpunkt, API-Schlüssel und ein JSON mit Zusatzparametern ein, die bei jeder Anfrage mitgehen, etwa den Modellnamen.
- Ist die KI eingerichtet, schickt die App alles mit, was sie hat: den Text der Anleitungen, die Bilder, Dateinamen, den ZIP-Namen, den bisherigen Titel und die vorhandenen Kategorien und Tags. Die KI schlägt Titel, Kategorie und Tags vor. Weil die vorhandenen Kategorien und Tags mitgehen, kann sie diese wiederverwenden, statt fast gleiche neu anzulegen.
- Die Vorschläge erscheinen auf der Prüfseite. Sie übernimmt jeden einzeln oder lässt ihn weg.
- Die KI läuft beim Hochladen automatisch, wenn sie eingerichtet ist. Für vorhandene Einträge gibt es einen Knopf, der sie erneut fragt. (Vorschlag)

### Zugang und Sprache

- Es gibt keine Benutzerkonten. Optional schützt ein gemeinsames Passwort die App. Man setzt es in den Einstellungen oder als Umgebungsvariable in der `docker-compose.yml`. Die Umgebungsvariable hat Vorrang. Wer das Passwort vergisst, setzt es dort neu.
- Nach der Anmeldung bleibt der Browser lange angemeldet. (Vorschlag)
- Die Oberfläche ist standardmäßig englisch und hat von Anfang an eine deutsche Übersetzung. Weitere Sprachen sollen sich später hinzufügen lassen, ohne den Code umzubauen.

### Bedienung und Geräte

- Die App soll sich flüssig anfühlen: keine neu ladenden Seiten, keine spürbaren Wartezeiten beim Navigieren, Filtern und Bearbeiten.
- Das Hauptgerät ist ein MacBook mit Browser. Dort lädt sie die Stickdateien herunter und zieht sie auf einen USB-Stick, den sie in die Maschine steckt.
- Hochladen und Prüfen müssen auch am Smartphone gehen: Muster kaufen, aufs Smartphone herunterladen und direkt als Eintrag anlegen. Am Smartphone läuft das Hochladen über die Dateiauswahl statt über Drag-and-drop.
- Dateien vom Smartphone auf die Maschine zu bringen ist nicht nötig.
- Wo etwas länger dauert, etwa beim Auspacken eines großen Sets und beim Zeichnen von 26 Vorschauen, zeigt die App den Fortschritt. (Vorschlag)

## Nicht-Ziele

- Import bestehender Ordner.
- Mehrere ZIPs auf einmal hochladen.
- Benutzerkonten, Rechte, getrennte Bibliotheken für mehrere Personen.
- Hierarchische Kategorien.
- Andere Archivformate als ZIP, etwa RAR. (Vorschlag)
- Stickdateien bearbeiten oder in andere Formate umwandeln. pyembroidery könnte umwandeln, besprochen ist das aber nicht. (Vorschlag)
- Dateien nachträglich zu einem Eintrag hinzufügen, etwa ein Foto des fertigen Stücks. (Vorschlag)

## Woran Hoopshelf scheitern würde

Auch wenn alles technisch läuft, ist Hoopshelf gescheitert, wenn

- die Nutzerin trotzdem Dateien umbenennen oder von Hand sortieren muss,
- sich die Bedienung zäh anfühlt oder Seiten neu laden,
- das Selbsthosten mehr verlangt als einen Container und zwei Ordner,
- die App ohne eingerichtete KI Daten nach außen schickt,
- ein Original-ZIP verändert wird oder Dateien verloren gehen.

## Rahmenbedingungen

- Ein einziger Docker-Container mit einem Prozess, ohne Zusatzcontainer für Datenbank oder anderes.
- SQLite als Datenbank, eine Datei im Daten-Volume.
- Zwei Volumes, die sich getrennt einhängen lassen:
  - `/data` enthält Datenbank, Vorschaubilder und Einstellungen. Klein und oft gelesen, gehört auf eine SSD.
  - `/library` enthält Original-ZIPs und entpackte Dateien. Groß, darf auf eine normale Festplatte.
- Zielsystem ist ein UGREEN DXP4800 (Intel N100, 8 GB RAM) mit Unraid. Das Image wird für amd64 gebaut, die übliche Architektur solcher NAS. Ein arm64-Image kommt dazu, wenn es ohne Mehraufwand geht. (Vorschlag für arm64)
- Unraid lässt Container üblicherweise als Benutzer 99 und Gruppe 100 laufen. Damit die Dateien in `/library` auch über die Netzwerkfreigabe les- und schreibbar sind, lassen sich Benutzer- und Gruppen-ID per Umgebungsvariable setzen (`PUID`, `PGID`). (Vorschlag)
- Neben einer `docker-compose.yml` gibt es eine Vorlage für Unraids Community Applications, damit die Installation dort ohne Handarbeit klappt. (Vorschlag)
- Ohne KI-Einstellungen arbeitet die App komplett offline.
- Hochgeladene ZIPs kommen aus dem Internet und sind nicht vertrauenswürdig. Pfade, die aus dem Zielordner herausführen, ZIP-Bomben und übergroße Dateien muss die App abfangen.
- Ein Backup besteht aus beiden Volumes.

## Lösungswege

Drei Wege standen zur Wahl, einer kam von vornherein nicht infrage.

1. Django mit fertigen HTML-Seiten vom Server und htmx für die Interaktion: ein Container, eine Sprache, am wenigsten Aufwand. Verworfen, weil die Bedienung ohne Seitenwechsel auskommen und sich wie eine App anfühlen soll.
2. Python-Schnittstelle plus eigenes Frontend, beides im selben Container. **Gewählt.** Das bedeutet zwei Codebasen und einen Build-Schritt, dafür eine flüssige Bedienung. Der höhere Aufwand ist bewusst in Kauf genommen.
3. Ein reines JavaScript-Projekt kam nicht infrage. Es gibt dort keine Bibliothek, die annähernd so viele Stickformate liest wie pyembroidery.

Bei der Datenbank fiel die Wahl auf SQLite statt MySQL. MySQL bräuchte im selben Container einen zweiten Server-Prozess, einen Prozessmanager und mehr Arbeitsspeicher.

Ein fertiges, selbst gehostetes Programm für Stickdateien gibt es nicht. Am nächsten kommt Manyfold, das Ähnliches für 3D-Modelle macht.

## Technische Entscheidungen

- Backend in Python mit FastAPI.
- pyembroidery liest die Stickdateien und zeichnet die Vorschauen. Die Bibliothek liest über 40 Formate, darunter EXP, PES, JEF, DST und VP3, liefert Maße und, je nach Format, Farben und schreibt PNG-Bilder.
- Frontend in Svelte, als Single-Page-App gebaut und vom FastAPI-Server ausgeliefert.
- SQLite als Datenbank.

## Dem Builder überlassen

- Datenmodell und Schnittstellen zwischen Frontend und Backend.
- Wie Motive gruppiert werden, wenn die Dateinamen abweichen: Groß- und Kleinschreibung, Formate in eigenen Unterordnern wie `PES/` und `EXP/`.
- Ordnerstruktur in `/library`. Lesbare Ordnernamen wären gut, damit die Dateien auch ohne Hoopshelf auffindbar bleiben, wenn das wenig kostet. (Vorschlag)
- Wie die App die Überschrift einer PDF bestimmt (Metadaten, größte Schrift auf Seite 1 oder Ähnliches) und wie sie den ZIP-Namen bereinigt.
- Volltextsuche, zum Beispiel mit SQLite FTS5.
- Systemdateien im ZIP ignorieren (`__MACOSX`, `.DS_Store`, `Thumbs.db`) und die Kodierung der Dateinamen im ZIP richtig lesen.
- Verhalten, wenn das KI-Modell keine Bilder annimmt oder die API nicht antwortet. Das Hochladen muss dann trotzdem funktionieren.
- Größenlimit für Uploads, Verarbeitung im Hintergrund, Fortschrittsanzeige.
- Tests, CI und Veröffentlichung des Images.
