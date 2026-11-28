# MKP-Pakete

Fertige Releases enthalten das MKP, `SHA256SUMS` und die systemd-Unit. Der Tag entspricht der Paketversion, zum Beispiel `1.1.2`. [Aktuelles GitHub Release](https://github.com/heradon/snmp_cache/releases/latest)

Testbuilds von `main` stehen in einem erfolgreichen Lauf unter **Artifacts → snmp-cache-mkp**. [GitHub Actions](https://github.com/heradon/snmp_cache/actions/workflows/build-mkp.yml)

MKP-Dateien werden beim Bauen erzeugt und lokal in diesem Ordner abgelegt. In Git liegt das [Paketmanifest](../snmp_cache.MANIFEST). Für einen lokalen Build brauchst du eine Checkmk-Build-Site oder das offizielle Checkmk-Container-Image. Befehle und Prüfschritte stehen im [Entwicklerhandbuch](../docs/ENTWICKLUNG.md#mkp-bauen-und-freigeben).
