# 🎵 TuneDrop

O **TuneDrop** é uma aplicação web que permite adicionar várias músicas a uma playlist do Spotify de uma só vez.

Em vez de pesquisar e adicionar cada faixa manualmente, basta informar o link da playlist e colar uma lista de músicas.

## ✨ Funcionalidades

- Autenticação com Spotify via OAuth
- Adição de várias músicas de uma só vez
- Busca automática das faixas no Spotify
- Resultado individual para cada música
- Contador de músicas inseridas
- Tratamento de erros e acessos não autorizados
- Interface responsiva

## 🚀 Como funciona

Informe a URL de uma playlist do Spotify e adicione as músicas no formato:

```text
Don't Stop Me Now - Queen
Dancing Queen - ABBA
September - Earth, Wind & Fire
```

O TuneDrop pesquisa cada faixa utilizando a Spotify Web API e adiciona as músicas encontradas diretamente à playlist.

## 🛠️ Tecnologias

- Python
- Flask
- Spotipy
- Spotify Web API
- OAuth 2.0
- HTML
- Tailwind CSS
- Gunicorn
- Render

## ⚙️ Executando localmente

Clone o projeto:

```bash
git clone https://github.com/oRander/TuneDrop.git
cd TuneDrop
```

Instale as dependências:

```bash
py -m pip install -r requirements.txt
```

Crie um arquivo `.env`:

```env
SPOTIFY_CLIENT_ID=seu_client_id
SPOTIFY_CLIENT_SECRET=seu_client_secret
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8888/callback
FLASK_SECRET=sua_chave_secreta
```

Execute:

```bash
py app.py
```

Acesse no navegador:

```text
http://127.0.0.1:8888
```

## 🔐 Spotify API

O projeto utiliza OAuth 2.0 para autenticação.

As credenciais do Spotify não ficam armazenadas no repositório e devem ser configuradas através de variáveis de ambiente.

> Atualmente o aplicativo utiliza o modo de desenvolvimento da Spotify Web API, portanto somente usuários previamente autorizados no Spotify Developer Dashboard podem autenticar.

## 🌐 Deploy

A aplicação está hospedada no Render.

**TuneDrop:**  
https://tunedrop-nsh6.onrender.com

## 👨‍💻 Autor

Desenvolvido por **Rander Carneiro**.

Projeto criado para estudar e aplicar integração com APIs externas, autenticação OAuth e desenvolvimento web com Python e Flask.
