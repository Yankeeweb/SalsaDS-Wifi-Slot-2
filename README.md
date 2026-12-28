# SalsaDS + Wi-Fi + Slot-2 (GBA)

Proyecto de integración experimental de un cartucho Game Boy Advance en SalsaDS para PS3.

> **Estado:** fase 1 en preparación de compilación y validación. La presencia del código y de las pruebas unitarias no demuestra todavía que Slot-2 funcione en una PS3 real.

## Objetivo de la fase 1

Permitir que SalsaDS lea una ROM de GBA desde la ranura 2 mientras ejecuta un juego de Nintendo DS.

### Incluido en el parche actual

- Mapeo de las regiones de ROM Slot-2 `0x08000000–0x09FFFFFF`.
- Lecturas de ROM GBA en orden little-endian, adaptadas al host PowerPC big-endian de PS3.
- Selección opcional de una ROM `.gba` desde `/dev_hdd0/ROMS`.
- Opción **Ninguno** para iniciar el juego DS sin cartucho GBA.
- Límite de tamaño de ROM: 32 MiB.
- Pruebas unitarias básicas para lectura, ranura vacía y propiedad del bus mediante EXMEMCNT.

### No incluido todavía

- RAM de guardado GBA (SRAM, Flash o EEPROM) en `0x0A000000`.
- Escrituras y persistencia de partidas del cartucho GBA.
- RTC y periféricos especiales de cartuchos.
- Compatibilidad comprobada con juegos DS que consultan accesorios Slot-2.
- Validación funcional en una PS3 física.

## Estructura del repositorio

```
.github/
  workflows/
    salsads-slot2.yml       # Compilación manual del PKG
salsads-slot2-fase1.patch   # Parche único de la fase 1
README.md                   # Estado, alcance y procedimiento
```

## Compilación en GitHub Actions

1. Abrir la pestaña **Actions** del repositorio.
2. Elegir **SalsaDS Slot-2 PKG**.
3. Pulsar **Run workflow** sobre la rama `main`.
4. Esperar a que termine el trabajo **Build PS3 PKG**.
5. Si finaliza correctamente, descargar el artefacto **salsads-slot2-pkg** desde esa ejecución.

La primera ejecución puede tardar bastante porque debe construir el toolchain. Las siguientes pueden reutilizar la caché.

La compilación usa revisiones fijadas para que los resultados sean reproducibles:

- SalsaDS: `93a2056c2ef6643ac1d93d58eb578cfaa51deeb0`
- Salsa64: `69b4d844df702a9f138bd8fe5689eda4f607e8b0`

Un workflow verde demuestra que se generó el PKG; **no** demuestra por sí solo que el cartucho GBA funcione correctamente en hardware.

## Prueba en PS3: siguiente hito

Antes de instalar, conservar el PKG actualmente funcional y respaldar los datos de SalsaDS. El paquete de esta rama usa el mismo Title ID `SLDS00009` que SalsaDS estándar, por lo que puede reemplazar esa instalación. No confundirlo con SalsaDS RSX.

Después de una compilación correcta:

1. Instalar el PKG de prueba.
2. Colocar una ROM GBA conocida en `/dev_hdd0/ROMS`.
3. Abrir un juego DS compatible con el accesorio que se quiera probar.
4. Seleccionar la ROM GBA en el selector Slot-2.
5. Registrar el resultado visual, el comportamiento del juego y el log de SalsaDS.

La prueba debe confirmar primero que el juego DS detecta el cartucho y lee correctamente su identificación/datos. Los juegos que requieren guardado GBA no deben considerarse compatibles en esta fase.

## Criterios para avanzar

- [ ] El workflow aparece en Actions y se ejecuta desde `main`.
- [ ] El PKG se compila y se publica como artefacto.
- [ ] La aplicación inicia en PS3 sin regresiones.
- [ ] El selector GBA enumera ROMs y permite elegir **Ninguno**.
- [ ] Una prueba de hardware confirma lecturas correctas de Slot-2.
- [ ] Se documentan los juegos probados y sus resultados.
- [ ] Se diseña e implementa la memoria de guardado GBA antes de declarar compatibilidad con juegos que la necesitan.

## Seguridad de pruebas

Este proyecto es experimental. No reemplazar una instalación funcional sin conservar antes el PKG anterior y una copia de los datos de guardado. No se deben presentar pruebas de compilación como pruebas de funcionamiento en consola.
