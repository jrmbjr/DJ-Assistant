# DJ Assistant

Assistente **local** para organizar e preparar sets a partir da biblioteca do **Rekordbox**. Roda no seu computador, abre no navegador e **não envia nada para a internet**.

Ele lê a sua biblioteca, analisa o áudio (energia, volume em LUFS, forma de onda), ajuda a montar sets com mixagem harmônica (roda Camelot) e permite editar beatgrid e hot cues. O resultado volta para o Rekordbox por meio de um arquivo `rekordbox.xml`.

## O que faz

- **Coleção** em tabela densa (estilo Rekordbox): BPM, BPM de referência (dobro/metade), tom em Camelot colorido, gênero, tempo, LUFS, energia e cues. Busca, filtros e ordenação.
- **Navegação** pelas pastas reais do computador, playlists do Rekordbox e sets salvos, com expandir/recolher. Menu lateral recolhível.
- **Importar pastas** de música direto do disco (sem depender do Rekordbox): seletor de pastas, leitura das tags em segundo plano.
- **Identificar gêneros**: sugere o gênero das faixas sem gênero pelo ritmo do áudio, por pesquisa na internet (iTunes/MusicBrainz) e por pistas da biblioteca; você revisa e aceita.
- **Montar set com prévia**: ouça as faixas (com avanço no tempo), remova, substitua por alternativas que encaixam e limite a energia mínima/máxima.
- **Deck** com forma de onda colorida por energia, beatgrid e cues do Rekordbox; clique ou arraste na onda para navegar; play, tempo, atalhos de teclado.
- **Mixer**: knob de volume master, medidor estéreo (verde/âmbar/vermelho, pico retido, CLIP e limitador) e **nivelador** que ajusta o ganho de cada faixa para o mesmo LUFS na audição.
- **LUFS** (ITU-R BS.1770) e pico de cada faixa, medidos em lote ou sob demanda.
- **Editor de grid e cues**: pads de hot cue A–H, cues de memória, ajuste de BPM e do primeiro beat, sugestão automática de grid e cues a partir do áudio.
- **Montar set**: monta e ordena um set a partir da biblioteca inteira ou de **várias origens ao mesmo tempo** (playlists, sets salvos e pastas), ou a partir de uma faixa. Trocar a curva de energia remonta o set e mostra a nova taxa de transições. Escolha de duração, curva de energia, faixa de BPM e gêneros (só aparecem os que têm faixas elegíveis). Reordene arrastando, remova faixas, veja a qualidade das transições recalculada.
- **Sets salvos** dentro do app e **exportação** para `rekordbox.xml` e para o **VirtualDJ** (`.vdjfolder` e `.m3u8`).

## Avisos importantes

