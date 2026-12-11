# Medidor de glucosa doméstico (ESP32 + pantalla a color)

Pantalla para casa que muestra la glucosa de un sensor **FreeStyle Libre 2** casi en tiempo real. Lee el último valor de **LibreLinkUp** por WiFi y lo enseña en grande, con la flecha de tendencia, la gráfica de las últimas horas (de 3 a 24, a elegir), LED de color y pitidos cuando la glucosa está baja o alta.

![Algunos de los 16 diseños de pantalla](docs/img/09-disenos.png)

📘 **[Guía paso a paso de montaje, con imágenes](docs/GUIA-MONTAJE.md)**: desde la caja de la placa hasta ver tu glucosa.

> [!WARNING]
> **Esto NO es un dispositivo médico.** Es un proyecto casero sin ninguna certificación. Puede mostrar datos atrasados, equivocados o no mostrar nada (falla el WiFi, cambia la API, se corta la luz...). **No tomes decisiones de tratamiento (insulina, hidratos, etc.) con este aparato.** Confirma siempre en la app LibreLink o con un glucómetro, y no lo uses como sustituto de las alarmas del propio sensor.
>
> Usa la API **no oficial** de LibreLinkUp (Abbott). No está documentada ni respaldada por Abbott y puede dejar de funcionar en cualquier momento. Este proyecto no tiene relación con Abbott.

## Cómo funciona

![Del sensor a la pantalla](docs/img/01-como-funciona.png)

El ESP32 entra en LibreLinkUp con una **cuenta seguidora** (no la tuya principal), pide el último dato cada minuto y lo dibuja.

## Hardware

| Pieza | Detalle |
|---|---|
| Placa (una de estas dos) | **2,8"**: ESP32-32E 240×320 (LCDwiki **E32R28T**), ILI9341.<br>**4,0"**: ESP32-32E 320×480 (LCDwiki **E32R40T**, también vendida como **Freenove FNK0103**), ST7796.<br>Las dos traen táctil resistivo XPT2046, LED RGB y salida de altavoz. Son placas tipo "Cheap Yellow Display" (CYD). https://www.amazon.es/dp/B0FFZ599FJ?ref=ppx_yo2ov_dt_b_fed_asin_title&th=1   https://www.amazon.es/dp/B0FP4XFW6X?ref_=ppx_hzsearch_conn_dt_b_fed_asin_title_1|
| Altavoz (opcional) | Pequeño altavoz de 8 Ω en el conector `SPEAK`  https://www.amazon.es/dp/B0GD1GNGTX?ref_=ppx_hzsearch_conn_dt_b_fed_asin_title_1 |
| microSD (opcional) | Hasta 32 GB, en FAT32. Guarda las lecturas para no perder la gráfica al apagar. |
| Alimentación | Cable USB de datos y cargador de móvil de 5 V |

No hace falta soldar nada. Hay un firmware para cada placa: el que termina en `-placa28.fw` es para la de 2,8" y el que termina en `-placa40.fw`, para la de 4,0". Mira lo que pone por detrás de tu placa. En otras placas "CYD" parecidas puede no verse bien o no funcionar.

## Instalación

Este repositorio **no incluye el código fuente**: se publica el firmware ya compilado (`.fw`) y un **cargador** en Python que lo mete en la placa por USB. No necesitas Arduino IDE.

La explicación completa, con imágenes, está en la **[guía de montaje](docs/GUIA-MONTAJE.md)**. En resumen:

1. Instala **Python** (3.10 o más nuevo; en Windows 7, Python 3.8.10) y el **driver USB** de la placa (CH340, en Windows 7 es obligatorio).
2. Descarga este repositorio (**Code → Download ZIP**) y descomprímelo.
3. La primera vez, instala lo que necesita el cargador: doble clic en `cargador/instalar.bat` (o `pip install -r cargador/requirements.txt`).
4. Conecta la placa y abre `cargador/cargar.bat` (o `python cargador/cargador_glucosa.py`).
5. Elige **tu placa** (2,8" o 4,0"): el cargador busca solo el firmware más nuevo para ella. Elige el puerto y pulsa **CARGAR FIRMWARE**.

