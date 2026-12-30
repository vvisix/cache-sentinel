# Cache Sentinel 1.1.0-rc.2

Local Windows x64 candidate. The installer bundles its interpreter and adds English and Spanish setup, optional startup, native notifications and an optional skill. [Windows instructions](WINDOWS.md)

Candidata local para Windows x64. Incluye intérprete propio, asistente bilingüe, inicio opcional, notificaciones nativas y skill opcional. [Instrucciones para Windows](WINDOWS.es.md)

## 1.1.0-rc.1 • archive

**Unpublished candidate.** [Installation and rollback](INSTALL.md) · [Changelog](../CHANGELOG.md) · [Measurement](measurement.md)

## English

This Windows-first release adds opt-in sign-in startup, improves handling of large histories, and separates model changes, compactions and preserved cache volume from unexpected drops. Existing reports may have different incident counts after recalculation. No automatic model routing is included in this release.

The reviewed package contains the same application and installer as the earlier RC archive, plus updated documentation and a separate read-only stability test. On Windows, run the following in PowerShell from the extracted directory while one installed watcher is running.

```powershell
.\tests\stability.ps1 -Minutes 30 -Interval 5
```

The sampler writes private CSV measurements under `.local`. It checks process continuity, snapshot freshness and reported I/O errors. CPU seconds are cumulative for the process. Divide their change by elapsed seconds for CPU core utilization. Inspect private memory, resident memory and handle trends separately. A short test cannot rule out slow leaks.

Verified locally with Python 3.10 on Windows, Codex Desktop usage records and CLI discovery. Windows accepted a simulated notification and the tester confirmed seeing it. Sign-in after a real Windows restart, a complete interactive CLI task, the VS Code extension and the hosted CI matrix remain unverified. The optional skill uses ordinary Codex interactions. Token counters indicate observed reuse. They cannot prove savings caused by the monitor.

## Español

**Candidata sin publicar.** Agrega inicio opcional con Windows, acota la memoria necesaria para archivos grandes y evita presentar las transiciones de contexto como pérdidas inesperadas. Al recalcular pueden cambiar los incidentes históricos. AutoRouter está separado de esta entrega.

El paquete revisado conserva la aplicación y el instalador del ZIP candidato anterior. Añade documentación y una prueba de estabilidad independiente. Ejecutá el comando anterior en PowerShell con un solo monitor instalado y activo. Los CSV privados se guardan en `.local`. La prueba controla continuidad, actualización de informes y errores de lectura o escritura. Revisá por separado CPU, memoria privada, memoria residente e identificadores abiertos. Una prueba breve no descarta fugas lentas.

Se verificaron Python 3.10 en Windows, registros de Desktop, detección de la CLI y recepción visual de un aviso simulado confirmada por el usuario. Faltan el ingreso real a Windows tras reiniciar, una tarea interactiva completa de CLI, la extensión de VS Code y la matriz de integración continua. Consultar una skill usa Codex normalmente. Los registros de reutilización no demuestran ahorros atribuibles al monitor.
