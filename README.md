# TuneDrop

Cole uma lista de músicas e mande todas para uma playlist do Spotify de uma vez.

**Demo:** https://tunedrop-nsh6.onrender.com

![Escolhendo a playlist e colando a lista](docs/playlist.png)

| Revisão antes de adicionar | No celular |
| --- | --- |
| ![Trocando a versão de uma faixa](docs/revisao.png) | <img src="docs/mobile.png" alt="Versão mobile" width="260"> |

<details>
<summary>Tela de login</summary>

![Tela de login](docs/login.png)

</details>

## O que ele faz

- Lista as suas playlists (próprias e colaborativas) numa barra lateral. Também aceita o link de qualquer playlist em que você possa editar.
- Cria uma playlist nova sem sair do app.
- Entende listas bagunçadas: ignora numeração (`1.`, `2)`), marcadores (`-`, `•`), linhas vazias e repetidas.
- Busca no formato `Música - Artista` (ou `Artista - Música`) e, se não achar, tenta só pelo texto.
- Antes de adicionar, mostra o que encontrou com capa, álbum e duração. Dá para desmarcar faixas ou trocar por outra versão.
- Pula faixas que já estão na playlist.
- Adiciona em lotes de 100, com nova tentativa automática quando o Spotify limita as requisições.
- Renova o token sozinho, sem pedir login a cada hora.

## Rodando localmente

```bash
git clone https://github.com/oRander/TuneDrop.git
cd TuneDrop
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # e preencha os valores
py app.py
```

Abra http://127.0.0.1:8888.

No [Spotify Developer Dashboard](https://developer.spotify.com/dashboard), cadastre `http://127.0.0.1:8888/callback` como Redirect URI. Enquanto o app estiver em modo de desenvolvimento, só as contas adicionadas em *User Management* conseguem entrar.

### Variáveis de ambiente

| Variável | Descrição |
| --- | --- |
| `SPOTIFY_CLIENT_ID` | Client ID do app no Spotify |
| `SPOTIFY_CLIENT_SECRET` | Client Secret do app |
| `SPOTIFY_REDIRECT_URI` | URL de callback (precisa ser igual à cadastrada no painel) |
| `FLASK_SECRET` | Chave para assinar a sessão. Gere com `py -c "import secrets;print(secrets.token_hex(32))"` |

## Deploy (Render)

- Build: `pip install -r requirements.txt`
- Start: `gunicorn app:app --workers 2 --threads 4 --timeout 120`
- Configure as quatro variáveis acima. `SPOTIFY_REDIRECT_URI` deve apontar para `https://seu-app.onrender.com/callback`.

## Estrutura

```
app.py                      rotas, OAuth e API JSON
services/spotify_service.py busca, playlists e adição em lote
templates/                  login, app e páginas de erro
static/css/app.css          estilos
static/js/app.js            interface (JS puro, sem dependências)
```

## Stack

Python, Flask, Spotipy, Spotify Web API (OAuth 2.0), HTML/CSS/JS e Gunicorn.

---

Feito por **Rander Carneiro**.
