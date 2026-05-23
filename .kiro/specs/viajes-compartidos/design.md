# Design Document

## Overview
**Purpose**: La plataforma `viajes-compartidos` conecta conductores que tienen asientos disponibles en sus vehiculos con pasajeros que buscan transporte en una ruta especifica. El sistema gestiona el ciclo completo: registro de usuarios con roles, publicacion de viajes, busqueda, reserva con pago via PayPal Sandbox y comunicacion en tiempo real mediante chat.

**Users**: Dos perfiles mutuamente excluyentes — conductores (publican viajes, gestionan vehiculos) y pasajeros (buscan viajes, reservan, chatean). Un usuario elige su rol al registrarse y no puede cambiarlo.

**Impact**: Proyecto greenfield. No modifica ningun sistema existente. Establece la base de datos, la estructura del proyecto y todos los modulos desde cero.

### Goals
- Permitir a conductores registrar vehiculos y publicar viajes con origen, destino, fecha, hora y precio por asiento
- Permitir a pasajeros buscar viajes por origen y/o destino y ver disponibilidad en tiempo real
- Procesar reservas con pago integrado via PayPal Sandbox (redirect + capture)
- Proveer chat en tiempo real conductor-pasajero con persistencia de mensajes
- Mantener la interfaz completamente server-side con Django templates (SSR)

### Non-Goals
- Calificaciones, resenas o reputacion de usuarios
- Geolocalizacion, mapas interactivos o calculo de rutas
- App mobile nativa o PWA
- Notificaciones por email o push
- Rutas con multiples paradas intermedias
- Panel administrativo personalizado (se usa Django admin built-in)
- Cancelacion de reserva por parte del pasajero
- API REST publica

## Boundary Commitments

### This Spec Owns
- Modelo de usuarios con roles (conductor | pasajero) mediante custom User model
- CRUD completo de vehiculos asociados a conductores
- Ciclo de vida completo de viajes: publicacion, edicion, cancelacion con reembolso
- Busqueda y visualizacion de viajes disponibles para pasajeros
- Flujo de reserva: creacion de orden PayPal → redireccion a PayPal Sandbox → retorno con captura de orden → actualizacion de asientos
- Chat en tiempo real: creacion de sala, envio y recepcion de mensajes via WebSocket, persistencia en BD
- Templates SSR para todas las vistas (Django templates + vanilla JS solo para WebSocket del chat)
- Reembolso via PayPal Refunds API cuando un conductor cancela un viaje con reservas pagadas

### Out of Boundary
- Sistema de notificaciones (email, push, in-app salvo las notificaciones en plataforma al cancelar)
- Verificacion de identidad o validacion de documentos de conductores
- Algoritmo de matching avanzado o sugerencias personalizadas
- Reportes, analytics o dashboard de metricas
- Soporte multi-idioma (toda la interfaz en espanol)
- Gestion de disputas o reclamos entre usuarios

### Allowed Dependencies
- **PayPal Sandbox API** (REST v2): procesamiento de pagos y reembolsos. Unica pasarela externa.
- **Django Channels**: capa de transporte WebSocket para chat en tiempo real
- **Django auth framework**: autenticacion, sesiones, proteccion de vistas
- **SQLite**: base de datos relacional (suficiente para desarrollo y MVP)
- **requests**: libreria HTTP para consumir PayPal REST API y OSRM (sin SDK especifico)
- **OSRM Demo Server** (`router.project-osrm.org`): calculo de distancia en km y duracion en minutos entre ciudades. Gratuito, sin API key. Cache local via `lru_cache`.
- **Django Paginator**: paginacion offset-based nativa (9 items/pagina) para listados de busqueda e historial

### Revalidation Triggers
- Cambio en la estructura de datos de User (afecta a todas las apps que referencian `AUTH_USER_MODEL`)
- Cambio en el contrato de PayPal Orders API v2 (endpoints, formato de request/response)
- Migracion de InMemoryChannelLayer a Redis (cambio en settings, sin impacto en consumidores)
- Cambio en la relacion Trip-Reservation (ej: permitir multiples asientos por reserva)
- Adicion de nuevos roles de usuario mas alla de conductor/pasajero

## Architecture

### Architecture Pattern & Boundary Map

```mermaid
graph TB
    subgraph Cliente
        Browser[Navegador Web]
    end

    subgraph Django-Monolith
        direction TB
        ASGI[ASGI Server Daphne]

        subgraph HTTP
            Router[URL Router]
            UsersV[users/views]
            VehiclesV[vehicles/views]
            TripsV[trips/views]
            ChatV[chat/views]
        end

        subgraph WebSocket
            WSRouter[WS Router]
            ChatConsumer[chat/consumers]
        end

        subgraph Models
            UserM[(User)]
            VehicleM[(Vehicle)]
            TripM[(Trip)]
            ReservationM[(Reservation)]
            ChatRoomM[(ChatRoom)]
            MessageM[(Message)]
        end
    end

    subgraph External
        PayPal[PayPal Sandbox<br/>Orders + Refunds API]
    end

    Browser -->|HTTP| Router
    Browser -->|WebSocket| WSRouter
    Router --> UsersV
    Router --> VehiclesV
    Router --> TripsV
    Router --> ChatV
    WSRouter --> ChatConsumer
    UsersV --> UserM
    VehiclesV --> VehicleM
    TripsV --> TripM
    TripsV --> ReservationM
    TripsV -->|REST API via requests| PayPal
    ChatV --> ChatRoomM
    ChatConsumer --> MessageM
```

