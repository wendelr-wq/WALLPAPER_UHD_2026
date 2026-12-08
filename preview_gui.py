#!/usr/bin/env python3
"""
Janela interativa de pre-visualizacao, aplicacao de papel de parede no Windows
e selecao para download do UHDPaper Wallpaper Downloader.
"""

from __future__ import annotations

import ctypes
import io
import os
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from PIL import Image, ImageTk

SPI_SETDESKWALLPAPER = 0x0014
SPI_GETDESKWALLPAPER = 0x0073
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02

APP_USER_MODEL_ID = "UHDPaper.WallpaperDownloader.1"
APP_ICON_PATH = Path(__file__).resolve().parent / "app_icon.ico"

_SUPPORTED_WALLPAPER_FORMATS = {"JPEG", "PNG", "BMP"}


def set_windows_app_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Define o AppUserModelID no Windows antes de criar a janela Tkinter."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def get_current_windows_wallpaper() -> str | None:
    """Retorna o caminho atual do papel de parede do Windows, se disponivel."""
    if os.name != "nt":
        return None
    try:
        buf = ctypes.create_unicode_buffer(512)
        ok = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETDESKWALLPAPER,
            len(buf),
            buf,
            0,
        )
        if ok and buf.value:
            return buf.value
    except Exception:
        return None
    return None


def ensure_windows_compatible_image(image_path: Path, temp_dir: Path) -> Path:
    """Garante formato JPEG/PNG/BMP para a API de papel de parede do Windows."""
    with Image.open(image_path) as img:
        if img.format in _SUPPORTED_WALLPAPER_FORMATS:
            return image_path
        temp_dir.mkdir(parents=True, exist_ok=True)
        converted_path = temp_dir / f"{image_path.stem}_converted.jpg"
        rgb_img = img.convert("RGB")
        rgb_img.save(converted_path, format="JPEG", quality=95)
        return converted_path


def set_windows_wallpaper(image_path: Path, temp_dir: Path | None = None) -> bool:
    """Aplica uma imagem local como papel de parede da area de trabalho no Windows."""
    if os.name != "nt":
        return False

    target = Path(image_path)
    if not target.exists() or not target.is_file():
        return False

    try:
        if temp_dir is not None:
            target = ensure_windows_compatible_image(target, Path(temp_dir))
        abs_path = str(target.resolve())
        result = ctypes.windll.user32.SystemParametersInfoW(
            SPI_SETDESKWALLPAPER,
            0,
            abs_path,
            SPIF_UPDATEINIFILE | SPIF_SENDCHANGE,
        )
        return bool(result)
    except Exception:
        return False


