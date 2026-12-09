#!/usr/bin/env python3
"""
au6986_etapa1_windows.py - Etapa 1 (somente leitura), versao Windows.

Mesmo conteudo da versao Linux: envia SO comandos de leitura de uma lista fechada
(INQUIRY, 9A, FA 00, FA 0E, FA 10) ao pendrive Alcor AU6986 em modo ROM e salva as
respostas em "resultado_au6986/". Nenhum comando de escrita, apagamento, upload ou reset.

Requisitos (Windows):
  1. Zadig (zadig.akeo.ie): trocar o driver do dispositivo "USB Mass Storage Device"
     (USB ID 058F 1234) para WinUSB. Isso so muda qual driver o Windows usa para esse
     pendrive; nao grava nada nele. Para desfazer: Gerenciador de Dispositivos >
     desinstalar o dispositivo marcando "excluir o driver".
  2. pip install pyusb libusb-package

Uso:
    python au6986_etapa1_windows.py
"""
import hashlib
import json
import os
import struct
import sys

try:
    import usb.core
    import usb.util
    import libusb_package
except ImportError:
    print("Falta instalar:  pip install pyusb libusb-package")
    sys.exit(1)

ALCOR_VID = 0x058F
OUT_DIR = "resultado_au6986"
TIMEOUT_MS = 5000
CBW_SIG, CSW_SIG = 0x43425355, 0x53425355

# Lista fechada de comandos permitidos: (opcode, subcomando ou None).
ALLOWED_OPCODES = {(0x12, None), (0x9A, None), (0xFA, 0x00), (0xFA, 0x0E), (0xFA, 0x10)}


class Erro(Exception):
    pass


class Timeout(Exception):
    pass


class Sessao:
    def __init__(self):
        backend = libusb_package.get_libusb1_backend()
        devs = list(usb.core.find(find_all=True, idVendor=ALCOR_VID, backend=backend))
        if not devs:
            raise Erro("Nenhum dispositivo Alcor (VID 058F) acessivel. O driver foi trocado "
                       "para WinUSB no Zadig?")
        if len(devs) > 1:
            raise Erro("Mais de um dispositivo Alcor conectado. Deixe so o pendrive com defeito.")
        self.dev = d = devs[0]
        self.pid = d.idProduct
        try:
            d.set_configuration()
        except usb.core.USBError:
            pass
        cfg = d.get_active_configuration()
        intf = None
        for i in cfg:
            if i.bInterfaceClass == 0x08 and i.bInterfaceProtocol == 0x50:
                intf = i
                break
        if intf is None:
            raise Erro("Interface mass-storage nao encontrada.")
        self.ifno = intf.bInterfaceNumber
        usb.util.claim_interface(d, self.ifno)
        self.ep_in = usb.util.find_descriptor(
            intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_IN
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK)
        self.ep_out = usb.util.find_descriptor(
            intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT
            and usb.util.endpoint_type(e.bmAttributes) == usb.util.ENDPOINT_TYPE_BULK)
        if self.ep_in is None or self.ep_out is None:
            raise Erro("Endpoints bulk nao encontrados.")
        self.tag = 1

    def fechar(self):
        try:
            usb.util.release_interface(self.dev, self.ifno)
            usb.util.dispose_resources(self.dev)
        except Exception:
            pass

    def _in(self, n):
        try:
            return bytes(self.ep_in.read(n, timeout=TIMEOUT_MS))
        except usb.core.USBTimeoutError:
            raise Timeout()
        except usb.core.USBError as e:
            if getattr(e, "errno", None) == 32 or "pipe" in str(e).lower():  # stall
                self.dev.clear_halt(self.ep_in)
                return None
            raise

    def ler(self, cdb, length):
        """Comando de LEITURA (data-in). Recusa qualquer opcode fora da lista."""
        cdb = bytes(cdb)
        chave = (cdb[0], cdb[1] if cdb[0] == 0xFA else None)
        if chave not in ALLOWED_OPCODES:
            raise Erro(f"Comando {cdb.hex(' ')} fora da lista de leitura: recusado.")
        tag, self.tag = self.tag, self.tag + 1
        cbw = struct.pack("<IIIBBB16s", CBW_SIG, tag, length, 0x80, 0, len(cdb), cdb)
        try:
            self.ep_out.write(cbw, timeout=TIMEOUT_MS)
        except usb.core.USBTimeoutError:
            raise Timeout()
        data = self._in(length) or b""
        if len(data) == 13 and struct.unpack("<I", data[:4])[0] == CSW_SIG:
            csw, data = data, b""          # o dispositivo pulou a fase de dados
        else:
            csw = self._in(13)
            if csw is None:
                csw = self._in(13)
        if not csw or len(csw) != 13:
            raise Erro(f"Resposta USB incompleta para {cdb.hex(' ')}")
        sig, rtag, _res, status = struct.unpack("<IIIB", csw)
        if sig != CSW_SIG or rtag != tag:
            raise Erro(f"Resposta USB invalida para {cdb.hex(' ')}")
        return data, status