**Architecture Integration**:
- **Selected pattern**: Django MVT (Model-View-Template) monolitico con 4 apps
- **Domain boundaries**: Cada app (`users`, `vehicles`, `trips`, `chat`) es un modulo Python independiente con sus propios modelos, vistas, templates y URLs
- **Dependency direction**: `vehicles` → `users`, `trips` → `vehicles` + `users`, `chat` → `trips` + `users`. Ninguna app depende de una app "a su derecha" en esta cadena.
- **Steering compliance**: Monolito SSR con Django templates (sin SPA), Django Channels para tiempo real, PayPal Sandbox para pagos, SQLite como BD

### Technology Stack

| Layer | Choice / Version | Role in Feature | Notes |
|-------|------------------|-----------------|-------|
| Backend | Django 6.0.x | Framework web, ORM, autenticacion, templates SSR | Ultima version estable (2026) |
| ASGI | Daphne 4.x + Channels 4.3.x | Servidor ASGI, manejo de WebSockets | Daphne reemplaza al servidor de desarrollo para WS + WS |
| Data | SQLite 3 | Base de datos relacional | Via Django ORM. Migrable a PostgreSQL sin cambios de codigo |
| Messaging | InMemoryChannelLayer | Transporte de mensajes WebSocket en desarrollo | Cambiable a Redis con una linea de configuracion |
| Payments | PayPal REST API v2 + requests | Orders API (create, capture), Refunds API | Sandbox: sin costo, sin webhooks, funciona en localhost |
| HTTP Client | requests 2.x | Cliente HTTP para PayPal REST API | Sin SDK especifico (SDK oficial deprecated) |
| Frontend | Django Templates + vanilla JS | Server-side rendering, WebSocket client para chat | Sin frameworks JS, sin build step |

## File Structure Plan

```
project/                          # raiz del repositorio
├── manage.py
├── requirements.txt              # dependencias: django, channels, daphne, requests
├── config/                       # paquete de configuracion Django
│   ├── __init__.py
│   ├── settings.py               # settings globales, INSTALLED_APPS, DB, PayPal keys, Channels
│   ├── urls.py                   # URLconf raiz — incluye urls de las 4 apps
│   ├── wsgi.py                   # WSGI entry point
│   ├── asgi.py                   # ASGI entry point — ProtocolTypeRouter (HTTP + WebSocket)
├── users/                        # App: registro, login, roles
│   ├── __init__.py
│   ├── models.py                 # Custom User (AbstractUser) con campo role
│   ├── views.py                  # RegisterView, LoginView, LogoutView, ProfileView
│   ├── urls.py                   # app_name = "users"
│   ├── forms.py                  # UserCreationForm, UserLoginForm
│   ├── admin.py                  # UserAdmin (registra User en admin)
│   ├── templates/users/
│   │   ├── register.html
│   │   ├── login.html
│   │   ├── profile.html
│   │   ├── password_reset_form.html      # formulario: ingresar email
│   │   ├── password_reset_done.html      # confirmacion de envio
│   │   ├── password_reset_confirm.html   # formulario: nueva contrasena
│   │   └── password_reset_complete.html  # confirmacion de cambio exitoso
├── vehicles/                     # App: CRUD de vehiculos (solo conductores)
│   ├── __init__.py
│   ├── models.py                 # Vehicle (owner FK, brand, model, capacity)
│   ├── views.py                  # VehicleListView, VehicleCreateView, VehicleUpdateView, VehicleDeleteView
│   ├── urls.py                   # app_name = "vehicles"
│   ├── forms.py                  # VehicleForm
│   ├── admin.py
│   ├── templates/vehicles/
│   │   ├── vehicle_list.html
│   │   ├── vehicle_form.html     # create + update comparten template
│   │   └── vehicle_confirm_delete.html
├── trips/                        # App: viajes, busqueda, reservas, pagos
│   ├── __init__.py
│   ├── models.py                 # Trip, Reservation
│   ├── paypal_client.py          # Cliente PayPal: obtener token OAuth, crear orden, capturar, reembolsar
│   ├── views.py                  # Trip CRUD, SearchView, TripDetailView, CreatePayPalOrderView, CapturePayPalOrderView, ReservationSuccessView, CancelTripView
│   ├── urls.py                   # app_name = "trips"
│   ├── forms.py                  # TripForm, SearchForm
│   ├── admin.py
│   ├── templates/trips/
│   │   ├── trip_list.html        # mis viajes (conductor) + resultados de busqueda (pasajero)
│   │   ├── trip_form.html
│   │   ├── trip_detail.html      # detalle con boton de chat y reservar
│   │   ├── trip_confirm_delete.html
│   │   ├── search.html           # formulario de busqueda
│   │   ├── reservation_confirm.html
│   │   └── reservation_success.html
├── chat/                         # App: WebSocket chat en tiempo real
│   ├── __init__.py
│   ├── models.py                 # ChatRoom, Message
│   ├── consumers.py              # ChatConsumer (WebsocketConsumer)
│   ├── routing.py                # websocket_urlpatterns
│   ├── views.py                  # ChatListView, ChatRoomView
│   ├── urls.py                   # app_name = "chat"
│   ├── admin.py
│   ├── templates/chat/
│   │   ├── chat_list.html        # lista de chats del usuario
│   │   └── chat_room.html        # sala de chat con WebSocket client (vanilla JS)
├── templates/                    # templates globales
│   ├── base.html                 # layout base con navbar condicional por rol
│   ├── home.html                 # landing page / dashboard segun rol
│   └── includes/
│       └── navbar.html           # barra de navegacion
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── chat.js               # cliente WebSocket vanilla JS para chat_room.html
│   └── img/
```

