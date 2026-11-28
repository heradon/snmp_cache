# Entwicklerhandbuch für den Checkmk SNMP-Cache

Das MKP verbindet das eingebaute Stored-Walk-Backend von Checkmk mit einem Hintergrundprozess. Die erkannten Services bleiben native Checkmk-Services. Die einzige zusätzliche Service-Implementierung ist der optionale Alterscheck.

## Einstiegspunkte

| Datei | Aufgabe |
| --- | --- |
| `lib/python3/cmk_addons/plugins/snmp_cache/libexec/snmp_cache.py` | Ermittelt Hosts, plant Abrufe, erstellt vollständige Walks und zieht abgelaufene Dateien zurück. |
| `lib/python3/cmk_addons/plugins/snmp_cache/libexec/check_snmp_cache_age` | Aktiver Check für das Alter des Dateistands, inklusive Exitcodes und Performance-Daten. |
| `lib/python3/cmk_addons/plugins/snmp_cache/rulesets/cache_age.py` | Checkmk-Formular für WARN und CRIT in Sekunden mit Validierung. |
| `lib/python3/cmk_addons/plugins/snmp_cache/server_side_calls/cache_age.py` | Erzeugt den Check-Aufruf mit den Regelwerten und dem Checkmk-Hostnamen. |
| `checkmk-native-snmp-cache.service` | Startet den Collector als Site-Benutzer in dessen Checkmk-Umgebung. |
| `snmp_cache.MANIFEST` | Versionierte Paket-Metadaten und Liste der Checkmk-Dateien. |
| `tests/` | Regressionstests für Dateilebenszyklus, Fehlerfälle, Locking und Alterscheck. |

## Datenfluss

1. Der Hauptprozess lädt die lokale Checkmk-Site-Konfiguration. `selected_hosts()` filtert auf aktive, online geschaltete SNMP-Hosts, die Checkmk auf das Backend `STORED_WALK` eingestellt hat.
2. Der Scheduler hält bis zu vier Worker und startet pro Host einen Kindprozess. Er nutzt monotone Zeit für Fälligkeiten und stellt nach Abschluss 60 Sekunden bis zur nächsten Fälligkeit ein. Die Hostliste wird alle 30 Sekunden erneuert.
3. Der Kindprozess lädt die Checkmk-Konfiguration erneut. Die IP-Auflösung ignoriert dabei ausschließlich die hostbezogene Stored-Walk-Umleitung, damit die regulär konfigurierte IP oder DNS-Auflösung zum Gerät führt. `make_snmp_config()` erzeugt die SNMP-Version, den Port und die Credentials.
4. Der Abruf verwendet das Inline-Backend und die Checkmk-Walk-Implementierung. Der Debug-Modus sorgt in diesem Kindprozess dafür, dass ein Fehler in einem Teilbaum als Ausnahme durchgereicht wird.
5. Eine temporäre Datei auf demselben Dateisystem nimmt den Walk auf. Nach einem erfolgreichen, nicht leeren Abruf erhält sie den Abschlusszeitstempel. `os.replace()` veröffentlicht sie atomar unter dem Checkmk-Hostnamen.
6. Die native Discovery und der Core lesen diesen Walk mit dem üblichen Checkmk-Backend. Der aktive Alterscheck liest ausschließlich Dateimetadaten. Seine Laufzeit hängt deshalb nicht von UDP-Antworten ab.

## Konsistenz, Nebenläufigkeit und Fehlerpfade

**Abfrage pro Host.** Der nicht blockierende `.refresh-<Host>`-Lock gilt für den gesamten Abruf. Er verhindert eine zweite gleichzeitige Abfrage, auch wenn ein Administrator manuell einen Refresh startet. Ein Prozessende gibt den Lock frei. Der persistente Lock-Pfad wird wiederverwendet.

**Veröffentlichung und Ablauf.** Der separate Marker-Lock schützt den kurzen Dateiwechsel. Leser können vor dem Wechsel eine alte vollständige Datei und danach die neue vollständige Datei öffnen. Ein fehlgeschlagener Walk, ein leerer Walk oder das Zeitlimit darf den veröffentlichten Pfad nicht ersetzen. Abgelaufene Dateien werden in `.stale-<Host>` umbenannt. Der Alterscheck kann deren Zeitstempel für Diagnosen verwenden.

