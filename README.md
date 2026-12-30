# SalsaDS + Wi-Fi + Slot-2 (GBA)

Proyecto experimental de integración para **SalsaDS en PlayStation 3**. Reúne tres líneas de trabajo: emulación de cartucho GBA en Slot-2, un punto de acceso Wi-Fi (SoftAP) para los juegos DS y una ruta de red propia de la aplicación para descargas HTTPS.

> **Estado general (29 de diciembre de 2026):** el PKG combinado con servidor DHCPv4 experimental v2.1 se compiló correctamente en GitHub Actions Run #30 (52627409238). DHCP v2.1 aplica broadcast BOOTP, añade contadores de entrega RX diferenciados y usa un nombre de log único por Run ID. **La prueba física con DHCP v2.1 (log `dhcpv2-52627409238.log`) ya confirmó 4 Discover reconocidos y 4 Offer construidos e insertados en la ruta RX sin descartes; todavía no aparece Request, por lo que la DS no ha completado Discover→Offer→Request→ACK.** El código ahora procesa DHCP Discover/Request y construye Offer/ACK/NAK; **todavía no hay prueba en consola de que la DS reciba la respuesta ni de que complete la asignación IP**. La evidencia física previa con Pokémon SoulSilver confirma balizas, autenticación/asociación observadas y solicitudes DHCP Discover recibidas por el SoftAP. La persistencia de MAC está comprobada. Slot-2 está integrado en el build, pero su compatibilidad funcional con juegos DS aún requiere pruebas específicas.

## Estado por componente

| Componente | Implementado / observado | Pendiente |
|---|---|---|
| Slot-2 GBA | Parche integrado; ROM de solo lectura y selector de ROM | Validar detección/lectura en juegos DS; SRAM/Flash/EEPROM, guardado GBA y RTC |
| Wi-Fi SoftAP | Balizas; autenticación/asociación observadas en PS3; cliente SoulSilver envía DHCP Discover; servidor DHCPv4 compila y genera Offer/ACK/NAK | Validar recepción real Offer/Request/ACK en DS; después DNS/Internet |
| Firmware DS persistente | MAC generada y persistida; firmware propio | Auditar recuperación ante corrupción y validar otros campos |
| HTTPS de la aplicación | Descarga HTTPS desde PS3: HTTP 200, 326.655 bytes | Corregir/verificar fuente de entropía TLS; ruta independiente del Wi-Fi DS |
| Compilación | GitHub Actions #12: build y publicación de PKG correctos | Validación funcional de cada componente en hardware |

## 1. Slot-2 (cartucho GBA)

El parche `salsads-slot2-fase1.patch` integra una primera implementación de Slot-2:

- Mapeo de ROM en `0x08000000–0x09FFFFFF`.
- Lecturas de ROM GBA little-endian adaptadas al PowerPC big-endian de PS3.
- Selector opcional de ROM `.gba` desde `/dev_hdd0/ROMS`.
- Opción **Ninguno** para iniciar el juego DS sin cartucho GBA.
- Límite de ROM: 32 MiB.
- Pruebas unitarias básicas para lectura, ranura vacía y propiedad del bus mediante EXMEMCNT.

**Limitaciones actuales:** no incluye memoria de guardado GBA (SRAM, Flash o EEPROM), persistencia de partidas del cartucho, RTC ni periféricos especiales. La compilación no sustituye una prueba de detección/lectura de Slot-2 en una PS3 física.

## 2. Wi-Fi DS: SoftAP

El desarrollo Wi-Fi incluye balizas, respuestas de búsqueda, autenticación abierta y asociación. El workflow combinado aplica Slot-2 primero y Wi-Fi paso 2 después. El paso 1 de balizas ya está incorporado en el desarrollo del paso 2: **no aplicar manualmente el parche del paso 1 además del paso 2**.

También se integra la corrección de secuencia 802.11 del SoftAP.

### Evidencia confirmada en PS3

En la prueba con Pokémon SoulSilver registrada en el `nucleo.log` subido a la rama principal:

- MAC de consola: `00:09:bf:66:14:e8` (el log indica que estaba guardada).
- 399 balizas emitidas.
- 2 autenticaciones y 2 asociaciones registradas.
- 8 tramas de datos recibidas.
- 2 tramas clasificadas como otras.
- 4 respuestas del SoftAP.
- 0 tramas descartadas.
- El juego salió mediante SELECT + START tras 7357 cuadros DS.

Esto supera la mera detección visual del SoftAP: el registro de la prueba muestra que SoulSilver envía tráfico DHCP a través de la interfaz Wi-Fi emulada.

### Resultado del diagnóstico DHCP v1

El parche `salsads-wifi-dhcp-diagnostico-v1.patch` registra metadatos de hasta ocho tramas de datos: Frame Control, longitud, secuencia, cabecera 802.11, EtherType, protocolo IP, puertos UDP, tipo DHCP (opción 53) y XID. No vuelca el payload completo.

Las ocho entradas registradas en esta prueba fueron:

| Trama | FC | Longitud | EtherType | IP | UDP | DHCP | XID |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | ece7a37f |
| 1 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | 9563511a |
| 2 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | ae802779 |
| 3 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | 8d83cd05 |
| 4 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | 1345cf79 |
| 5 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | 31729209 |
| 6 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | 11fcfbce |
| 7 | 0108 | 360 | 0800 | 17 | 68→67 | Discover (1) | cde1ad14 |

Interpretación:

- `eth=0800`: IPv4.
- `ip=17`: UDP.
- `udp=68>67`: cliente DHCP hacia servidor DHCP.
- `dhcp=1`: DHCP Discover.
- Los ocho XID son distintos; no son ocho mensajes con el mismo identificador de transacción.
- No aparece ninguna trama `67>68`, DHCP Offer (2), Request (3), ACK (5) ni NAK (6).

**Conclusión de la prueba anterior:** el cliente DS genera solicitudes DHCP Discover y el SoftAP las recibe y reconoce. Ese diagnóstico motivó el servidor DHCPv4 incorporado en la versión actual. Todavía no hay prueba física de que la DS haya recibido un Offer o una IP.

### Hallazgo importante en el código actual

El servidor DHCPv4 experimental se añadió mediante `SalsaDS-WiFi-DHCP-Server-v1.patch`, aplicado por `SalsaDS-WiFi-DHCP-Server-v1-apply.py` después de los parches de RX, secuencia y diagnóstico. `ap_input()` ya no descarta sin inspección las tramas de datos: intenta reconocer solicitudes DHCP cliente→servidor y prepara una respuesta pendiente.

Parámetros de la implementación v1:

- Servidor y gateway: `192.168.0.1`.
- Dirección ofrecida: `192.168.0.2/24`.
- Lease: 86400 segundos.
- Mensajes contemplados: Discover→Offer; Request→ACK, o NAK si la dirección solicitada no coincide con la asignación fija.
- Se construyen cabeceras 802.11 FromDS, LLC/SNAP, IPv4, UDP y BOOTP/DHCP; se calculan checksums IPv4 y UDP.
- El log agrega `wifi: DHCP rx=... offer=... ack=... nak=... malformed=...`.

**Límites de esta versión:** no ofrece DNS, NAT ni salida a Internet; no equivale a conectividad WFC. Tampoco hay todavía pruebas unitarias específicas del parser/checksums ni prueba física de la respuesta en DS. La siguiente validación debe observar Discover→Offer→Request→ACK en el log y comprobar el resultado dentro del juego. Si `offer` aumenta pero no aparece `ack`, hay que investigar la recepción/aceptación de la respuesta por el hardware emulado y la DS.

## 3. Firmware y persistencia

La aplicación utiliza un firmware propio en:

```
/dev_hdd0/salsads/firmware.dat
```

Se mantiene una copia anterior en `firmware.dat.bak`. La MAC se genera en el primer arranque y se conserva entre ejecuciones. También se guardan la configuración WFC y datos de usuario de los juegos. No se utiliza firmware de una consola Nintendo.

La persistencia de la MAC está confirmada en PS3. La recuperación automática desde el archivo `.bak` cuando el archivo principal está corrupto todavía debe auditarse y probarse específicamente.

## 4. HTTPS de la aplicación (ruta independiente)

