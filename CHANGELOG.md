# Historial de versiones

Cada versión se publica para las dos placas: `-placa28.fw` (2,8", E32R28T) y `-placa40.fw` (4,0", E32R40T / Freenove FNK0103). El SHA-256 de cada archivo está en [`firmware/SHA256SUMS.txt`](firmware/SHA256SUMS.txt).

## 1.6.0 (2026-12-05)

- **Grabación en tarjeta microSD** (opcional): cada lectura se guarda en `/glucosa/AAAA-MM-DD.csv` (FAT32, hasta 32 GB). Al encender se recuperan las últimas 24 horas y la gráfica no empieza de cero. Sin tarjeta funciona como antes.
- **Periodo de la gráfica a elegir** en ajustes: 3, 6, 9, 12, 15, 18, 21 o 24 horas. Media, mínimo, máximo y % en rango usan el mismo periodo.
- Nuevo apartado **Tarjeta SD** en la página de ajustes.
- **Placa de 2,8": arreglado el táctil**, que podía dar toques falsos y hacer que entrara solo en ajustes y se reiniciara.
- Archivos: `medidor-glucosa-v1.6.0-placa28.fw` y `medidor-glucosa-v1.6.0-placa40.fw`
  (4,0": SHA-256 `acc85aa8caa68aeae62a6ac6fe722bcefa384737bcb684339ae55935204eaf71`)

## 1.5.0 (2026-12-03)

- Compatible con la placa de **4,0"** (E32R40T / Freenove FNK0103), además de la de 2,8". Hay un firmware para cada placa.
- El cargador pregunta la placa, busca solo el firmware más nuevo para ella y no deja cargar el de la otra.

## 1.4.0 (2026-12-02)

- Cuatro diseños nuevos: **L Barras**, **M Terminal retro**, **N Cara** y **O Neón** (16 en total).

## 1.3.1 (2026-12-02)

- Diseño H (Reloj): los dos puntos quedan centrados entre horas y minutos.

## 1.3.0 (2026-12-01)

- Nuevo diseño **K Reloj de agujas** (12 en total).
- **Diseño de noche** a elegir entre todos los diseños (sustituye a "usar F de noche"). La luz baja sola de noche con cualquier diseño.

## 1.2.0 (2026-12-01)

- Cuatro diseños nuevos: **G Termómetro**, **H Reloj**, **I Semáforo** y **J Matriz LED** (11 en total).

## 1.1.0 (2026-12-01)

- En ajustes, el WiFi se elige de una **lista de redes cercanas** con su señal.
- La versión del firmware sale al pie de la página de ajustes.