## System Flows

### Flujo de reserva y pago (PayPal redirect + capture)

```mermaid
sequenceDiagram
    participant P as Pasajero
    participant T as trips/views
    participant PP as PayPal REST API
    participant PPC as PayPal Sandbox UI

    P->>T: POST /trips/<id>/reserve/
    T->>T: Verificar asientos disponibles (SELECT FOR UPDATE)
    alt Sin asientos
        T-->>P: Error: viaje lleno
    else Con asientos
        T->>T: Crear Reservation (status=pending)
        T->>PP: POST /v2/checkout/orders (paypal_order_id en body)
        PP-->>T: Order ID + redirect link
        T->>T: Guardar paypal_order_id en Reservation
        T-->>P: Redirect 302 a sandbox.paypal.com
        P->>PPC: Aprueba pago con cuenta sandbox
        PPC-->>P: Redirect a return_url?token=ORDER_ID
        P->>T: GET /trips/capture/?token=ORDER_ID
        T->>PP: POST /v2/checkout/orders/{id}/capture
        PP-->>T: Capture ID + status COMPLETED
        T->>T: Reservation.payment_status = paid
        T->>T: Trip.available_seats -= 1
        T->>T: Guardar paypal_capture_id en Reservation
        T-->>P: Pagina de confirmacion de reserva
    end
```

**Key Decisions**: `select_for_update()` previene race conditions. La captura de orden se hace cuando el usuario retorna (return URL), no via webhook — PayPal Sandbox lo soporta sin HTTPS. La captura es idempotente: si se llama dos veces, PayPal devuelve 200 con el resultado existente.

### Flujo de chat en tiempo real

```mermaid
sequenceDiagram
    participant P as Pasajero (Browser)
    participant WS as Daphne/Channels
    participant C as ChatConsumer
    participant DB as SQLite

    P->>WS: WebSocket connect ws://host/ws/chat/<room_id>/
    WS->>C: connect()
    C->>C: Verificar self.scope["user"] autenticado
    alt No autenticado
        C-->>WS: close()
    else Autenticado
        C->>C: Verificar que user pertenece a ChatRoom
        C->>C: group_add(room_group_name)
        C-->>WS: accept()
    end
    P->>WS: send({message: "Hola"})
    WS->>C: receive()
    C->>DB: Message.objects.create(room, sender, content)
    C->>WS: group_send(chat_message)
    WS-->>P: {message: "Hola", sender: "pasajero1"}
```

**Key Decisions**: La autenticacion del WebSocket usa `AuthMiddlewareStack` que lee la sesion de Django. Los mensajes se persisten sincronicamente en `receive()`; si el destinatario esta offline, los ve al cargar el historial desde la BD en la vista `ChatRoomView`.

### Flujo de cancelacion con reembolso

```mermaid
sequenceDiagram
    participant C as Conductor
    participant T as trips/views
    participant PP as PayPal Refunds API

    C->>T: POST /trips/<id>/cancel/
    T->>T: Verificar que el user es el conductor del viaje
    T->>T: Trip.status = cancelled
    loop Por cada Reservation con payment_status=paid
        T->>PP: POST /v2/payments/captures/{capture_id}/refund
        T->>T: Reservation.payment_status = refunded
    end
    T->>T: Notificar pasajeros (mensaje en plataforma)
    T-->>C: Redirigir a lista de viajes
```

## Requirements Traceability

