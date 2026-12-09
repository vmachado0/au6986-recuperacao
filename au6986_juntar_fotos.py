#!/usr/bin/env python3
"""Copia todas as fotos/imagens recuperadas (recuperado/arquivos e recuperado/apagados_novos) para uma unica
pasta recuperado/fotos, sem subpastas. Nomes repetidos ganham sufixo (2), (3)... Gera fotos/indice.csv com a
origem de cada uma. Ignora arquivos de sistema do macOS (._*, .Spotlight) e Thumbs.db. Nao altera os originais."""
import csv, os, re, shutil
R = "recuperado"; DEST = os.path.join(R, "fotos")
EXT = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".heic", ".webp"}
os.makedirs(DEST, exist_ok=True)
idx = csv.writer(open(os.path.join(DEST, "indice.csv"), "w", newline="", encoding="utf-8-sig"))
idx.writerow(["foto", "bytes", "origem"])
n = 0
for origem in ("arquivos", "apagados_novos"):
    base = os.path.join(R, origem)
    for raiz, _, ns in os.walk(base):
        if ".Spotlight" in raiz or "System Volume" in raiz:
            continue
        for nome in sorted(ns):
            raiz_n, ext = os.path.splitext(nome)
            if ext.lower() not in EXT or nome.startswith("._"):
                continue
            raiz_n = re.sub(r"__cl\d+$", "", raiz_n)
            final, k = raiz_n + ext, 2
            while os.path.exists(os.path.join(DEST, final)):
                final, k = f"{raiz_n} ({k}){ext}", k + 1
            src = os.path.join(raiz, nome)
            shutil.copy2(src, os.path.join(DEST, final))
            idx.writerow([final, os.path.getsize(src), os.path.join(origem, os.path.relpath(src, base))])
            n += 1
print(f"{n} imagens copiadas para {DEST}")
