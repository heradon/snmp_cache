# SNMP-Cache für Checkmk

Der SNMP-Cache hält die native Service-Erkennung und die Checkmk-Checks auch bei langsam antwortenden SNMP-Geräten nutzbar. Ein Hintergrunddienst ruft die Geräte ab und veröffentlicht den letzten vollständigen Walk. Checkmk liest daraus die gewohnten SNMP-Daten.

[Quickstart](#quickstart) · [Kompatibilität](#kompatibilität) · [Dokumentation](#dokumentation)

## Überblick

Der Cache ist für Geräte gedacht, bei denen einzelne SNMP-Anfragen mehrere Sekunden oder Minuten brauchen. Die Geräteadresse, der SNMP-Port und die Zugangsdaten bleiben in der regulären Checkmk-Konfiguration. Eine Regel wählt die Hosts für den Cache aus. Eine optionale zweite Regel überwacht, wie alt der letzte vollständige Walk ist.

## Funktionen

- **Native SNMP-Checks und Discovery.** Checkmk erkennt und bewertet die Services mit seinen vorhandenen Plugins.
- **SNMPv2c und SNMPv3.** Der Hintergrundabruf verwendet die vorhandene Host-Konfiguration.
- **Vollständige Walks.** Bei einem fehlgeschlagenen Abruf bleibt der letzte vollständige Datenstand verfügbar, bis er abläuft.
- **Überwachung des Cache-Alters.** Der Service **SNMP cache age** zeigt das Alter in Sekunden, erfasst eine Zeitreihe und unterstützt WARN- und CRIT-Schwellen.
- **Überschaubare Einrichtung.** Ein MKP und ein systemd-Dienst auf der ausführenden Checkmk-Site. Pro Host sind keine manuellen OID-Listen erforderlich.

## Quickstart

1. Installiere und aktiviere [das MKP](mkps/README.md) auf der Checkmk-Site, die den Host überwacht.
2. Richte den [systemd-Dienst](checkmk-native-snmp-cache.service) für diese Site ein und starte ihn. Die Pfade und Befehle stehen im [Administrationshandbuch](docs/ADMIN.md#voraussetzungen-und-installation).
3. Aktiviere natives SNMP am Host und pflege die Zugangsdaten im normalen Checkmk-Setup.
4. Lege die Regel **Simulating SNMP by using a stored SNMP walk** für den Host an und aktiviere die Änderungen. Nach dem ersten vollständigen Abruf kannst du die normale **Service Discovery** ausführen.
5. Optional kannst du über **SNMP cache age** das Cache-Alter überwachen. Die Startwerte sind **WARN ab 600 Sekunden** und **CRIT ab 900 Sekunden**.

## Kompatibilität

| Komponente | Geprüfter Stand |
| --- | --- |
| Cache-MKP | 1.1.2. Gegenüber dem geprüften 1.1.1 wurden Paketierung und Metadaten geändert. |
| Checkmk | 2.5.0p21 Ultimate auf Linux |
| SNMP-Versionen | SNMPv2c und SNMPv3 |
| SNMPv3 im Integrationstest | `authPriv` mit AES-128 und jeweils SHA-1, SHA-224, SHA-256, SHA-384, SHA-512 oder MD5 |

Der Collector verwendet Checkmk-interne Funktionen für den Walk. Prüfe ihn vor einem Checkmk-Upgrade auf der Zielversion. Für SNMPv3 übernimmt der Cache das Authentifizierungs- und Verschlüsselungsverfahren aus der nativen Host-Konfiguration. Im Integrationstest wurde jeweils ein SNMPv3-Kontext verwendet. Zeitabhängige Messwerte wie Schnittstellenraten können zwischen Publikationen flach bleiben und bei einem neuen Walk springen. [Prüfbericht und Grenzen](docs/PRUEFBERICHT.md)

## Dokumentation

| Dokument | Inhalt |
| --- | --- |
| [Nutzerdokumentation](docs/NUTZER.md) | Host einrichten, Discovery nutzen und Altersschwellen setzen |
| [Administrationshandbuch](docs/ADMIN.md) | Installation, Betrieb, Diagnose, Kapazität und Rollback |
| [Entwicklerhandbuch](docs/ENTWICKLUNG.md) | Architektur, Cache-Verhalten, Tests und Paketbau |
| [Prüfbericht 1.1.1](docs/PRUEFBERICHT.md) | Korrekturen, Regressionstests und Live-Prüfungen |

## Repository-Aufbau

```text
lib/python3/cmk_addons/plugins/snmp_cache/  Checkmk-Plugin und Collector
snmp_cache.MANIFEST                        Version und Dateien des MKP
checkmk-native-snmp-cache.service          systemd-Unit für die Site monitor
.github/workflows/build-mkp.yml             GitHub-Actions-Build
tools/build-in-checkmk.sh                  Nativer MKP-Build in der Checkmk-Site
mkps/                                      Ablage für gebaute Pakete
docs/                                      Nutzer-, Admin- und Entwicklerdoku
tests/                                     Regressionstests
```
