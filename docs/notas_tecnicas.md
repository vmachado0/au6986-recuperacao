# Pendrive AU6986 — notas da investigação (09/12/2026)

> Diário de bordo da investigação, na ordem em que aconteceu (09/12/2026). Os nomes de scripts citados aqui são os da
> época (ex.: `6_etapa4_carregar_e_ler.bat` virou `6_carregar_e_testar.bat`). O passo a passo atual está no README.

## Hardware
- Controlador: Alcor AU6986, chip code BD 01, firmware 29A9, grupo 88
- NAND: Hynix H27UAG8T2MTR-BC, Flash ID AD D5 14 B6 44 AD, 1 CE, MLC
- Geometria (FlashList AlcorMP 6986, entrada [192]): 2048 MB, 2048 blocos x 256 páginas x 8 setores (página 4 KB), MaxZone=2, FlashID=0x21
- Firmware normal: 86_21_K9GAG.BIN; loader de formatação: 86_MLC_LLF.BIN
- Estado: modo ROM, USB 058F:1234, "Generic USB Flash Disk 7.76" (bloco 0 ilegível)

## Etapa 1 (só leitura) — resultados
- INQUIRY, 9A, FA 00, FA 0E: respondem
- FA 10 (ler ROM): NÃO suportado no AU6986
- Nada foi gravado no pendrive

## Descobertas no AlcorMP_AU698x_3.0.2.173.MD (flashboot.ru)
- Os .BIN da pasta 86 são texto hexadecimal (32 caracteres por linha); decodificados = 10 KB de código 8051, carregado em 0xC000, tabela de 12 LJMP no início, assinatura 55 AA no fim
- Registradores NAND do AU6986 = mesmo mapa do F700 do alcortool: 0x8000 comando, 0x8001 endereço, 0x8002 dado, 0x8004 ciclo, 0x8005 status (bit 7 pronto), 0x8007 CE
- A ROM expõe uma API em vetores fixos: LCALL 0x0009, 0x000C, 0x0018, 0x001E, 0x0024, 0x0033, 0x0036, 0x003F, 0x0042, 0x0045, 0x0048, 0x004B, 0x004E, 0x005A, 0x005D, 0x0060

## Próximo passo (engenharia reversa)
1. Desmontar 86_MLC_LLF.BIN: identificar o contrato do loader (qual slot trata FA 0B, como envia dados ao PC pela API da ROM)
2. Escrever um loader próprio só de leitura (sem comandos 60h/80h/10h/D0h), no modelo do probe.a51 do alcortool
3. Copiar a NAND inteira (página + área reserva) via FA 0A + FA 0B
4. Remontar: XOR/ECC/tradução (layout "AU6986 528/536" conhecido no Flash Extractor)

## Como desfazer o driver
Gerenciador de Dispositivos > "Mass Storage Device" > Desinstalar, marcando "excluir o driver" > reconectar o pendrive.

## Etapa 2 (09/12/2026 01:38)
- AlcorMP.exe (x86, sem empacotamento) desmontado com capstone. Wrappers de comandos encontrados:
  - 0x425E60: FA 01 ss cc bbbb pppp, data-in (ss+1)*512 — leitura de página (usada em teste de leitura/escrita)
  - 0x4261E0: FA 02 ... — escrita de página (NUNCA usar)
  - 0x4262E0: FA 0A 00 nn — upload de imagem (nn+1)*512; a imagem 10 KB = FA 0A 00 13
  - 0x426020: FA 12 ...; 0x425F60: FA 13 01 ...; 0x425D90: FA 00/80 ...; 0x42ACE0/0x42AD90: FA 04; 0x42CA10: FA 07
- Teste: FA 01 00 00 0000 0000 em modo ROM => timeout (o controlador trava; precisa desconectar o pendrive).
  Conclusão: FA 01 exige preparação prévia (modo MP / configuração), como o alcorhack já tinha notado ("seems to hang").
- Próximo passo: reconstruir a sequência de preparação que o AlcorMP faz antes do FA 01 (procurar quem chama 0x425E60 e o que vem antes: FA 1D? FA 0A? FA 12?).

