"""
recorte.py: lógica de imagem (sem nada de web).
Recebe o print do story do Apple Music, CONFERE se é mesmo um card de trecho de música
e devolve só o card com cantos arredondados e fundo transparente.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageOps

# ======================= ALTERE AQUI (medido no seu print do Apple Music) =======================
# Tudo em fração da largura da imagem, então funciona em celulares de resolução diferente.
ESQUERDA = 0.125          # onde o card começa
DIREITA = 0.875           # onde o card termina
RAIO = 0.065              # arredondamento dos cantos (maior = mais redondo)
COLUNA_SONDA = 0.145      # coluna lida pra achar topo/base: dentro do card, fora do texto
SENSIBILIDADE = 0.35      # menor = aceita bordas mais fracas (e imagens erradas)
PROPORCAO = (0.3, 2.0)    # altura/largura aceitas para o card
CONTRASTE_MIN = 3         # diferença mínima de brilho entre card e fundo (0 a 255)
CONSISTENCIA_MIN = 0.8    # % das linhas em que a borda lateral precisa aparecer
SUPERAMOSTRAGEM = 4       # qualidade da borda arredondada
MENSAGEM_ERRO = ("Essa imagem não parece um trecho de música do Apple Music. "
                 "Envie o print original do story, sem cortes.")
# ================================================================================================


class CardNaoEncontrado(Exception):
    """Erro com mensagem amigável pro usuário."""


def _topo_e_base(cinza):
    """Lê uma coluna vertical dentro do card e acha onde o brilho muda de repente (as bordas)."""
    x = int(cinza.shape[1] * COLUNA_SONDA)
    col = cinza[:, max(x - 3, 0): x + 4].mean(axis=1)                       # média de 7 colunas
    col = np.convolve(np.pad(col, 2, mode="edge"), np.ones(5) / 5, mode="valid")  # suaviza
    var = np.abs(np.diff(col))
    bordas = np.where(var > max(var.max() * SENSIBILIDADE, 1.5))[0]
    return None if len(bordas) < 2 else (int(bordas.min()), int(bordas.max()) + 1)


def _borda_lateral_ok(cinza, x, topo, base, lado):
    """Card de verdade: o brilho logo DENTRO é diferente do logo FORA, igual em quase todas as linhas."""
    h = base - topo
    linhas = slice(topo + int(h * .15), base - int(h * .15))               # ignora os cantos
    d = max(3, int(cinza.shape[1] * .01))
    dentro = cinza[linhas, x + d: x + 2 * d] if lado == "esq" else cinza[linhas, x - 2 * d: x - d]
    fora = cinza[linhas, x - 2 * d: x - d] if lado == "esq" else cinza[linhas, x + d: x + 2 * d]
    dif = dentro.mean(axis=1) - fora.mean(axis=1)
    med = np.median(dif)
    return abs(med) >= CONTRASTE_MIN and np.mean(np.sign(dif) == np.sign(med)) >= CONSISTENCIA_MIN


def recortar_card(img: Image.Image) -> Image.Image:
    """Imagem de entrada -> PNG RGBA só com o card (ou CardNaoEncontrado)."""
    img = ImageOps.exif_transpose(img).convert("RGB")                       # corrige rotação de celular
    cinza = np.asarray(img.convert("L"), dtype=np.float32)
    achou = _topo_e_base(cinza)
    if achou:
        topo, base = achou
        esq, dir_ = int(img.width * ESQUERDA), int(img.width * DIREITA)
        if (PROPORCAO[0] <= (base - topo) / (dir_ - esq) <= PROPORCAO[1]
                and _borda_lateral_ok(cinza, esq, topo, base, "esq")
                and _borda_lateral_ok(cinza, dir_, topo, base, "dir")):
            card = img.crop((esq, topo, dir_, base)).convert("RGBA")
            w, h, s = card.width, card.height, SUPERAMOSTRAGEM
            mascara = Image.new("L", (w * s, h * s), 0)                     # máscara 4x maior...
            ImageDraw.Draw(mascara).rounded_rectangle((0, 0, w * s - 1, h * s - 1), int(w * RAIO) * s, fill=255)
            card.putalpha(mascara.resize((w, h), Image.LANCZOS))            # ...reduzida = borda suave
            return card
    raise CardNaoEncontrado(MENSAGEM_ERRO)
