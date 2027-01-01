# Referências do UN5 para o port do UN4

Consulta de 01/01/2027. O GitHub lista o Amaterasu 1.4.0-beta (`c8436f6`) e o UN5-Recomp 1.1 (`af80a05`) como as últimas releases. A busca dos commits mais recentes retornou `c8436f6` e `179532b`, respectivamente. São as mesmas revisões principais das cópias locais. [Releases do Amaterasu](https://github.com/benhuroliveira8-gif/amaterasu-naruto-un5/releases/tag/v1.4.0-beta) · [Release do UN5-Recomp](https://github.com/zMath3usMSF/UN5-Recomp/releases/tag/v1.1) · [Commits do UN5-Recomp após a 1.1](https://github.com/zMath3usMSF/UN5-Recomp/compare/v1.1...179532b)

| Investigar no UN4 | Como validar |
|---|---|
| Cadência de apresentação do UN5-Recomp | Medir quanto tempo o motor aguarda a imagem da superfície em 3× e 4×. Comparar apresentação imediata, Mailbox e FIFO nos mesmos trechos. Separar quadros do jogo, atualizações e quadros mostrados. Nosso backend WebGPU exige uma adaptação própria. |
| Retorno da animação e sincronização com vozes | Usar a investigação do temporizador do UN5 como referência. Medir câmera, dano, comandos do QTE e áudio em 50 Hz e sob carga no UN4. Os endereços e temporizadores pertencem a jogos diferentes. |
| Flashes e cortes do Ultimate em 16:9 | Comparar 4:3 e 16:9 em cenas com retrato, fundo branco e mudança brusca de câmera. Adaptar composição ou recorte somente após identificar um quadro incorreto no UN4. |
| Redução de custo do Amaterasu em picos | O port já usa o cache de texturas e a redução por blocos do motor base. Conferir quanto o ajuste custa ou economiza nos primeiros 30 quadros após um especial. Usar uma partida aquecida pelo menos dez segundos e alterações independentes. |
| Combate a 60 Hz | Automatizar o ensaio de Ultimate bloqueado e das janelas de acerto dos combos em PAL e 60 reais. A correção do UN5 serve como caso de regressão para reproduzir no UN4. |

A investigação anterior detalha a diferença entre os renderizadores, a execução da VU1 e as duas licenças. As alterações do UN5-Recomp são referência técnica. Qualquer port de código desse repositório exigiria compatibilidade com GPL-3.0. [Correção de temporização](https://github.com/zMath3usMSF/UN5-Recomp/commit/eb469286e09826527bc081f6d331b6cb657cfa88) · [Correção de flashes](https://github.com/zMath3usMSF/UN5-Recomp/commit/02024950c014a1d68e4f766a0c8ac047a18cdb31)
