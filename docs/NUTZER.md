# SNMP-Cache in Checkmk verwenden

Der SNMP-Cache ist für Geräte gedacht, deren Abfragen langsam antworten. Der Hintergrunddienst sammelt die SNMP-Daten. Checkmk liest beim Prüfen und bei der normalen Service-Erkennung den letzten vollständigen Datenstand. Das bringt kurze Check-Zeiten auch dann, wenn ein neuer Walk am Gerät länger dauert.

## Einen Host für den Cache einrichten

Voraussetzung ist ein aktiver Cache-Dienst auf der Site, die den Host überwacht. Die Beispiele verwenden `SNMP.test` auf der Site `monitor`.

1. Öffne **Setup → Hosts → Hosts** und bearbeite den gewünschten Host. Hinterlege seine echte Adresse. Aktiviere **SNMPv2 or v3** und verwende die üblichen SNMP-Einstellungen oder die bestehenden SNMP-Regeln. Bei SNMPv2c ist das die Community. Bei SNMPv3 gehören Sicherheitsstufe, Benutzer und gegebenenfalls Authentifizierung und Verschlüsselung dazu.
2. Bei einem reinen SNMP-Gerät kannst du unter **Checkmk agent / API integrations** die Option **No API integrations, no Checkmk agent** wählen. Bei einem bereits überwachten Host mit zusätzlichen Datenquellen belässt du die vorhandene Agent-Konfiguration.
3. Suche in **Setup** nach **Simulating SNMP by using a stored SNMP walk**. Erstelle eine Regel mit positivem Ergebnis und beschränke sie zunächst auf diesen Host. Du kannst später mehrere Hosts oder einen Ordner über dieselbe Regel einschließen.
4. Speichere die Konfiguration und klicke auf **Activate changes**. Der erste vollständige Walk kann mehrere Minuten dauern. Eine Abfrage mit 140 Sekunden Antwortzeit verlängert den ersten Walk entsprechend.
5. Öffne **Service discovery** am Host. Starte einen **Rescan**, sobald der erste Walk vorliegt. Übernimm die gewünschten Services und aktiviere die Änderungen.

Die Integration **SNMP middleware** war ein früherer Entwurf mit manuellen OIDs. Falls diese Regel bei einer Migration noch für den Host greift, entferne den Host aus deren Bedingungen und übernimm die neu entdeckten nativen Services.

## Das Alter des Cache überwachen

1. Suche in **Setup** nach **SNMP cache age**.
2. Erstelle eine Regel für dieselben Hosts oder bearbeite eine vorhandene Regel. Auf `monitor` gibt es das Beispiel **Cache age for SNMP.test**.
3. Trage die Zeitgrenzen in **Sekunden** ein. Üblich sind beispielsweise **600** für WARN und **900** für CRIT. WARN muss kleiner als CRIT sein. CRIT kann höchstens 900 Sekunden betragen.
4. Speichere und aktiviere die Änderungen. Die Regel legt den aktiven Service **SNMP cache age** an. Eine zusätzliche Service-Erkennung ist dafür nicht erforderlich.

| Anzeige | Bedeutung | Was du prüfen kannst |
| --- | --- | --- |
| OK | Der letzte vollständige Walk liegt unterhalb der WARN-Schwelle. | Die Verlaufsgrafik zeigt, wie weit das Alter typischerweise zwischen zwei Aktualisierungen ansteigt. |
| WARN | Die WARN-Schwelle wurde erreicht. | Prüfe, ob der Walk länger als üblich dauert oder die gewählte Schwelle regelmäßig zu knapp ist. |
| CRIT | Die CRIT-Schwelle wurde erreicht, der Cache wurde aus Altersgründen zurückgezogen oder es fehlt ein vollständiger Walk. | Prüfe den Collector, die tatsächliche SNMP-Erreichbarkeit und die Zugangsdaten. |
| UNKNOWN | Checkmk konnte die Dateiinformationen nicht sinnvoll bewerten. | Prüfe Berechtigungen, Dateityp, Systemzeit und den genauen Meldungstext. |

**Beispiel zur Wahl der Schwellen.** Bei einem Walk mit rund 140 Sekunden Laufzeit und einer Pause von 60 Sekunden zwischen Abrufen sind etwa 200 Sekunden Cache-Alter im normalen Zyklus zu erwarten. Eine WARN-Schwelle von 120 Sekunden würde bei jedem solchen Zyklus auslösen. Wähle die Schwellen anhand der Verlaufsgrafik und der im Betrieb zulässigen Verzögerung.

## Zeitabhängige Messwerte

Bei Counter-Daten wie Schnittstellenbytes bleibt der gespeicherte Wert bis zum nächsten Walk gleich. Ein Checkmk-Graph kann dadurch flache Abschnitte und Ausschläge nach einer Aktualisierung zeigen. Auch ein aus Uptime errechneter Startzeitpunkt kann zwischen zwei Aktualisierungen wandern. Berücksichtige das besonders bei engen Schwellen für Traffic-Raten.

## Häufige Fragen

**Warum steht beim Start „No snmpwalk file“?** Checkmk ist bereits auf den gespeicherten Walk umgestellt. Der Collector muss zunächst einen vollständigen Walk veröffentlichen. Bleibt die Meldung danach bestehen, prüft der Administrator Hostauswahl, Zieladresse, Zugangsdaten und das Dienstjournal.

**Warum ist SNMP OK, während das Cache-Alter WARN oder CRIT ist?** Der letzte gespeicherte Walk war noch lesbar. Der Altersservice bewertet, wann das Gerät zuletzt erfolgreich neu abgefragt wurde. Beide Anzeigen zusammen unterscheiden einen lesbaren Cache von frischen Gerätedaten.

**Warum fehlen gewünschte Services?** Die Discovery verwendet die normalen Checkmk-SNMP-Plugins. Ein Simulator, der nur System-OIDs liefert, erzeugt beispielsweise **SNMP Info** und **Uptime**. Schnittstellen erscheinen, wenn der Walk die entsprechenden Tabellen enthält und die Discovery-Regeln sie einbeziehen.

**Muss ich OIDs oder Zugangsdaten an zweiter Stelle eingeben?** Die nativen Checkmk-SNMP-Einstellungen reichen. Die Cache-Regel bestimmt die betreffenden Hosts, und die optionale Altersregel enthält nur Schwellwerte.

**Wie stelle ich einen Host wieder auf direkte SNMP-Abfragen um?** Entferne ihn aus der Stored-Walk-Regel und bei Bedarf aus der Altersregel. Aktiviere die Änderungen. Checkmk nutzt wieder die reguläre SNMP-Datenquelle mit den bereits hinterlegten Zugangsdaten.
