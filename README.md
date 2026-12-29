# SalsaDS + Wi-Fi + Slot-2 (GBA)

Proyecto experimental de integración para **SalsaDS en PlayStation 3**. Reúne tres líneas de trabajo: emulación de cartucho GBA en Slot-2, un punto de acceso Wi-Fi (SoftAP) para los juegos DS y una ruta de red propia de la aplicación para descargas HTTPS.

> **Estado general (29 de diciembre de 2026):** el PKG combinado se compila correctamente en GitHub Actions. En una PS3 real se confirmó que la MAC generada permanece guardada después de salir del juego y que el SoftAP aparece en la búsqueda/configuración Wi-Fi de un juego. También se observó tráfico de datos 802.11. **Todavía no está demostrada una conexión DS completa: no se ha identificado un intercambio DHCP válido, no hay asignación IP confirmada y no está probado el acceso a Internet desde el juego.** La emulación Slot-2 también requiere validación funcional específica en consola.

## Estado por componente

| Componente | Implementado / observado | Pendiente |
|---|---|---|
| Slot-2 GBA | Parche integrado en el build combinado; ROM de solo lectura y selector de ROM | Pruebas de detección y lectura con juegos DS en PS3; SRAM/Flash/EEPROM, persistencia de partidas GBA y RTC |
| Wi-Fi SoftAP | Balizas, búsqueda/autenticación/asociación simuladas en pruebas de PC; SoftAP visible en una prueba real | Confirmar el flujo completo de conexión de juegos, DHCP, IP, DNS y tráfico de Internet |
| Firmware DS persistente | MAC generada y persistida; archivo de firmware propio | Verificar recuperación automática ante corrupción del archivo principal y validar más campos de firmware |
| HTTPS de la aplicación | Prueba de descarga HTTPS desde la PS3 completada anteriormente (HTTP 200; 326.655 bytes) | Endurecer/verificar la fuente de entropía TLS en PS3 y mantener esta ruta separada del Wi-Fi DS emulado |
| Compilación | GitHub Actions #12 completada correctamente y PKG publicado | Validación de cada función del build actual en hardware |

## 1. Slot-2 (cartucho GBA)

El parche `salsads-slot2-fase1.patch` integra una primera implementación de Slot-2:

- Mapeo de ROM en `0x08000000–0x09FFFFFF`.
- Lecturas de ROM GBA little-endian adaptadas al PowerPC big-endian de PS3.
- Selector opcional de ROM `.gba` desde `/dev_hdd0/ROMS`.
- Opción **Ninguno** para iniciar el juego DS sin cartucho GBA.
- Límite de ROM: 32 MiB.
- Pruebas unitarias básicas para lectura, ranura vacía y propiedad del bus mediante EXMEMCNT.

**Limitaciones actuales:** la implementación no incluye memoria de guardado GBA (SRAM, Flash o EEPROM), persistencia de partidas del cartucho, RTC ni periféricos especiales. No debe declararse compatibilidad con juegos que dependan de esas funciones. La compilación del parche no sustituye una prueba de detección/lectura de Slot-2 en una PS3 física.

## 2. Wi-Fi DS: SoftAP

El desarrollo Wi-Fi está dividido en dos parches:

- `salsads-wifi-paso1-baliza.patch`: etapa inicial de balizas SoftAP e interrupción asociada en ARM7.
- `salsads-wifi-paso2.patch`: búsqueda, autenticación, asociación y manejo de tramas para el punto de acceso emulado.

El workflow combinado aplica Slot-2 primero y Wi-Fi paso 2 después. El paso 1 ya está incorporado en el desarrollo del paso 2: **no se debe aplicar manualmente el parche del paso 1 además del paso 2**.

También se integra `salsads-wifi-secuencia-ap-v1.patch`, que corrige la secuencia 802.11 de las respuestas del SoftAP.

### Resultado confirmado en PS3

En la consola se comprobó que:

- La dirección MAC generada se conserva después de salir del juego.
- El SoftAP aparece en la búsqueda/configuración Wi-Fi de Pokémon SoulSilver.

