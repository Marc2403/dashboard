# Marcs Tablet-Dashboard – Einrichtung

Das Dashboard zeigt Uhrzeit, Datum, Wetter in Nürnberg, deinen TTR-Wert, deine Todoist-Aufgaben und je eine Kachel für TB Johannis I und II (Tischtennis), TB Johannis 1888 II (Fußball), den 1. FC Nürnberg, Hull City und deine Kicktipp-Runde.

So funktioniert es: GitHub holt alle 30 Minuten kostenlos die Tabellen ab und speichert sie. Dein Tablet öffnet nur eine Webseite und lädt die neuen Daten automatisch nach. Wetter und To-dos lädt das Tablet direkt.

Die Einrichtung dauert etwa 15 Minuten. Am besten machst du sie am PC.

## 1. GitHub-Konto und Repository

1. Erstelle ein kostenloses Konto auf github.com.
2. Klicke oben rechts auf **+ → New repository**.
3. Name: `dashboard`, Sichtbarkeit: **Public**. Kostenlose Webseiten gibt es nur für öffentliche Repositories, und die Tabellen sind ohnehin öffentlich. Klicke auf **Create repository**.

## 2. Dateien hochladen

1. Entpacke die ZIP-Datei.
2. Klicke im neuen Repository auf **uploading an existing file**.
3. Ziehe **den Inhalt** des Ordners `dashboard` hinein (`index.html`, `manifest.json`, `ANLEITUNG.md` sowie die Ordner `data`, `scraper` und `.github`). Klicke dann auf **Commit changes**.

**Wichtig:** Am Mac ist der Ordner `.github` versteckt. Falls er nach dem Hochladen fehlt, klicke auf **Add file → Create new file**, gib als Namen `.github/workflows/update.yml` ein, füge den Inhalt der gleichnamigen Datei ein und klicke auf **Commit changes**. Versteckte Ordner zeigst du am Mac im Finder mit `Cmd + Shift + .` an.

## 3. Webseite einschalten

1. Öffne **Settings → Pages**.
2. Wähle bei *Source* **Deploy from a branch**, bei *Branch* **main** und **/ (root)** und klicke auf **Save**.
3. Nach 1–2 Minuten ist die Seite erreichbar unter `https://DEIN-NAME.github.io/dashboard/`.

## 4. Datensammler starten

1. Öffne den Reiter **Actions**. Falls GitHub fragt, aktiviere die Workflows.
2. Klicke links auf **Daten aktualisieren → Run workflow**.
3. Nach 2–3 Minuten sollte ein grüner Haken erscheinen. Danach läuft der Workflow alle 30 Minuten von selbst.

Wenn eine Tabelle leer bleibt oder **Aktualisierung fehlgeschlagen** anzeigt: Öffne den letzten Lauf unter **Actions**, lade unten bei *Artifacts* die Datei **debug** herunter und schick sie mir. Darin steht, was die Seite geliefert hat, und ich passe das Auslesen an.

## 5. Tablet einrichten (Android)

1. Öffne die Seite in Chrome.
2. Tippe auf **⋮ → Zum Startbildschirm hinzufügen**. Vom Startbildschirm aus öffnet sich das Dashboard im Vollbild.
3. Damit das Display anbleibt: Unter **Einstellungen → Entwickleroptionen** die Option **Wach bleiben** einschalten. Sie wirkt, solange das Tablet lädt. Die Entwickleroptionen schaltest du frei, indem du unter *Über das Tablet* 7× auf die *Build-Nummer* tippst.
   Alternativ geht es mit der App **Fully Kiosk Browser**. Sie hält das Display an und startet das Dashboard automatisch.
4. Zwischen 23 und 8 Uhr läuft das Universum (`media/universum.html`) im Vollbild, und der Bildschirm bleibt an. Morgens musst du das Tablet also nicht wieder einschalten. Ein Tipp blendet das Universum für 10 Minuten aus (`UNIVERSE_PAUSE_MINUTES` in `index.html`); die Uhrzeiten stehen als `NIGHT_FROM` und `NIGHT_TO` in `index.html`.

## 6. To-do-Liste mit dem Handy verbinden (Todoist)

