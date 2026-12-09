#!/usr/bin/env python3
"""
au6986_recuperar_apagados.py - recupera arquivos APAGADOS de recuperado/imagem_fat32.img. NAO toca no pendrive
nem altera a imagem.

No FAT32, apagar um arquivo troca o 1o byte da entrada por E5 e zera a cadeia na FAT; os dados continuam no
lugar ate serem sobrescritos. Para cada entrada apagada (inclusive dentro de pastas apagadas):
  - nome longo reconstruido das entradas LFN (o 1o caractere do nome curto e recuperado pelo checksum);
  - dados lidos de forma CONTIGUA a partir do cluster inicial (o que vale para a maioria dos arquivos);
  - situacao: INTEIRO (todos os clusters estao livres na FAT), SOBRESCRITO_xx% (parte dos clusters hoje
    pertence a arquivos vivos) ou INICIO_INVALIDO.
Saida: recuperado/apagados/<pasta>/<nome> e recuperado/lista_apagados.csv
Uso: python au6986_recuperar_apagados.py [--so-listar]
"""
import csv
import os
import shutil
import struct
import sys

IMG = os.path.join("recuperado", "imagem_fat32.img")
DEST = os.path.join("recuperado", "apagados")
INVALIDOS = '<>:"/\\|?*'
PULAR = (".Spotlight-V100", ".Trashes", ".fseventsd", "System Volume Information")


def limpo(nome):
    nome = "".join("_" if c in INVALIDOS or ord(c) < 32 else c for c in nome).strip().rstrip(".")
    return nome or "_"


def checksum(sfn11):
    s = 0
    for b in sfn11:
        s = (((s & 1) << 7) + (s >> 1) + b) & 0xFF
    return s


def main():
    so_listar = "--so-listar" in sys.argv
    f = open(IMG, "rb")
    v = f.read(512)
    spc, res, nf = v[13], struct.unpack_from("<H", v, 14)[0], v[16]
    fatsz, raiz = struct.unpack_from("<I", v, 36)[0], struct.unpack_from("<I", v, 44)[0]
    total_set = struct.unpack_from("<I", v, 32)[0]
    dados0 = (res + nf * fatsz) * 512
    tam_cl = spc * 512
    n_cl = (total_set * 512 - dados0) // tam_cl + 2
    f.seek(res * 512)
    fat = f.read(fatsz * 512)

    def entrada_fat(c):
        return struct.unpack_from("<I", fat, c * 4)[0] & 0x0FFFFFFF

    def cadeia(c):
        out, vistos = [], set()
        while 2 <= c < n_cl and c not in vistos:
            vistos.add(c)
            out.append(c)
            c = entrada_fat(c)
        return out

    def ler(c, n=1):
        f.seek(dados0 + (c - 2) * tam_cl)
        return f.read(tam_cl * n)

    def entradas(clusters):
        """Devolve (nome, apagado, attr, cluster, tamanho) de todas as entradas, inclusive apagadas."""
        lfn = []
        for c in clusters:
            blk = ler(c)
            for i in range(0, len(blk), 32):
                e = blk[i:i + 32]
                if e[0] == 0:
                    return
                if e[11] == 0x0F:
                    lfn.append(e)
                    continue
                apagado = e[0] == 0xE5
                nome = None
                if lfn:
                    soma = lfn[-1][13]
                    partes = [(x[1:11] + x[14:26] + x[28:32]).decode("utf-16le", "ignore") for x in reversed(lfn)]
                    longo = "".join(partes).split("\x00")[0].replace("￿", "")
                    sfn = bytearray(e[0:11])
                    if apagado:
                        for ch in range(0x20, 0x7F):
                            sfn[0] = ch
                            if checksum(sfn) == soma:
                                break
                    if checksum(sfn) == soma and longo:
                        nome = longo
                lfn = []
                if nome is None:
                    base = e[0:8]
                    if apagado:
                        base = b"_" + base[1:]
                    nome = base.decode("cp850").rstrip()
                    ext = e[8:11].decode("cp850").rstrip()
                    nome += "." + ext if ext else ""
                if e[11] & 0x08 or nome.rstrip() in (".", ".."):
                    continue
                cl = (struct.unpack_from("<H", e, 20)[0] << 16) | struct.unpack_from("<H", e, 26)[0]
                yield nome, apagado, e[11], cl, struct.unpack_from("<I", e, 28)[0]

    achados = []
    pilha = [(cadeia(raiz), "", False)]
    vistos = {raiz}
    while pilha:
        clusters, caminho, dir_apagado = pilha.pop()
        for nome, apagado, attr, cl, tam in entradas(clusters):
            if nome in PULAR or nome.startswith("._"):
                continue
            rel = os.path.join(caminho, limpo(nome))
            if attr & 0x10:
                if 2 <= cl < n_cl and cl not in vistos:
                    vistos.add(cl)
                    # pasta viva: segue a cadeia; pasta apagada: so o 1o cluster (a cadeia foi zerada)
                    pilha.append((cadeia(cl) if not apagado else [cl], rel, dir_apagado or apagado))
            elif (apagado or dir_apagado) and tam > 0 and 2 <= cl < n_cl:
                achados.append((rel, cl, tam))

    total = sum(t for _, _, t in achados)
    print(f"{len(achados)} arquivos apagados encontrados, {total / 2**20:.1f} MiB")
    lista = csv.writer(open(os.path.join("recuperado", "lista_apagados.csv"), "w", newline="", encoding="utf-8-sig"))
    lista.writerow(["arquivo", "bytes", "cluster_inicial", "situacao"])
    if not so_listar and shutil.disk_usage("recuperado").free < total + 300 * 2**20:
        print("Pouco espaco em disco: so a lista foi gerada (rode com espaco livre ou use --so-listar).")
        so_listar = True
    resumo = {}
    for rel, cl, tam in achados:
        n = (tam + tam_cl - 1) // tam_cl
        if cl + n > n_cl:
            situacao = "INICIO_INVALIDO"
        else:
            ocupados = sum(1 for c in range(cl, cl + n) if entrada_fat(c) != 0)
            situacao = "INTEIRO" if ocupados == 0 else f"SOBRESCRITO_{100 * ocupados // n}%"
        chave = situacao if situacao in ("INTEIRO", "INICIO_INVALIDO") else "SOBRESCRITO"
        resumo[chave] = resumo.get(chave, 0) + 1
        lista.writerow([rel, tam, cl, situacao])
        if so_listar or situacao == "INICIO_INVALIDO":
            continue
        destino = os.path.join(DEST, rel)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        if os.path.exists(destino):
            raiz_n, ext = os.path.splitext(destino)
            destino = f"{raiz_n}__cl{cl}{ext}"
        with open(destino, "wb") as out:
            falta, c = tam, cl
            while falta > 0:
                lote = min(256, (falta + tam_cl - 1) // tam_cl)
                d = ler(c, lote)
                if not d:
                    break
                out.write(d[:min(falta, len(d))])
                falta -= len(d)
                c += lote
    print("Resumo:", resumo)
    print("Lista em recuperado\\lista_apagados.csv" + ("" if so_listar else "; arquivos em recuperado\\apagados"))


if __name__ == "__main__":
    main()