Esto confirma persistencia de la MAC y visibilidad del punto de acceso, pero **no** demuestra por sí solo que el juego haya completado autenticación/asociación, recibido una dirección IP o accedido a Internet.

### Lectura de los contadores de una prueba anterior

Un registro de consola mostró:

- 215 balizas.
- 0 búsquedas registradas.
- 1 autenticación.
- 1 asociación.
- 4 tramas de datos.
- 1 trama clasificada como otra.
- 2 respuestas.
- 0 tramas descartadas.

Es una señal de avance respecto de pruebas anteriores, que no registraban tramas de datos. Sin embargo, el contador de datos solo confirma que se recibieron tramas clasificadas como datos: **no demuestra que fueran mensajes DHCP**. El código anterior no inspeccionaba su contenido.

El error 52000 observado en una prueba es compatible con un problema al obtener una dirección IP. No debe confundirse con el error 51300 de conexión al punto de acceso: son etapas distintas del proceso de conexión.

## 3. Diagnóstico de DHCP

Se añadió `salsads-wifi-dhcp-diagnostico-v1.patch` para inspeccionar de forma acotada las tramas de datos recibidas por el SoftAP sin cambiar la lógica de red.

El diagnóstico registra metadatos de hasta ocho tramas:

- Frame Control, longitud, número de secuencia y longitud de cabecera 802.11.
- EtherType y protocolo IP.
- Puertos UDP.
- Tipo de mensaje DHCP (opción 53) y XID de transacción.

No registra el contenido completo de los paquetes ni sus payloads.

Valores útiles en el log:

| Campo | Interpretación |
|---|---|
| `eth=0800` | IPv4 |
| `ip=17` | UDP |
| `udp=68>67` | Cliente DHCP hacia servidor |
| `udp=67>68` | Servidor DHCP hacia cliente |
| `dhcp=1` | DHCP Discover |
| `dhcp=2` | DHCP Offer |
| `dhcp=3` | DHCP Request |
| `dhcp=5` | DHCP ACK |
| `dhcp=6` | DHCP NAK |
| `xid=` | Identificador para correlacionar mensajes de una misma negociación |

La prueba de consola que registró cuatro tramas de datos es anterior a la validación del nuevo diagnóstico: sus contadores no contienen todavía una decodificación DHCP. El siguiente paso es instalar el PKG de diagnóstico, provocar un intento de conexión desde el juego y revisar las líneas `wifi: dato[...]` del nuevo `nucleo.log`.

**No implementar DHCP a ciegas:** primero hay que comprobar si las tramas son IPv4/UDP/DHCP y, si el parser no las reconoce, revisar cabeceras 802.11, LLC/SNAP, opciones IP, fragmentación y longitudes antes de modificar el SoftAP.

## 4. Firmware y persistencia

La aplicación utiliza un archivo de firmware propio en:

```
/dev_hdd0/salsads/firmware.dat
```

Se mantiene una copia anterior:

```
/dev_hdd0/salsads/firmware.dat.bak
```

La MAC se genera en el primer arranque y se conserva entre ejecuciones. También se guardan la configuración WFC y datos de usuario de los juegos. No se utiliza el firmware de una consola Nintendo.

La persistencia de la MAC está confirmada en PS3. La recuperación automática desde el archivo `.bak` cuando el archivo principal está corrupto todavía debe auditarse y probarse de forma específica.

## 5. HTTPS de la aplicación (ruta independiente)

El parche `salsads-red.patch` añade una ruta HTTPS de la propia aplicación usando libcurl y PolarSSL para PPU. El workflow construye esas bibliotecas y genera un bundle de certificados CA.

En una prueba anterior se descargó desde la PS3 una imagen de portada con respuesta HTTP 200 y 326.655 bytes. Esa conexión utiliza la conectividad de red de la PS3; **no atraviesa el SoftAP ni demuestra que un juego DS emulado tenga DHCP o Internet**.

Queda pendiente verificar y corregir de forma robusta la fuente de entropía criptográfica de PolarSSL en PS3. No se debe resolver desactivando la validación TLS ni sustituyendo la entropía criptográfica por un generador no seguro.

## 6. Compilación en GitHub Actions

Workflow activo:

```
.github/workflows/build-salsads.yml
```

