# Requirements Document — Orizon Routes

## Introduction
Plataforma web monolítica que conecta transportistas y pasajeros. Los conductores registran sus vehículos y publican viajes con origen, destino, fecha, hora y precio por asiento. Los pasajeros buscan viajes según su ruta, se comunican con el conductor mediante chat en tiempo real y pagan su pasaje a traves de PayPal Sandbox.

## Boundary Context
- **In scope**: registro de usuarios con rol unico (conductor o pasajero), gestion de vehiculos exclusiva para conductores, publicacion y cancelacion de viajes con validacion de traslape de horarios, busqueda de viajes por origen o destino con combobox predictivo y ordenamiento, calculo de distancia (km) y duracion (min) de rutas via OSRM, reserva y pago de asientos con PayPal (multiples asientos por transaccion), codigo unico de reserva, historial de reservas pagadas del pasajero con paginacion, lista de pasajeros por viaje para el conductor, chat en tiempo real conductor-pasajero, reembolso automatico al cancelar un viaje, paginacion en listados de busqueda e historial, plantillas SSR con diseno responsivo.
- **Out of scope**: calificaciones y resenas, geolocalizacion y mapas, app mobile, rutas con paradas intermedias, verificacion de identidad, cancelacion de reserva por parte del pasajero, notificaciones por email o push, panel administrativo personalizado.
- **Adjacent expectations**: la plataforma depende de PayPal Sandbox como pasarela de pago externa. El pago se confirma mediante la captura de la orden al retornar a la plataforma (sin necesidad de webhooks). El chat en tiempo real requiere que ambas partes mantengan una conexion activa para recibir mensajes instantaneos; los mensajes enviados mientras un usuario esta desconectado se persisten y se entregan al reconectar.

## Requirements

### Requirement 1: Registro y autenticacion de usuarios
**Objective:** As a usuario nuevo, I want registrarme en la plataforma eligiendo un rol (conductor o pasajero), so that pueda acceder a las funcionalidades correspondientes a mi perfil.

#### Acceptance Criteria
1. When un usuario completa el formulario de registro con nombre, correo electronico, contrasena y rol, la plataforma shall crear la cuenta y redirigir al dashboard segun el rol elegido.
2. If el correo electronico ingresado ya esta registrado, la plataforma shall mostrar un mensaje de error y no crear la cuenta duplicada.
3. When un usuario registrado ingresa sus credenciales correctas, la plataforma shall iniciar sesion y redirigir al dashboard correspondiente a su rol.
4. If las credenciales son incorrectas, la plataforma shall mostrar un mensaje de error y permanecer en la pagina de inicio de sesion.
5. When un usuario cierra sesion, la plataforma shall terminar la sesion y redirigir a la pagina de inicio de sesion.
6. While un usuario tiene una sesion activa, la plataforma shall mostrar unicamente las funcionalidades correspondientes a su rol (conductor o pasajero).
7. The plataforma shall no permitir que un usuario cambie su rol despues del registro.
8. When un usuario solicita restablecer su contrasena ingresando su correo electronico, la plataforma shall enviar un enlace de restablecimiento a ese correo y mostrar una confirmacion de envio.
9. When un usuario accede al enlace de restablecimiento, la plataforma shall permitirle ingresar una nueva contrasena y confirmar el cambio.
10. If el enlace de restablecimiento es invalido o ha expirado, la plataforma shall mostrar un mensaje de error y no permitir el cambio de contrasena.

### Requirement 2: Gestion de vehiculos
**Objective:** As a conductor, I want registrar mis vehiculos con marca, modelo y capacidad total de asientos, so that pueda asociarlos a los viajes que publique.

#### Acceptance Criteria
1. When un conductor accede a la seccion de vehiculos, la plataforma shall mostrar el listado de sus vehiculos registrados.
2. When un conductor registra un vehiculo con marca, modelo y capacidad de asientos, la plataforma shall guardarlo y asociarlo a su cuenta.
3. If el conductor ingresa una capacidad de asientos menor a 1, la plataforma shall mostrar un mensaje de error y no guardar el vehiculo.
4. When un conductor edita los datos de un vehiculo existente, la plataforma shall actualizar la informacion y reflejar los cambios.
5. When un conductor elimina un vehiculo sin viajes activos asociados, la plataforma shall eliminarlo del sistema.
6. If un conductor intenta eliminar un vehiculo que tiene viajes activos con reservas, la plataforma shall mostrar un mensaje de error y no eliminarlo.
7. While un usuario tiene rol de pasajero, la plataforma shall no permitir el acceso a la seccion de gestion de vehiculos.

### Requirement 3: Publicacion y gestion de viajes
**Objective:** As a conductor, I want publicar viajes con origen, destino, fecha, hora, precio por asiento y vehiculo asignado, so that los pasajeros puedan encontrarlos y reservar.

#### Acceptance Criteria
1. When un conductor publica un viaje con origen, destino, fecha, hora, precio por asiento y vehiculo, la plataforma shall crear el viaje con los asientos disponibles igual a la capacidad del vehiculo seleccionado.
2. If el conductor no tiene vehiculos registrados, la plataforma shall no permitir la publicacion del viaje y redirigir al registro de vehiculo.
3. If la fecha y hora de salida ingresada es anterior a la fecha y hora actual, la plataforma shall mostrar un mensaje de error y no crear el viaje.
4. When un conductor edita un viaje que no tiene reservas, la plataforma shall actualizar los datos del viaje.
5. If un conductor intenta editar un viaje que ya tiene reservas confirmadas, la plataforma shall mostrar un mensaje de error y no permitir la edicion.
6. When un conductor cancela un viaje, la plataforma shall marcar el viaje como cancelado, liberar los asientos reservados y notificar a los pasajeros afectados en la plataforma.
7. When un viaje es cancelado, la plataforma shall iniciar el proceso de reembolso a traves de PayPal para todos los pasajeros que pagaron.
8. While la fecha y hora de salida de un viaje ya paso, la plataforma shall ocultarlo de los resultados de busqueda para pasajeros.
9. When un conductor consulta su listado de viajes, la plataforma shall mostrar todos sus viajes con su estado actual (activo, cancelado, finalizado) con paginacion y tabs por estado.
10. When un conductor publica un viaje, la plataforma shall calcular automaticamente la distancia en km y la duracion en minutos de la ruta usando OSRM.
11. If el horario del nuevo viaje se superpone con otro viaje activo del mismo vehiculo, la plataforma shall mostrar un mensaje de error y no crear el viaje.
12. When un conductor consulta el detalle de un viaje, la plataforma shall mostrar la hora estimada de llegada calculada como fecha de salida mas la duracion.

