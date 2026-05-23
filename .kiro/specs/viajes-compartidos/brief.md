# Brief: viajes-compartidos — Orizon Routes

## Problema
Los transportistas no tienen una plataforma centralizada para publicar sus viajes y llenar los asientos vacíos de sus vehículos. Los pasajeros no tienen un lugar donde buscar y comparar viajes que se ajusten a su ruta y presupuesto. Ambos necesitan un intermediario que facilite la conexión y la comunicación.

## Estado Actual
Proyecto greenfield. No existe código, infraestructura ni base de datos.

## Resultado Deseado
Una aplicación web monolítica con server-side rendering donde:
- Los conductores puedan registrar su vehículo, publicar viajes (origen, destino, capacidad, precio por asiento) y chatear con pasajeros interesados.
- Los pasajeros puedan buscar viajes por origen/destino, ver disponibilidad y precio, y comunicarse con el conductor.
- El pago del pasaje se gestione a través de una pasarela de pago (PayPal Sandbox).
- La comunicación en tiempo real entre conductor y pasajero funcione vía WebSockets.

## Enfoque
**Django SSR Puro + Django Channels.** Aplicación monolítica con Django templates para todo el server-side rendering, Django Channels con WebSockets para el chat en tiempo real, PayPal REST API para pagos (modo Sandbox), y SQLite como base de datos inicial. Sin dependencias JS pesadas; el único JavaScript necesario será el del WebSocket para el chat. La app se llama **Orizon Routes**.

## Alcance

### Incluye
- Registro e inicio de sesión de usuarios (conductores y pasajeros)
- Registro de vehículos por parte del conductor (marca, modelo, capacidad total de asientos)
- Publicación de viajes (origen, destino, fecha/hora, precio por asiento, asientos disponibles)
- Búsqueda y listado de viajes para pasajeros (filtro por origen/destino)
- Chat en tiempo real conductor-pasajero (WebSockets vía Django Channels)
- Pasarela de pago con PayPal Sandbox (pago por asiento)
- Interfaz completamente server-side con Django templates

### Excluye
- Aplicación mobile nativa
- Geolocalización / mapas interactivos
- Sistema de calificaciones y reseñas de usuarios
- Panel administrativo avanzado (Django admin básico es suficiente)
- Notificaciones push / email
- Soporte para múltiples paradas intermedias en una ruta
- Verificación de identidad de conductores

## Candidatos a Límites
- **Módulo de usuarios**: registro, login, roles (conductor/pasajero)
- **Módulo de viajes**: CRUD de viajes, búsqueda, disponibilidad
- **Módulo de vehículos**: registro de vehículos del conductor
- **Módulo de chat**: comunicación en tiempo real conductor-pasajero
- **Módulo de pagos**: integración con PayPal, reserva y pago de asientos

## Fuera de Límite
- Panel admin personalizado — usar Django admin built-in
- Gestión de reclamos o disputas
- Soporte multi-idioma
- API REST pública

## Dependencias

### Upstream
- Ninguna. Proyecto greenfield.

### Downstream
- Posible futura app mobile (consumiría las vistas/API que se expongan)
- Posible sistema de notificaciones por email
- Posible dashboard de analytics para conductores

## Puntos de Contacto con Specs Existentes
- **Extiende**: Ninguna (no hay specs existentes)
- **Adyacente**: Ninguna

## Restricciones
- **Stack obligatorio**: Django + Django Channels + Django Templates (SSR) + SQLite + PayPal Sandbox
- **Arquitectura**: Monolito (lógica de negocio, persistencia y presentación en un solo proyecto)
- **Routing**: Server-side, nada de SPA ni routing en el cliente
- **Pasarela de pago**: PayPal Sandbox (sin costo, solo para demostración)
- **Tiempo real**: Debe usar Django Channels, no soluciones externas
- **Idioma**: Interfaz y documentación en español
