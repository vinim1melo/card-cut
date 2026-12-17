"""
app.py: servidor Flask. Entrega o site, recebe o upload, chama recorte.py e devolve o PNG.
Rodar:  python app.py   ->   http://127.0.0.1:5000
"""
import io
from flask import Flask, jsonify, render_template, request, send_file
from flask_limiter import Limiter
from PIL import Image
from werkzeug.middleware.proxy_fix import ProxyFix
from recorte import CardNaoEncontrado, recortar_card

app = Flask(__name__)

# ======================= ALTERE AQUI =======================
TAMANHO_MAXIMO_MB = 8
FORMATOS_ACEITOS = ["PNG", "JPEG", "WEBP"]   # validados pelo CONTEÚDO, não pelo nome
LIMITE_REQUISICOES = "15 per minute"         # por visitante (protege o site aberto na internet)
ATRAS_DE_PROXY = True                        # True no Render: lê o IP real do visitante (1 proxy na frente)
ATRAS_DO_CLOUDFLARE = False                  # True SÓ se o site for acessível exclusivamente pelo Cloudflare/túnel
# ===========================================================

app.config["MAX_CONTENT_LENGTH"] = TAMANHO_MAXIMO_MB * 1024 * 1024
if ATRAS_DE_PROXY:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)   # sem isso o limite por IP veria só o IP do proxy
Image.MAX_IMAGE_PIXELS = 40_000_000          # barra "bombas de descompressão"


def ip_do_visitante():
    # Atrás do Cloudflare o IP "de verdade" vem neste cabeçalho (só confie nele se o site
    # for acessível APENAS pelo Cloudflare/túnel; senão alguém pode forjá-lo).
    if ATRAS_DO_CLOUDFLARE:
        return request.headers.get("CF-Connecting-IP", request.remote_addr)
    return request.remote_addr


limiter = Limiter(ip_do_visitante, app=app, storage_uri="memory://")


def erro(msg, status):
    return jsonify(erro=msg), status


@app.after_request
def cabecalhos(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: data:; "
        "style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
        "script-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    # Arquivos estáticos (vídeo, ícones) podem ficar em cache; o resto, não.
    # Só guarda em cache o que deu certo (200/206/304); um 404 em cache esconderia o vídeo mesmo depois de você colocá-lo.
    estatico_ok = request.path.startswith("/static/") and resp.status_code in (200, 206, 304)
    resp.headers["Cache-Control"] = "public, max-age=3600" if estatico_ok else "no-store"
    return resp


@app.errorhandler(413)
def grande(_): return erro(f"Arquivo maior que {TAMANHO_MAXIMO_MB} MB.", 413)

@app.errorhandler(429)
def muitas(_): return erro("Muitas tentativas seguidas. Espere um minuto.", 429)


@app.get("/")
def inicio():
    return render_template("index.html")


@app.post("/api/recortar")
@limiter.limit(LIMITE_REQUISICOES)
def api_recortar():
    arquivo = request.files.get("imagem")
    if not arquivo:
        return erro("Nenhuma imagem enviada.", 400)
    try:
        img = Image.open(arquivo.stream, formats=FORMATOS_ACEITOS)
        img.load()
    except (OSError, ValueError, Image.DecompressionBombError):
        return erro("Arquivo inválido. Envie PNG, JPG ou WEBP.", 415)
    try:
        resultado = recortar_card(img)
    except CardNaoEncontrado as e:
        return erro(str(e), 422)
    buf = io.BytesIO()                              # tudo em memória; nada é gravado em disco
    resultado.save(buf, "PNG")                      # PNG novo = sem EXIF/GPS
    buf.seek(0)
    return send_file(buf, mimetype="image/png", download_name="card.png")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)   # debug SEMPRE False fora do seu PC