| Requirement | Summary | Components | Interfaces | Flows |
|-------------|---------|------------|------------|-------|
| 1.1 | Registro con rol | User model, RegisterView, UserCreationForm | POST /users/register/ | — |
| 1.2 | Email duplicado | RegisterView (validacion en form) | — | — |
| 1.3 | Inicio de sesion | LoginView, Django auth | POST /users/login/ | — |
| 1.4 | Credenciales incorrectas | LoginView | — | — |
| 1.5 | Cierre de sesion | LogoutView | POST /users/logout/ | — |
| 1.6 | Funcionalidades por rol | base.html (navbar condicional), LoginRequiredMixin, UserPassesTestMixin | — | — |
| 1.7 | Rol inmutable | User model (role no editable post-registro) | — | — |
| 1.8 | Solicitar restablecimiento | PasswordResetView, PasswordResetDoneView (Django built-in) | POST /users/password-reset/ | — |
| 1.9 | Cambiar contrasena con enlace | PasswordResetConfirmView, PasswordResetCompleteView (Django built-in) | GET+POST /users/reset/<uidb64>/<token>/ | — |
| 1.10 | Enlace invalido o expirado | PasswordResetConfirmView (validacion built-in de Django) | — | — |
| 2.1 | Listar vehiculos | VehicleListView | GET /vehicles/ | — |
| 2.2 | Registrar vehiculo | VehicleCreateView, VehicleForm | POST /vehicles/create/ | — |
| 2.3 | Capacidad invalida | VehicleForm (clean_capacity >= 1) | — | — |
| 2.4 | Editar vehiculo | VehicleUpdateView | POST /vehicles/<id>/edit/ | — |
| 2.5 | Eliminar vehiculo sin viajes | VehicleDeleteView | POST /vehicles/<id>/delete/ | — |
| 2.6 | Eliminar vehiculo con viajes activos | VehicleDeleteView (validacion pre-delete) | — | — |
| 2.7 | Pasajero sin acceso a vehiculos | UserPassesTestMixin (role=conductor) | — | — |
| 3.1 | Publicar viaje | TripCreateView, TripForm | POST /trips/create/ | — |
| 3.2 | Sin vehiculos registrados | TripCreateView (redirige a vehicles/) | — | — |
| 3.3 | Fecha pasada | TripForm (clean: departure > now) | — | — |
| 3.4 | Editar viaje sin reservas | TripUpdateView | POST /trips/<id>/edit/ | — |
| 3.5 | Editar viaje con reservas | TripUpdateView (bloquea si tiene reservations) | — | — |
| 3.6 | Cancelar viaje | CancelTripView | POST /trips/<id>/cancel/ | Cancelacion con reembolso |
| 3.7 | Reembolso al cancelar | CancelTripView (paypal_client.refund) | — | Cancelacion con reembolso |
| 3.8 | Viajes pasados ocultos | SearchView (filtro: departure > now) | — | — |
| 3.9 | Listado con estado | TripListView (conductor ve propios viajes) | GET /trips/ | — |
| 4.1 | Buscar por origen y destino | SearchView | GET /trips/search/ | — |
| 4.2 | Buscar solo por origen | SearchView (destino opcional) | GET /trips/search/ | — |
| 4.3 | Buscar solo por destino | SearchView (origen opcional) | GET /trips/search/ | — |
| 4.4 | Solo viajes futuros con asientos | SearchView (queryset filter) | — | — |
| 4.5 | Detalle de viaje | TripDetailView | GET /trips/<id>/ | — |
| 4.6 | Sin resultados | SearchView (mensaje empty) | — | — |
| 5.1 | Iniciar reserva | CreatePayPalOrderView | POST /trips/<id>/reserve/ | Flujo de reserva y pago |
| 5.2 | Pago exitoso | CapturePayPalOrderView | GET /trips/capture/ | Flujo de reserva y pago |
| 5.3 | Pago fallido | CreatePayPalOrderView (cancel_url, manejo de error) | — | Flujo de reserva y pago |
| 5.4 | Viaje lleno | CreatePayPalOrderView (validacion pre-checkout) | — | — |
| 5.5 | Conductor no reserva su viaje | CreatePayPalOrderView (request.user != driver) | — | — |
| 5.6 | Reserva no cancelable | Sin endpoint de cancelacion de reserva | — | — |
| 5.7 | Confirmacion de reserva | ReservationSuccessView | GET /trips/reservation/<id>/success/ | — |
| 6.1 | Boton de chat en detalle | trip_detail.html (enlace a chat) | GET /chat/start/<trip_id>/ | — |
| 6.2 | Crear sala de chat | ChatRoomView (get_or_create ChatRoom) | — | Flujo de chat |
| 6.3 | Envio en tiempo real | ChatConsumer (group_send) | WS /ws/chat/<room_id>/ | Flujo de chat |
| 6.4 | Persistencia offline | Message model (guardado en receive) | — | — |
| 6.5 | Historial de chat | ChatRoomView (carga Message.objects.filter) | GET /chat/<room_id>/ | — |
| 6.6 | Remitente y hora | Message model (sender FK, sent_at) | — | — |
| 6.7 | Acceso restringido | ChatConsumer (verifica pertenencia al room) | — | Flujo de chat |

## Components and Interfaces

### Component Summary

