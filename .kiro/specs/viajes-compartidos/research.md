# Research & Design Decisions — Orizon Routes

## Summary
- **Feature**: viajes-compartidos
- **Discovery Scope**: New Feature (greenfield)
- **Key Findings**:
  - Django 6.0 es la version estable actual con soporte para Channels 4.3.2
  - Cuatro apps Django (`users`, `vehicles`, `trips`, `chat`) ofrecen la separacion justa sin sobreingenieria
  - PayPal REST API v2 (`/v2/checkout/orders`) ofrece un flujo redirect + capture sin necesidad de webhooks, ideal para localhost
  - PayPal Sandbox funciona sin HTTPS, con cuentas de prueba (saldo ficticio ilimitado) y sin documentos legales
  - El SDK oficial de PayPal para Python esta deprecated; se usa `requests` directamente (3 endpoints, ~100 lineas)
  - Django Channels usa InMemoryChannelLayer en desarrollo y Redis en produccion
  - El custom user model debe crearse ANTES del primer migrate

## Research Log

### Estructura de proyecto Django multi-app
- **Context**: Definir la estructura de directorios y convenciones para un monolito con 4 apps
- **Sources Consulted**: Django 6.0 docs, django-admin startproject/startapp
- **Findings**:
  - Templates por app con namespacing (`templates/<app>/`) + templates globales en `templates/`
  - Static files: `STATICFILES_DIRS` para global, per-app via `AppDirectoriesFinder`
  - ForeignKeys entre apps se resuelven con string references (`"vehicles.Vehicle"`) o `settings.AUTH_USER_MODEL`
  - URL routing: project-level `include()` delegando a app-level `urls.py` con `app_name`
- **Implications**: El diseño sigue la convencion estandar de Django sin patrones exoticos

### Django Channels 4.x + Auth + Persistencia
- **Context**: Chat en tiempo real conductor-pasajero via WebSockets
- **Sources Consulted**: Channels 4.3.2 docs, ASGI spec
- **Findings**:
  - `ProtocolTypeRouter` enruta HTTP a Django y WebSocket a Channels
  - `AuthMiddlewareStack` inyecta el usuario autenticado en `self.scope["user"]`
  - `WebsocketConsumer` sincrono permite persistir mensajes a BD directamente en `receive()`
  - Channel layer default: InMemoryChannelLayer (dev), RedisChannelLayer (prod)
  - Para chat 1-a-1 el room group name se deriva de IDs de usuarios ordenados
- **Implications**: No se necesita Redis para desarrollo; la migracion a Redis es trivial cambiando settings

### PayPal REST API v2 + Sandbox
- **Context**: Pasarela de pago en modo test para proyecto universitario en Ecuador
- **Sources Consulted**: PayPal Developer Docs, PayPal Orders API v2 reference, sandbox.paypal.com
- **Findings**:
  - Cuenta developer en `developer.paypal.com` sin documentos ni verificacion de identidad
  - Cuentas sandbox automaticas: comprador (personal) + vendedor (business) con datos ficticios y saldo ilimitado
  - Flujo: `POST /v2/checkout/orders` → redirigir a `sandbox.paypal.com/checkoutnow?token=ID` → usuario paga → PayPal retorna a `return_url` → `POST /v2/checkout/orders/{id}/capture`
  - Sin necesidad de webhooks: la captura al retornar confirma el pago; si ya esta capturado, devuelve 200 idempotente
  - Reembolso: `POST /v2/payments/captures/{capture_id}/refund` con body vacio para reembolso total
  - Autenticacion: OAuth2 client credentials → access token (1 llamada extra antes de cada operacion)
  - SDK oficial Python deprecated; se usa `requests` directamente (~100 lineas, mas mantenible)
  - Funciona 100% en localhost sin HTTPS
- **Implications**: Mas simple que Stripe al no requerir webhooks ni Stripe CLI. Solo `requests` como dependencia extra.

## Architecture Pattern Evaluation

