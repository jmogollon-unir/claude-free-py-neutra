# TicketFlow

Gestión de incidencias de soporte para varias organizaciones: API REST en `/api/v1` y panel web en `/app`.
Python 3.15.3, FastAPI, SQLAlchemy 2 sobre SQLite en memoria, Jinja2, Pydantic v2, ReportLab y pytest.

## Instalación
Descomprime el proyecto y, desde su carpeta raíz (donde están `app/` y `fixtures/`):

    python3.15 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt

## Pruebas

    python -W error -m compileall -q app tests
    python -m pytest

## Ejecución

    uvicorn app.main:app --workers 1 --no-access-log

Panel: http://127.0.0.1:8000/app/login. Documentación de la API: http://127.0.0.1:8000/docs.
Usa siempre un solo proceso y `--no-access-log` (el log de Uvicorn mostraría los tokens de invitación).

## Datos de prueba
Contraseña de todos: `Demo1234!`.

| Correo | Rol | Organización |
|---|---|---|
| admin@example.com | admin | ninguna |
| orgadmin@example.com | org_admin | Acme |
| agente@example.com | agent | Acme |
| cliente@example.com | client | Acme |
| orgadmin2@example.com | org_admin | Globex |

## Endpoints de la API
Todos requieren `Authorization: Bearer <token>` salvo los marcados como públicos. "Administradores": global u organización (este, solo la suya).

| Método | Ruta (tras `/api/v1`) | Acceso |
|---|---|---|
| POST | /auth/register | público |
| POST | /auth/login | público |
| GET | /auth/me | autenticado |
| POST | /auth/logout | autenticado |
| POST | /auth/password-reset/request | público |
| POST | /auth/password-reset/confirm | público, con código |
| GET, POST | /organizations | admin global |
| GET | /organizations/{org_id} | admin global |
| POST | /organizations/{org_id}/deactivate | admin global |
| GET | /organizations/{org_id}/users | administradores |
| POST | /organizations/{org_id}/invitations | administradores |
| POST | /invitations/accept | público, con token |
| PATCH | /organizations/{org_id}/users/{user_id}/role | administradores |
| POST | /organizations/{org_id}/users/{user_id}/deactivate | administradores |
| POST | /organizations/{org_id}/users/{user_id}/reactivate | administradores |
| GET, POST | /tickets | según visibilidad |
| GET, PATCH | /tickets/{ticket_id} | según visibilidad |
| DELETE | /tickets/{ticket_id} | administradores |
| PATCH | /tickets/{ticket_id}/status | agente y administradores |
| PATCH | /tickets/{ticket_id}/assignee | agente y administradores |
| GET | /tickets/stats/by-status | según visibilidad |
| GET | /exports/tickets | según visibilidad |
| GET | /reports/monthly | agente y administradores |
| GET | /reports/monthly/export | agente y administradores |
| GET | /audit | administradores |
| GET | /notifications | las propias |

## Páginas del panel
| Ruta (tras `/app`) | Uso |
|---|---|
| (raíz) | cuenta del usuario |
| /register, /login, /recover, /reset | registro, sesión y recuperación |
| /logout (POST) | cerrar sesión |
| /users | usuarios e invitación |
| /invite?token=... | aceptar invitación |
| /tickets, /tickets/new, /tickets/{ticket_id}/edit | lista, alta y edición |
| /export, /export/tickets, /export/report | exportación y descargas |
| /audit | auditoría |

## Reglas

### Autenticación
Los tokens y códigos caducan. El código de recuperación y el enlace de invitación son de un solo uso. Cambiar la contraseña o desactivar un usuario cierra sus sesiones.

### Organizaciones y usuarios
Reglas: roles `admin` (global, sin organización), `org_admin`, `agent` y `client`. `admin` no se puede asignar. Nadie cambia su propio rol ni se desactiva. Una organización desactivada bloquea a sus usuarios. Si el invitado ya tenía cuenta sin organización, debe usar su contraseña actual.

### Tickets y búsqueda
Visibilidad: cliente, los suyos; agente y admin de organización, los de su organización; admin global, todos (al crear indica `organization_id`). Sin organización no hay acceso.

Listado: `q`, `status`, `priority`, `category`, `tag`, `assignee_id`, `created_from`, `created_to` (fechas UTC inclusivas), `sort`, `dir` (asc, desc), `page`, `size` (máx. 100). `sort` admite cualquier campo del ticket; prioridad y estado se ordenan por su secuencia lógica y `tags` por la primera etiqueta.

Valores: estados `open`, `in_progress`, `waiting`, `resolved`, `closed`; prioridades `low`, `medium`, `high`, `urgent`. Un cliente no puede editar un ticket cerrado. Se permite cualquier transición de estado.

### Reportes y exportación
- `filename` va sin extensión: letras sin acentos, números, espacios, `-` y `_` (máx. 60).
- CSV en UTF-8 con BOM; las celdas que parecen fórmulas llevan un apóstrofo delante.
- PDF generado con ReportLab; los caracteres fuera del alfabeto latino (por ejemplo, emojis) no se muestran bien.
- Informe, por agente asignado actualmente: *abiertos* = creados en el mes; *cerrados* = cerrados en el mes (`closed_at`, UTC). Reabrir un ticket borra su cierre. No disponible para clientes.

### Auditoría, logs y notificaciones
- El administrador global ve toda la auditoría; el de organización, la de la suya. Solo se puede consultar.
- Se auditan sesiones (incluidos intentos fallidos), registro, contraseñas, organizaciones, invitaciones, roles, altas y bajas de usuarios, tickets y exportaciones. Nunca contraseñas, tokens ni códigos.
- Log en JSON por salida estándar, sin parámetros de URL. Usar `--no-access-log`: el log de acceso de Uvicorn mostraría los tokens de invitación.
- Asignación: se avisa al agente. Cambio de estado: al creador y al agente. Nunca a quien hace la acción. Invitación: correo al invitado y notificación si ya tiene cuenta (si es nueva, al aceptarla).

## Variables de entorno
| Variable | Por defecto |
|---|---|
| TOKEN_TTL_MINUTES | 60 |
| RESET_TTL_MINUTES | 15 |
| INVITE_TTL_HOURS | 48 |
| BASE_URL | http://127.0.0.1:8000 |
| LOG_LEVEL | INFO |
| COOKIE_SECURE | false (usar true con HTTPS) |
| FIXTURES_DIR | fixtures |

## Limitaciones
- La base de datos y el correo están en memoria: se pierden al reiniciar. El código de recuperación y el enlace de invitación no se pueden leer desde fuera del proceso; esos flujos se comprueban con las pruebas.
- Las peticiones se atienden en serie para proteger la única conexión SQLite.
- No hay límite de intentos de inicio de sesión ni de solicitudes de código.
- Las exportaciones no tienen tope de registros.
