# Firmware

Aquí están las versiones compiladas del medidor:

| Archivo | Qué es |
|---|---|
| `medidor-glucosa-vX.Y.Z-placa28.fw` | El firmware para la placa de **2,8"** (E32R28T). Se carga con el [cargador](../cargador/). |
| `medidor-glucosa-vX.Y.Z-placa40.fw` | El firmware para la placa de **4,0"** (E32R40T / Freenove FNK0103). |
| `SHA256SUMS.txt` | El SHA-256 de cada `.fw`. El cargador lo usa para comprobar que el archivo es el original y no está dañado. |
| `versiones.json` | Lista de versiones publicadas, de la más nueva a la más antigua, con el archivo de cada placa. El cargador la usa para encontrar el más nuevo. |

Las novedades de cada versión están en el [CHANGELOG](../CHANGELOG.md).

Para comprobar un `.fw` a mano:

- Windows: `certutil -hashfile medidor-glucosa-v1.6.0-placa40.fw SHA256`
- Mac / Linux: `shasum -a 256 medidor-glucosa-v1.6.0-placa40.fw`

El resultado tiene que ser igual al de `SHA256SUMS.txt`.

## Qué lleva un .fw

Es un archivo ZIP con un `manifest.json` (versión, placa y `placa_id` `2.8` o `4.0`, fecha y SHA-256 de cada parte) y las partes del firmware para el ESP32: `bootloader.bin` (0x1000), `particiones.bin` (0x8000), `otadata.bin` (0xE000) y `app.bin` (0x10000). La zona de ajustes (NVS, 0x9000) no se incluye, así que al actualizar no se pierden el WiFi ni la cuenta.

> Los `.fw`, `SHA256SUMS.txt` y `versiones.json` los genera el empaquetador del autor al publicar cada versión.
