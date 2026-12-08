"""Consulta de Fichas de Matrícula - site interno.

Somente leitura: indexa os PDFs da pasta de fichas e serve-os pelo navegador.
Usa apenas a biblioteca padrão do Python (nada para instalar).

Uso:  python app.py            (lê config.json ao lado deste arquivo)
"""

import csv
import hashlib
import html
import ipaddress
import json
import os
import re
import sys
import threading
import time
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

VERSAO = "1.3"  # aparece em /api/status: confirma qual versão está no ar
BASE = Path(__file__).resolve().parent

if not (BASE / "config.json").exists():
    sys.exit("Falta o config.json: copie config.exemplo.json para config.json e ajuste a pasta das fichas e as redes.")
with open(BASE / "config.json", encoding="utf-8") as fh:
    CFG = json.load(fh)

PASTA_FICHAS = os.environ.get("CONSULTA_FICHAS_PASTA") or CFG["pasta_fichas"]  # variável só para testes
REDES = [ipaddress.ip_network(r, strict=False) for r in CFG.get("redes_permitidas", [])]
PASTA_LOGS = BASE / CFG.get("pasta_logs", "logs")
PASTA_LOGS.mkdir(exist_ok=True)

# "MATRICULA 1234.pdf", "MATRICULA10800.pdf", "MATRICULA 1001-A.pdf", "MATRICULA 66 - B.pdf",
# "MATRICULA 1180 (2).pdf", "MATRICULA 330-NAO_PROTOCOLADA.pdf" ...
RE_ARQUIVO = re.compile(r"^MATR[IÍ]CULA\s*0*(\d+)(.*)\.pdf$", re.IGNORECASE)
# O que o usuário digita: "1234", "1001-A", "1001 a", "mat 1234", "matrícula 01234"
RE_BUSCA = re.compile(r"^\s*(?:mat\w*\.?\s*)?0*(\d+)\s*-?\s*([A-Za-z]*)", re.IGNORECASE)


# ----------------------------------------------------------------------------- índice
class Indice:
    def __init__(self):
        self.por_numero = {}   # int -> [registro]
        self.por_id = {}       # id -> registro
        self.total = 0
        self.atualizado_em = None
        self.erro = None
        self.lock = threading.Lock()

    def reindexar(self):
        inicio = time.time()
        por_numero, por_id = {}, {}
        try:
            for raiz, _dirs, arquivos in os.walk(PASTA_FICHAS):
                for nome in arquivos:
                    m = RE_ARQUIVO.match(nome)
                    if not m:
                        continue
                    caminho = os.path.join(raiz, nome)
                    rel = os.path.relpath(caminho, PASTA_FICHAS)
                    rid = hashlib.sha1(rel.lower().encode("utf-8")).hexdigest()[:16]
                    sufixo = m.group(2).strip(" -_").upper()
                    reg = {
                        "id": rid,
                        "numero": int(m.group(1)),
                        "sufixo": sufixo,
                        "nome": nome,
                        "pasta": os.path.dirname(rel),
                        "caminho": caminho,
                    }
                    por_numero.setdefault(reg["numero"], []).append(reg)
                    por_id[rid] = reg
        except Exception as e:  # pasta inacessível etc.: mantém o índice anterior
            self.erro = f"{type(e).__name__}: {e}"
            log_sistema(f"ERRO ao indexar: {self.erro}")
            return
        if not por_id and self.total:
            self.erro = "A pasta de fichas parece vazia ou inacessível; índice anterior mantido."
            log_sistema(self.erro)
            return
        with self.lock:
            self.por_numero, self.por_id = por_numero, por_id
            self.total = len(por_id)
            self.atualizado_em = datetime.now()
            self.erro = None
        log_sistema(f"Índice atualizado: {self.total} arquivos em {time.time() - inicio:.1f}s")

    def buscar(self, termo):
        m = RE_BUSCA.match(termo or "")
        if not m:
            return None, []
        numero, sufixo = int(m.group(1)), m.group(2).upper()
        with self.lock:
            regs = list(self.por_numero.get(numero, []))

        def ordem(r):
            # 1º o sufixo digitado (ou a ficha "principal" se nada foi digitado), depois os demais
            alvo = 0 if r["sufixo"] == sufixo else 1
            return (alvo, r["sufixo"] != "", r["sufixo"], r["pasta"], r["nome"])

        regs.sort(key=ordem)
        return numero, regs

    def obter(self, rid):
        with self.lock:
            return self.por_id.get(rid)


INDICE = Indice()


def laco_reindexacao():
    minutos = max(1, int(CFG.get("reindexar_minutos", 10)))
    while True:
        INDICE.reindexar()
        time.sleep(minutos * 60)


# ----------------------------------------------------------------------------- logs
_log_lock = threading.Lock()


