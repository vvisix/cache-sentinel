# Cache Sentinel 1.1.0-rc.2

[Windows x64 · Español](WINDOWS.es.md) · [English](WINDOWS.md) · [Changelog](../CHANGELOG.md)

## Español

Esta versión preliminar incorpora un instalador bilingüe por usuario con Python incluido. Al migrar desde rc.1 verifica el lanzador y el acceso de inicio administrados, conserva la skill y reutiliza las estadísticas locales. Los accesos del menú Inicio controlan una sola instancia del monitor.

**Descarga.** Elegí [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) para Windows x64 o [cache-sentinel-1.1.0-rc.2.zip](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip) para el código fuente con instalación mediante Python. Descargá el archivo .sha256 correspondiente y compará la suma antes de abrir el paquete. La guía incluye la actualización y la reversión.

**Pruebas y límites.** Se probaron en Windows 11 x64 la migración, la detención y el reinicio del monitor, el acceso de inicio y un aviso simulado. Faltan Windows 10, un inicio de sesión real después de reiniciar, una tarea interactiva completa con la CLI y la extensión de VS Code. El EXE carece de firma digital. SmartScreen puede mostrar un editor desconocido o bloquear la ejecución. Conservá las protecciones activas. Si no podés comprobar la procedencia o la integridad, cancelá la instalación.

## English

This prerelease adds bilingual per-user Windows setup with Python included. Migration from rc.1 verifies managed launchers and startup links, preserves the skill and reuses local statistics. The Start menu controls a single monitor instance.

**Download.** Choose [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) for Windows x64 or [cache-sentinel-1.1.0-rc.2.zip](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip) for the Python source distribution. Download its matching .sha256 file and compare the checksum before opening the package. The guide covers upgrades and rollback.

**Validation and limitations.** We tested migration, stopping and restarting the watcher, the startup shortcut and a simulated alert on Windows 11 x64. Windows 10, a real sign-in after reboot, a complete interactive CLI task and the VS Code extension remain unverified. The EXE is unsigned. SmartScreen may report an unknown publisher or block execution. Keep protections enabled. Cancel setup if you cannot verify the origin or integrity of the file.

## 1.1.0-rc.1 • archive

**Previous prerelease.** [Installation and rollback](INSTALL.md) · [Changelog](../CHANGELOG.md) · [Measurement](measurement.md)

## English

This Windows-first release adds opt-in sign-in startup, improves handling of large histories, and separates model changes, compactions and preserved cache volume from unexpected drops. Existing reports may have different incident counts after recalculation. No automatic model routing is included in this release.

The reviewed package contains the same application and installer as the earlier RC archive, plus updated documentation and a separate read-only stability test. On Windows, run the following in PowerShell from the extracted directory while one installed watcher is running.

```powershell
.\tests\stability.ps1 -Minutes 30 -Interval 5
```

The sampler writes private CSV measurements under `.local`. It checks process continuity, snapshot freshness and reported I/O errors. CPU seconds are cumulative for the process. Divide their change by elapsed seconds for CPU core utilization. Inspect private memory, resident memory and handle trends separately. A short test cannot rule out slow leaks.

Verified locally with Python 3.10 on Windows, Codex Desktop usage records and CLI discovery. Windows accepted a simulated notification and the tester confirmed seeing it. Sign-in after a real Windows restart, a complete interactive CLI task, the VS Code extension and the hosted CI matrix remain unverified. The optional skill uses ordinary Codex interactions. Token counters indicate observed reuse. They cannot prove savings caused by the monitor.

## Español

**Candidata anterior.** Agrega inicio opcional con Windows, acota la memoria necesaria para archivos grandes y evita presentar las transiciones de contexto como pérdidas inesperadas. Al recalcular pueden cambiar los incidentes históricos. AutoRouter está separado de esta entrega.

El paquete revisado conserva la aplicación y el instalador del ZIP candidato anterior. Añade documentación y una prueba de estabilidad independiente. Ejecutá el comando anterior en PowerShell con un solo monitor instalado y activo. Los CSV privados se guardan en `.local`. La prueba controla continuidad, actualización de informes y errores de lectura o escritura. Revisá por separado CPU, memoria privada, memoria residente e identificadores abiertos. Una prueba breve no descarta fugas lentas.

Se verificaron Python 3.10 en Windows, registros de Desktop, detección de la CLI y recepción visual de un aviso simulado confirmada por el usuario. Faltan el ingreso real a Windows tras reiniciar, una tarea interactiva completa de CLI, la extensión de VS Code y la matriz de integración continua. Consultar una skill usa Codex normalmente. Los registros de reutilización no demuestran ahorros atribuibles al monitor.
