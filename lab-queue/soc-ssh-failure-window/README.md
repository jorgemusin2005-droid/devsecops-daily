# Detección de ráfagas de autenticación SSH

Este laboratorio implementa un detector defensivo para eventos SSH normalizados. Emite una alerta cuando un mismo origen alcanza cinco fallos en una ventana móvil de 60 segundos, incluidos ambos extremos. No vuelve a alertar hasta que la actividad cae por debajo del umbral. La señal es compatible con intentos de adivinación de contraseñas y necesita validación contra el contexto de la cuenta y del host. [MITRE ATT&CK T1110.001](https://attack.mitre.org/techniques/T1110/001/)

## Ejecutar

Desde esta carpeta y con Python 3.11 o posterior:

```bash
python detect.py events.jsonl
python -B -m unittest -v
```

La fuente contiene eventos sintéticos y direcciones reservadas para documentación. El detector emite una alerta con `source_ip` igual a `192.0.2.44` y `failures` igual a `5`. El otro origen representa actividad de bajo volumen. El parser exige marcas UTC en orden cronológico y rechaza entradas malformadas. La demo lee un lote de hasta 10 000 eventos y no contacta servicios externos.
