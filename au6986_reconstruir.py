#!/usr/bin/env python3
"""
au6986_reconstruir.py - monta a imagem do disco (FAT32) a partir da copia crua da NAND. NAO toca no pendrive.

Entrada: dump/dados.bin (2048 blocos x 256 paginas x 4096) e dump/cabecalhos.bin (16 bytes por pagina).
Saida:   recuperado/imagem_fat32.img (1948 MiB = zona 0 com 972 blocos logicos + zona 1 com 976)
         recuperado/relatorio.txt, recuperado/mapa_logico.csv, recuperado/bloco_ambiguo_NNNN.bin

Regras (deduzidas da analise dos cabecalhos e conferidas com o setor de boot / FAT / diretorio raiz):
  - zona = bloco_fisico // 1024; numero logico = cabecalho[1:3] (4095 = pagina apagada)
  - dentro do bloco, pagina fisica p = pagina logica p (o FAT32 confirmou: boot na pag. 0, FAT na pag. 51)
  - blocos de sistema do FTL (paginas alternadas com logico 0 e paginas apagadas) sao ignorados
  - numero logico do bloco = valor mais comum nas paginas gravadas (precisa aparecer >= 3 vezes)
  - base = copia sem paginas apagadas (se houver duas, fica a que nao e toda zero);
    blocos parcialmente gravados (de atualizacao) sao sobrepostos a base, so nas paginas gravadas
"""
import collections
import csv
import os
import shutil
import struct

PAG, PAGS = 4096, 256
BLK = PAG * PAGS
LOGICOS = {0: 972, 1: 976}
DUMP, OUT = "dump", "recuperado"