## Etapa 2b (01:45)
- FA 01 com ss=8 (o valor do AlcorMP: MaxSector=8, 4608 bytes) também deu timeout em modo ROM.
- Hipótese principal: no modo ROM o FA 01 depende de rotinas de NAND do programa carregado na RAM
  (a imagem 86_MLC_LLF.BIN, enviada com FA 0A 00 13 = 10240 bytes; o AlcorMP faz ajustes nela antes:
  bytes 0x7F9-0x7FD e 'J'/'N' em posições da tabela — ver função em 0x42A158). Sem esse programa, a ROM salta para RAM vazia e trava.
- Antes de carregar a imagem: auditar o código 8051 da inicialização (slot 0 @ 0xDE60) e todas as rotas
  que escrevem 0x80/0x10/0x60/0xD0 no registrador 0x8000 (programar/apagar), para garantir que nada grava na NAND.
- Depois de cada timeout: desconectar e reconectar o pendrive.

## Auditoria da imagem 86_MLC_LLF.BIN (01:50)
- Tabela de 12 slots em 0xC000. Registrador 0x8000 = comando NAND bruto (valores vistos: 00/30 leitura, 05/E0 troca de coluna,
  70 status, FF reset, 80/81/85 + 10/11 programação). 0x60/0xD0 (apagar) não aparecem como constante (podem ser calculados ou feitos pela ROM).
- Slot 0 (init, 0xDE60): seleciona nenhum CE, RESET da NAND (FF), lê config, zera tabelas na RAM (LCALL 0x0033 = memset),
  marca flag 0x32C0=1. NÃO alcança nenhum caminho de programação/apagamento. Sem saltos calculados.
- Slot 5 (0xD945): operação genérica de página. R6R7=bloco, R4R5=página, R3=modo; bit 7 do modo = programar (0x80…0x10), senão ler (0x00…0x30).
- Slot 7 (0xD79B): se flag 0x32C0=1 (o init liga), lê tabelas de zona (slot 5 modo 5 = leitura) e procura bloco livre — rotina do FTL que pode levar a gravação.
- Slots 1,2,3,4,6,7,9 alcançam caminhos de programação; slots 0, 8, 10, 11 não.
- Incógnita principal: quais slots a ROM chama, e quando (após o upload, em loop ocioso, no FA 01). Sem a ROM, não dá para saber.
- Plano para tornar seguro: gerar uma versão "só leitura" da imagem, trocando por RET/caminho de leitura todos os pontos que emitem 80/81/85/10/11
  e forçando o slot 5 a modo leitura; depois carregar com FA 0A 00 13 e testar FA 01 ss=8.

