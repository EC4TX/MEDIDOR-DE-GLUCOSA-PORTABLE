# Firmware

Aquí están las versiones compiladas del medidor:

| Archivo | Qué es |
|---|---|
| `medidor-glucosa-vX.Y.Z.fw` | El firmware de cada versión. Se carga con el [cargador](../cargador/). |
| `SHA256SUMS.txt` | El SHA-256 de cada `.fw`. El cargador lo usa para comprobar que el archivo es el original y no está dañado. |
| `versiones.json` | Lista de versiones publicadas, de la más nueva a la más antigua. |

Las novedades de cada versión están en el [CHANGELOG](../CHANGELOG.md).

Para comprobar un `.fw` a mano:

- Windows: `certutil -hashfile medidor-glucosa-v1.1.0.fw SHA256`
- Mac / Linux: `shasum -a 256 medidor-glucosa-v1.1.0.fw`

El resultado tiene que ser igual al de `SHA256SUMS.txt`.

## Qué lleva un .fw

Es un archivo ZIP con un `manifest.json` (versión, placa, fecha y SHA-256 de cada parte) y las partes del firmware para el ESP32: `bootloader.bin` (0x1000), `particiones.bin` (0x8000), `otadata.bin` (0xE000) y `app.bin` (0x10000). La zona de ajustes (NVS, 0x9000) no se incluye, así que al actualizar no se pierden el WiFi ni la cuenta.
