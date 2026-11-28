"""Couvertures « ON T'A MENTI » sur une image Blender sans texte.
usage : python couverture.py fond_9x16.png dossier_sortie/ [y_avion]
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

RACINE = Path(__file__).resolve().parents[2]
POLICE = str(RACINE / "assets/polices/ArchivoBlack-Regular.ttf")
BLANC, ORANGE, ENCRE = (255, 255, 255), (255, 107, 44), (17, 32, 58)


def remplir(fond, w, h):
    im = Image.open(fond).convert("RGB")
    s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def ligne(d, texte, cx, y, taille, couleur, largeur_max):
    while True:
        f = ImageFont.truetype(POLICE, taille)
        l, t, r, b = d.textbbox((0, 0), texte, font=f, stroke_width=taille // 9)
        if r - l <= largeur_max or taille < 40:
            break
        taille -= 4
    d.text((cx - (r - l) // 2 - l, y - t), texte, font=f, fill=couleur,
           stroke_width=taille // 9, stroke_fill=ENCRE)
    return y + (b - t)


def ombre(im, boite):
    """Voile sombre et doux derrière le titre pour la lisibilité."""
    voile = Image.new("L", im.size, 0)
    ImageDraw.Draw(voile).rectangle(boite, fill=110)
    voile = voile.filter(ImageFilter.GaussianBlur(60))
    noir = Image.new("RGB", im.size, ENCRE)
    return Image.composite(noir, im, voile)


def couverture(fond, sortie, w, h, y0, taille):
    im = remplir(fond, w, h)
    im = ombre(im, (0, y0 - taille // 3, w, y0 + int(taille * 2.5)))
    d = ImageDraw.Draw(im)
    y = ligne(d, "ON T'A", w // 2, y0, taille, BLANC, int(w * .86))
    ligne(d, "MENTI", w // 2, y + taille // 6, int(taille * 1.12), ORANGE, int(w * .86))
    im.save(sortie, optimize=True)
    print(sortie, im.size)


def couverture16(fond_vertical, sortie, y_centre):
    """16:9 tirée de l'image verticale : bande large autour de l'avion, titre sur une ligne."""
    im = Image.open(fond_vertical).convert("RGB")
    s = 1280 / im.width
    im = im.resize((1280, round(im.height * s)), Image.LANCZOS)
    y = max(0, min(im.height - 720, round(y_centre * s) - 360))
    im = im.crop((0, y, 1280, y + 720))
    im = ombre(im, (0, 0, 1280, 190))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(POLICE, 112); st = 13
    parts = [("ON T'A ", BLANC), ("MENTI", ORANGE)]
    larg = [d.textbbox((0, 0), t, font=f, stroke_width=st)[2] for t, _ in parts]
    x = (1280 - sum(larg)) // 2
    for (t, c), w in zip(parts, larg):
        d.text((x, 34), t, font=f, fill=c, stroke_width=st, stroke_fill=ENCRE); x += w
    im.save(sortie, optimize=True)
    print(sortie, im.size)


if __name__ == "__main__":
    f9, out = sys.argv[1], Path(sys.argv[2])
    y_avion = int(sys.argv[3]) if len(sys.argv) > 3 else 900
    couverture(f9, out / "couverture.png", 1080, 1920, 300, 190)
    couverture16(f9, out / "couverture_16x9.png", y_avion)
