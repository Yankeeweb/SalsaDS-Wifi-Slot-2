# Auditoría de viabilidad: red DSi sobre la conexión de PS3

**Fecha:** 30 de diciembre de 2026  
**Alcance:** investigación de arquitectura; no modifica el código ni reemplaza las pruebas pendientes del SoftAP DS.

## Conclusión ejecutiva

La idea es viable como objetivo de arquitectura: una DSi emulada podría usar una red virtual interna y encaminar su tráfico IP a través de la conexión que PS3 ya tiene establecida con WPA/WPA2. En ese diseño, la autenticación WPA del enlace físico la realiza PS3; SalsaDS no tendría que implementar WPA para ese enlace.

Pero no es una función que podamos añadir simplemente pasando tramas Ethernet a `netSocket()`. Los sockets que hoy usa el proyecto son sockets IP/UDP, mientras que el controlador DSi de melonDS entrega y recibe tramas Ethernet completas. Hace falta una capa de red virtual (por ejemplo, un stack NAT tipo libslirp) o un proxy/gateway equivalente.

Además, el SalsaDS fijado actualmente en el workflow no contiene el subsistema DSi de melonDS: no existen `src/DSi.h`, `src/DSi.cpp` ni `src/DSi_NWifi.cpp` en el commit upstream usado por el build. Por tanto, la implementación DSi es un proyecto de alcance mayor que el puente de red.

## 1. Qué ofrece hoy SalsaDS en PS3

El workflow de este repositorio compila el upstream `ricowp81/SalsaDS` fijado en el commit `93a2056c2ef6643ac1d93d58eb578cfaa51deeb0`.

En ese commit:

- `src/platform/ps3/log.c` inicializa la red mediante `netInitialize()`.
- Crea un socket UDP con `netSocket(AF_INET, SOCK_DGRAM, IPPROTO_UDP)`.
- Envía datagramas de diagnóstico mediante `netSendTo()`.
- El parche HTTPS del proyecto añade libcurl/PolarSSL y demuestra una descarga HTTPS desde la conectividad de PS3.

Esto demuestra que la aplicación puede usar servicios de red IP en PS3. No demuestra disponibilidad de sockets Ethernet sin procesar, captura de tramas, modo promiscuo, TAP ni inyección L2. Tampoco demuestra todavía un intercambio UDP bidireccional independiente de los logs.

