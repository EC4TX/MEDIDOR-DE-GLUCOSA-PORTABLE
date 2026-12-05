# Guía paso a paso: montar el medidor de glucosa

Esta guía te lleva desde la caja de la placa hasta tener la glucosa en la pantalla. Calcula unos 30 minutos la primera vez. No hace falta soldar.

> [!WARNING]
> **No es un dispositivo médico.** Confirma siempre en la app LibreLink o con un glucómetro antes de tomar cualquier decisión.

**Índice**

0. [Qué necesitas](#paso-0--qué-necesitas)
1. [Preparar el ordenador](#paso-1--preparar-el-ordenador)
2. [Descargar el cargador y el firmware](#paso-2--descargar-el-cargador-y-el-firmware)
3. [Cargar el firmware en la placa](#paso-3--cargar-el-firmware-en-la-placa)
4. [Crear la cuenta seguidora de LibreLinkUp](#paso-4--crear-la-cuenta-seguidora-de-librelinkup)
5. [Configurar el medidor desde el móvil](#paso-5--configurar-el-medidor-desde-el-móvil)
6. [Colocarlo en casa](#paso-6--colocarlo-en-casa)
7. [Uso diario](#paso-7--uso-diario)
8. [Si algo falla](#paso-8--si-algo-falla)

---

## Cómo funciona

![Del sensor a la pantalla](img/01-como-funciona.png)

El medidor no se conecta al sensor. Lee el último dato de la nube de Abbott a través de **LibreLinkUp**, igual que haría un familiar con la app en su móvil. Por eso tu móvil con LibreLink tiene que estar cerca del sensor y con internet.

---

## Paso 0 · Qué necesitas

| Cantidad | Pieza | Notas |
|---|---|---|
| 1 | Placa **ESP32-32E de 2,8"** (LCDwiki **E32R28T**) **o de 4,0"** (LCDwiki **E32R40T** / Freenove **FNK0103**) | La de 2,8" se compra como "2.8 inch ESP32-32E display" o "Cheap Yellow Display 2.8". La de 4,0" pone por detrás "4.0\" LCD Display ESP32-32E 320x480". Las dos valen; solo cambia el firmware. |
| 1 | Cable USB de **datos** | Del conector que traiga tu placa. Ojo: algunos cables solo cargan. |
| 1 | Cargador de móvil de 5 V / 1 A | Para dejarlo enchufado en casa. |
| 1 | Tarjeta microSD de hasta 32 GB (opcional) | Para guardar las lecturas y no perder la gráfica al apagarlo. Ver paso 6.1. |
| 1 | Altavoz pequeño de 8 Ω, 0,5–1 W (opcional) | Con conector de 2 pines de 1,25 mm para el puerto `SPEAK`. Muchas placas lo traen en la caja. |
| 1 | Ordenador con Windows (desde 7), Mac o Linux | Solo para cargar el firmware. |
| — | Tu móvil con **LibreLink** y el sensor Libre 2 funcionando | |

![La placa por delante y por detrás](img/02-placa.png)

Fíjate en cuatro cosas de la placa:

1. **USB**: por aquí se programa y se alimenta.
2. **BOOT**: hace lo mismo que tocar la pantalla (toque corto o mantener 3 s).
3. **SPEAK**: conector del altavoz (opcional).
4. **LED RGB**: se enciende de colores según la glucosa.

### Si vas a poner altavoz

Con la placa **desenchufada**, mete el conector del altavoz en `SPEAK`. Solo entra en una posición; no hagas fuerza. Si no pones altavoz, el medidor funciona igual pero solo avisa con la pantalla y el LED.

---

## Paso 1 · Preparar el ordenador

El medidor se programa con el **cargador**, un pequeño programa en Python que va en la carpeta `cargador/` de este repositorio. No necesitas Arduino IDE.

### 1.1 Instalar Python

- **Windows 10 / 11, Mac o Linux**: instala Python 3.10 o más nuevo desde python.org.
- **Windows 7**: instala **Python 3.8.10**, que es la última versión que funciona en Windows 7.

En Windows, al instalar, marca la casilla **"Add Python to PATH"**.

### 1.2 Instalar el driver USB de la placa

La placa lleva un chip **CH340** para hablar por USB. Windows 10 y 11 suelen instalar el driver solos; en **Windows 7 hay que instalarlo a mano**:

- CH340 / CH341: <https://www.wch-ic.com/downloads/CH341SER_EXE.html>
- Si tu placa lleva CP210x: <https://www.silabs.com/developer-tools/usb-to-uart-bridge-vcp-drivers>

Conecta la placa y comprueba que aparece en el Administrador de dispositivos:

![Administrador de dispositivos](img/04-administrador-dispositivos.png)

En Mac y Linux normalmente no hace falta nada. En Linux, si da error de permisos, añade tu usuario al grupo `dialout` y vuelve a iniciar sesión.

---

## Paso 2 · Descargar el cargador y el firmware

1. En la página de GitHub del proyecto pulsa el botón verde **Code → Download ZIP** y descomprímelo.
2. Dentro tienes:
   - `cargador/`: el programa de carga.
   - `firmware/`: el firmware compilado (`medidor-glucosa-vX.Y.Z.fw`), su `SHA256SUMS.txt` y `versiones.json`.
   - Usa siempre el `.fw` con la versión más alta (está en `versiones.json` y en `CHANGELOG.md`).
3. **Solo la primera vez**, instala lo que necesita el cargador:
   - **Windows**: doble clic en `cargador/instalar.bat`.
   - **Mac / Linux**: abre una terminal en la carpeta `cargador` y escribe `python3 -m pip install -r requirements.txt`.

---

## Paso 3 · Cargar el firmware en la placa

1. Conecta la placa al ordenador con el cable USB. **Cierra Arduino IDE** o cualquier otro programa que use el puerto.
2. Abre el cargador:
   - **Windows**: doble clic en `cargador/cargar.bat`.
   - **Mac / Linux**: `python3 cargador_glucosa.py`
3. Rellena la ventana:

   ![Ventana del cargador](img/03-cargador.png)

   1. **Tu placa**: elige la de 2,8" o la de 4,0" (mira lo que pone por detrás). El cargador busca solo en `firmware/` el firmware más nuevo para esa placa.
   2. **Puerto USB**: elige el de la placa (sale primero y pone CH340 o CP210x). Si no sale ninguno, el cargador te dice qué driver instalar. Pulsa **Actualizar** después de enchufarla.
   3. **Archivo .fw**: ya sale relleno. Si no, pulsa **Examinar...** y elige en `firmware/` el que termina en `-placa28.fw` (2,8") o `-placa40.fw` (4,0").
   4. El cargador comprueba el archivo y debe salir todo en **verde**:
      - que es para **tu placa** (si no lo es, no deja cargarlo),
      - que su **SHA-256** coincide con el publicado en `SHA256SUMS.txt`,
      - que cada trozo del firmware coincide con su SHA-256,
      - y que el binario es para un ESP32 y no está dañado.

      Si lo descargaste suelto, copia en *SHA-256 publicado* el código que pone en GitHub (en `firmware/SHA256SUMS.txt`). **Si algo sale en rojo, no lo cargues.**
4. Pulsa **CARGAR FIRMWARE** y espera a que la barra llegue al final y salga **"Firmware X.Y.Z cargado y verificado"**. Tarda menos de un minuto. No desconectes la placa mientras tanto.

Al terminar, la placa se reinicia. La primera vez, como aún no tiene datos, entra sola en **modo ajustes** (paso 5).

> **Actualizar más adelante:** repite el paso 3 con el `.fw` nuevo. **Tus ajustes (WiFi, cuenta, límites) se conservan**, porque el firmware no toca la zona donde se guardan. Si quieres empezar de cero, marca *Borrar ajustes guardados*.

El cargador apunta cada carga (fecha, versión, MAC de la placa y SHA-256) en el archivo `medidor_glucosa_historial.csv` de tu carpeta de usuario, para que sepas qué versión tiene cada placa.

### Sin ventana (línea de comandos)

```
python cargador_glucosa.py --listar-puertos
python cargador_glucosa.py --placa 4.0 --solo-verificar
python cargador_glucosa.py --placa 4.0 --puerto COM3
python cargador_glucosa.py --placa 2.8 --puerto COM3 --archivo ..\firmware\medidor-glucosa-v1.6.0-placa28.fw
```

`--placa` es `2.8` o `4.0`. Sin `--archivo`, usa el firmware más nuevo para esa placa. Otras opciones: `--sha256 CODIGO` para comprobar contra un SHA-256 concreto, `--baudios 115200` si la carga falla y `--borrar-ajustes`.

---

## Paso 4 · Crear la cuenta seguidora de LibreLinkUp

El medidor necesita su propia cuenta de LibreLinkUp que "siga" tu glucosa. Así no usa tu cuenta principal de LibreLink.

![Pasos para la cuenta seguidora](img/05-librelinkup.png)

1. **Crea un correo nuevo** solo para el medidor (cualquier proveedor gratuito).
2. En **tu móvil**, abre **LibreLink** → menú ☰ → **Conectar aplicaciones** → **LibreLinkUp** → **Añadir conexión**. Pon tu nombre y el correo nuevo.
3. En cualquier móvil, instala **LibreLinkUp**, regístrate con el correo nuevo, abre la invitación y **acepta** la conexión y las condiciones de uso.
4. Comprueba que en LibreLinkUp ves tu glucosa. Si la ves, el medidor también podrá.

---

## Paso 5 · Configurar el medidor desde el móvil

Con la placa encendida en modo ajustes verás esto (el LED se pone morado):

![Pantalla del modo ajustes](img/06-pantalla-ajustes.png)

1. Con la cámara del móvil, **escanea el código QR**. El móvil se conecta al WiFi `Glucosa-Casa`.
   *(O conéctate a mano a ese WiFi con la clave que aparece.)*
2. Normalmente se abre sola la página de ajustes. Si no, abre el navegador y ve a **`http://192.168.4.1`**.
3. Rellena la página:

   <img src="img/07-pagina-ajustes.png" alt="Página de ajustes en el móvil" width="320">

   | Campo | Qué poner |
   |---|---|
   | Nombre de la red / Clave del WiFi | Tu WiFi de casa. **Tiene que ser de 2,4 GHz**: la placa no ve redes de 5 GHz. |
   | Correo / Contraseña | Los de la **cuenta seguidora** del paso 4. |
   | Límites | Baja urgente, baja, fin del objetivo y alta, en mg/dL. Por defecto 55, 70, 180 y 250. |
   | Noche y brillo | Horas en las que baja el brillo y no pita por "alta" ni "sin datos". |
   | Diseño y diseño de noche | Cómo quieres ver la pantalla de día y de noche (ver paso 7). |
   | Periodo de la gráfica | Cuántas horas enseña la gráfica: 3, 6, 9, 12, 15, 18, 21 o 24. |
   | Versión de LibreLinkUp | Déjala como está salvo que la pantalla diga "Error 403". |

4. Pulsa **Guardar y reiniciar**. La placa se conecta a tu WiFi y en uno o dos minutos aparece tu glucosa.

Si te equivocas, mantén pulsada la pantalla 3 segundos para volver a esta página. Las contraseñas que dejes en blanco se conservan.

---

## Paso 6 · Colocarlo en casa

- **Opcional, recomendado:** mete una tarjeta microSD (ver [6.1](#61-tarjeta-microsd-opcional)) para que la gráfica no se pierda al apagarlo.
- Enchúfalo con el cargador de móvil en un sitio visible: salón, cocina o mesilla.
- Comprueba que llega bien el WiFi en ese sitio. Si la pantalla dice "Sin WiFi" a menudo, acércalo al router.
- Para una caja, busca en Thingiverse o Printables una carcasa para "ESP32 2.8 Cheap Yellow Display" (o "4.0" si tienes la grande). Deja libre la ranura de la microSD si la usas. Deja libre el agujero del altavoz y el acceso al USB.


### 6.1 Tarjeta microSD (opcional)

Desde la versión **1.6.0** el medidor puede guardar cada lectura en una tarjeta microSD. Así, si se va la luz o lo desenchufas, al encenderlo otra vez **vuelve a pintar la gráfica de las últimas 24 horas** en vez de empezar vacía. Sin tarjeta funciona igual que siempre.

**Qué tarjeta usar**

- microSD de **hasta 32 GB** (las SDHC normales). Las de 64 GB o más vienen en exFAT y no valen salvo que las formatees en FAT32.
- Formateada en **FAT32**. En Windows: clic derecho en la tarjeta → *Formatear* → *Sistema de archivos: FAT32*. Ojo, se borra todo lo que tenga.
- Gasta muy poco: unos 50 KB al día, así que una tarjeta de 1 GB ya da para años.

**Cómo ponerla**

1. Desenchufa la placa.
2. Mete la tarjeta en la ranura **microSD** de la parte de atrás, con los contactos hacia la placa, hasta que haga clic.
3. Enchufa la placa. Si la pones con el aparato encendido, la detecta sola en unos 5 minutos.

Para comprobar que la ve, entra en ajustes (mantén pulsada la pantalla 3 segundos). En el apartado **Tarjeta SD** debe poner *"Tarjeta lista"* y cuántas lecturas tiene de las últimas 24 horas.

**Qué guarda**

En la tarjeta aparece una carpeta **`glucosa`** con un archivo por día, por ejemplo `glucosa/2026-12-05.csv`:

```
unix;fecha_hora;mg_dl
1796505720;2026-12-05 22:22:00;108
1796505780;2026-12-05 22:23:00;110
```

Se abre con Excel o LibreOffice (separador punto y coma). La hora es la de España peninsular. Los archivos no se borran solos: si algún día quieres liberar espacio, borra los días antiguos desde el ordenador.

**Periodo de la gráfica**

En ajustes, **Periodo de la gráfica**, eliges cuánto tiempo enseñan las gráficas: 3, 6, 9, 12, 15, 18, 21 o 24 horas. La media, el mínimo, el máximo y el % en rango de los diseños se calculan sobre ese mismo periodo. Para ver más de unas horas nada más encender, hace falta la tarjeta: sin ella la gráfica se va llenando poco a poco desde que arranca.

---

## Paso 7 · Uso diario

![Cómo se usa](img/08-uso.png)

| Acción | Qué hace |
|---|---|
| **Un toque** en la pantalla | Pasa al siguiente diseño. |
| **Un toque con la alarma sonando** | Silencia 30 minutos (10 si es baja urgente). Otro toque quita el silencio. |
| **Mantener 3 segundos** (pantalla o botón BOOT) | Modo ajustes. |

### Los 16 diseños

![Diseños 0 a F](img/09-disenos.png)

![Diseños G a J](img/10-disenos-nuevos.png)

![Diseño K, reloj de agujas](img/11-reloj-agujas.png)

![Diseños L a O](img/12-disenos-L-O.png)

De izquierda a derecha y de arriba abajo, en la primera imagen: **Original**, **A Anillo**, **B Fondo de color**, **C Gráfica grande**, **D Velocímetro**, **E Panel de datos** y **F Noche**. En la segunda imagen, **G Termómetro**, **H Reloj**, **I Semáforo** y **J Matriz LED**. En la tercera, **K Reloj de agujas**. En la cuarta, **L Barras**, **M Terminal retro**, **N Cara** y **O Neón**. El diseño elegido se recuerda aunque desenchufes la placa. En ajustes puedes elegir un **diseño de noche** (cualquiera de los 16), que se pone solo en las horas de noche. La luz baja sola de noche con todos.

### Qué significan los colores y pitidos

| Estado | Color | Sonido |
|---|---|---|
| En rango | Verde | — |
| Por encima del objetivo | Amarillo | — |
| Alta | Naranja (LED rojo) | 1 pitido cada 2 min, no de noche |
| Bajando rápido (por debajo de 120) | Aviso en pantalla | 2 pitidos cada minuto |
| Baja | Rojo parpadeando | 3 pitidos cada 30 s |
| Baja urgente | Rojo parpadeando | 4 pitidos cada 2 s |
| Dato de hace más de 15 min, o sin WiFi | LED azul | 1 pitido cada 5 min, no de noche |

Las bajas suenan siempre, también de noche.

---

## Paso 8 · Si algo falla

| Lo que ves | Qué hacer |
|---|---|
| El cargador dice "Falta esptool" o "Falta pyserial" | Ejecuta `instalar.bat` (paso 2.3). |
| El SHA-256 no coincide | El archivo está dañado o no es el oficial. Descárgalo otra vez de GitHub. **No lo cargues.** |
| "Failed to connect" o se queda en "Connecting..." | Mantén pulsado **BOOT** en la placa al empezar la carga, o baja la velocidad a 115200. |
| "Could not open port" | Cierra Arduino IDE o el monitor serie, y comprueba el número COM. |
| No aparece ningún puerto | Prueba otro cable USB e instala el driver CH340 o CP210x (paso 1.2). |
| Pantalla en blanco, negra o con colores raros | Comprueba que cargaste el firmware de tu placa: `-placa28.fw` para la de 2,8" y `-placa40.fw` para la de 4,0". |
| "Email o clave incorrectos" | Entra en la app LibreLinkUp con esa cuenta para comprobarla. |
| "Error 403: sube LLU_VERSION" | En ajustes, pon la versión actual de la app LibreLinkUp (la ves en la tienda de apps). |
| "Sin conexion: acepta invitacion" | Acepta la invitación en la app LibreLinkUp (paso 4.3). |
| "Acepta terminos en LibreLinkUp" | Abre la app LibreLinkUp con la cuenta seguidora y acepta las condiciones nuevas. |
| "Bloqueado: espera 5 min" | Demasiados intentos. Espera; reintenta solo. |
| "SIN WIFI" | Comprueba que la red es de 2,4 GHz y que la clave es correcta (modo ajustes). |
| Hora mal | El firmware usa la hora de España peninsular (con cambio de verano). |
| El dato se queda viejo | Mira si tu móvil con LibreLink tiene internet y el sensor está conectado. |
| En ajustes pone "No hay tarjeta" | Comprueba que es de 32 GB o menos y está en FAT32, y que entra hasta el fondo. Apaga y enciende la placa. |
| La gráfica empieza vacía al encender | Sin tarjeta SD es normal. Con tarjeta, mira el apartado Tarjeta SD de los ajustes. |
| La gráfica tiene un hueco | El aparato estuvo apagado o sin WiFi más de 20 minutos. |
| Toques falsos o entra solo en ajustes (placa de 2,8") | Actualiza a la 1.6.0 o posterior, que corrige el táctil de esa placa. |

---

### Sobre las imágenes

Las ilustraciones de esta guía son esquemas, no fotos. La de la pantalla de ajustes y la de la página del móvil reproducen lo que muestra el programa; los datos que salen en ellas son de ejemplo. Puedes añadir fotos de tu propio montaje en `docs/img/` y enlazarlas aquí.

---

© 2026 Raúl Ortega Bravo · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es): puedes usar esta guía nombrando al autor.