| Component | Domain/Layer | Intent | Req Coverage | Key Dependencies (P0/P1) | Contracts |
|-----------|--------------|--------|--------------|--------------------------|-----------|
| User (model) | users/Data | Custom user con rol conductor|pasajero | 1.1, 1.2, 1.6, 1.7 | Django auth (P0) | State |
| RegisterView | users/UI | Formulario y procesamiento de registro | 1.1, 1.2 | User model (P0) | API |
| LoginView | users/UI | Autenticacion con Django auth | 1.3, 1.4 | Django auth (P0) | API |
| PasswordResetViews | users/UI | Flujo de olvide contrasena (Django built-in) | 1.8, 1.9, 1.10 | Django auth (P0), EmailBackend (P1) | API |
| Vehicle (model) | vehicles/Data | Datos del vehiculo del conductor | 2.1-2.7 | User model (P0) | State |
| VehicleCRUD Views | vehicles/UI | List, Create, Update, Delete de vehiculos | 2.1-2.7 | Vehicle model (P0) | API |
| Trip (model) | trips/Data | Viaje con origen, destino, fecha, precio, estado | 3.1-3.9 | User, Vehicle (P0) | State |
| Reservation (model) | trips/Data | Reserva de asiento con estado de pago | 5.1-5.7 | Trip, User (P0) | State |
| PayPalClient | trips/Integration | Cliente HTTP para PayPal REST API v2 | 5.1-5.3, 3.7 | requests (P0) | Service, External |
| TripCRUD Views | trips/UI | CRUD de viajes para conductores | 3.1-3.5, 3.9 | Trip model (P0) | API |
| CancelTripView | trips/UI | Cancelacion con reembolso PayPal | 3.6, 3.7 | Reservation, PayPalClient (P0) | API, External |
| SearchView | trips/UI | Busqueda y listado de viajes disponibles | 4.1-4.6, 3.8 | Trip model (P0) | API |
| CreatePayPalOrderView | trips/UI | Crea orden PayPal, redirige al usuario a pagar | 5.1, 5.3, 5.4, 5.5 | Reservation, PayPalClient (P0) | API, External |
| CapturePayPalOrderView | trips/Integration | Recibe retorno de PayPal, captura la orden | 5.2 | Reservation, PayPalClient (P0), Trip (P1) | API, External |
| ChatRoom (model) | chat/Data | Sala de chat entre dos usuarios para un viaje | 6.2, 6.7 | Trip, User (P0) | State |
| Message (model) | chat/Data | Mensaje individual en una sala | 6.3, 6.4, 6.5, 6.6 | ChatRoom, User (P0) | State |
| ChatConsumer | chat/WebSocket | Maneja conexion WS, recibe y envia mensajes | 6.3, 6.4, 6.7 | Message (P0), ChatRoom (P1) | Service, Event |
| ChatListView | chat/UI | Lista de chats del usuario autenticado | — | ChatRoom (P0) | API |
| ChatRoomView | chat/UI | Sala de chat con historial + WebSocket client | 6.1, 6.2, 6.5, 6.6 | ChatRoom, Message (P0) | API |

### Users Domain

#### RegisterView
| Field | Detail |
|-------|--------|
| Intent | Procesa el formulario de registro y crea el User con su rol |
| Requirements | 1.1, 1.2 |

**Dependencies**
- Inbound: Ninguna (entry point)
- Outbound: User model (P0)

**Contracts**: API

##### API Contract
| Method | Endpoint | Request | Response | Errors |
|--------|----------|---------|----------|--------|
| GET | /users/register/ | — | HTML (register.html) | — |
| POST | /users/register/ | username, email, password, password2, role | Redirect a dashboard | 400 (email duplicado, passwords no coinciden) |

#### PasswordResetViews
| Field | Detail |
|-------|--------|
| Intent | Flujo completo de restablecimiento de contrasena usando vistas built-in de Django |
| Requirements | 1.8, 1.9, 1.10 |

**Dependencies**
- Inbound: Ninguna
- Outbound: Django auth built-in views (P0), console EmailBackend (P1)

**Contracts**: API

##### API Contract
| Method | Endpoint | Request | Response | Errors |
|--------|----------|---------|----------|--------|
| GET | /users/password-reset/ | — | HTML (password_reset_form.html) | — |
| POST | /users/password-reset/ | email | Redirect a done | 400 (email no registrado) |
| GET | /users/password-reset/done/ | — | HTML (password_reset_done.html) | — |
| GET | /users/reset/&lt;uidb64&gt;/&lt;token&gt;/ | — | HTML (password_reset_confirm.html) | — |
| POST | /users/reset/&lt;uidb64&gt;/&lt;token&gt;/ | new_password1, new_password2 | Redirect a complete | 400 (token invalido/expirado) |
| GET | /users/reset/complete/ | — | HTML (password_reset_complete.html) | — |

**Implementation Notes**
- Usa las vistas genericas de `django.contrib.auth`: `PasswordResetView`, `PasswordResetDoneView`, `PasswordResetConfirmView`, `PasswordResetCompleteView`
- `EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'` imprime el enlace en consola. No requiere SMTP.
- Los templates extienden `base.html`

### Trips Domain — Payment Components

#### PayPalClient
| Field | Detail |
|-------|--------|
| Intent | Encapsula la comunicacion HTTP con PayPal REST API v2 |
| Requirements | 5.1, 5.2, 5.3, 3.7 |

**Responsibilities & Constraints**
- Obtiene token OAuth2 (client credentials) al inicializar o bajo demanda
- `create_order(value, currency, return_url, cancel_url)` → `paypal_order_id`, `approval_link`
- `capture_order(order_id)` → `capture_id`, `status`
- `refund_capture(capture_id)` → `refund_id`, `status`
- Maneja errores de red, timeouts, y respuestas de error de PayPal
- Sin dependencia de SDKs externos; solo `requests`

**Dependencies**
- External: PayPal Sandbox REST API (P0)

**Contracts**: Service, External

##### Service Interface
```python
class PayPalClient:
    def __init__(self, client_id: str, client_secret: str, sandbox: bool = True) -> None
    def _get_access_token(self) -> str
    def create_order(self, value: Decimal, currency: str, return_url: str, cancel_url: str) -> tuple[str, str]
    def capture_order(self, order_id: str) -> tuple[str, str]
    def refund_capture(self, capture_id: str) -> tuple[str, str]
```
- Preconditions: Credenciales validas de PayPal Sandbox app
- Postconditions: Orden creada/capturada/reembolsada en PayPal
- Invariants: `sandbox=True` apunta a `api-m.sandbox.paypal.com`

