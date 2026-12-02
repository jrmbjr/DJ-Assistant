# Empacotamento (plano)

Ainda **não implementado**. Este documento registra o levantamento feito para distribuir o app a usuários finais.

## Situação atual

- Dependências: cerca de 460 MB instalados. O maior peso vem do `librosa` (`llvmlite` ~120 MB, `scipy` ~115 MB, `sklearn` ~40 MB).
- Licenças das dependências diretas: permissivas (MIT, BSD, ISC). Atenção ao **ffmpeg**: conforme o build, é LGPL ou GPL.
- Os dados são gravados em `projeto/data/`, o que falha em pastas de instalação protegidas (como *Arquivos de Programas*).
- O caminho do Rekordbox (`%APPDATA%\Pioneer\rekordbox`) é específico do Windows.
- O servidor já escuta só em `127.0.0.1`.

## Proposta

**Etapa 1: preparar o código**
1. Um módulo único de caminhos que use `%LOCALAPPDATA%\DJAssistant` e funcione também com o app congelado.
2. Um *launcher* que escolhe uma porta livre, sobe o servidor, abre a interface (navegador ou janela própria via pywebview), impede duas instâncias, grava log e chama `multiprocessing.freeze_support()`.
3. Telas de erro amigáveis: Rekordbox ausente, banco bloqueado, ffmpeg ausente.

**Etapa 2: construir**
- **PyInstaller `--onedir`** (evitar `--onefile`: abertura lenta, mais alertas de antivírus e problemas com processos paralelos). Declarar `librosa`, `numba`, `soundfile` e `sqlcipher3` explicitamente.
- Instalador **Inno Setup** por usuário (sem administrador), com atalho e desinstalador que pergunta se apaga os dados.
- Para poucos testadores, um zip portátil basta.

## Riscos

- **SmartScreen/antivírus** para programa sem assinatura: certificado de assinatura de código ou Microsoft Store.
- **Leitura do banco do Rekordbox** é um recurso não oficial e pode quebrar com atualizações. Revisar os termos de uso antes de qualquer distribuição comercial.
- **Escrita no banco** não deve fazer parte de um produto para terceiros sem backup automático. O caminho suportado é o `rekordbox.xml`.
- **Dados pessoais:** o pacote deve começar sem `data/`.
- **Tamanho:** trocar o `librosa` por implementações próprias de BPM e tom (numpy/scipy) tiraria `numba`, `llvmlite` e `sklearn`.
