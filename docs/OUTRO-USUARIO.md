# Rodar em outro usuário do Windows

O app depende do Python, da pasta do projeto e da biblioteca do Rekordbox **da conta que o abre**. Para usar em outra conta do mesmo computador:

1. **Python 3.13** instalado nessa conta (python.org, marcando *Add python.exe to PATH*). Um ambiente `.venv` criado por outra conta não serve, porque aponta para o Python daquela conta.
2. **Uma cópia do projeto no perfil dessa conta**, sem `.venv` e sem `data/` (esses dois são pessoais). Se precisar passar por uma pasta compartilhada:
   ```bat
   robocopy <pasta-do-projeto> C:\Users\Public\dj-assistant /E /XD .venv data __pycache__ /XF *.pyc
   robocopy C:\Users\Public\dj-assistant %USERPROFILE%\dj-assistant /E
   ```
   Apague a pasta compartilhada depois.
3. **`instalar.bat`** (uma vez) e **`iniciar.bat`** para abrir.

## O que muda

- A biblioteca é a do **Rekordbox da conta atual** (`%APPDATA%\Pioneer\rekordbox`). Se a conta nunca usou o Rekordbox, a lista fica vazia, e o Rekordbox precisa estar instalado para a chave do banco funcionar.
- Os caminhos dos arquivos de música que o Rekordbox guarda precisam ser **legíveis** por essa conta. Pastas dentro do perfil de outro usuário não são. Um HD externo costuma servir.
- Cada cópia do projeto tem a sua própria pasta `data/` (análises, LUFS, sets). Não compartilhe a mesma pasta entre contas: elas sobrescreveriam a cópia do banco uma da outra.

- **Sem Rekordbox na conta, o app abre vazio** e funciona só com pastas importadas (botão **Importar pasta**).
- Se `instalar.bat` usar o `requirements-lock.txt` antigo, falta o `mutagen` e as tags das pastas não são lidas (os títulos viram o nome do arquivo). Baixe a versão atual.

## Duas contas ao mesmo tempo (troca rápida de usuário)

- Use portas diferentes: `iniciar.bat 8001` na segunda.
- `127.0.0.1` é compartilhado entre as sessões do mesmo computador: outra conta consegue abrir o app que ficou aberto na sua. Encerre o app antes de trocar de conta.
- **Cuidado ao confundir instâncias:** se a porta já está em uso por outra conta, o `iniciar.bat` falha e o navegador abre o app **da outra conta** (com a biblioteca dela). Confira o contador de faixas no topo e o caminho das faixas (`C:\Users\<conta>\...`). Use uma porta por conta (8000, 8001, 8002...).
