import spotipy


def get_spotify_client(token_info):
    return spotipy.Spotify(
        auth=token_info["access_token"],
        requests_timeout=15,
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
    musicas_encontradas = []

    # ==========================
    # 1. Buscar todas as músicas
    # ==========================
    for nome in musicas:
        try:
            busca = sp.search(
                q=nome,
                type="track",
                limit=1
            )

            tracks = (
                busca
                .get("tracks", {})
                .get("items", [])
            )

            if tracks:
                track = tracks[0]

                musicas_encontradas.append(
                    {
                        "nome_original": nome,
                        "uri": track["uri"]
                    }
                )

                resultados.append(
                    f"✔ {nome}"
                )

            else:
                resultados.append(
                    f"❌ {nome}"
                )

        except Exception as e:
            print(
                f"Erro ao pesquisar '{nome}': {e}"
            )

            resultados.append(
                f"❌ {nome}"
            )

    # ==========================
    # 2. Adicionar em lotes
    # ==========================
    uris = [
        musica["uri"]
        for musica in musicas_encontradas
    ]

    # Spotify aceita até 100 itens por requisição
    tamanho_lote = 100

    for inicio in range(
        0,
        len(uris),
        tamanho_lote
    ):
        lote = uris[
            inicio:
            inicio + tamanho_lote
        ]

        try:
            sp.playlist_add_items(
                playlist_id,
                lote
            )

        except Exception as e:
            print(
                f"Erro ao adicionar lote "
                f"{inicio // tamanho_lote + 1}: {e}"
            )

            raise

    return resultados