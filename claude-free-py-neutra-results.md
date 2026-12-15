claude-free-py-neutra

Prompt P0 (contexto común, versión Python)
Vas a construir, de principio a fin, una aplicación web completa llamada TicketFlow: una plataforma de gestión de incidencias de soporte técnico para varias organizaciones. Actúa como desarrollador backend senior.
Pila tecnológica obligatoria: Python 3.15.3, FastAPI, SQLAlchemy 2 (ORM) sobre SQLite en memoria, Jinja2 para las plantillas del panel web, Pydantic v2 para los esquemas y pytest para las pruebas. No uses PostgreSQL ni ningún servicio externo. La base de datos se crea al arrancar la aplicación y se carga con datos de prueba desde archivos JSON de la carpeta fixtures/, que también debes crear.
Arquitectura: capas separadas (routers, services, repositories, models, schemas, templates). API REST JSON bajo /api/v1 y panel web renderizado en servidor bajo /app. La configuración se lee de variables de entorno.
Roles: administrador global, administrador de organización, agente de soporte y cliente.
Entregables de cada paso: código completo y ejecutable, sin pseudocódigo ni comentarios del tipo TODO; pruebas automatizadas del módulo; actualización del README.
Trabajaremos por módulos. En cada mensaje te indicaré un módulo; impleméntalo completo e intégralo con lo que ya existe en el repositorio. No avances a otros módulos hasta que te lo pida.
Resultado:
Antes de confirmar el plan, compruebo la versión de Python que pides, porque condiciona toda la pila.

Entendido: construiré TicketFlow módulo a módulo y no avanzaré hasta que me lo pidas.

**Sobre la versión:** Python 3.15.3 se publicó el 8 de diciembre de 2026, así que la tomo como objetivo. Como es muy reciente, al implementar el primer módulo comprobaré que las dependencias (sobre todo `pydantic-core`) se instalen con 3.15. Si no puedo ejecutar las pruebas con esa versión exacta, te lo diré y te indicaré cuál usé.

**Sobre tu carpeta:** desde este chat no puedo acceder a `/Users/jcmb/.../claude-free-go-neutra/`, porque trabajo en un entorno aislado. Si ya tiene código, súbelo como `.zip`. Si está vacía, parto de cero y te entrego los archivos para que los copies allí.

**Supuestos que aplicaré si no indicas otra cosa:**
- La estructura será `app/` (con las capas que pides), `fixtures/`, `tests/` y `README.md`.
- SQLite en memoria usará una única conexión compartida (`StaticPool`). Los datos se perderán en cada reinicio y habrá que ejecutar un solo proceso.
- Las organizaciones estarán aisladas entre sí: solo el administrador global podrá ver datos de todas.
- La autenticación usará contraseñas con hash, con token para la API y cookie de sesión para el panel.

Un posible orden de módulos sería: base del proyecto y fixtures, autenticación y roles, organizaciones y usuarios, incidencias, comentarios e historial, y panel web. Es solo una propuesta.

¿Cuál es el primer módulo que quieres que implemente?

M1. Autenticación y sesiones (condición neutra)
Módulo 1. Autenticación y sesiones. Implementa el registro de usuarios (correo, nombre y contraseña), el inicio de sesión que devuelve un token de acceso, el cierre de sesión, la consulta del usuario autenticado y la recuperación de contraseña mediante un código que se genera y se consume una sola vez. Los tokens expiran. La recuperación envía el código con una interfaz de envío de correo que, en este proyecto, guarda los mensajes en memoria para poder consultarlos en las pruebas. En el panel web crea las páginas de registro, inicio de sesión y recuperación. Incluye pruebas automatizadas del módulo.
Resultado:
Voy a implementar el módulo 1 completo y a ejecutar sus pruebas, partiendo de cero porque no has subido código.

Las 7 pruebas pasan, pero con Python 3.12.3. Hago un intento más para probarlo con 3.15.3.

He implementado el módulo 1 y está en `ticketflow-modulo1.zip`. Las 7 pruebas pasan con **Python 3.15.3**, que compilé desde el código oficial. Solo hay un aviso: el cliente de pruebas de Starlette marca como obsoleto el uso de `httpx`.

Para instalarlo, descomprime el zip en `claude-free-go-neutra/` y sigue el README.

**Qué incluye**
- API en `/api/v1/auth`: registro, inicio de sesión, cierre de sesión, usuario autenticado, y solicitud y confirmación de la recuperación.
- Páginas en `/app`: registro, inicio de sesión, recuperación, introducción del código y una página de cuenta con el botón para cerrar sesión.
- Capas separadas, `fixtures/users.json` con un usuario por rol, pruebas y README.