### Requirement 4: Busqueda y visualizacion de viajes
**Objective:** As a pasajero, I want buscar viajes con un buscador predictivo que sugiera ciudades mientras escribo, filtrar por origen o destino, ordenar por precio o fecha, y ver los resultados con paginacion, so that encuentre opciones que se ajusten a mi ruta y presupuesto.

#### Acceptance Criteria
1. When un pasajero ingresa un origen y un destino en el buscador, la plataforma shall mostrar los viajes que coinciden con ambos criterios usando busqueda parcial (icontains).
2. When un pasajero ingresa solo el origen, la plataforma shall mostrar los viajes cuyo origen coincide, sin exigir el campo destino.
3. When un pasajero ingresa solo el destino, la plataforma shall mostrar los viajes cuyo destino coincide, sin exigir el campo origen.
4. The plataforma shall mostrar en los resultados unicamente viajes con fecha de salida futura y al menos un asiento disponible.
5. When un pasajero selecciona un viaje del listado, la plataforma shall mostrar el detalle completo: origen, destino, fecha, hora, hora estimada de llegada, precio por asiento, distancia en km, duracion en minutos, asientos disponibles, nombre del conductor e informacion del vehiculo.
6. If no existen viajes que coincidan con los criterios de busqueda, la plataforma shall mostrar un mensaje indicando que no se encontraron resultados.
7. The plataforma shall mostrar los resultados de busqueda con paginacion de 9 viajes por pagina.
8. When un pasajero selecciona un criterio de ordenamiento, la plataforma shall ordenar los viajes por fecha, precio (ascendente o descendente) o distancia.
9. The plataforma shall mostrar un combobox predictivo (datalist HTML5) con todas las ciudades, terminales y zonas turisticas disponibles al escribir en los campos de origen y destino.
10. When un pasajero autenticado accede a la pagina de busqueda, la plataforma shall mostrar inmediatamente todos los viajes disponibles sin necesidad de aplicar filtros.

### Requirement 5: Reserva y pago de asientos
**Objective:** As a pasajero, I want seleccionar la cantidad de asientos a reservar y pagar mediante PayPal en una sola transaccion, recibiendo un codigo unico de reserva, so that pueda asegurar mi lugar y el de mis acompanantes.

#### Acceptance Criteria
1. When un pasajero selecciona la cantidad de asientos y presiona reservar, la plataforma shall redirigir al flujo de pago de PayPal por el monto total (precio × cantidad).
2. When el pago en PayPal se completa exitosamente, la plataforma shall descontar la cantidad de asientos reservados y registrar la reserva con un codigo unico (reservation_code).
3. If el pago en PayPal falla o es cancelado por el usuario, la plataforma shall no modificar los asientos disponibles y mostrar un mensaje informando que el pago no se completo.
4. If la cantidad solicitada supera los asientos disponibles, la plataforma shall mostrar un mensaje indicando cuantos asientos hay disponibles y bloquear la reserva.
5. The plataforma shall no permitir que un conductor reserve un asiento en su propio viaje.
6. The plataforma shall no permitir que un pasajero cancele su reserva una vez confirmado el pago.
7. When la reserva se completa exitosamente, la plataforma shall mostrar una pagina de confirmacion con el codigo de reserva, cantidad de asientos, detalles del viaje y monto total pagado.
8. When un pasajero accede a la seccion Mis Reservas, la plataforma shall mostrar todos los viajes que ha pagado, tanto pasados como futuros, con paginacion de 9 por pagina.
9. When un conductor accede al detalle de uno de sus viajes, la plataforma shall mostrar la lista de pasajeros registrados con su codigo de reserva, nombre, email, cantidad de asientos, estado de pago y fecha de reserva.

### Requirement 6: Chat en tiempo real
**Objective:** As a pasajero, I want comunicarme con el conductor a traves de un chat en tiempo real, so that pueda resolver dudas sobre el viaje antes de reservar o despues de haber reservado.

#### Acceptance Criteria
1. When un pasajero accede al detalle de un viaje, la plataforma shall mostrar un boton para iniciar una conversacion con el conductor de ese viaje.
2. When el pasajero inicia la conversacion, la plataforma shall crear una sala de chat exclusiva entre ese pasajero y el conductor para ese viaje especifico.
3. When un participante envia un mensaje en el chat, la plataforma shall entregarlo al destinatario en tiempo real si esta conectado.
4. While un participante no esta conectado, la plataforma shall persistir los mensajes recibidos y mostrarlos completos cuando el usuario acceda nuevamente al chat.
5. When un usuario accede a un chat existente, la plataforma shall mostrar el historial completo de mensajes ordenados del mas antiguo al mas reciente.
6. The plataforma shall mostrar cada mensaje con el nombre del remitente y la hora de envio.
7. The plataforma shall no permitir que usuarios que no son participantes de la conversacion accedan al chat.