![Ventana del cargador](docs/img/03-cargador.png)

El cargador:

- Lista los puertos y reconoce los chips USB habituales (CH340, CH9102, CP210x, FTDI). Si no ve la placa, te dice qué driver instalar.
- Comprueba el **SHA-256** del `.fw` contra `firmware/SHA256SUMS.txt` (o contra el que escribas), el de cada parte del firmware y el que el compilador pone dentro del binario. Si algo no cuadra, no deja cargar.
- Carga con `esptool` y la placa confirma cada parte con su propio hash.
- **Conserva tus ajustes** al actualizar (salvo que marques *Borrar ajustes guardados*).
- Guarda un historial de cargas (fecha, versión, MAC de la placa) en `medidor_glucosa_historial.csv`, en tu carpeta de usuario.
- No deja cargar el firmware de una placa en la otra.
- También funciona sin ventana: `python cargador_glucosa.py --placa 4.0 --puerto COM3` (carga el más nuevo para esa placa).

Para no instalar Python, `cargador/crear_exe.bat` genera un `cargador_glucosa.exe` con PyInstaller.

### Versiones

- Versión actual: **1.6.0** (para las dos placas).

- Cada versión publicada está en [`firmware/`](firmware/) con su SHA-256 y en [`CHANGELOG.md`](CHANGELOG.md).
- La versión del firmware que tiene tu placa sale al pie de la página de ajustes.

### Cuenta seguidora de LibreLinkUp

1. Crea un correo nuevo solo para esto (por ejemplo una cuenta gratuita).
2. En la app **LibreLink** del móvil: *Menú → Conectar aplicaciones → LibreLinkUp → Añadir conexión*, y pon ese correo.
3. Instala **LibreLinkUp** en cualquier móvil, regístrate con ese correo y acepta la invitación y las condiciones. Comprueba que ves la glucosa.
4. Ese correo y su contraseña son los que se ponen en el medidor.

## Primer arranque y ajustes desde el móvil

La primera vez (o cuando quieras cambiar algo) el medidor entra en **modo ajustes**:

1. La placa crea su propio WiFi **`Glucosa-Casa`** (clave `glucosa1234`). En la pantalla aparece un **código QR** para conectarte sin escribir.
2. Al conectarte se abre sola la página de ajustes (si no, ve a `http://192.168.4.1`).
3. Rellena y pulsa **Guardar y reiniciar**:
   - **WiFi de casa** (tiene que ser de 2,4 GHz): eliges tu red de la lista de redes cercanas, con su señal, y escribes la clave. Si no sale, pulsa *Buscar redes otra vez* o elige *Otra red* para escribir el nombre a mano.
   - **Cuenta seguidora** de LibreLinkUp (correo y contraseña)
   - **Límites** en mg/dL: baja urgente, baja, fin del rango objetivo y alta
   - **Noche y brillo**: horas de noche y brillo de día y de noche
   - **Diseño** de pantalla y **diseño de noche** (cualquiera de los 16)
   - **Periodo de la gráfica**: últimas 3, 6, 9, 12, 15, 18, 21 o 24 horas. La media, el mínimo, el máximo y el % en rango de los diseños usan el mismo periodo.
   - **Tarjeta SD**: si hay tarjeta y cuántas lecturas tiene guardadas
   - **Batería**: tensión y estado actuales, y si se muestra o no el icono
   - **Avanzado**: versión de LibreLinkUp (cámbiala solo si sale "Error 403")

Todo se guarda en la memoria de la placa y no se pierde al desenchufarla. Si dejas en blanco una contraseña, se mantiene la que ya había.

> La red `Glucosa-Casa` solo existe mientras la placa está en modo ajustes, y se cierra sola a los 10 minutos si nadie se conecta.

## Uso