## Imagem "só leitura" (01:55) — 86_MLC_LLF_SOLEITURA.bin (sha256 f888c0bf…413d, 10240 bytes)
Todos os pontos que mandavam comando de gravação (80/81/85, confirmações 10/11/15) para 0x8000 foram trocados por FF (reset da NAND):
C44B, C567, C81F, C82A, D19F, D410, D414, D45F, D463, D9D0, DD3E (imediatos -> FF); C918 (0x11-R7 -> FF, SUBB -> NOP);
C92B (ADD A,#0x80 -> MOV A,#0xFF); DEBE/DEC2 (valor de confirmação guardado em 0xBF -> FF). Revarredura: nenhum restante.

## O que ainda falta antes de testar
1. O AlcorMP NÃO envia a imagem crua: monta um bloco de parâmetros (geometria, Flash ID, setores, páginas, blocos…) num buffer
   (função com stack probe em 0x428CAA; campos em buf+ebp+0x00…0x7B; ebp = 0x14/0x18/8 conforme o chip) e só então chama FA 0A.
   Precisa ser reconstruído campo a campo.
2. Apagar (60h/D0h) não existe no código da imagem — deve estar na ROM, chamada pelos vetores 0x00xx. Mapear quais vetores o
   código da imagem chama fora dos caminhos de leitura e neutralizá-los também.
3. Contrato da ROM (quais slots ela chama e quando) continua desconhecido.

## Etapa 2c — engenharia reversa (09/12/2026 ~02:10)

### Correções às notas anteriores
- A entrada da FlashList é a **[191]** de `86/FlashList.ini` (H27UAG8T2MTR, ECCAllow=6, Enable12BitECC=0), não a [192].
- O upload **não** é `FA 0A 00 13`. O wrapper 0x4262E0 monta `FA 0A 00 nn` com nn = 0x14 (20 setores da imagem)
  e manda **(nn+1)*512 = 10752 bytes**: a imagem de 10240 bytes + 1 setor de parâmetros de 512 bytes.
- O builder 0x428C90 escolhe o arquivo assim: opções de UI 0x178/0x17C → BinFileName variante 2; 0x16C/0x170 → variante 1;
  arg4=1 ou arg9=1 → **BinFileNameLLF** (86_MLC_LLF.BIN); senão → BinFileName (86_21_K9GAG.BIN, firmware normal).
  Para o chip BD00 o LLF só sai pela chamada em 0x426E67 (função 0x4263A0 com flag=1); as demais carregam o firmware normal.

### Item 1 — setor de parâmetros: RECONSTRUÍDO
- Script `au6986_parametros.py` gera `parametros.bin` e `upload_<imagem>.bin` (não conversa com o pendrive).
- Campos não zero para este pendrive: 000=10 002=02 003=04 004=01 006=02 008=08 00A=04 00C=03 00D=E8 00E=08 010=40
  100=A0 111=08 195=06 1FE='J' 1FF='N'. Origem de cada campo documentada no cabeçalho do script.
- Conferência cruzada: a imagem lê XDATA 0x3395 como limite de erros de ECC (= P[0x195] = ECCAllow 6) e 0x3302 (= P[0x102]).
  Conclusão: a ROM grava o setor de parâmetros em **XDATA 0x3200–0x33FF**.
- Suposições: opções de UI (settings +0x178/+0x17C/+0x10C/+0x268/+0x270/+0x1F8/+0x1FC) = 0 (valor do construtor);
  P[0x11] (modo de ECC) = 0. No caminho LLF o AlcorMP lê esse bit do pendrive (FA 01 bloco 0 pág. 0, byte 0x200 bit 3).

### Sequência do AlcorMP antes do upload (função 0x4263A0, chip BD00)
1. `9A` → 2. `FA 13 00 32 …` (CDB 16 bytes, lê 512 bytes; testa byte 0xF0) → 3. só se o FA 13 der certo:
   `FA 01 01 00 0000 0000` (lê bloco 0 pág. 0, procura 0xAA) → 4. builder → `FA 0A 00 14` + 10752 bytes.
- **FA 13 = leitura de memória**: `FA 13 00 hh` (antes do upload, hh=0x32 → XDATA 0x3200, a área de parâmetros) e
  `FA 13 01 hh` (depois do FA 01, hh=0x10/0x12/0x18/0x1A → buffer de página em XDATA 0x1000). O FA 01 lê a página para
  o buffer e o FA 13 01 busca os bytes. Isso explica o timeout: o AlcorMP só usa FA 01 depois de o FA 13 responder.

### Item 2 — vetores da ROM: MAPEADOS e neutralizados
Classificação pela convenção de chamada (sem a ROM não dá para ter certeza absoluta):
| vetor | uso na imagem | classificação |
|---|---|---|
| 0009 | R6R7, R4R5 → R6R7 | aritmética (multiplicação 16 bits, provável ?C?IMUL) |
| 000C | R6R7 / R4R5 → quociente R6R7, resto R4R5 | divisão 16 bits (?C?UIDIV) |
| 0018 | R0=0Ah/0Bh → R6R7 | auxiliar de dados (só slots 1 e 2) |
| 001E / 0024 | R0=end. idata ↔ R4–R7 | carregar/guardar long (?C?LLDIDATA / ?C?LSTIDATA) |
| 0033 | R1R2R3=destino, R5=valor, R6R7=tamanho | memset |
| 003F, 0042, 004E | → R6R7 | FTL: pegar bloco livre / tabela |
| 0045 | R6R7, R4R5 | FTL: gravar entrada do mapa lógico→físico (R4R5=03FF = livre) |
| 0048 | R6R7 → R6R7 | FTL: consultar mapa |
| 004B | R7 = unidade de ECC | correção de ECC (chamada quando 0x800B&3 ≠ 0) |
| 005A / 0060 | R7 | desconhecido |
| 005D | R6R7 = bloco | **aposentar bloco** (chamado após falha de status 70h ou erros > ECCAllow) — candidato a gravar/apagar |
- Apagar (60h/D0h) continua fora da imagem: se existir, está na ROM, provavelmente atrás de 005D/0045/004E.
- Papéis dos slots: 0 init; 1 e 2 = tratadores SCSI READ/WRITE(10) (lêem o CDB do CBW em XDATA 0x000F/0x0011);
  3, 4, 6, 7, 9 = FTL/gravação; **5 = operação de página crua**; 8 = varredura de leitura; 10/11 = registradores de ECC 0x8030–0x8032.

### Nova imagem `86_MLC_LLF_MINIMO.bin` (sha256 03e89935…4f35ba), feita sobre a SOLEITURA
Gerada por `tools/build_minimo.py` (verifica cada byte antes de trocar):
- slots 1, 2, 3, 4, 6, 7, 9 → apontam para um RET em 0xE260 (ativos só 0, 5, 8, 10, 11);
- slot 5 travado em leitura: D98E, D9CD, DA2D viram SJMP para o ramo de leitura; D9ED vira NOPs (sempre emite 30h);
- LCALL 004Bh em DA79 (ECC da ROM) → NOPs: a leitura sai crua, sem correção.
Auditoria por varredura do código alcançável: 463 instruções; só chama os vetores 0009, 000C, 001E, 0024, 0033;
o registrador de comando 0x8000 só recebe **00, 30, 05, E0, FF** (ler, trocar coluna, reset). Nenhum 70/80/81/85/10/11/15/60/D0.
- Rodapé das imagens = [FlashID][versão] 55 AA (ex.: 86_21_K9GAG termina em 21 0C 55 AA); não há soma de verificação visível.

### Item 3 — contrato da ROM: o que dá para afirmar
- FA 0A grava a imagem em 0xC000 (código) e o último setor em XDATA 0x3200.
- FA 01 ss cc bbbb pppp devolve (ss+1)*512 bytes; o AlcorMP tira 2 bytes de status do último setor (posições ss*512+1 e +2).
  Em outros fluxos ele também busca o buffer de página (XDATA 0x1000…) com FA 13 01 10/12/18/1A.
- Ainda desconhecido: se a ROM chama o slot 0 logo após o upload, e se o FA 01 chama o slot 5 (hipótese principal) ou o 8.

## Próximo teste (só leitura): Etapa 3 — FA 13
- `5_etapa3_ler_memoria.bat` → `au6986_etapa3_windows.py`: manda exatamente o `FA 13 00 32` do AlcorMP e, se responder,
  lê XDATA 0x0000–0x3FFF (FA 13 00 00…3F) e o buffer de página (FA 13 01 10 / 12). Não lê 0x4000+ (registradores).
  Resultado em `resultado_etapa3/`. Se der timeout: desconectar e reconectar.
- Só depois disso: upload de `upload_86_MLC_LLF_MINIMO.bin` com FA 0A 00 14, conferir com FA 13 00 32/33 que os parâmetros
  chegaram em 0x3200, e então FA 01 ss=8 + FA 13 01 10…1A. (Script de upload ainda NÃO escrito — decidir depois da etapa 3.)

## Etapa 3 — FA 13 em modo ROM (09/12/2026 02:11): FUNCIONA
- `FA 13 00 hh` devolve 512 bytes a partir de **XDATA hh×0x100** (passo de 256 bytes; leituras vizinhas se sobrepõem).
  `FA 13 01 10` devolveu o mesmo que `FA 13 00 10` (XDATA 0x1000). Mapa reconstruído em `resultado_etapa3/xdata_0000_40FF.bin`.
- 0x0000 = CBW do último comando ("USBC", CDB em 0x000F) — confirma que o endereçamento do FA 13 é o mesmo XDATA do 8051.
- 0x0800 / 0x0E00 = buffer de controle USB (pedido GET_DESCRIPTOR e o texto "Mass Storage Device"); 0x0800–0x0FFF e 0x3C00–0x3FFF
  não são RAM comum (leituras sobrepostas não batem).
- 0x3000 = variáveis (bate com 0x3001/0x3002/0x302A usados pela imagem).
- **0x3200–0x33FF = tudo FF** (512 bytes exatos): é o lugar vazio do setor de parâmetros. O AlcorMP lê `FA 13 00 32` e só segue
  para o FA 01 se o byte 0x32F0 for 0 — ou seja, "loader carregado". Em modo ROM está FF, por isso o FA 01 travou.
- O resto (0x1000–0x2FFF, 0x3400–0x3BFF) é RAM não inicializada (lixo de power-up), não dados da NAND.

## Etapa 4 (preparada, NÃO executada): `6_etapa4_carregar_e_ler.bat`
1. FA 13 00 32 → exige 512×FF (senão para sem enviar nada).
2. Único envio: `FA 0A 00 14` + `re/upload_86_MLC_LLF_MINIMO.bin` (sha256 1594ea80…8562d6 conferido no script). Só RAM.
3. FA 13 00 32/33 → compara com os parâmetros enviados; mostra 0x32F0 (precisa ser 0) e 0x32C0 (1 = a ROM rodou o slot 0).
4. Só se os parâmetros chegaram: FA 01 01 00 0000 0000 (o teste do próprio AlcorMP), depois ss=8 nos blocos 100/1000; FA 13 01 10/12/18/1A.
Para no primeiro timeout. Para desfazer tudo: desconectar o pendrive.

## Etapa 4 — upload e leitura (09/12/2026 02:16–02:18): FUNCIONOU
- `FA 0A 00 14` + 10752 bytes aceito (status 0). Depois do upload: P[0x100..0x1EF] aparece em XDATA 0x3300..0x33EF;
  P[0x00..0xFF] NÃO fica em 0x3200 (a ROM consome); 0x32C0 passa de FF a 01 → o slot 0 (init) da imagem rodou.
- O critério "0x32F0 = 0" estava errado (era só o teste de modo de ECC do AlcorMP); corrigido no script.
- FA 01 funciona com o loader na RAM. **O último campo é ÍNDICE DE SETOR no bloco (página×8)**, não página.
  Resposta = ss×512 de dados + 1 setor de status: [0]=80/10/11/20 (ok), 82 (erro), [1:3]=nº lógico do bloco (4095=apagada),
  [3:5]=bloco físico, [5:7]=índice, [11]=AA. ~2 ms por página de 4 KB. Leitura determinística (mesma página = mesmos bytes).

## Etapa 5/6 — mapa e cópia completa (02:20–02:33)
- `dump/dados.bin` (2 GiB, 2048 blocos × 256 págs × 4096) + `dump/cabecalhos.bin` (16 bytes/página). 10,9 min, 0 anomalias.

## Reconstrução (02:38) — FTL entendido
- Zona = bloco/1024; zona 0 tem 972 blocos lógicos, zona 1 tem 976 → 1948 MiB (bate com o FAT32).
- Dentro do bloco, página física = página lógica (confirmado: boot na pág. 0, FAT na pág. 51 com entradas em sequência).
- Em muitos blocos o campo de nº lógico de várias páginas vem com "ruído" (≈ página/2 | bits altos) — o dado está certo; o
  nº lógico do bloco é o valor mais comum (≥3 ocorrências).
- 41 blocos de sistema do FTL (págs alternadas lógico 0 / apagadas) ignorados. Blocos parcialmente gravados = atualizações,
  sobrepostas à cópia base só nas páginas gravadas. Lógico 0: base 537 (999 era toda zero).
- Sem cópia identificável: lógicos 315 e 326 da zona 0 (2 MiB). Blocos 565 e 588 têm nº ilegível (prováveis donos) —
  salvos em `recuperado/bloco_ambiguo_*.bin`; nenhum início de arquivo cai nesses 2 MiB, então não deu para decidir.
- Sistema de arquivos: FAT32 sem tabela de partição, "MSDOS5.0", 4 KB/cluster, 414 setores reservados, FAT 3889 setores.

## Resultado (caso real)
- Imagem FAT32 de 1948 MiB reconstruída; setor de boot e FAT válidos.
- ~960 arquivos vivos extraídos (~1 GB); 99,7% sem lacunas. Só 2 MiB (2 blocos lógicos) ficaram sem cópia identificável.
- Conferência de formato: ~99% dos PDF/JPG/Office/ZIP íntegros, inclusive o CRC interno de dezenas de docx/xlsx —
  indica que a leitura via FA 01 já sai com o ECC aplicado.
- Nada foi gravado na NAND em nenhum momento; desconectar o pendrive descarta o loader da RAM.

## Arquivos apagados
- `au6986_recuperar_apagados.py` lê as entradas apagadas (nome longo reconstruído pelo checksum do LFN) e copia os
  clusters de forma contígua, marcando pela FAT quanto de cada um foi reaproveitado por arquivos vivos.
- No caso real, a maioria dos apagados era cópia idêntica de arquivos vivos (apagados/movidos e copiados de novo) e o resto
  estava sobrescrito; só alguns arquivos pequenos voltaram de fato. Comparar por hash com os vivos antes de comemorar.
