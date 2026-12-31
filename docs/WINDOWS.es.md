# Instalación para Windows · 1.1.0-rc.2

[English](WINDOWS.md)

Probado en Windows 11 x64 con registros locales de Codex. Windows 10 x64 desde la versión 1809 es un destino pendiente de validación. El asistente incluye Python y funciona sin conexión.

1. Descargá [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) y su [archivo de verificación](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe.sha256) de la misma [versión preliminar](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2). Abrí el archivo de verificación con el Bloc de notas. Para calcular la suma, abrí el Símbolo del sistema en la carpeta de descarga y ejecutá `certutil -hashfile CacheSentinel-Setup.exe SHA256`. Si el resultado difiere del primer valor del archivo, cancelá la instalación.
2. Abrí el ejecutable, seleccioná **Español** y seguí el asistente. La instalación se realiza en la carpeta de programas de tu usuario.
3. Elegí las opciones que necesitás. El inicio al ingresar a Windows y la skill son opcionales. Los avisos vienen marcados en la primera instalación.
4. Al terminar, dejá marcada la opción de iniciar el monitor si querés usarlo de inmediato. Funciona en segundo plano. En el menú Inicio, **Cache Sentinel** lo inicia y **Detener Cache Sentinel** lo detiene. Al iniciar una sesión de Windows puede esperar a que Codex escriba sus primeros registros locales.

La candidata carece de firma digital. SmartScreen puede mostrar «Windows protegió su PC» o indicar un editor desconocido. Mantené activadas las protecciones. Si no podés verificar el origen, la integridad o Windows bloquea el programa, cancelá la instalación. La suma comprueba la integridad de la descarga. La identidad del editor requiere una firma confiable.

## Opciones y privacidad

Volvé a abrir el instalador para cambiar tus preferencias. Windows puede silenciar los avisos de **Cache Sentinel** desde Sistema → Notificaciones. El modo monitor también silencia los avisos. Los textos técnicos del monitor siguen en inglés. La skill opcional le permite a Codex consultar el informe local a pedido. Si ya tenés una skill propia o modificada, el asistente la conserva automáticamente y oculta la opción de instalarla. Reiniciá Codex si todavía no detecta la skill.

El programa lee los archivos de uso de Codex en tu equipo. No envía telemetría ni realiza solicitudes a modelos. Los informes pueden incluir horarios, identificadores seudónimos y contadores. Mantenelos en privado.

## Actualizar, quitar y volver a la versión anterior

Para actualizar una instalación hecha con el asistente, ejecutá el instalador nuevo desde tu misma cuenta. El asistente detiene el monitor de esa instalación y recuerda las opciones. Al volver a iniciarse, el monitor recupera el modo y el umbral válidos del último informe. La versión nueva recalcula las estadísticas a partir de los registros de Codex disponibles. Conservá esos registros.

Si usabas el instalador de Python, guardá una copia de los datos y del paquete anterior. El asistente comprueba las huellas del manifiesto original y conserva la skill. Respalda el comando administrado y retira de Inicio el acceso anterior. Elegí el inicio automático para usar el nuevo acceso. El comando anterior ahora ejecuta la versión de escritorio y consulta las mismas estadísticas. La desinstalación recupera el comando original y el acceso anterior si los archivos administrados siguen coincidiendo. Los lanzadores personalizados, accesos modificados y carpetas de estado personalizadas requieren revisión manual.

Los accesos de Inicio y de ingreso a Windows comparten un bloqueo. Podés volver a abrir el monitor cuando ya está activo. El acceso para detenerlo confirma el resultado. El estado JSON indica si sigue activo en `running`. Los campos `watcher_version` y `watcher_pid` identifican al proceso que escribió el último informe. La opción `--version` indica la versión del comando ejecutado.

Para quitar el programa, abrí **Configuración → Aplicaciones → Aplicaciones instaladas → Cache Sentinel → Desinstalar**. Se retiran los archivos administrados, los accesos directos, la identidad de avisos y la skill instalada que conserva su contenido original. Los informes privados se conservan en %LOCALAPPDATA%\CacheSentinel\data. Si querés eliminarlos, comprobá primero que ningún otro monitor los esté usando y guardá una copia si la necesitás.

Para volver a una versión anterior, detené el monitor, respaldá los datos actuales, desinstalá la candidata y reinstalá el paquete anterior. Para la versión distribuida con Python seguí la [guía de reversión](INSTALL.md). Una actualización interrumpida puede requerir ejecutar nuevamente el instalador. La distribución [ZIP con Python externo](INSTALL.md) sigue disponible.
