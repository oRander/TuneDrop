from flask import Flask, redirect, request, session, render_template
from spotipy.oauth2 import SpotifyOAuth
from spotipy.exceptions import SpotifyException, SpotifyOauthError
from dotenv import load_dotenv
import os

from services.spotify_service import (
    get_spotify_client,
    extrair_playlist_id,
    adicionar_musicas
)

# ==========================
# Carregar variáveis locais
# ==========================
load_dotenv()

# ==========================
# Configuração do Flask
# ==========================
app = Flask(__name__)

app.secret_key = os.environ.get(
    "FLASK_SECRET",
    "dev-secret"
)

# ==========================
# Configuração do Spotify OAuth
# ==========================
sp_oauth = SpotifyOAuth(
    client_id=os.environ.get("SPOTIFY_CLIENT_ID"),
    client_secret=os.environ.get("SPOTIFY_CLIENT_SECRET"),
    redirect_uri=os.environ.get("SPOTIFY_REDIRECT_URI"),
    scope="playlist-modify-public playlist-modify-private"
)

# ==========================
# Rotas
# ==========================

@app.route("/")
def index():
    logado = "token_info" in session

    return render_template(
        "index.html",
        logado=logado
    )


@app.route("/login")
def login():
    auth_url = sp_oauth.get_authorize_url()

    return redirect(auth_url)


@app.route("/callback")
def callback():

    # Spotify pode retornar erro diretamente na URL
    erro = request.args.get("error")

    if erro:
        session.clear()

        return render_template(
            "403.html",
            mensagem="Sua conta Spotify não possui acesso ao TuneDrop."
        ), 403

    code = request.args.get("code")

    if not code:
        session.clear()

        return render_template(
            "403.html",
            mensagem="Não foi possível concluir a autenticação com o Spotify."
        ), 403

    try:

        token_info = sp_oauth.get_access_token(
            code,
            check_cache=False
        )

        session["token_info"] = token_info

        return redirect("/")

    except SpotifyOauthError as e:

        print(f"Erro OAuth Spotify: {e}")

        session.clear()

        return render_template(
            "403.html",
            mensagem="Sua conta Spotify não está autorizada a utilizar o TuneDrop."
        ), 403

    except Exception as e:

        print(f"Erro inesperado no callback: {e}")

        session.clear()

        return render_template(
            "403.html",
            mensagem="Não foi possível conectar sua conta ao Spotify."
        ), 403


@app.route("/add", methods=["POST"])
def add():

    token_info = session.get("token_info")

    if not token_info:
        return redirect("/login")

    playlist_url = request.form["playlist_url"]
    musicas_texto = request.form["musicas"]

    musicas = [
        musica.strip()
        for musica in musicas_texto.splitlines()
        if musica.strip()
    ]

    try:

        playlist_id = extrair_playlist_id(
            playlist_url
        )

        sp = get_spotify_client(
            token_info
        )

        resultados = adicionar_musicas(
            sp,
            playlist_id,
            musicas
        )

        return render_template(
            "add.html",
            resultados=resultados,
            logado=True
        )

    except SpotifyException as e:

        print(
            f"SpotifyException: "
            f"status={e.http_status}, "
            f"msg={e.msg}"
        )

        # 401 = token inválido/expirado
        if e.http_status == 401:

            session.clear()

            return redirect("/login")

        # 403 = usuário/app sem permissão
        if e.http_status == 403:

            session.clear()

            return render_template(
                "403.html",
                mensagem="Sua conta Spotify não possui permissão para utilizar este aplicativo."
            ), 403

        return render_template(
            "403.html",
            mensagem="O Spotify recusou esta operação."
        ), 403

    except (IndexError, ValueError):

        return render_template(
            "403.html",
            titulo="Link inválido",
            mensagem="A URL informada não parece ser uma playlist válida do Spotify."
        ), 400

    except Exception as e:

        print(
            f"Erro inesperado em /add: {e}"
        )

        return render_template(
            "403.html",
            titulo="Algo deu errado",
            mensagem="Não foi possível concluir a operação. Tente novamente em alguns instantes."
        ), 500


@app.route("/logout")
def logout():

    session.clear()

    return redirect("/")


# ==========================
# Erros HTTP
# ==========================

@app.errorhandler(403)
def acesso_negado(error):

    return render_template(
        "403.html",
        mensagem="Você não possui permissão para acessar esta página."
    ), 403


@app.errorhandler(404)
def pagina_nao_encontrada(error):

    return render_template(
        "403.html",
        titulo="Página não encontrada",
        codigo="404",
        mensagem="A página que você tentou acessar não existe."
    ), 404


# ==========================
# Rodar app
# ==========================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            8888
        )
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )