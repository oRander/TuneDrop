import time

import spotipy
from spotipy.exceptions import SpotifyException


def get_spotify_client(token_info):
    return spotipy.Spotify(
        auth=token_info["access_token"],
        requests_timeout=20,
        retries=3
    )


def extrair_playlist_id(url):
    if "playlist/" not in url:
        raise ValueError("URL de playlist inválida.")

    playlist_id = url.split("playlist/")[1].split("?")[0].strip()

    if not playlist_id:
        raise ValueError("ID da playlist não encontrado.")

    return playlist_id


def adicionar_musicas(sp, playlist_id, musicas):
    resultados = []
    uris_encontradas = []

    # ==========================
    # BUSCAR AS MÚSICAS
    # ==========================
    for nome in musicas:
        try:
            busca = sp.search(
                q=nome,
                type="track",
                limit=1
            )

            tracks = busca.get("tracks", {}).get("items", [])

            if tracks:
                uris_encontradas.append(tracks[0]["uri"])
                resultados.append(f"✔ {nome}")
            else:
                resultados.append(f"❌ {nome}")

        except SpotifyException as e:
            print(f"Erro Spotify ao buscar '{nome}': {e}")
            resultados.append(f"❌ {nome}")

        except Exception as e:
            print(f"Erro ao buscar '{nome}': {e}")
            resultados.append(f"❌ {nome}")

    # ==========================
    # ADICIONAR AOS POUCOS
    # ==========================

    tamanho_lote = 10

    for inicio in range(0, len(uris_encontradas), tamanho_lote):
        lote = uris_encontradas[inicio:inicio + tamanho_lote]

        while True:
            try:
                sp.playlist_add_items(
                    playlist_id,
                    lote
                )

                print(
                    f"Lote adicionado: "
                    f"{inicio + 1} até "
                    f"{inicio + len(lote)}"
                )

                break

            except SpotifyException as e:

                # Rate limit
                if e.http_status == 429:
                    retry_after = 5

                    if e.headers:
                        retry_after = int(
                            e.headers.get(
                                "Retry-After",
                                retry_after
                            )
                        )

                    print(
                        f"Rate limit. "
                        f"Aguardando {retry_after}s..."
                    )

                    time.sleep(retry_after)
                    continue

                raise

        # pequena pausa entre lotes
        time.sleep(0.5)

    return resultados