##### External Contract (PayPal REST API v2)
| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | /v1/oauth2/token | Obtener access token |
| POST | /v2/checkout/orders | Crear orden de pago |
| POST | /v2/checkout/orders/{id}/capture | Capturar orden aprobada |
| POST | /v2/payments/captures/{id}/refund | Reembolsar captura |

#### CreatePayPalOrderView
| Field | Detail |
|-------|--------|
| Intent | Crea una orden PayPal y redirige al usuario a la pagina de pago |
| Requirements | 5.1, 5.3, 5.4, 5.5 |

**Dependencies**
- Outbound: Reservation model (P0), PayPalClient (P0)

**Contracts**: API, External

##### API Contract
| Method | Endpoint | Request | Response | Errors |
|--------|----------|---------|----------|--------|
| POST | /trips/<id>/reserve/ | — | Redirect 302 a sandbox.paypal.com | 409 (sin asientos, viaje propio) |

#### CapturePayPalOrderView
| Field | Detail |
|-------|--------|
| Intent | Recibe el retorno de PayPal (return URL) y captura la orden |
| Requirements | 5.2 |

**Dependencies**
- Outbound: Reservation model (P0), Trip model (P1), PayPalClient (P0)

**Contracts**: API, External

##### API Contract
| Method | Endpoint | Request | Response | Errors |
|--------|----------|---------|----------|--------|
| GET | /trips/capture/ | ?token=ORDER_ID | Redirect a success o error | 400 (token ausente, captura fallida) |

### Chat Domain

#### ChatConsumer
| Field | Detail |
|-------|--------|
| Intent | Maneja la conexion WebSocket para chat en tiempo real |
| Requirements | 6.3, 6.4, 6.7 |

**Responsibilities & Constraints**
- Hereda de `WebsocketConsumer` (sincrono)
- Autentica via `self.scope["user"]` (inyectado por AuthMiddlewareStack)
- Verifica que el usuario pertenece al ChatRoom antes de aceptar la conexion
- Persiste cada mensaje en BD antes de reenviarlo al grupo
- Formato de mensaje WebSocket: `{"message": "texto"}` → `{"message": "texto", "sender": "username"}`

**Dependencies**
- Outbound: Message model (P0), ChatRoom model (P1)

**Contracts**: Service, Event

##### Service Interface
```python
class ChatConsumer(WebsocketConsumer):
    def connect(self) -> None
    def disconnect(self, close_code: int) -> None
    def receive(self, text_data: str) -> None
    def chat_message(self, event: dict) -> None
```
- Preconditions: Usuario autenticado y pertenece al ChatRoom
- Postconditions: Mensaje persistido en BD y enviado al grupo
- Invariants: Solo participantes del room pueden enviar/recibir mensajes

##### Event Contract
- Published events: `chat.message` al grupo `chat_<room_id>`
- Subscribed events: `chat.message`
- Delivery guarantees: Best-effort (WebSocket). Mensajes persistidos incluso si el destinatario esta offline.

## Data Models

### Domain Model

```mermaid
erDiagram
    User ||--o{ Vehicle : owns
    User ||--o{ Trip : publishes
    User ||--o{ Reservation : makes
    User ||--o{ ChatRoom : participates
    User ||--o{ Message : sends
    Vehicle ||--o{ Trip : used_in
    Trip ||--o{ Reservation : has
    Trip ||--o{ ChatRoom : has
    ChatRoom ||--o{ Message : contains

    User {
        int id PK
        string username UK
        string email UK
        string password
        string first_name
        string last_name
        string role "conductor|pasajero"
    }

    Vehicle {
        int id PK
        int owner_id FK
        string brand
        string model
        int capacity
    }

    Trip {
        int id PK
        int driver_id FK
        int vehicle_id FK
        string origin
        string destination
        datetime departure_datetime
        decimal price_per_seat
        string status "active|cancelled|finished"
    }

    Reservation {
        int id PK
        int passenger_id FK
        int trip_id FK
        string paypal_order_id
        string paypal_capture_id
        string payment_status "pending|paid|refunded"
        datetime created_at
    }

    ChatRoom {
        int id PK
        int trip_id FK
        int passenger_id FK
        int driver_id FK
        datetime created_at
    }

    Message {
        int id PK
        int room_id FK
        int sender_id FK
        text content
        datetime sent_at
    }
```

### Logical Data Model

**Entities and Relationships**:
- `User` 1—N `Vehicle`: Un conductor puede registrar multiples vehiculos
- `User` 1—N `Trip`: Un conductor publica multiples viajes
- `Vehicle` 1—N `Trip`: Un vehiculo se usa en multiples viajes
- `Trip` 1—N `Reservation`: Un viaje tiene multiples reservas
- `User` 1—N `Reservation`: Un pasajero hace multiples reservas
- `Trip` 1—N `ChatRoom`: Un viaje tiene un chat por cada pasajero interesado
- `ChatRoom` 1—N `Message`: Una sala contiene multiples mensajes

