#!/usr/bin/env python3
"""Confere a integridade dos arquivos copiados (assinaturas de inicio/fim). Nao altera nada."""
import os, sys, zipfile, collections
pasta = sys.argv[1] if len(sys.argv) > 1 else "arquivos"
base = os.path.join("recuperado", pasta)
res = collections.Counter(); ruins = []
for raiz, _, nomes in os.walk(base):
    for n in nomes:
        p = os.path.join(raiz, n); ext = n.rsplit(".", 1)[-1].lower() if "." in n else ""
        if n.startswith("._") or ".Spotlight" in p or "System Volume" in p:
            continue
        try:
            d = open(p, "rb").read()
        except OSError:
            continue
        if ext == "pdf":
            ok = d.startswith(b"%PDF") and b"%%EOF" in d[-2048:]
        elif ext in ("jpg", "jpeg"):
            ok = d.startswith(b"\xff\xd8") and b"\xff\xd9" in d[-64:]
        elif ext in ("docx", "xlsx", "pptx", "zip", "odt"):
            try:
                ok = zipfile.ZipFile(p).testzip() is None
            except Exception:
                ok = False
        elif ext in ("doc", "xls", "ppt"):
            ok = d.startswith(b"\xd0\xcf\x11\xe0")
        elif ext == "png":
            ok = d.startswith(b"\x89PNG") and b"IEND" in d[-32:]
        else:
            continue
        res[(ext, ok)] += 1
        if not ok:
            ruins.append(p)
with open(os.path.join("recuperado", f"verificacao_{pasta}.txt"), "w", encoding="utf-8") as f:
    for k, v in sorted(res.items()):
        f.write(f"{k[0]:5s} {'OK' if k[1] else 'FALHOU'} {v}\n")
    f.write("\nArquivos que falharam:\n" + "\n".join(ruins) + "\n")
print("pronto")
