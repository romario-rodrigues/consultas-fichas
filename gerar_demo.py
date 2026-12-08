"""Gera a demonstração estática em docs/ (publicada no GitHub Pages).

A página é a mesma pagina.html do site; o docs/demo.js faz o papel do servidor
(busca no navegador) e as fichas são PDFs fictícios gerados aqui.

Uso:  python gerar_demo.py      (rode de novo sempre que mudar a pagina.html)
"""

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
DOCS = BASE / "docs"
PASTA_PDF = DOCS / "pdf"

NOME = "Cartório Modelo de Registro de Imóveis"
RODAPE = f"{NOME} · Demonstração com fichas fictícias · " \
         '<a href="https://github.com/romario-rodrigues/consultas-fichas">código no GitHub</a>'

# (pasta, nome do arquivo, proprietário, localização, área): tudo fictício
FICHAS = [
    ("LIVRO 2-A", "MATRICULA 7.pdf", "José da Silva Exemplo", "na Rua da Matriz, nº 12", "240,00"),
    ("LIVRO 2-A", "MATRICULA 66 - B.pdf", "Maria das Dores Modelo", "na Travessa São José, nº 40", "180,00"),
    ("LIVRO 2-A", "MATRICULA 512.pdf", "Antônio Pereira Fictício", "na Rua do Comércio, nº 210", "300,00"),
    ("LIVRO 2-A", "MATRICULA 1001-A.pdf", "Francisca Souza Teste", "na Avenida Central, nº 88", "450,00"),
    ("LIVRO 2-A", "MATRICULA 1001-B.pdf", "Francisca Souza Teste", "na Avenida Central, nº 90", "450,00"),
    ("LIVRO 2-B", "MATRICULA 1180.pdf", "João Batista Amostra", "na Rua das Flores, nº 5", "360,00"),
    ("LIVRO 2-B", "MATRICULA 1234.pdf", "Fulano de Tal", "na Rua Sete de Setembro, nº 301", "360,00"),
    ("LIVRO 2-B", "MATRICULA 1234 (2).pdf", "Fulano de Tal", "na Rua Sete de Setembro, nº 301", "360,00"),
    ("LIVRO 2-B", "MATRICULA 2875.pdf", "Beltrano Gomes Exemplo", "na Rua Nova, nº 17", "200,00"),
    ("LIVRO 2-C", "MATRICULA 3340.pdf", "Sicrano Oliveira Modelo", "na Rua do Rosário, nº 64", "275,50"),
    ("LIVRO 2-C", "MATRICULA 4521.pdf", "Ana Lúcia Demonstração", "na Rua Projetada 2, quadra C", "1.200,00"),
    ("LIVRO 2-C", "MATRICULA 10800.pdf", "Cooperativa Agrícola Exemplo", "no Sítio Lagoa Seca, zona rural", "48.400,00"),
]