El parche `salsads-red.patch` añade una ruta HTTPS de la propia aplicación usando libcurl y PolarSSL para PPU. El workflow construye esas bibliotecas y genera un bundle de certificados CA.

En una prueba anterior se descargó desde la PS3 una imagen de portada con HTTP 200 y 326.655 bytes. Esa conexión utiliza la conectividad de red de la PS3; **no atraviesa el SoftAP ni demuestra que un juego DS emulado tenga DHCP o Internet**.

El log también muestra `ctr_drbg_init returned (-0x0034)` (fallo de la fuente de entropía) junto con curl 0 y HTTP 200. Ese mensaje requiere investigación y corrección: no se debe desactivar la validación TLS ni sustituir entropía criptográfica por un generador no seguro.

## 5. Compilación en GitHub Actions

Workflow activo: `.github/workflows/build-salsads.yml` — **SalsaDS Slot-2 + Wi-Fi + HTTPS PKG**.

Orden de aplicación:

1. Slot-2: `salsads-slot2-fase1.patch`.
2. Wi-Fi: `salsads-wifi-paso2.patch`.
3. Corrección de secuencia SoftAP.
4. Diagnóstico DHCP: `salsads-wifi-dhcp-diagnostico-v1.patch`.
5. Ruta HTTPS: `salsads-red.patch`.
6. Compilación del PKG de `tests/phase4/nucleo-jit`.

### Última compilación: servidor DHCPv4 v2.1 (Run #30)

