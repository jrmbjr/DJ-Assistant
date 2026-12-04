# Arquitetura

Aplicação web local: **FastAPI** (Python) servindo uma interface de arquivo único (`app/static/index.html`, JavaScript puro, sem build). Tudo roda em `127.0.0.1`.

```
Rekordbox master.db ──(cópia, somente leitura)──► library.py ─┐
arquivos de áudio ──► analysis.py / loudness.py / waveform.py ├─► main.py (API) ◄──► index.html
                                                              │
data/*.json (caches, edições, sets) ◄─────────────────────────┘
```

## Módulos (`app/`)

| Módulo | Função |
|---|---|
| `main.py` | Rotas HTTP, cache em memória da lista de faixas e junção (`enrich`) com análise e LUFS. |
| `library.py` | Copia o `master.db` para `data/master_copy.db` e lê faixas, cues e playlists via `pyrekordbox`. Converte o tom para Camelot e normaliza gêneros (com ajustes do usuário em `genre_map.json`). Ignora os samples internos do Rekordbox. |
| `folders.py` | Pastas importadas (`folders.json`), navegador de pastas (`browse`) e varredura dos arquivos de áudio com leitura de tags via `mutagen`, em cache (`folder_meta.json`, por data de modificação). Gera faixas com ids `f<hash>`, sem cues. |
| `genre_ai.py` | Sugestão de gêneros. (1) `rhythm_features`: padrão de kick/caixa/hi-hat em 16 passos (bandas de 30–150 Hz, 150 Hz–2,5 kHz e 5–11 kHz sobre as batidas do `librosa`), com a "1" escolhida onde o kick é mais forte; `Model`: vizinhos mais próximos (k=7) sobre BPM dobrado/metade + padrão, com validação leave-one-out. (2) `lookup`: iTunes Search e MusicBrainz, 1 pedido/s no MusicBrainz e pausa entre faixas. (3) `suggest`: soma votos de hashtag, online, artista, pasta e ritmo. Gêneros aceitos em `track_genres.json`. |
| `analysis.py` | Energia, BPM e tom estimados (librosa) sobre um trecho de 75 s a partir dos 30 s. Roda em processos paralelos. Cache em `analysis.json`. |
| `loudness.py` | LUFS integrado (BS.1770, `pyloudnorm`) e pico de amostra, em 48 kHz. Processos paralelos e cache em `loudness.json` (revalidado pela data do arquivo). |
| `waveform.py` | Picos e curva de energia da onda (1600 pontos, 11025 Hz), com cache em `data/waves/`. |
| `gridtools.py` | Sugestão de beatgrid e cues a partir do áudio, leitura/gravação das edições (`edits.json`) e geração do `rekordbox.xml`. |
| `setbuilder.py` | Montagem dos sets (busca em feixe) e reavaliação de uma ordem escolhida à mão. |
| `sets.py` | Persistência dos sets salvos em `sets.json`. |

## API

| Método e rota | Descrição |
|---|---|
| `GET /api/tracks?reload=` | Faixas com análise e LUFS; `reload=true` recopia o banco do Rekordbox. |
| `GET /api/summary` | Totais e contagem por gênero. |
| `GET /api/playlists` | Playlists e pastas do Rekordbox, com as faixas em ordem. |
| `POST /api/analyze` · `GET /api/analyze/status` | Análise de áudio em lote e progresso. |
| `POST /api/loudness` · `GET /api/loudness-status` · `GET /api/loudness/{id}` | LUFS em lote, progresso e medição de uma faixa. |
| `GET /api/genres` · `POST /api/genres/map` | Etiquetas de gênero e mapeamento. |
| `GET /api/waveform/{id}` | Onda e energia. |
| `GET /api/rbinfo/{id}` | Beatgrid (arquivo ANLZ do Rekordbox) e cues. |
| `GET/POST /api/edits/{id}` | Edição de grid e cues (POST com `null` desfaz). |
| `GET /api/suggest/{id}` | Grid e cues sugeridos (não salva). |
| `GET /api/export.xml` | `rekordbox.xml` das faixas editadas. |
| `POST /api/setbuilder` | Monta um set (aceita `ids` para restringir a origem e `start_id` para a abertura). |
| `POST /api/setbuilder/evaluate` | Reavalia as transições de uma ordem dada. |
| `POST /api/setbuilder/export` | XML de uma playlist (nome e ids em ordem). |
| `GET/POST /api/sets` · `DELETE /api/sets/{id}` | Sets salvos. |
| `GET /api/fs?path=` | Subpastas de um caminho (sem caminho: atalhos do usuário e unidades) e quantos áudios há na pasta. |
| `GET/POST /api/folders` · `DELETE /api/folders?path=` | Pastas importadas. POST e DELETE iniciam a varredura em segundo plano. |
| `GET /api/folders/status` | Andamento da varredura (`running`, `done`, `total`). |
| `GET /api/genre-ai` | Sugestões de gênero das faixas sem gênero, com origem de cada voto e estatísticas do modelo. |
| `POST /api/genre-ai/rhythm?limit=` · `POST /api/genre-ai/online?limit=` · `POST /api/genre-ai/online/stop` · `GET /api/genre-ai/status` | Análise de ritmo e pesquisa online em segundo plano; as respostas informam `queued`, para a interface explicar quando não há nada a fazer. |
| `POST /api/genre-ai/accept` | Aplica gêneros por faixa (`items: [{id, genre}]`). |
| `POST /api/setbuilder/replace` | Melhores faixas para ocupar uma posição do set (`ids`, `index`, `curve`, `allowed`). |
| `POST /api/setbuilder/export-vdj` | Playlist para o VirtualDJ (`format`: `m3u` ou `vdjfolder`). |
| `GET /api/audio/{id}` | Áudio da faixa (com suporte a Range para busca no player). |

