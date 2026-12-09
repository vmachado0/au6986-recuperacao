# Recuperação de dados de pendrive Alcor AU6986 em modo ROM (só leitura, sem hardware de laboratório)

Ferramentas e notas de engenharia reversa usadas para recuperar todos os arquivos de um pendrive com controlador
**Alcor Micro AU6986** que tinha parado de funcionar: aparecia como `USB 058F:1234`, "Generic USB Flash Disk",
sem capacidade, ou seja, em **modo ROM** (o firmware não carrega da NAND).

O método usa só o próprio pendrive, um PC com Windows e Python. **Em nenhum momento grava nada na memória flash.**

> English summary: read-only data recovery for Alcor AU6986 USB sticks stuck in ROM mode (VID:PID 058F:1234).
> A patched, write-disabled copy of Alcor's own LLF loader is uploaded to the controller's RAM (`FA 0A`), raw NAND
> pages are read with `FA 01` (last CDB field = sector index inside the block, i.e. page×8), the per-page header gives
> the logical block number, and the FAT32 image is rebuilt offline. Details in `docs/notas_tecnicas.md`.

## O que foi descoberto

- `FA 13 00 hh` lê 512 bytes da memória XDATA do controlador a partir de `hh×0x100`, e funciona **em modo ROM**.
- O AlcorMP envia o loader com `FA 0A 00 14` + 10752 bytes: 20 setores de código 8051 (carregado em 0xC000)
  + **1 setor de parâmetros** (geometria da NAND, ECCAllow…). A ROM copia a parte 0x100–0x1EF desse setor para
  XDATA 0x3300 e roda o slot 0 (init) da imagem.
- Com o loader na RAM, `FA 01 08 00 bbbb ssss` lê uma página de 4 KB já com ECC aplicado. **`ssss` é o índice de
  setor dentro do bloco (página×8)**, não a página. Vem junto um setor de status com o número lógico do bloco.
- Para tornar o loader seguro, todos os comandos de gravação (80/81/85, 10/11/15) foram trocados por reset, os slots
  de FTL/gravação viram `RET` e a rotina de página fica travada em leitura. A auditoria do código alcançável mostra
  que a NAND só recebe 00, 30, 05, E0 e FF.
- FTL: zona = bloco físico / 1024. Dentro do bloco, a página física é igual à página lógica. Há blocos de sistema
  (páginas alternadas) e blocos de atualização parciais, que são sobrepostos à cópia base.

## Pré-requisitos

- Windows, Python 3, 7-Zip.
- [Zadig](https://zadig.akeo.ie): trocar o driver do dispositivo `058F:1234` para **WinUSB**. Para desfazer:
  Gerenciador de Dispositivos → desinstalar o dispositivo marcando "excluir o driver" → reconectar.
- AlcorMP **3.0.2.173** para AU698x (o firmware da Alcor **não** é distribuído aqui; o script 3 baixa o pacote, e
  o 4 confere o sha256 de cada passo).
- Uns 5 GB livres em disco (cópia crua de 2 GB + imagem de 2 GB + arquivos).

## Passo a passo

Rode os `.bat` na ordem. Cada um grava um `log_*.txt` na pasta.

| # | Script | O que faz | Toca o pendrive? |
|---|---|---|---|
| 1 | `1_preparar.bat` | cria o `venv`, instala pyusb/libusb-package, baixa o Zadig | não |
| 2 | `2_identificar_pendrive.bat` | INQUIRY, 9A, FA 00 (ID da flash), FA 0E | só leitura |
| 3 | `3_baixar_alcormp.bat` | baixa o AlcorMP; extraia o `.7z` com o 7-Zip dentro de `alcormp\` | não |
| 4 | `4_gerar_loader.bat` | gera `re\upload_86_MLC_LLF_MINIMO.bin` (confere sha256 em cada passo) | não |
| 5 | `5_ler_memoria.bat` | testa `FA 13` (lê RAM do controlador) | só leitura |
| 6 | `6_carregar_e_testar.bat` | envia o loader **para a RAM** (`FA 0A`) e lê 4 páginas | RAM apenas |
| 7 | `7_mapear.bat` | confere o endereçamento e lê 1 página a cada 16 blocos | só leitura |
| 8 | `8_copiar_nand.bat` | cópia completa da NAND para `dump\` (~11 min para 2 GB; retoma se parar) | só leitura |
| 9 | `9_reconstruir_imagem.bat` | monta `recuperado\imagem_fat32.img` a partir do dump | não |
| 10 | `10_extrair_arquivos.bat` | copia os arquivos (nomes longos) para `recuperado\arquivos` | não |
| 11 | `11_verificar_arquivos.bat` | confere PDFs, JPGs, Office/ZIP (CRC) | não |
| 12 | `12_recuperar_apagados.bat` | tenta os apagados (marca o quanto foi sobrescrito) | não |
| 13 | `13_juntar_fotos.bat` | junta todas as imagens recuperadas numa pasta só | não |

Se der timeout em qualquer etapa: desconecte e reconecte o pendrive e rode de novo. Desconectar também apaga o
loader da RAM e devolve o pendrive ao estado original.

## Limitações

- Testado com **uma** combinação: AU6986 (chip code BD 01, firmware 29A9) + Hynix H27UAG8T2MTR (ID `AD D5 14 B6`),
  2 GB MLC, 2048 blocos × 256 páginas × 4 KB, entrada [191] da `86/FlashList.ini`. Outras flashes precisam de outro
  setor de parâmetros (veja `au6986_parametros.py`) e talvez de outro `.BIN`.
- O comportamento da ROM foi deduzido, não lido (o AU6986 não aceita `FA 10`). O loader foi feito para não ter
  caminho de gravação, mas use por sua conta e risco. Se os dados forem críticos, considere um laboratório.
- `ferramentas/d51.py` é o desmontador 8051 usado na análise.

## Resultado no caso real

Imagem FAT32 de 1948 MiB reconstruída; cerca de 960 arquivos (1 GB) recuperados, 99,7% sem lacunas, e a conferência
de formato/CRC passou em ~99% deles.

Licença MIT. Sem afiliação com a Alcor Micro. "AlcorMP" é software da Alcor Micro Corp.
