#!/usr/bin/env python3
"""Render del vídeo Reox Lab tren-vapor-vs-moderno (45,0 s, 9:16).

Esqueleto maestro §2.3: gancho con promesa (0-3 s), referencia vapor
(3-10), cambio moderno (10-20), núcleo técnico con fragmento fijo y
toma ParaView (20-24), bucle abierto y contraste misma escala
(24-36), veredicto (36-42) y tarjeta de suscripción solo al final
(42-45). El campo de color y las partículas salen del corte central
real de OpenFOAM (sampleDict); las partículas se advectan en cámara
lenta sobre ese campo estacionario. Logo v2 y pastilla «Modelado con
OpenFOAM» fijos. Tema CC0 épica (md5 del slug módulo 3 = 0).
"""
import glob
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import LinearNDInterpolator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modelo import fmt

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H, FPS, DUR = 1080, 1920, 30, 45.0
CARBON = (19, 19, 21)
VINO = (128, 0, 30)
DORADO = (204, 167, 87)
BLANCO = (245, 242, 235)
GRIS = (180, 178, 170)
X0, X1, Z1 = -6.5, 15.5, 6.2     # ventana del corte en metros
U_INF = 120.0 / 3.6


def fuente(tamano, peso="Bold"):
    """Devuelve una fuente Montserrat del tamaño y peso pedidos.

    Parámetros: tamano en px; peso nombre de variación (Regular,
    SemiBold, Bold, ExtraBold). Devuelve: ImageFont listo para PIL;
    si falta Montserrat, cae a DejaVu Sans.
    """
    for ruta in (os.path.expanduser("~/.fonts/Montserrat-Variable.ttf"),
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(ruta):
            f = ImageFont.truetype(ruta, tamano)
            try:
                f.set_variation_by_name(peso)
            except Exception:
                pass
            return f
    return ImageFont.load_default()


def texto_centrado(d, y, texto, f, color=BLANCO, x=W // 2):
    """Dibuja un texto centrado en x a la altura y.

    Parámetros: d ImageDraw; y altura; texto; f fuente; color; x
    centro horizontal. Devuelve: ancho del texto en px.
    """
    ancho = d.textlength(texto, font=f)
    d.text((x - ancho / 2, y), texto, font=f, fill=color)
    return ancho


def cargar_campo(caso):
    """Carga el corte central muestreado y lo interpola a rejilla.

    Parámetros: caso, «vapor» o «moderno». Devuelve: dict con rejilla
    |U|/Uinf, Ux, Uz (nz x nx) sobre la ventana X0-X1, 0-Z1. Dentro
    del cuerpo el interpolador da NaN y se marca como sólido.
    """
    rutas = glob.glob(f"{RAIZ}/casos/{caso}/postProcessing/sampleDict/*/corteCentral.xy")
    if not rutas:
        raise FileNotFoundError(f"sin corte muestreado en {caso}")
    datos = np.loadtxt(sorted(rutas)[-1])
    x, z, ux, uz = datos[:, 0], datos[:, 2], datos[:, 3], datos[:, 5]
    nx, nz = 660, 220
    gx = np.linspace(X0, X1, nx)
    gz = np.linspace(0.0, Z1, nz)
    mx, mz = np.meshgrid(gx, gz)
    puntos = np.column_stack([x, z])
    gux = LinearNDInterpolator(puntos, ux)(mx, mz)
    guz = LinearNDInterpolator(puntos, uz)(mx, mz)
    return {"ux": gux, "uz": guz, "mag": np.hypot(gux, guz) / U_INF,
            "gx": gx, "gz": gz}


def paleta(t):
    """Mapea t en [0, 1,3] a la paleta carbón-vino-dorado-blanco.

    Parámetros: t array normalizado |U|/Uinf. Devuelve: array RGB
    uint8 con la misma forma espacial que t más el canal de color.
    """
    paradas = [(0.0, (24, 22, 34)), (0.35, (90, 10, 38)),
               (0.7, (160, 40, 30)), (1.0, (204, 140, 60)),
               (1.3, (250, 240, 210))]
    rgb = np.zeros(t.shape + (3,), dtype=np.float64)
    for (t0, c0), (t1, c1) in zip(paradas, paradas[1:]):
        m = (t >= t0) & (t <= t1)
        f = np.where(m, (t - t0) / (t1 - t0), 0.0)
        for k in range(3):
            rgb[..., k] = np.where(m, c0[k] + f * (c1[k] - c0[k]), rgb[..., k])
    rgb[t > 1.3] = paradas[-1][1]
    return rgb.astype(np.uint8)


def imagen_campo(campo, ancho, alto):
    """Devuelve la imagen del campo de velocidad a un tamaño dado.

    Parámetros: campo de cargar_campo; ancho/alto en px del panel.
    Devuelve: Image RGB; el sólido (NaN) queda en carbón.
    """
    mag = np.nan_to_num(campo["mag"], nan=-1.0)
    rgb = paleta(np.clip(mag, 0, 1.3))
    rgb[mag < 0] = (28, 28, 32)
    img = Image.fromarray(rgb[::-1].copy())
    return img.resize((ancho, alto), Image.BILINEAR)


def a_px(x, z, caja):
    """Convierte coordenadas del corte (m) a píxeles del panel.

    Parámetros: x, z en metros; caja (px, py, ancho, alto) del panel.
    Devuelve: tupla (px, py) en píxeles de la imagen completa.
    """
    px, py, ancho, alto = caja
    return (px + (x - X0) / (X1 - X0) * ancho,
            py + alto - z / Z1 * alto)


def silueta(d, caso, caja):
    """Dibuja la silueta lateral del tren sobre el panel.

    Parámetros: d ImageDraw; caso «vapor» o «moderno»; caja del panel.
    Devuelve: nada. Geometría simplificada declarada, alineada con el
    cuerpo simulado (techo 3,7 m, chimenea hasta 4,4 m en el vapor).
    """
    relleno, borde = (16, 16, 20), DORADO
    if caso == "vapor":
        pts = [a_px(x, z, caja) for x, z in
               [(0, 0.35), (0, 3.55), (0.25, 3.7), (15.5, 3.7), (15.5, 0.35)]]
        d.polygon(pts, fill=relleno, outline=borde, width=4)
        chim = [a_px(x, z, caja) for x, z in
                [(1.02, 3.7), (1.1, 4.4), (1.52, 4.4), (1.6, 3.7)]]
        d.polygon(chim, fill=relleno, outline=borde, width=4)
        cx, cy = a_px(4.2, 3.72, caja)
        rx = (0.48 / (X1 - X0)) * caja[2]
        ry = (0.3 / Z1) * caja[3]
        d.pieslice([cx - rx, cy - ry, cx + rx, cy + ry], 180, 360,
                   fill=relleno, outline=borde, width=4)
        for wx in (2.2, 5.2, 8.2, 11.2, 14.0):
            cx, cy = a_px(wx, 0.62, caja)
            r = (0.58 / (X1 - X0)) * caja[2]
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(40, 40, 46),
                      outline=DORADO, width=3)
        vx, vy = a_px(12.6, 2.6, caja)
        vx2, vy2 = a_px(14.6, 3.35, caja)
        d.rectangle([vx, vy2, vx2, vy], fill=(60, 52, 40), outline=DORADO, width=3)
    else:
        curva = []
        for i in range(21):
            x = -4.0 + 7.0 * i / 20
            f = 0.06 + 0.94 * min(max((x + 4) / 7, 0), 1) ** 2 * \
                (3 - 2 * min(max((x + 4) / 7, 0), 1))
            curva.append((x, 1.15 + 0.85 * f + 1.7 * f))
        pts = [a_px(x, z, caja) for x, z in curva]
        pts += [a_px(15.5, 3.7, caja), a_px(15.5, 0.35, caja),
                a_px(3.0, 0.35, caja)]
        for i in range(20, -1, -1):
            x = -4.0 + 7.0 * i / 20
            f = 0.06 + 0.94 * min(max((x + 4) / 7, 0), 1) ** 2 * \
                (3 - 2 * min(max((x + 4) / 7, 0), 1))
            pts.append(a_px(x, max(1.15 + 0.85 * f - 1.7 * f, 0.3), caja))
        d.polygon(pts, fill=relleno, outline=borde, width=4)
        vx, vy = a_px(3.6, 2.75, caja)
        vx2, vy2 = a_px(15.5, 3.3, caja)
        d.rectangle([vx, vy2, vx2, vy], fill=(60, 52, 40))
        for wx in (4.5, 12.5):
            cx, cy = a_px(wx, 0.35, caja)
            rx = (1.3 / (X1 - X0)) * caja[2]
            d.rectangle([cx - rx, cy - 8, cx + rx, cy + 14], fill=(40, 40, 46),
                        outline=DORADO, width=3)
    gx0, gy = a_px(X0, 0.02, caja)
    gx1, _ = a_px(X1, 0.02, caja)
    d.line([gx0, gy, gx1, gy], fill=GRIS, width=3)
    for tx in range(-6, 16, 2):
        px, py = a_px(tx, 0.02, caja)
        d.line([px, py, px, py + 12], fill=GRIS, width=3)


class Particulas:
    """Partículas trazadoras advectadas sobre el campo estacionario."""

    def __init__(self, campo, n=520, semilla=7):
        """Crea las partículas repartidas por la ventana del corte.

        Parámetros: campo de cargar_campo; n cantidad; semilla del
        generador. Devuelve: nada.
        """
        self.campo = campo
        self.rng = np.random.default_rng(semilla)
        self.x = self.rng.uniform(X0, X1, n)
        self.z = self.rng.uniform(0.15, Z1 - 0.2, n)

    def velocidad(self, x, z):
        """Interpola (Ux, Uz) de la rejilla en un punto.

        Parámetros: x, z en metros. Devuelve: tupla en m/s; (0, 0)
        dentro del sólido o fuera de la ventana.
        """
        gx, gz = self.campo["gx"], self.campo["gz"]
        if x < gx[0] or x > gx[-1] or z < gz[0] or z > gz[-1]:
            return 0.0, 0.0
        i = np.searchsorted(gx, x) - 1
        j = np.searchsorted(gz, z) - 1
        i = min(max(i, 0), len(gx) - 2)
        j = min(max(j, 0), len(gz) - 2)
        fx = (x - gx[i]) / (gx[i + 1] - gx[i])
        fz = (z - gz[j]) / (gz[j + 1] - gz[j])
        salida = []
        for rejilla in (self.campo["ux"], self.campo["uz"]):
            v = ((rejilla[j, i] * (1 - fx) + rejilla[j, i + 1] * fx) * (1 - fz)
                 + (rejilla[j + 1, i] * (1 - fx) + rejilla[j + 1, i + 1] * fx) * fz)
            salida.append(0.0 if np.isnan(v) else float(v))
        return salida[0], salida[1]

    def avanzar(self, dt_video=1.0 / FPS, escala_tiempo=0.16):
        """Avanza las partículas un fotograma en cámara lenta.

        Parámetros: dt_video segundos de vídeo; escala_tiempo factor
        de cámara lenta declarado. Devuelve: nada; las que salen o se
        atascan reaparecen en la entrada.
        """
        dt = dt_video * escala_tiempo
        for k in range(len(self.x)):
            ux, uz = self.velocidad(self.x[k], self.z[k])
            self.x[k] += ux * dt
            self.z[k] += uz * dt
            if (self.x[k] > X1 - 0.1 or self.z[k] < 0.05 or self.z[k] > Z1 - 0.05
                    or (abs(ux) < 0.4 and self.rng.random() < 0.05)):
                self.x[k] = X0 + self.rng.uniform(0, 0.6)
                self.z[k] = self.rng.uniform(0.15, Z1 - 0.2)

    def dibujar(self, d, caja):
        """Dibuja las partículas como puntos claros sobre el panel.

        Parámetros: d ImageDraw; caja del panel. Devuelve: nada.
        """
        for x, z in zip(self.x, self.z):
            px, py = a_px(x, z, caja)
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 250, 235))


