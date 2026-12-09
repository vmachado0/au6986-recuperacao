#!/usr/bin/env python3
"""
au6986_etapa4_windows.py - Etapa 4: carregar o loader SO LEITURA na RAM do controlador e ler paginas.

O que este script envia ao pendrive:
  1. FA 13 00 32 (leitura de memoria, igual a etapa 3) - confere que a area 0x3200 esta vazia (FF).
  2. FA 0A 00 14 + 10752 bytes (data-out) - UNICO comando de envio. Grava so na RAM do controlador
     (some ao desconectar). O arquivo enviado tem de ser exatamente re/upload_86_MLC_LLF_MINIMO.bin
     (sha256 conferido abaixo): imagem auditada que so emite comandos de leitura/reset para a NAND
     (00, 30, 05, E0, FF) + setor de parametros.
  3. FA 13 00 32 e FA 13 00 33 - confere o estado depois do upload: P[0x100..0x1EF] em 0x3300 e 0x32C0 = 1
     (o init da imagem rodou). Se o loader ja estiver carregado (upload anterior), nao reenvia.
  4. So se os parametros chegaram: FA 01 (leitura de pagina) no mesmo formato do AlcorMP, em poucas paginas,
     e FA 13 01 10/12/18/1A (buffer de pagina).
Para no primeiro timeout ou erro. Nenhum comando de gravacao/apagamento de NAND existe aqui.
"""
import hashlib
import json
import os
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import au6986_etapa1_windows as e1
import usb.core

e1.ALLOWED_OPCODES.update({(0xFA, 0x13), (0xFA, 0x01)})
OUT = "resultado_etapa4"
BLOB = os.path.join("re", "upload_86_MLC_LLF_MINIMO.bin")
BLOB_SHA = "1594ea80084e14636d251e8c7fc56c89d400e83f7df8f2d0e7699f116f8562d6"
CDB_UPLOAD = bytes([0xFA, 0x0A, 0x00, 0x14, 0, 0, 0, 0, 0, 0])


def enviar_loader(s, blob):
    """Data-out restrito: so aceita o CDB FA 0A 00 14 com o arquivo auditado."""
    assert hashlib.sha256(blob).hexdigest() == BLOB_SHA and len(blob) == (0x14 + 1) * 512
    tag, s.tag = s.tag, s.tag + 1
    cbw = struct.pack("<IIIBBB16s", e1.CBW_SIG, tag, len(blob), 0x00, 0, len(CDB_UPLOAD), CDB_UPLOAD)
    try:
        s.ep_out.write(cbw, timeout=e1.TIMEOUT_MS)
        s.ep_out.write(blob, timeout=15000)
    except usb.core.USBTimeoutError:
        raise e1.Timeout()
    csw = s._in(13)
    if csw is None:
        csw = s._in(13)
    if not csw or len(csw) != 13:
        raise e1.Erro("CSW ausente depois do upload")
    sig, rtag, resid, status = struct.unpack("<IIIB", csw)
    if sig != e1.CSW_SIG or rtag != tag:
        raise e1.Erro("CSW invalido depois do upload")
    return status, resid