| Acción | Qué hace |
|---|---|
| **Toque corto** en la pantalla o en BOOT (sin alarma) | Pasa al siguiente diseño. Se ve su nombre unos segundos. |
| **Toque corto** con alarma sonando | Silencia 30 minutos (10 si es baja urgente). Otro toque quita el silencio. |
| **Mantener pulsada 3 s** la pantalla o el botón **BOOT** | Entra en modo ajustes. |

### Los 16 diseños

| | Nombre | Qué muestra |
|---|---|---|
| 0 | Original | Número grande de 7 segmentos, flecha y gráfica pequeña |
| A | Anillo | Arco de colores con la glucosa, cambio en 5 min y mínimo–máximo del periodo |
| B | Fondo de color | Toda la pantalla del color del estado (verde, amarillo, rojo...) |
| C | Gráfica grande | Gráfica a toda pantalla con zonas de colores |
| D | Velocímetro | Aguja sobre una esfera de 40 a 400 mg/dL |
| E | Panel de datos | % en rango, cambio en 5 min, media, mínimo y máximo del periodo |
| F | Noche | Número tenue en ámbar, para no molestar a oscuras |
| G | Termómetro | Columna que sube con la glucosa, con las marcas de los límites |
| H | Reloj | La hora en grande y la glucosa debajo |
| I | Semáforo | Rojo, verde o amarillo según el estado, con el número debajo |
| J | Matriz LED | Número de puntos tipo panel LED y gráfica del periodo |
| K | Reloj de agujas | Reloj analógico con el aro del color del estado y la glucosa al lado |
| L | Barras | Glucosa arriba y barras del periodo con las líneas de los límites |
| M | Terminal retro | Estilo pantalla de ordenador antiguo: tendencia, cambio, % en rango y mín/máx |
| N | Cara | Una cara que cambia según el estado, con el número al lado |
| O | Neón | Número tipo tubo de neón y la curva de las últimas horas |

![Diseños G, H, I y J](docs/img/10-disenos-nuevos.png)

![Diseño K, reloj de agujas](docs/img/11-reloj-agujas.png)

![Diseños L, M, N y O](docs/img/12-disenos-L-O.png)

En ajustes puedes elegir un **diseño de noche** distinto (cualquiera de los 16): en las horas de noche cambia solo a ese. La luz baja sola de noche con todos los diseños.

Todas las gráficas enseñan el periodo que elijas en ajustes (de 3 a 24 horas). Si el aparato estuvo apagado o sin WiFi más de 20 minutos, la gráfica deja ese hueco en blanco.

### Tarjeta microSD (opcional)

Las dos placas tienen una ranura para tarjeta microSD. Si pones una, la gráfica **no se pierde** al apagar o reiniciar:

- Cada lectura se guarda en la carpeta **`glucosa`** de la tarjeta, un archivo por día (`2026-12-04.csv`) con tres columnas separadas por punto y coma: `unix;fecha_hora;mg_dl`. Se abre con Excel.
- Al encender, el medidor lee los dos últimos días y redibuja la gráfica de las últimas 24 horas.
- Usa una tarjeta de hasta 32 GB formateada en **FAT32**. Ocupa unos 50 KB al día, así que cabe muchos años.
- Sin tarjeta funciona igual, pero la gráfica empieza de cero cada vez que se enciende. Si la pones con el aparato encendido, la detecta en 5 minutos.
- Más detalles (cómo formatearla, qué guarda) en la [guía, paso 6.1](docs/GUIA-MONTAJE.md#61-tarjeta-microsd-opcional).

### Batería

La placa trae un cargador (TP4054, unos 290 mA) para una batería LiPo de 3,7 V en el conector de 1,25 mm, y lleva la tensión de la batería al **pin 34** a través de un divisor 2:1. Arriba, en todos los diseños, sale un icono con el porcentaje:

- Verde; amarillo por debajo del 35 %; rojo por debajo del 15 %.
- Rayo = enchufada al USB. Cuando termina de cargar pone **"llena"**.
- Icono vacío con **"--"** = no se detecta batería (se puede ocultar en ajustes).

El chip cargador no avisa al ESP32 de si está cargando, así que "cargando" o "llena" se deduce de cómo sube o baja la tensión (puede tardar unos minutos). En el monitor serie, los primeros 5 minutos, sale la medida del pin 34.

### Colores y avisos

| Estado | Pantalla / LED | Sonido |
|---|---|---|
| En rango | Verde | — |
| Por encima del objetivo | Amarillo | — |
| Alta (por encima del límite) | Naranja / LED rojo | 1 pitido cada 2 min (no de noche) |
| Baja | Rojo parpadeando | 3 pitidos cada 30 s |
| Baja urgente | Rojo parpadeando | 4 pitidos cada 2 s |
| Bajando rápido (< 120) | Aviso | 2 pitidos cada minuto |
| Dato viejo (> 15 min) o sin WiFi | LED azul | 1 pitido cada 5 min (no de noche) |

De noche baja el brillo, el LED se apaga si todo va bien y no suenan los avisos de "alta" ni "sin datos". Las bajas suenan siempre.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| El cargador no ve la placa | Otro cable USB (muchos solo cargan) e instala el driver CH340. |
| "Failed to connect" al cargar | Mantén pulsado BOOT al empezar, o baja la velocidad a 115200. |
| El SHA-256 no coincide | El `.fw` está dañado o no es el oficial. Descárgalo otra vez. No lo cargues. |
| Pantalla en blanco o con colores raros | Comprueba que has elegido bien la placa (2,8" o 4,0") en el cargador. |
| "Email o clave incorrectos" | Comprueba la cuenta seguidora entrando en la app LibreLinkUp. |
| "Error 403: sube LLU_VERSION" | Pon en ajustes la versión actual de la app LibreLinkUp. |
| "Sin conexion: acepta invitacion" | Acepta la invitación y las condiciones en la app LibreLinkUp. |
| Hora equivocada | El firmware usa la hora de España peninsular (con horario de verano). |
| Toques falsos o entra solo en ajustes (2,8") | Actualiza a la 1.6.0 o posterior, que corrige el táctil de esa placa. |
| "No hay tarjeta" en ajustes | Usa una microSD de hasta 32 GB en FAT32 y apaga y enciende la placa. |
| Cuenta de otro país | El medidor empieza por el servidor europeo de LibreView y cambia solo al de tu región. |

## Privacidad

- El firmware publicado no lleva ningún dato personal: el WiFi y la cuenta se escriben desde el móvil.
- Las credenciales se guardan solo en la memoria de tu placa (Preferences) y se envían únicamente a los servidores de LibreView por HTTPS.

## Créditos

- Autor: **Raúl Ortega Bravo ©2026** (aparece en letra pequeña en todas las pantallas)

- [LovyanGFX](https://github.com/lovyan03/LovyanGFX) de lovyan03
- [ArduinoJson](https://arduinojson.org/) de Benoit Blanchon
- [esptool](https://github.com/espressif/esptool) y [pyserial](https://github.com/pyserial/pyserial), que usa el cargador
- [Arduino core para ESP32](https://github.com/espressif/arduino-esp32) y ESP-IDF de Espressif
- La comunidad que ha documentado la API no oficial de LibreLinkUp

## Licencia

**Puedes usarlo y copiarlo, pero siempre nombrando al autor:** "Medidor de glucosa doméstico" por **Raúl Ortega Bravo ©2026**. Detalles en [LICENSE](LICENSE):

- Firmware compilado, documentación e imágenes: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es) (atribución obligatoria).
- Cargador: MIT, que obliga a conservar el aviso de copyright con el nombre del autor.
- El código fuente del firmware no se publica.
- El firmware incluye bibliotecas de terceros con sus propias licencias: Arduino core para ESP32 (LGPL-2.1), ESP-IDF (Apache-2.0), LovyanGFX (FreeBSD) y ArduinoJson (MIT).

Úsalo bajo tu propia responsabilidad (ver aviso de arriba).
