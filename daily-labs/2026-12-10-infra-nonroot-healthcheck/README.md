# Servicio de salud en un contenedor sin root

Demuestra un servicio HTTP mínimo con un usuario de ejecución no privilegiado y un healthcheck en loopback. El ejemplo publica el puerto sólo en loopback del host y funciona con raíz de sólo lectura y sin capacidades adicionales.

```bash
python -B -m unittest -v
docker build -t daily-health .
docker run --rm --name daily-health --read-only --cap-drop ALL --security-opt no-new-privileges -p 127.0.0.1:8080:8080 daily-health
```

En otra terminal, `curl --fail http://127.0.0.1:8080/health` devuelve `{"status":"ok"}`. Consulta el estado con `docker inspect --format '{{.State.Health.Status}}' daily-health`. El healthcheck indica la disponibilidad del proceso HTTP. Las pruebas unitarias comprueban las rutas de salud y desconocida sin necesitar Docker.
