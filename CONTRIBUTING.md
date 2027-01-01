# Como ajudar no port do Ultimate Ninja 4

## Comece por um teste no Windows

Use a Beta 5.1 que a equipe distribui e sua cópia europeia do jogo (`SLES_554.81`). Extraia a atualização em uma pasta nova e abra `Colecao.exe`. Preserve `%LOCALAPPDATA%\ColecaoUN4` para manter os cartões e ajustes. O primeiro preparo compila o jogo neste PC.

| Área | O que testar |
| --- | --- |
| Free Battle e 60 FPS | Faça a mesma luta em Original PAL e 60 FPS reais, com a mesma arena, personagens e resolução. Compare combos, IA, relógio, Rasengan, Ultimate Jutsus e retorno à luta. Comece em 1× e sem mod. O modo de 60 FPS pode voltar à cadência PAL durante o especial. |
| Interface e 16:9 | Compare 4:3 e 16:9 no seletor de modo, na seleção de personagens, na pausa, nos tutoriais e no HUD depois da vitória. Confira os minijogos Command, Spin e Mash. Repita em janela e tela cheia se houver diferença. |
| Áudio e Demo V8 | Verifique narração, música da arena, grito e impacto do Rasengan e música de vitória. Altere uma categoria de volume por vez no F1. Repita com a Demo V8 ativa para conferir a entrada no jogo e as vozes. |

Após reproduzir o problema, feche o jogo e use **Testes e diagnóstico → Exportar diagnóstico**. Abra uma issue usando **Relato de teste** e diga exatamente como repetir. Uma captura ou clipe curto do momento basta para problemas visuais. Revise o diagnóstico para retirar caminhos e nomes pessoais antes de anexá-lo. Compartilhe apenas informações e materiais que você tem autorização para divulgar.

## Trabalhe com uma mudança por PR

1. Escolha uma issue ou registre o que você pretende corrigir. Combine a área com a equipe para evitar duas pessoas editando o mesmo trecho do motor.
2. Crie um fork e uma branch a partir da `main` do projeto. Use uma branch por mudança que dê para testar sozinha.
3. Mostre o cenário antes e depois. Se a mudança depende de hardware, inclua os passos para outra pessoa repetir o teste e registre os casos pendentes no PR.
4. Abra o PR contra a `main` e vincule a issue. Use um PR em rascunho enquanto houver trabalho em andamento. Revisores podem validar uma mudança sem precisar adotar as demais.

Se usar Claude, Gemini ou outra IA, informe a issue, a pasta que ela pode alterar e como verificar o resultado. Revise o diff antes de enviar. Mantenha as contribuições restritas aos fontes e aos testes do port. ISOs, arquivos extraídos, mods completos, saves, binários gerados e credenciais ficam fora do Git.

## Onde trabalhar

- **Motor e menu F1** em [amaterasu-un4](Porte_Fa_UN4/amaterasu-un4/).
- **Cadência do Free Battle** em [Laboratorio60](Porte_Fa_UN4/Laboratorio60/).
- **Launcher Windows e preparo local** em [Launcher_Windows](Porte_Fa_UN4/Paralelo_DeepSeek/Launcher_Windows/README.md).
- **Validação de arquivos e montagem de mods** em [mods.py](Porte_Fa_UN4/mods.py).

Os testes Python do launcher rodam a partir da raiz, sem ISO ou GPU.

```sh
(cd Porte_Fa_UN4 && python3 -B -m unittest test_colecao)
python3 -B -m unittest discover -s Porte_Fa_UN4/Paralelo_DeepSeek/Launcher_Windows/tests
```