## Dados em `data/` (nunca versionados)

| Arquivo | Conteúdo |
|---|---|
| `master_copy.db` (+ `-wal`, `-shm`) | Cópia do banco do Rekordbox. |
| `analysis.json` | Energia e estimativas por caminho de arquivo. |
| `loudness.json` | LUFS e pico por caminho de arquivo. |
| `waves/` | Cache de formas de onda. |
| `edits.json` | Edições de grid e cues por id de faixa. |
| `genre_map.json` | Mapeamento de gêneros definido pelo usuário. |
| `sets.json` | Sets salvos. |
| `folders.json` | Pastas importadas do disco. |
| `rhythm.json` | Padrão rítmico por caminho de arquivo. |
| `online_genres.json` | Resultado das pesquisas online por caminho (inclui as não encontradas, para não repetir). |
| `track_genres.json` | Gêneros aceitos faixa a faixa (caminho em minúsculas → gênero). |
| `folder_meta.json` | Cache das tags das faixas das pastas importadas. |
| `rekordbox_export.xml` | Último XML exportado das faixas editadas. |

## Algoritmos

### Energia (1–10)
Ranking **relativo à sua biblioteca**: 40% loudness (RMS em dB), 30% brilho (centroide espectral) e 30% densidade de ataques (onset), convertidos para 1–10. Mudar a biblioteca muda as notas.

### Montador de sets
Busca em feixe (largura 10). Cada transição recebe uma nota composta:

| Critério | Peso | Regra |
|---|---|---|
| Energia | 0,35 | aproxima-se da curva alvo (subida, platô, onda, pico) |
| Tom (Camelot) | 0,30 | mesmo tom 1,0 · ±1 no mesmo modo 0,9 · relativo A↔B 0,85 · ±2 0,5 · diagonal 0,35 · choque 0 (com penalização extra) |
| BPM | 0,25 | considera dobro e metade; 8% de diferença zera a nota |
| Gênero | 0,10 | 1 se for o mesmo gênero |

O número de faixas vem da duração pedida dividida pela duração média do pool, limitado ao tamanho do pool. A qualidade exibida é a média das notas das transições. `evaluate` aplica a mesma pontuação a uma ordem definida pelo usuário.

### LUFS
Integrado com gating (BS.1770-4) em 48 kHz, mais o pico de amostra em dBFS. Em MP3 muito comprimido o pico pode passar de 0 dBFS após a decodificação.

### Nivelador e medidor (navegador)
Cadeia Web Audio: `áudio → ganho por faixa (nivelador) → master → limitador → saída`. Os medidores (analisadores L/R) leem **antes** do limitador, então vermelho e CLIP indicam o que passaria de 0 dB. O ganho do nivelador é `alvo − LUFS` da faixa, limitado a ±12 dB.

## Interface

`index.html` concentra HTML, CSS e JavaScript. O estado fica em variáveis globais (`all`, `playlists`, `savedSets`, `plSel`, `dirSel`, `curSet`, `selId`, ...), com renderização por *templates* de string. Preferências (menu recolhido, editor aberto, master, nivelador, seções abertas) ficam no `localStorage`.

## Concorrência

A página dispara várias rotas ao mesmo tempo ao abrir. `main.tracks()` e a leitura de playlists usam um lock (`_load_lock`) porque copiar e abrir o `master_copy.db` em paralelo travava o servidor. A leitura das pastas importadas roda numa thread própria (`start_scan`), que atualiza a lista de faixas sob o mesmo lock quando termina; a interface acompanha por `/api/folders/status`.

## Dívidas técnicas

- Leitura da biblioteca do VirtualDJ (`database.xml`) ainda não implementada; só há exportação.
- A varredura de pastas não tem lista de pastas ignoradas (ex.: samples), e as faixas importadas só entram na lista quando a leitura termina.
- Os pesos da combinação de fontes em `genre_ai.suggest` são heurísticos, não calibrados; o acerto do modelo de ritmo é medido na tela, mas o das outras fontes não.
- A pesquisa online depende de serviços públicos sem chave (limites de uso e disponibilidade variam).

- Todos os caminhos de dados são relativos à pasta do projeto, o que impede instalação em pasta somente leitura. Ver [EMPACOTAMENTO](EMPACOTAMENTO.md).
- A cópia do banco usa só o `master.db`; alterações ainda no arquivo `-wal` do Rekordbox aberto podem não aparecer até ele fechar.
- Não há testes automatizados no repositório. A interface foi verificada com scripts de navegador sem janela, que não foram versionados.
- BPM e tom estimados pelo áudio são uma aproximação grosseira.
