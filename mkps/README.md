# MKP-Pakete

Den aktuellen Build findest du unter **Actions → Build Checkmk MKP**. Öffne einen erfolgreichen Lauf für `main` und lade unter **Artifacts** das Paket `snmp-cache-mkp` herunter. Es enthält das MKP, `SHA256SUMS` und die systemd-Unit. [GitHub Actions](https://github.com/heradon/snmp_cache/actions/workflows/build-mkp.yml)

MKP-Dateien werden beim Bauen erzeugt und lokal in diesem Ordner abgelegt. In Git liegt das [Paketmanifest](../snmp_cache.MANIFEST). Für einen lokalen Build führe im Repository `python3 tools/build_mkp.py` aus. Die Prüfschritte stehen im [Entwicklerhandbuch](../docs/ENTWICKLUNG.md#mkp-bauen-und-freigeben).