**Bestandsschutz.** Existiert bereits eine aktive Datei ohne Eigentumsmarker, behandelt der Collector sie als manuell verwaltet. Marker mit mehrfach aufeinanderfolgenden `managed`-Zeilen aus älteren Builds werden weiter erkannt. Entferne Marker nur gezielt, wenn du die Verantwortung für eine Datei vom Collector auf manuelle Pflege überträgst.

**Fehlerprotokollierung.** Kindprozesse verwenden die native SNMP-Implementierung und können Diagnoseausgaben erzeugen. Der Hauptprozess verwirft diese Ausgaben und protokolliert Host, Prozessstatus oder Timeout. Das verhindert, dass SNMP-Geheimnisse über ein ausführliches Debug-Log ins Journal geraten. Der Exitcode für einen manuell gestarteten Abruf ist bei einem Fehler ungleich null.

**Alter und Zeit.** Scheduler-Intervalle hängen an `time.monotonic()`. Der persistierte Alterungsnachweis hängt an der Dateizeit und der Systemzeit. Der Alterscheck akzeptiert kleinen Uhrversatz und meldet einen Zeitstempel mehr als 60 Sekunden in der Zukunft als UNKNOWN.

| Prüfung | Ergebnis |
| --- | --- |
| Gültige Datei unter WARN | Exit 0 |
| Alter ab WARN und unter CRIT | Exit 1 |
| Alter ab CRIT, fehlender, leerer oder zurückgezogener Walk | Exit 2 |
| Ungültige Parameter, unpassender Dateityp, Metadatenfehler oder auffällige Uhrzeit | Exit 3 |

Performance-Daten verwenden `cache_age=<Sekunden>s;<WARN>;<CRIT>;0;`. Die GUI und der ausführbare Check prüfen beide `0 < WARN < CRIT ≤ 900`.

## Schnittstellen und Kompatibilität

Die Regel- und Active-Check-Registrierung erfolgen über die Checkmk-Plugin-APIs. Die Auswahl des nativen Backends, das Laden der Site-Konfiguration und der Walk-Abruf verwenden zusätzlich interne Checkmk-Funktionen. Die Referenzversion ist 2.5.0p21 Ultimate. Führe vor Freigabe einer anderen Version die Unit-Tests, einen v2c- und einen v3-Walk sowie native Discovery erneut aus. Bei Community-Editionen kann das Inline-Backend fehlen. Abschnittsspezifische und mehrere SNMPv3-Kontexte werden abgewiesen, weil das gespeicherte Walk-Format sie nicht eindeutig abbildet.

Weitere bekannte Grenzen sind das 600-Sekunden-Budget für einen ganzen Walk, vier Worker sowie die Unterscheidung zwischen einem SNMP-Timeout und einem aus anderem Grund nicht vollständig publizierten Walk auf Ebene des Dienstjournals. Checkmk übernimmt während einer langsamen Aktualisierung die zuletzt vollständig veröffentlichten Werte.

## Tests ausführen

Auf Windows läuft der Dateialter-Check mit der dort verfügbaren Python-Laufzeit.

```powershell
py -B -m unittest discover -s tests -p test_cache_age.py -v
```

Auf einer Testsite mit installiertem Checkmk werden beide Testdateien ausgeführt. Lege dafür den Projektbaum in einem für den Site-Benutzer lesbaren Testverzeichnis ab. Die Collector-Tests patchen die native Transportfunktion und arbeiten in temporären Verzeichnissen.

```bash
sudo -iu monitor
cd /pfad/zum/testbaum/snmp-cache
python3 -B -m unittest discover -s tests -v
cmk-validate-plugins
```

### Integrationstest für eine Freigabe