def panel(img, caso, caja, campos, particulas, etiqueta, cd_texto=None):
    """Pinta un panel completo: campo, partículas, silueta y rótulo.

    Parámetros: img imagen base; caso; caja (x, y, ancho, alto);
    campos y particulas por caso; etiqueta del tren; cd_texto opcional
    con su cifra. Devuelve: nada.
    """
    px, py, ancho, alto = caja
    img.paste(imagen_campo(campos[caso], ancho, alto), (px, py))
    d = ImageDraw.Draw(img)
    particulas[caso].dibujar(d, caja)
    silueta(d, caso, caja)
    d.rectangle([px, py, px + ancho, py + alto], outline=DORADO, width=3)
    f = fuente(40, "ExtraBold")
    d.rounded_rectangle([px + 16, py + 14, px + 16 + d.textlength(etiqueta, font=f) + 36,
                         py + 74], 16, fill=(10, 10, 12))
    d.text((px + 34, py + 24), etiqueta, font=f, fill=DORADO)
    if cd_texto:
        f2 = fuente(52, "ExtraBold")
        w2 = d.textlength(cd_texto, font=f2)
        d.rounded_rectangle([px + ancho - w2 - 52, py + alto - 92,
                             px + ancho - 16, py + alto - 16], 16, fill=VINO)
        d.text((px + ancho - w2 - 34, py + alto - 82), cd_texto, font=f2, fill=BLANCO)