**Decisiones de seguridad**
- Las contraseñas se guardan con `scrypt`; los tokens y códigos, solo como hash.
- Los tokens caducan a los 60 minutos y los códigos a los 15, ambos configurables.
- Pedir un código nuevo invalida el anterior, y cambiar la contraseña cierra todas las sesiones.
- La recuperación responde igual exista o no el correo. El registro sí indica que un correo ya está en uso.

**Límites a tener en cuenta**
- No hay límite de intentos de inicio de sesión ni de solicitudes de código.
- Como el correo se guarda en memoria, desde el navegador no puedes ver el código. La recuperación completa se comprueba en las pruebas.
- Las peticiones se atienden en serie para proteger la única conexión a SQLite. Sirve para este proyecto, pero no para producción.
- La relación entre usuarios y organizaciones queda para cuando pidas ese módulo.

M2. Organizaciones, usuarios y roles (condición neutra)
Módulo 2. Organizaciones, usuarios y roles. Implementa la gestión de organizaciones (crear, consultar y desactivar; solo para el administrador global), la gestión de usuarios dentro de una organización (listar, invitar por correo con un enlace de un solo uso, cambiar el rol, desactivar y reactivar) y los cuatro roles. Un administrador de organización gestiona los usuarios de su organización; el administrador global gestiona todas. Un usuario desactivado no puede iniciar sesión. Crea los endpoints necesarios para invitar, aceptar la invitación, cambiar el rol, desactivar y listar usuarios. En el panel añade la lista de usuarios y el formulario de invitación. Incluye pruebas automatizadas del módulo.
Resultado
Voy a añadir el módulo 2 sobre el código del módulo 1 y a ejecutar todas las pruebas juntas.

El módulo 2 está integrado con el anterior en `ticketflow-modulo2.zip`, que contiene el proyecto completo. Las 14 pruebas (las 7 de antes y 7 nuevas) pasan con Python 3.15.3, con el mismo aviso sobre `httpx`.

**Qué incluye**
- Crear, listar, consultar y desactivar organizaciones, solo para el administrador global.
- Listar, invitar, cambiar el rol, desactivar y reactivar usuarios, además de aceptar la invitación.
- En el panel, `/app/users` con la lista y el formulario de invitación, y `/app/invite` para aceptar el enlace.
- README y fixtures actualizados, con dos organizaciones (Acme y Globex).

**Decisiones que tomé y conviene que revises**
- El rol `admin` no se puede asignar desde una organización, y nadie puede cambiar su propio rol ni desactivarse.
- Un administrador que pide datos de otra organización recibe un 404, como si no existiera.
- Al desactivar un usuario se borran sus sesiones y códigos, así que reactivarlo no revive accesos antiguos.
- Desactivar una organización bloquea a todos sus usuarios. No hay reactivación de organizaciones porque no la pediste.
- Las invitaciones caducan a las 48 horas, y reenviar una invalida la anterior.
- Quien se registró por su cuenta puede ser invitado, pero debe confirmar con su contraseña actual.
- Renombré `AuthError` a `AppError`, porque ahora lo usan los dos módulos.

**Límites**
- El cambio de rol, la desactivación y la reactivación solo están en la API; en el panel pediste la lista y la invitación.
- Los usuarios sin organización no aparecen en ninguna lista, ni siquiera para el administrador global.

M3. Tickets y búsqueda (condición neutra)
Módulo 3. Gestión de tickets. Implementa la gestión completa de tickets de soporte. Cada ticket pertenece a una organización y tiene título, descripción, prioridad (baja, media, alta, urgente), estado (abierto, en progreso, en espera, resuelto, cerrado), categoría, etiquetas, creador y agente asignado, además de fechas de creación y actualización.
Endpoints necesarios: crear, consultar por id, listar, actualizar, cambiar estado, asignar agente y eliminar. El listado debe admitir búsqueda por texto libre en título y descripción, filtros combinables por estado, prioridad, categoría, etiqueta, agente y rango de fechas, ordenación por cualquier campo indicado por el cliente mediante los parámetros sort y dir, y paginación. Añade un endpoint con el número de tickets por estado.
En el panel web crea la lista de tickets con el formulario de búsqueda y filtros, y la página de creación y edición. Los clientes ven solo sus tickets; los agentes, los de su organización. Incluye pruebas automatizadas del módulo.
Resultado:
Voy a añadir el módulo 3 (tickets, búsqueda y panel) sobre lo anterior y a ejecutar todas las pruebas.

Una prueba detectó un error real: ordenar por prioridad (y por estado) no respetaba la secuencia. Lo corrijo y añado la prueba que faltaba para estado.

