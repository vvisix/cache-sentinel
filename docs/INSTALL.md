# Windows installation and rollback

For the standalone installer, follow [Windows setup](WINDOWS.md) or [Instalación en Windows](WINDOWS.es.md). The commands below apply to the Python distribution.

## English

Use a regular Windows account with Python 3.10+ and compatible local Codex session files. Extract the trusted ZIP to a separate directory. In PowerShell, open that directory and check the version before installing.

```powershell
python --version
python -m cache_sentinel --version
python -m unittest discover -s tests
python install.py --skill --autostart on
$cs = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
& $cs start --mode advisor --idle-minutes 25
& $cs status
python install.py --autostart status
```

Both flags are optional. Use `python install.py` for a first installation without the global skill or startup shortcut. Keep Python installed. Automatic startup needs Windows PowerShell, Windows Script Host and pythonw.exe. Windows can independently disable startup. Check the running status after sign-in. The startup shortcut uses advisor mode and 25 minutes. Custom manual arguments do not change the shortcut.

For upgrades, first save the private output of `& $cs status --json` somewhere outside the project. Note the mode, idle time, custom home and shortcut choice. Stop the watcher with `& $cs stop`. Keep the old source archive and back up the entire per-user CacheSentinel directory, the skill if installed, and any custom state directory. Never share these files. Re-run the installer from the new directory and restart with the recorded options.

To disable startup, stop and run `python install.py --autostart off`. To uninstall, stop and run `python install.py --uninstall` from the **installed version's** source directory. The installer checks ownership and keeps private snapshots. Avoid overwriting locally modified files. To return to 1.0.0, uninstall the candidate first, then run the old installer and restart with the saved settings. The older installer does not recognize the newer startup manifest. Preserve the state directory and original Codex session files. Never restore an old snapshot over newer measurements.

## Español

Usá una cuenta normal de Windows, Python 3.10 o superior y registros locales compatibles de Codex. Descomprimí el ZIP en otra carpeta y abrila en PowerShell. Los comandos anteriores verifican la versión, ejecutan las pruebas e instalan con la skill y el inicio automático opcionales. Para una primera instalación sin ambos, usá `python install.py`. Conservá Python. El arranque necesita Windows PowerShell, Windows Script Host y pythonw.exe. Windows puede bloquear el inicio por separado. Comprobá el estado al volver a ingresar. El acceso directo usa advisor y 25 minutos aunque hayas iniciado manualmente con otras opciones.

Antes de actualizar, guardá en privado el resultado de `& $cs status --json`, las opciones de inicio y cualquier carpeta personalizada. Ejecutá `& $cs stop`. Guardá el ZIP de la versión anterior y una copia de la carpeta CacheSentinel del usuario, la skill si está instalada y los datos personalizados. Ejecutá el instalador nuevo y reiniciá con las opciones registradas.

Para desactivar el arranque, detené el monitor y usá `python install.py --autostart off`. Para desinstalar, detenelo y ejecutá `python install.py --uninstall` desde la carpeta de la **versión instalada**. La desinstalación conserva los informes privados. Para regresar a 1.0.0 desinstalá primero la candidata. El instalador anterior no reconoce el nuevo manifiesto de Inicio. Ejecutá el instalador anterior y reiniciá con la configuración guardada. Conservá los registros de Codex y los datos actuales sin reemplazarlos por informes viejos.