# ----------------------------------------------------------------------------- PDF
def _texto(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def pdf_ficha(destino, numero, proprietario, rua, area):
    """Uma página A4 imitando uma ficha de matrícula datilografada."""
    c = []
    # papel levemente amarelado, moldura dupla e pautas
    c.append("0.985 0.972 0.94 rg 0 0 595 842 re f")
    c.append("0.2 0.2 0.2 RG 1.4 w 40 40 515 762 re S 0.5 w 45 45 505 752 re S")
    c.append("0.86 0.83 0.76 RG 0.4 w")
    for y in range(640, 60, -22):
        c.append(f"55 {y} m 540 {y} l S")
    c.append("0.2 0.2 0.2 RG 1 w 55 700 m 540 700 l S")
    # cabeçalho
    c.append("0.15 0.15 0.15 rg BT /F2 10 Tf 150 772 Td (REGISTRO DE IMÓVEIS  -  LIVRO 2  -  REGISTRO GERAL) Tj ET")
    c.append(f"BT /F2 22 Tf 190 730 Td (MATRÍCULA Nº {_texto(numero)}) Tj ET")
    c.append(f"BT /F1 10 Tf 55 708 Td (Ficha 01) Tj 383 0 Td (Data: 15/03/1986) Tj ET")
    c.append("0.7 0.15 0.15 rg BT /F2 9 Tf 205 684 Td (FICHA FICTÍCIA  -  DEMONSTRAÇÃO) Tj ET")
    # corpo (cada linha cai numa pauta)
    linhas = [
        f"IMÓVEL: Terreno situado {rua},",
        f"com área de {area} m², confrontando pela frente com a via pública,",
        "pelo lado direito com o imóvel nº 13, pelo lado esquerdo com o",
        "imóvel nº 11 e pelos fundos com terreno de propriedade de terceiros.",
        f"PROPRIETÁRIO: {proprietario},",
        "residente e domiciliado(a) neste município.",
        "REGISTRO ANTERIOR: Transcrição nº 0.000, fls. 00, Livro 3-A.",
        "",
        f"R-1/{numero} - COMPRA E VENDA. Transmitente: Espólio de Exemplo.",
        f"Adquirente: {proprietario}. Valor: R$ 00.000,00.",
        "Título: escritura pública lavrada no Livro 00, fls. 00, do Tabelionato",
        "de Notas deste município.",
        "",
        f"AV-2/{numero} - CONSTRUÇÃO. Averba-se a construção de uma casa",
        "residencial com 85,00 m² de área construída, conforme certidão",
        "expedida pela Prefeitura Municipal.",
        "",
        "Dou fé. O Oficial: ____________________________",
    ]
    largas = [ln for ln in linhas if len(ln) > 78]   # Courier 10 cabe ~80 letras entre as margens
    assert not largas, f"linha larga demais na ficha {numero}: {largas}"
    c.append("0.12 0.12 0.12 rg BT /F1 10 Tf 60 644 Td 22 TL")   # Courier 10: 6 pt por letra, cabe na margem
    for ln in linhas:
        c.append(f"({_texto(ln)}) Tj T*")
    c.append("ET")
    conteudo = "\n".join(c).encode("cp1252")

    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R /F2 6 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(conteudo) + conteudo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Times-Bold /Encoding /WinAnsiEncoding >>",
    ]
    saida, pos = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        pos.append(len(saida))
        saida += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(saida)
    saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    saida += b"".join(b"%010d 00000 n \n" % p for p in pos)
    saida += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    destino.write_bytes(bytes(saida))


# ----------------------------------------------------------------------------- página
def gerar_pagina():
    texto = (BASE / "pagina.html").read_text(encoding="utf-8")
    trocas = {
        "{{NOME}}": NOME,
        "{{LOGO}}": f'<span class="logo-texto">{NOME}</span>',
        "{{ICONE}}": "",
        "{{ICONE_VAZIO}}": "",
        "{{RODAPE}}": RODAPE,
    }
    for chave, valor in trocas.items():
        texto = texto.replace(chave, valor)
    estilo = """
  .selo-demo {
    font-size: 11.5px; font-weight: 700; letter-spacing: .03em; color: #9A5B00; background: #FFF4E5;
    border: 1px solid #F5D9AE; border-radius: 999px; padding: 4px 10px; white-space: nowrap;
  }
  footer a { color: inherit; }
  @media (max-width: 860px) { .selo-demo { display: none; } }
</style>"""
    texto = texto.replace("</style>", estilo, 1)
    texto = texto.replace("<script>", '<script src="demo.js"></script>\n<script>', 1)
    (DOCS / "index.html").write_text(texto, encoding="utf-8")


def main():
    shutil.rmtree(PASTA_PDF, ignore_errors=True)
    PASTA_PDF.mkdir(parents=True)
    import re
    re_arq = re.compile(r"^MATR[IÍ]CULA\s*0*(\d+)(.*)\.pdf$", re.IGNORECASE)   # igual ao app.py
    fichas = []
    for pasta, nome, prop, rua, area in FICHAS:
        m = re_arq.match(nome)
        sufixo = m.group(2).strip(" -_").upper()
        numero = int(m.group(1))
        rid = hashlib.sha1(f"{pasta}/{nome}".lower().encode()).hexdigest()[:12] + ".pdf"
        rotulo = f"{numero:,}".replace(",", ".") if numero >= 1000 else str(numero)
        if sufixo and not sufixo.startswith("("):
            rotulo += "-" + sufixo
        pdf_ficha(PASTA_PDF / rid, rotulo, prop, rua, area)
        fichas.append({"id": rid, "numero": numero, "sufixo": sufixo, "nome": nome, "pasta": pasta})
    indice = {"atualizado_em": datetime.now().strftime("%d/%m/%Y %H:%M"), "fichas": fichas}
    (DOCS / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    gerar_pagina()
    print(f"Demonstração gerada em {DOCS} ({len(fichas)} fichas fictícias)")


if __name__ == "__main__":
    main()
