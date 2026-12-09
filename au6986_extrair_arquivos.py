#!/usr/bin/env python3
"""
au6986_extrair_arquivos.py - copia os arquivos (nao apagados) de recuperado/imagem_fat32.img para
recuperado/arquivos/, com os nomes longos. NAO toca no pendrive nem altera a imagem.

Gera recuperado/lista_arquivos.csv (caminho, tamanho, situacao). Situacao "INCOMPLETO" = o arquivo passa
por um dos 2 MiB sem copia na NAND (blocos logicos 315 e 326 da zona 0): o trecho correspondente fica zerado.
Arquivos apagados nao sao copiados aqui (para eles, use PhotoRec ou DMDE sobre a imagem).
"""
import csv
import os
import shutil
import struct

IMG = os.path.join("recuperado", "imagem_fat32.img")
DEST = os.path.join("recuperado", "arquivos")
BURACOS_MIB = [315, 326]          # offsets (MiB) sem copia na NAND
INVALIDOS = '<>:"/\\|?*'


def limpo(nome):
    nome = "".join("_" if c in INVALIDOS or ord(c) < 32 else c for c in nome).strip().rstrip(".")
    return nome or "_"


def main():
    f = open(IMG, "rb")
    v = f.read(512)
    spc, res, nf = v[13], struct.unpack_from("<H", v, 14)[0], v[16]
    fatsz, raiz = struct.unpack_from("<I", v, 36)[0], struct.unpack_from("<I", v, 44)[0]
    dados0 = (res + nf * fatsz) * 512
    tam_cl = spc * 512
    f.seek(res * 512)
    fat = f.read(fatsz * 512)
    nent = len(fat) // 4
    buracos = [(m * 2**20, (m + 1) * 2**20) for m in BURACOS_MIB]

    def cadeia(c):
        out, vistos = [], set()
        while 2 <= c < nent and c not in vistos:
            vistos.add(c)
            out.append(c)
            c = struct.unpack_from("<I", fat, c * 4)[0] & 0x0FFFFFFF
        return out

    def ler_cluster(c):
        f.seek(dados0 + (c - 2) * tam_cl)
        return f.read(tam_cl)

    def toca_buraco(cs):
        for c in cs:
            o = dados0 + (c - 2) * tam_cl
            if any(a <= o < b for a, b in buracos):
                return True
        return False

    def entradas(cl_dir):
        lfn = {}
        for c in cadeia(cl_dir):
            blk = ler_cluster(c)
            for i in range(0, len(blk), 32):
                e = blk[i:i + 32]
                if e[0] == 0:
                    return
                if e[0] == 0xE5:
                    lfn = {}
                    continue
                if e[11] == 0x0F:
                    seq = e[0] & 0x1F
                    parte = (e[1:11] + e[14:26] + e[28:32]).decode("utf-16le", "ignore")
                    lfn[seq] = parte.split("\x00")[0].replace("￿", "")
                    continue
                curto = e[0:8].decode("cp850").rstrip()
                ext = e[8:11].decode("cp850").rstrip()
                nome = "".join(lfn[k] for k in sorted(lfn)) if lfn else (curto + ("." + ext if ext else ""))
                lfn = {}
                if e[11] & 0x08 or nome in (".", ".."):
                    continue
                cl = (struct.unpack_from("<H", e, 20)[0] << 16) | struct.unpack_from("<H", e, 26)[0]
                yield nome, e[11], cl, struct.unpack_from("<I", e, 28)[0]

    # 1a passada: listar e somar tamanhos
    arquivos, pilha, vistos = [], [(raiz, "")], set()
    while pilha:
        cl, caminho = pilha.pop()
        if cl in vistos:
            continue
        vistos.add(cl)
        for nome, attr, c, tam in entradas(cl):
            rel = os.path.join(caminho, limpo(nome))
            if attr & 0x10:
                if c >= 2:
                    pilha.append((c, rel))
            else:
                arquivos.append((rel, c, tam))
    total = sum(t for _, _, t in arquivos)
    print(f"{len(arquivos)} arquivos, {total / 2**20:.1f} MiB")
    if shutil.disk_usage("recuperado").free < total + 200 * 2**20:
        print("Pouco espaco em disco para copiar os arquivos. Nada foi copiado.")
        return

    lista = csv.writer(open(os.path.join("recuperado", "lista_arquivos.csv"), "w", newline="", encoding="utf-8-sig"))
    lista.writerow(["arquivo", "bytes", "situacao"])
    incompletos = 0
    for rel, c, tam in arquivos:
        cs = cadeia(c) if tam else []
        precisa = (tam + tam_cl - 1) // tam_cl
        situacao = "OK"
        if len(cs) < precisa:
            situacao = "CADEIA CURTA (FAT danificada?)"
        elif toca_buraco(cs[:precisa]):
            situacao = "INCOMPLETO (trecho zerado)"
            incompletos += 1
        destino = os.path.join(DEST, rel)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "wb") as out:
            falta = tam
            for cc in cs[:precisa]:
                bloco = ler_cluster(cc)
                out.write(bloco[:min(falta, tam_cl)])
                falta -= tam_cl
        lista.writerow([rel, tam, situacao])
    print(f"Copiados para {DEST}. Incompletos: {incompletos}. Detalhes em recuperado\\lista_arquivos.csv")


if __name__ == "__main__":
    main()