Nombre: **SalsaDS Slot-2 + Wi-Fi + HTTPS PKG**.

Se ejecuta manualmente desde **Actions → SalsaDS Slot-2 + Wi-Fi + HTTPS PKG → Run workflow**, y también ante cambios en los parches configurados o en el workflow.

Orden de aplicación:

1. Slot-2: `salsads-slot2-fase1.patch`.
2. Wi-Fi paso 2: `salsads-wifi-paso2.patch`.
3. Corrección de secuencia SoftAP: `salsads-wifi-secuencia-ap-v1.patch`.
4. Diagnóstico DHCP: `salsads-wifi-dhcp-diagnostico-v1.patch`.
5. Ruta HTTPS: `salsads-red.patch`.
6. Compilación del PKG de `tests/phase4/nucleo-jit`.

Revisiones fijadas:

- SalsaDS: `93a2056c2ef6643ac1d93d58eb578cfaa51deeb0`.
- Salsa64: `69b4d844df702a9f138bd8fe5689eda4f607e8b0`.
- ps3libraries: `74095b14f6327420787ca2f7fe95b0c58c835cc4`.

### Última compilación confirmada

- Ejecución: [GitHub Actions #12](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52542490062).
- Resultado: **success** (29 de diciembre de 2026).
- Commit: `5e9e4abf255948a91bf190ea2454ac8bf119cf41`.
- Artefacto: `salsads-slot2-wifi-https-dhcpdiag-v1-run-52542490062`.
- El artefacto contiene el PKG estándar y la variante GNPDRM.

Una ejecución verde demuestra que los parches se aplicaron y que el PKG se generó. No demuestra que todas las funciones trabajen en una PS3 ni que DHCP/Internet DS estén implementados.

Los artefactos de Actions tienen retención limitada; conviene descargar y conservar el PKG de cada prueba. Los nombres de artefactos y resultados deben incluir versión/objetivo y el identificador de ejecución para evitar confusiones entre compilaciones.

## 7. Procedimiento de prueba del diagnóstico actual

1. Descargar el artefacto de la [ejecución #12](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52542490062).
2. Conservar el PKG que se esté usando y los datos de guardado antes de instalar una compilación de prueba. El Title ID puede reemplazar una instalación previa de SalsaDS.
3. Instalar el PKG estándar de la ejecución #12.
4. Iniciar Pokémon SoulSilver y abrir la configuración/conexión Wi-Fi del juego.
5. Seleccionar el SoftAP e intentar la conexión hasta que aparezca el resultado o error.
6. Salir de forma normal para permitir que SalsaDS cierre y escriba `nucleo.log`.
7. Recuperar el log completo y revisar especialmente las líneas `wifi: dato[...]`, junto con el resumen de contadores.

No interpretar un log antiguo como resultado de la compilación #12. El archivo de log debe corresponder a la ejecución que se está probando.

## 8. Próximos hitos

- [ ] Probar en PS3 el PKG de diagnóstico DHCP de la ejecución #12.
- [ ] Capturar y decodificar los mensajes DHCP reales del juego.
- [ ] Implementar y probar DHCP solo después de identificar el formato y flujo de paquetes que envía el cliente DS.
- [ ] Confirmar asignación IP y, posteriormente, DNS y acceso a Internet desde el juego.
- [ ] Auditar recuperación de `firmware.dat.bak` ante corrupción del archivo principal.
- [ ] Validar Slot-2 en consola con un juego DS que consulte el cartucho GBA.
- [ ] Diseñar e implementar SRAM/Flash/EEPROM y persistencia antes de declarar compatibilidad con juegos que guardan en el cartucho GBA.
- [ ] Verificar RTC y periféricos especiales por separado.

## Seguridad y alcance de las pruebas

Es un desarrollo experimental. Mantener copias de los PKG funcionales y de los datos de guardado antes de instalar builds nuevos. Distinguir siempre entre pruebas unitarias de PC, compilación de GitHub Actions y resultados observados en una PS3 física. No declarar funcionalidad de red DS, DHCP, Internet o Slot-2 basándose únicamente en que el PKG compile o en que el SoftAP sea visible.
