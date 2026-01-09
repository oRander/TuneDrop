import spotipy
from spotipy.oauth2 import SpotifyOAuth

def get_spotify_client(token_info):
    return spotipy.Spotify(auth=token_info["access_token"])

def extrair_playlist_id(url):
    return url.split("playlist/")[1].split("?")[0]

def adicionar_musicas(sp, playlist_id, musicas):
    resultados = []

    for nome in musicas:
        busca = sp.search(q=nome, type="track", limit=1)
        tracks = busca.get("tracks", {}).get("items", [])

        if tracks:
            sp.playlist_add_items(playlist_id, [tracks[0]["id"]])
            resultados.append(f"✔ {nome}")
        else:
            resultados.append(f"❌ {nome}")

    return resultados
