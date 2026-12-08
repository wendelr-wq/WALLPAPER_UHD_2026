#!/usr/bin/env python3
"""
UHDPaper Wallpaper Downloader
Baixa wallpapers em diversas resolucoes do site https://www.uhdpaper.com/
"""

import ctypes
import os
import sys
import time
import re
import threading

from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent
APP_USER_MODEL_ID = "UHDPaper.WallpaperDownloader.1"
APP_ICON_PATH = BASE_DIR / "app_icon.ico"
_CONSOLE_ICON_HANDLES: list[int] = []


def apply_windows_console_icon(icon_path: Path = APP_ICON_PATH) -> None:
    """Define AppUserModelID, titulo e icone da janela/barra de tarefas no Windows."""
    if os.name != "nt":
        return

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass

    try:
        ctypes.windll.kernel32.SetConsoleTitleW("UHDPaper Wallpaper Downloader")
    except Exception:
        pass

    if not icon_path.exists():
        return

    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32

        kernel32.GetConsoleWindow.argtypes = []
        kernel32.GetConsoleWindow.restype = ctypes.c_void_p

        user32.LoadImageW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_wchar_p,
            ctypes.c_uint,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        user32.LoadImageW.restype = ctypes.c_void_p

        user32.SendMessageW.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_size_t,
            ctypes.c_void_p,
        ]
        user32.SendMessageW.restype = ctypes.c_ssize_t

        hwnd = kernel32.GetConsoleWindow()
        if not hwnd:
            return

        wm_seticon = 0x0080
        image_icon = 1
        lr_loadfromfile = 0x0010
        icon_small = 0
        icon_big = 1

        resolved_icon = str(icon_path.resolve())
        h_small = user32.LoadImageW(None, resolved_icon, image_icon, 16, 16, lr_loadfromfile)
        h_big = user32.LoadImageW(None, resolved_icon, image_icon, 32, 32, lr_loadfromfile)

        if h_small:
            user32.SendMessageW(hwnd, wm_seticon, icon_small, h_small)
            _CONSOLE_ICON_HANDLES.append(int(h_small))
        if h_big:
            user32.SendMessageW(hwnd, wm_seticon, icon_big, h_big)
            _CONSOLE_ICON_HANDLES.append(int(h_big))
    except Exception:
        pass

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as exc:
    print(f"Erro: dependencia ausente ({exc.name}).")
    print("Execute 'instalar.bat' para configurar o ambiente virtual (.venv)")
    print("ou instale manualmente com: pip install -r requirements.txt")
    sys.exit(1)