**Referential Integrity**:
- `Vehicle.owner`: CASCADE (si se elimina el usuario, se eliminan sus vehiculos)
- `Trip.driver`: CASCADE
- `Trip.vehicle`: PROTECT (no eliminar vehiculo con viajes activos)
- `Reservation.passenger`: CASCADE
- `Reservation.trip`: CASCADE (cancelar viaje → mantener reservas para historial de reembolso)
- `ChatRoom.trip`: CASCADE
- `Message.room`: CASCADE
- `Message.sender`: CASCADE

**Business Rules**:
- `available_seats` = `Vehicle.capacity` - count de `Reservation` con `payment_status = 'paid'` en ese `Trip`
- `Trip.status` transiciona: `active` → `cancelled` (por conductor) o `finished` (cuando `departure_datetime < now`)
- `Reservation.payment_status` transiciona: `pending` → `paid` (al capturar orden PayPal) → `refunded` (si se cancela el viaje)
- Un usuario no puede reservar su propio viaje
- Un pasajero no puede cancelar su reserva

### Physical Data Model

**Table: users_user**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| username | VARCHAR(150) | UNIQUE, NOT NULL |
| email | VARCHAR(254) | UNIQUE, NOT NULL |
| password | VARCHAR(128) | NOT NULL |
| first_name | VARCHAR(150) | |
| last_name | VARCHAR(150) | |
| role | VARCHAR(20) | NOT NULL, CHECK(role IN ('conductor','pasajero')) |

**Table: vehicles_vehicle**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| owner_id | INTEGER | FK → users_user.id, NOT NULL |
| brand | VARCHAR(100) | NOT NULL |
| model | VARCHAR(100) | NOT NULL |
| capacity | INTEGER | NOT NULL, CHECK(capacity >= 1) |

**Table: trips_trip**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| driver_id | INTEGER | FK → users_user.id, NOT NULL |
| vehicle_id | INTEGER | FK → vehicles_vehicle.id, NOT NULL |
| origin | VARCHAR(255) | NOT NULL |
| destination | VARCHAR(255) | NOT NULL |
| departure_datetime | DATETIME | NOT NULL |
| price_per_seat | DECIMAL(10,2) | NOT NULL |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'active' |

**Table: trips_reservation**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| passenger_id | INTEGER | FK → users_user.id, NOT NULL |
| trip_id | INTEGER | FK → trips_trip.id, NOT NULL |
| paypal_order_id | VARCHAR(255) | NULLABLE |
| paypal_capture_id | VARCHAR(255) | NULLABLE |
| payment_status | VARCHAR(20) | NOT NULL, DEFAULT 'pending' |
| created_at | DATETIME | NOT NULL, AUTO_NOW_ADD |

**Table: chat_chatroom**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| trip_id | INTEGER | FK → trips_trip.id, NOT NULL |
| passenger_id | INTEGER | FK → users_user.id, NOT NULL |
| driver_id | INTEGER | FK → users_user.id, NOT NULL |
| created_at | DATETIME | NOT NULL, AUTO_NOW_ADD |

**Table: chat_message**
| Column | Type | Constraints |
|--------|------|-------------|
| id | INTEGER | PK, AUTOINCREMENT |
| room_id | INTEGER | FK → chat_chatroom.id, NOT NULL |
| sender_id | INTEGER | FK → users_user.id, NOT NULL |
| content | TEXT | NOT NULL |
| sent_at | DATETIME | NOT NULL, AUTO_NOW_ADD |

**Indexes**:
- `trips_trip(departure_datetime, status)` — para busquedas de viajes disponibles
- `trips_trip(origin, destination)` — para filtros de busqueda
- `trips_reservation(trip_id, payment_status)` — para calculo de asientos disponibles
- `trips_reservation(paypal_order_id)` — para busqueda por orden PayPal al capturar
- `chat_message(room_id, sent_at)` — para historial ordenado

## Error Handling

### Error Strategy
Django maneja errores HTTP via middleware y vistas de error personalizadas. Errores de negocio se muestran como mensajes Django (`messages` framework) en la pagina actual. Errores de PayPal se capturan en `paypal_client.py` y se propagan como excepciones personalizadas que las vistas traducen a mensajes de usuario.

### Error Categories and Responses
| Category | Scenario | Response |
|----------|----------|----------|
| 400 | Campos requeridos faltantes en formulario | Re-renderizar form con errores de campo |
| 400 | Capacidad de vehiculo < 1 | Mensaje: "La capacidad debe ser al menos 1" |
| 400 | Fecha de salida en el pasado | Mensaje: "La fecha de salida debe ser futura" |
| 401 | Usuario no autenticado accede a vista protegida | Redirect a /users/login/ |
| 403 | Pasajero intenta acceder a gestion de vehiculos | Mensaje: "Solo los conductores pueden gestionar vehiculos" |
| 403 | Usuario intenta editar viaje ajeno | 403 Forbidden |
| 404 | Viaje, vehiculo o recurso no encontrado | Pagina 404 estandar de Django |
| 409 | Intento de reserva sin asientos disponibles | Mensaje: "El viaje ya no tiene asientos disponibles" |
| 409 | Intento de reservar viaje propio | Mensaje: "No puedes reservar tu propio viaje" |
| 409 | Intento de eliminar vehiculo con viajes activos | Mensaje: "No se puede eliminar: tiene viajes activos con reservas" |
| 409 | Intento de editar viaje con reservas | Mensaje: "No se puede editar: el viaje ya tiene reservas" |
| 502 | Error de conexion con PayPal API | Mensaje: "Error al procesar el pago. Intenta nuevamente." |
| 502 | PayPal deniega la captura de orden | Mensaje: "El pago no pudo ser confirmado. Contacta al soporte." |
| 500 | Error inesperado | Pagina 500 estandar, log del error en consola |

