# Padrón

Aplicación de gestión de usuarios, simple a propósito. Es el proyecto con el que repaso lo aprendido en la DiploDevOps: Docker, Kubernetes, AWS, observabilidad, monitoreo e ingeniería de software. Primero se arma la app y después se construye la infraestructura alrededor, versión por versión.

**Versión actual: [`v0.5.0`](#v050--tests-y-cicd)**

## Versiones

Cada versión corresponde a un tag de Git. Desplegá la que quieras para ver su descripción.

<details>
<summary><strong>v0.1.0</strong> · App base sin base de datos</summary>

<br>

**Objetivo:** tener la aplicación funcionando de punta a punta, antes de tocar infraestructura.

**Incluye:**
- Backend en Flask con CRUD de usuarios.
- Frontend en HTML, CSS y JavaScript puro, con buscador por nombre.
- Datos en memoria, con tres usuarios de ejemplo al arrancar.
- Endpoint `/health`.

**No incluye:** base de datos, contenedores ni infraestructura.

**Cómo correrla:** ver [Cómo correrlo](#cómo-correrlo).

</details>

<details>
<summary><strong>v0.2.0</strong> · Contenedores con Docker</summary>

<br>

**Objetivo:** empaquetar la aplicación en imágenes.

**Incluye:**
- Dockerfile del backend, con gunicorn en lugar del servidor de desarrollo.
- Dockerfile del frontend, con nginx.

</details>

<details>
<summary><strong>v0.3.0</strong> · Docker Compose y PostgreSQL</summary>

<br>

**Objetivo:** sumar la base de datos real.

**Incluye:**
- `docker-compose.yml` con nginx, backend, frontend y PostgreSQL.
- Reverse proxy de nginx hacia el frontend y la API.
- Persistencia en PostgreSQL sobre el volumen `padron-data`.
- Tabla `usuarios` creada al arrancar y sembrada solo si está vacía.

</details>

<details>
<summary><strong>v0.4.0</strong> · Observabilidad y monitoreo</summary>

<br>

**Objetivo:** poder ver cómo se comporta la aplicación en funcionamiento.

**Incluye:**
- Backend instrumentado con `prometheus-client` y endpoint `/metrics`.
- Prometheus con persistencia en el volumen `prometheus-data`.
- Grafana con datasource y dashboard provisionados como código.
- Métricas de altas, bajas y ediciones de usuarios, además de requests y latencia por ruta.

</details>

<details open>
<summary><strong>v0.5.0</strong> · Tests y CI/CD · <em>actual</em></summary>

<br>

**Objetivo:** automatizar la calidad y la entrega de cada cambio.

**Incluye:**
- Tests unitarios de la API con un store en memoria, sin necesidad de PostgreSQL.
- Separación de `app.py` (arranque), `api.py` (rutas) y `store.py` (acceso a datos).
- Workflow de GitHub Actions con tests, validación de Docker Compose y build de las dos imágenes.
- Publicación de imágenes en GHCR y creación automática de tags y releases.

</details>

<details>
<summary><strong>v0.6.0</strong> · Kubernetes · <em>planificada</em></summary>

<br>

**Objetivo:** desplegar la aplicación en un clúster.

</details>

<details>
<summary><strong>v0.7.0</strong> · AWS · <em>planificada</em></summary>

<br>

**Objetivo:** llevar la aplicación a la nube.

</details>

### Ver el código de una versión

Una vez que el repositorio esté en GitHub, el selector de ramas y tags (arriba a la izquierda) permite elegir un tag y ver el código y este mismo README tal como estaban en esa versión. Desde la terminal:

```bash
git checkout v0.1.0
```

## Estructura

```
padron/
├── backend/
│   ├── app.py              # Punto de entrada para gunicorn
│   ├── api.py              # Fábrica de la app y rutas
│   ├── store.py            # Acceso a PostgreSQL
│   ├── metrics.py          # Métricas Prometheus
│   ├── tests/              # Tests unitarios con store en memoria
│   ├── Dockerfile          # Imagen del backend (gunicorn)
│   ├── requirements.txt     # Dependencias de producción
│   ├── requirements-dev.txt # Dependencias de test
│   └── pytest.ini          # Configuración de pytest
├── frontend/
│   ├── index.html          # Página y diálogos
│   ├── styles.css          # Estilos
│   ├── app.js              # Lógica y llamadas a la API
│   └── Dockerfile          # Imagen del frontend (nginx)
├── monitoring/
│   ├── prometheus/
│   │   └── prometheus.yml  # Configuración de scrape
│   └── grafana/
│       ├── provisioning/   # Datasource y provider de dashboards
│       └── dashboards/
│           └── padron.json # Dashboard provisionado
├── .github/
│   ├── workflows/
│   │   └── ci.yml          # Tests, build, tags y releases
│   └── scripts/
│       └── next-version.sh # Cálculo del próximo tag
├── docker-compose.yml      # Orquestación de los seis servicios
├── nginx.conf              # Reverse proxy hacia frontend y backend
├── VERSION                 # Versión inicial para el primer tag
└── .env.example            # Variables de PostgreSQL y Grafana
```

## Cómo correrlo

### Con Docker Compose

Requisitos: Docker con el plugin Compose.

```bash
cp .env.example .env
docker compose up --build -d
```

Abrir <http://localhost:8080> en el navegador.

| Servicio          | Rol                                        | Puerto host |
|-------------------|--------------------------------------------|-------------|
| `nginx`           | Reverse proxy, único punto de entrada      | `8080`      |
| `padron-frontend` | Sirve los archivos estáticos               | —           |
| `padron-backend`  | API Flask con gunicorn                     | —           |
| `postgres`        | Base de datos, persistida en `padron-data` | —           |
| `prometheus`      | Recolecta métricas del backend             | `9090`      |
| `grafana`         | Dashboards sobre Prometheus                | `3000`      |

El backend y PostgreSQL solo son accesibles dentro de la red `padron-net`. Para inspeccionarlos:

```bash
docker compose exec padron-backend sh
docker compose exec postgres psql -U padron -d padron
```

Los datos de PostgreSQL quedan en `padron-data`, las series de Prometheus en `prometheus-data` y el estado de Grafana en `grafana-data`. Todos sobreviven a `docker compose down`. Para borrarlos: `docker compose down -v`.

La tabla `usuarios` se crea al arrancar y se siembra con tres usuarios solo si está vacía. A partir de ahí, todo el CRUD trabaja contra la base.

### En local, sin contenedores

Requisitos: Python 3.10 o superior y un PostgreSQL accesible.

El backend usa la variable `DATABASE_URL`; si no la definís, intenta `postgresql://padron:padron@localhost:5432/padron`. La tabla se crea sola al arrancar.

**1. Backend** (puerto 5000)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

**2. Frontend** (en otra terminal)

```bash
cd frontend
python -m http.server 8080
```

Como `frontend/app.js` usa la ruta relativa `/api/usuarios` para funcionar detrás de nginx, en local hay que apuntarla al backend antes de probar:

```js
const API_URL = "http://localhost:5000/api/usuarios";
```

Abrir <http://localhost:8080> en el navegador.

## Tests

Los tests unitarios usan el cliente de Flask y un store en memoria, así que no necesitan PostgreSQL ni Docker.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # En Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

Cubren validación, CRUD, búsqueda, errores 400/404/409/503, `/health` y `/metrics`. El store falso implementa el mismo contrato que `UsuariosPostgres`, así que la API se prueba sin abrir conexiones a la base.

## CI/CD

El workflow `.github/workflows/ci.yml` se ejecuta en cada push a `main`, en pull requests y manualmente desde la pestaña **Actions**. Hace:

1. Ejecuta los tests con `pytest`.
2. Valida la configuración con `docker compose config`.
3. Construye las imágenes de backend y frontend.
4. En `main` y en tags, publica las imágenes en GHCR con los tags `vX.Y.Z`, `sha-<commit>` y `latest`.
5. Crea el tag de Git y el release en GitHub cuando los tests y el build pasan.

El tag se calcula con `.github/scripts/next-version.sh`:

- Si no hay tags, usa `VERSION` para el primer release.
- Si el commit ya tiene un tag, lo reutiliza.
- Si no, incrementa según el input de `workflow_dispatch` o el mensaje del commit: `BREAKING CHANGE` o `!` suma major, `feat` suma minor y el resto suma patch.

El primer push a `main` va a crear `v0.5.0`, que es el valor de `VERSION`.

Las imágenes quedan en:

```text
ghcr.io/<usuario>/<repo>-backend:<tag>
ghcr.io/<usuario>/<repo>-frontend:<tag>
```

En pull requests solo se construyen las imágenes: no se publican ni se crean tags.

## Métricas y observabilidad

| Servicio   | URL                   | Credenciales |
|------------|-----------------------|--------------|
| Grafana    | <http://localhost:3000> | `GRAFANA_ADMIN_USER` / `GRAFANA_ADMIN_PASSWORD` de `.env` (por defecto `admin` / `admin`) |
| Prometheus | <http://localhost:9090> | — |

El backend expone `/metrics` dentro de la red interna y Prometheus lo scrapea cada 15 segundos.

### Métricas disponibles

| Métrica | Tipo | Etiquetas | Descripción |
|---------|------|-----------|-------------|
| `padron_usuarios_operaciones_total` | counter | `operacion` (`crear`, `actualizar`, `eliminar`) | Operaciones exitosas sobre usuarios |
| `padron_usuarios_registrados` | gauge | — | Usuarios actuales en PostgreSQL |
| `padron_http_requests_total` | counter | `metodo`, `ruta`, `estado` | Peticiones HTTP |
| `padron_http_request_duration_seconds` | histogram | `metodo`, `ruta` | Latencia de las peticiones |

Ejemplos de consultas:

```promql
# Altas en las últimas 24 horas
sum(increase(padron_usuarios_operaciones_total{operacion="crear"}[24h]))

# Usuarios registrados ahora
padron_usuarios_registrados

# Latencia p95 por ruta
histogram_quantile(0.95, sum by (le, ruta) (rate(padron_http_request_duration_seconds_bucket[5m])))
```

El dashboard "Padrón" se provisiona desde `monitoring/grafana/dashboards/padron.json`, así que aparece solo al levantar Grafana. Los contadores se agregan entre los workers de gunicorn usando el modo multiproceso de `prometheus_client`.

## Funcionalidades del frontend

- Listado de usuarios con nombre, email y rol.
- Buscador por nombre, que consulta al backend mientras se escribe.
- Alta y edición de usuarios desde un diálogo con validación.
- Baja de usuarios con confirmación previa.
- Avisos de éxito, estado vacío y mensaje claro cuando el backend no responde.

## API

URL base: `http://localhost:8080` (nginx deriva `/api` al backend)

| Método | Ruta                 | Descripción                                   |
|--------|----------------------|-----------------------------------------------|
| GET    | `/health`            | Estado del servicio                           |
| GET    | `/api/usuarios`      | Lista usuarios. Filtro opcional `?nombre=ana` |
| GET    | `/api/usuarios/<id>` | Obtiene un usuario                            |
| POST   | `/api/usuarios`      | Crea un usuario                               |
| PUT    | `/api/usuarios/<id>` | Reemplaza los datos de un usuario             |
| DELETE | `/api/usuarios/<id>` | Elimina un usuario                            |

### Modelo de usuario

```json
{
  "id": 1,
  "nombre": "Ana Beltrán",
  "email": "ana.beltran@ejemplo.com",
  "rol": "Administrador"
}
```

- `nombre`: obligatorio, hasta 100 caracteres.
- `email`: obligatorio, debe contener `@`, hasta 120 caracteres y único entre usuarios.
- `rol`: opcional (por defecto `Lector`), hasta 50 caracteres. El frontend ofrece Administrador, Editor y Lector.

### Respuestas de error

Los errores devuelven JSON con un mensaje y, cuando corresponde, el detalle por campo:

```json
{
  "error": "Revisá los datos ingresados.",
  "campos": { "nombre": "Ingresá un nombre." }
}
```

| Código | Cuándo ocurre                      |
|--------|------------------------------------|
| 400    | Datos inválidos                    |
| 404    | Usuario o ruta inexistente         |
| 409    | Ya existe un usuario con ese email |

### Ejemplos con curl

```bash
# Listar
curl http://localhost:8080/api/usuarios

# Buscar por nombre
curl "http://localhost:8080/api/usuarios?nombre=ana"

# Crear
curl -X POST http://localhost:8080/api/usuarios \
  -H "Content-Type: application/json" \
  -d '{"nombre": "Sofía Paz", "email": "sofia.paz@ejemplo.com", "rol": "Editor"}'

# Editar
curl -X PUT http://localhost:8080/api/usuarios/4 \
  -H "Content-Type: application/json" \
  -d '{"nombre": "Sofía Paz", "email": "sofia.paz@ejemplo.com", "rol": "Administrador"}'

# Eliminar
curl -X DELETE http://localhost:8080/api/usuarios/4
```

## Configuración

El backend lee estas variables de entorno, todas opcionales:

| Variable       | Por defecto | Descripción                             |
|----------------|-------------|-----------------------------------------|
| `PORT`         | `5000`      | Puerto en el que escucha el backend     |
| `FLASK_DEBUG`  | `0`         | Poner en `1` para activar el modo debug |
| `CORS_ORIGINS` | `*`         | Orígenes permitidos, separados por coma |
| `DATABASE_URL` | `postgresql://padron:padron@localhost:5432/padron` | Conexión a PostgreSQL |
| `DB_CONNECT_RETRIES` | `10`  | Intentos de conexión al arrancar        |
| `DB_CONNECT_DELAY`   | `2`   | Segundos entre intentos                 |

Docker Compose define `DATABASE_URL` apuntando al servicio `postgres`, así que dentro de los contenedores no hace falta configurarla.

Docker Compose además lee estas variables desde `.env`:

| Variable            | Por defecto | Descripción                         |
|---------------------|-------------|-------------------------------------|
| `POSTGRES_DB`       | `padron`    | Nombre de la base                   |
| `POSTGRES_USER`     | `padron`    | Usuario de la base                  |
| `POSTGRES_PASSWORD` | `padron`    | Contraseña (cambiar fuera de local) |
| `GRAFANA_ADMIN_USER` | `admin`    | Usuario administrador de Grafana    |
| `GRAFANA_ADMIN_PASSWORD` | `admin` | Contraseña de Grafana (cambiar fuera de local) |

En el frontend, `API_URL` al inicio de `frontend/app.js` es `/api/usuarios`: nginx deriva esa ruta al backend.

## Decisiones de diseño

- **Acceso a datos aislado.** Toda la lectura y escritura pasa por la clase `UsuariosPostgres`. Las rutas no saben si los datos están en memoria o en la base.
- **API testeable.** `crear_app(store)` recibe el store por inyección, así los tests usan un store en memoria y no necesitan PostgreSQL.
- **Entrega automatizada.** GitHub Actions corre tests y build en cada cambio, publica imágenes y etiqueta los releases.
- **Persistencia en un volumen.** PostgreSQL guarda sus archivos en `padron-data`; `docker compose down` no borra los datos, solo `docker compose down -v`.
- **Esquema idempotente.** Al arrancar se ejecuta `CREATE TABLE IF NOT EXISTS` y la semilla se inserta solo si la tabla está vacía, con un advisory lock para que los workers de gunicorn no compitan.
- **Métricas con multiproceso.** Los workers de gunicorn escriben en `PROMETHEUS_MULTIPROC_DIR` y `/metrics` agrega los valores con `MultiProcessCollector`, así los contadores no dependen de qué worker responda.
- **Dashboards como código.** El datasource y el dashboard de Grafana se provisionan desde `monitoring/grafana/`, por lo que se recrean solos aunque se borre el volumen.
- **Persistencia de observabilidad.** Prometheus guarda 15 días de series en `prometheus-data` y Grafana su estado en `grafana-data`.
- **Un único punto de entrada.** nginx publica el puerto 8080 y deriva `/api` al backend y el resto al frontend; así el navegador usa rutas relativas y no hay CORS entre servicios.
- **Endpoint `/health`.** Pensado para los health checks de Docker y los probes de Kubernetes.
- **Configuración por variables de entorno.** Permite usar la misma imagen en distintos entornos.
- **Frontend sin dependencias.** Se sirve como archivos estáticos, lo que facilita ponerlo detrás de nginx más adelante.

## Cómo se versiona

Se usa [versionado semántico](https://semver.org/lang/es/) y cada etapa cierra con un tag anotado. El workflow lo crea automáticamente después de que pasan los tests y el build; también se puede crear a mano:

```bash
git tag -a v0.1.0 -m "App base sin base de datos"
git push origin v0.1.0
```

Al terminar una etapa: actualizar la sección **Versiones** de este README (marcar la nueva como actual). Si se quiere forzar un incremento distinto al que deduce el mensaje del commit, ejecutar el workflow con `workflow_dispatch` y elegir `patch`, `minor` o `major`.