| Option | Description | Strengths | Risks / Limitations | Notes |
|--------|-------------|-----------|---------------------|-------|
| Django MVT Monolith | 4 apps dentro de un solo proyecto Django con SSR | Simple, toda la logica en un proceso, sin APIs REST innecesarias | Acoplamiento en BD compartida; escalado horizontal limitado | Seleccionado: cumple el requisito de monolito SSR |
| Django + DRF + Frontend separado | API REST con Django y frontend SPA | Separacion clara front/back, reutilizable para mobile | Complejidad extra, viola el requisito de SSR y templates Django | Rechazado: el usuario pide explicitamente SSR |
| Microservicios | Servicios independientes por dominio | Escalabilidad, despliegue independiente | Complejidad operativa desproporcionada para MVP universitario | Rechazado: sobreingenieria |

## Design Decisions

### Decision: Cuatro apps Django en lugar de una o siete
- **Context**: Separacion logica del codigo sin romper el modelo monolito
- **Alternatives Considered**:
  1. Una sola app — todo en un `models.py` de 500 lineas
  2. Siete apps — una por cada entidad (users, vehicles, trips, reservations, payments, search, chat)
- **Selected Approach**: 4 apps: `users`, `vehicles`, `trips` (incluye reservas y pagos), `chat`
- **Rationale**: Agrupa lo acoplado (reservas y pagos dependen de viajes), separa lo independiente (auth, vehiculos, chat). Las ForeignKeys entre apps son naturales en Django.
- **Trade-offs**: `trips` es la app mas grande, pero forzar una separacion trips/reservations introduciria imports circulares y complejidad sin beneficio

### Decision: PayPal REST API v2 con `requests` en lugar de SDK oficial
- **Context**: Procesar pagos de pasajeros en modo test desde Ecuador
- **Alternatives Considered**:
  1. PayPal SDK oficial (`paypalrestsdk` o `paypal-checkout-serversdk`) — ambos deprecated
  2. Stripe en modo test — funciona en localhost pero Ecuador no es pais soportado
  3. PayPal REST API v2 con `requests` — integracion directa sin SDK
- **Selected Approach**: PayPal REST API v2 con `requests`
- **Rationale**: PayPal Sandbox esta disponible oficialmente en Ecuador sin restricciones. La API son solo 3 endpoints (crear orden, capturar, reembolsar) + OAuth. `requests` es mas simple y mantenible que un SDK deprecated. El flujo redirect + capture no requiere webhooks, lo cual elimina complejidad.
- **Trade-offs**: Implementacion manual de OAuth (1 llamada extra), ~100 lineas de codigo vs ~15 del SDK de Stripe. Diferencia minima.

### Decision: OSRM Demo Server para calculo de distancias y tiempos
- **Context**: Obtener distancia en km y tiempo estimado de viaje entre origen y destino dentro de Ecuador
- **Alternatives Considered**:
  1. Google Distance Matrix — no gratuito mas alla del credito inicial de $200
  2. OpenRouteService — 2000 req/dia gratis, requiere API key
  3. GraphHopper — 500 req/dia gratis, requiere API key
  4. OSRM Demo Server — ilimitado, sin API key, dataset mundial
  5. Haversine — solo distancia en linea recta, error 20-50% en terreno montanoso
  6. Self-hosted OSRM con Docker — requiere descargar y procesar datos de Ecuador (~113MB, ~30min)
- **Selected Approach**: OSRM Demo Server (`router.project-osrm.org`)
- **Rationale**: Completamente gratuito, sin registro ni API key, sin limite de requests para uso razonable. Cubre todo Ecuador. Implementado con `requests` + `lru_cache` (500 entradas) para no repetir llamadas identicas. Las 24 capitales de provincia tienen coordenadas predefinidas.
- **Trade-offs**: Dependencia de conexion a internet y disponibilidad del servidor demo. Para produccion se recomendaria self-hosted.

