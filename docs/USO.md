# Guia de uso

## Visão geral da tela

- **Cabeçalho:** botão ☰ (recolhe o menu), resumo da biblioteca, **Medir LUFS**, **Analisar áudio**, **Recarregar do Rekordbox** e **?** (atalhos).
- **Menu lateral:** Coleção, **Pastas** (árvore dos arquivos), **Playlists** (do Rekordbox), **Sets salvos** (do app) e, fixas no rodapé, as **Ferramentas** (Montar set e Gêneros). Cada seção recolhe ao clicar no título; ⊞ e ⊟ expandem ou recolhem tudo. O estado é lembrado.
- **Área principal:** deck no topo (faixa selecionada) e a lista de faixas abaixo.

## Coleção e listas

Colunas: título, artista, BPM, **BPM ref**, tom, gênero, rating, tempo, LUFS, energia e número de cues. Clique no cabeçalho para ordenar. Em uma playlist ou set, a coluna `#` mantém a ordem original.

- **BPM ref**: o BPM dobrado ou dividido para ficar entre 87,5 e 175, só para comparar andamentos (muito comum em Jersey Club e afins). Em laranja = BPM original suspeito (fora de 70–200).
- Valores com `*` foram **estimados pelo áudio** (o Rekordbox não tinha o dado).
- Linhas esmaecidas = arquivo **offline**.
- Filtros: busca, gênero, BPM mínimo/máximo e tom (ex.: `8A,9A`). **✕ limpar filtros** aparece quando há filtro ativo.
- **Pastas** mostra os diretórios reais do computador (Música, Downloads, Desktop, Documentos e os discos), carregados ao abrir cada um. O número ao lado é quantas faixas da coleção estão na pasta. Clicar numa pasta lista as faixas dela e das subpastas.

## Importar pastas de música

Para trazer músicas que não estão no Rekordbox:

1. **Importar pasta** (cabeçalho): navegue pelas pastas, ou cole um caminho e tecle Enter, e clique em **Importar esta pasta**. Ou clique numa pasta no menu lateral e use **Importar esta pasta** na barra da lista.
2. As subpastas entram junto. O app lê as tags (título, artista, gênero, BPM, tom) em segundo plano e mostra o andamento no topo; você pode continuar usando o app.
3. Para tirar uma pasta, use **remover** na lista "Pastas importadas". Isso só tira as faixas do app, nenhum arquivo é apagado.

Cuidado com pastas de samples ou projetos: cada arquivo de áudio vira uma faixa da coleção. Importe só as pastas de música. Faixas importadas não têm cues nem beatgrid do Rekordbox; o BPM e o tom podem ser estimados com **Analisar áudio**.

## Deck e player

- **Onda colorida por energia**, beatgrid (linhas, o compasso "1" mais forte) e cues. Clique ou arraste para navegar; passe o mouse para ver o tempo.
- **▶/⏸** toca, **⏮** volta ao início, e o tempo mostra posição / duração.
- **BPM, Tom, Gênero, Energia e LUFS** da faixa ficam à direita do título.
- **⚡ Set a partir desta faixa** abre o montador já com esta faixa como abertura.

### Mixer

- **Nivelar** (com alvo de −16 a −10 LUFS): aplica a cada faixa o ganho que a leva ao alvo, limitado a ±12 dB. Vale só para a audição no app.
- **Knob master**: arraste para cima/baixo (Shift = fino), roda do mouse ou duplo clique para voltar a 0 dB. Vai de −∞ a +6 dB. O botão 🔊 faz o mudo.
- **Medidor estéreo**: verde até −12 dB, âmbar até −3 dB, vermelho acima. **CLIP** acende e fica aceso até você clicar nele; **LIM** acende quando o limitador atua. O medidor lê o sinal antes do limitador.

## Editor de grid e cues

Abra em **Editor · hot cues, grid e tons** (lembra se ficou aberto). Em qualquer aba, **Salvar edição** grava e **Exportar XML** exporta todas as faixas editadas.

- **Hot Cues:** oito pads A–H. Pad vazio marca no playhead (opção *colar no beat*); pad marcado pula para o cue; × remove. As teclas 1–8 fazem o mesmo. Cues de memória têm coluna própria.
- **Grid:** BPM com ÷2 e ×2, primeiro beat (±10 ms), "Mover o 1" (muda onde cai o tempo 1), metrônomo, **Sugerir grid + cues do áudio** (revise antes de salvar) e **Voltar ao Rekordbox**.
- **Tons compatíveis:** roda Camelot; clique numa fatia para filtrar a lista por aquele tom.

As edições ficam em `data/edits.json`. Elas **não alteram o Rekordbox** até você importar o XML.

## Gêneros

A tela **Gêneros** lista as etiquetas de gênero do Rekordbox, com a quantidade de faixas. Informe para qual gênero cada uma deve ser agrupada (ex.: `Jersey` e `JerseyClub` → `Jersey Club`). Salva ao sair do campo.

## Identificar gêneros

Em **Ferramentas › Identificar gêneros**. Ajuda a preencher o gênero das faixas "sem gênero", o que melhora a montagem de sets.

1. **Analisar ritmo**: mede o padrão rítmico de um compasso (kick, caixa e hi-hat) e o tipo de compasso. Processa em lotes de 1500, primeiro as faixas sem gênero e depois as classificadas, que ensinam o modelo. O modelo precisa de pelo menos 30 faixas classificadas com ritmo analisado; a tela mostra o **acerto estimado** nas suas faixas, para comparar com o chute do gênero mais comum.
2. **Pesquisar na internet**: consulta iTunes e MusicBrainz por artista e título, em lotes de 150, e pode ser interrompida. Só esses dois textos saem do computador. Se o serviço pedir calma (HTTP 429/503), o app espera e tenta de novo; se continuar, para e mostra o aviso.
3. A tabela mostra cada faixa com a melhor sugestão, a **confiança** e **por quê** (hashtag, artista, pasta, ritmo, online). Ouça com o ▶ e troque o gênero na lista; **＋ Novo gênero…** cria um gênero que ainda não existe.
4. **Marcar com confiança ≥ N%** seleciona as mais seguras; **Aplicar selecionadas** grava o gênero por faixa (`data/track_genres.json`). Isso muda só o app, não o Rekordbox nem os arquivos.

