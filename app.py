import logging
import os
import secrets
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from spotipy.cache_handler import FlaskSessionCacheHandler
from spotipy.exceptions import SpotifyException, SpotifyOauthError
from spotipy.oauth2 import SpotifyOAuth
from werkzeug.middleware.proxy_fix import ProxyFix

from services import spotify_service as spotify

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("tunedrop")

SCOPES = " ".join([
    "playlist-read-private",
    "playlist-read-collaborative",
    "playlist-modify-public",
    "playlist-modify-private",
])

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

app.secret_key = os.environ.get("FLASK_SECRET")
if not app.secret_key:
    app.secret_key = secrets.token_hex(32)
    log.warning("FLASK_SECRET não definido: usando chave temporária (sessões caem ao reiniciar).")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SPOTIFY_REDIRECT_URI", "").startswith("https"),
)


# --------------------------------------------------------------------------
# OAuth
# --------------------------------------------------------------------------

def oauth() -> SpotifyOAuth:
    """Um gerenciador por requisição, com o token guardado na sessão do próprio usuário."""
    return SpotifyOAuth(
        client_id=os.environ.get("SPOTIFY_CLIENT_ID"),
        client_secret=os.environ.get("SPOTIFY_CLIENT_SECRET"),
        redirect_uri=os.environ.get("SPOTIFY_REDIRECT_URI"),
        scope=SCOPES,
        cache_handler=FlaskSessionCacheHandler(session),
        show_dialog=False,
    )


def token_valido():
    """Retorna o token atual, renovando-o se tiver expirado."""
    auth = oauth()
    try:
        return auth.validate_token(auth.cache_handler.get_cached_token())
    except SpotifyOauthError as e:
        log.info("Falha ao renovar token: %s", e)
        session.clear()
        return None


def cliente():
    token = token_valido()
    return spotify.get_spotify_client(token) if token else None


def erro(mensagem, status):
    return jsonify({"erro": mensagem}), status


def api(f):
    """Exige login, bloqueia POST cross-site e traduz erros do Spotify para JSON."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        if request.method == "POST" and request.headers.get("X-Requested-With") != "TuneDrop":
            return erro("Requisição inválida.", 400)

        sp = cliente()
        if sp is None:
            return erro("Sua sessão expirou. Entre novamente.", 401)

        try:
            return f(sp, *args, **kwargs)
        except ValueError as e:
            return erro(str(e), 400)
        except SpotifyException as e:
            log.warning("Spotify %s em %s: %s", e.http_status, request.path, e.msg)
            if e.http_status == 401:
                session.clear()
                return erro("Sua sessão expirou. Entre novamente.", 401)
            if e.http_status == 403:
                return erro("O Spotify não permitiu esta ação. Verifique se a playlist é sua "
                            "ou colaborativa e se sua conta tem acesso ao app.", 403)
            if e.http_status == 404:
                return erro("Playlist não encontrada.", 404)
            if e.http_status == 429:
                return erro("O Spotify está limitando as requisições. Aguarde um pouco.", 429)
            return erro("O Spotify recusou a operação. Tente novamente.", 502)
        except Exception:
            log.exception("Erro inesperado em %s", request.path)
            return erro("Algo deu errado. Tente novamente em instantes.", 500)

    return wrapper


# --------------------------------------------------------------------------
# Páginas
# --------------------------------------------------------------------------

@app.route("/")
def index():
    if not token_valido():
        return render_template("login.html")
    return render_template("app.html", usuario=session.get("usuario", {}))


@app.route("/login")
def login():
    state = secrets.token_urlsafe(16)
    session["oauth_state"] = state
    return redirect(oauth().get_authorize_url(state=state))


@app.route("/callback")
def callback():
    if request.args.get("error"):
        session.clear()
        if request.args.get("error") == "access_denied":
            return redirect(url_for("index"))
        return pagina_erro("Não foi possível entrar",
                           "O Spotify não autorizou o acesso desta conta ao TuneDrop.", 403)

    state = request.args.get("state")
    code = request.args.get("code")
    if not code or not state or state != session.pop("oauth_state", None):
        session.clear()
        return pagina_erro("Não foi possível entrar",
                           "A autenticação expirou ou é inválida. Tente de novo.", 400)

    try:
        auth = oauth()
        token = auth.get_access_token(code, as_dict=True, check_cache=False)
        me = spotify.get_spotify_client(token).current_user()
        session["usuario"] = {
            "id": me["id"],
            "nome": me.get("display_name") or me["id"],
            "foto": spotify._imagem(me.get("images"), preferida=64),
        }
    except (SpotifyOauthError, SpotifyException) as e:
        log.warning("Erro no callback: %s", e)
        session.clear()
        return pagina_erro("Conta não autorizada",
                           "Sua conta Spotify não está liberada para usar o TuneDrop. "
                           "Enquanto o app estiver em modo de desenvolvimento, apenas contas "
                           "cadastradas no painel do Spotify conseguem entrar.", 403)

    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------

@app.get("/api/playlists")
@api
def api_playlists(sp):
    usuario = session.get("usuario") or {}
    return jsonify(spotify.listar_playlists_editaveis(sp, usuario.get("id")))


@app.post("/api/playlists")
@api
def api_criar_playlist(sp):
    dados = request.get_json(silent=True) or {}
    return jsonify(spotify.criar_playlist(sp, dados.get("nome"), bool(dados.get("publica")))), 201


@app.post("/api/playlist")
@api
def api_playlist_por_link(sp):
    dados = request.get_json(silent=True) or {}
    return jsonify(spotify.obter_playlist(sp, spotify.extrair_playlist_id(dados.get("link"))))


@app.post("/api/buscar")
@api
def api_buscar(sp):
    dados = request.get_json(silent=True) or {}
    linhas = spotify.preparar_linhas(dados.get("texto", ""))
    if not linhas:
        raise ValueError("Cole pelo menos uma música.")
    return jsonify(spotify.buscar_musicas(sp, linhas))


@app.post("/api/adicionar")
@api
def api_adicionar(sp):
    dados = request.get_json(silent=True) or {}
    playlist_id = spotify.extrair_playlist_id(dados.get("playlist_id"))
    uris = dados.get("uris") or []
    if not isinstance(uris, list) or not uris:
        raise ValueError("Nenhuma música selecionada.")
    resultado = spotify.adicionar_uris(sp, playlist_id, uris[:spotify.MAX_MUSICAS],
                                       pular_duplicadas=dados.get("pular_duplicadas", True))
    resultado["playlist"] = spotify.obter_playlist(sp, playlist_id)
    return jsonify(resultado)


# --------------------------------------------------------------------------
# Erros
# --------------------------------------------------------------------------

def pagina_erro(titulo, mensagem, codigo):
    return render_template("erro.html", titulo=titulo, mensagem=mensagem, codigo=codigo), codigo


@app.errorhandler(404)
def nao_encontrada(_):
    if request.path.startswith("/api/"):
        return erro("Rota não encontrada.", 404)
    return pagina_erro("Página não encontrada", "O endereço que você abriu não existe.", 404)


@app.errorhandler(500)
def erro_interno(_):
    return pagina_erro("Algo deu errado", "Tente novamente em alguns instantes.", 500)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8888)), debug=False)