- [GitHub Actions Run #30](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52627409238).
- Resultado: **success**, 29 de diciembre de 2026.
- Commit: `dbb8f120cdd59f1f78c1cedfbef16d1741e03c20`.
- Artefacto: `SalsaDS-WiFi-DHCP-Server-v2.1-Paquete-Run-52627409238` (ID `18189384271`).
- ZIP SHA-256: `5743ea440f38fddc19b886f9c2f1f20a3836a378c922dd0aabba134d3be16d51`.
- Incluye PKG estándar y variante GNPDRM, ambos con Title ID `UP0001-SLDS00009`.
- PKG estándar SHA-256: `44f74f135b7ffbc6ace5dbc79b19e230859f55d84e0d58833131ad8c54937c7d`.
- PKG GNPDRM SHA-256: `5b585e702baddc61a97d45242f81a8de47f79369a1bd5687927e6a2f192f3218`.

La compilación confirmó la aplicación de todos los parches, la compilación PPU de `src/core/wifi.c`, el enlace ELF, la generación de PKG y la publicación de los dos archivos. No confirma DHCP funcional en hardware. Los artefactos y logs de cada prueba deben conservar nombres únicos con versión/objetivo y Run ID.

## 6. Corrección de recepción RX v1

Se añadió `salsads-wifi-rx-fix-v1.patch`, aplicado después de Wi-Fi paso 2 y antes de la corrección de secuencia SoftAP y del diagnóstico DHCP.

Cambios incluidos:

- Clasifica el tipo 802.11 usando Frame Control: gestión, beacon, datos y PS-Poll.
- Las tramas de datos normales reciben el campo de clasificación RX `0x0018` (bit 4 más tipo 8), en vez de `0x0010` (gestión).
- Selecciona la dirección BSSID según `ToDS` y `FromDS`: Address 3, Address 1 o Address 2; no inventa un BSSID convencional para WDS de cuatro direcciones.
- Refleja More Fragments y el número de fragmento en los bits correspondientes del descriptor.
- Rechaza tramas demasiado cortas antes de leer campos que no existen.

**Estado de validación:** GitHub Actions Run [#22 / 52569480529](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52569480529) completó correctamente la aplicación de Slot-2, Wi-Fi paso 2, RX fix, secuencia SoftAP, diagnóstico DHCP, servidor DHCPv4 y HTTPS. El código `src/core/wifi.c` compiló para PPU, se enlazó el ELF y se generaron/publicaron ambos PKG. No hay todavía prueba de esta corrección RX ni del servidor DHCP en PS3 con el nuevo paquete.

## 7. Próximos hitos

- [x] Compilar el PKG con diagnóstico DHCP v1.
- [x] Observar en la prueba anterior de SoulSilver solicitudes DHCP Discover recibidas por SoftAP.
- [x] Integrar servidor DHCPv4 v1 y compilar PKG estándar/GNPDRM (Run #22).
- [x] Integrar broadcast BOOTP y diagnóstico diferenciado de entrega RX (DHCP v2).
- [x] Compilar PKG estándar/GNPDRM DHCP v2 (Run #27).
- [x] Compilar DHCP v2.1 con log único por Run ID (Run #30).
- [x] Instalar y probar el PKG DHCP v2.1 en PS3 con Pokémon SoulSilver; 4 Discover y 4 Offer llegan a la ruta RX interna.
- [ ] Diagnosticar por qué SoulSilver no genera DHCP Request después de los Offer; verificar cabecera RX, BSSID, broadcast flag y contenido/dirigido 802.11 del Offer.
- [ ] Confirmar el ciclo `Discover → Offer → Request → ACK` y que el juego obtenga IP; la prueba v2.1 se detiene después de Offer.
- [ ] Confirmar que el juego obtiene IP y avanza más allá del error 52000.
- [ ] Implementar/validar ARP, DNS y la conectividad posterior; DHCP por sí solo no da Internet.

- [ ] Auditar recuperación de `firmware.dat.bak` ante corrupción.
- [ ] Validar Slot-2 en consola con un juego DS que consulte el cartucho GBA.
- [ ] Diseñar SRAM/Flash/EEPROM y persistencia antes de declarar compatibilidad con juegos que guardan en el cartucho GBA.
- [ ] Verificar RTC y periféricos especiales por separado.
- [ ] Corregir la fuente de entropía TLS de PolarSSL en PS3.

## Seguridad y alcance

Es un desarrollo experimental. Mantener copias de PKG y partidas antes de instalar builds nuevos. Distinguir siempre entre pruebas unitarias de PC, compilación de Actions y resultados observados en PS3. No declarar DHCP, Internet DS o compatibilidad Slot-2 basándose únicamente en que el PKG compile o el SoftAP sea visible.

## 8. Entregables DHCPv4 v1 (Run 52569480529; histórico)

- [PKG estándar para PS3](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52569480529/artifacts/18164379848).
- [Variante GNPDRM](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52569480529/artifacts/18164379848) (mismo artefacto ZIP).
- [Parche DHCPv4 v1](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/blob/main/SalsaDS-WiFi-DHCP-Server-v1.patch).
- [Aplicador de parche](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/blob/main/SalsaDS-WiFi-DHCP-Server-v1-apply.py).

Los dos PKG están dentro del artefacto ZIP y tienen nombres distintos que incluyen versión y Run ID. Instalar primero el PKG estándar. Mantener el log de la prueba con el nombre único que genera el proyecto y subirlo al repositorio después de salir del juego.


## 9. DHCPv4 v2: Broadcast BOOTP y entrega RX diferenciada

Se añadió `SalsaDS-WiFi-DHCP-Server-v2-apply.py`, que se ejecuta después del aplicador v1 en el workflow `.github/workflows/build-salsads.yml`.

Cambios preparados:

- Lee el bit Broadcast (bit 15) del campo BOOTP Flags.
- Si el cliente solicita broadcast, construye el Offer/ACK con Address 1 802.11 en `FF:FF:FF:FF:FF:FF` y destino IPv4 `255.255.255.255`.
- Si no solicita broadcast, dirige la trama 802.11 a la MAC del cliente y el destino IPv4 a la dirección ofrecida `192.168.0.2`.
- Los NAK se envían por broadcast.
- Separa respuestas programadas, respuestas que llegan a la ruta de inserción RX, descartes y RX deshabilitado.
- Añade contadores específicos para respuestas DHCP, para no confundir respuestas de gestión (asociación/búsqueda) con Offer/ACK/NAK.

Los contadores `offer`, `ack` y `nak` siguen indicando respuestas DHCP construidas; los nuevos contadores `DHCP reply rx_enqueued/rx_drop/rx_disabled` permiten observar el siguiente tramo. La clasificación como `rx_enqueued` significa que la función de recepción no reportó descarte y avanzó por su ruta de inserción; no demuestra por sí sola que el juego haya aceptado el paquete.

**Estado:** aplicado correctamente y compilado en GitHub Actions Run [#27](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52626344211). El paso DHCP v2 y los pasos posteriores de HTTPS, compilación PPU, generación de PKG y publicación del artefacto terminaron con `success`. Se descargó el ZIP y se verificaron su SHA-256, los dos archivos PKG, su cabecera PKG y el Title ID `UP0001-SLDS00009`. **No está probado todavía en PS3/DS.** El siguiente paso es instalar el PKG estándar v2 y observar los contadores DHCP v2 durante una conexión de SoulSilver.


## 10. Entregables DHCPv4 v2 (Run 52626344211)

- [ZIP de PKG estándar y GNPDRM](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52626344211/artifacts/18189511279).
- PKG estándar: `SalsaDS-WiFi-DHCP-Server-v2-PS3-Run-52626344211.pkg` — SHA-256 `4886e0c64f621c11b1247119727533d4e998c54140a10e417d8f0e23b6d0e504`.
- PKG GNPDRM: `SalsaDS-WiFi-DHCP-Server-v2-GNPDRM-PS3-Run-52626344211.pkg` — SHA-256 `4d218b1c4859e919019d24fdae7283d1051b8414edb5e04d13355df6b95d14af`.
- ZIP SHA-256 `d3a1b88a2bd70977c4c1ef5d00a6865a75408e1a87425781b4a7257635316277`.
- Instalar primero el PKG estándar. La compilación no confirma la recepción de Offer ni la asignación IP en la DS.


## 11. DHCPv4 v2.1: log único por ejecución (Run 52627409238)

La versión v2.1 conserva los cambios de DHCP v2 y corrige el nombre del log de ejecución. En lugar de reutilizar `nucleo.log`, el ejecutable genera un nombre que incorpora el Run ID de GitHub Actions:

`/dev_hdd0/salsads/dhcpv2-52627409238.log`

El cambio se aplica en `tests/phase1/nucleo/main.c` mediante el aplicador `SalsaDS-WiFi-DHCP-Server-v2-apply.py`, después de aplicar el parche HTTPS para no romper su contexto. El workflow completó todos los pasos con éxito.

Entregables verificados:

- [ZIP del Run #30](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52627409238/artifacts/18189384271).
- Archivo: `SalsaDS-WiFi-DHCP-Server-v2.1-PS3-Run-52627409238.pkg` — SHA-256 `44f74f135b7ffbc6ace5dbc79b19e230859f55d84e0d58833131ad8c54937c7d`.
- Archivo: `SalsaDS-WiFi-DHCP-Server-v2.1-GNPDRM-PS3-Run-52627409238.pkg` — SHA-256 `5b585e702baddc61a97d45242f81a8de47f79369a1bd5687927e6a2f192f3218`.
- ZIP SHA-256 `5743ea440f38fddc19b886f9c2f1f20a3836a378c922dd0aabba134d3be16d51`.
- Ambos PKG tienen cabecera válida y Title ID `UP0001-SLDS00009`.

**Validación:** compilación y estructura de paquetes verificadas; todavía no probado en PS3/DS. Instalar el PKG estándar y recuperar el log `dhcpv2-52627409238.log` después de la prueba.


## 13. Auditoría de red DSi sobre la conexión de PS3

Se publicó [DSi-WiFi-PS3-Bridge-Audit-20261230.md](DSi-WiFi-PS3-Bridge-Audit-20261230.md). La revisión confirma que PS3 ya usa sockets IP/UDP y libcurl HTTPS, pero no demuestra acceso Ethernet L2. melonDS conecta su NWifi DSi a una interfaz Ethernet y ofrece como referencia una red NAT virtual basada en libslirp. El upstream SalsaDS fijado por el workflow no contiene todavía el subsistema DSi. La propuesta queda aislada: primero probar UDP bidireccional en PS3 y evaluar la portabilidad de libslirp; no modificar el SoftAP DS ni afirmar que DSi/WPA está implementado.

## 12. Resultado físico DHCP v2.1 (30 de diciembre de 2026)

Log subido al repositorio: [`dhcpv2-52627409238.log`](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/blob/main/dhcpv2-52627409238.log). Es el log generado por el PKG v2.1 Run #30 y contiene 755 líneas.

Resumen al cierre de la ejecución:

```text
wifi: balizas 209, busquedas 0, autenticaciones 1, asociaciones 1, datos 4, otras 1, respuestas 6, descartadas 0
wifi: DHCP rx=4 offer=4 ack=0 nak=0 malformed=0
wifi: reply scheduled=6 rx_enqueued=6 rx_drop=0 rx_disabled=0
wifi: DHCP reply rx_enqueued=4 rx_drop=0 rx_disabled=0
```

Interpretación:

- La DS envió cuatro DHCP Discover, todos reconocidos por el parser.
- El SoftAP construyó cuatro DHCP Offer.
- Las cuatro respuestas DHCP avanzaron por la ruta interna de inserción RX; no hubo descartes ni recepción deshabilitada registrados.
- No se observó ningún DHCP Request; por tanto tampoco hubo ACK ni asignación IP confirmada.
- `rx_enqueued` no demuestra que el software del juego haya aceptado la trama. El fallo queda delimitado entre la inserción RX emulada y la respuesta DHCP del cliente.

La siguiente revisión debe instrumentar los metadatos de cada Offer justo antes de insertarlo en RX: Frame Control, Address 1/2/3, BSSID configurado y coincidencia, BOOTP Broadcast flag, XID, destino IPv4, longitud y campos del descriptor RX (flags, rate, longitud y punteros circular RX). No se deben registrar payloads completos. Con esos datos se podrá distinguir un problema de direccionamiento/cabecera de uno de descriptor, IRQ o interpretación por la DS.

**Estado:** DHCP v2.1 probado en consola, recepción del Discover confirmada, Offer generado e insertado en la ruta RX; ciclo DHCP incompleto. No declarar conexión Wi-Fi DS ni obtención de IP.

## 14. Red compartida DS/DSi: diagnóstico UDP loopback v1.1

Se incorpora una primera prueba aislada de la futura capa de red compartida. El objetivo inmediato no es implementar todavía el puente DSi, sino validar que la pila de sockets IP de PS3 puede enviar y recibir un datagrama UDP dentro del propio sistema.

Los aplicadores `SalsaDS-Shared-Network-UDP-v1-apply.py` y `SalsaDS-Shared-Network-UDP-v1.1-apply.py` modifican el diagnóstico de red ya existente para:

- Crear un socket UDP mediante la API `netSocket` de PSL1GHT.
- Asociarlo a `127.0.0.1` con puerto efímero, inicializando también `sockaddr_in.sin_len`, campo requerido por la ABI de sockets de PSL1GHT en PS3.
- Configurar un timeout de recepción de dos segundos.
- Enviar un mensaje de prueba al mismo socket y recibirlo con `netRecvFrom`.
- Comparar longitud y contenido antes de registrar PASS.
- Registrar fallos separados de creación, bind/getsockname, timeout, envío y recepción.
- Cambiar el nombre del log a `sharednetv11-<Run ID>.log`, evitando reutilizar nombres de ejecuciones anteriores.

La prueba se ejecuta junto con la descarga HTTPS existente cuando está presente el marcador `/dev_hdd0/salsads/prueba-red.txt`. No modifica la interfaz Wi-Fi DS, el servidor DHCP ni la lógica de Slot-2.

**Alcance de la prueba:** un PASS validaría UDP loopback dentro de la pila de red de PS3; no demostraría todavía UDP hacia Internet, recepción desde un equipo externo, NAT ni una red DSi funcional. Si loopback pasa, la etapa siguiente será un eco UDP externo controlado; después evaluaremos libslirp o un gateway equivalente.

Workflow actualizado: `.github/workflows/build-salsads.yml`. El PKG de esta corrección tendrá nombres `SalsaDS-Shared-Network-UDP-v1.1-*-Run-<Run ID>.pkg`. La versión v1 inicial quedó superada antes de recomendar su instalación. La compilación CI no sustituye la ejecución física en PS3.
