# Prüfbericht für SNMP Cache 1.1.1

## Ergebnis

Die Version wurde am **28. November 2026** auf `monitor` mit **Checkmk 2.5.0p21 Ultimate** geprüft und aktiviert. Korrekturen aus der Prüfung sind im ausgelieferten MKP enthalten. Der Prüfstand umfasst den vorhandenen SNMPv2c-Simulator und zwei getrennte lokale SNMP-Testagenten für v2c und v3.

## Befunde und Korrekturen

| Befund | Korrektur und Nachweis |
| --- | --- |
| Ein manueller Abruf konnte parallel zum laufenden Scheduler-Abruf desselben Hosts starten. | Separater nicht blockierender Lock pro Host. Der Regressionstest hält den Lock und prüft, dass ein zweiter Aufruf keinen Abruf startet. |
| Die Dateizeit war nicht ausdrücklich an den Abschluss des vollständigen Walks gebunden. | Der Collector setzt den Zeitstempel nach erfolgreichem Abschluss und veröffentlicht die Datei danach atomar. Der Test lässt die Transportfunktion absichtlich mit einem alten Zeitstempel schreiben. |
| Der Alterscheck konnte einen Verzeichniseintrag als Walk behandeln oder einen deutlich in der Zukunft liegenden Zeitstempel auf null Sekunden begrenzen. | Dateityp und Zeitstempel werden geprüft. Ein Verzeichnis und mehr als 60 Sekunden Zukunft ergeben UNKNOWN. |
| Ein Site-Aufruf ohne `OMD_ROOT` lieferte einen Python-Fehler. | Der Alterscheck liefert einen lesbaren UNKNOWN-Status und Exitcode 3. |
| Ein im Stored-Walk-Modus versehentlich ausgewählter No-IP-Host hatte keine explizite Abbruchbedingung vor dem Netzwerkabruf. | Der Collector lehnt Hosts mit No-IP-Konfiguration ab. |
| Das Dienstjournal unterschied einen überschrittenen Worker-Timeout nicht vom sonstigen Prozessfehler. | Der Hauptprozess protokolliert Timeout und Prozessstatus getrennt. Rohausgaben des SNMP-Abrufs bleiben aus dem Journal. |

## Ausgeführte Prüfungen

| Prüfschritt | Ergebnis |
| --- | --- |
| Python-Syntax und Alterscheck auf Windows | Fünf Tests bestanden. |
| Regressionstests als Checkmk-Site-Benutzer unter Linux | Elf Tests bestanden. Enthalten sind Altersgrenzen, fehlende und zurückgezogene Walks, manuelle Walks, Veröffentlichung nach Abschluss, Abbruch bei Teilfehler, Ablauf und gleichzeitiger Abruf. |
| Checkmk-Plug-in-Validierung | Active Check, Regelsatz, Formular und referenzierte Regeln wurden erfolgreich validiert. |
| Nativer v2c-Test | Normale Host-Einstellungen, Hintergrund-Walk und Discovery nach Abschalten des isolierten SNMP-Agenten. 45 Services erkannt, einschließlich SNMP Info und Uptime. |
| Nativer v3-Test | Getrennter Agent mit authPriv und AES-128. SHA-1, SHA-224, SHA-256, SHA-384, SHA-512 und MD5 wurden einzeln geprüft. In jedem Durchlauf wurden nach Abschalten des isolierten Agenten 45 Services erkannt, einschließlich SNMP Info und Uptime. |
| Live-Abruf nach Neustart des Collectors | SNMP.test erhielt einen neu publizierten Walk mit 120 OIDs, 3.997 Bytes und Dateimodus 0600. Die erste Veröffentlichung nach Dienststart lag rund 142 Sekunden später. Eine zweite planmäßige Veröffentlichung folgte rund 203 Sekunden nach der ersten. Die native Discovery war danach weiterhin vollständig. |
| Native Prüflaufzeit während der Live-Prüfung | Die Discovery brauchte etwa 0,1 Sekunden, der lokale Check etwa 0,01 Sekunden. SNMP Info, Uptime, Interface 2, Check_MK, Check_MK Discovery und SNMP cache age meldeten OK. |
| Release-Artefakt | Die vier installierten Paketdateien stimmen bytegenau mit dem Projekt überein. SHA-256 des MKP steht unten. |

```text
snmp_cache-1.1.1.mkp
2e0ab7e0ce2416ff76a3e4b8e5e67855e8258be6704e95c7c41a5edd50dea6c9
```

## Freigabegrenzen

- Geprüft ist die konkrete Ultimate-Version 2.5.0p21. Die nächste Checkmk-Version benötigt eine eigene Kompatibilitätsprüfung, weil der Collector interne Checkmk-Schnittstellen verwendet.
- Der v3-Integrationstest deckt die aufgeführten Authentifizierungsverfahren mit authPriv und AES-128 bei einem Kontext ab. Für Geräte mit mehreren oder abschnittsspezifischen Kontexten ist der Cache nicht vorgesehen.
- Es gab keinen Lasttest mit großen Geräteflotten, sehr umfangreichen Walks oder mehreren verteilten Sites. Vier parallele Worker und das Budget von zehn Minuten pro Gerät bleiben Planungsgrenzen.
- Native Checks bewerten bei jeder Ausführung den zuletzt publizierten Zeitstand. Zeitabhängige Messwerte, vor allem Schnittstellenraten, können zwischen zwei Walks flach bleiben und bei der nächsten Veröffentlichung springen. Auch ein aus Uptime errechneter Startzeitpunkt kann zwischen Aktualisierungen wandern. Eine gleichwertige Ratenauflösung gegenüber Live-SNMP wurde nicht nachgewiesen.
- Der Altersservice bleibt die Kontrolle für die Messwertfrische, auch falls der Collector gestoppt ist und ein alter Walk noch gelesen werden kann.
