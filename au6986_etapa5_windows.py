#!/usr/bin/env python3
"""
au6986_etapa5_windows.py - Etapa 5 (so leitura de NAND): confirmar o enderecamento do FA 01 e mapear o chip.

Descoberto na etapa 4: em FA 01 ss cc bbbb ssss o ultimo campo e o INDICE DE SETOR dentro do bloco
(pagina*8 + setor), nao o numero da pagina. A resposta tem (ss+1)*512 bytes: ss setores de dados + 1 setor
de status (cabecalho de 12 bytes: [0]=80 ok / 82 erro, [3:5]=bloco, [5:7]=indice de setor, [11]=AA).

Se o loader nao estiver na RAM (pendrive reconectado), recarrega com o mesmo upload auditado da etapa 4.
Comandos usados: FA 13 (ler RAM), FA 0A (so se preciso, so o arquivo auditado), FA 01 (ler pagina). Nada mais.

Saidas em resultado_etapa5/:
  b100_pXXX.bin  paginas 0..3 e 255 do bloco 100 (endereco pagina*8)
  mapa.csv       bloco, status, entropia, FF, zeros, cabecalho - pagina 0 de 1 a cada 16 blocos (128 blocos)
"""
import collections
import csv
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au6986_etapa1_windows as e1
import au6986_etapa4_windows as e4   # reaproveita enviar_loader / BLOB / sha256 auditado

OUT = "resultado_etapa5"


def entropia(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = len(b)
    return -sum(v / n * math.log2(v / n) for v in c.values())


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8")

    def p(m=""):
        print(m)
        log.write(m + "\n")
        log.flush()

    blob = open(e4.BLOB, "rb").read()
    param = blob[0x2800:]
    s = e1.Sessao()
    p(f"Dispositivo: VID 058F PID {s.pid:04X}")

    def ler(cdb, n):
        try:
            return s.ler(cdb, n)
        except e1.Timeout:
            p(f"timeout em {bytes(cdb).hex(' ')}. Parando (desconecte e reconecte o pendrive).")
            raise e1.Erro("timeout")

    def pagina(blk, idx, ss=8):
        d, st = ler([0xFA, 0x01, ss, 0, blk >> 8, blk & 0xFF, idx >> 8, idx & 0xFF], (ss + 1) * 512)
        return d, st

    try:
        area, st = ler([0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512)
        carregado = st == 0 and area[0xC0] == 1 and area[0x100:0x1F0] == param[0x100:0x1F0]
        if not carregado:
            if st == 0 and area.count(0xFF) == 512:
                p("Loader nao esta na RAM: recarregando (FA 0A 00 14, arquivo auditado).")
                st2, resid = e4.enviar_loader(s, blob)
                p(f"upload status={st2} residuo={resid}")
                time.sleep(1.0)
                area, st = ler([0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512)
                if not (area[0xC0] == 1 and area[0x100:0x1F0] == param[0x100:0x1F0]):
                    p("Loader nao ficou no estado esperado. Parando.")
                    return
            else:
                p("Estado inesperado da RAM. Parando sem enviar nada.")
                return
        p("Loader na RAM: OK")

        # 1) enderecamento: paginas 0,1,2,3 e 255 do bloco 100 (indice = pagina*8)
        for pg in (0, 1, 2, 3, 255):
            d, st = pagina(100, pg * 8)
            h = d[4096:4108]
            open(os.path.join(OUT, f"b100_p{pg:03d}.bin"), "wb").write(d)
            p(f"[b100 p{pg:3d}] st={st} cab={h.hex(' ')} H={entropia(d[:4096]):.2f} FF={d[:4096].count(255)}")
        d0 = open(os.path.join(OUT, "b100_p000.bin"), "rb").read()
        d1 = open(os.path.join(OUT, "b100_p001.bin"), "rb").read()
        p(f"pagina 1 diferente da pagina 0: {d0[:4096] != d1[:4096]}")

        # 2) mapa grosso: pagina 0 de 1 em cada 16 blocos
        t0 = time.time()
        linhas = []
        for blk in range(0, 2048, 16):
            d, st = pagina(blk, 0)
            h = d[4096:4108]
            dados = d[:4096]
            linhas.append([blk, st, h[0], round(entropia(dados), 2), dados.count(255), dados.count(0), h.hex(" ")])
        dt = time.time() - t0
        with open(os.path.join(OUT, "mapa.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["bloco", "status_scsi", "status_pagina", "entropia", "ff", "zeros", "cabecalho"])
            w.writerows(linhas)
        cont = collections.Counter(l[2] for l in linhas)
        apagadas = sum(1 for l in linhas if l[4] > 4000)
        p(f"[mapa] {len(linhas)} paginas em {dt:.1f} s ({dt / len(linhas) * 1000:.0f} ms/pagina); "
          f"status_pagina {dict((hex(k), v) for k, v in cont.items())}; paginas quase todas FF: {apagadas}")
        for l in linhas[:16]:
            p(f"  {l}")
    except e1.Erro as e:
        p(f"Parou: {e}")
    finally:
        s.fechar()
        p("Pronto. Para voltar ao estado original basta desconectar o pendrive.")
        log.close()


if __name__ == "__main__":
    try:
        main()
    except e1.Erro as e:
        print(f"Erro: {e}")