def hexdump(b, largura=16):
    out = []
    for i in range(0, len(b), largura):
        parte = b[i:i + largura]
        txt = "".join(chr(c) if 32 <= c < 127 else "." for c in parte)
        out.append(f"{i:06x}  {parte.hex(' '):<{largura * 3}} {txt}")
    return "\n".join(out)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    log = open(os.path.join(OUT_DIR, "log.txt"), "w", encoding="utf-8")

    def p(msg=""):
        print(msg)
        log.write(msg + "\n")
        log.flush()

    s = Sessao()
    p(f"Dispositivo: VID 058F PID {s.pid:04X}")
    if s.pid != 0x1234:
        p("AVISO: o PID nao e 1234 (modo ROM). Seguindo so com leituras.")
    resumo = {"pid": f"{s.pid:04x}"}
    try:
        def tentar(nome, cdb, n, arquivo, repetir_se_zero=True):
            for tentativa in (1, 2):
                try:
                    data, status = s.ler(cdb, n)
                except Timeout:
                    p(f"[{nome}] sem resposta (timeout). Parando por seguranca.")
                    raise Erro("timeout")
                if repetir_se_zero and tentativa == 1 and data and not any(data):
                    continue      # quirk: 1a leitura apos comando de fabricante pode vir zerada
                break
            p(f"[{nome}] cdb={bytes(cdb).hex(' ')} status={status} bytes={len(data)}")
            p(hexdump(data[:256]))
            with open(os.path.join(OUT_DIR, arquivo), "wb") as f:
                f.write(data)
            resumo[nome] = {"status": status, "len": len(data), "head": data[:32].hex()}

        tentar("inquiry", [0x12, 0, 0, 0, 36, 0], 36, "inquiry.bin", repetir_se_zero=False)
        tentar("9A", [0x9A] + [0] * 9, 512, "9a.bin")
        tentar("FA00_flash_id", [0xFA, 0x00] + [0] * 6, 512, "fa00.bin")
        tentar("FA0E_info", [0xFA, 0x0E] + [0] * 6, 512, "fa0e.bin")

        p("\n[FA10] lendo o espaco de codigo (ROM interna), 64 KB...")
        rom, falhas = bytearray(), 0
        for addr in range(0x0000, 0x10000, 0x200):
            try:
                data, status = s.ler([0xFA, 0x10, 0x01, 0x00, addr >> 8, 0, 0, 0], 512)
            except Timeout:
                p(f"[FA10] timeout em {addr:#06x}. Parando por seguranca.")
                break
            if status != 0 or len(data) != 512:
                falhas += 1
                data = b"\0" * 512
                if falhas >= 4 and len(rom) == 0x200 * (falhas - 1):
                    p("[FA10] o controlador nao responde a este comando. Pulando.")
                    rom += data
                    break
            rom += data
        with open(os.path.join(OUT_DIR, "code_fa10.bin"), "wb") as f:
            f.write(rom)
        resumo["FA10"] = {"bytes": len(rom), "falhas": falhas,
                          "sha256": hashlib.sha256(rom).hexdigest(),
                          "nao_zero": sum(1 for b in rom if b)}
        p(f"[FA10] {len(rom)} bytes, {falhas} falhas, {resumo['FA10']['nao_zero']} bytes nao zero")
    except Erro as e:
        p(f"\nParou: {e}")
    finally:
        s.fechar()
        with open(os.path.join(OUT_DIR, "resumo.json"), "w") as f:
            json.dump(resumo, f, indent=2)
        p(f"\nPronto. Resultado na pasta '{os.path.abspath(OUT_DIR)}'.")
        log.close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Erro as e:
        print(f"Erro: {e}")
        sys.exit(1)
