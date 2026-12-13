# Daily DevSecOps Labs

Prácticas breves de sistemas, ciberseguridad defensiva y análisis de datos. Cada entrega publicada incluye el código y una forma de comprobar el resultado con datos de ejemplo.

## Tres prácticas para empezar

| Práctica | Qué puedes comprobar | Evidencia |
| --- | --- | --- |
| [Contenedor sin privilegios](daily-labs/2026-12-10-infra-nonroot-healthcheck/) | El servicio devuelve `200` en `/health` y `404` en una ruta desconocida. La prueba también revisa el usuario y el control de salud del Dockerfile. | [3 pruebas](daily-labs/2026-12-10-infra-nonroot-healthcheck/test_service.py) |
| [Alertas de autenticación SSH](daily-labs/2026-12-09-soc-ssh-failure-window/) | La muestra genera una alerta. Se comprueban los límites de la ventana temporal, el rearme y los registros inválidos. | [4 pruebas](daily-labs/2026-12-09-soc-ssh-failure-window/test_detect.py) |
| [Anomalías en el volumen de accesos](daily-labs/2026-12-11-ai-auth-volume-baseline/) | En siete observaciones sintéticas hay dos aciertos positivos, tres negativos, un falso positivo y un falso negativo. | [3 pruebas](daily-labs/2026-12-11-ai-auth-volume-baseline/test_evaluate.py) |

Para ejecutar la primera práctica desde la raíz con Python 3.11 o posterior, usa estos dos comandos.

```sh
cd daily-labs/2026-12-10-infra-nonroot-healthcheck
python -m unittest discover -v
```

El mismo comando de pruebas funciona dentro de cada carpeta. El [índice](daily-labs/README.md) contiene las entregas publicadas. El [flujo de GitHub Actions](.github/workflows/daily-labs.yml) prepara archivos para revisión. La cola de ejercicios y los artefactos generados se contabilizan por separado.

## Uso diario

Requiere Python 3.11 o posterior. Coloca esta estructura en la raíz de tu repositorio de trabajo para preparar archivos en Git.

```bash
python scripts/daily_contribution.py
git diff --cached
python scripts/daily_contribution.py --check
```

El comando por defecto prepara los archivos de la entrega en el índice de Git cuando se ejecuta en su propio repositorio. Con el ZIP descomprimido también funciona sin Git. Usa `--no-stage` para preparar sólo los archivos y `--date YYYY-MM-DD` para reproducir una fecha concreta. Si Git está fuera del PATH, indica su ejecutable con `--git`.

```bash
python scripts/daily_contribution.py --commit
python scripts/daily_contribution.py --push
```

`--commit` crea el commit local con el mensaje convencional del laboratorio y usa tu identidad Git configurada. `--push` incluye ese paso y publica sólo el commit de la entrega sobre la rama homónima de `origin`. La rama remota debe existir y estar en el padre inmediato del commit. Git rechazará divergencias; el script no fuerza actualizaciones. Si el push falla, revisa el estado y vuelve a ejecutar `--push` para la misma fecha. El modo predeterminado deja la publicación pendiente de revisión.

El script valida los archivos y las pruebas antes de promoverlos a `daily-labs/`. Al preparar un commit vuelve a comprobar el contenido del índice de Git. Rechaza cambios preparados ajenos, enlaces simbólicos, datos binarios, archivos de más de 64 KiB, entregas de más de 256 KiB y coincidencias con patrones de credenciales, correos, rutas personales o IPs fuera de los rangos de ejemplo. El análisis se limita al contenido de la entrega. Para revisar también el historial y los cambios hechos por otros medios, usa el escáner de secretos del repositorio. [Documentación de Gitleaks](https://github.com/gitleaks/gitleaks)

### Mantener la cola

Cada carpeta de `lab-queue/` contiene `lab.json`, `README.md`, los archivos del ejercicio y al menos una prueba `test_*.py` ejecutable con `unittest`. Añade ejercicios revisados con identificadores nuevos. Conserva los campos y las convenciones de los ejemplos existentes. Se ejecuta el código de las pruebas de la cola, así que incorpora sólo fuentes revisadas y fixtures sintéticos. Para reglas o configuraciones que requieran un validador específico, invócalo desde las pruebas del laboratorio.

La cola inicial incluye un laboratorio probado por tema. La fecha y los identificadores se toman de las entregas existentes. Una segunda ejecución el mismo día revalida la misma entrega, sin añadir otra fila. El script salta temas agotados y termina sin cambios cuando no quedan aportaciones inéditas. Si una ejecución se interrumpe y deja `.daily.lock`, confirma que el proceso ya terminó antes de retirar ese archivo y reintentar.

## Programación

| Opción | Uso | Ventaja | Límite |
| --- | --- | --- | --- |
| GitHub Actions | El [workflow](.github/workflows/daily-labs.yml) de la rama por defecto se ejecuta a las 09:17 de Madrid y sube las entregas nuevas como artefactos para revisión. | Funciona aunque tu ordenador esté apagado. El token tiene permisos de lectura. | La ejecución programada puede retrasarse. En repositorios públicos se desactiva tras 60 días sin actividad. La rotación avanza cuando el laboratorio y su fila en el índice se incorporan a la rama por defecto. |
| Task Scheduler / cron local | Programa `python scripts/daily_contribution.py` con el repositorio como directorio de trabajo. | Trabaja sobre tu copia local y permite revisar el diff antes de publicar. | Depende de que el equipo esté disponible y de que Python y Git estén accesibles para el usuario de la tarea. |

[GitHub Actions · eventos programados](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) · [Sintaxis y zona horaria](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onschedule)

En **Actions → Prepare daily DevSecOps lab → Run workflow**, usa la fecha de Madrid o indica una fecha en formato `YYYY-MM-DD`. La ejecución manual también puede revalidar y empaquetar una entrega que ya figura en el índice. El artefacto `daily-lab-YYYY-MM-DD` contiene el laboratorio y el índice actualizado. El workflow deja la incorporación al repositorio en manos de quien revisa el artefacto.

### Windows Task Scheduler

Ejecuta este ejemplo desde el repositorio cuando quieras activar la tarea. Resuelve Python a un ejecutable que puedas usar en la sesión programada.

```powershell
$repo = (Get-Location).Path
$python = (Get-Command python -ErrorAction Stop).Source
$script = Join-Path $repo 'scripts\daily_contribution.py'
$action = New-ScheduledTaskAction -Execute $python -Argument ('"{0}"' -f $script) -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At '09:17'
Register-ScheduledTask -TaskName 'Prepare DevSecOps Lab' -Action $action -Trigger $trigger
```

[Microsoft Learn · New-ScheduledTaskTrigger](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/new-scheduledtasktrigger)

### Cron local

Adapta las rutas en el `crontab` del usuario. La tarea usa la zona horaria de tu servicio cron.

```cron
17 9 * * * cd /ruta/al/repositorio && /usr/bin/python3 scripts/daily_contribution.py
```
