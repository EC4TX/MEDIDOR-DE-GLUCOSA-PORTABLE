#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EMPAQUETADOR DE FIRMWARE - Medidor de glucosa (USO PRIVADO, NO SUBIR A GITHUB)

Convierte lo que exporta Arduino IDE ("Programa -> Exportar binarios compilados")
en un unico archivo .fw listo para publicar, y lleva el control de versiones.

El .fw es un ZIP con:
  manifest.json   version, placa, fecha y el SHA-256 de cada trozo
  bootloader.bin  (0x1000)
  particiones.bin (0x8000)
  otadata.bin     (0xE000, si existe)
  app.bin         (0x10000)
La zona NVS (0x9000) NO se incluye: asi al actualizar NO se borran el WiFi ni la cuenta.

VARIAS PLACAS: la placa se lee de "#define PLACA" en el .ino (1 = 2,8", 2 = 4,0").
Para publicar una version para las dos placas, empaqueta dos veces con la MISMA version:
  1. PLACA 1 -> exportar binarios -> empaquetar  (crea medidor-glucosa-vX.Y.Z-placa28.fw)
  2. PLACA 2 -> exportar binarios -> empaquetar  (crea medidor-glucosa-vX.Y.Z-placa40.fw)
El empaquetador comprueba que el binario es de verdad de la placa que dice el .ino.

Uso normal (desde la carpeta del sketch, despues de exportar binarios):
  python empaquetar_firmware.py --sketch RUTA\\glucosa_cyd_color --repo RUTA\\medidor-glucosa-esp32 --notas "Busqueda de redes WiFi"

Opciones:
  --merged ARCHIVO     usar este .merged.bin en vez de buscarlo
  --version X.Y.Z      forzar la version (por defecto se lee FW_VERSION del .ino)
  --placa 1|2          forzar la placa (por defecto se lee PLACA del .ino)
  --datos-privados INO .ino con TUS claves: se comprueba que NINGUNA esta dentro del binario
  --forzar             permitir publicar una version igual o menor que la ultima