1. Installiere **Todoist** auf deinem Handy und melde dich an.
2. Öffne am PC todoist.com: **Einstellungen → Integrationen → Entwickler** und kopiere das **API-Token**.
3. Tippe auf dem Tablet unten rechts auf **⚙︎** und füge das Token ein. Es wird nur auf dem Tablet gespeichert und landet nicht auf GitHub.
4. Neue Aufgaben auf dem Handy erscheinen innerhalb einer Minute auf dem Tablet. Wenn du auf dem Tablet den Kreis antippst, wird die Aufgabe auch auf dem Handy abgehakt.

## 7. Fotos

1. Tippe auf dem Tablet unten rechts auf **⚙︎ → Fotos hinzufügen** und wähle Bilder aus der Galerie aus (mehrere auf einmal geht).
2. Die Fotos werden verkleinert und **nur auf dem Tablet** gespeichert. Sie landen nicht auf GitHub.
3. Alle 20 Sekunden erscheint ein neues Foto. Wenn du auf das Foto tippst, kommt sofort das nächste.
4. Achtung: Wenn du in Chrome die Website-Daten löschst, sind die Fotos im Dashboard weg. Die Originale in der Galerie bleiben natürlich erhalten.

## 8. Tischtennis-Daten kommen vom PC

myTischtennis zeigt den GitHub-Servern eine „Bist du ein Mensch?“-Prüfung. Deshalb holt dein **PC** die Tischtennis-Daten: Tabellen, nächste Spiele, deinen Q-TTR und die wahrscheinlichen Gegner.

- In der Windows-**Aufgabenplanung** gibt es dafür die Aufgabe **„Dashboard Tischtennis-Daten“**. Sie läuft alle 2 Stunden und 3 Minuten nach der Anmeldung, ohne Fenster.
- Wenn der PC aus ist, bleiben die TT-Daten auf dem letzten Stand. Unten rechts auf dem Dashboard steht, wie alt sie sind.
- Protokoll bei Problemen: `debug/pc_update.log`
- Ausschalten: Aufgabenplanung öffnen → „Dashboard Tischtennis-Daten“ → Deaktivieren.

**Wahrscheinliche Gegner:** Das Dashboard nimmt die Spieler des nächsten Gegners in der Reihenfolge ihrer Meldung und überspringt alle, die weniger als 40 % der Spiele bestritten haben. Die ersten zwei werden mit Q-TTR, Abstand zu dir (rot = stärker, grün = schwächer) und Einsätzen angezeigt. Deine Mannschaft steht als `MY_TEAM` oben in `scraper/scrape.py`.

## Gut zu wissen

- **Vulkan:** Ein Tipp auf die Wetter-Kachel startet das Vulkan-Video (`media/vulkan.mp4`), ein weiterer Tipp schließt es. Nach 10 Minuten schließt es sich von selbst (`VULKAN_MINUTES` in `index.html`).
- **TTR:** Öffentlich zeigt myTischtennis nur den **Q-TTR**-Wert, der quartalsweise berechnet wird. Den tagesaktuellen TTR-Wert gibt es nur mit Login. Deshalb zeigt das Dashboard standardmäßig den Q-TTR an.
- **Kacheln:** Logo, Tabellenplatz, die letzten 5 Ergebnisse (S/U/N, das neueste rechts) und das nächste Spiel. **Antippen** zeigt die ganze Tabelle.
- **TB Johannis 1888 II (Fußball):** Hier steht zuerst die Saisonbilanz. Die S/U/N-Kästchen füllen sich mit jedem neuen Ligaspiel.
- **Kicktipp:** Die Kästchen sind deine Punkte der letzten 5 Spieltage. Runde und Tippername stehen als `KICKTIPP` in `scraper/scrape.py`. Von den anderen Tippern werden nur Platz und Punkte gespeichert, weil das Repository öffentlich ist.
- **Logos** liegen im Ordner `icons`. Reihenfolge und Logo jeder Kachel stehen als `CLUBS` in `index.html`.
- **Anpassen:** Ganz oben in `scraper/scrape.py` stehen alle Links und Mannschaftsnamen. Nach der neuen Saison trägst du dort die neuen Tabellen-Links ein.
- GitHub pausiert geplante Abläufe in Repositories ohne Aktivität für 60 Tage. Weil der Datensammler regelmäßig speichert, sollte das nicht passieren. Falls doch, klicke unter **Actions** auf *Enable workflow*.
