#!/usr/bin/env python3
"""
au6986_gerar_loader.py - gera o loader SO LEITURA a partir do 86_MLC_LLF.BIN original do AlcorMP 3.0.2.173.

O firmware da Alcor nao e distribuido neste repositorio: baixe o AlcorMP (3_baixar_alcormp.bat), extraia com o
7-Zip em alcormp/ e rode este script. Cada passo confere o sha256 esperado, entao o resultado e byte a byte o
mesmo arquivo auditado (o au6986_etapa4_windows.py so aceita esse sha256).

Passos:
  1. decodifica o .BIN (texto hexadecimal) -> 10240 bytes de codigo 8051 (carregado em 0xC000)
  2. v1 "so leitura": todo comando de gravacao (80/81/85, confirmacoes 10/11/15) vira FF (reset da NAND)
  3. "minimo": slots 1,2,3,4,6,7,9 -> RET; slot 5 travado em leitura; chamada da ROM 004Bh (ECC) -> NOPs
  4. anexa o setor de parametros (au6986_parametros.py) -> re/upload_86_MLC_LLF_MINIMO.bin (10752 bytes)

Uso: python au6986_gerar_loader.py [caminho/para/86_MLC_LLF.BIN]
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from au6986_parametros import setor_parametros

ORG = 0xC000
PADRAO = os.path.join("alcormp", "AlcorMP_AU698x_3.0.2.173.MD", "86", "86_MLC_LLF.BIN")
SHA_ORIGINAL = "898fee4dae30ec5c3da3ab681d8c44d848be249b45d33902b12e12fbdaa29a94"
SHA_V1 = "f888c0bffaf9f6cbb58562000fc88b326e8b31f5fcf74db15dd0822c29e0413d"
SHA_MINIMO = "03e899355b61246f03110a6228cb29d32d88fdd140576923bd6db2d7434f35ba"
SHA_UPLOAD = "1594ea80084e14636d251e8c7fc56c89d400e83f7df8f2d0e7699f116f8562d6"

# (endereco, byte original, byte novo) - pontos que mandavam gravacao para o registrador de comando 0x8000
PATCH_V1 = [(0xC44C, 0x11, 0xFF), (0xC568, 0x11, 0xFF), (0xC820, 0x10, 0xFF), (0xC82B, 0x80, 0xFF),
            (0xC919, 0x11, 0xFF), (0xC91A, 0x9F, 0x00), (0xC92B, 0x24, 0x74), (0xC92C, 0x80, 0xFF),
            (0xD1A0, 0x11, 0xFF), (0xD411, 0x81, 0xFF), (0xD415, 0x80, 0xFF), (0xD460, 0x10, 0xFF),
            (0xD464, 0x11, 0xFF), (0xD9D1, 0x80, 0xFF), (0xDD3F, 0x85, 0xFF), (0xDEBF, 0x10, 0xFF),
            (0xDEC3, 0x15, 0xFF)]
RET_STUB = 0xE260
PATCH_MINIMO = [
    (RET_STUB, [0x00], [0x22]),
    (0xD98E, [0x30, 0xE7, 0x04], [0x80, 0x05, 0x00]),   # JNB ACC.7 -> SJMP (ramo de leitura)
    (0xD9CD, [0x30, 0xE7, 0x04], [0x80, 0x05, 0x00]),   # idem (comando 00h)
    (0xD9ED, [0x20, 0xE7, 0x03], [0x00, 0x00, 0x00]),   # sempre emite 30h
    (0xDA2D, [0x30, 0xE7, 0x17], [0x80, 0x18, 0x00]),   # ramo de leitura
    (0xDA79, [0x12, 0x00, 0x4B], [0x00, 0x00, 0x00]),   # LCALL 004Bh (ECC da ROM) -> NOPs
]


def conferir(nome, dado, esperado):
    h = hashlib.sha256(dado).hexdigest()
    if h != esperado:
        sys.exit(f"{nome}: sha256 {h} diferente do esperado {esperado}. Versao do AlcorMP diferente? Parando.")
    print(f"{nome}: OK ({len(dado)} bytes, sha256 {h[:16]}...)")


def main():
    caminho = sys.argv[1] if len(sys.argv) > 1 else PADRAO
    if not os.path.exists(caminho):
        sys.exit(f"Nao achei {caminho}. Extraia o AlcorMP_AU698x_3.0.2.173.MD.7z com o 7-Zip dentro da pasta alcormp.")
    texto = open(caminho, "rb").read().decode("latin1")
    img = bytearray(bytes.fromhex("".join(c for c in texto if c in "0123456789abcdefABCDEF")))
    conferir("original decodificado", img, SHA_ORIGINAL)

    for a, antes, depois in PATCH_V1:
        assert img[a - ORG] == antes, f"{a:04X}: esperado {antes:02X}"
        img[a - ORG] = depois
    conferir("v1 so leitura", img, SHA_V1)

    for a, antes, depois in PATCH_MINIMO:
        o = a - ORG
        assert img[o:o + len(antes)] == bytes(antes), f"{a:04X}: bytes inesperados"
        img[o:o + len(depois)] = bytes(depois)
    for slot in (1, 2, 3, 4, 6, 7, 9):
        o = 3 * slot
        assert img[o] == 0x02
        img[o + 1:o + 3] = RET_STUB.to_bytes(2, "big")
    conferir("minimo", img, SHA_MINIMO)

    blob = bytes(img) + setor_parametros()
    conferir("upload (imagem + parametros)", blob, SHA_UPLOAD)
    os.makedirs("re", exist_ok=True)
    open(os.path.join("re", "86_MLC_LLF_MINIMO.bin"), "wb").write(img)
    open(os.path.join("re", "upload_86_MLC_LLF_MINIMO.bin"), "wb").write(blob)
    print("Gerado re/upload_86_MLC_LLF_MINIMO.bin")


if __name__ == "__main__":
    main()