- Projeto independente. **Não é afiliado** à AlphaTheta/Pioneer DJ. *Rekordbox* é marca dos seus donos.
- O app **só lê** a biblioteca do Rekordbox: trabalha numa **cópia** do `master.db` e nunca grava no banco original. A volta para o Rekordbox é pelo `rekordbox.xml`.
- A leitura do banco usa a biblioteca [pyrekordbox](https://github.com/dylanljones/pyrekordbox), que obtém a chave do banco a partir da sua instalação do Rekordbox. Pode deixar de funcionar quando o Rekordbox for atualizado.
- **Faça backup da sua biblioteca** antes de importar qualquer `rekordbox.xml`.
- Testado no **Windows 11**, **Python 3.13** e **Rekordbox 7**. Outros sistemas não são suportados por enquanto (o caminho do banco é específico do Windows).

## Requisitos

- Windows com o **Rekordbox instalado** e usado pelo menos uma vez (precisa existir `%APPDATA%\Pioneer\rekordbox\master.db`).
- **Python 3.13**.
- **ffmpeg** (opcional): só para analisar arquivos `.m4a`/`.aac` que a biblioteca de áudio não abre. `winget install Gyan.FFmpeg`.

## Instalação

```bat
instalar.bat
```

Cria o ambiente virtual `.venv` e instala as dependências nas **versões exatas** de `requirements-lock.txt`. Manualmente:

```bat
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
```

(`requirements.txt` lista só as dependências diretas, sem versões fixas.)

## Como usar

```bat
iniciar.bat            :: abre em http://127.0.0.1:8000
iniciar.bat 8001       :: outra porta, se a 8000 estiver ocupada
```

Ou diretamente: `.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.

Primeiros passos:

1. Abra o app. A biblioteca é copiada e carregada na primeira vez.
2. Clique em **Analisar áudio** (energia) e **Medir LUFS** para enriquecer as faixas online.
3. Em **Gêneros**, agrupe as etiquetas de gênero do Rekordbox, se quiser filtrar por gênero.
4. Use **Montar set** ou selecione uma faixa e clique em **Set a partir desta faixa**.
5. Salve o set, ou exporte o XML e importe no Rekordbox. Detalhes em [docs/USO.md](docs/USO.md).

Se a biblioteca mudou no Rekordbox, feche-o e clique em **Recarregar do Rekordbox**.

## Dados e privacidade

Todos os dados gerados ficam na pasta `data/` (ignorada pelo git): cópia do banco, caches de análise e LUFS, ondas, edições, gêneros e sets salvos. **Nada disso deve ser versionado nem compartilhado**, pois descreve a sua biblioteca. O servidor escuta apenas em `127.0.0.1`.

## Estrutura

```
app/
  main.py        rotas HTTP (FastAPI)
  library.py     leitura da biblioteca e playlists (cópia somente leitura do master.db)
  folders.py     pastas importadas do disco, navegador de pastas e leitura de tags
  genre_ai.py    sugestão de gêneros (ritmo, busca online, pistas da biblioteca)
  analysis.py    energia, BPM e tom estimados
  loudness.py    LUFS e pico
  waveform.py    forma de onda e curva de energia
  gridtools.py   sugestão de grid/cues, edições e exportação rekordbox.xml
  setbuilder.py  montagem e avaliação de sets
  sets.py        sets salvos
  static/index.html   interface (arquivo único)
docs/            guias de uso, arquitetura e empacotamento
instalar.bat · iniciar.bat · requirements*.txt
```

## Documentação

- [Guia de uso](docs/USO.md): telas, atalhos, fluxo com o Rekordbox.
- [Arquitetura](docs/ARQUITETURA.md): módulos, API, dados e algoritmos.
- [Rodar em outro usuário do Windows](docs/OUTRO-USUARIO.md).
- [Empacotamento](docs/EMPACOTAMENTO.md): plano para distribuir como instalador.
- [Histórico de mudanças](CHANGELOG.md).

## Limitações conhecidas

- **Marcação em lote de cues** ainda não existe: cues são marcados faixa a faixa no editor (ou com a sugestão automática).
- BPM e tom **estimados pelo áudio** são aproximados e só são usados quando o Rekordbox não tem o valor (aparecem com `*`). Faixas com BPM do Rekordbox dobrado ou pela metade aparecem em laranja na coluna "BPM ref" quando fora de 70–200.
- Faixas **offline** (HD externo desconectado) não tocam, não têm onda e não entram no montador, a menos que você marque "incluir faixas offline".
- Criar playlists direto no `master.db` não faz parte do app (é um caminho de risco). Use o XML.
- **VirtualDJ**: o app só **exporta** playlists para ele. A leitura da biblioteca do VirtualDJ (`database.xml`: BPM, tom, cues, playlists) ainda não existe.
- Faixas importadas por pasta não têm cues nem beatgrid do Rekordbox, e a **primeira leitura** de pastas grandes (milhares de arquivos) leva alguns minutos. Pastas de samples importadas viram faixas da coleção, então importe só as pastas de música.
- **Sugestão de gêneros é apoio, não verdade**: o acerto do ritmo depende de quantas faixas você já classificou (a tela mostra o acerto estimado); gêneros parecidos no ritmo se confundem. A busca na internet acha faixas conhecidas e costuma falhar em edições de SoundCloud.
- A busca na internet envia **artista e título** das faixas pesquisadas ao iTunes e ao MusicBrainz, só quando você clica em **Pesquisar**.
- Só Windows.

## Solução de problemas

| Sintoma | O que fazer |
|---|---|
| Lista vazia ou erro ao carregar | Confirme que o Rekordbox está instalado e já gerou `%APPDATA%\Pioneer\rekordbox\master.db`. |
| Biblioteca desatualizada | Feche o Rekordbox e use **Recarregar do Rekordbox**. |
| "poucas faixas elegíveis" no montador | A mensagem mostra o funil dos filtros. Desmarque gêneros, amplie o BPM ou inclua faixas offline. |
| Porta ocupada | `iniciar.bat 8001`. |
| Sem som no primeiro clique | O navegador só libera o áudio após uma interação. Clique em play de novo. |
| `.m4a` sem análise | Instale o ffmpeg e rode **Analisar áudio** de novo. |

## Licença

Ainda não definida. Sem uma licença, o código não pode ser reutilizado por terceiros.