def log_consulta(ip, acao, termo, arquivo=""):
    arq = PASTA_LOGS / f"consultas_{datetime.now():%Y-%m}.csv"
    with _log_lock:
        novo = not arq.exists()
        with open(arq, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            if novo:
                w.writerow(["data_hora", "ip", "acao", "termo", "arquivo"])
            w.writerow([datetime.now().strftime("%d/%m/%Y %H:%M:%S"), ip, acao, termo, arquivo])


def log_sistema(msg):
    linha = f"{datetime.now():%d/%m/%Y %H:%M:%S}  {msg}"
    print(linha, flush=True)
    with _log_lock:
        with open(PASTA_LOGS / "sistema.log", "a", encoding="utf-8") as fh:
            fh.write(linha + "\n")


# ----------------------------------------------------------------------------- web
# Arquivos fixos (logo, ícone), carregados na memória: só estes nomes são servidos.
# São da instituição e não vão para o git: sem eles, a página mostra o nome em texto.
ESTATICOS = {
    f"/static/{n}": ((BASE / "static" / n).read_bytes(), t)
    for n, t in [("logo.png", "image/png"), ("icone.png", "image/png")]
    if (BASE / "static" / n).exists()
}


def montar_pagina():
    """Preenche pagina.html com a identificação da instituição (config.json)."""
    nome = html.escape(CFG.get("nome_instituicao", "Consulta de Fichas"))
    desc = html.escape(CFG.get("descricao_instituicao", ""))
    if "/static/logo.png" in ESTATICOS:
        logo = f'<img class="logo" src="/static/logo.png" alt="{nome}">'
    else:
        logo = f'<span class="logo-texto">{nome}</span>'
    icone = '<link rel="icon" type="image/png" href="/static/icone.png">' if "/static/icone.png" in ESTATICOS else ""
    vazio = '<img src="/static/icone.png" alt="">' if icone else ""
    rodape = " · ".join(p for p in (nome, desc, "Uso interno") if p)
    trocas = {"{{NOME}}": nome, "{{LOGO}}": logo, "{{ICONE}}": icone, "{{ICONE_VAZIO}}": vazio, "{{RODAPE}}": rodape}
    texto = (BASE / "pagina.html").read_text(encoding="utf-8")
    for chave, valor in trocas.items():
        texto = texto.replace(chave, valor)
    return texto


PAGINA = montar_pagina()


class Handler(BaseHTTPRequestHandler):
    server_version = "ConsultaFichas/1.0"

    def log_message(self, fmt, *args):  # silencia o log padrão no console
        pass

    def _permitido(self):
        try:
            ip = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            return False
        return any(ip in rede for rede in REDES)

    def _enviar(self, status, corpo, tipo="text/plain; charset=utf-8", extra=None):
        dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
        self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(dados)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(dados)

    def _json(self, obj, status=HTTPStatus.OK):
        self._enviar(status, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def do_GET(self):
        if not self._permitido():
            self._enviar(HTTPStatus.FORBIDDEN, "Acesso permitido apenas pela rede interna.")
            return
        url = urlparse(self.path)
        rota = url.path
        params = parse_qs(url.query)
        ip = self.client_address[0]

        if rota == "/":
            self._enviar(HTTPStatus.OK, PAGINA, "text/html; charset=utf-8")

        elif rota == "/api/status":
            self._json({
                "versao": VERSAO,
                "total": INDICE.total,
                "atualizado_em": INDICE.atualizado_em.strftime("%d/%m/%Y %H:%M") if INDICE.atualizado_em else None,
                "erro": INDICE.erro,
            })

        elif rota == "/api/buscar":
            termo = (params.get("q") or [""])[0].strip()[:40]
            numero, regs = INDICE.buscar(termo)
            log_consulta(ip, "busca", termo, f"{len(regs)} resultado(s)")
            self._json({
                "termo": termo,
                "numero": numero,
                "indexando": INDICE.atualizado_em is None,
                "resultados": [
                    {"id": r["id"], "nome": r["nome"], "pasta": r["pasta"], "sufixo": r["sufixo"]}
                    for r in regs
                ],
            })

        elif rota.startswith("/pdf/"):
            self._servir_pdf(rota[5:], params, ip)

        elif rota in ESTATICOS:
            dados, tipo = ESTATICOS[rota]
            self._enviar(HTTPStatus.OK, dados, tipo, {"Cache-Control": "public, max-age=86400"})

        else:
            self._enviar(HTTPStatus.NOT_FOUND, "Não encontrado.")

    def _servir_pdf(self, rid, params, ip):
        reg = INDICE.obter(rid)  # só serve arquivos do índice: nenhum caminho vem do usuário
        if not reg:
            self._enviar(HTTPStatus.NOT_FOUND, "Arquivo não encontrado (o índice pode ter sido atualizado; refaça a busca).")
            return
        try:
            tamanho = os.path.getsize(reg["caminho"])
            fh = open(reg["caminho"], "rb")
        except OSError:
            self._enviar(HTTPStatus.NOT_FOUND, "Arquivo não está mais disponível no servidor.")
            return
        baixar = "baixar" in params
        log_consulta(ip, "download" if baixar else "abrir", "", os.path.join(reg["pasta"], reg["nome"]))
        disp = "attachment" if baixar else "inline"
        with fh:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(tamanho))
            self.send_header("Content-Disposition", f"{disp}; filename*=UTF-8''{quote(reg['nome'])}")
            self.send_header("Cache-Control", "private, no-store")
            self.end_headers()
            try:
                while bloco := fh.read(256 * 1024):
                    self.wfile.write(bloco)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                pass


def main():
    threading.Thread(target=laco_reindexacao, daemon=True).start()
    host, porta = CFG.get("host", "0.0.0.0"), int(CFG.get("porta", 8080))
    # No Windows, "reuse address" deixa duas cópias abrirem a mesma porta (e a antiga segue respondendo).
    ThreadingHTTPServer.allow_reuse_address = (os.name != "nt")
    try:
        srv = ThreadingHTTPServer((host, porta), Handler)
    except OSError as e:
        log_sistema(f"ERRO: não foi possível abrir a porta {porta} ({e}). Outra cópia do site já está rodando?")
        return 1
    srv.daemon_threads = True
    log_sistema(f"Consulta de Fichas no ar em http://{host}:{porta}  (pasta: {PASTA_FICHAS})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    sys.exit(main())