Fuentes del repositorio:
- [SalsaDS log.c, commit fijado por el workflow](https://github.com/ricowp81/SalsaDS/blob/93a2056c2ef6643ac1d93d58eb578cfaa51deeb0/src/platform/ps3/log.c)
- [Workflow que fija el commit de SalsaDS](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/blob/main/.github/workflows/build-salsads.yml)
- [Parche HTTPS de este proyecto](https://github.com/Yankeeweb/SalsaDS-Wifi-Slot-2/blob/main/salsads-red.patch)

## 2. Qué hace melonDS con la red DSi

La interfaz de plataforma de melonDS define explícitamente:
- `Net_SendPacket(data, len)`: envía una trama Ethernet (802.3).
- `Net_RecvPacket(data)`: recibe una trama Ethernet (802.3).

En `DSi_NWifi.cpp`, el dispositivo DSi:
1. Emula el dispositivo SDIO y su protocolo de firmware WMI.
2. Recibe la conexión virtual mediante `WMI_ConnectToNetwork()`.
3. Convierte los datos WMI/LLC en una trama Ethernet.
4. Llama a `Platform::Net_SendPacket()`.
5. Consulta `Platform::Net_RecvPacket()` y vuelve a encapsular las tramas recibidas como datos WMI para el dispositivo emulado.

El frontend de melonDS conecta esa interfaz con un controlador de red:
- `Net_Slirp`: red virtual de usuario basada en libslirp, con subred, gateway, DHCP y DNS virtuales; procesa las tramas Ethernet y las enruta mediante la pila de red del sistema anfitrión.
- `Net_PCap`: modo directo que captura e inyecta tramas en un adaptador real mediante libpcap y modo promiscuo.

El modo PCap no es una opción asumible para PS3 sin demostrar primero que su SDK ofrece captura/inyección L2. El modo Slirp es la referencia más prometedora, pero portarlo requiere verificar sus dependencias de sockets, polling, temporizadores y resolución DNS en PSL1GHT.

Fuentes:
- [melonDS Platform.h: interfaz Ethernet](https://github.com/melonDS-emu/melonDS/blob/master/src/Platform.h)
- [melonDS DSi_NWifi.cpp: WMI y conversión Ethernet](https://github.com/melonDS-emu/melonDS/blob/master/src/DSi_NWifi.cpp)
- [melonDS Net_Slirp.cpp: red NAT virtual](https://github.com/melonDS-emu/melonDS/blob/master/src/net/Net_Slirp.cpp)
- [melonDS Net_PCap.cpp: captura/inyección directa](https://github.com/melonDS-emu/melonDS/blob/master/src/net/Net_PCap.cpp)
- [melonDS main.cpp: selección Slirp/PCap](https://github.com/melonDS-emu/melonDS/blob/master/src/frontend/qt_sdl/main.cpp)

## 3. WPA físico de PS3 frente a seguridad Wi-Fi emulada

Son dos capas diferentes:

- **Enlace físico:** PS3 ya está conectada al router mediante la configuración de red del usuario. WPA/WPA2 se resuelve fuera de SalsaDS.
- **Enlace virtual DSi:** el firmware y el juego DSi interactúan con el dispositivo NWifi emulado y su perfil de red. SalsaDS debe simular la asociación y transportar los paquetes IP resultantes.

La implementación actual de melonDS no debe interpretarse como soporte completo de WPA/WPA2 en el lado emulado: su función `WMI_ConnectToNetwork()` rechaza parámetros de autenticación/cifrado distintos de los valores `0x01` que tiene codificados. Por eso, aunque el router físico use WPA2, todavía habría que estudiar qué perfiles de conexión acepta el juego DSi y cómo presentar un AP virtual compatible. Un AP virtual abierto podría servir como primera prueba de transporte, pero no demuestra compatibilidad con juegos que exijan un perfil WPA.

## 4. Arquitectura propuesta

```
Router (WPA/WPA2)
       |
   conexión IP de PS3
       |
  Gateway/NAT virtual en SalsaDS
  - DHCP y DNS para el cliente DSi
  - ARP y Ethernet virtual
  - encaminamiento IPv4
  - traducción/proxy hacia sockets de PS3
       |
  interfaz Ethernet de melonDS adaptada
       |
  SDIO / firmware WMI / NWifi emulados
       |
  juego DSi en modo DSi
```

La conexión WPA real no se comparte como una interfaz Wi-Fi de bajo nivel. Se comparte la conectividad IP de PS3 a través de una red virtual.

## 5. Ruta de trabajo recomendada

### Fase A — comprobar red IP de PS3

Crear una prueba independiente, sin tocar el SoftAP DS:
- inicializar la red PS3 una sola vez;
- abrir un socket UDP;
- enviar un datagrama a un servidor de prueba controlado;
- recibir una respuesta y registrar dirección/puerto, bytes enviados/recibidos y errores;
- usar un nombre de log único con versión y Run ID.

La descarga HTTPS existente solo valida TCP/TLS/HTTP; el envío UDP del logger es principalmente una vía de salida y no sustituye esta prueba de ida y vuelta.

### Fase B — evaluar el motor de red virtual

Preparar una compilación de viabilidad de libslirp para PPU:
- revisar compatibilidad del código y dependencias POSIX;
- identificar las funciones de polling/temporizador que necesitan adaptación;
- comprobar si la pila de sockets PS3 permite atender los descriptores requeridos;
- no integrar todavía en el emulador ni en el workflow de producción.

Si libslirp no es viable, comparar un stack IP ligero con un gateway/proxy propio. No implementar a ciegas una pila TCP/IP completa.

### Fase C — prueba Ethernet virtual aislada

Una vez validado el motor:
- inyectar una trama Ethernet sintética desde una prueba host;
- obtener una respuesta DHCP/ARP/ICMP/UDP desde el gateway virtual;
- verificar checksums, longitudes, MAC e IP;
- probar salida y retorno, no solo la transmisión.

### Fase D — integración DSi

Primero incorporar el subsistema DSi completo y su arranque/firmware/SDIO/NWifi; después conectar la interfaz Ethernet al gateway. Mantener el modo DS original y el SoftAP actual separados.

## 6. Límites y decisiones

- Esta arquitectura solo beneficiaría a juegos y software que ejecuten la ruta DSi correspondiente. Los juegos DS originales, como Pokémon SoulSilver, siguen usando la ruta Wi-Fi DS heredada; el puente DSi no arregla el DHCP actual.
- DSi XL no es una plataforma de hardware distinta de DSi: el trabajo es emular el modo DSi, no crear un emulador independiente por el tamaño XL.
- El commit de SalsaDS fijado por el workflow carece actualmente de los archivos del subsistema DSi que sí existen en melonDS. No hay una integración DSi ni un PKG DSi en este repositorio.
- No se ha compilado ni probado este diseño en PS3. Es una auditoría de fuentes y una propuesta de etapas.

## Resultado de esta auditoría

**Decisión:** continuar investigando la reutilización de la conectividad IP de PS3, tomando `Net_Slirp` de melonDS como referencia arquitectónica. No afirmar que los sockets PS3 aceptan tramas Ethernet directamente y no comenzar aún la integración DSi en la rama principal.

**Siguiente experimento recomendado:** prueba UDP bidireccional PS3 con nombre único; en paralelo, auditoría de portabilidad de libslirp/PPU. El desarrollo actual de SoftAP/DHCP DS permanece intacto.