class WallpaperPreviewApp:
    """Interface Tkinter + Pillow para pre-visualizar, aplicar e baixar wallpapers."""

    BG = "#18181b"
    SURFACE = "#27272a"
    BORDER = "#3f3f46"
    FG = "#f4f4f5"
    MUTED = "#a1a1aa"
    ACCENT = "#2563eb"
    ACCENT_HOVER = "#1d4ed8"
    SUCCESS = "#16a34a"
    WARNING = "#d97706"

    def __init__(
        self,
        downloader,
        wallpapers: list[dict],
        output_dir: str | Path,
        default_resolutions: list[str] | None = None,
    ):
        self.downloader = downloader
        self.wallpapers = list(wallpapers)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.index = 0
        self.selected_indices: set[int] = set()
        self._image_cache: dict[tuple[int, bool], Image.Image] = {}
        self._info_cache: dict[int, dict] = {}
        for idx, wp in enumerate(self.wallpapers):
            if "_info" in wp and isinstance(wp["_info"], dict):
                self._info_cache[idx] = wp["_info"]

        self._temp_dir = Path(tempfile.gettempdir()) / "uhdpaper_preview"
        self._original_wallpaper = get_current_windows_wallpaper()
        self._wallpaper_changed = False
        self._downloaded_count = 0

        self._load_token = 0
        self._closed = False
        self._busy = False
        self._current_image: Image.Image | None = None
        self._current_photo: ImageTk.PhotoImage | None = None
        self._window_icon_photo: ImageTk.PhotoImage | None = None
        self._resize_after_id: str | None = None

        set_windows_app_id()
        self.root = tk.Tk()
        self.root.title("UHDPaper - Pre-visualizar, Setar e Baixar")
        self.root.geometry("1060x740")
        self.root.minsize(860, 620)
        self.root.configure(bg=self.BG)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._apply_window_icon()

        default_set = set(default_resolutions or ["4K"])
        self._res_vars: dict[str, tk.BooleanVar] = {
            res: tk.BooleanVar(value=(res in default_set))
            for res in ("HD", "2K", "4K", "8K")
        }

        self._build_ui()
        self._bind_shortcuts()

        if self.wallpapers:
            self._load_current_wallpaper(hd=False)
        else:
            self._set_status("Nenhum wallpaper carregado.")

    def _apply_window_icon(self):
        """Aplica o icone da aplicacao na janela e na barra de tarefas."""
        if not APP_ICON_PATH.exists():
            return
        try:
            with Image.open(APP_ICON_PATH) as icon_img:
                self._window_icon_photo = ImageTk.PhotoImage(icon_img.convert("RGBA"))
            self.root.iconphoto(True, self._window_icon_photo)
        except Exception:
            pass
        if os.name == "nt":
            try:
                self.root.iconbitmap(default=str(APP_ICON_PATH))
            except Exception:
                pass

    def _build_ui(self):
        # Cabecalho
        header = tk.Frame(self.root, bg=self.SURFACE, padx=14, pady=10)
        header.pack(fill=tk.X)

        left_header = tk.Frame(header, bg=self.SURFACE)
        left_header.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.title_label = tk.Label(
            left_header,
            text="",
            bg=self.SURFACE,
            fg=self.FG,
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        )
        self.title_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.badge_label = tk.Label(
            header,
            text="",
            bg=self.BORDER,
            fg=self.FG,
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=3,
        )
        self.badge_label.pack(side=tk.LEFT, padx=(8, 4))

        self.selected_badge_label = tk.Label(
            header,
            text="",
            bg=self.SURFACE,
            fg="#4ade80",
            font=("Segoe UI", 9, "bold"),
            padx=6,
        )
        self.selected_badge_label.pack(side=tk.LEFT, padx=(4, 8))

        self.status_label = tk.Label(
            header,
            text="Pronto",
            bg=self.SURFACE,
            fg=self.MUTED,
            font=("Segoe UI", 9),
            anchor="e",
        )
        self.status_label.pack(side=tk.RIGHT)

        # Area central de pre-visualizacao
        canvas_frame = tk.Frame(self.root, bg=self.BG, padx=12, pady=10)
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            canvas_frame,
            bg="#09090b",
            highlightthickness=1,
            highlightbackground=self.BORDER,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", self._on_canvas_resize)

        # Painel de controles inferior
        controls = tk.Frame(self.root, bg=self.SURFACE, padx=14, pady=10)
        controls.pack(fill=tk.X)

        # Linha 1: Navegacao e selecao
        row1 = tk.Frame(controls, bg=self.SURFACE)
        row1.pack(fill=tk.X, pady=(0, 8))

        self.btn_prev = tk.Button(
            row1,
            text="◀ Anterior",
            command=self.prev_wallpaper,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_prev.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_next = tk.Button(
            row1,
            text="Próximo ▶",
            command=self.next_wallpaper,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_next.pack(side=tk.LEFT, padx=(0, 12))

        self.btn_toggle_select = tk.Button(
            row1,
            text="☐ Selecionar para baixar",
            command=self.toggle_select,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_toggle_select.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_hd_preview = tk.Button(
            row1,
            text="Prévia HD",
            command=self.load_hd_preview,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=10,
            pady=5,
            cursor="hand2",
        )
        self.btn_hd_preview.pack(side=tk.LEFT, padx=(0, 8))

        if len(self.wallpapers) > 1:
            self.btn_select_all = tk.Button(
                row1,
                text="Selecionar todos",
                command=self.select_all,
                bg=self.BORDER,
                fg=self.FG,
                activebackground="#52525b",
                activeforeground=self.FG,
                relief=tk.FLAT,
                padx=10,
                pady=5,
                cursor="hand2",
            )
            self.btn_select_all.pack(side=tk.LEFT, padx=(0, 6))

            self.btn_clear_select = tk.Button(
                row1,
                text="Limpar seleção",
                command=self.clear_selection,
                bg=self.BORDER,
                fg=self.FG,
                activebackground="#52525b",
                activeforeground=self.FG,
                relief=tk.FLAT,
                padx=10,
                pady=5,
                cursor="hand2",
            )
            self.btn_clear_select.pack(side=tk.LEFT, padx=(0, 8))

        self.selection_count_label = tk.Label(
            row1,
            text="",
            bg=self.SURFACE,
            fg=self.MUTED,
            font=("Segoe UI", 9, "bold"),
        )
        self.selection_count_label.pack(side=tk.RIGHT)

        # Linha 2: Resolucoes e acoes
        row2 = tk.Frame(controls, bg=self.SURFACE)
        row2.pack(fill=tk.X)

        res_label = tk.Label(
            row2,
            text="Resoluções:",
            bg=self.SURFACE,
            fg=self.MUTED,
            font=("Segoe UI", 9),
        )
        res_label.pack(side=tk.LEFT, padx=(0, 6))

        for res in ("HD", "2K", "4K", "8K"):
            cb = tk.Checkbutton(
                row2,
                text=res,
                variable=self._res_vars[res],
                bg=self.SURFACE,
                fg=self.FG,
                selectcolor=self.BG,
                activebackground=self.SURFACE,
                activeforeground=self.FG,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            cb.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_close = tk.Button(
            row2,
            text="Fechar",
            command=self.close,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=12,
            pady=5,
            cursor="hand2",
        )
        self.btn_close.pack(side=tk.RIGHT, padx=(6, 0))

        self.btn_download_selected = tk.Button(
            row2,
            text="Baixar Selecionados (0)",
            command=self.download_selected,
            bg=self.SUCCESS,
            fg="#ffffff",
            activebackground="#15803d",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.btn_download_selected.pack(side=tk.RIGHT, padx=(6, 0))

        self.btn_download_current = tk.Button(
            row2,
            text="Baixar Este",
            command=self.download_current,
            bg=self.ACCENT,
            fg="#ffffff",
            activebackground=self.ACCENT_HOVER,
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.btn_download_current.pack(side=tk.RIGHT, padx=(6, 0))

        self.btn_restore_wallpaper = tk.Button(
            row2,
            text="Restaurar Anterior",
            command=self.restore_previous_wallpaper,
            bg=self.BORDER,
            fg=self.FG,
            activebackground="#52525b",
            activeforeground=self.FG,
            relief=tk.FLAT,
            padx=10,
            pady=5,
            state=tk.DISABLED,
            cursor="hand2",
        )
        self.btn_restore_wallpaper.pack(side=tk.RIGHT, padx=(6, 0))

        self.btn_apply_wallpaper = tk.Button(
            row2,
            text="Aplicar como Papel de Parede",
            command=self.apply_current_wallpaper,
            bg=self.WARNING,
            fg="#ffffff",
            activebackground="#b45309",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.btn_apply_wallpaper.pack(side=tk.RIGHT, padx=(12, 0))

        self._refresh_header_and_controls()

    def _bind_shortcuts(self):
        self.root.bind("<Left>", lambda _e: self.prev_wallpaper())
        self.root.bind("<Right>", lambda _e: self.next_wallpaper())
        self.root.bind("<space>", lambda _e: self.toggle_select())
        self.root.bind("<Escape>", lambda _e: self.close())

    def get_checked_resolutions(self) -> list[str]:
        """Retorna a lista de resolucoes marcadas na interface."""
        return [res for res, var in self._res_vars.items() if var.get()]

    def _set_status(self, message: str):
        if self._closed:
            return
        self.status_label.config(text=message)

    def _set_busy(self, busy: bool):
        self._busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        for btn in (
            self.btn_apply_wallpaper,
            self.btn_download_current,
            self.btn_download_selected,
            self.btn_hd_preview,
        ):
            btn.config(state=state)
        if not busy:
            self._update_restore_button_state()
            self._refresh_header_and_controls()

    def _update_restore_button_state(self):
        can_restore = (
            not self._busy
            and self._wallpaper_changed
            and bool(self._original_wallpaper)
            and Path(self._original_wallpaper).exists()
        )
        self.btn_restore_wallpaper.config(state=tk.NORMAL if can_restore else tk.DISABLED)

    def _refresh_header_and_controls(self):
        total = len(self.wallpapers)
        if total == 0:
            self.title_label.config(text="Nenhum wallpaper")
            self.badge_label.config(text="")
            self.selected_badge_label.config(text="")
            self.selection_count_label.config(text="Selecionados: 0 / 0")
            self.btn_download_selected.config(text="Baixar Selecionados (0)")
            return

        wp = self.wallpapers[self.index]
        title = wp.get("title") or wp.get("url") or f"Wallpaper {self.index + 1}"
        self.title_label.config(text=f"[{self.index + 1} / {total}] {title}")

        res_badge = wp.get("resolution") or "UHDPaper"
        self.badge_label.config(text=res_badge)

        is_selected = self.index in self.selected_indices
        if is_selected:
            self.selected_badge_label.config(text="✓ Selecionado")
            self.btn_toggle_select.config(text="☑ Selecionado para baixar", bg=self.SUCCESS)
        else:
            self.selected_badge_label.config(text="")
            self.btn_toggle_select.config(text="☐ Selecionar para baixar", bg=self.BORDER)

        sel_count = len(self.selected_indices)
        self.selection_count_label.config(text=f"Selecionados: {sel_count} / {total}")
        self.btn_download_selected.config(text=f"Baixar Selecionados ({sel_count})")

        self.btn_prev.config(state=tk.NORMAL if self.index > 0 else tk.DISABLED)
        self.btn_next.config(state=tk.NORMAL if self.index < total - 1 else tk.DISABLED)
        self._update_restore_button_state()

    def _draw_canvas_message(self, message: str):
        self.canvas.delete("all")
        w = max(self.canvas.winfo_width(), 200)
        h = max(self.canvas.winfo_height(), 200)
        self.canvas.create_text(
            w // 2,
            h // 2,
            text=message,
            fill=self.MUTED,
            font=("Segoe UI", 12),
        )

    def _render_current_image(self):
        if self._closed or self._current_image is None:
            return
        canvas_w = max(self.canvas.winfo_width() - 16, 100)
        canvas_h = max(self.canvas.winfo_height() - 16, 100)

        img_w, img_h = self._current_image.size
        if img_w <= 0 or img_h <= 0:
            return

        scale = min(canvas_w / img_w, canvas_h / img_h)
        new_w = max(1, int(img_w * scale))
        new_h = max(1, int(img_h * scale))

        resized = self._current_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
        self._current_photo = ImageTk.PhotoImage(resized)

        self.canvas.delete("all")
        self.canvas.create_image(
            self.canvas.winfo_width() // 2,
            self.canvas.winfo_height() // 2,
            image=self._current_photo,
            anchor=tk.CENTER,
        )

    def _on_canvas_resize(self, _event):
        if self._current_image is None:
            return
        if self._resize_after_id is not None:
            self.root.after_cancel(self._resize_after_id)
        self._resize_after_id = self.root.after(60, self._render_current_image)

    def _get_or_fetch_info(self, idx: int) -> dict | None:
        if idx in self._info_cache:
            return self._info_cache[idx]
        wp = self.wallpapers[idx]
        info = self.downloader.get_wallpaper_info(wp["url"])
        if info:
            self._info_cache[idx] = info
        return info

    def _load_current_wallpaper(self, hd: bool = False):
        if not self.wallpapers or self._closed:
            return

        idx = self.index
        self._load_token += 1
        token = self._load_token
        self._refresh_header_and_controls()

        cached = self._image_cache.get((idx, hd))
        if cached is not None:
            self._current_image = cached
            self._render_current_image()
            self._set_status("Prévia HD carregada" if hd else "Prévia carregada")
            return

        if not hd:
            cached_hd = self._image_cache.get((idx, True))
            if cached_hd is not None:
                self._current_image = cached_hd
                self._render_current_image()
                self._set_status("Prévia HD carregada")
                return

        self._current_image = None
        self._draw_canvas_message("Carregando prévia HD..." if hd else "Carregando prévia...")
        self._set_status("Carregando prévia...")

        def worker():
            wp = self.wallpapers[idx]
            image_bytes = None
            info = self._info_cache.get(idx)

            if hd:
                info = self._get_or_fetch_info(idx)
                if info:
                    hd_url = info.get("resolutions", {}).get("HD") or info.get("preview_url")
                    image_bytes = self.downloader.fetch_image_bytes(hd_url, refer_url=info.get("refer_url"))
            else:
                thumb_url = wp.get("thumbnail", "")
                if thumb_url:
                    image_bytes = self.downloader.fetch_image_bytes(thumb_url, refer_url=wp.get("url"))
                if image_bytes is None:
                    info = self._get_or_fetch_info(idx)
                    if info:
                        fallback_url = info.get("preview_url") or info.get("resolutions", {}).get("HD")
                        image_bytes = self.downloader.fetch_image_bytes(
                            fallback_url,
                            refer_url=info.get("refer_url"),
                        )

            loaded_img = None
            error_msg = "Não foi possível carregar a prévia."
            if image_bytes:
                try:
                    with Image.open(io.BytesIO(image_bytes)) as raw_img:
                        loaded_img = raw_img.convert("RGB")
                except Exception:
                    loaded_img = None

            def finish():
                if self._closed or token != self._load_token:
                    return
                if loaded_img is not None:
                    self._image_cache[(idx, hd)] = loaded_img
                    self._current_image = loaded_img
                    self._render_current_image()
                    self._set_status("Prévia HD carregada" if hd else "Prévia carregada")
                else:
                    self._draw_canvas_message(error_msg)
                    self._set_status("Falha ao carregar prévia")

            if not self._closed:
                self.root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def prev_wallpaper(self):
        if self.index > 0:
            self.index -= 1
            self._load_current_wallpaper(hd=False)

    def next_wallpaper(self):
        if self.index < len(self.wallpapers) - 1:
            self.index += 1
            self._load_current_wallpaper(hd=False)

    def load_hd_preview(self):
        if not self.wallpapers or self._busy:
            return
        self._load_current_wallpaper(hd=True)

    def toggle_select(self):
        if not self.wallpapers:
            return
        if self.index in self.selected_indices:
            self.selected_indices.remove(self.index)
        else:
            self.selected_indices.add(self.index)
        self._refresh_header_and_controls()

    def select_all(self):
        self.selected_indices = set(range(len(self.wallpapers)))
        self._refresh_header_and_controls()

    def clear_selection(self):
        self.selected_indices.clear()
        self._refresh_header_and_controls()

    def apply_current_wallpaper(self):
        if not self.wallpapers or self._busy:
            return
        if os.name != "nt":
            messagebox.showwarning("Aviso", "Aplicar papel de parede só é suportado no Windows.")
            return

        idx = self.index
        resolutions = self.get_checked_resolutions()
        self._set_busy(True)
        self._set_status("Baixando imagem temporária para aplicar...")

        def worker():
            info = self._get_or_fetch_info(idx)
            applied = False
            error_msg = "Não foi possível obter as URLs do wallpaper."
            if info:
                temp_file = self.downloader.download_wallpaper_to_temp(
                    info,
                    preferred_resolutions=resolutions or ["4K"],
                    temp_dir=self._temp_dir,
                )
                if temp_file:
                    applied = set_windows_wallpaper(temp_file, temp_dir=self._temp_dir)
                    if not applied:
                        error_msg = "Falha ao aplicar o papel de parede no Windows."
                else:
                    error_msg = "Não foi possível baixar a imagem temporária."

            def finish():
                if self._closed:
                    return
                self._set_busy(False)
                if applied:
                    self._wallpaper_changed = True
                    self._update_restore_button_state()
                    self._set_status("Papel de parede aplicado! (Ainda não salvo na pasta final)")
                else:
                    self._set_status("Erro ao aplicar papel de parede")
                    messagebox.showerror("Erro", error_msg)

            if not self._closed:
                self.root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def restore_previous_wallpaper(self):
        if self._busy or not self._original_wallpaper:
            return
        ok = set_windows_wallpaper(Path(self._original_wallpaper))
        if ok:
            self._wallpaper_changed = False
            self._update_restore_button_state()
            self._set_status("Papel de parede anterior restaurado.")
        else:
            messagebox.showerror("Erro", "Não foi possível restaurar o papel de parede anterior.")

    def _download_indices(self, indices: list[int]):
        if not indices or self._busy:
            return
        resolutions = self.get_checked_resolutions()
        if not resolutions:
            messagebox.showwarning("Atenção", "Selecione pelo menos uma resolução para baixar.")
            return

        self._set_busy(True)
        total = len(indices)

        def worker():
            ok_count = 0
            for pos, idx in enumerate(indices, 1):
                if self._closed:
                    return
                self.root.after(0, lambda p=pos, t=total: self._set_status(f"Baixando {p}/{t}..."))
                info = self._get_or_fetch_info(idx)
                if info:
                    saved = self.downloader.save_wallpaper(
                        info,
                        resolutions=resolutions,
                        output_dir=self.output_dir,
                    )
                    if saved:
                        ok_count += 1

            def finish():
                if self._closed:
                    return
                self._downloaded_count += ok_count
                self._set_busy(False)
                self._set_status(f"Download concluído: {ok_count}/{total} wallpaper(s) salvo(s).")
                messagebox.showinfo(
                    "Download concluído",
                    f"{ok_count} de {total} wallpaper(s) salvo(s) em:\n{self.output_dir}",
                )

            if not self._closed:
                self.root.after(0, finish)

        threading.Thread(target=worker, daemon=True).start()

    def download_current(self):
        if not self.wallpapers:
            return
        self._download_indices([self.index])

    def download_selected(self):
        if not self.selected_indices:
            messagebox.showinfo(
                "Nenhum selecionado",
                "Marque ao menos um wallpaper com 'Selecionar para baixar' ou clique em 'Baixar Este'.",
            )
            return
        self._download_indices(sorted(self.selected_indices))

    def close(self):
        if self._closed:
            return
        self._closed = True
        if self._resize_after_id is not None:
            try:
                self.root.after_cancel(self._resize_after_id)
            except Exception:
                pass
        self.root.destroy()

    def run(self) -> dict:
        self.root.mainloop()
        return {
            "downloaded_count": self._downloaded_count,
            "selected_count": len(self.selected_indices),
            "wallpaper_applied": self._wallpaper_changed,
        }


def open_preview_window(
    downloader,
    wallpapers: list[dict],
    output_dir: str | Path,
    default_resolutions: list[str] | None = None,
) -> dict:
    """Abre a janela de pre-visualizacao e retorna o resumo da sessao."""
    app = WallpaperPreviewApp(
        downloader=downloader,
        wallpapers=wallpapers,
        output_dir=output_dir,
        default_resolutions=default_resolutions,
    )
    return app.run()
