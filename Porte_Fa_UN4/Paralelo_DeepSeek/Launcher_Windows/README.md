# Coleção UN4 para Windows • Beta 5.1

Distribuição portátil em `dist/UN4-Windows-Beta5.1.zip`. Para o jogador,
consulte [LEIA-ME.txt](LEIA-ME.txt). A instalação do jogo ocorre no primeiro
preparo em `%LOCALAPPDATA%\ColecaoUN4`. O ZIP não contém executável gerado do
jogo, arquivo de estado, ISO, extração, cartão ou mod completo.

## Fluxo técnico

- O launcher inclui Python e Tk via PyInstaller. Reaproveita `preparar.verify`,
  `jogar.config`, `jogar.locked`, `mods.select` e `mods.mount`. A interface é
  específica do UN4 no Windows.
- A receita local de VU1 usa deslocamentos e tamanhos de blocos do ELF
  identificado pelo hash da ISO. Os 63 resultados de 16 KiB são verificados.
  As entradas usadas são as do disco original para HOME, RPG e BATTLE.
  Não distribuímos os overlays capturados em RAM do laboratório Linux.
  O interpretador de contingência para caminhos ainda não compilados está ativo.
- O kit fornece o motor, SDL2, wgpu, eerecomp, vurecomp, Zig e as receitas.
  São compiladas 510 unidades a partir do disco do jogador. Os arquivos
  temporários ficam no mesmo volume do perfil. A instalação só é ativada
  depois da ligação e os cartões ficam fora da pasta da versão.
- O perfil PAL e a opção interpolada usam o mesmo cartão. Apenas a opção
  beta exporta UN4_CORRIGIR. O hook em app/beta.hpp substitui o do teste
  de 15 segundos. Verifica o overlay, o controlador, os dois lutadores,
  os controles, o relógio e o gerenciador de especial a cada VBlank.
  A beta só usa 60 Hz nos combates reconhecidos. Não há limite de tempo
  na partida iniciada pelo botão Jogar. A correção de comandos, colisões
  e IA reaproveita Laboratorio60/compilar.py sem o controle automático de QTE.
- Para voltar ao pacote anterior, execute o launcher da pasta antiga e
  selecione novamente a ISO. Os arquivos locais de outra versão são mantidos.

## Como repetir no ambiente deste projeto

Na pasta Launcher_Windows, com as dependências locais do trabalho anterior
em build/deps, a árvore amaterasu-un4, o perfil Linux de referência já
preparado e o prefixo de Wine com Python 3.12.7 e PyInstaller 6.22.3,
execute os comandos abaixo. O kit usou Zig 0.17.1 e SDL2 2.32.10.
A montagem do kit e o empacotamento regeneram pastas intermediárias.

```sh
bash scripts/build_kit.sh
python3 -B scripts/stage.py
scripts/freeze.sh
python3 -B -m unittest discover -s tests
python3 -B scripts/pack.py
(cd dist && sha256sum -c UN4-Windows-Beta5.1.sha256)
```

O arquivo beta/LEIA-ME do kit preliminar do DeepSeek foi superado.
O stage exclui esse arquivo. Não copie um ps2run externo para o pacote.
Para testar no Wine sem abrir a pasta do jogador, use o prefixo dedicado.

```sh
scripts/wine.sh build/package/UN4/Colecao.exe --verificar
scripts/wine.sh build/package/UN4/Colecao.exe --testar-pacote ../../amaterasu-un4/games/un4/disc.iso
PYTHONUTF8=1 scripts/wine.sh C:/Python312/python.exe -B tests/ui_check.py
scripts/test_wine.sh beta pal mods compare special
```

O comando --testar-pacote usa o subperfil da versão (Verificacao-5.1 na Beta 5.1)
e grava resultado.txt.
O teste de desenvolvimento beta usa estados do Linux somente como entrada,
com o prefixo de teste. Não distribua a árvore build nem o prefixo.

## Alterações da Beta 2

O preparo usa `origin-b2.json` e um diretório com sufixo `-b2`. A Beta 1
mantém seu executável e seu registro. As opções iniciais podem vir de
`opcoes.json`, depois a Beta 2 lê `opcoes-b2.json`. O primeiro ajuste guarda
uma cópia de config.ini por perfil. A lista de campos compartilhados em
engine.py exclui cartões, slots, volume e caminhos dos jogos.

O stage substitui o controlador de tempo, as unidades de janela, menu,
texturas e GPU. Use `PN_UN4` inclusive na compilação da GPU para que o contador
registre a atividade de desenho. A rota leve dispensa o espelho de texturas
quando não há pacote HD, HUD proporcional ou compatibilidade ativos. A
compatibilidade também restaura a preferência anterior de apresentação.
O indicador mede trabalho de desenho e não compara pixels entre quadros.

`tests/wine_check.py compare` usa o perfil Verificacao-2.1 criado pelo teste
do pacote. Valida janela, tela cheia e 16:9 no motor instalado. Já
`tests/bench.sh` usa objetos locais ligados por `tests/objects.py` para
testes de desenvolvimento no prefixo Wine desta máquina. Execute os testes
de desempenho isoladamente após concluir o preparo.


## Correção do preparo na Beta 2.1

O Zig compila com até dois processos. As partes que falham recebem uma
tentativa individual. Se o Clang falhar internamente de novo, só a parte
afetada é recompilada sem otimização. O gerador verifica se table.cpp
termina com o registro esperado e quebra as linhas longas dos vetores de
validação, preservando a sequência de tokens. O diagnóstico exporta as
etapas do preparo e o nome da unidade, sem a pilha de caminhos do compilador.
A versão local já preparada continua compatível com a 2.1.
