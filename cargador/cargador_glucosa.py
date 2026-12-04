#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CARGADOR DE FIRMWARE - Medidor de glucosa doméstico
(placas ESP32-32E de 2,8" E32R28T y de 4,0" E32R40T / Freenove FNK0103)

Carga un archivo .fw en la placa por USB, comprobando antes que el archivo
es correcto (SHA-256) y que la placa es la adecuada.

  Con ventana:      python cargador_glucosa.py
  Sin ventana:      python cargador_glucosa.py --placa 4.0 --puerto COM3 --archivo medidor-glucosa-v1.5.0-placa40.fw
  El más nuevo:     python cargador_glucosa.py --placa 4.0 --puerto COM3   (busca el .fw en la carpeta firmware)
  Ver puertos:      python cargador_glucosa.py --listar-puertos
  Solo comprobar:   python cargador_glucosa.py --archivo X.fw --solo-verificar

Necesita Python 3.8 o superior y:  pip install -r requirements.txt
NO ES UN DISPOSITIVO MÉDICO.

Copyright (c) 2026 Raúl Ortega Bravo. Licencia MIT (ver LICENSE).
Si lo usas o lo modificas, conserva este aviso con el nombre del autor.
"""
from __future__ import print_function

import argparse
import csv
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
import zipfile

VERSION_CARGADOR = "1.1.0"
PRODUCTO = "medidor-glucosa"
FORMATOS_ADMITIDOS = (1,)
BAUDIOS = ("460800", "921600", "230400", "115200")
# Placas admitidas: id (el que lleva el .fw en "placa_id") y nombre que se ve.
# Un .fw antiguo sin "placa_id" es de la 2,8".
PLACAS = [
    ("2.8", "2,8\"  -  ESP32-32E 240x320 (LCDwiki E32R28T)"),
    ("4.0", "4,0\"  -  ESP32-32E 320x480 (LCDwiki E32R40T / Freenove FNK0103)"),
]
NOMBRE_PLACA = dict(PLACAS)
HISTORIAL = os.path.join(os.path.expanduser("~"), "medidor_glucosa_historial.csv")

# Chips USB-serie habituales en placas ESP32  (VID, PID): (nombre, enlace del driver)
DRV_CH340 = "https://www.wch-ic.com/downloads/CH341SER_EXE.html"
DRV_CP210X = "https://www.silabs.com/developer-tools/usb-to-uart-bridge-vcp-drivers"
DRV_FTDI = "https://ftdichip.com/drivers/vcp-drivers/"
CHIPS_USB = {
    (0x1A86, 0x7523): ("CH340", DRV_CH340),
    (0x1A86, 0x7522): ("CH340K", DRV_CH340),
    (0x1A86, 0x5523): ("CH341", DRV_CH340),
    (0x1A86, 0x55D4): ("CH9102", "https://www.wch-ic.com/downloads/CH9102_EXE.html"),
    (0x1A86, 0x55D3): ("CH343", "https://www.wch-ic.com/downloads/CH343SER_EXE.html"),
    (0x10C4, 0xEA60): ("CP210x", DRV_CP210X),
    (0x0403, 0x6001): ("FTDI", DRV_FTDI),
    (0x0403, 0x6015): ("FTDI", DRV_FTDI),
    (0x303A, 0x1001): ("USB nativo ESP32", ""),
}

AYUDA_DRIVERS = (
    "No se ve ninguna placa conectada.\n\n"
    "1. Prueba otro cable USB: muchos solo cargan y no pasan datos.\n"
    "2. Instala el driver del chip USB de la placa (en Windows 7 es obligatorio):\n"
    "   - CH340 / CH341 (el mas habitual en estas placas):\n     " + DRV_CH340 + "\n"
    "   - CP210x:\n     " + DRV_CP210X + "\n"
    "3. Desenchufa y vuelve a enchufar la placa y pulsa 'Actualizar'.\n"
    "En Windows puedes mirarlo en Administrador de dispositivos -> Puertos (COM y LPT)."
)


class ErrorFirmware(Exception):
    pass


# =============================================================== comprobaciones
def sha256(b):
    return hashlib.sha256(b).hexdigest()


def sha256_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def longitud_imagen_esp(d):
    if len(d) < 24 or d[0] != 0xE9:
        raise ErrorFirmware("no es una imagen ESP32 valida")
    pos = 24
    for _ in range(d[1]):
        if pos + 8 > len(d):
            raise ErrorFirmware("imagen cortada")
        pos += 8 + struct.unpack_from("<I", d, pos + 4)[0]
    pos += 15 - (pos % 16) + 1
    if d[23] == 1:
        pos += 32
    return pos


def comprobar_imagen_esp(nombre, d):
    """Comprueba la cabecera y, si lo lleva, el SHA-256 que el compilador pone al final."""
    largo = longitud_imagen_esp(d)
    if largo != len(d):
        raise ErrorFirmware("%s: tamano incorrecto (%d en vez de %d)" % (nombre, len(d), largo))
    chip_id = struct.unpack_from("<H", d, 12)[0]
    if chip_id != 0:   # 0 = ESP32 clasico
        raise ErrorFirmware("%s: es para otro chip (id %d), no para ESP32" % (nombre, chip_id))
    if d[23] == 1 and hashlib.sha256(d[:-32]).digest() != d[-32:]:
        raise ErrorFirmware("%s: el SHA-256 interno no cuadra (archivo danado)" % nombre)
    return d[23] == 1


def buscar_sha_publicado(ruta_fw):
    """Busca el .fw en un SHA256SUMS.txt junto al archivo (como en GitHub)."""
    nombre = os.path.basename(ruta_fw)
    for cand in ("SHA256SUMS.txt", "SHA256SUMS", nombre + ".sha256"):
        r = os.path.join(os.path.dirname(os.path.abspath(ruta_fw)), cand)
        if os.path.isfile(r):
            with io.open(r, encoding="utf-8", errors="replace") as f:
                for linea in f:
                    partes = linea.strip().split()
                    if len(partes) >= 2 and partes[-1].lstrip("*") == nombre:
                        return partes[0].lower(), cand
                    if len(partes) == 1 and re.match(r"^[0-9a-fA-F]{64}$", partes[0]):
                        return partes[0].lower(), cand
    return None, None


def placa_del_fw(manifest):
    return manifest.get("placa_id") or "2.8"


def carpetas_firmware():
    """Sitios donde puede estar la carpeta firmware (junto al programa o al .exe)."""
    bases = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
    if getattr(sys, "frozen", False):
        bases.insert(0, os.path.dirname(os.path.abspath(sys.executable)))
    res = []
    for b in bases:
        for c in (os.path.join(b, "firmware"), os.path.join(b, "..", "firmware"),
                  os.path.join(b, "..", "..", "firmware"), b):
            c = os.path.normpath(c)
            if c not in res and os.path.isfile(os.path.join(c, "versiones.json")):
                res.append(c)
    return res


def version_tupla(v):
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def buscar_fw_mas_nuevo(placa_id):
    """Busca en versiones.json el .fw mas nuevo para esa placa. Devuelve (ruta, version) o (None, None)."""
    for carpeta in carpetas_firmware():
        try:
            with io.open(os.path.join(carpeta, "versiones.json"), encoding="utf-8") as f:
                versiones = json.load(f).get("versiones", [])
        except (IOError, OSError, ValueError):
            continue
        for v in sorted(versiones, key=lambda x: version_tupla(x.get("version")), reverse=True):
            archivos = v.get("archivos")
            if archivos is None and v.get("archivo"):          # formato antiguo: solo 2,8"
                archivos = [{"placa": "2.8", "archivo": v["archivo"]}]
            for a in archivos or []:
                ruta = os.path.join(carpeta, a.get("archivo", ""))
                if a.get("placa") == placa_id and os.path.isfile(ruta):
                    return ruta, v.get("version")
    return None, None


def verificar_fw(ruta, sha_esperado=None, placa=None):
    """Abre el .fw y lo comprueba todo. Devuelve (manifest, trozos, informe).
    Si se indica placa ("2.8" o "4.0"), el .fw tiene que ser para esa placa."""
    informe = []
    if not ruta or not os.path.isfile(ruta):
        raise ErrorFirmware("No encuentro el archivo")
    if not ruta.lower().endswith(".fw"):
        informe.append(("aviso", "El archivo no termina en .fw"))
    sha_fw = sha256_archivo(ruta)
    informe.append(("info", "SHA-256 del archivo: " + sha_fw))

    # 1. comparar con el publicado
    publicado, origen = (sha_esperado.strip().lower(), "escrito a mano") if sha_esperado else buscar_sha_publicado(ruta)
    if publicado:
        if publicado != sha_fw:
            raise ErrorFirmware("El SHA-256 NO coincide con el publicado (%s).\n"
                                "Esperado: %s\nArchivo:  %s\n"
                                "El archivo esta danado o no es el oficial. No lo cargues." % (origen, publicado, sha_fw))
        informe.append(("ok", "Coincide con el SHA-256 publicado (%s)" % origen))
    else:
        informe.append(("aviso", "No hay SHA256SUMS.txt junto al archivo: compara el SHA-256 con el de GitHub"))

    # 2. contenido
    try:
        z = zipfile.ZipFile(ruta)
    except zipfile.BadZipfile:
        raise ErrorFirmware("El archivo no es un firmware .fw valido (o esta danado)")
    with z:
        if z.testzip() is not None:
            raise ErrorFirmware("El archivo .fw esta danado (fallo de CRC)")
        try:
            manifest = json.loads(z.read("manifest.json").decode("utf-8"))
        except (KeyError, ValueError):
            raise ErrorFirmware("Falta manifest.json o esta mal")
        if manifest.get("producto") != PRODUCTO:
            raise ErrorFirmware("Este firmware no es del medidor de glucosa (%s)" % manifest.get("producto"))
        if manifest.get("formato") not in FORMATOS_ADMITIDOS:
            raise ErrorFirmware("Formato %s no admitido: actualiza el cargador" % manifest.get("formato"))
        if manifest.get("chip") != "esp32":
            raise ErrorFirmware("Firmware para otro chip: %s" % manifest.get("chip"))
        pf = placa_del_fw(manifest)
        if placa and pf != placa:
            raise ErrorFirmware("Este firmware es para la placa de %s\" y has elegido la de %s\".\n"
                                "Elige el archivo que termina en -placa%s.fw (o cambia la placa elegida)."
                                % (pf.replace(".", ","), placa.replace(".", ","), placa.replace(".", "")))
        if placa:
            informe.append(("ok", "Es para tu placa (%s\")" % pf.replace(".", ",")))

        trozos = []
        conjunto = b""
        for t in manifest.get("trozos", []):
            nombre = t["archivo"]
            if "/" in nombre or "\\" in nombre or nombre.startswith("."):
                raise ErrorFirmware("Nombre de trozo no permitido: %s" % nombre)
            datos = z.read(nombre)
            if len(datos) != t["tam"] or sha256(datos) != t["sha256"]:
                raise ErrorFirmware("%s: el SHA-256 no coincide con el manifiesto" % nombre)
            off = int(t["offset"], 16)
            if off < 0x1000 or off + len(datos) > 16 * 1024 * 1024:
                raise ErrorFirmware("%s: direccion %s no valida" % (nombre, t["offset"]))
            if nombre in ("bootloader.bin", "app.bin"):
                con_hash = comprobar_imagen_esp(nombre, datos)
                if con_hash:
                    informe.append(("ok", "%s: SHA-256 interno correcto" % nombre))
            trozos.append((nombre, off, datos))
            conjunto += datos
        if not trozos or "app.bin" not in [n for n, _, _ in trozos]:
            raise ErrorFirmware("El firmware no lleva la aplicacion")
        if sha256(conjunto) != manifest.get("sha256_firmware"):
            raise ErrorFirmware("El SHA-256 total del firmware no coincide")
        # que no se pisen
        orden = sorted(trozos, key=lambda x: x[1])
        for a, b in zip(orden, orden[1:]):
            if a[1] + len(a[2]) > b[1]:
                raise ErrorFirmware("%s y %s se solapan" % (a[0], b[0]))
        informe.append(("ok", "Los %d trozos coinciden con su SHA-256" % len(trozos)))
    return manifest, trozos, informe


# =============================================================== puertos serie
def listar_puertos():
    try:
        from serial.tools import list_ports
    except ImportError:
        raise ErrorFirmware("Falta pyserial. Ejecuta: pip install -r requirements.txt")
    res = []
    for p in sorted(list_ports.comports(), key=lambda x: x.device):
        chip, driver = None, ""
        if p.vid is not None:
            chip, driver = CHIPS_USB.get((p.vid, p.pid), (None, ""))
        if p.vid is None and sys.platform.startswith("linux") and "ttyS" in p.device:
            continue   # puertos serie internos de Linux, no son la placa
        desc = p.description or ""
        etiqueta = "%s  -  %s" % (p.device, chip or desc or "desconocido")
        if p.vid is not None:
            etiqueta += "  [%04X:%04X]" % (p.vid, p.pid)
        res.append({"puerto": p.device, "etiqueta": etiqueta, "chip": chip, "driver": driver,
                    "probable": chip is not None})
    res.sort(key=lambda r: not r["probable"])
    return res


# =============================================================== carga
class SalidaLineas(io.TextIOBase):
    """Recoge lo que escribe esptool y lo pasa linea a linea."""
    def __init__(self, cb):
        self.cb, self.buf = cb, ""

    def write(self, s):
        self.buf += s
        while True:
            m = re.search(r"[\r\n]", self.buf)
            if not m:
                break
            linea, self.buf = self.buf[:m.start()], self.buf[m.end():]
            if linea.strip():
                self.cb(linea)
        return len(s)

    def flush(self):
        pass


def ejecutar_esptool(args, cb_linea):
    try:
        import esptool
    except ImportError:
        raise ErrorFirmware("Falta esptool. Ejecuta: pip install -r requirements.txt")
    salida = SalidaLineas(cb_linea)
    viejo_out, viejo_err = sys.stdout, sys.stderr
    sys.stdout = sys.stderr = salida
    try:
        esptool.main(args)
    except SystemExit as e:
        if e.code not in (0, None):
            raise ErrorFirmware("esptool termino con error %s" % e.code)
    except Exception as e:   # FatalError y errores del puerto serie
        raise ErrorFirmware(str(e))
    finally:
        salida.write("\n")
        sys.stdout, sys.stderr = viejo_out, viejo_err


def log_consola(s):
    """Escribe en la consola real aunque sys.stdout este redirigido a esptool."""
    out = sys.__stdout__
    if out is not None:
        out.write(s + "\n")
        out.flush()


def cargar(puerto, ruta_fw, baudios="460800", borrar_ajustes=False, sha_esperado=None,
           cb_log=log_consola, cb_progreso=None, placa=None):
    manifest, trozos, informe = verificar_fw(ruta_fw, sha_esperado, placa)
    for nivel, txt in informe:
        cb_log(("OK   " if nivel == "ok" else "!!   " if nivel == "aviso" else "     ") + txt)
    cb_log("Firmware %s para %s" % (manifest.get("version"), manifest.get("placa")))

    datos_placa = {"mac": "", "chip": ""}
    total = len(trozos)
    hecho = {"n": 0, "verificados": 0}

    def linea(l):
        cb_log(l)
        m = re.search(r"MAC:\s*([0-9a-fA-F:]{17})", l)
        if m:
            datos_placa["mac"] = m.group(1).lower()
        m = re.search(r"Chip is (.+)", l)
        if m:
            datos_placa["chip"] = m.group(1).strip()
        m = re.search(r"Writing at 0x[0-9a-f]+\.*\s*\((\d+)\s*%\)", l)
        if m and cb_progreso:
            cb_progreso((hecho["n"] + int(m.group(1)) / 100.0) / total * 100)
        if l.startswith("Wrote "):
            hecho["n"] += 1
        if "Hash of data verified" in l:
            hecho["verificados"] += 1

    base = ["--chip", "esp32", "--port", puerto, "--baud", str(baudios),
            "--before", "default_reset", "--after", "hard_reset"]
    tmp = tempfile.mkdtemp(prefix="glucosa_fw_")
    try:
        pares = []
        for nombre, off, datos in trozos:
            r = os.path.join(tmp, nombre)
            with open(r, "wb") as f:
                f.write(datos)
            pares += ["0x%X" % off, r]
        if borrar_ajustes and manifest.get("nvs"):
            cb_log("Borrando los ajustes guardados (WiFi, cuenta, limites)...")
            ejecutar_esptool(base[:-2] + ["--after", "no_reset", "erase_region",
                                          manifest["nvs"]["offset"], manifest["nvs"]["tam"]], linea)
        cb_log("Cargando... no desconectes la placa.")
        ejecutar_esptool(base + ["write_flash", "-z", "--flash_mode", "keep", "--flash_freq", "keep",
                                 "--flash_size", "keep"] + pares, linea)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if hecho["verificados"] < total:
        raise ErrorFirmware("La placa no confirmo todos los trozos (%d de %d). Repite la carga."
                            % (hecho["verificados"], total))
    if cb_progreso:
        cb_progreso(100)
    guardar_historial(puerto, manifest, sha256_archivo(ruta_fw), datos_placa)
    cb_log("TERMINADO: firmware %s cargado y verificado. La placa se reinicia." % manifest.get("version"))
    return manifest, datos_placa


def guardar_historial(puerto, manifest, sha_fw, placa):
    nuevo = not os.path.isfile(HISTORIAL)
    try:
        with io.open(HISTORIAL, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter=";")
            if nuevo:
                w.writerow(["fecha", "version", "mac_placa", "chip", "puerto", "sha256_fw", "placa"])
            w.writerow([datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), manifest.get("version"),
                        placa.get("mac", ""), placa.get("chip", ""), puerto, sha_fw, placa_del_fw(manifest)])
    except (IOError, OSError):
        pass


def ultima_carga(mac):
    if not mac or not os.path.isfile(HISTORIAL):
        return None
    ultima = None
    with io.open(HISTORIAL, encoding="utf-8") as f:
        for fila in csv.DictReader(f, delimiter=";"):
            if fila.get("mac_placa") == mac:
                ultima = fila
    return ultima


# =============================================================== ventana
def ventana():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    raiz = tk.Tk()
    raiz.title("Cargador del medidor de glucosa  v" + VERSION_CARGADOR + "  -  Raúl Ortega Bravo ©2026")
    raiz.minsize(640, 520)
    marco = ttk.Frame(raiz, padding=12)
    marco.pack(fill="both", expand=True)
    marco.columnconfigure(1, weight=1)

    v_puerto, v_archivo = tk.StringVar(), tk.StringVar()
    v_baud, v_sha = tk.StringVar(value=BAUDIOS[0]), tk.StringVar()
    v_borrar = tk.BooleanVar(value=False)
    v_placa = tk.StringVar()
    v_estado = tk.StringVar(value="Elige tu placa, el puerto y el archivo .fw")
    estado = {"puertos": [], "ok": False, "ocupado": False}

    ttk.Label(marco, text="Medidor de glucosa - carga de firmware", font=("", 13, "bold")).grid(
        row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))

    # placa
    ttk.Label(marco, text="1. Tu placa").grid(row=1, column=0, sticky="w", pady=(0, 6))
    cb_placa = ttk.Combobox(marco, textvariable=v_placa, state="readonly", values=[n for _, n in PLACAS])
    cb_placa.grid(row=1, column=1, columnspan=2, sticky="ew", padx=6, pady=(0, 6))

    # puerto
    ttk.Label(marco, text="2. Puerto USB").grid(row=2, column=0, sticky="w")
    cb_puerto = ttk.Combobox(marco, textvariable=v_puerto, state="readonly")
    cb_puerto.grid(row=2, column=1, sticky="ew", padx=6)

    def actualizar_puertos():
        try:
            estado["puertos"] = listar_puertos()
        except ErrorFirmware as e:
            messagebox.showerror("Falta algo", str(e))
            return
        cb_puerto["values"] = [p["etiqueta"] for p in estado["puertos"]]
        if estado["puertos"]:
            cb_puerto.current(0)
            p = estado["puertos"][0]
            log("Puerto encontrado: " + p["etiqueta"] + ("" if p["probable"] else "  (no se si es la placa)"))
        else:
            v_puerto.set("")
            log(AYUDA_DRIVERS)
        revisar_boton()

    ttk.Button(marco, text="Actualizar", command=actualizar_puertos).grid(row=2, column=2)

    # archivo
    ttk.Label(marco, text="3. Archivo .fw").grid(row=3, column=0, sticky="w", pady=6)
    ttk.Entry(marco, textvariable=v_archivo).grid(row=3, column=1, sticky="ew", padx=6)

    def elegir():
        r = filedialog.askopenfilename(title="Elige el firmware",
                                       filetypes=[("Firmware del medidor", "*.fw"), ("Todos", "*.*")])
        if r:
            v_archivo.set(r)
            comprobar()

    ttk.Button(marco, text="Examinar...", command=elegir).grid(row=3, column=2)

    ttk.Label(marco, text="SHA-256 publicado\n(opcional)").grid(row=4, column=0, sticky="w")
    ttk.Entry(marco, textvariable=v_sha).grid(row=4, column=1, sticky="ew", padx=6)
    ttk.Button(marco, text="Comprobar", command=lambda: comprobar()).grid(row=4, column=2)

    info = ttk.LabelFrame(marco, text="Firmware", padding=8)
    info.grid(row=5, column=0, columnspan=3, sticky="ew", pady=8)
    l_info = ttk.Label(info, text="Ningun archivo comprobado", justify="left")
    l_info.pack(anchor="w")

    opc = ttk.Frame(marco)
    opc.grid(row=6, column=0, columnspan=3, sticky="ew")
    ttk.Label(opc, text="Velocidad").pack(side="left")
    ttk.Combobox(opc, textvariable=v_baud, values=BAUDIOS, width=8, state="readonly").pack(side="left", padx=6)
    ttk.Checkbutton(opc, text="Borrar ajustes guardados (WiFi y cuenta)", variable=v_borrar).pack(side="left", padx=12)

    barra = ttk.Progressbar(marco, maximum=100)
    barra.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(10, 4))
    boton = ttk.Button(marco, text="4. CARGAR FIRMWARE", state="disabled")
    boton.grid(row=8, column=0, columnspan=3, sticky="ew", ipady=6)
    ttk.Label(marco, textvariable=v_estado).grid(row=9, column=0, columnspan=3, sticky="w", pady=4)

    txt = tk.Text(marco, height=12, wrap="word", font=("Courier", 9))
    txt.grid(row=10, column=0, columnspan=3, sticky="nsew")
    marco.rowconfigure(10, weight=1)

    def log(s):
        def _():
            txt.insert("end", s + "\n")
            txt.see("end")
        raiz.after(0, _)

    def placa_elegida():
        i = cb_placa.current()
        return PLACAS[i][0] if i >= 0 else None

    def al_elegir_placa(_e=None):
        placa = placa_elegida()
        log("Placa elegida: " + NOMBRE_PLACA[placa])
        ruta, version = buscar_fw_mas_nuevo(placa)
        if ruta:
            v_archivo.set(ruta)
            log("Firmware mas nuevo para esta placa: version %s (%s)" % (version, os.path.basename(ruta)))
        if v_archivo.get():
            comprobar()
        else:
            v_estado.set("Ahora elige el archivo .fw que termina en -placa%s.fw" % placa.replace(".", ""))
            revisar_boton()

    def revisar_boton():
        listo = estado["ok"] and bool(v_puerto.get()) and placa_elegida() is not None and not estado["ocupado"]
        boton.config(state="normal" if listo else "disabled")

    def comprobar():
        estado["ok"] = False
        if placa_elegida() is None:
            l_info.config(text="Primero elige tu placa (paso 1).", foreground="#8a5a00")
            v_estado.set("Elige tu placa en el paso 1.")
            revisar_boton()
            return
        try:
            man, trozos, inf = verificar_fw(v_archivo.get(), v_sha.get() or None, placa_elegida())
        except ErrorFirmware as e:
            l_info.config(text="ERROR: " + str(e), foreground="#b00020")
            v_estado.set("El archivo NO es valido. No se puede cargar.")
            log("ERROR: " + str(e))
            revisar_boton()
            return
        avisos = [t for n, t in inf if n == "aviso"]
        l_info.config(foreground="#006b3c" if not avisos else "#8a5a00", text=(
            "Version %s   -   %s\nCompilado: %s   -   %d trozos, %.0f KB\nNotas: %s\n%s" % (
                man.get("version"), man.get("placa"), man.get("compilado") or "?", len(trozos),
                sum(len(d) for _, _, d in trozos) / 1024.0, man.get("notas") or "-",
                "\n".join(("OK  " if n == "ok" else "!  ") + t for n, t in inf if n != "info"))))
        for n, t in inf:
            log(t)
        estado["ok"] = True
        v_estado.set("Archivo correcto. Conecta la placa y pulsa CARGAR.")
        revisar_boton()

    def puerto_elegido():
        i = cb_puerto.current()
        return estado["puertos"][i]["puerto"] if i >= 0 else None

    def iniciar():
        puerto = puerto_elegido()
        if not puerto:
            return
        aviso = "Se va a cargar el firmware en %s.\nPlaca: %s" % (puerto, NOMBRE_PLACA[placa_elegida()])
        if v_borrar.get():
            aviso += "\n\nATENCION: se borraran el WiFi, la cuenta y los limites guardados."
        if not messagebox.askokcancel("Confirmar", aviso + "\n\nNo desconectes la placa hasta que termine."):
            return
        estado["ocupado"] = True
        revisar_boton()
        barra["value"] = 0
        v_estado.set("Cargando... no desconectes la placa.")

        def trabajo():
            try:
                man, placa = cargar(puerto, v_archivo.get(), v_baud.get(), v_borrar.get(), v_sha.get() or None,
                                    cb_log=log, cb_progreso=lambda p: raiz.after(0, lambda: barra.config(value=p)),
                                    placa=placa_elegida())
                raiz.after(0, lambda: v_estado.set("Listo: version %s cargada. Placa %s"
                                                   % (man.get("version"), placa.get("mac") or "")))
                raiz.after(0, lambda: messagebox.showinfo("Terminado", "Firmware %s cargado y verificado."
                                                          % man.get("version")))
            except ErrorFirmware as e:
                msg = str(e)
                if "could not open port" in msg.lower() or "access is denied" in msg.lower() or "permission" in msg.lower():
                    msg += "\n\nCierra Arduino IDE u otro programa que use el puerto."
                if "failed to connect" in msg.lower():
                    msg += "\n\nMantén pulsado BOOT en la placa mientras empieza la carga, o baja la velocidad a 115200."
                log("ERROR: " + msg)
                raiz.after(0, lambda: v_estado.set("Error en la carga. Mira el registro."))
                raiz.after(0, lambda: messagebox.showerror("Error", msg))
            finally:
                estado["ocupado"] = False
                raiz.after(0, revisar_boton)

        threading.Thread(target=trabajo, daemon=True).start()

    boton.config(command=iniciar)
    cb_puerto.bind("<<ComboboxSelected>>", lambda e: revisar_boton())
    cb_placa.bind("<<ComboboxSelected>>", al_elegir_placa)
    log("Cargador v%s. Historial de cargas: %s" % (VERSION_CARGADOR, HISTORIAL))
    actualizar_puertos()
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):   # arrastrar un .fw sobre el programa
        v_archivo.set(sys.argv[1])
        try:                                                 # elegir la placa que dice el archivo
            man = verificar_fw(sys.argv[1])[0]
            cb_placa.current([p for p, _ in PLACAS].index(placa_del_fw(man)))
        except (ErrorFirmware, ValueError):
            pass
        comprobar()
    raiz.mainloop()


# =============================================================== linea de comandos
def main():
    ap = argparse.ArgumentParser(description="Carga el firmware del medidor de glucosa")
    ap.add_argument("--placa", choices=[p for p, _ in PLACAS],
                    help="tu placa: 2.8 (E32R28T) o 4.0 (E32R40T / Freenove FNK0103)")
    ap.add_argument("--puerto", help="puerto serie, por ejemplo COM3 o /dev/ttyUSB0")
    ap.add_argument("--archivo", help="archivo .fw")
    ap.add_argument("--baudios", default=BAUDIOS[0], help="velocidad (por defecto 460800)")
    ap.add_argument("--sha256", help="SHA-256 publicado del .fw, para comprobarlo")
    ap.add_argument("--borrar-ajustes", action="store_true", help="borra el WiFi y la cuenta guardados")
    ap.add_argument("--solo-verificar", action="store_true", help="comprueba el .fw sin cargarlo")
    ap.add_argument("--listar-puertos", action="store_true", help="muestra los puertos disponibles")
    ap.add_argument("fw", nargs="?", help=argparse.SUPPRESS)
    a = ap.parse_args()

    if not (a.puerto or a.archivo or a.solo_verificar or a.listar_puertos or a.placa):
        try:
            return ventana()
        except ImportError:
            print("No hay entorno grafico (tkinter). Usa --puerto y --archivo.")
            return 1
    try:
        if a.listar_puertos:
            ps = listar_puertos()
            for p in ps:
                print(p["etiqueta"] + ("" if p["probable"] else "   (no se si es la placa)"))
                if p["driver"]:
                    print("    driver: " + p["driver"])
            if not ps:
                print(AYUDA_DRIVERS)
            return 0
        if not a.archivo and a.placa:
            a.archivo, version = buscar_fw_mas_nuevo(a.placa)
            if not a.archivo:
                ap.error("no encuentro ningun .fw para la placa %s; indica --archivo" % a.placa)
            print("Firmware mas nuevo para la placa %s: version %s (%s)" % (a.placa, version, a.archivo))
        if not a.archivo:
            ap.error("falta --archivo")
        if a.solo_verificar:
            man, trozos, inf = verificar_fw(a.archivo, a.sha256, a.placa)
            for n, t in inf:
                print(("OK   " if n == "ok" else "!!   " if n == "aviso" else "     ") + t)
            print("Firmware %s  (%s)  compilado %s" % (man.get("version"), man.get("placa"), man.get("compilado")))
            for nombre, off, d in trozos:
                print("     0x%06X  %-16s %8d bytes" % (off, nombre, len(d)))
            print("CORRECTO: se puede cargar.")
            return 0
        if not a.puerto:
            ps = [p for p in listar_puertos() if p["probable"]]
            if len(ps) != 1:
                ap.error("indica --puerto (usa --listar-puertos para verlos)")
            a.puerto = ps[0]["puerto"]
            print("Usando " + ps[0]["etiqueta"])
        if not a.placa:
            ap.error("indica tu placa con --placa 2.8 o --placa 4.0")
        cargar(a.puerto, a.archivo, a.baudios, a.borrar_ajustes, a.sha256, placa=a.placa)
        return 0
    except ErrorFirmware as e:
        print("ERROR: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