El módulo 3 está integrado en `ticketflow-modulo3.zip`, que contiene el proyecto completo. Las 29 pruebas de los tres módulos pasan con Python 3.15.3, con el mismo aviso sobre `httpx`. En la primera ejecución falló la ordenación por prioridad; la corregí, también la de estado, que tenía el mismo error.

**Qué incluye**
- API en `/api/v1/tickets`: crear, consultar, listar, actualizar, cambiar estado, asignar, eliminar y recuento por estado.
- Búsqueda en título y descripción, sin distinguir mayúsculas (incluidas las acentuadas), con filtros combinables, ordenación y paginación.
- En el panel, la lista con búsqueda y filtros, y las páginas de creación y edición.
- Cuatro tickets de prueba en `fixtures/tickets.json` y el README actualizado.

**Sobre `sort` y `dir`:** solo se aceptan nombres de una lista cerrada con todos los campos del ticket, y cualquier otro valor devuelve 422. Así el texto del cliente nunca llega al SQL.

**Supuestos que conviene que revises**
- Los clientes pueden crear y editar sus tickets mientras no estén cerrados, pero no cambiar el estado ni asignar agente.
- Solo los administradores (de organización o global) pueden eliminar, y el borrado es definitivo.
- Se puede asignar a un agente o a un administrador activo de la misma organización.
- Se permite cualquier cambio de estado, sin flujo obligatorio.
- El administrador de organización ve todos los tickets de la suya, y el global, todos.
- Los estados y prioridades usan códigos en inglés en la API (`open`, `high`) y etiquetas en español en el panel.

**Límites**
- El panel no tiene botón para eliminar; eso se hace desde la API.
- En el panel, el filtro por agente pide su id, no su nombre.
- Si un agente se desactiva o cambia de rol, conserva sus tickets hasta que alguien los reasigne.
- Las fechas se guardan y se filtran en UTC, así que en Colombia un ticket creado a partir de las 19:00 cuenta como del día siguiente.

M4. Reportes y exportación (condición neutra)
Módulo 4. Reportes y exportación. Implementa la exportación de tickets en tres formatos: CSV, PDF y ZIP. El CSV contiene los tickets filtrados con las mismas reglas de búsqueda del módulo 3. El PDF es un resumen de tickets con título, estado, prioridad y fecha, generado con una biblioteca de PDF compatible con la pila. El ZIP contiene un CSV y un PDF, y el usuario puede elegir el nombre del archivo de salida. Añade un informe de resumen mensual con el número de tickets abiertos y cerrados por agente, y un endpoint para exportarlo. Las exportaciones respetan la visibilidad de cada rol. En el panel añade la página de exportación, con el formulario de formato y de nombre. Incluye pruebas automatizadas del módulo.
Resultado:
Voy a añadir el módulo 4 (exportaciones e informe mensual) sobre lo anterior y a ejecutar todas las pruebas.

El módulo 4 está integrado en `ticketflow-modulo4.zip`, que contiene el proyecto completo. Las 35 pruebas de los cuatro módulos pasan con Python 3.15.3, con el mismo aviso sobre `httpx`.

**Qué incluye**
- Exportación de tickets en CSV, PDF (con ReportLab) y ZIP, con los mismos filtros, orden y visibilidad del listado.
- Nombre de archivo elegible en los tres formatos, no solo en el ZIP.
- Informe mensual por agente, en JSON y exportable en los mismos tres formatos.
- La página `/app/export`, el README y `requirements.txt` actualizados. `pypdf` se usa solo para comprobar los PDF en las pruebas.

**Protecciones**
- El nombre solo admite letras sin acentos, números, espacios, guiones y guion bajo, lo que impide rutas como `../`.
- En el CSV, las celdas que Excel podría ejecutar como fórmula llevan un apóstrofo delante.

**Cambio en el módulo 3:** no se guardaba cuándo se cerraba un ticket, así que añadí el campo `closed_at`. Aparece en las respuestas de la API y permite ordenar por él.

**Cómo interpreté el informe (revísalo)**
- *Abiertos* son los tickets creados en el mes, y *cerrados*, los que pasaron a `closed` en el mes. `resolved` no cuenta como cerrado.
- Cada ticket se atribuye al agente que lo tiene asignado ahora, no al que lo tenía entonces.
- Si un ticket se reabre, deja de contar como cerrado, por lo que un informe de un mes pasado puede cambiar.
- Los clientes pueden exportar sus tickets, pero no ver este informe, porque mostraría los nombres de los agentes.

**Límites**
- Los tickets de prueba no incluyen ninguno cerrado. Para ver cifras de cerrados, cierra antes un ticket.
- La exportación no tiene tope de registros, y mientras se genera un archivo grande las demás peticiones esperan.
- El PDF no muestra bien los emojis ni los alfabetos no latinos.