def cabecera(img, logo):
    """Pinta logo v2, REOX LAB y la pastilla de herramienta.

    Parámetros: img imagen base; logo Image del v2 dorado.
    Devuelve: nada.
    """
    img.paste(logo, (44, 36))
    d = ImageDraw.Draw(img)
    d.text((176, 52), "REOX LAB", font=fuente(54, "ExtraBold"), fill=BLANCO)
    d.text((178, 118), "Ciencia y tecnología sin humo", font=fuente(30, "Regular"),
           fill=GRIS)
    f = fuente(34, "SemiBold")
    texto = "Modelado con OpenFOAM"
    w = d.textlength(texto, font=f)
    d.rounded_rectangle([W - w - 76, 56, W - 40, 122], 30, fill=VINO)
    d.text((W - w - 58, 70), texto, font=f, fill=BLANCO)


def escala_color(img, y):
    """Pinta la escala de color común |U| en km/h.

    Parámetros: img imagen base; y altura de la barra.
    Devuelve: nada. Misma escala en ambos trenes: 0 a 156 km/h.
    """
    d = ImageDraw.Draw(img)
    x0, ancho = 90, 590
    for i in range(ancho):
        t = 1.3 * i / ancho
        color = tuple(paleta(np.array([t]))[0])
        d.line([x0 + i, y, x0 + i, y + 26], fill=color)
    d.rectangle([x0, y, x0 + ancho, y + 26], outline=GRIS, width=2)
    f = fuente(30, "SemiBold")
    d.text((x0, y + 34), "0", font=f, fill=GRIS)
    texto_centrado(d, y + 34, "120 km/h", f, GRIS, x0 + ancho / 1.3 - 55)
    d.text((x0 + ancho - 70, y + 34), "156", font=f, fill=GRIS)
    d.text((x0 + ancho + 26, y - 4), "velocidad del aire", font=f, fill=GRIS)