class UHDPaperDownloader:
    BASE_URL = "https://www.uhdpaper.com"
    IMG_CDN = "https://img.uhdpaper.com"

    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    # Categorias principais (nem todas tem pagina dedicada)
    CATEGORIES = [
        "Game", "Anime", "Movie", "Series", "Abstract", "Animals",
        "Celebrity", "Comics", "Digital Art", "Fantasy", "Nature",
        "Scenery", "Sci-Fi", "Space"
    ]

    def __init__(self, output_dir: str | Path = BASE_DIR / "wallpapers", delay: float = 1.0):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self._lock = threading.Lock()
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def _new_session(self) -> requests.Session:
        """Cria uma sessao HTTP independente com os headers padrao"""
        session = requests.Session()
        session.headers.update(self.HEADERS)
        return session

    def get_page(self, url: str) -> BeautifulSoup:
        """Faz requisicao e retorna BeautifulSoup"""
        with self._new_session() as session:
            response = session.get(url, timeout=30)
            response.raise_for_status()
            return BeautifulSoup(response.text, "html.parser")

    def extract_wallpapers_from_page(self, soup: BeautifulSoup) -> list[dict]:
        """Extrai wallpapers de uma pagina. Retorna lista de dicts."""
        wallpapers = []

        for article in soup.find_all("article"):
            # Link do wallpaper (formato novo e antigo)
            link_tag = article.find("a", href=re.compile(r"uhdpaper\.com/\d{4}/\d{2}/"))
            if not link_tag:
                continue

            href = link_tag.get("href", "")
            href = re.sub(r"\?.*", "", href)

            # Titulo
            h2 = article.find("h2")
            title = h2.get_text(strip=True) if h2 else ""

            # Badge de resolucao (ultimo <b> no article)
            badges = article.find_all("b")
            resolution = badges[-1].get_text(strip=True) if badges else ""

            # Thumbnail - contem o slug base da imagem
            img_tag = article.find("img")
            thumbnail = img_tag.get("src", "") if img_tag else ""

            wallpapers.append({
                "url": href,
                "title": title,
                "resolution": resolution,
                "thumbnail": thumbnail,
            })

        return wallpapers

    def _build_download_url(self, slug: str, version: str, fmt: str, resolution: str) -> str:
        """Constroi URL de download para uma resolucao especifica

        Formato real do site (gerado via JS na pagina):
        https://image-{version}.uhdpaper.com/wallpaper/{slug_prefix}-{res}-wallpaper-uhdpaper.com-{slug_id}@{version}@{fmt}.jpg

        O slug e dividido: prefixo descritivo + ID numerico no final
        Ex: cyberpunk-girl-skull-mask-horn-sci-fi + 907
        """
        # Separa o slug em prefixo + ID numerico (ultimo grupo de digitos)
        id_match = re.search(r'-(\d+)$', slug)
        if id_match:
            slug_prefix = slug[:id_match.start()]
            slug_id = id_match.group(1)
        else:
            slug_prefix = slug
            slug_id = ""

        wpuhd = "-wallpaper-uhdpaper.com-"
        return f"https://image-{version}.uhdpaper.com/wallpaper/{slug_prefix}-{resolution}{wpuhd}{slug_id}@{version}@{fmt}.jpg"

    def get_wallpaper_info(self, url: str) -> dict | None:
        """Extrai URLs de download de um wallpaper individual"""
        try:
            soup = self.get_page(url)

            # Procura slug@version@format em qualquer lugar da pagina
            slug_ver_fmt = None
            preview_url = ""

            # 1. Meta og:image
            og = soup.find("meta", property="og:image")
            if og and og.get("content"):
                preview_url = og["content"]
                slug_ver_fmt = self._extract_slug_ver_fmt(og["content"])

            # 2. Imagens na pagina
            img_tags = soup.find_all("img", src=re.compile(r"img\.uhdpaper\.com/wallpaper/"))
            if not preview_url and img_tags:
                preview_url = img_tags[0].get("src", "")

            if not slug_ver_fmt:
                for img in img_tags:
                    slug_ver_fmt = self._extract_slug_ver_fmt(img.get("src", ""))
                    if slug_ver_fmt:
                        break

            # 3. Links de download (IDs _8k, _4k etc)
            if not slug_ver_fmt:
                for suffix in ["8k", "4k", "2k", "hd"]:
                    a_tag = soup.find("a", id=f"_{suffix}")
                    if a_tag and a_tag.get("href"):
                        slug_ver_fmt = self._extract_slug_ver_fmt(a_tag["href"])
                        if slug_ver_fmt:
                            break

            if not slug_ver_fmt:
                return None

            title_tag = soup.find("h1") or soup.find("h2") or soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else ""

            slug, version, fmt = slug_ver_fmt
            return {
                "slug": slug,
                "version": version,
                "format": fmt,
                "title": title,
                "preview_url": preview_url,
                "refer_url": url,
                "resolutions": {
                    "HD": self._build_download_url(slug, version, fmt, "hd"),
                    "2K": self._build_download_url(slug, version, fmt, "2k"),
                    "4K": self._build_download_url(slug, version, fmt, "4k"),
                    "8K": self._build_download_url(slug, version, fmt, "8k"),
                },
            }

        except Exception as e:
            print(f"    Erro: {e}")
            return None

    def _extract_slug_ver_fmt(self, url: str) -> tuple[str, str, str] | None:
        """Extrai slug@version@format de qualquer URL do site"""
        # Remove sufixos conhecidos
        url = re.sub(r"-thumb\.jpg.*$", "", url)
        url = re.sub(r"-preview\.jpg.*$", "", url)
        url = re.sub(r"-pc-(8k|4k|2k|hd)\.jpg$", "", url)
        url = re.sub(r"\?dl$", "", url)
        url = re.sub(r"-phone-.*$", "", url)

        # Padrão: .../wallpaper/{slug}@{version}@{format}
        match = re.search(r"/wallpaper/(.+)@(\d+)@(\w)$", url)
        if match:
            return match.group(1), match.group(2), match.group(3)
        return None

    def fetch_image_bytes(self, url: str, refer_url: str | None = None) -> bytes | None:
        """Baixa os bytes de uma imagem em memoria (thread-safe)"""
        if not url:
            return None
        try:
            headers = dict(self.HEADERS)
            if refer_url:
                headers["Referer"] = refer_url
            with self._new_session() as session:
                response = session.get(url, headers=headers, timeout=60)
                response.raise_for_status()
                content_type = response.headers.get("Content-Type", "").lower()
                if "image" not in content_type:
                    return None
                return response.content
        except Exception:
            return None

    def download_image(self, url: str, filepath: Path, refer_url: str = None) -> bool:
        """Baixa uma imagem com header Referer obrigatorio"""
        try:
            headers = dict(self.HEADERS)
            if refer_url:
                headers["Referer"] = refer_url
            with self._new_session() as session:
                response = session.get(url, headers=headers, timeout=120, stream=True)
                response.raise_for_status()

                content_type = response.headers.get("Content-Type", "").lower()
                if "image" not in content_type:
                    print(f"    Erro: resposta nao e imagem ({content_type})")
                    return False

                temp_path = filepath.with_suffix(filepath.suffix + ".part")
                with open(temp_path, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                temp_path.replace(filepath)
                return True
        except Exception as e:
            if "temp_path" in locals() and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            print(f"    Erro ao baixar: {e}")
            return False

    def download_wallpaper_to_temp(
        self,
        info: dict,
        preferred_resolutions: list[str] | None,
        temp_dir: Path,
    ) -> Path | None:
        """Baixa o wallpaper para uma pasta temporaria para aplicar antes de salvar"""
        temp_dir.mkdir(parents=True, exist_ok=True)
        priority = ["8K", "4K", "2K", "HD"]
        candidates: list[str] = []

        if preferred_resolutions:
            ordered_pref = [r for r in priority if r in preferred_resolutions]
            for r in preferred_resolutions:
                if r not in ordered_pref:
                    ordered_pref.append(r)
            candidates.extend(ordered_pref)

        for res in ["4K", "2K", "HD"]:
            if res not in candidates:
                candidates.append(res)

        slug = info["slug"]
        safe_slug = re.sub(r'[^\w\-]', '_', slug[:60])
        refer_url = info.get("refer_url")
        res_map = info.get("resolutions", {})

        for res in candidates:
            url = res_map.get(res)
            if not url:
                continue
            filepath = temp_dir / f"{safe_slug}_{res}.jpg"
            if filepath.exists() and filepath.stat().st_size > 0:
                return filepath
            if self.download_image(url, filepath, refer_url) and filepath.exists() and filepath.stat().st_size > 0:
                return filepath

        return None

    def save_wallpaper(
        self,
        info: dict,
        resolutions: list[str] = None,
        output_dir: Path | None = None,
    ) -> list[Path]:
        """Salva o wallpaper nas resolucoes especificadas"""
        if resolutions is None:
            resolutions = ["HD", "4K", "8K"]

        target_dir = Path(output_dir) if output_dir is not None else self.output_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        slug = info["slug"]
        safe_slug = re.sub(r'[^\w\-]', '_', slug[:60])
        refer_url = info.get("refer_url")
        saved_paths: list[Path] = []

        for res in resolutions:
            if res not in info["resolutions"]:
                continue

            url = info["resolutions"][res]
            filename = f"{safe_slug}_{res}.jpg"
            filepath = target_dir / filename

            if filepath.exists():
                print(f"    [EXISTS] {filename}")
                saved_paths.append(filepath)
                continue

            size = res
            print(f"    [{size}] {filename}")
            if self.download_image(url, filepath, refer_url):
                filesize = filepath.stat().st_size
                print(f"    [OK] {filesize / 1024 / 1024:.1f} MB")
                saved_paths.append(filepath)
            else:
                print(f"    [FAIL]")
            time.sleep(self.delay)

        return saved_paths

    def collect_all_wallpapers(self, max_pages: int = 20) -> list[dict]:
        """Coleta wallpapers da pagina principal (todas as paginas)"""
        all_wallpapers = []
        page = 1
        url = self.BASE_URL

        while page <= max_pages:
            print(f"  Pagina {page}...")
            try:
                soup = self.get_page(url)
                wallpapers = self.extract_wallpapers_from_page(soup)

                if not wallpapers:
                    if page == 1:
                        pass
                    else:
                        break

                print(f"    Encontrados {len(wallpapers)} wallpapers")
                all_wallpapers.extend(wallpapers)

                # Busca link da proxima pagina (paginacao antiga do Blogger)
                pager = soup.find("a", class_="blog-pager-older-link")
                if not pager or not pager.get("href"):
                    break

                url = pager["href"]
                page += 1
                time.sleep(self.delay)
            except Exception as e:
                print(f"    Erro: {e}")
                break

        return all_wallpapers

    def list_wallpapers(self, limit: int = 10):
        """Lista wallpapers disponiveis"""
        print("\nColetando wallpapers da pagina principal...")
        wallpapers = self.collect_all_wallpapers(max_pages=3)

        if not wallpapers:
            print("Nenhum wallpaper encontrado.")
            return

        print(f"\nTotal encontrado: {len(wallpapers)}")

        for i, wp in enumerate(wallpapers[:limit], 1):
            print(f"\n[{i}] {wp['title']} ({wp['resolution']})")
            print(f"    {wp['url']}")

    def download_all(self, resolutions: list[str] = None, limit: int = None):
        """Baixa todos os wallpapers da pagina principal"""
        print("\nColetando wallpapers...")
        wallpapers = self.collect_all_wallpapers(max_pages=20)

        if not wallpapers:
            print("Nenhum wallpaper encontrado.")
            return

        print(f"\nTotal encontrado: {len(wallpapers)}")

        if limit:
            wallpapers = wallpapers[:limit]
            print(f"Limitando a {limit}")

        downloaded = 0
        for i, wp in enumerate(wallpapers, 1):
            print(f"\n[{i}/{len(wallpapers)}] {wp['title']}")

            info = self.get_wallpaper_info(wp["url"])
            if info:
                self.save_wallpaper(info, resolutions)
                downloaded += 1
            else:
                print("    Nao foi possivel extrair URLs")
            time.sleep(self.delay)

        print(f"\nDownload concluido! {downloaded} wallpapers baixados.")
        print(f"Arquivos em: {self.output_dir}")

    def collect_category_wallpapers(self, category: str, max_pages: int = 5) -> list[dict]:
        """Coleta wallpapers de uma categoria com paginacao e fallback"""
        cat_url = f"{self.BASE_URL}/search/label/{category}"
        print(f"\nCategoria: {category}")
        print(f"URL: {cat_url}")
        print("Coletando wallpapers...")

        wallpapers: list[dict] = []
        page = 1
        url = cat_url

        while page <= max_pages:
            try:
                soup = self.get_page(url)
                page_items = self.extract_wallpapers_from_page(soup)
                if not page_items:
                    break
                wallpapers.extend(page_items)

                pager = soup.find("a", class_="blog-pager-older-link")
                if not pager or not pager.get("href"):
                    break
                url = pager["href"]
                page += 1
                time.sleep(self.delay)
            except Exception as e:
                print(f"Erro ao acessar categoria: {e}")
                break

        if not wallpapers:
            print("Categoria indisponivel, coletando da pagina principal...")
            wallpapers = self.collect_all_wallpapers(max_pages=max_pages)

        return wallpapers

    def download_category(self, category: str, resolutions: list[str] = None, limit: int = None):
        """Baixa wallpapers de uma categoria especifica"""
        wallpapers = self.collect_category_wallpapers(category, max_pages=5)

        if not wallpapers:
            print("Nenhum wallpaper encontrado.")
            return

        print(f"\nEncontrados {len(wallpapers)} wallpapers")

        if limit:
            wallpapers = wallpapers[:limit]

        cat_dir = self.output_dir / category.replace(" ", "_")
        cat_dir.mkdir(parents=True, exist_ok=True)

        downloaded = 0
        for i, wp in enumerate(wallpapers, 1):
            print(f"\n[{i}/{len(wallpapers)}] {wp['title']}")
            info = self.get_wallpaper_info(wp["url"])
            if info:
                self.save_wallpaper(info, resolutions, output_dir=cat_dir)
                downloaded += 1
            else:
                print("    Nao foi possivel extrair URLs")
            time.sleep(self.delay)

        print(f"\nDownload concluido! {downloaded} wallpapers baixados.")
        print(f"Arquivos em: {cat_dir}")

    def download_single(self, url: str, resolutions: list[str] = None):
        """Baixa um unico wallpaper"""
        url = re.sub(r"\?.*", "", url)
        print(f"URL: {url}")

        info = self.get_wallpaper_info(url)
        if info:
            print(f"Slug: {info['slug']}")
            print(f"Resolucoes: {list(info['resolutions'].keys())}")
            self.save_wallpaper(info, resolutions)
        else:
            print("Nao foi possivel extrair informacoes")


def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def print_banner():
    print("""
╔══════════════════════════════════════════════╗
║       UHDPaper Wallpaper Downloader          ║
║     Baixe wallpapers em 8K, 4K e HD          ║
╚══════════════════════════════════════════════╝
""")


def get_resolutions():
    """Pergunta ao usuario quais resolucoes baixar"""
    print("\nResolucoes disponiveis:")
    print("  [1] HD (1920x1080)")
    print("  [2] 2K (2560x1440)")
    print("  [3] 4K (3840x2160)")
    print("  [4] 8K (7680x4320)")
    print("  [5] Todas")
    choice = input("\nEscolha (1-5): ").strip()

    if choice == "1":
        return ["HD"]
    elif choice == "2":
        return ["2K"]
    elif choice == "3":
        return ["4K"]
    elif choice == "4":
        return ["8K"]
    else:
        return ["HD", "2K", "4K", "8K"]


def get_limit():
    """Pergunta o limite de wallpapers"""
    val = input("\nQuantos wallpapers? (0 = todos): ").strip()
    try:
        n = int(val)
        return n if n > 0 else None
    except ValueError:
        return None


def ask_preview_before_download() -> bool:
    """Pergunta se o usuario deseja visualizar e setar antes de baixar"""
    choice = input("\nVisualizar/setar antes de baixar? (S/n): ").strip().lower()
    return choice not in {"n", "nao", "não"}


def open_preview_flow(
    downloader: UHDPaperDownloader,
    wallpapers: list[dict],
    target_dir: Path,
    default_resolutions: list[str] | None = None,
):
    """Abre a janela interativa de pre-visualizacao e selecao"""
    if not wallpapers:
        print("\nNenhum wallpaper encontrado para visualizar.")
        return

    try:
        from preview_gui import open_preview_window
    except ImportError as exc:
        print(f"\nErro ao carregar interface grafica ({exc}).")
        print("Execute 'instalar.bat' para instalar as dependencias necessarias (Pillow).")
        return

    print(f"\nAbrindo janela de pre-visualizacao ({len(wallpapers)} wallpapers)...")
    summary = open_preview_window(
        downloader=downloader,
        wallpapers=wallpapers,
        output_dir=target_dir,
        default_resolutions=default_resolutions,
    )
    print(f"\nPre-visualizacao encerrada. Arquivos baixados nesta sessao: {summary.get('downloaded_count', 0)}")


def open_local_wallpaper_flow(output_dir: str | Path):
    """Abre a janela interativa para navegar e aplicar wallpapers ja baixados."""
    try:
        from preview_gui import open_local_wallpaper_window
    except ImportError as exc:
        print(f"\nErro ao carregar interface grafica ({exc}).")
        print("Execute 'instalar.bat' para instalar as dependencias necessarias (Pillow).")
        return

    target_dir = Path(output_dir)
    print(f"\nAbrindo janela de wallpapers baixados em: {target_dir}")
    summary = open_local_wallpaper_window(initial_dir=target_dir)
    if summary.get("wallpaper_applied") and summary.get("applied_path"):
        print(f"\nPapel de parede aplicado: {summary['applied_path']}")
    else:
        print("\nVisualizacao de wallpapers baixados encerrada.")


def run_preview_menu(downloader: UHDPaperDownloader, output_dir: str):
    """Submenu para escolher a fonte dos wallpapers para pre-visualizacao"""
    print("\n  Origem para pre-visualizacao:")
    print("  [1] Pagina principal")
    print("  [2] Por categoria")
    print("  [3] Por URL especifica")
    print("  [4] Wallpapers ja baixados (pasta local)")
    print("  [0] Voltar")

    sub = input("\n  Escolha: ").strip()
    if sub == "0" or not sub:
        return

    if sub == "1":
        limit = get_limit()
        max_pages = 3 if (limit and limit <= 30) else 5
        print("\nColetando wallpapers da pagina principal...")
        wallpapers = downloader.collect_all_wallpapers(max_pages=max_pages)
        if limit:
            wallpapers = wallpapers[:limit]
        open_preview_flow(downloader, wallpapers, Path(output_dir), ["4K"])

    elif sub == "2":
        print(f"\n  Categorias: {', '.join(UHDPaperDownloader.CATEGORIES)}")
        cat = input("  Digite a categoria: ").strip()
        if not cat:
            return
        limit = get_limit()
        wallpapers = downloader.collect_category_wallpapers(cat, max_pages=5)
        if limit:
            wallpapers = wallpapers[:limit]
        cat_dir = Path(output_dir) / cat.replace(" ", "_")
        open_preview_flow(downloader, wallpapers, cat_dir, ["4K"])

    elif sub == "3":
        url = input("\n  Cole a URL do wallpaper: ").strip()
        if not url:
            return
        clean_url = re.sub(r"\?.*", "", url)
        print("Buscando informacoes do wallpaper...")
        info = downloader.get_wallpaper_info(clean_url)
        if not info:
            print("Nao foi possivel extrair informacoes da URL.")
            return
        items = [{
            "url": clean_url,
            "title": info.get("title") or info["slug"],
            "resolution": "",
            "thumbnail": info.get("preview_url", ""),
            "_info": info,
        }]
        open_preview_flow(downloader, items, Path(output_dir), ["4K"])

    elif sub == "4":
        open_local_wallpaper_flow(output_dir)


def main():
    apply_windows_console_icon()
    downloader = None
    output_dir = str(BASE_DIR / "wallpapers")

    while True:
        clear_screen()
        print_banner()
        print(f"  Pasta de saida: {output_dir}\n")
        print("  [1] Visualizar, setar e baixar wallpapers (Janela)")
        print("  [2] Setar wallpaper ja baixado (Janela)")
        print("  [3] Listar wallpapers disponiveis")
        print("  [4] Baixar da pagina principal")
        print("  [5] Baixar por categoria")
        print("  [6] Baixar wallpaper por URL")
        print("  [7] Configurar pasta de saida")
        print("  [0] Sair")
        print()

        opcao = input("  Escolha: ").strip()

        if opcao == "0":
            print("\n  Tchau!")
            break

        elif opcao == "7":
            nova = input("\n  Nova pasta de saida: ").strip()
            if nova:
                output_dir = nova
                downloader = None

        elif opcao == "1":
            if downloader is None:
                downloader = UHDPaperDownloader(output_dir=output_dir)
            run_preview_menu(downloader, output_dir)
            input("\n  Pressione Enter para continuar...")

        elif opcao == "2":
            open_local_wallpaper_flow(output_dir)
            input("\n  Pressione Enter para continuar...")

        elif opcao == "3":
            if downloader is None:
                downloader = UHDPaperDownloader(output_dir=output_dir)
            limit = get_limit()
            downloader.list_wallpapers(limit=limit or 10)
            input("\n  Pressione Enter para continuar...")

        elif opcao == "4":
            if downloader is None:
                downloader = UHDPaperDownloader(output_dir=output_dir)
            resolutions = get_resolutions()
            limit = get_limit()
            if ask_preview_before_download():
                max_pages = 3 if (limit and limit <= 30) else 5
                print("\nColetando wallpapers...")
                wallpapers = downloader.collect_all_wallpapers(max_pages=max_pages)
                if limit:
                    wallpapers = wallpapers[:limit]
                open_preview_flow(downloader, wallpapers, Path(output_dir), resolutions)
            else:
                downloader.download_all(resolutions, limit)
            input("\n  Pressione Enter para continuar...")

        elif opcao == "5":
            print(f"\n  Categorias: {', '.join(UHDPaperDownloader.CATEGORIES)}")
            cat = input("  Digite a categoria: ").strip()
            if not cat:
                continue
            if downloader is None:
                downloader = UHDPaperDownloader(output_dir=output_dir)
            resolutions = get_resolutions()
            limit = get_limit()
            if ask_preview_before_download():
                wallpapers = downloader.collect_category_wallpapers(cat, max_pages=5)
                if limit:
                    wallpapers = wallpapers[:limit]
                cat_dir = Path(output_dir) / cat.replace(" ", "_")
                open_preview_flow(downloader, wallpapers, cat_dir, resolutions)
            else:
                downloader.download_category(cat, resolutions, limit)
            input("\n  Pressione Enter para continuar...")

        elif opcao == "6":
            url = input("\n  Cole a URL do wallpaper: ").strip()
            if not url:
                continue
            if downloader is None:
                downloader = UHDPaperDownloader(output_dir=output_dir)
            resolutions = get_resolutions()
            if ask_preview_before_download():
                clean_url = re.sub(r"\?.*", "", url)
                print("Buscando informacoes do wallpaper...")
                info = downloader.get_wallpaper_info(clean_url)
                if info:
                    items = [{
                        "url": clean_url,
                        "title": info.get("title") or info["slug"],
                        "resolution": "",
                        "thumbnail": info.get("preview_url", ""),
                        "_info": info,
                    }]
                    open_preview_flow(downloader, items, Path(output_dir), resolutions)
                else:
                    print("Nao foi possivel extrair informacoes")
            else:
                downloader.download_single(url, resolutions)
            input("\n  Pressione Enter para continuar...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n  Operacao cancelada pelo usuario.")