def main():
    os.makedirs(OUT, exist_ok=True)
    log = open(os.path.join(OUT, "log.txt"), "w", encoding="utf-8")

    def p(m=""):
        print(m)
        log.write(m + "\n")
        log.flush()

    blob = open(BLOB, "rb").read()
    if hashlib.sha256(blob).hexdigest() != BLOB_SHA:
        p("O arquivo de upload nao confere com o sha256 auditado. Nada foi enviado.")
        return
    param = blob[0x2800:]
    s = e1.Sessao()
    p(f"Dispositivo: VID 058F PID {s.pid:04X}")
    resumo = {}

    def ler(nome, cdb, n, arquivo=None):
        try:
            data, st = s.ler(cdb, n)
        except e1.Timeout:
            p(f"[{nome}] timeout. Parando (desconecte e reconecte o pendrive).")
            raise e1.Erro("timeout")
        resumo[nome] = {"cdb": bytes(cdb).hex(" "), "status": st, "bytes": len(data)}
        if arquivo:
            open(os.path.join(OUT, arquivo), "wb").write(data)
        return data, st

    try:
        antes, st = ler("antes_3200", [0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512, "antes_3200.bin")
        carregado = st == 0 and antes[0xC0] == 0x01 and antes[0x100:0x1F0] == param[0x100:0x1F0]
        vazio = st == 0 and antes.count(0xFF) == 512
        p(f"[antes] 0x3200: status={st}, FF={antes.count(0xFF)}, 0x32C0={antes[0xC0]:#04x}, "
          f"loader_ja_carregado={carregado}")
        if carregado:
            p("[upload] o loader ja esta na RAM (upload anterior). Nada sera reenviado.")
        elif vazio:
            p("[upload] enviando FA 0A 00 14 + 10752 bytes (so RAM)...")
            try:
                st, resid = enviar_loader(s, blob)
            except e1.Timeout:
                p("[upload] timeout. Parando.")
                return
            except usb.core.USBError as e:
                p(f"[upload] erro USB ({e}). Parando.")
                return
            resumo["upload"] = {"status": st, "residuo": resid}
            p(f"[upload] status={st} residuo={resid}")
            time.sleep(1.0)
        else:
            p("Estado da area 0x3200 inesperado. Parando sem enviar nada.")
            return

        try:
            d1, _ = ler("depois_3200", [0xFA, 0x13, 0x00, 0x32] + [0] * 12, 512, "depois_3200.bin")
            d2, _ = ler("depois_3300", [0xFA, 0x13, 0x00, 0x33] + [0] * 12, 512, "depois_3300.bin")
        except usb.core.USBError as e:
            p(f"[depois] erro USB ({e}): o pendrive provavelmente reenumerou. Veja o Gerenciador de Dispositivos.")
            return
        area = d1  # FA 13 00 32 devolve 0x3200..0x33FF
        # Visto na 1a execucao: a ROM copia P[0x100..0x1EF] para 0x3300..0x33EF; P[0x00..0xFF] nao fica em 0x3200
        # (vai para registradores internos); o init da imagem (slot 0) grava 0x32C0 = 1.
        ok_param = area[0x100:0x1F0] == param[0x100:0x1F0]
        p(f"[depois] P[0x100..0x1EF] em 0x3300: {'OK' if ok_param else 'DIFERENTE'}; "
          f"0x32C0 = {area[0xC0]:#04x} (1 = init da imagem rodou)")
        resumo["param_ok"] = ok_param
        resumo["init_rodou"] = area[0xC0] == 1
        if not ok_param or area[0xC0] != 1:
            p("Loader nao esta no estado esperado. Parando antes do FA 01.")
            return

        # FA 01 ss cc bbbb pppp -> (ss+1)*512 bytes. Primeiro exatamente o teste do AlcorMP (bloco 0 pag 0, ss=1).
        testes = [(1, 0, 0, 0), (8, 0, 100, 0), (8, 0, 1000, 0), (8, 0, 100, 1)]
        for ss, ce, blk, pg in testes:
            cdb = [0xFA, 0x01, ss, ce, blk >> 8, blk & 0xFF, pg >> 8, pg & 0xFF]
            nome = f"fa01_ss{ss}_b{blk}_p{pg}"
            data, st = ler(nome, cdb, (ss + 1) * 512, nome + ".bin")
            ff = data.count(0xFF)
            p(f"[{nome}] status={st} bytes={len(data)} FF={ff} zero={data.count(0)}")
            p(e1.hexdump(data[:64]))
            if len(data) > 512:
                p("  ... ultimo setor:")
                p(e1.hexdump(data[-512:-448]))
        for hh in (0x10, 0x12, 0x18, 0x1A):
            ler(f"fa13_01_{hh:02X}", [0xFA, 0x13, 0x01, hh, 0, 0, 0, 0], 512, f"fa13_01_{hh:02X}.bin")
        p("[buffer] FA 13 01 10/12/18/1A salvos.")
    except e1.Erro as e:
        p(f"Parou: {e}")
    finally:
        s.fechar()
        json.dump(resumo, open(os.path.join(OUT, "resumo.json"), "w"), indent=2)
        p("Pronto. Para voltar ao estado original basta desconectar o pendrive.")
        log.close()


if __name__ == "__main__":
    try:
        main()
    except e1.Erro as e:
        print(f"Erro: {e}")
