from flask import Flask, redirect, request, session, render_template
from spotipy.oauth2 import SpotifyOAuth
import os

from dotenv import load_dotenv

load_dotenv()

from services.spotify_service import (
    get_spotify_client,
    extrair_playlist_id,
    adicionar_musicas
)

# ==========================
# Configuração do Flask
# ==========================
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret")  # pode definir no Render também

# ==========================
# Configuração do Spotify OAuth
# ==========================
sp_oauth = SpotifyOAuth(
    client_id=os.environ.get("SPOTIFY_CLIENT_ID"),
    client_secret=os.environ.get("SPOTIFY_CLIENT_SECRET"),
    redirect_uri=os.environ.get("SPOTIFY_REDIRECT_URI"),  # ex: https://webmusic.onrender.com/callback
    scope="playlist-modify-public playlist-modify-private"
)

# ==========================
# Rotas
# ==========================
@app.route("/")
def index():
    logado = "token_info" in session
    return render_template("index.html", logado=logado)

@app.route("/login")
def login():
    auth_url = sp_oauth.get_authorize_url()
    return redirect(auth_url)

@app.route("/callback")
def callback():
    code = request.args.get("code")

    token_info = sp_oauth.get_access_token(
        code,
        check_cache=False
    )

    session["token_info"] = token_info
    return redirect("/")

@app.route("/add", methods=["POST"])
def add():
    token_info = session.get("token_info")

    if not token_info:
        return redirect("/login")

    playlist_url = request.form["playlist_url"]
    musicas_texto = request.form["musicas"]

    musicas = [m.strip() for m in musicas_texto.splitlines() if m.strip()]
    playlist_id = extrair_playlist_id(playlist_url)

    sp = get_spotify_client(token_info)
    resultados = adicionar_musicas(sp, playlist_id, musicas)  # lista de strings ✔

    logado = True  # sabemos que está logado
    return render_template("add.html", resultados=resultados, logado=logado)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ==========================
# Rodar app
# ==========================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8888))  # Render define a porta
    app.run(host="0.0.0.0", port=port, debug=False)
