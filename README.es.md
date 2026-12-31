# Cache Sentinel 1.1.0-rc.2

[![GitHub Actions](https://github.com/vvisix/cache-sentinel/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/vvisix/cache-sentinel/actions/workflows/tests.yml?query=branch%3Amain)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![v1.1.0-rc.2](https://img.shields.io/badge/version-1.1.0--rc.2-007891)](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2)

[English](README.md) · [Método y limitaciones](docs/measurement.md) · MIT

[Instalación y vuelta a la versión anterior](docs/INSTALL.md) · [Notas de lanzamiento](docs/RELEASE.md) · [Cambios](CHANGELOG.md)

Monitor local de prompt caching para Codex. Lee los JSONL de sesiones de forma incremental, compara cada hilo con su historial y comprueba la reutilización en las siguientes respuestas normales. Funciona de forma independiente. La skill es opcional.

**El monitoreo automático consume cero tokens de IA.** No envía telemetría, peticiones a modelos ni mensajes para mantener activa la caché. Consultar una skill desde Codex sí forma parte del uso normal de Codex. El asistente de Windows incluye Python. Para ejecutar desde el código fuente necesitás Python 3.10 o superior.

## Instalador para Windows · x64

1. Iniciá sesión en GitHub con una cuenta que tenga acceso a la [prerelease privada](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2). Descargá [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) y su [archivo SHA-256](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe.sha256).
2. Abrí el archivo de verificación con el Bloc de notas. Desde la carpeta de descarga podés calcular la suma en el Símbolo del sistema con `certutil -hashfile CacheSentinel-Setup.exe SHA256`. Si el resultado difiere del primer valor del archivo, cancelá la instalación.
3. Abrí el EXE, elegí español o inglés y seleccioná las opciones de inicio automático, avisos y skill de Codex. El asistente incluye Python y funciona sin conexión con una cuenta estándar.
4. Dejá marcada la opción **Iniciar Cache Sentinel ahora**. En el menú Inicio, usá **Cache Sentinel** para iniciar el monitor y **Detener Cache Sentinel** para pararlo.

Si preferís usar tu propio Python 3.10 o superior, descargá el [ZIP del proyecto](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip) y su [archivo SHA-256](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/cache-sentinel-1.1.0-rc.2.zip.sha256). Verificá la suma del ZIP, extraelo y abrí la carpeta que contiene `install.py`. Seguí la [guía para Python](docs/INSTALL.md).

**Validación pendiente.** Probamos el instalador en Windows 11 x64. Quedan por comprobar Windows 10 y el inicio automático tras cerrar y volver a iniciar sesión. El acceso directo se probó dentro de una sesión activa.

Esta candidata carece de firma digital y Windows SmartScreen puede mostrar una advertencia. Comprobá la procedencia y la suma SHA-256 antes de instalar. [Guía de Windows y actualizaciones](docs/WINDOWS.es.md) · [Compilación](windows/BUILD.md)

## Probar sin instalar

```powershell
python -m cache_sentinel analyze
python -m cache_sentinel analyze --sessions
python -m cache_sentinel analyze --since 2026-12-01T00:00:00Z --until 2026-12-31T23:59:59Z --json
python -m cache_sentinel watch
```

Ctrl+C detiene el monitoreo en primer plano. Para ver cada medición usá `analyze --json --events`. Las fechas incluyen ambos extremos y requieren zona horaria. El cálculo puede usar antecedentes previos al inicio y descarta las respuestas posteriores al final.

Verificado con registros locales de Desktop en Windows. La compatibilidad con CLI y VS Code depende de que guarden el mismo formato en `sessions` o `archived_sessions`, dentro de `CODEX_HOME` (por defecto `~/.codex`). Indicá otra carpeta con `--home RUTA` antes del comando. Un entorno remoto necesita registros accesibles. Los recuentos de archivos y errores describen el escaneo actual, incluso cuando se filtran las respuestas por fecha.

## Instalación alternativa en Windows con Python

```powershell
python install.py --skill
$cs = "$env:LOCALAPPDATA\CacheSentinel\cache-sentinel.cmd"
& $cs start
& $cs status
& $cs test-notification
& $cs stop
```

Omití `--skill` para instalar solo la aplicación. El instalador prepara un ejecutable Python en formato zip y un lanzador local. Conservá Python instalado. No cambia el PATH ni la configuración de Codex. El proceso sigue en segundo plano hasta que lo detengas o cierres sesión. Las notificaciones usan Windows PowerShell y dependen de las preferencias del sistema. Consultá `status --json` para revisar el estado de envío y la hora del informe.

### Inicio automático opcional con Windows

Viene desactivado en la primera instalación. Detené el monitor antes de cambiar la opción. Ejecutá uno de estos comandos desde la carpeta descomprimida.

- `python install.py --autostart on` instala o actualiza y crea un acceso directo en la [carpeta Inicio del usuario](https://support.microsoft.com/en-us/windows/experience/startup-boot/configure-startup-applications-in-windows).
- `python install.py --autostart status` comprueba el acceso directo sin hacer cambios.
- `python install.py --autostart off` instala o actualiza sin el acceso directo.

Las actualizaciones conservan la elección. Al iniciar sesión se ejecuta `pythonw.exe` en modo advisor con un umbral de 25 minutos y la carpeta de Codex disponible al ingresar. Windows PowerShell crea el acceso directo. Windows puede deshabilitar el inicio por separado. Comprobá el proceso con `& $cs status` después de ingresar. La desinstalación quita el acceso directo administrado.

| Modo | Comportamiento |
| --- | --- |
| `monitor` | Registra el consumo en silencio. |
| `advisor` (predeterminado) | Cache Recovery Advisor analiza caídas, avisa del riesgo estimado y verifica la reutilización posterior. |
| `assisted` | Agrega una propuesta para retomar un hilo elegible con el mismo modelo y exige autorización. |

```powershell
& $cs start --mode assisted --idle-minutes 25
& $cs status
& $cs assist ID_DEL_INCIDENTE
```

Detené el proceso antes de cambiar de modo. Tomá el identificador del informe de Assisted Recovery. Si el hilo está inactivo y cerrado en otros clientes, revisá el comando que se propone. Solo escribir exactamente `RESUME <id>` abre `codex resume` de manera interactiva sin enviar un mensaje. Puede cambiar el estado del hilo. Enter cancela. No hay cambios automáticos en configuraciones, skills o sesiones.

La skill global `$cache-sentinel` consulta la herramienta local y se instala en `~/.agents/skills/cache-sentinel`. Si aún no aparece, reabrí Codex.

## Interpretar el informe

La tasa se calcula sobre entradas con datos de caché conocidos. El razonamiento se muestra por separado y no se vuelve a sumar a la salida. La estimación en USD usa tarifas estándar de la API y excluye respuestas sin precio verificable. La cuota real del plan no se deduce de estos datos.

Se compara la mediana de hasta diez respuestas previas, con al menos tres muestras. Se señala una caída de 30 puntos porcentuales o más desde una base mínima del 70 % con al menos 2.048 tokens sin caché. Los cambios de modelo, las compactaciones y el crecimiento de la entrada que conserva el volumen cacheado se clasifican aparte. Se buscan dos respuestas consecutivas entre las tres siguientes, hasta 10 puntos por debajo de la base o por encima de ella, con un mínimo del 70 % y 1.024 tokens cacheados por respuesta. Un cambio de modelo, compactación o medición incompleta puede interrumpir la verificación.

El aviso tras 25 minutos es configurable y estimativo. Una caída tras una pausa admite varias explicaciones. La herramienta no puede conocer la expiración exacta ni restaurar la caché del servidor. Una recuperación observada tampoco demuestra que el aviso haya generado un ahorro. Consultá el [método detallado](docs/measurement.md).

## Mantenimiento

```powershell
& $cs stop
python install.py --uninstall
python -m unittest discover -s tests
```

Para actualizar, detené el proceso y repetí la instalación. Se protegen los archivos modificados. La desinstalación conserva el informe y los avisos en `%LOCALAPPDATA%\CacheSentinel\data`. Contienen horarios, identificadores seudónimos, nombres de modelos y métricas. Tratá esos datos como privados. No se copian conversaciones. Evitá adjuntar informes o registros reales a incidencias públicas.

En otros sistemas usá la CLI desde el código fuente con avisos por consola. El instalador está dirigido a Windows. Proyecto independiente de OpenAI.
