# Verificação da Beta 5 em 01/01/2027

## Minijogos

O seletor de regras do Free Battle oferece Command, Spin e Mash. A compilação revisada foi testada a partir de estados locais, em 16:9 e com os três grupos da Demo V8 ativos. Command já tinha sido verificado com Naruto, Sakura e Kankuro. Rodei também um Ultimate completo do Naruto com o mod, incluindo a etapa de comandos, até a retomada da luta.

| Modo | Entrada aplicada | Resultado |
|---|---|---|
| Spin | Rotação do analógico em oito passos | O placar do jogador passou de vazio para 1. O símbolo do analógico e a barra central ficaram alinhados. |
| Mash | Pulsos de círculo com dois quadros pressionados e dois livres | O jogador chegou a 6 no quadro 4398. No mesmo quadro sem pulsos aparecia somente o pedido para apertar repetidamente. Ícones, placar e barra permaneceram legíveis. |

## Ultimate e GPU

O código agora guarda o intervalo de páginas que cada combinação de textura e CLAMP ocupa e elimina a alocação de strings temporárias para identificar elementos do HUD. A comparação dos quadros de Spin e Mash no Wine conferiu a interface após essa mudança. O cache continua conferindo a versão da memória e da paleta. Descartei a proposta de guardar campos de vídeo repetidos. O ensaio inicial reaproveitou oito campos no Ultimate inteiro e ficou dentro da variação entre execuções.

RX 9060 XT, janela de 1280×720, 16:9, 60 reais, VSync desligado, Demo V8 montada. Cada medição começa do mesmo estado do Ultimate de Naruto. A entrada de 17 intervalos inclui o custo de iniciar o executável e carregar gráficos. A coluna de retorno cobre os primeiros 120 intervalos de jogo após a animação.

| Escala e versão | Entrada | Animação | Retorno | P95 no retorno |
|---|---:|---:|---:|---:|
| 3× controle | 27,67 Hz | 49,90 Hz | 53,61 Hz | 35,13 ms |
| 3× revisão | 26,69 Hz | 49,96 Hz | 53,05 Hz | 34,76 ms |
| 4× controle | 18,78 Hz | 49,95 Hz | 46,01 Hz | 36,21 ms |
| 4× revisão | 19,66 Hz | 49,88 Hz | 45,75 Hz | 63,41 ms |

A redução de trabalho na CPU não se traduziu em ganho consistente de FPS nas transições. A anotação do ensaio registra esperas na aquisição do quadro pela GPU e atraso de desenho. O percentil em 4× piorou nesta repetição. O ritmo original de 50 atualizações durante a animação e a troca de volta para 60 na luta foram observados nos dois executáveis. A redução de picos de entrada e saída segue pendente.

### Falha do Wine

Um executável instrumentado travou em 4×, após voltar à luta, com `page fault on execute access` no endereço `0x36b491810`. O erro corresponde ao print do usuário. A Beta 5 distribuída e duas compilações de controle completaram o cenário em 4× com a Demo V8. A falha não se repetiu nesses ensaios e não foi atribuída à dublagem ou corrigida na origem. As repetições seguintes usaram `WINEDLLOVERRIDES=winedbg.exe=d` para registrar falhas sem abrir o depurador gráfico.

### Alcance

A montagem validou hashes e tamanhos dos 11 recursos da Demo V8. Os testes foram executados no Wine com WebGPU. A validação de Windows nativo, da faixa na cena exata da caverna e da barra ampliada após vitória real continua em aberto.
