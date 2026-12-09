#!/usr/bin/env python3
"""
au6986_parametros.py - monta o setor de parametros (512 bytes) que o AlcorMP anexa a imagem
antes do upload (FA 0A), reconstruido da funcao 0x428C90 do AlcorMP.exe 3.0.2.173.

NAO conversa com o pendrive. So gera arquivos:
  upload_<imagem>.bin  = imagem (10240 bytes) + setor de parametros (512 bytes) = 10752 bytes
  parametros.bin       = so o setor de parametros

Como o AlcorMP envia (wrapper 0x4262E0):
  CDB  FA 0A 00 nn   (10 bytes, data-out), nn = setores da imagem = 0x14 para o AU6986 (chip BD00)
  dados (nn+1)*512 = 10752 bytes: imagem + 1 setor de parametros.
  (A nota anterior "FA 0A 00 13" estava errada: o byte e 0x14 e vai um setor a mais.)

Origem de cada campo (P = setor de parametros; flash = entrada [191] de 86/FlashList.ini):
  P[00]   0x10 (0x11 se flag 0x40 do objeto MP; essa flag nunca e ligada nesta versao)
  P[02]   0x402430(...) = MaxZone = 2            (com as opcoes de UI 0x178/0x17C desligadas)
  P[03]   min(8, 0x400 / paginas_por_bloco) = 4
  P[04:06] paginas por bloco, big-endian = 0x0100
  P[06]   MaxBank = 2
  P[08]   setores por pagina (MaxSector; x2 se houver 2o ID) = 8
  P[0A:0C] MaxPhyBlock = 1024 (0x0400)
  P[0C:0E] MaxPhyBlock - 0x18 = 1000 (0x03E8)
  P[0E:10] paginas_por_bloco * setores = 2048 (0x0800)
  P[10]   ciclo de leitura/escrita: tabela {0:0x50, 1:0x40, 2:0x20, 3:0x10}; RWCycle=1 -> 0x40
  P[11]   modo de ECC: 0 = 8 bits (EnableBitECC=0, Enable12BitECC=0). No caminho LLF o AlcorMP
          le esse bit do proprio pendrive (FA 01 bloco 0 pagina 0, byte 0x200 bit 3).
  P[12:14] argumento 2 (0 no caminho LLF)
  P[100]  0xA0 (constante);  P[102] arg1 = 0;  P[103:105] arg2 = 0;  P[105] arg6 = 0
  P[10F]  flags do objeto MP (FlashCase/DisableCheckStatus/DisableWriteCache/CopyBack) = 0
  P[110:112] lista de 1 entrada = arg3 (MaxSector) = 0x0008
  P[191], P[194]  opcoes de UI (0 por padrao); P[192:194] ajuste de oscilador (desligado = 0)
  P[195]  ECCAllow = 6
  P[1FE:200] assinatura 'J' 'N'

Conferencia com o codigo 8051 da imagem: o setor parece cair no XDATA 0x3200..0x33FF.
  A imagem le 0x3395 (= P[195], ECCAllow) como limite de erros de ECC e 0x3302 (= P[102]).

Uso:
  python au6986_parametros.py 86_MLC_LLF_MINIMO.bin
"""
import hashlib
import sys

FLASH = dict(MaxBlock=2048, MaxPage=256, MaxSector=8, MaxZone=2, MaxBank=2, CE=1,
             MaxPhyBlock=1024, MaxLogBlock=1009, FlashID=0x21, RWCycle=1, ECCAllow=6)


def setor_parametros(f=FLASH, modo_ecc=0):
    p = bytearray(512)
    paginas = f["MaxPage"]
    p[0x00] = 0x10
    p[0x02] = f["MaxZone"]
    p[0x03] = min(8, 0x400 // paginas)
    p[0x04:0x06] = paginas.to_bytes(2, "big")
    p[0x06] = f["MaxBank"]
    p[0x08] = f["MaxSector"]
    p[0x0A:0x0C] = f["MaxPhyBlock"].to_bytes(2, "big")
    p[0x0C:0x0E] = (f["MaxPhyBlock"] - 0x18).to_bytes(2, "big")
    p[0x0E:0x10] = (paginas * f["MaxSector"]).to_bytes(2, "big")
    p[0x10] = {0: 0x50, 1: 0x40, 2: 0x20, 3: 0x10}[f["RWCycle"]]
    p[0x11] = modo_ecc
    p[0x100] = 0xA0
    p[0x110:0x112] = f["MaxSector"].to_bytes(2, "big")
    p[0x195] = f["ECCAllow"]
    p[0x1FE:0x200] = b"JN"
    return bytes(p)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    img = open(sys.argv[1], "rb").read()
    if len(img) != 0x2800 or img[-2:] != b"\x55\xaa":
        sys.exit("A imagem precisa ter 10240 bytes e terminar em 55 AA.")
    p = setor_parametros()
    blob = img + p
    nome = "upload_" + sys.argv[1].rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
    open("parametros.bin", "wb").write(p)
    open(nome, "wb").write(blob)
    print(f"parametros.bin  {len(p)} bytes  sha256 {hashlib.sha256(p).hexdigest()}")
    print(f"{nome}  {len(blob)} bytes  sha256 {hashlib.sha256(blob).hexdigest()}")
    print("CDB de upload (nao enviado por este script): FA 0A 00 14 00 00 00 00 00 00")
    nz = [(i, b) for i, b in enumerate(p) if b]
    print("Campos nao zero:", " ".join(f"{i:03X}={b:02X}" for i, b in nz))


if __name__ == "__main__":
    main()
