# SalsaDS + Wi-Fi + Slot-2 (GBA)

Proyecto experimental de integración para **SalsaDS en PlayStation 3**. Reúne tres líneas de trabajo: emulación de cartucho GBA en Slot-2, un punto de acceso Wi-Fi (SoftAP) para los juegos DS y una ruta de red propia de la aplicación para descargas HTTPS.

> **Estado general (29 de diciembre de 2026):** el PKG combinado con diagnóstico DHCP se compiló correctamente en GitHub Actions #12 y ya fue probado en una PS3 con Pokémon SoulSilver. La consola emulada detecta el SoftAP, completa el intercambio observado de autenticación/asociación y envía solicitudes DHCP Discover reales. **El SoftAP todavía no responde con DHCP Offer: no hay asignación IP, DNS ni acceso a Internet DS confirmado.** La persistencia de MAC está comprobada. Slot-2 está integrado en el build, pero su compatibilidad funcional con juegos DS aún requiere pruebas específicas.

## Estado por componente

| Componente | Implementado / observado | Pendiente |
|---|---|---|
| Slot-2 GBA | Parche integrado; ROM de solo lectura y selector de ROM | Validar detección/lectura en juegos DS; SRAM/Flash/EEPROM, guardado GBA y RTC |
| Wi-Fi SoftAP | Balizas; autenticación/asociación observadas en PS3; el cliente SoulSilver envía DHCP Discover | Responder DHCP, asignar IP y probar DNS/Internet |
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

**Conclusión:** el cliente DS sí está generando solicitudes DHCP válidas y el SoftAP las recibe y reconoce. El siguiente bloqueo está del lado del punto de acceso: falta implementar el tratamiento de esas tramas y generar una respuesta DHCP Offer adecuada. Todavía no hay prueba de que el juego haya recibido una IP.

### Hallazgo importante en el código actual

En el código introducido por `salsads-wifi-paso2.patch`, `ap_input()` contiene esta ruta para tramas 802.11 de datos: incrementa `n_data` y retorna inmediatamente. Por lo tanto, el SoftAP **no procesa el contenido de las tramas de datos ni implementa un servidor DHCP**. El parche de diagnóstico agrega observación de metadatos, pero deliberadamente no cambia ese comportamiento.

Antes de implementar DHCP hay que validar la ruta RX que entrega las respuestas del AP a la DS. Se añadió un parche específico para corregir la clasificación de tramas y la selección del BSSID; después de compilarlo, la primera prueba en SoulSilver debe comprobar que una trama de datos `FromDS` llega con el descriptor RX esperado. Solo entonces conviene implementar DHCP Offer y comprobar Discover → Offer → Request → ACK. No se debe declarar conectividad hasta observarla en el log y en el juego.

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

### Última compilación probada

- [GitHub Actions #12](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52542490062).
- Resultado: **success**, 29 de diciembre de 2026.
- Commit del build: `5e9e4abf255948a91bf190ea2454ac8bf119cf41`.
- Artefacto: `salsads-slot2-wifi-https-dhcpdiag-v1-run-52542490062`.
- Incluye PKG estándar y variante GNPDRM.

Una ejecución verde confirma aplicación de parches y generación del PKG, no la funcionalidad de red en hardware. Los artefactos y logs de cada prueba deben conservar nombres únicos con versión/objetivo y Run ID.

## 6. Corrección de recepción RX v1

Se añadió `salsads-wifi-rx-fix-v1.patch`, aplicado después de Wi-Fi paso 2 y antes de la corrección de secuencia SoftAP y del diagnóstico DHCP.

Cambios incluidos:

- Clasifica el tipo 802.11 usando Frame Control: gestión, beacon, datos y PS-Poll.
- Las tramas de datos normales reciben el campo de clasificación RX `0x0018` (bit 4 más tipo 8), en vez de `0x0010` (gestión).
- Selecciona la dirección BSSID según `ToDS` y `FromDS`: Address 3, Address 1 o Address 2; no inventa un BSSID convencional para WDS de cuatro direcciones.
- Refleja More Fragments y el número de fragmento en los bits correspondientes del descriptor.
- Rechaza tramas demasiado cortas antes de leer campos que no existen.

**Estado de validación:** GitHub Actions run [#52562370715](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/actions/runs/52562370715) ya pasó la aplicación de Slot-2, Wi-Fi paso 2, RX fix, secuencia SoftAP, diagnóstico DHCP y HTTPS. La compilación del entorno PolarSSL/libcurl seguía en curso al actualizar este README. No hay todavía resultado de compilación ni prueba de esta corrección en PS3.

## 7. Próximos hitos

- [x] Compilar el PKG con diagnóstico DHCP v1.
- [x] Probar en PS3 con Pokémon SoulSilver.
- [x] Confirmar que el juego emite DHCP Discover y que las tramas llegan al SoftAP.
- [ ] Completar compilación del PKG con RX fix v1.
- [ ] Probar en PS3 que la DS recibe una trama de datos FromDS con clasificación RX y BSSID correctos.
- [ ] Implementar respuesta DHCP Offer en el SoftAP.
- [ ] Completar y registrar Discover → Offer → Request → ACK.
- [ ] Confirmar asignación IP, después DNS y finalmente acceso a Internet desde el juego.
- [ ] Auditar recuperación de `firmware.dat.bak` ante corrupción.
- [ ] Validar Slot-2 en consola con un juego DS que consulte el cartucho GBA.
- [ ] Diseñar SRAM/Flash/EEPROM y persistencia antes de declarar compatibilidad con juegos que guardan en el cartucho GBA.
- [ ] Verificar RTC y periféricos especiales por separado.
- [ ] Corregir la fuente de entropía TLS de PolarSSL en PS3.

## Seguridad y alcance

Es un desarrollo experimental. Mantener copias de PKG y partidas antes de instalar builds nuevos. Distinguir siempre entre pruebas unitarias de PC, compilación de Actions y resultados observados en PS3. No declarar DHCP, Internet DS o compatibilidad Slot-2 basándose únicamente en que el PKG compile o el SoftAP sea visible.
