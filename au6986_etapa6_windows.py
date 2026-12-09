#!/usr/bin/env python3
"""
au6986_etapa6_windows.py - Etapa 6 (so leitura de NAND): copia INTEIRA da NAND, pagina por pagina.

Para cada bloco fisico 0..2047 e pagina 0..255: FA 01 08 00 bbbb (pagina*8) -> 4096 bytes de dados + setor
de status. Grava em dump/:
  dados.bin      blocos em ordem fisica, 256 paginas x 4096 bytes por bloco (2048 x 1 MiB = 2 GiB)
  cabecalhos.bin 16 bytes do setor de status de cada pagina (2048 x 256 x 16 = 8 MiB)
                 [0]=80 dados / 10,11 outro tipo / 00 apagado / bit1 = erro; [1:3]=numero logico do bloco;
                 [3:5]=bloco fisico; [5:7]=indice de setor; [11]=AA
  progresso.txt  ultimo bloco completo (permite RETOMAR: rodar de novo continua de onde parou)
Se o loader nao estiver na RAM, recarrega com o upload auditado (igual etapas 4/5).
Comandos usados: FA 13 (ler RAM), FA 0A (so se preciso), FA 01 (ler pagina). Nada mais.
"""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au6986_etapa1_windows as e1
import au6986_etapa4_windows as e4

OUT = "dump"
BLOCOS, PAGINAS, PAG = 2048, 256, 4096


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "log.txt"), "a", encoding="utf-8")

    def p(m=""):
        print(m)
        log.write(m + "\n")
        log.flush()

    prog = os.path.join(OUT, "progresso.txt")
    inicio = int(open(prog).read().strip()) + 1 if os.path.exists(prog) else 0
    if inicio >= BLOCOS:
        p("Copia ja completa.")
        return
    livre = shutil.disk_usage(".").free
    falta = (BLOCOS - inicio) * PAGINAS * (PAG + 16)
    if livre < falta + 500 * 2**20:
        p(f"Pouco espaco em disco: livre {livre / 2**30:.1f} GiB, precisa {falta / 2**30:.1f} GiB. Parando.")
        return

    blob = open(e4.BLOB, "rb").read()
    param = blob[0x2800:]
    s = e1.Sessao()
    p(f"=== {time.strftime('%d/%m/%Y %H:%M:%S')} Dispositivo: VID 058F PID {s.pid:04X}; comecando no bloco {inicio}")

    def ler(cdb, n):
        try:
            return s.ler(cdb, n)
        except e1.Timeout:
            p(f"timeout em {bytes(cdb).hex(' ')}. Parando (desconecte/reconecte e rode de novo: continua daqui).")
            raise e1.Erro("timeout")

    try:
        area, st = ler([0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512)
        if not (st == 0 and area[0xC0] == 1 and area[0x100:0x1F0] == param[0x100:0x1F0]):
            if st == 0 and area.count(0xFF) == 512:
                p("Loader nao esta na RAM: recarregando (FA 0A 00 14, arquivo auditado).")
                e4.enviar_loader(s, blob)
                time.sleep(1.0)
                area, st = ler([0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512)
                if not (area[0xC0] == 1 and area[0x100:0x1F0] == param[0x100:0x1F0]):
                    p("Loader nao ficou no estado esperado. Parando.")
                    return
            else:
                p("Estado inesperado da RAM. Parando sem enviar nada.")
                return

        fd = open(os.path.join(OUT, "dados.bin"), "r+b" if inicio else "wb")
        fh = open(os.path.join(OUT, "cabecalhos.bin"), "r+b" if inicio else "wb")
        fd.seek(inicio * PAGINAS * PAG)
        fh.seek(inicio * PAGINAS * 16)
        t0 = time.time()
        erros = 0
        for blk in range(inicio, BLOCOS):
            buf_d = bytearray()
            buf_h = bytearray()
            for pg in range(PAGINAS):
                idx = pg * 8
                d, st = ler([0xFA, 0x01, 0x08, 0x00, blk >> 8, blk & 0xFF, idx >> 8, idx & 0xFF], 9 * 512)
                if st != 0 or len(d) != 9 * 512:
                    erros += 1
                    d = (d + bytes(9 * 512))[:9 * 512]
                h = d[4096:4112]
                if h[3:7] != bytes([blk >> 8, blk & 0xFF, idx >> 8, idx & 0xFF]):
                    erros += 1
                buf_d += d[:4096]
                buf_h += h
            fd.write(buf_d)
            fh.write(buf_h)
            fd.flush()
            fh.flush()
            open(prog, "w").write(str(blk))
            if blk % 64 == 63 or blk == BLOCOS - 1:
                dt = time.time() - t0
                feitos = blk - inicio + 1
                resta = dt / feitos * (BLOCOS - blk - 1)
                p(f"bloco {blk + 1}/{BLOCOS}  {dt / 60:.1f} min  faltam ~{resta / 60:.1f} min  "
                  f"respostas estranhas: {erros}")
        fd.close()
        fh.close()
        p("COPIA COMPLETA.")
    except e1.Erro as e:
        p(f"Parou: {e}")
    finally:
        s.fechar()
        log.close()


if __name__ == "__main__":
    try:
        main()
    except e1.Erro as e:
        print(f"Erro: {e}")
