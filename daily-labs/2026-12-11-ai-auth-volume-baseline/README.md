# Línea base de anomalías en volumen de autenticación

Ajusta la media y la desviación estándar a ocho ventanas sintéticas de referencia y marca los volúmenes cuya puntuación z es al menos 3. El conjunto etiquetado de evaluación se mantiene separado de la referencia. Los recuentos están agregados y carecen de identidades o direcciones.

```bash
python evaluate.py fixture.json
python -B -m unittest -v
```

Obtendrás 2 verdaderos positivos, 1 falso positivo, 1 falso negativo y 3 verdaderos negativos. La precisión y la sensibilidad son 0,6667. Este resultado documenta el comportamiento de una muestra pequeña. Aumenta la cobertura con más ventanas y valida el umbral en datos representativos antes de conectarlo a alertas.