### Decision: Dropdowns para origen/destino en lugar de texto libre
- **Context**: Facilitar la entrada de datos y garantizar que existan coordenadas para el calculo OSRM
- **Alternatives Considered**:
  1. Texto libre con autocompletado — requiere JS adicional, mas complejo
  2. Dropdown con 24 ciudades — simple, SSR, compatible con OSRM
- **Selected Approach**: Dropdown `<select>` con las 24 capitales de provincia del Ecuador
- **Rationale**: Sin dependencias JS extra, compatible con SSR, garantiza que siempre haya coordenadas. Las opciones se cargan desde `ecuador_locations.py`.

### Decision: Paginacion offset-based con Django Paginator
- **Context**: Mostrar listados de viajes (busqueda del pasajero, historial del conductor) sin sobrecargar la pagina
- **Selected Approach**: `django.core.paginator.Paginator` con 9 items por pagina
- **Rationale**: Nativo de Django, sin dependencias extra, simple para monolito SSR. Navegacion con enlaces Anterior/Siguiente + rango de paginas.

### Decision: Return URL + Capture en lugar de Webhooks
- **Context**: Confirmacion de pago tras redireccion a PayPal
- **Alternatives Considered**:
  1. Webhooks — PayPal notifica a la app cuando el pago se completa
  2. Return URL + Capture — cuando el usuario vuelve, la app captura la orden via API
- **Selected Approach**: Return URL + Capture
- **Rationale**: Los webhooks requieren un endpoint publico accesible desde internet y configuracion adicional. PayPal no exige HTTPS en sandbox, asi que redirect + capture funciona en localhost. La captura es idempotente: si ya fue capturada, devuelve 200.
- **Trade-offs**: Si el usuario cierra el navegador antes de volver de PayPal, la reserva queda pendiente. Mitigacion: la orden de PayPal expira en 72h; el pasajero puede reintentar reservar.

### Decision: InMemoryChannelLayer para desarrollo
- **Context**: Comunicacion WebSocket sin infraestructura adicional
- **Alternatives Considered**:
  1. Redis — requiere servidor Redis corriendo
  2. InMemory — funciona sin dependencias externas
- **Selected Approach**: InMemoryChannelLayer
- **Rationale**: Para desarrollo y MVP universitario es suficiente. La migracion a Redis es un cambio de una linea en settings.
- **Follow-up**: Cambiar a Redis si se despliega en produccion con multiples procesos

## Risks & Mitigations
- **Concurrencia de reservas**: Dos pasajeros podrian reservar el ultimo asiento simultaneamente. Mitigacion: usar `select_for_update()` en la vista de checkout para bloquear la fila del viaje durante la reserva.
- **SQLite + Channels**: SQLite no soporta escrituras concurrentes. Con InMemoryChannelLayer y pocos usuarios simultaneos no es problema. Si escala, migrar a PostgreSQL.
- **Usuario no retorna de PayPal**: Si el usuario cierra el navegador antes de volver a la app, la reserva queda en estado pendiente y el asiento bloqueado. Mitigacion: la orden PayPal expira en 72h; si el usuario reintenta, la vista verifica si ya tiene una reserva pendiente para ese viaje y la reutiliza o la cancela.
- **PayPal en modo Sandbox**: Las cuentas de prueba y tarjetas ficticias tienen comportamientos predecibles. No hay riesgo de cobros reales.

## References
- [Django 6.0 Documentation](https://docs.djangoproject.com/en/6.0/) — referencia principal
- [Django Channels 4.3.2](https://channels.readthedocs.io/en/stable/) — WebSocket + ASGI
- [PayPal Orders API v2](https://developer.paypal.com/docs/api/orders/v2/) — flujo de pago redirect + capture
- [PayPal Sandbox Testing](https://developer.paypal.com/tools/sandbox/) — cuentas y tarjetas de prueba
- [PayPal Refunds API](https://developer.paypal.com/docs/api/payments/v2/) — reembolsos