Sugestão é apoio: revise antes de aplicar. Faixas importadas de pastas grandes só entram depois que a leitura das pastas termina.

## Montar set

Parâmetros:

- **Origem das faixas:** biblioteca inteira (nada marcado) ou **uma ou mais** origens marcadas: playlists, sets salvos e pastas. As faixas são somadas sem repetir. Aparecem como pastas as importadas e as que você clicou no menu lateral nesta sessão.
- **Duração**, com atalhos de 30 min a 2 h.
- **Curva de energia:** Subida, Ondas, Pico no meio ou Constante.
- **BPM** mínimo e máximo.
- **Energia** mínima e máxima (1 a 10). Só entram faixas já analisadas (**Analisar áudio**); a tela avisa quantas ficam de fora. A curva passa a escalar pelo conjunto elegível.
- **Gêneros:** chips com a quantidade de faixas elegíveis. Só aparecem gêneros que têm faixa elegível. Nenhum chip marcado = todos.
- **Incluir faixas offline** e **abrir com** a faixa selecionada.

A caixa de pool mostra quantas faixas estão elegíveis e quanto tempo de música isso dá. Se o pool não cobre a duração pedida, o set terá menos faixas.

Resultado:

- Quadros com faixas, duração, pool e **% de transições** (verde ≥ 80%, âmbar ≥ 60%, vermelho abaixo). Com um set na tela, **trocar a curva de energia remonta o set** e já mostra a nova taxa; se você mexeu na ordem ou o set é salvo, o app pergunta antes.
- Gráfico de energia (tracejado = curva alvo, azul = energia real).
- Tabela com tempo por faixa e **acumulado**. Transições problemáticas ficam em laranja.
- **Arraste ⋮⋮ para reordenar** e **×** para remover; as transições e os totais são recalculados.
- **▶** ao lado do número toca a faixa numa barra de player no rodapé: linha do tempo (clique ou arraste), **−30s/−10s/+10s/+30s** e atalhos para 25%, 50% e 75%.
- **⇄** substitui a faixa: lista as melhores alternativas para aquela posição, com o "encaixe" (transição com a anterior e a seguinte, e a curva de energia), prévia ▶ e **Usar**. Por padrão respeita os filtros do set; "buscar na biblioteca inteira" ignora os filtros.
- **💾 Salvar set** guarda o set no app; ele aparece em **Sets salvos**. Um set salvo pode ser reaberto (**Editar no montador**), renomeado, excluído ou exportado. **Outra variação** ignora a faixa de abertura e escolhe outro caminho.

Atalhos para começar um set: botão **⚡ Set a partir desta faixa** (no deck), e **⚡ Montar set com esta lista** ou **Abrir como set** (barra da tabela, ao abrir uma playlist). O primeiro monta e reordena só com as faixas da lista; o segundo abre a lista na mesma ordem para você ajustar.

## Levar o resultado para o Rekordbox

1. Gere o XML: **Exportar playlist (rekordbox.xml)** no montador, **Exportar esta lista (XML)** numa lista aberta, ou **Exportar XML** no editor (faixas editadas).
2. No Rekordbox, aponte a biblioteca XML nas preferências (em *Avançado › Banco de dados › rekordbox xml*; os nomes dos menus variam conforme a versão) e importe a playlist ou as faixas pela árvore "rekordbox xml".
3. **Faça backup da biblioteca antes**.

O app não carrega faixas nos decks do Rekordbox: depois de importar, arraste a faixa da playlist para o deck.

## Levar o resultado para o VirtualDJ

Use **VirtualDJ (.vdjfolder)** no montador, ou **VirtualDJ (.m3u8)** no montador e em qualquer lista aberta.

1. Copie o `.vdjfolder` para `%LOCALAPPDATA%\VirtualDJ\MyLists` **da conta do Windows que usa o VirtualDJ** (ex.: `C:\Users\<conta>\AppData\Local\VirtualDJ\MyLists`).
2. Feche e abra o VirtualDJ: a lista aparece em **Minhas listas**.

O `.m3u8` é a alternativa universal, mas o navegador de arquivos do VirtualDJ não lista arquivos de playlist como faixas; prefira o `.vdjfolder`. Os caminhos gravados são os dos arquivos neste computador, e a conta que roda o VirtualDJ precisa ter permissão de leitura nas pastas das músicas.

## Atalhos

| Tecla | Ação |
|---|---|
| ↑ ↓ | faixa anterior / próxima |
| Espaço | tocar / pausar |
| Enter | tocar do início |
| 1–8 | hot cues A–H |
| Shift + ↑ ↓ | volume master |
| B | mostrar / ocultar o menu lateral |
| ? | ajuda de atalhos · Esc fecha |
| duplo clique | toca a faixa |

## Análise e medições

- **Analisar áudio** calcula, para as faixas online, a energia (1–10, por ranking dentro da sua própria biblioteca), e BPM/tom estimados.
- **Medir LUFS** mede o loudness integrado e o pico de todas as faixas online, em segundo plano. Ao selecionar uma faixa sem medida, ela é medida na hora.
- Os resultados ficam em cache e só são refeitos se o arquivo mudar (LUFS) ou se você pedir.