Funciona con Python 3.8 o superior. No necesita bibliotecas externas.
"""
from __future__ import print_function

import argparse
import datetime
import glob
import hashlib
import io
import json
import os
import re
import struct
import sys
import zipfile

FORMATO = 1
PRODUCTO = "medidor-glucosa"
# Placas que admite el firmware. La clave es el numero de "#define PLACA" del .ino.
# "marca" es un texto que el firmware lleva dentro (PLACA_NOMBRE): sirve para comprobar
# que el binario es de verdad de esa placa.
PLACAS = {
    "1": {"id": "2.8", "nombre": "ESP32-32E 2,8\" (E32R28T)", "sufijo": "placa28",
          "marca": b"(E32R28T)"},
    "2": {"id": "4.0", "nombre": "ESP32-32E 4,0\" (E32R40T / Freenove FNK0103)", "sufijo": "placa40",
          "marca": b"(E32R40T / FNK0103)"},
}
CHIP = "esp32"
OFF_BOOTLOADER = 0x1000
OFF_PARTICIONES = 0x8000
TAM_PARTICIONES = 0x1000


class ErrorEmpaquetado(Exception):
    pass


# ----------------------------------------------------------------- imagen ESP
def longitud_imagen_esp(datos, inicio=0):
    """Longitud real de una imagen ESP (bootloader o app) leyendo sus cabeceras."""
    if len(datos) < inicio + 24 or datos[inicio] != 0xE9:
        raise ErrorEmpaquetado("No hay una imagen ESP valida en 0x%X" % inicio)
    nseg = datos[inicio + 1]
    hash_anadido = datos[inicio + 23] == 1
    pos = inicio + 24
    for _ in range(nseg):
        if pos + 8 > len(datos):
            raise ErrorEmpaquetado("Imagen ESP cortada en 0x%X" % inicio)
        _, largo = struct.unpack_from("<II", datos, pos)
        pos += 8 + largo
    pos += 15 - ((pos - inicio) % 16)   # relleno
    pos += 1                            # byte de checksum
    if hash_anadido:
        pos += 32
    if pos > len(datos):
        raise ErrorEmpaquetado("Imagen ESP cortada en 0x%X" % inicio)
    return pos - inicio


def comprobar_hash_imagen(img):
    """Las imagenes ESP32 llevan un SHA-256 al final: lo comprobamos."""
    if img[23] != 1:
        return None
    return hashlib.sha256(img[:-32]).digest() == img[-32:]


def info_app(app):
    """Lee esp_app_desc_t (fecha de compilacion, version IDF)."""
    off = 24 + 8   # primer segmento: cabecera + offset/len
    if len(app) < off + 256:
        return {}
    magic = struct.unpack_from("<I", app, off)[0]
    if magic != 0xABCD5432:
        return {}
    def txt(a, b):
        return app[off + a:off + b].split(b"\0")[0].decode("ascii", "replace")
    return {"proyecto": txt(48, 80), "hora": txt(80, 96), "fecha": txt(96, 112), "idf": txt(112, 144)}


def leer_particiones(tabla):
    parts = []
    for i in range(0, len(tabla), 32):
        e = tabla[i:i + 32]
        if len(e) < 32 or e[:2] != b"\xAA\x50":
            break
        tipo, sub, off, tam = struct.unpack_from("<BBII", e, 2)
        nombre = e[12:28].split(b"\0")[0].decode("ascii", "replace")
        parts.append({"nombre": nombre, "tipo": tipo, "subtipo": sub, "offset": off, "tam": tam})
    if not parts:
        raise ErrorEmpaquetado("No encuentro la tabla de particiones en 0x8000")
    return parts


def recortar_ff(b):
    fin = len(b)
    while fin > 0 and b[fin - 1] == 0xFF:
        fin -= 1
    fin = (fin + 3) & ~3
    return b[:fin]


def trocear_merged(m):
    """Separa un .merged.bin (desde 0x0) en trozos, saltando NVS y datos."""
    trozos = []
    lb = longitud_imagen_esp(m, OFF_BOOTLOADER)
    trozos.append(("bootloader.bin", OFF_BOOTLOADER, m[OFF_BOOTLOADER:OFF_BOOTLOADER + lb]))
    tabla = m[OFF_PARTICIONES:OFF_PARTICIONES + TAM_PARTICIONES]
    parts = leer_particiones(tabla)
    trozos.append(("particiones.bin", OFF_PARTICIONES, recortar_ff(tabla)))
    app_hecha = False
    for p in parts:
        if p["offset"] >= len(m):
            continue
        zona = m[p["offset"]:p["offset"] + p["tam"]]
        if p["tipo"] == 0 and not app_hecha:                       # app
            la = longitud_imagen_esp(zona, 0)
            trozos.append(("app.bin", p["offset"], zona[:la]))
            app_hecha = True
        elif p["tipo"] == 1 and p["subtipo"] == 0:                 # otadata
            z = recortar_ff(zona)
            if z:
                trozos.append(("otadata.bin", p["offset"], z))
        # nvs, spiffs, coredump...: no se tocan
    if not app_hecha:
        raise ErrorEmpaquetado("No encuentro la aplicacion en el binario")
    return trozos, parts


# ----------------------------------------------------------------- utilidades
def leer_version_ino(sketch_dir):
    """Devuelve (version, placa, ruta del .ino) leyendo FW_VERSION y PLACA."""
    inos = glob.glob(os.path.join(sketch_dir, "*.ino"))
    for ino in inos:
        with io.open(ino, encoding="utf-8", errors="replace") as f:
            txt = f.read()
        mm = re.search(r'#define\s+FW_VERSION\s+"([^"]+)"', txt)
        if mm:
            mp = re.search(r'^\s*#define\s+PLACA\s+(\d+)', txt, re.M)
            return mm.group(1), (mp.group(1) if mp else None), ino
    return None, None, inos[0] if inos else None


def archivos_de(v):
    """Archivos .fw de una version (las versiones antiguas solo tenian uno, de la 2,8")."""
    if "archivos" in v:
        return v["archivos"]
    if v.get("archivo"):
        return [{"placa": "2.8", "nombre_placa": PLACAS["1"]["nombre"],
                 "archivo": v["archivo"], "sha256": v.get("sha256", "")}]
    return []


def escribir_changelog(ruta_cl, versiones):
    """Rehace CHANGELOG.md a partir de versiones.json (una entrada por version)."""
    partes = ["# Historial de versiones\n"]
    for v in versiones:
        partes.append("\n## %s (%s)\n\n- %s\n" % (v["version"], v.get("fecha", ""), v.get("notas") or "Sin notas"))
        for a in archivos_de(v):
            partes.append("- %s: `%s`  \n  SHA-256: `%s`\n" % (a.get("nombre_placa", a["placa"]), a["archivo"], a["sha256"]))
    with io.open(ruta_cl, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(partes))


def buscar_merged(sketch_dir):
    """Busca el .merged.bin; si no hay, el .ino.bin (solo la aplicacion) mas reciente."""
    patrones = ["*.ino.merged.bin", "build/*/*.ino.merged.bin", "build/*.ino.merged.bin", "**/*.merged.bin",
                "*.ino.bin", "build/*/*.ino.bin", "build/*.ino.bin", "**/*.ino.bin"]
    for pat in patrones:
        r = sorted(glob.glob(os.path.join(sketch_dir, pat), recursive=True), key=os.path.getmtime, reverse=True)
        if r:
            return r[0]
    return None


def es_imagen_esp(d, off):
    return len(d) > off + 24 and d[off] == 0xE9


def montar_desde_partes(ruta_app, app):
    """Arduino tambien exporta las partes sueltas: X.ino.bin (aplicacion), X.ino.bootloader.bin
    y X.ino.partitions.bin. Si nos dan solo la aplicacion, buscamos las otras dos al lado
    y montamos con ellas un merged (bootloader en 0x1000, particiones en 0x8000, app en su sitio)."""
    base = ruta_app
    for fin in (".merged.bin", ".bin"):
        if base.endswith(fin):
            base = base[:-len(fin)]
            break
    carpeta = os.path.dirname(os.path.abspath(ruta_app))
    nombre = os.path.basename(base)

    def buscar(sufijo):
        for c in (base + sufijo, os.path.join(carpeta, nombre + sufijo)):
            if os.path.isfile(c):
                return c
        r = sorted(glob.glob(os.path.join(carpeta, "**", "*" + sufijo), recursive=True), key=os.path.getmtime, reverse=True)
        return r[0] if r else None

    rb, rp = buscar(".bootloader.bin"), buscar(".partitions.bin")
    if not rb or not rp:
        raise ErrorEmpaquetado(
            "El archivo %s es solo la aplicacion, no el .merged.bin,\n"
            "  y no encuentro a su lado el .bootloader.bin y el .partitions.bin.\n"
            "  No cambies el nombre a ningun .bin: haz Programa -> Exportar binarios compilados\n"
            "  y deja los archivos como salen." % os.path.basename(ruta_app))
    with open(rb, "rb") as f:
        boot = f.read()
    with open(rp, "rb") as f:
        tabla = f.read()
    if es_imagen_esp(boot, OFF_BOOTLOADER) and not es_imagen_esp(boot, 0):   # bootloader exportado desde 0x0
        boot = boot[OFF_BOOTLOADER:]
    if not es_imagen_esp(boot, 0):
        raise ErrorEmpaquetado("%s no es un bootloader valido" % os.path.basename(rb))
    parts = leer_particiones(tabla[:TAM_PARTICIONES])
    apps = [p for p in parts if p["tipo"] == 0]
    if not apps:
        raise ErrorEmpaquetado("La tabla de particiones no tiene aplicacion")
    off_app = apps[0]["offset"]
    m = bytearray(b"\xff" * off_app)
    m[OFF_BOOTLOADER:OFF_BOOTLOADER + len(boot)] = boot
    m[OFF_PARTICIONES:OFF_PARTICIONES + len(tabla[:TAM_PARTICIONES])] = tabla[:TAM_PARTICIONES]
    print("Montado a partir de las partes sueltas:\n  %s\n  %s\n  %s" % (rb, rp, ruta_app))
    return bytes(m) + app


def version_tupla(v):
    if not re.match(r"^\d+\.\d+\.\d+$", v):
        raise ErrorEmpaquetado("La version debe ser X.Y.Z (por ejemplo 1.1.0), no '%s'" % v)
    return tuple(int(x) for x in v.split("."))


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def comprobar_privacidad(binario, ino_privado):
    problemas = []
    if ino_privado and os.path.isfile(ino_privado):
        with io.open(ino_privado, encoding="utf-8", errors="replace") as f:
            txt = f.read()
        for nombre, valor in re.findall(r'(WIFI_SSID|WIFI_PASS|LLU_EMAIL|LLU_PASS)\s*=\s*"([^"]+)"', txt):
            if len(valor) >= 3 and valor.encode("utf-8") in binario:
                problemas.append("El binario contiene tu %s (valor oculto)" % nombre)
    ejemplo = (b"ejemplo.com", b"example.com")
    for e in set(re.findall(rb"[A-Za-z0-9._%+-]{2,}@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", binario)):
        if not any(x in e for x in ejemplo):
            problemas.append("El binario contiene un correo: %s" % e.decode("ascii", "replace"))
    return problemas


# ----------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description="Empaqueta el firmware del medidor en un .fw")
    ap.add_argument("--sketch", required=True, help="carpeta del sketch (donde esta el .ino)")
    ap.add_argument("--repo", required=True, help="carpeta del repositorio de GitHub")
    ap.add_argument("--merged", help="ruta del .merged.bin (si no, se busca en la carpeta del sketch)")
    ap.add_argument("--version", help="version X.Y.Z (por defecto, FW_VERSION del .ino)")
    ap.add_argument("--placa", choices=sorted(PLACAS), help="1 = 2,8\", 2 = 4,0\" (por defecto, PLACA del .ino)")
    ap.add_argument("--notas", default="", help="que cambia en esta version")
    ap.add_argument("--datos-privados", help=".ino con tus claves, para comprobar que no se cuelan")
    ap.add_argument("--forzar", action="store_true", help="permitir repetir o bajar la version")
    a = ap.parse_args()

    try:
        version, placa_num, ino = leer_version_ino(a.sketch)
        version = a.version or version
        if not version:
            raise ErrorEmpaquetado('No hay version. Pon #define FW_VERSION "1.1.0" en el .ino o usa --version')
        vt = version_tupla(version)
        placa_num = a.placa or placa_num or "1"      # los .ino antiguos no tenian PLACA: eran de la 2,8"
        if placa_num not in PLACAS:
            raise ErrorEmpaquetado("PLACA %s no existe. Pon #define PLACA 1 (2,8\") o 2 (4,0\") en el .ino." % placa_num)
        placa = PLACAS[placa_num]
        print("Placa: %s   Version: %s" % (placa["nombre"], version))

        if ino and "con-mis-datos" in os.path.abspath(ino).replace("\\", "/"):
            raise ErrorEmpaquetado("Estas empaquetando la carpeta con-mis-datos. Usa el sketch SIN datos.")

        merged = a.merged or buscar_merged(a.sketch)
        if not merged or not os.path.isfile(merged):
            raise ErrorEmpaquetado("No encuentro el .merged.bin. En Arduino IDE: Programa -> Exportar binarios compilados.")
        with open(merged, "rb") as f:
            m = f.read()
        if not es_imagen_esp(m, OFF_BOOTLOADER):
            if es_imagen_esp(m, 0):
                m = montar_desde_partes(merged, m)          # es el .ino.bin (solo la aplicacion)
            else:
                raise ErrorEmpaquetado("%s no es un firmware de ESP32. Usa el .merged.bin que crea "
                                       "Programa -> Exportar binarios compilados." % merged)
        if ino and os.path.getmtime(merged) < os.path.getmtime(ino):
            print("AVISO: el .merged.bin es mas antiguo que el .ino. ¿Has exportado despues del ultimo cambio?")

        # comprobar que no se cuelan tus datos
        privado = a.datos_privados
        if not privado:
            cand = os.path.join(os.path.dirname(os.path.abspath(a.sketch)), "con-mis-datos", "glucosa_cyd_color.ino")
            privado = cand if os.path.isfile(cand) else None
        problemas = comprobar_privacidad(m, privado)
        if problemas:
            raise ErrorEmpaquetado("NO se publica, hay datos personales:\n  - " + "\n  - ".join(problemas))
        if not privado:
            print("AVISO: no he podido comparar con tu .ino privado (usa --datos-privados para mas seguridad).")

        # comprobar que el binario es de la placa que dice el .ino
        otras = [p for k, p in PLACAS.items() if k != placa_num and p["marca"] in m]
        if otras:
            raise ErrorEmpaquetado("El binario es de la placa %s, pero el .ino dice PLACA %s (%s).\n"
                                   "  Cambia PLACA y vuelve a exportar los binarios." % (otras[0]["nombre"], placa_num, placa["nombre"]))
        if placa["marca"] not in m:
            raise ErrorEmpaquetado("El binario no es de la placa %s (no lleva su marca).\n"
                                   "  Seguramente es un .merged.bin viejo. Compila el .ino actual y vuelve a\n"
                                   "  exportar los binarios (Programa -> Exportar binarios compilados)." % placa["nombre"])
        # comprobar que el binario es de esta version (el firmware lleva "firmware X.Y.Z" dentro)
        if ("firmware " + version).encode() not in m:
            vb = re.search(rb"Medidor de glucosa, firmware (\d+\.\d+\.\d+)", m)
            raise ErrorEmpaquetado("El binario es de la version %s, pero el .ino dice %s.\n"
                                   "  Es un .merged.bin viejo: vuelve a exportar los binarios.\n  Archivo usado: %s"
                                   % (vb.group(1).decode() if vb else "desconocida", version, merged))
        print("Binario comprobado: version %s, placa %s\n  (%s)" % (version, placa["nombre"], merged))

        trozos, parts = trocear_merged(m)
        app = [t for t in trozos if t[0] == "app.bin"][0][2]
        if comprobar_hash_imagen(app) is False:
            raise ErrorEmpaquetado("El SHA-256 interno de la app no cuadra: el binario esta danado.")
        info = info_app(app)

        # control de versiones
        fwdir = os.path.join(a.repo, "firmware")
        if not os.path.isdir(fwdir):
            os.makedirs(fwdir)
        ruta_versiones = os.path.join(fwdir, "versiones.json")
        versiones = []
        if os.path.isfile(ruta_versiones):
            with io.open(ruta_versiones, encoding="utf-8") as f:
                versiones = json.load(f).get("versiones", [])
        anterior = [v for v in versiones if v["version"] == version]
        if versiones and not a.forzar:
            ultima = max(versiones, key=lambda v: version_tupla(v["version"]))
            if vt < version_tupla(ultima["version"]):
                raise ErrorEmpaquetado("La version %s es menor que la ultima publicada (%s). Sube FW_VERSION en el .ino."
                                       % (version, ultima["version"]))
            # la misma version se puede empaquetar una vez para cada placa
            if anterior and any(x["placa"] == placa["id"] for x in archivos_de(anterior[0])):
                raise ErrorEmpaquetado("La version %s ya esta publicada para la placa %s. Sube FW_VERSION en el .ino."
                                       % (version, placa["nombre"]))

        ahora = datetime.datetime.now().replace(microsecond=0).isoformat()
        manifest = {
            "formato": FORMATO, "producto": PRODUCTO, "placa": placa["nombre"], "placa_id": placa["id"], "chip": CHIP,
            "version": version, "fecha_empaquetado": ahora,
            "compilado": (info.get("fecha", "") + " " + info.get("hora", "")).strip(),
            "esp_idf": info.get("idf", ""), "notas": a.notas,
            "flash": {"modo": "keep", "frecuencia": "keep", "tamano": "keep"},
            "trozos": [{"archivo": n, "offset": "0x%X" % off, "tam": len(d), "sha256": sha256(d)} for n, off, d in trozos],
        }
        nvs = [p for p in parts if p["tipo"] == 1 and p["subtipo"] == 2]
        if nvs:
            manifest["nvs"] = {"offset": "0x%X" % nvs[0]["offset"], "tam": "0x%X" % nvs[0]["tam"]}
        manifest["sha256_firmware"] = sha256(b"".join(d for _, _, d in trozos))

        nombre_fw = "medidor-glucosa-v%s-%s.fw" % (version, placa["sufijo"])
        ruta_fw = os.path.join(fwdir, nombre_fw)
        with zipfile.ZipFile(ruta_fw, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))
            for n, _, d in trozos:
                z.writestr(n, d)
        with open(ruta_fw, "rb") as f:
            sha_fw = sha256(f.read())

        # SHA256SUMS.txt (formato estandar: "hash  archivo")
        ruta_sums = os.path.join(fwdir, "SHA256SUMS.txt")
        lineas = []
        if os.path.isfile(ruta_sums):
            with io.open(ruta_sums, encoding="utf-8") as f:
                lineas = [l.rstrip("\n") for l in f if l.strip() and not l.rstrip().endswith(" " + nombre_fw)]
        lineas.append("%s  %s" % (sha_fw, nombre_fw))
        with io.open(ruta_sums, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lineas) + "\n")

        # versiones.json: una entrada por version, con un archivo por placa
        entrada = anterior[0] if anterior else {"version": version}
        archivos = [x for x in archivos_de(entrada) if x["placa"] != placa["id"]]
        archivos.append({"placa": placa["id"], "nombre_placa": placa["nombre"], "archivo": nombre_fw, "sha256": sha_fw})
        archivos.sort(key=lambda x: x["placa"])
        entrada.pop("archivo", None)
        entrada.pop("sha256", None)
        entrada["fecha"] = ahora[:10]
        entrada["notas"] = a.notas or entrada.get("notas", "")
        entrada["archivos"] = archivos
        versiones = [v for v in versiones if v["version"] != version] + [entrada]
        versiones.sort(key=lambda v: version_tupla(v["version"]), reverse=True)
        with io.open(ruta_versiones, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"producto": PRODUCTO, "formato": 2, "ultima": versiones[0]["version"], "versiones": versiones},
                      f, indent=2, ensure_ascii=False)
            f.write("\n")

        # CHANGELOG.md (se rehace entero a partir de versiones.json)
        escribir_changelog(os.path.join(a.repo, "CHANGELOG.md"), versiones)

        print("\nOK  %s" % ruta_fw)
        print("    version  %s" % version)
        print("    placa    %s" % placa["nombre"])
        print("    compilado %s" % manifest["compilado"])
        for t in manifest["trozos"]:
            print("    %-16s %-8s %8d bytes  %s..." % (t["archivo"], t["offset"], t["tam"], t["sha256"][:16]))
        print("    SHA-256 del .fw: %s" % sha_fw)
        print("\nActualizados: firmware/SHA256SUMS.txt, firmware/versiones.json y CHANGELOG.md")
        hechas = [x["placa"] for x in archivos]
        faltan = [p["nombre"] for p in PLACAS.values() if p["id"] not in hechas]
        if faltan:
            print("\nFalta empaquetar la version %s para: %s" % (version, ", ".join(faltan)))
            print("  Cambia #define PLACA en el .ino, exporta los binarios y vuelve a ejecutar esto.")
        return 0
    except ErrorEmpaquetado as e:
        print("\nERROR: %s" % e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
