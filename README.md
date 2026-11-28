# SNMP-Cache für Checkmk

Der Collector liest SNMP-Geräte im Hintergrund und stellt Checkmk den letzten vollständigen Walk zur Verfügung. Checkmk nutzt seine nativen SNMP-Checks und seine normale Service-Erkennung. Geräteadresse, SNMP-Version, Port und Zugangsdaten werden im gewohnten Checkmk-Setup gepflegt. Eine Regel wählt die Hosts für den Cache aus. Eine zweite Regel ist optional und erzeugt den Service **SNMP cache age**.

| Dokument | Zielgruppe und Inhalt |
| --- | --- |
| [Nutzerdokumentation](docs/NUTZER.md) | Host einrichten, Cache aktivieren, Services erkennen und Schwellen einstellen |
| [Administrationshandbuch](docs/ADMIN.md) | Installation, Betrieb, Diagnose, Kapazität, Upgrade und Rollback |
| [Entwicklerhandbuch](docs/ENTWICKLUNG.md) | Architektur, Datenvertrag, Tests und MKP-Release |
| [Prüfbericht](docs/PRUEFBERICHT.md) | Umfang, Ergebnisse und Grenzen der Prüfung der Patch-Version |

Entwickelt für **Checkmk 2.5.0p21 Ultimate**. Das MKP enthält die Checkmk-Erweiterung. Der mitgelieferte [systemd-Dienst](checkmk-native-snmp-cache.service) startet den Collector auf der Site `monitor`.

Das zuletzt lokal gebaute MKP liegt in `dist/`. Git versioniert die Quellen, Tests und Dokumentation. Paketdateien werden separat als Release-Artefakte abgelegt.