def perfil_estela(datos_perfil, ancho=980, alto=300):
    """Dibuja el perfil de velocidad en la estela (x = 27 m).

    Parámetros: datos_perfil dict caso -> (z, |U|) en m y m/s;
    ancho/alto del gráfico. Devuelve: Image con ambas curvas y ejes.
    """
    img = Image.new("RGB", (ancho, alto), (24, 24, 28))
    d = ImageDraw.Draw(img)
    mx0, my0, mx1, my1 = 90, 30, ancho - 40, alto - 60
    d.line([mx0, my0, mx0, my1], fill=GRIS, width=2)
    d.line([mx0, my1, mx1, my1], fill=GRIS, width=2)
    colores = {"vapor": (230, 90, 70), "moderno": DORADO}
    for caso, (z, u) in datos_perfil.items():
        pts = [(mx0 + min(uu, 144) / 144 * (mx1 - mx0),
                my1 - min(zz, 6) / 6 * (my1 - my0)) for zz, uu in zip(z, u)]
        d.line(pts, fill=colores[caso], width=5)
    f = fuente(30, "SemiBold")
    d.text((mx0, alto - 48), "0", font=f, fill=GRIS)
    texto_centrado(d, alto - 48, "velocidad tras el tren (km/h)", f, GRIS,
                   (mx0 + mx1) // 2)
    d.text((mx1 - 110, alto - 48), "144", font=f, fill=GRIS)
    d.text((14, my0), "6 m", font=f, fill=GRIS)
    d.text((14, my1 - 36), "0", font=f, fill=GRIS)
    d.text((mx1 - 430, my0 + 6), "— vapor", font=f, fill=colores["vapor"])
    d.text((mx1 - 430, my0 + 48), "— moderno", font=f, fill=colores["moderno"])
    d.rectangle([0, 0, ancho - 1, alto - 1], outline=DORADO, width=3)
    return img


def cargar_perfil(caso):
    """Carga el perfil de estela muestreado de un caso.

    Parámetros: caso. Devuelve: (z en m, |U| en km/h) como arrays.
    """
    rutas = glob.glob(f"{RAIZ}/casos/{caso}/postProcessing/sampleDict/*/corteCentral.xy")
    datos = np.loadtxt(sorted(rutas)[-1])
    cerca = np.abs(datos[:, 0] - 27.0) < 0.45
    datos = datos[cerca]
    # Promedio por franjas de altura de 0,1 m: el corte trae puntos
    # de varias x cercanas y sin agrupar la curva sale en zigzag.
    z_crudo = datos[:, 2]
    u_crudo = np.hypot(datos[:, 3], datos[:, 5]) * 3.6
    z, u = [], []
    for z0 in np.arange(0.3, 6.0, 0.1):
        m = (z_crudo >= z0) & (z_crudo < z0 + 0.1)
        if m.sum() >= 2:
            z.append(z0 + 0.05)
            u.append(float(u_crudo[m].mean()))
    return np.array(z), np.array(u)


def tarjeta_final(logo_grande):
    """Devuelve la tarjeta de suscripción de cierre (42-45 s).

    Parámetros: logo_grande Image del v2. Devuelve: Image 1080x1920
    fondo vino con ¡Suscríbete!, lema y @reoxlab.
    """
    img = Image.new("RGB", (W, H), VINO)
    img.paste(logo_grande, ((W - logo_grande.width) // 2, 330))
    d = ImageDraw.Draw(img)
    texto_centrado(d, 920, "¡Suscríbete!", fuente(96, "ExtraBold"), DORADO)
    texto_centrado(d, 1060, "Ciencia y tecnología sin humo", fuente(52, "SemiBold"))
    texto_centrado(d, 1160, "@reoxlab", fuente(64, "ExtraBold"), DORADO)
    texto_centrado(d, 1300, "Comenta TREN y te llega el código",
                   fuente(40, "Regular"), BLANCO)
    return img


def main():
    """Renderiza el vídeo completo y la portada de t = 30 s.

    Sin parámetros. Devuelve: nada; escribe en resultados/ el MP4
    45,0 s con el tema CC0 épica y la portada PNG.
    """
    with open(f"{RAIZ}/resultados/resultados.json") as f:
        res = json.load(f)
    cd_v, cd_m = res["vapor"]["cd_media_700_900"], res["moderno"]["cd_media_700_900"]
    cociente, ahorro = res["cociente"], res["ahorro_pct"]
    f_v, f_m = res["vapor"]["fuerza_n"] / 1000, res["moderno"]["fuerza_n"] / 1000
    campos = {c: cargar_campo(c) for c in ("vapor", "moderno")}
    particulas = {c: Particulas(campos[c], semilla=7 + i)
                  for i, c in enumerate(("vapor", "moderno"))}
    logo = Image.open(f"{RAIZ}/assets/logo-v2.png").convert("RGB").resize((112, 112))
    logo_grande = Image.open(f"{RAIZ}/assets/logo-v2.png").convert("RGB").resize((460, 460))
    paraview = {}
    for caso in ("vapor", "moderno"):
        ruta = f"{RAIZ}/resultados/paraview-{caso}.png"
        if os.path.exists(ruta):
            paraview[caso] = Image.open(ruta).convert("RGB").crop((330, 270, 1070, 450)).resize((980, 330))
    perfil = perfil_estela({c: cargar_perfil(c) for c in ("vapor", "moderno")})
    salida = f"{RAIZ}/resultados/tren-vapor-vs-moderno-9x16-v100.mp4"
    musica = f"{RAIZ}/assets/reoxlab-tema-epica-45s-norm.wav"
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", musica,
         "-t", "45", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
         "-preset", "medium", "-c:a", "aac", "-b:a", "160k",
         "-shortest", salida],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    total = int(FPS * DUR)
    for n in range(total):
        t = n / FPS
        for p in particulas.values():
            p.avanzar()
        if t >= 42:
            img = tarjeta_final(logo_grande)
            proc.stdin.write(np.asarray(img, dtype=np.uint8).tobytes())
            continue
        img = Image.new("RGB", (W, H), CARBON)
        cabecera(img, logo)
        d = ImageDraw.Draw(img)
        if t < 3:
            texto_centrado(d, 205, "¿Cuánto arrastre ahorró", fuente(66, "ExtraBold"))
            texto_centrado(d, 285, "un siglo de diseño?", fuente(66, "ExtraBold"), DORADO)
            panel(img, "vapor", (30, 400, 1020, 430), campos, particulas, "VAPOR")
            panel(img, "moderno", (30, 880, 1020, 430), campos, particulas, "MODERNO")
            d = ImageDraw.Draw(img)
            texto_centrado(d, 1370, "Al final: los dos Cd medidos",
                           fuente(52, "ExtraBold"), DORADO)
            texto_centrado(d, 1450, "a 120 km/h, misma vía", fuente(44, "SemiBold"), GRIS)
            escala_color(img, 1560)
        elif t < 10:
            texto_centrado(d, 215, "El de vapor: frente plano", fuente(64, "ExtraBold"))
            panel(img, "vapor", (30, 330, 1020, 620), campos, particulas, "VAPOR")
            d = ImageDraw.Draw(img)
            texto_centrado(d, 1010, "120 km/h", fuente(110, "ExtraBold"), DORADO)
            texto_centrado(d, 1160, "el aire choca, se frena y se despega",
                           fuente(46, "SemiBold"))
            texto_centrado(d, 1240, "geometría simplificada declarada",
                           fuente(38, "Regular"), GRIS)
            escala_color(img, 1400)
            texto_centrado(d, 1520, "flujo en cámara lenta", fuente(36, "Regular"), GRIS)
        elif t < 20:
            texto_centrado(d, 215, "El moderno: morro afilado", fuente(64, "ExtraBold"))
            panel(img, "moderno", (30, 330, 1020, 620), campos, particulas, "MODERNO")
            d = ImageDraw.Draw(img)
            if t < 15:
                texto_centrado(d, 1010, "2,8 × 3,4 m", fuente(96, "ExtraBold"), DORADO)
                texto_centrado(d, 1160, "la misma sección máxima que el vapor",
                               fuente(46, "SemiBold"))
            else:
                texto_centrado(d, 1010, "120 km/h", fuente(110, "ExtraBold"), DORADO)
                texto_centrado(d, 1160, "misma velocidad, misma escala de color",
                               fuente(46, "SemiBold"))
            escala_color(img, 1400)
            texto_centrado(d, 1520, "el aire se aparta sin despegarse",
                           fuente(40, "Regular"), GRIS)
        elif t < 24:
            texto_centrado(d, 215, "El solver, por dentro", fuente(64, "ExtraBold"))
            if "vapor" in paraview:
                img.paste(paraview["vapor"], (50, 330))
                d = ImageDraw.Draw(img)
                d.rectangle([50, 330, 1030, 660], outline=DORADO, width=3)
                texto_centrado(d, 680, "corte ParaView del caso vapor",
                               fuente(36, "Regular"), GRIS)
            codigo = ["application   simpleFoam;",
                      "model         kOmegaSST;",
                      "magUInf       33.333;  // 120 km/h",
                      "Aref          9.52;    // m2",
                      "dragDir       (1 0 0);",
                      "patches       (tren);"]
            d.rounded_rectangle([50, 760, 1030, 1180], 20, fill=(24, 24, 28),
                                outline=DORADO, width=3)
            for i, linea in enumerate(codigo):
                d.text((90, 795 + i * 62), linea, font=fuente(40, "Regular"),
                       fill=BLANCO)
            celdas_v = res["vapor"]["celdas"] or 0
            celdas_m = res["moderno"]["celdas"] or 0
            texto_centrado(d, 1240, f"malla 3D: {celdas_v:,} celdas (vapor)".replace(",", " "),
                           fuente(44, "SemiBold"))
            texto_centrado(d, 1320, f"{celdas_m:,} celdas (moderno)".replace(",", " "),
                           fuente(44, "SemiBold"))
            texto_centrado(d, 1400, "suelo móvil · cierre trasero común",
                           fuente(40, "Regular"), GRIS)
        elif t < 36:
            if t < 26:
                texto_centrado(d, 215, "Y eso no es lo peor:", fuente(64, "ExtraBold"))
                texto_centrado(d, 295, "mira la estela", fuente(64, "ExtraBold"), DORADO)
            else:
                texto_centrado(d, 215, "Misma escala, dos estelas",
                               fuente(64, "ExtraBold"))
                texto_centrado(d, 295, "Cd medido en cada tren",
                               fuente(46, "SemiBold"), GRIS)
            cd_v_txt = f"Cd = {fmt(cd_v)}" if t >= 26 else None
            cd_m_txt = f"Cd = {fmt(cd_m)}" if t >= 29 else None
            panel(img, "vapor", (30, 400, 1020, 400), campos, particulas,
                  "VAPOR", cd_v_txt)
            panel(img, "moderno", (30, 840, 1020, 400), campos, particulas,
                  "MODERNO", cd_m_txt)
            if t >= 31:
                img.paste(perfil, (50, 1280))
            else:
                d = ImageDraw.Draw(img)
                escala_color(img, 1330)
        else:
            texto_centrado(d, 215, "El veredicto", fuente(64, "ExtraBold"))
            panel(img, "vapor", (30, 330, 1020, 340), campos, particulas,
                  "VAPOR", f"Cd = {fmt(cd_v)}")
            panel(img, "moderno", (30, 700, 1020, 340), campos, particulas,
                  "MODERNO", f"Cd = {fmt(cd_m)}")
            d = ImageDraw.Draw(img)
            texto_centrado(d, 1090, f"×{fmt(cociente, 1)}", fuente(150, "ExtraBold"), DORADO)
            texto_centrado(d, 1270, "más arrastra el vapor a 120 km/h",
                           fuente(48, "SemiBold"))
            texto_centrado(d, 1370,
                           f"{fmt(f_v, 1)} kN contra {fmt(f_m, 1)} kN",
                           fuente(56, "ExtraBold"))
            texto_centrado(d, 1470, f"un {fmt(ahorro, 0)} % menos de fuerza",
                           fuente(46, "SemiBold"), GRIS)
        if abs(t - 30.0) < 0.5 / FPS:
            img.save(f"{RAIZ}/resultados/tren-vapor-vs-moderno-portada.png")
        proc.stdin.write(np.asarray(img, dtype=np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
    print("video", salida, "retorno", proc.returncode)


if __name__ == "__main__":
    main()
