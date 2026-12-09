#!/usr/bin/env python3
"""
au6986_etapa3_windows.py - Etapa 3 (somente leitura): teste do comando FA 13 (leitura de memoria).

O AlcorMP, em modo ROM e ANTES de qualquer upload, envia
    FA 13 00 32 00 00 00 00 00 00 ... (CDB de 16 bytes, data-in 512 bytes)
e olha o byte 0xF0 da resposta. Depois do FA 01 ele usa
    FA 13 01 hh 00 00 00 00 (CDB de 8 bytes, data-in 512 bytes)
com hh = 0x10/0x12/0x18/0x1A, ou seja, le o buffer de pagina no XDATA hh00.
Hipotese: FA 13 = ler 512 bytes do XDATA no endereco hh<<8.

Este script so le:
  1. exatamente o comando do AlcorMP (FA 13 00 32);
  2. se responder, FA 13 00 hh para hh = 0x00..0x3F (RAM, 16 KB). Nao toca 0x40xx em diante
     (registradores do controlador, que podem ter efeito colateral na leitura);
  3. FA 13 01 10 e FA 13 01 12 (buffer de pagina).
Para no primeiro timeout. Nenhum comando de escrita, apagamento, upload ou reset.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au6986_etapa1_windows as e1

e1.ALLOWED_OPCODES.add((0xFA, 0x13))
OUT = "resultado_etapa3"


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8")

    def p(m=""):
        print(m)
        log.write(m + "\n")
        log.flush()

    s = e1.Sessao()
    p(f"Dispositivo: VID 058F PID {s.pid:04X}")
    resumo = {}

    def ler(nome, cdb):
        try:
            data, status = s.ler(cdb, 512)
        except e1.Timeout:
            p(f"[{nome}] timeout. Parando por seguranca (desconecte e reconecte o pendrive).")
            raise e1.Erro("timeout")
        resumo[nome] = {"cdb": bytes(cdb).hex(" "), "status": status, "bytes": len(data),
                        "nao_zero": sum(1 for b in data if b), "byte_F0": data[0xF0] if len(data) > 0xF0 else None}
        return data, status

    try:
        data, st = ler("FA13_00_32", [0xFA, 0x13, 0x00, 0x32] + [0] * 12)
        p(f"[FA 13 00 32] status={st} bytes={len(data)} byte[0xF0]={resumo['FA13_00_32']['byte_F0']}")
        p(e1.hexdump(data[:512]))
        open(os.path.join(OUT, "fa13_00_32.bin"), "wb").write(data)
        if st != 0 or len(data) != 512:
            p("FA 13 00 32 nao devolveu 512 bytes com status 0. Parando aqui.")
            return

        ram = bytearray()
        for hh in range(0x00, 0x40):
            data, st = ler(f"FA13_00_{hh:02X}", [0xFA, 0x13, 0x00, hh] + [0] * 12)
            if st != 0 or len(data) != 512:
                p(f"[FA 13 00 {hh:02X}] status={st} bytes={len(data)}: parando a varredura.")
                break
            ram += data
        open(os.path.join(OUT, "xdata_0000_3FFF.bin"), "wb").write(ram)
        p(f"[varredura] {len(ram)} bytes salvos em xdata_0000_3FFF.bin")
        for ini in range(0, len(ram), 0x200):
            bloco = ram[ini:ini + 0x200]
            nz = sum(1 for b in bloco if b)
            if nz:
                p(f"  {ini:04X}: {nz} bytes nao zero  {bytes(bloco[:16]).hex(' ')}")

        for hh in (0x10, 0x12):
            data, st = ler(f"FA13_01_{hh:02X}", [0xFA, 0x13, 0x01, hh, 0, 0, 0, 0])
            p(f"[FA 13 01 {hh:02X}] status={st} bytes={len(data)}")
            p(e1.hexdump(data[:64]))
            open(os.path.join(OUT, f"fa13_01_{hh:02X}.bin"), "wb").write(data)
    except e1.Erro as e:
        p(f"Parou: {e}")
    finally:
        s.fechar()
        json.dump(resumo, open(os.path.join(OUT, "resumo.json"), "w"), indent=2)
        p("Pronto.")
        log.close()


if __name__ == "__main__":
    try:
        main()
    except e1.Erro as e:
        print(f"Erro: {e}")