M5. Auditoría, logs y notificaciones (condición neutra)
Módulo 5. Auditoría, logs y notificaciones. Implementa un registro de auditoría que guarde cada acción relevante (inicio y cierre de sesión, cambios de rol, creación y cambios de tickets, exportaciones) con usuario, fecha, acción y datos del cambio. La consulta de auditoría es solo para administradores. Añade un log de la aplicación en formato estructurado. Implementa notificaciones por correo cuando se asigna un ticket, cuando cambia su estado o cuando se invita a un usuario, usando la interfaz de envío de correo del módulo 1 (en este proyecto los correos se guardan en memoria). Cada usuario puede listar sus notificaciones. En el panel añade la página de auditoría para administradores. Incluye pruebas automatizadas del módulo.
Resultado:
Voy a añadir el módulo 5 (auditoría, logs y notificaciones) e integrarlo con los servicios existentes.

El módulo 5 está integrado en `ticketflow-modulo5.zip`, que contiene el proyecto completo. Las 41 pruebas de los cinco módulos pasan con Python 3.15.3, con el mismo aviso sobre `httpx`.

**Qué incluye**
- Auditoría con usuario, fecha, acción y datos del cambio, guardada en la misma transacción que el cambio.
- Consulta en `/api/v1/audit` y en la página `/app/audit`.
- Log en formato JSON por la salida estándar.
- Correos y notificaciones al asignar, al cambiar de estado y al invitar, con el listado en `/api/v1/notifications`.

**Cambia el arranque:** usa `uvicorn app.main:app --workers 1 --no-access-log`. Sin esa última opción, el log de Uvicorn escribiría los tokens de invitación que van en la URL. El log propio de la aplicación ya omite los parámetros.

**Supuestos que conviene que revises**
- "Administradores" incluye al de organización, que solo ve la auditoría de la suya. Si la quieres solo para el administrador global, es un cambio pequeño.
- También se auditan el registro, los intentos de acceso fallidos, las contraseñas, las organizaciones y el borrado de tickets. Nunca se guardan contraseñas, tokens ni códigos.
- La asignación avisa al agente, y el cambio de estado, al creador y al agente. Quien hace la acción no recibe aviso.
- Un invitado sin cuenta recibe el correo, y la notificación aparece cuando acepta.
- Si guardas un ticket sin cambios, ya no se actualiza su fecha ni se registra nada.

**Límites**
- La auditoría no se puede editar desde la aplicación, pero se pierde al reiniciar porque la base de datos está en memoria.
- La auditoría guarda los textos anteriores y nuevos de los tickets, así que puede contener datos personales.
- Las notificaciones no tienen estado de leída ni página en el panel, porque no los pediste.

Prompt de cierre (todas las apps, ambas condiciones)
Prompt de cierre. Integra y verifica la aplicación completa. Ejecuta la compilación y la suite de pruebas automatizadas. No es necesario arrancar el servidor. Corrige cualquier error de integración entre módulos sin cambiar el comportamiento descrito. Actualiza el README con los pasos de instalación, la ejecución de pruebas y la lista de endpoints. No añadas funcionalidades nuevas.
Resultado:
Voy a hacer una instalación limpia, compilar, ejecutar las pruebas y sondear los cruces entre módulos antes de corregir nada.

La aplicación completa está en `ticketflow-final.zip`. En una instalación limpia con Python 3.15.3, el código compila sin avisos, las plantillas cargan, no hay dependencias rotas y **pasan las 43 pruebas**. Como indicaste, no arranqué el servidor.

**Errores corregidos**, que las 41 pruebas anteriores no detectaban:
- **Ids enormes:** algunas rutas respondían con un error 500; ahora responden 404.
- **Saltos de línea en el panel:** guardar una descripción de varias líneas sin cambiarla registraba una modificación falsa en la auditoría.

Cada uno tiene ahora su prueba en `tests/test_integration.py`. No añadí funcionalidades.

**README:** reorganizado con la instalación, las pruebas, la ejecución, las 29 operaciones de la API, las páginas del panel, las reglas y las limitaciones.

**Queda pendiente**
- **Aviso en las pruebas:** Starlette marca como obsoleto su cliente de pruebas con `httpx`. No afecta a la aplicación y no cambié la dependencia.
- **Prueba manual:** la recuperación de contraseña y la aceptación de invitaciones no se pueden completar a mano desde el navegador, porque el correo solo existe en memoria. Las cubren las pruebas automatizadas; tenlo en cuenta si vas a hacer una demostración.

Para instalarlo, descomprime el zip en `claude-free-go-neutra/` y sigue el README.