def main():
    os.makedirs(OUT, exist_ok=True)
    if shutil.disk_usage(OUT).free < 2000 * 2**20:
        print("Pouco espaco em disco: a imagem precisa de ~1,95 GiB livres. Nada foi feito.")
        return
    rel = open(os.path.join(OUT, "relatorio.txt"), "w", encoding="utf-8")

    def p(m=""):
        print(m)
        rel.write(m + "\n")

    cab = open(os.path.join(DUMP, "cabecalhos.bin"), "rb").read()
    dados = open(os.path.join(DUMP, "dados.bin"), "rb")
    nblocos = len(cab) // (PAGS * 16)

    def bloco(b):
        dados.seek(b * BLK)
        return dados.read(BLK)

    cand = collections.defaultdict(list)
    ambiguos = []
    sistema = 0
    for b in range(nblocos):
        vals = [(cab[(b * PAGS + q) * 16 + 1] << 8) | cab[(b * PAGS + q) * 16 + 2] for q in range(PAGS)]
        gravadas = [q for q in range(PAGS) if vals[q] != 4095]
        if not gravadas:
            continue
        c = collections.Counter(vals[q] for q in gravadas)
        if set(c) == {0} and len(gravadas) == 128:
            sistema += 1
            continue
        lb, n = c.most_common(1)[0]
        if n < 3:
            ambiguos.append(b)
            continue
        cand[(b // 1024, lb)].append({"fis": b, "gravadas": gravadas, "apagadas": PAGS - len(gravadas)})

    p(f"blocos de sistema ignorados: {sistema}; blocos com numero logico ilegivel: {ambiguos}")
    img = open(os.path.join(OUT, "imagem_fat32.img"), "wb")
    mapa = csv.writer(open(os.path.join(OUT, "mapa_logico.csv"), "w", newline=""))
    mapa.writerow(["zona", "logico", "offset_MiB", "base", "sobrepostos", "obs"])
    faltando = []
    deslocamento = 0
    for z in (0, 1):
        for lb in range(LOGICOS[z]):
            cs = cand.get((z, lb), [])
            bases = [c for c in cs if c["apagadas"] == 0]
            sobre = [c for c in cs if c["apagadas"] > 0]
            obs = ""
            if len(bases) > 1:
                com_dados = [c for c in bases if any(bloco(c["fis"]))]
                obs = f"bases {[c['fis'] for c in bases]}; escolhida a que tem dados"
                bases = com_dados[-1:] or bases[-1:]
            if bases:
                buf = bytearray(bloco(bases[0]["fis"]))
            else:
                buf = bytearray(BLK)
                if not sobre:
                    faltando.append((z, lb))
                    obs = "SEM COPIA (preenchido com zeros)"
            for c in sorted(sobre, key=lambda c: c["fis"]):
                dado = bloco(c["fis"])
                for q in c["gravadas"]:
                    buf[q * PAG:(q + 1) * PAG] = dado[q * PAG:(q + 1) * PAG]
            img.write(buf)
            mapa.writerow([z, lb, deslocamento, bases[0]["fis"] if bases else "",
                           " ".join(str(c["fis"]) for c in sobre), obs])
            deslocamento += 1
    img.close()
    for b in ambiguos:
        open(os.path.join(OUT, f"bloco_ambiguo_{b:04d}.bin"), "wb").write(bloco(b))
    resolver_ambiguos(p, bloco, faltando, ambiguos)

    v = open(os.path.join(OUT, "imagem_fat32.img"), "rb").read(512)
    tot = struct.unpack_from("<I", v, 32)[0]
    res = struct.unpack_from("<H", v, 14)[0]
    boot_ok = v[510:512] == bytes([0x55, 0xAA])
    p(f"imagem: {deslocamento} MiB; setor de boot {'OK' if boot_ok else 'AUSENTE'}, "
      f"tipo {v[82:90]!r}, tamanho declarado {tot * 512 / 2**20:.0f} MiB")
    with open(os.path.join(OUT, "imagem_fat32.img"), "rb") as f:
        f.seek(res * 512)
        p(f"FAT1 comeca com {f.read(8).hex(' ')} (esperado f8 ff ff 0f ...)")
    p(f"blocos logicos sem copia: {faltando}")
    p("Pronto. Abra recuperado\\imagem_fat32.img com 7-Zip, OSFMount, DMDE ou PhotoRec.")
    rel.close()


MAGICOS = [b"\xff\xd8\xff", b"%PDF", b"PK\x03\x04", b"\xd0\xcf\x11\xe0", b"\x89PNG", b"ID3",
           b"RIFF", b"\x00\x00\x00\x18ftyp", b"\x00\x00\x00\x1cftyp", b"\x00\x00\x00\x20ftyp", b"GIF8", b"Rar!"]


def inicios_de_arquivo(f):
    """Percorre o FAT32 (entradas vivas e apagadas) e devolve os clusters iniciais de arquivos."""
    f.seek(0)
    v = f.read(512)
    spc, res, nf = v[13], struct.unpack_from("<H", v, 14)[0], v[16]
    fatsz, raiz = struct.unpack_from("<I", v, 36)[0], struct.unpack_from("<I", v, 44)[0]
    dados0 = (res + nf * fatsz) * 512
    tam_cl = spc * 512
    f.seek(res * 512)
    fat = f.read(fatsz * 512)
    nent = len(fat) // 4

    def cadeia(c, limite=4096):
        out = []
        while 2 <= c < nent and len(out) < limite:
            out.append(c)
            c = struct.unpack_from("<I", fat, c * 4)[0] & 0x0FFFFFFF
        return out

    inicios, vistos, pilha = [], set(), [raiz]
    while pilha:
        d = pilha.pop()
        if d in vistos:
            continue
        vistos.add(d)
        for c in cadeia(d, 512):
            f.seek(dados0 + (c - 2) * tam_cl)
            blk = f.read(tam_cl)
            for i in range(0, len(blk), 32):
                e = blk[i:i + 32]
                if e[0] == 0:
                    break
                if e[11] == 0x0F or e[0:1] == b".":
                    continue
                cl = (struct.unpack_from("<H", e, 20)[0] << 16) | struct.unpack_from("<H", e, 26)[0]
                if cl < 2:
                    continue
                if e[11] & 0x10 and e[0] != 0xE5:
                    pilha.append(cl)
                elif not e[11] & 0x18 and struct.unpack_from("<I", e, 28)[0] > 0:
                    inicios.append(cl)
    return inicios, dados0, tam_cl


def resolver_ambiguos(p, bloco, faltando, ambiguos):
    """Escolhe, para cada bloco logico sem copia, o bloco ambiguo cujo conteudo bate com os inicios de arquivo."""
    if not faltando or not ambiguos:
        return
    caminho = os.path.join(OUT, "imagem_fat32.img")
    with open(caminho, "r+b") as f:
        inicios, dados0, tam_cl = inicios_de_arquivo(f)
        p(f"[ambiguos] {len(inicios)} inicios de arquivo no FAT32")
        usados = set()
        for z, lb in faltando:
            off = (lb if z == 0 else LOGICOS[0] + lb) * BLK
            alvo = [(dados0 + (c - 2) * tam_cl) - off for c in inicios]
            alvo = [a for a in alvo if 0 <= a < BLK]
            notas = {}
            for b in ambiguos:
                if b in usados or (b // 1024) != z:
                    continue
                d = bloco(b)
                notas[b] = sum(1 for a in alvo if any(d[a:a + 12].startswith(m) for m in MAGICOS))
            p(f"[ambiguos] zona {z} logico {lb}: {len(alvo)} inicios de arquivo dentro; acertos por candidato {notas}")
            if notas:
                melhor = max(notas, key=notas.get)
                outros = [v for k, v in notas.items() if k != melhor]
                if notas[melhor] >= 2 and all(notas[melhor] >= 3 * max(1, v) for v in outros):
                    f.seek(off)
                    f.write(bloco(melhor))
                    usados.add(melhor)
                    p(f"[ambiguos] -> logico {lb} preenchido com o bloco fisico {melhor}")
                else:
                    p(f"[ambiguos] -> sem decisao segura para o logico {lb}; ficou com zeros")


if __name__ == "__main__":
    main()
