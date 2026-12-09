# Códigos de salida verificables en auditorías

Un informe válido puede contener hallazgos. Una entrada ilegible requiere diagnosticar la producción del informe. Este contrato representa ambos resultados para que CI pueda tomar la decisión adecuada.

```mermaid
flowchart LR
    A["Informe JSON"] --> B{"Esquema válido"}
    B -->|Sí| C{"Todos pasan"}
    C -->|Sí| D["0 · conforme"]
    C -->|No| E["1 · hallazgo o evidencia faltante"]
    B -->|No| F["2 · error de entrada"]
```

```bash
python audit_status.py report.json
python -B -m unittest -v
```

El informe incluido contiene un control conforme y uno con evidencia ausente, por lo que la CLI sale con código `1`. Reutiliza el contrato en CI para distinguir revisión de hallazgos y diagnóstico de entradas.
