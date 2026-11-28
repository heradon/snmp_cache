# Administrationshandbuch für den Checkmk SNMP-Cache

Der Collector und der Monitoring-Core laufen auf der ausführenden Checkmk-Site. Der Collector nutzt die vorhandene Checkmk-Hostkonfiguration für den direkten SNMP-Abruf. Der Core liest die gespeicherte Datei. Eine Site mit verteilten Hosts benötigt den Collector nur dort, wo sie diese Hosts tatsächlich prüft.

## Voraussetzungen und Installation

- Validierte Referenz ist **Checkmk 2.5.0p21 Ultimate** unter Linux. Der Collector verwendet das Inline-SNMP-Backend der Site und die dort gebündelte Python-Umgebung.
- Die Site benötigt Zugriff auf die Geräte über ihren konfigurierten UDP-Port, gewöhnlich 161, und Schreibrechte in ihren eigenen Walk- und Zustandsverzeichnissen.
- Installiere das MKP als Site-Benutzer. Prüfe bei einem Upgrade, ob das Paket bereits aktiviert ist, bevor du den Enable-Befehl wiederholst.

```bash
sudo -iu monitor
mkp add /pfad/zum/snmp_cache-1.1.2.mkp
mkp enable snmp_cache 1.1.2
mkp list
cmk-validate-plugins
exit
```

Installiere die im Projekt enthaltene Datei `checkmk-native-snmp-cache.service` als root. Für eine anders benannte Site passe **User**, **Group**, **WorkingDirectory** und alle Site-Pfade in **ExecStart** an. Bei mehreren Sites verwende pro Site eine eigene Unit mit eindeutigem Namen.

```bash
sudo install -m 0644 checkmk-native-snmp-cache.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/checkmk-native-snmp-cache.service
sudo systemctl daemon-reload
sudo systemctl enable --now checkmk-native-snmp-cache.service
sudo systemctl status checkmk-native-snmp-cache.service --no-pager
```

Richte danach die Stored-Walk-Regel und bei Bedarf die Altersregel ein. Nach der Erstinstallation kann Checkmk beim Aufruf neuer Setup-Regeln einen Apache-Neustart auf der betroffenen Site benötigen. Prüfe anschließend einen einzelnen Testhost, bevor du die Regel breiter anwendest. [Nutzerdokumentation](NUTZER.md)

## Auswahl und Laufzeit

| Einstellung | Verhalten |
| --- | --- |
| Hostauswahl | Aktive, online geschaltete SNMP-Hosts der Site, für die Checkmk das Stored-Walk-Backend auswählt. |
| Walks | Die Standard-Teilbäume von Checkmks SNMP-Walk, gewöhnlich MIB-2 und Enterprise. Es gibt keine eigene OID-Liste pro Host. |
| Auswahl aktualisieren | Alle 30 Sekunden. |
| Parallelität | Bis zu vier Geräte-Walks pro Dienst. Pro Host hält jeder Abruf einen separaten Lock. |
| Pause | 60 Sekunden ab Abschluss oder Fehlschlag des letzten Abrufs. |
| Request-Timeout | Mindestens 150 Sekunden. Ein höherer nativer Timeout bleibt wirksam. Der Collector setzt die Wiederholungen auf null. |
| Laufzeitlimit | 600 Sekunden für den gesamten Abrufprozess je Host. |
| Ablaufgrenze | Ein vom Collector verwalteter Walk wird nach mehr als 900 Sekunden bei laufendem Dienst aus dem aktiven Verzeichnisnamen entfernt. |
| Altersprüfung | Standardwerte WARN bei 600 Sekunden, CRIT bei 900 Sekunden. Als aktiver Check unabhängig vom Collector ausführbar. |

Ein langer Walk belegt einen der vier Slots. Bei vielen langsamen Geräten kann das Alter durch Wartezeit steigen. Vergleiche die Zeitreihe von `cache_age` mit Walk-Dauer und Zahl der betroffenen Hosts. Prüfe bei häufigen Überschreitungen zunächst Volumen und Antwortzeiten der Geräte. Eine Aufteilung auf mehrere ausführende Sites teilt auch die Collector-Kapazität auf.

## Betrieb und Diagnose

```bash
sudo systemctl is-active checkmk-native-snmp-cache.service
sudo journalctl -u checkmk-native-snmp-cache.service --since "2 hours ago" --no-pager
sudo -iu monitor
python3 ~/local/lib/python3/cmk_addons/plugins/snmp_cache/libexec/snmp_cache.py --list
stat -c "%s bytes, %y, %a, %U" ~/var/check_mk/snmpwalks/SNMP.test
~/local/lib/python3/cmk_addons/plugins/snmp_cache/libexec/check_snmp_cache_age 600 900 -- SNMP.test
cmk --check-discovery SNMP.test
cmk -n -v SNMP.test
```