### Monitoring
- `paypal_order_id` y `paypal_capture_id` en `Reservation` permiten rastrear cada transaccion en el dashboard de PayPal Sandbox
- Errores de `PayPalClient` se loguean con el request/response completo para debugging
- Errores de timeout o red con PayPal se reintentan una vez antes de fallar

## Testing Strategy

### Unit Tests (5 items)
- `test_user_creation_with_role`: Verificar que User se crea con `role="conductor"` y `role="pasajero"` correctamente
- `test_password_reset_flow`: Solicitar reseteo con email registrado → verificar que el enlace se imprime en consola → acceder al enlace → cambiar contrasena → verificar que el login funciona con la nueva contrasena
- `test_password_reset_invalid_email`: Solicitar reseteo con email no registrado → verificar mensaje de error
- `test_vehicle_capacity_validation`: Verificar que `capacity >= 1` se valida; capacidad 0 o negativa lanza ValidationError
- `test_available_seats_calculation`: Verificar que `Trip.available_seats` descuenta correctamente reservas pagadas de la capacidad del vehiculo
- `test_cannot_reserve_own_trip`: Verificar que `Reservation` con `passenger == trip.driver` es rechazada
- `test_chat_room_creation`: Verificar que ChatRoom se crea con el trip, passenger y driver correctos

### Integration Tests (6 items)
- `test_register_and_login_flow`: Registro con rol → login → verificacion de acceso a vistas segun rol
- `test_password_reset_flow`: Olvide contrasena → recibir enlace en consola → establecer nueva contrasena → login exitoso
- `test_trip_search_filters`: Crear viajes con distintos origenes/destinos/fechas → buscar con filtros → verificar resultados correctos y exclusion de viajes pasados/llenos
- `test_paypal_create_order`: Crear reserva → verificar que se genera `paypal_order_id` → verificar que PayPal retorna link de aprobacion (usando sandbox)
- `test_paypal_capture_order_updates_reservation`: Simular retorno de PayPal con token → capturar orden → verificar `payment_status = "paid"` y `available_seats` reducido
- `test_cancel_trip_with_refund`: Crear viaje con reservas pagadas → cancelar viaje → verificar que PayPal reembolsa y `payment_status` pasa a "refunded"

### E2E/UI Tests (4 items)
- `test_passenger_search_and_reserve`: Login como pasajero → buscar viaje por origen → ver detalle → iniciar reserva → redirigido a PayPal Sandbox → pago exitoso → confirmacion
- `test_driver_publish_trip_flow`: Login como conductor → registrar vehiculo → publicar viaje → ver viaje en "mis viajes"
- `test_chat_websocket_flow`: Login como pasajero → iniciar chat con conductor → enviar mensaje → verificar que aparece en tiempo real en sesion del conductor → verificar historial al reconectar
- `test_driver_cancel_trip`: Login como conductor → cancelar viaje con reservas → verificar que viaje aparece como cancelado → verificar notificacion a pasajeros

### Performance/Load (3 items)
- `test_concurrent_reservation_race_condition`: Dos usuarios intentan reservar el ultimo asiento simultaneamente → verificar que solo uno obtiene la reserva
- `test_search_with_many_trips`: Crear 1000 viajes → verificar que la busqueda con filtros responde en < 500ms
- `test_chat_message_persistence_under_load`: Enviar 100 mensajes rapidos via WebSocket → verificar que todos se persisten en BD en orden

## Security Considerations

- **Autenticacion**: Django `AuthenticationMiddleware` + sesiones. Passwords hasheados con PBKDF2 (default Django).
- **Autorizacion**: `LoginRequiredMixin` en todas las vistas protegidas. `UserPassesTestMixin` para restringir acceso por rol (ej: solo conductores acceden a vehicles/).
- **WebSocket auth**: `AuthMiddlewareStack` verifica la sesion de Django en cada conexion WebSocket. Usuarios anonimos son rechazados con `close()`.
- **PayPal API**: Credenciales (`PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET`) se leen de variables de entorno. Access token OAuth2 se renueva automaticamente. Comunicacion server-to-server con `api-m.sandbox.paypal.com`.
- **Proteccion CSRF**: Activada por defecto en todas las vistas POST via Django middleware. PayPal retorna al usuario via GET (return URL), no necesita CSRF exemption.
- **SQL Injection**: Django ORM parametriza todas las queries automaticamente.
- **XSS**: Django templates escapan HTML por defecto (`{{ variable }}`). El contenido del chat se escapa automaticamente.
- **Secretos**: `SECRET_KEY`, `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` se leen de variables de entorno, nunca hardcodeados.
- **Email en desarrollo**: `EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'` imprime los enlaces de restablecimiento en la consola. Sin servidor SMTP, sin envio real de correos. Ideal para desarrollo y testing local.
