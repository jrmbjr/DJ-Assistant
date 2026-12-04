# Histórico de mudanças

## 0.3.0 — 2026-12-03

Identificação de gêneros e montador de sets mais completo.

- **Identificar gêneros** (Ferramentas): sugere o gênero das faixas "sem gênero" combinando três fontes, e mostra de onde veio cada sugestão.
  - *Ritmo do áudio*: padrão de kick, caixa e hi-hat de um compasso (16 passos), tipo de compasso e BPM, comparado por vizinhos mais próximos com as faixas já classificadas. A tela mostra o acerto estimado (validação leave-one-out) contra o chute do gênero mais comum.
  - *Internet*: iTunes Search e MusicBrainz por artista e título, em lotes, com nova tentativa em respostas 429/503. Só esses dois textos saem do computador.
  - *Pistas da biblioteca*: hashtags no título, outras faixas do mesmo artista e da mesma pasta.
  - Aceite em lote por nível de confiança, gêneros novos (**＋ Novo gênero…**) e prévia de áudio. Os gêneros aceitos ficam em `data/track_genres.json`, por faixa.
  - Os botões explicam quando não há nada a processar (ex.: pastas importadas ainda sendo lidas).
- **Montar set**:
  - ▶ em cada faixa para ouvir, com barra de player (linha do tempo, ±10 s, ±30 s, 25/50/75%).
  - ⇄ para **substituir** uma faixa: lista as melhores alternativas para a posição (nota da transição com a anterior e a seguinte), com prévia e opção de buscar na biblioteca inteira.
  - **Energia mínima/máxima** (1–10) como filtro do conjunto elegível; a curva passa a escalar pelo conjunto elegível também na reavaliação.
- **Correção**: o editor de pastas e a leitura das pastas importadas deixaram de travar a página.

## 0.2.0 — 2026-12-02

Importação de pastas, uso sem Rekordbox, exportação para o VirtualDJ e montador com várias origens.

- **Importar pastas do computador**: botão **Importar pasta** (seletor de pastas com unidades, atalhos e caminho colado) e botão **Importar esta pasta** na barra da lista. As faixas vêm das tags dos arquivos (`mutagen`); sem tag, vale o nome do arquivo. Pastas importadas ficam em `data/folders.json`, e as tags em cache em `data/folder_meta.json`.
- **Leitura em segundo plano**: a leitura das pastas importadas não trava mais o app (testado com 11 mil arquivos). O topo mostra o andamento e a lista atualiza ao terminar.
- **Menu Pastas = diretórios reais**: a árvore agora é a do computador, carregada sob demanda, e não mais derivada das faixas da biblioteca. O número ao lado é quantas faixas da coleção estão na pasta.
- **Funciona sem Rekordbox** (conta sem o banco): só as pastas importadas aparecem.
- **Exportação para o VirtualDJ**: `.m3u8` e `.vdjfolder` (com título, artista, duração e BPM) a partir do montador e de qualquer lista.
- **Montar set com várias origens**: o campo de origem virou uma lista com caixas de seleção (playlists, sets salvos e pastas); as faixas são somadas sem repetir.
- **Trocar a curva de energia remonta o set** na hora e mostra a nova taxa de transições (pergunta antes se houver edições manuais ou set salvo).
- **Correção**: carregamentos simultâneos do banco do Rekordbox (várias rotas ao mesmo tempo logo após iniciar) agora são serializados com um lock.
- `mutagen` adicionado a `requirements.txt` e `requirements-lock.txt`.

## 0.1.0 — 2026-12-01

Primeira versão documentada.

- Leitura da biblioteca do Rekordbox 7 (cópia somente leitura), com playlists, pastas de arquivos e cues.
- Tabela de faixas estilo Rekordbox: BPM, BPM de referência, tom Camelot colorido, gênero, tempo, LUFS, energia e cues.
- Menu lateral com pastas e playlists recolhíveis, sets salvos e ferramentas fixas; recolhimento do menu inteiro.
- Deck com forma de onda, beatgrid, cues, navegação por clique/arraste e play.
- Mixer: knob master, medidor estéreo com CLIP e limitador, nivelador por LUFS.
- Medição de LUFS e pico (BS.1770), sob demanda e em lote.
- Editor de grid e cues em abas (hot cues A–H, grid, tons compatíveis) e exportação `rekordbox.xml`.
- Montador de sets: origem (biblioteca, playlist ou set salvo), curva de energia, BPM, gêneros com faixas elegíveis, abertura por faixa, reordenação por arrastar, remoção e reavaliação das transições.
- Sets salvos (abrir, renomear, editar, excluir, exportar).
- Polimento de interface: barras de rolagem e controles no tema escuro, layout responsivo, avisos, estados vazios, ajuda de atalhos.
- `instalar.bat`, `iniciar.bat` e `requirements-lock.txt` para instalação reproduzível.