1. Lege einen eigenen Testhost mit dem üblichen SNMP-Setup in einer Testsite an. Teste zunächst SNMPv2c, dann einen v3-Agenten mit `authPriv`, SHA-256 und AES. Verwende temporäre Zugangsdaten und eine eindeutige Host-ID.
2. Wähle den Host über die native Stored-Walk-Regel aus. Prüfe, dass `--list` ihn enthält und der erste Walk einen Zeitstempel, Daten und Modus 0600 aufweist.
3. Stoppe den isolierten Upstream-Agenten. Prüfe native Discovery und einen lokalen Check. Bekannte Services wie **SNMP Info** und **Uptime** sollen aus dem bereits gespeicherten Walk weiter bewertet werden.
4. Prüfe einen verzögerten Abruf von etwa 140 Sekunden. Vergleiche die Dateizeit vor und nach dem Abruf und führe währenddessen eine native Discovery aus.
5. Prüfe eine rechtzeitige Aktualisierung nach einem Fehler, die Altersgrenzen und das Verhalten eines zurückgezogenen Walks. Manipuliere die Dateizeit ausschließlich an Testdateien. Lass produktive Walks und die Systemzeit unangetastet.
6. Vergleiche die installierten Dateien bytegenau mit den Projektdateien und prüfe, dass das zu liefernde MKP die aktivierte Version enthält.

## MKP bauen und freigeben

GitHub Actions baut das MKP bei Pushes auf `main`, bei Pull Requests gegen `main`, bei Versions-Tags und bei einem manuellen Start. Der Workflow legt im offiziellen Container `checkmk/check-mk-community:2.5.0p21` die temporäre Site `mkbuild` an. Innerhalb der Site laufen die Regressionstests, `cmk-validate-plugins` und der native Paketbau mit `mkp package`. Ein Tag-Build vergleicht den Git-Tag mit der vom MKP-Manifest vorgegebenen Paketversion. Nur wenn beides exakt übereinstimmt, veröffentlicht GitHub das MKP, die SHA-256-Prüfsumme und die systemd-Unit im Release. Der Community-Container dient als Build-Umgebung. Der Laufzeittest des Inline-SNMP-Collectors erfolgt auf Ultimate.

### GitHub Release veröffentlichen

1. Setze `version` in `snmp_cache.MANIFEST` auf die neue Paketversion und pushe die Änderungen auf `main`.
2. Erstelle einen annotierten Tag mit exakt dieser Version. Für Paketversion `1.1.2` lautet der Tag `1.1.2`. Die Tag-Nachricht wird als Release-Text übernommen.
3. Pushe den Tag. Nach dem erfolgreichen Build erscheinen MKP, Prüfsumme und systemd-Unit unter **Releases**.

```bash
git tag -a 1.1.2 -m "SNMP Cache 1.1.2"
git push origin refs/tags/1.1.2
```

Falls nur die Veröffentlichung scheitert, starte **Build Checkmk MKP** auf `main` manuell mit dem vorhandenen Tag im Feld `release_tag`. Der Workflow prüft und baut den getaggten Stand erneut.

### MKP manuell bauen

Das Manifest `snmp_cache.MANIFEST` liefert die Metadaten und Paketdateien. Checkmks `mkp package` erzeugt daraus `info` und `info.json`. Für einen manuellen Build nutze eine separate Build-Site. Kopiere den Ordner `lib/python3/cmk_addons/plugins/snmp_cache` in `~/local/lib/python3/cmk_addons/plugins/`. Dateien unter `libexec` werden auf der Linux-Site mit LF-Zeilenenden benötigt. Der aktive Check braucht Modus 0755. Der Collector wird vom Site-Python geladen.

```bash
chmod 755 ~/local/lib/python3/cmk_addons/plugins/snmp_cache/libexec/check_snmp_cache_age
cmk-validate-plugins
mkp inspect /pfad/zum/snmp_cache-1.1.2.mkp
# Titel, Version, Produktbeschreibung und die vier Paketdateien im Manifest prüfen.
mkp package snmp_cache.MANIFEST
mkp list
mkp show snmp_cache
```

`mkp package` kann auf der verwendeten Checkmk-Version die Version direkt in der Build-Site aktivieren. Exportiere das erzeugte Paket aus `~/local/share/check_mk/enabled_packages/` und notiere dessen SHA-256. Halte Unit, Dokumentation und Regressionstests im Projektbaum. Lege das gebaute MKP unter `mkps/` ab. Die Unit wird separat installiert.