| Befund | Diagnose und Vorgehen |
| --- | --- |
| Host fehlt in `--list` | Aktive ausführende Site, native SNMP-Datenquelle, Hoststatus und Treffer der Stored-Walk-Regel prüfen. |
| Host ist ausgewählt, Datei fehlt | Erstabruf abwarten. Dienstjournal, UDP-Erreichbarkeit, native SNMP-Version, Port und Credentials prüfen. Ein ICMP-Ping allein bestätigt keine funktionierende SNMP-Abfrage. |
| Checkmk zeigt `127.0.0.1` beim ausgewählten Host | Die Stored-Walk-Datenquelle verwendet intern Loopback. Der Collector löst den echten Host für den direkten Abruf gesondert auf. |
| Cache bleibt erhalten, Alter steigt | Fehlgeschlagene Abrufe ersetzen die letzte vollständige Datei nicht. Ein dauerhaft steigender Graph oder ein Worker-Zeitlimit weist auf ein Erreichbarkeits-, Last- oder Walk-Problem hin. |
| `.stale-<Host>` ist vorhanden | Der Collector hat den aktiven Walk nach Ablauf zurückgezogen. Der Altersservice kann den letzten Zeitstempel weiterhin als CRIT ausgeben. Ein erfolgreicher Abruf veröffentlicht wieder eine aktive Datei. |
| Manuelle Walk-Datei bleibt unverändert | Ein vorhandener Walk ohne Eigentumsmarker wird vom Collector geschützt. Wenn der Host bewusst vom Collector übernommen werden soll, archiviere die manuelle Datei und starte den nächsten Abruf. |
| Zeitstempel liegt in der Zukunft | Systemzeit und Synchronisation prüfen. Ab mehr als 60 Sekunden Vorsprung liefert der Alterscheck UNKNOWN. |
| Discovery findet weniger als erwartet | Prüfe, welche Tabellen der vollständige Walk enthält, und kontrolliere die nativen Discovery-Regeln. Das MKP fügt keine Geräteservices hinzu. |

Ein manueller Abruf ist für einen bereits ausgewählten Host möglich. Der Befehl kann lange laufen. Bei einem ohnehin laufenden Abruf für denselben Host beendet er sich, ohne eine zweite Geräteabfrage zu starten.

```bash
sudo -iu monitor
python3 ~/local/lib/python3/cmk_addons/plugins/snmp_cache/libexec/snmp_cache.py --refresh SNMP.test
```

## Zeitabhängige Messwerte

Bei Counter-Daten wie Schnittstellenbytes bleibt der gespeicherte Wert bis zum nächsten Walk gleich. Ein Checkmk-Graph kann dadurch flache Abschnitte und Ausschläge nach einer Aktualisierung zeigen. Auch ein aus Uptime errechneter Startzeitpunkt kann zwischen zwei Aktualisierungen wandern. Berücksichtige das besonders bei engen Schwellen für Traffic-Raten.

## Dateien und Schutz

| Pfad relativ zur Site | Inhalt |
| --- | --- |
| `var/check_mk/snmpwalks/<Host>` | Der zuletzt vollständig veröffentlichte Walk. Der Collector schreibt neue Dateien mit Modus 0600. |
| `var/check_mk/snmpwalks/.stale-<Host>` | Zuletzt zurückgezogener Walk zur Altersdiagnose. |
| `var/check_mk/snmpwalks/.snmp-cache-*` | Temporäre Walks während eines Abrufs. Verwaiste Dateien werden nach dem Laufzeitlimit plus einer Minute bereinigt. |
| `var/snmp-cache/<Host>` | Eigentumsmarker und kurzer Dateilock für Veröffentlichung und Ablauf. |
| `var/snmp-cache/.refresh-<Host>` | Lock für die Dauer des jeweiligen Geräteabrufs. |

Walks können Inventardaten, Namen, Adressen und andere interne Details enthalten. Sichere sie wie andere Monitoringdaten. Die Zugangsdaten bleiben in der regulären Checkmk-Konfiguration. Das Dienstjournal enthält keine Communities oder SNMPv3-Passwörter aus dem Abruf.

Wenn der Collector ausfällt, kann er alte Dateien nicht zurückziehen. Der aktive Alterscheck meldet in diesem Fall auch bei lesbarer Datei eine Überschreitung. Überwache deshalb bei produktiver Nutzung sowohl den Altersservice als auch den systemd-Dienst. Mehrere SNMPv3-Kontexte auf einem Host sowie abschnittsspezifische Kontexte sind mit diesem Walk-Format nicht abgedeckt.

## Upgrade, Rollback und Abschaltung

1. Dokumentiere die aktive Paketversion und prüfe vor der Änderung einen frischen Testhost.
2. Sichere Site-Konfiguration und MKP. Aktualisiere das Paket als Site-Benutzer und starte den Collector neu.
3. Prüfe die Plug-in-Validierung, die Hostauswahl, eine tatsächliche Dateierneuerung und die native Service-Erkennung. Prüfe auch den aktiven Altersservice.
4. Bei einem Paket-Rollback aktiviere die vorherige Paketversion und starte den Dienst neu. Die bestehende systemd-Unit und die Ablagepfade sind bei Version 1.1.0 und 1.1.1 gleich.
5. Soll der Cache außer Betrieb gehen, entferne zuerst die betroffenen Hosts aus der Stored-Walk-Regel und bei Bedarf aus der Altersregel. Aktiviere die Checkmk-Änderungen und verifiziere direkte SNMP-Abfragen. Stoppe erst dann die Unit und deaktiviere das MKP.

Nach einem Checkmk-Upgrade sind der Collector-Import, ein vollständiger Walk und native Discovery auf der Zielversion erneut zu prüfen. [Entwicklerhandbuch](ENTWICKLUNG.md)
