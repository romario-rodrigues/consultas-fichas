// Demonstração estática (GitHub Pages): faz o papel do servidor Python.
// Responde "api/status" e "api/buscar" no próprio navegador, a partir de indice.json,
// com a mesma regra de busca do app.py. Os PDFs são fichas fictícias em pdf/.
(function () {
  const fetchOriginal = window.fetch.bind(window);
  const indice = fetchOriginal("indice.json").then(r => r.json());
  // Igual ao RE_BUSCA do app.py: "1234", "01234", "mat 1234", "matrícula 1234", "1001-A", "1001 a"
  const RE_BUSCA = /^\s*(?:mat[\wÀ-ÿ]*\.?\s*)?0*(\d+)\s*-?\s*([A-Za-z]*)/i;

  const json = obj => new Response(JSON.stringify(obj), { headers: { "Content-Type": "application/json" } });
  const espera = ms => new Promise(r => setTimeout(r, ms));

  async function buscar(termo) {
    const m = RE_BUSCA.exec(termo || "");
    if (!m) return { termo, numero: null, indexando: false, resultados: [] };
    const numero = parseInt(m[1], 10), sufixo = m[2].toUpperCase();
    const regs = (await indice).fichas.filter(r => r.numero === numero);
    // Mesma ordem do servidor: o sufixo digitado (ou a ficha principal) primeiro
    const chave = r => [r.sufixo === sufixo ? 0 : 1, r.sufixo !== "" ? 1 : 0, r.sufixo, r.pasta, r.nome];
    regs.sort((a, b) => {
      const x = chave(a), y = chave(b);
      for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
      return 0;
    });
    return { termo, numero, indexando: false, resultados: regs.map(({ id, nome, pasta, sufixo }) => ({ id, nome, pasta, sufixo })) };
  }

  window.fetch = async function (url, opcoes) {
    const u = new URL(url, location.href);
    if (u.pathname.endsWith("/api/status")) {
      const d = await indice;
      return json({ versao: "demo", total: d.fichas.length, atualizado_em: d.atualizado_em, erro: null });
    }
    if (u.pathname.endsWith("/api/buscar")) {
      await espera(180);   // um pouco de "rede", para a tela de carregamento aparecer
      return json(await buscar(u.searchParams.get("q")));
    }
    return fetchOriginal(url, opcoes);
  };

  document.addEventListener("DOMContentLoaded", () => {
    // Selo de demonstração no topo
    const selo = document.createElement("span");
    selo.className = "selo-demo";
    selo.title = "Versão de demonstração: as fichas são fictícias e a busca roda no navegador.";
    selo.textContent = "Demonstração · fichas fictícias";
    document.getElementById("lnkLogo").after(selo);
    // Sem servidor, "?baixar=1" não força o download: o atributo download faz isso
    document.getElementById("lnkBaixar").setAttribute("download", "");
  });
})();
