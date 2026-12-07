"""Integração com a Spotify Web API."""

from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor

import spotipy
from spotipy.exceptions import SpotifyException

log = logging.getLogger(__name__)

MAX_MUSICAS = 300
LOTE_ADICAO = 100  # limite da API por requisição
BUSCA_PARALELA = 6

_PLAYLIST_ID = re.compile(r"^[A-Za-z0-9]{22}$")
_SEPARADORES = re.compile(r"\s+[-–—|]\s+")
_NUMERACAO = re.compile(r"^\s*(?:\d+[.)]\s*|[-*•]\s+)")


def get_spotify_client(token_info: dict) -> spotipy.Spotify:
    return spotipy.Spotify(
        auth=token_info["access_token"],
        requests_timeout=20,
        retries=3,
    )


# --------------------------------------------------------------------------
# Playlists
# --------------------------------------------------------------------------

def extrair_playlist_id(valor: str) -> str:
    """Aceita link (com ou sem /intl-xx/), URI spotify:playlist:ID ou o ID puro."""
    valor = (valor or "").strip()

    if _PLAYLIST_ID.match(valor):
        return valor

    m = re.search(r"playlist[/:]([A-Za-z0-9]{22})", valor)
    if not m:
        raise ValueError("Link de playlist inválido.")
    return m.group(1)


def _imagem(imagens, preferida=300):
    if not imagens:
        return None
    imagens = sorted(imagens, key=lambda i: abs((i.get("width") or preferida) - preferida))
    return imagens[0].get("url")


def _resumo_playlist(p: dict) -> dict:
    total = (p.get("tracks") or p.get("items") or {}).get("total", 0)
    return {
        "id": p["id"],
        "nome": p.get("name") or "Sem título",
        "dono": (p.get("owner") or {}).get("display_name") or "",
        "dono_id": (p.get("owner") or {}).get("id"),
        "colaborativa": bool(p.get("collaborative")),
        "publica": bool(p.get("public")),
        "total": total,
        "capa": _imagem(p.get("images")),
        "url": (p.get("external_urls") or {}).get("spotify"),
        "descricao": p.get("description") or "",
    }


def listar_playlists_editaveis(sp: spotipy.Spotify, user_id: str) -> list[dict]:
    """Playlists em que o usuário pode adicionar faixas (próprias ou colaborativas)."""
    playlists = []
    pagina = sp.current_user_playlists(limit=50)
    while pagina:
        for p in pagina.get("items") or []:
            if not p:
                continue
            if (p.get("owner") or {}).get("id") == user_id or p.get("collaborative"):
                playlists.append(_resumo_playlist(p))
        pagina = sp.next(pagina) if pagina.get("next") else None
    return playlists


def obter_playlist(sp: spotipy.Spotify, playlist_id: str) -> dict:
    p = sp.playlist(
        playlist_id,
        fields="id,name,owner(id,display_name),collaborative,public,images,"
               "external_urls,description,tracks(total)",
    )
    return _resumo_playlist(p)


def criar_playlist(sp: spotipy.Spotify, nome: str, publica: bool = False) -> dict:
    nome = (nome or "").strip()[:100] or "Nova playlist"
    p = sp.current_user_playlist_create(nome, public=publica, description="Criada com o TuneDrop")
    return _resumo_playlist(p)


def uris_existentes(sp: spotipy.Spotify, playlist_id: str) -> set[str]:
    """URIs já presentes na playlist. Em caso de erro retorna conjunto vazio."""
    uris: set[str] = set()
    try:
        pagina = sp.playlist_items(playlist_id, fields="items(track(uri)),next", limit=100)
        while pagina:
            for item in pagina.get("items") or []:
                faixa = (item or {}).get("track") or {}
                if faixa.get("uri"):
                    uris.add(faixa["uri"])
            pagina = sp.next(pagina) if pagina.get("next") else None
    except SpotifyException as e:
        log.warning("Não foi possível ler a playlist %s: %s", playlist_id, e)
    return uris


# --------------------------------------------------------------------------
# Busca
# --------------------------------------------------------------------------

def preparar_linhas(texto: str) -> list[str]:
    """Limpa a lista colada: remove numeração/marcadores, linhas vazias e repetidas."""
    vistas, linhas = set(), []
    for linha in (texto or "").splitlines():
        linha = _NUMERACAO.sub("", linha).strip()
        chave = linha.casefold()
        if linha and chave not in vistas:
            vistas.add(chave)
            linhas.append(linha)
    return linhas[:MAX_MUSICAS]


def _consultas(linha: str) -> list[str]:
    """Gera consultas da mais precisa para a mais genérica."""
    partes = _SEPARADORES.split(linha, maxsplit=1)
    consultas = []
    if len(partes) == 2:
        a, b = (p.strip().replace('"', "") for p in partes)
        consultas.append(f'track:"{a}" artist:"{b}"')  # Música - Artista
        consultas.append(f'track:"{b}" artist:"{a}"')  # Artista - Música
    consultas.append(linha)
    return consultas


def _resumo_faixa(t: dict) -> dict:
    album = t.get("album") or {}
    return {
        "uri": t["uri"],
        "nome": t.get("name"),
        "artistas": ", ".join(a["name"] for a in t.get("artists") or []),
        "album": album.get("name"),
        "capa": _imagem(album.get("images"), preferida=64),
        "duracao_ms": t.get("duration_ms") or 0,
        "explicita": bool(t.get("explicit")),
        "url": (t.get("external_urls") or {}).get("spotify"),
    }


def _buscar_linha(sp: spotipy.Spotify, linha: str) -> dict:
    candidatos: list[dict] = []
    vistos: set[str] = set()
    for q in _consultas(linha):
        try:
            itens = sp.search(q=q, type="track", limit=5).get("tracks", {}).get("items", [])
        except SpotifyException as e:
            if e.http_status in (401, 403):
                raise
            log.warning("Erro ao buscar %r: %s", q, e)
            continue
        for t in itens:
            if t and t.get("uri") and t["uri"] not in vistos:
                vistos.add(t["uri"])
                candidatos.append(_resumo_faixa(t))
        if candidatos:
            break
    return {"consulta": linha, "candidatos": candidatos[:5]}


def buscar_musicas(sp: spotipy.Spotify, linhas: list[str]) -> list[dict]:
    with ThreadPoolExecutor(max_workers=BUSCA_PARALELA) as pool:
        return list(pool.map(lambda linha: _buscar_linha(sp, linha), linhas))


# --------------------------------------------------------------------------
# Adição
# --------------------------------------------------------------------------

def adicionar_uris(sp: spotipy.Spotify, playlist_id: str, uris: list[str],
                   pular_duplicadas: bool = True) -> dict:
    unicas = list(dict.fromkeys(u for u in uris if isinstance(u, str) and u.startswith("spotify:track:")))

    existentes = uris_existentes(sp, playlist_id) if pular_duplicadas else set()
    novas = [u for u in unicas if u not in existentes]

    for inicio in range(0, len(novas), LOTE_ADICAO):
        lote = novas[inicio:inicio + LOTE_ADICAO]
        for tentativa in range(5):
            try:
                sp.playlist_add_items(playlist_id, lote)
                break
            except SpotifyException as e:
                if e.http_status != 429 or tentativa == 4:
                    raise
                espera = int((e.headers or {}).get("Retry-After", 2 ** tentativa))
                log.info("Rate limit, aguardando %ss", espera)
                time.sleep(min(espera, 30))

    return {
        "adicionadas": len(novas),
        "duplicadas": len(unicas) - len(novas),
    }
