# UHDPaper Wallpaper Downloader

Utilitário em Python para listar, pré-visualizar, testar na área de trabalho e baixar wallpapers em resoluções HD, 2K, 4K e 8K do site [UHDPaper](https://www.uhdpaper.com/).

## Pré-requisitos

- Windows 10/11
- Python 3.10 ou superior instalado com a opção **"Add Python to PATH"** marcada ([python.org/downloads](https://www.python.org/downloads/))

## Instalação

Execute o instalador clicando duas vezes em `instalar.bat` ou via terminal:

```bat
instalar.bat
```

O script cria automaticamente o ambiente virtual em `.venv` e instala as dependências listadas em `requirements.txt` (`requests`, `beautifulsoup4` e `Pillow`).

## Como executar

Execute clicando duas vezes em `executar.bat` ou via terminal:

```bat
executar.bat
```

Caso o ambiente `.venv` ainda não exista, `executar.bat` executa `instalar.bat` automaticamente antes de iniciar o programa.

## Pré-visualização e aplicação antes de baixar

Pelo menu (`[1] Visualizar, setar e baixar wallpapers (Janela)` ou ao confirmar `Visualizar/setar antes de baixar?` nas opções de download), uma janela gráfica (`Tkinter` + `Pillow`) permite:

- **Visualizar** os wallpapers em prévia rápida ou carregar a **Prévia HD**.
- **Aplicar como Papel de Parede** diretamente no Windows (usando arquivo temporário) com escolha do ajuste da área de trabalho (`Preencher`, `Ajustar`, `Ampliar`, `Lado a lado`, `Centro`, `Estender`) antes de decidir salvar na pasta final, com botão **Restaurar Anterior** para voltar ao papel de parede e ajuste originais.
- **Selecionar** wallpapers e resoluções (`HD`, `2K`, `4K`, `8K`) para baixar individualmente (**Baixar Este**) ou em lote (**Baixar Selecionados**).
- **Atalhos de teclado**: `←` / `→` para navegar, `Espaço` para marcar/desmarcar e `Esc` para fechar.

## Setar wallpapers já baixados

Pelo menu principal (`[2] Setar wallpaper já baixado (Janela)`) ou pelo submenu de pré-visualização (`[4] Wallpapers já baixados (pasta local)`), você pode navegar pelos arquivos locais sem depender de conexão com a internet:

- **Explorar pastas locais**: lista automaticamente imagens (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.webp`) da pasta de saída e subpastas de categorias, ordenadas das mais recentes para as mais antigas.
- **Filtrar e buscar**: filtre por subpasta ou pesquise pelo nome, título ou resolução do arquivo.
- **Escolher arquivo ou pasta**: use **Escolher Arquivo...** ou **Escolher Pasta...** para selecionar imagens de qualquer local do computador.
- **Aplicar e restaurar**: escolha o ajuste da área de trabalho (`Preencher`, `Ajustar`, `Ampliar`, `Lado a lado`, `Centro`, `Estender`), aplique qualquer imagem diretamente no Windows com **Aplicar como Papel de Parede** (ou `Enter`) e use **Restaurar Anterior** para voltar ao papel de parede e ajuste originais.

## Estrutura do projeto

- `downloader.py` — Script principal com menu interativo, coleta e download de wallpapers.
- `preview_gui.py` — Janela interativa (`Tkinter` + `Pillow`) para pré-visualizar, navegar em wallpapers locais já baixados, aplicar como papel de parede do Windows e selecionar downloads.
- `create_icon.py` — Gera o ícone multi-resolução `app_icon.ico`.
- `app_icon.ico` — Ícone do aplicativo exibido no atalho, na janela e na barra de tarefas do Windows.
- `criar_atalho.bat` — Cria o atalho com ícone personalizado na Área de Trabalho do Windows.
- `requirements.txt` — Dependências Python do projeto.
- `instalar.bat` — Configura o `.venv` e instala as dependências.
- `executar.bat` — Inicia o `downloader.py` usando o Python do `.venv`.
- `.venv/` — Ambiente virtual Python isolado (criado na instalação).
- `wallpapers/` — Pasta padrão onde os wallpapers baixados são salvos.
