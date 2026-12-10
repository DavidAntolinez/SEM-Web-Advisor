# Manual de instalación

Este manual explica cómo instalar, poner en marcha, verificar y mantener SEM-Web-Advisor.
Para usar la aplicación una vez instalada, consulta el [manual de usuario](manual_usuario.md).
La descripción de la arquitectura y de la API está en el [README](../README.md).

## Contenido

1. [Requisitos](#1-requisitos)
2. [Obtener el código](#2-obtener-el-código)
3. [Configuración](#3-configuración)
4. [Instalación con Docker](#4-instalación-con-docker)
5. [Verificar la instalación](#5-verificar-la-instalación)
6. [Operación diaria](#6-operación-diaria)
7. [Instalación para desarrollo](#7-instalación-para-desarrollo)
8. [Herramientas complementarias](#8-herramientas-complementarias)
9. [Solución de problemas](#9-solución-de-problemas)
10. [Desinstalación](#10-desinstalación)

## 1. Requisitos

### Equipo

| Recurso | Mínimo recomendado |
|---|---|
| Sistema operativo | Windows 10/11 de 64 bits, macOS o Linux |
| Memoria RAM | 8 GB |
| Espacio libre en disco | 6 GB (imágenes de Docker y dependencias) |
| Conexión a internet | Necesaria la primera vez, para descargar imágenes y dependencias |

### Software

| Programa | Obligatorio | Para qué |
|---|---|---|
| [Git](https://git-scm.com/downloads) | Sí | Descargar el repositorio |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) (incluye Docker Compose v2) | Sí | Construir y ejecutar los contenedores |
| Python 3.13 | Solo para desarrollo | Ejecutar el núcleo y las pruebas fuera de Docker |
| Node.js 20 LTS | Solo para desarrollo | Ejecutar el gateway y el frontend fuera de Docker |
| Java 11 o superior | Solo para validar la ontología | El razonador HermiT se ejecuta sobre Java |
| Protégé 5.6 | No | Abrir y revisar la ontología |
| Postman | No | Probar la API con la colección incluida |

Usa Python 3.13 y no una versión posterior: SPADE 4.1.4 no es compatible con Python 3.14 o superior.

### Puertos

Estos puertos del equipo deben estar libres antes de levantar el sistema:

| Puerto | Servicio | ¿Se puede cambiar? |
|---|---|---|
| 8080 | Interfaz web | Sí, con `FRONTEND_PORT` |
| 3000 | API pública (Express) | Sí, con `BACKEND_PORT` |
| 5222 y 5280 | Servidor XMPP (ejabberd) | No |
| 27017 | MongoDB | No |

Para comprobar si un puerto está ocupado en Windows:

```powershell
Get-NetTCPConnection -LocalPort 8080,3000,5222,5280,27017 -State Listen -ErrorAction SilentlyContinue
```

Si el comando no muestra nada, los puertos están libres.

### Preparar Docker en Windows

Docker Desktop en Windows necesita WSL 2 y la característica *Plataforma de máquina virtual*.
Si al abrir Docker Desktop aparece el mensaje *Virtual Machine Platform is not enabled*,
abre PowerShell **como administrador** y ejecuta:

```powershell
dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
```

```powershell
dism.exe /online /enable-feature /featurename:Microsoft-Windows-Subsystem-Linux /all /norestart
```

```powershell
wsl --update
```

Reinicia el equipo. Si el error continúa, revisa que la virtualización esté activada en la
BIOS/UEFI (opción *Intel VT-x* o *AMD-V/SVM*) y reinicia una vez más. En PowerShell 7,
`Enable-WindowsOptionalFeature` puede fallar con *Clase no registrada*; por eso se usa `dism.exe`.

Docker está listo cuando Docker Desktop muestra *Engine running* en la esquina inferior izquierda.

## 2. Obtener el código

```powershell
git clone https://github.com/DavidAntolinez/SEM-Web-Advisor.git
```

```powershell
cd SEM-Web-Advisor
```

Todos los comandos de este manual se ejecutan desde la carpeta raíz del repositorio, la que
contiene `docker-compose.yml`.

## 3. Configuración

El sistema funciona sin archivo de configuración: `docker-compose.yml` trae valores por defecto
para todo. Crea un archivo `.env` solo si necesitas cambiar algún valor:

```powershell
Copy-Item .env.example .env
```

En macOS o Linux: `cp .env.example .env`.

El archivo `.env` no se sube al repositorio (está en `.gitignore`). Las variables que se
cambian con más frecuencia son:

| Variable | Valor por defecto | Cuándo cambiarla |
|---|---|---|
| `FRONTEND_PORT` | `8080` | El puerto 8080 está ocupado |
| `BACKEND_PORT` | `3000` | El puerto 3000 está ocupado |
| `AUDIT_TIMEOUT` | `60` | Segundos que el coordinador espera a los agentes; súbelo si las auditorías quedan parciales |
| `SCRAPER_TIMEOUT` | `10` | Segundos para descargar la página; súbelo para sitios lentos |
| `SONDEO_TIMEOUT` | `8` | Segundos de la comprobación previa; si el sitio no responde a tiempo, la API devuelve 504 |
| `SCRAPER_SSL_FALLBACK` | `1` | Ponlo en `0` para rechazar sitios con certificados inválidos en lugar de auditarlos con aviso |
| `DEMO_ALLOW_LOCALHOST` | `1` | Ponlo en `0` si no vas a usar las páginas de demostración |
| `DEMO_HOSTS` | `demo-ok,demo-fallos,demo-lento` | Lista de hosts internos que se permite auditar |

Por seguridad, el sistema no audita `localhost` ni direcciones IP privadas. La única excepción
son los hosts de `DEMO_HOSTS`, y solo mientras `DEMO_ALLOW_LOCALHOST=1`.

La lista completa de variables, con una explicación de cada una, está en
[`.env.example`](../.env.example). Después de editar `.env`, aplica los cambios con
`docker compose --profile demo up -d`.

## 4. Instalación con Docker

Es la forma recomendada: un solo comando construye las imágenes y levanta todos los servicios.

```powershell
docker compose --profile demo up -d --build
```

| Parte del comando | Qué hace |
|---|---|
| `--profile demo` | Incluye las tres páginas de demostración. Sin él, solo se levantan los cinco servicios principales |
| `up` | Crea y arranca los contenedores |
| `-d` | Los deja en segundo plano y devuelve el control de la terminal |
| `--build` | Construye las imágenes de `agents`, `backend` y `frontend` a partir del código |

La primera ejecución tarda varios minutos porque descarga imágenes base y dependencias de
Python y Node. Las siguientes tardan alrededor de un minuto.

### Qué se instala

| Contenedor | Puerto en el equipo | Perfil |
|---|---|---|
| `sem_web_advisor_frontend` | 8080 | Siempre |
| `sem_web_advisor_backend` | 3000 | Siempre |
| `sem_web_advisor_agents` | Ninguno (solo red interna) | Siempre |
| `sem_web_advisor_xmpp` | 5222, 5280 | Siempre |
| `sem_web_advisor_mongo` | 27017 | Siempre |
| `sem_web_advisor_demo_ok` | Ninguno | `demo` |
| `sem_web_advisor_demo_fallos` | Ninguno | `demo` |
| `sem_web_advisor_demo_lento` | Ninguno | `demo` |

Los servicios arrancan en orden y cada uno espera a que el anterior esté sano: primero
`mongo` y `xmpp`, luego `agents`, después `backend` y por último `frontend`.

En el primer arranque ocurre lo siguiente sin intervención:

- MongoDB crea la base `sem_web_advisor` y carga la colección `ReglasTematicas` con dos
  temáticas (salud y educación universitaria) desde `db/mongo-init.js`.
- ejabberd registra las cuentas `coordinador`, `semantico` y `diseno` en el dominio `localhost`.
- Los datos de MongoDB se guardan en el volumen `mongo_data`, que se conserva entre reinicios.

## 5. Verificar la instalación

### Estado de los contenedores

```powershell
docker compose --profile demo ps
```

Los servicios `agents`, `backend`, `frontend`, `mongo` y `xmpp` deben aparecer como
`(healthy)`, y las tres páginas de demostración como `Up`. Si alguno muestra `(health: starting)`,
espera unos segundos y repite el comando.

### Interfaz y API

Abre <http://localhost:8080> en el navegador. Debe aparecer el formulario
*Nueva auditoría semántica*, con el selector de temática cargado.

Para comprobar la API y sus dependencias:

```powershell
curl.exe http://localhost:3000/api/health
```

La respuesta debe ser `{"status":"ok","gateway":"ok","mongo":true}`: `status` corresponde a
los agentes, `gateway` a Express y `mongo` a la base de datos.

### Componentes internos

Cuentas XMPP de los agentes (debe listar `coordinador`, `diseno` y `semantico`):

```powershell
docker compose exec xmpp ejabberdctl registered_users localhost
```

Reglas temáticas cargadas en MongoDB (debe devolver `2`):

```powershell
docker compose exec mongo mongosh sem_web_advisor --quiet --eval "db.ReglasTematicas.countDocuments()"
```

### Prueba de punta a punta

El script de humo recorre todo el flujo: audita las páginas de demostración desde la API,
comprueba los errores 400, 404, 502 y 504, el modo síncrono, el informe consolidado y el
historial. Necesita el perfil `demo` en marcha.

```powershell
.\scripts\smoke.ps1
```

Al final debe mostrar `SMOKE COMPLETO: todo OK`. En macOS o Linux: `bash scripts/smoke.sh`.

Si PowerShell bloquea el script por la política de ejecución, permítelo solo para esa sesión:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Prueba de tiempos de espera

`scripts/evidencia-timeouts.ps1` reinicia el contenedor `agents` con un tiempo de espera de
5 segundos, audita `demo-lento` (su hoja de estilos tarda 8 segundos) y comprueba que la
auditoría queda como parcial. Al terminar restaura los 60 segundos y guarda el resultado en
`docs/evidencia/timeouts-acl.txt`.

```powershell
.\scripts\evidencia-timeouts.ps1
```

## 6. Operación diaria

### Arranque automático

Todos los contenedores tienen la política `restart: unless-stopped`. Si estaban en marcha
cuando se apagó el equipo, vuelven a arrancar solos cuando Docker Desktop se inicia. No hace
falta repetir la instalación.

Aun así, `docker compose --profile demo up -d` se puede ejecutar en cualquier momento: si todo
está en marcha no cambia nada, y si falta algún contenedor lo crea.

El botón de inicio de Docker Desktop arranca solo los servicios principales. Para incluir las
páginas de demostración usa siempre el comando con `--profile demo`.

### Comandos habituales

| Tarea | Comando |
|---|---|
| Levantar todo | `docker compose --profile demo up -d` |
| Ver el estado | `docker compose --profile demo ps` |
| Ver los registros de los agentes en vivo | `docker compose logs -f agents` |
| Reiniciar un servicio | `docker compose restart agents` |
| Detener todo sin borrar nada | `docker compose --profile demo stop` |
| Eliminar los contenedores (conserva los datos) | `docker compose --profile demo down` |

### Actualizar a una versión nueva del repositorio

```powershell
git pull
```

```powershell
docker compose --profile demo up -d --build
```

`--build` es necesario porque la ontología, el código Python, el gateway y el frontend se
copian dentro de las imágenes al construirlas. Un cambio en `ontology/mantenimiento_web.owl`,
por ejemplo, no se aplica hasta reconstruir `agents`.

### Reiniciar los datos

Para borrar el historial de auditorías y volver a cargar las reglas temáticas originales:

```powershell
docker compose --profile demo down -v
```

```powershell
docker compose --profile demo up -d
```

La opción `-v` elimina el volumen `mongo_data`. Las auditorías guardadas no se pueden recuperar.

## 7. Instalación para desarrollo

Esta modalidad ejecuta el núcleo Python, el gateway y el frontend directamente en el equipo,
con recarga al editar el código. MongoDB y ejabberd siguen en Docker.

### Entorno Python

En Windows:

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

En macOS o Linux, crea el entorno con `python3.13 -m venv .venv` y actívalo con
`source .venv/bin/activate`.

Crea el `.env` a partir de `.env.example` (sección 3). Sus valores por defecto ya apuntan a
`localhost`, que es lo que se necesita en esta modalidad.

### Arranque por partes

Cada proceso se queda en primer plano, así que usa una terminal para cada uno:

| Terminal | Comando | Resultado |
|---|---|---|
| 1 | `docker compose up -d mongo xmpp` | MongoDB y ejabberd |
| 2 | `python -m agents.api` | API interna en el puerto 8000 |
| 3 | `python -m agents.launcher` | Los tres agentes SPADE |
| 4 | `cd gateway`, luego `npm install` y `npm start` | API pública en el puerto 3000 |
| 5 | `cd frontend`, luego `npm install` y `npm start` | Interfaz en <http://localhost:4200> |

El servidor de desarrollo de Angular reenvía las peticiones `/api` al puerto 3000.

### Pruebas automáticas

Con el entorno Python activo:

```powershell
pytest
```

Las pruebas cubren el scraper, los metadatos, los motores difusos, la ontología, la
puntuación, el coordinador y el contrato de la API interna. No necesitan que Docker esté en
marcha.

### Validar la ontología con HermiT

Requiere Java en el `PATH`:

```powershell
python ontology/validar_owl.py
```

El resultado se guarda en `docs/evidencia/hermit.txt` y debe indicar 0 inconsistencias.

## 8. Herramientas complementarias

### Protégé

Protégé sirve para abrir y revisar la ontología. No interviene en el funcionamiento del
sistema: los agentes leen el archivo `.owl` directamente.

En Windows se instala con:

```powershell
winget install --id Stanford.Protege -e
```

Este paquete no crea acceso directo en el menú Inicio. El ejecutable queda en
`%LOCALAPPDATA%\Microsoft\WinGet\Packages\Stanford.Protege_Microsoft.Winget.Source_8wekyb3d8bbwe\Protege-5.6.5\Protege.exe`.
También se puede descargar desde <https://protege.stanford.edu>.

Para revisar la ontología:

1. Abre `ontology/mantenimiento_web.owl` desde *File > Open*.
2. Elige *Reasoner > HermiT* y luego *Reasoner > Start reasoner*. HermiT viene incluido en
   Protégé 5.6.
3. Si al abrir aparece la ventana *Automatic Update*, no hace falta instalar ningún plugin.

### Postman

```powershell
winget install --id Postman.Postman -e
```

Importa `docs/postman/SEM-Web-Advisor.postman_collection.json` con el botón *Import*. El uso
de la colección se describe en el [manual de usuario](manual_usuario.md#8-usar-la-api-con-postman).

No confundas la aplicación de escritorio con el *Postman CLI*: el CLI es un programa de consola
sin interfaz gráfica y no sirve para importar la colección de forma visual.

## 9. Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| Docker Desktop muestra *Virtual Machine Platform is not enabled* | Falta una característica de Windows | Sigue los pasos de [Preparar Docker en Windows](#preparar-docker-en-windows) |
| `port is already allocated` al levantar | Otro programa usa el puerto | Cambia `FRONTEND_PORT` o `BACKEND_PORT` en `.env`; para 5222, 5280 o 27017, detén el programa que los ocupa |
| `agents` se reinicia una y otra vez | ejabberd todavía no estaba listo | Revisa `docker compose logs agents`; el lanzador reintenta la conexión hasta 10 veces |
| Las auditorías se quedan en *En cola* | Los agentes no están conectados a XMPP | Comprueba las tres cuentas con `ejabberdctl registered_users localhost` y reinicia `agents` |
| El smoke falla con *502 URL caída* en `demo-ok` | Las páginas de demostración están detenidas | `docker compose --profile demo up -d` |
| El navegador muestra un error 502 de nginx | `backend` todavía no está sano | Espera a que `docker compose ps` muestre `(healthy)` en todos los servicios |
| Falla la construcción del frontend | Caché de una construcción anterior | `docker compose build --no-cache frontend` y vuelve a levantar |
| Un cambio en el código o en la ontología no se refleja | Las imágenes no se reconstruyeron | `docker compose --profile demo up -d --build` |
| `pip install` falla al instalar `spade` | Versión de Python no compatible | Crea el entorno con Python 3.13 |
| `validar_owl.py` no encuentra Java | Java no está instalado o no está en el `PATH` | Instala Java 11 o superior y abre una terminal nueva |
| PowerShell no permite ejecutar `smoke.ps1` | Política de ejecución restringida | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` |

Para ver los registros de cualquier servicio: `docker compose logs <servicio>`, por ejemplo
`docker compose logs backend`.

## 10. Desinstalación

Para eliminar los contenedores, la red, el volumen de datos y las imágenes construidas:

```powershell
docker compose --profile demo down -v --rmi local
```

Después puedes borrar la carpeta del repositorio. Las imágenes base descargadas (`mongo`,
`ejabberd`, `nginx`, `python`) se pueden eliminar desde Docker Desktop, en la sección *Images*.
