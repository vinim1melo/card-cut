/* app.js: envio da imagem, prévia antes/depois e histórico "meus recortes".
   Duas telas no index.html (atributo data-tela): home e recortes (#recortes). */
(() => {
  // ================= ALTERE AQUI =================
  const API = "/api/recortar";
  const LIMITE_MB = 8;            // igual ao TAMANHO_MAXIMO_MB do app.py
  const MAX_HISTORICO = 30;       // quantos recortes guardar (os mais antigos saem)
  // ===============================================

  const $ = (id) => document.getElementById(id);
  const zona = $("zona"), input = $("arquivo"), msg = $("msg"), resultado = $("resultado");
  const antes = $("antes"), saida = $("saida"), baixar = $("baixar");
  let urlAntes = null, urlSaida = null, urlsMural = [];

  // Cria elementos pelo DOM (nunca innerHTML): evita injeção de HTML/XSS.
  const el = (tag, props = {}, ...filhos) => { const e = Object.assign(document.createElement(tag), props); e.append(...filhos); return e; };
  const aviso = (t, erro = false) => { msg.textContent = t; msg.className = erro ? "msg erro" : "msg"; };
  const nova = (antiga, blob) => { if (antiga) URL.revokeObjectURL(antiga); return URL.createObjectURL(blob); };

  /* ---------- Histórico: IndexedDB (fica só no aparelho do usuário, sem servidor) ---------- */
  const bd = new Promise((ok, falha) => {
    const r = indexedDB.open("cardcut", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("recortes", { keyPath: "id", autoIncrement: true });
    r.onsuccess = () => ok(r.result); r.onerror = () => falha(r.error);
  });
  const tx = async (modo, fn) => { const db = await bd; return new Promise((ok, falha) => {
    const t = db.transaction("recortes", modo); const req = fn(t.objectStore("recortes"));
    t.oncomplete = () => ok(req && req.result); t.onerror = () => falha(t.error); }); };
  const listar = () => tx("readonly", (s) => s.getAll());
  const apagar = (id) => tx("readwrite", (s) => s.delete(id));
  async function guardar(blob) {
    try {
      await tx("readwrite", (s) => s.add({ data: Date.now(), blob }));
      const todos = await listar();
      for (const velho of todos.slice(0, Math.max(0, todos.length - MAX_HISTORICO))) await apagar(velho.id);
    } catch { /* histórico indisponível (ex.: aba privada); o recorte continua funcionando */ }
  }
  function baixarArquivo(blob, nome) {
    const a = el("a", { href: URL.createObjectURL(blob), download: nome });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  async function desenharMural() {
    urlsMural.forEach(URL.revokeObjectURL); urlsMural = [];
    const mural = $("mural"); mural.replaceChildren();
    let itens = []; try { itens = (await listar()).reverse(); } catch {}
    $("vazio").hidden = itens.length > 0;
    for (const it of itens) {
      const url = URL.createObjectURL(it.blob); urlsMural.push(url);
      const data = new Date(it.data).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
      mural.append(el("figure", { className: "item" },
        el("img", { src: url, alt: "Recorte de " + data }),
        el("p", { className: "meta" }, el("b", { textContent: data })),
        el("div", { className: "acoes" },
          el("button", { className: "botao-sec", textContent: "Ver", onclick: () => { $("visual").src = url; $("visualizador").showModal(); } }),
          el("button", { className: "botao-sec", textContent: "Baixar", onclick: () => baixarArquivo(it.blob, `card-cut-${it.id}.png`) }),
          el("button", { className: "botao-sec", textContent: "Excluir", onclick: async () => { await apagar(it.id); desenharMural(); } }))));
    }
  }
  $("fechar").onclick = () => $("visualizador").close();
  $("visualizador").onclick = (e) => { if (e.target.id === "visualizador") e.target.close(); };

  /* ---------- Envio e prévia ---------- */
  async function enviar(arquivo) {
    resultado.hidden = true;
    if (!arquivo.type.startsWith("image/")) return aviso("Isso não parece uma imagem.", true);
    if (arquivo.size > LIMITE_MB * 1024 * 1024) return aviso(`Máximo de ${LIMITE_MB} MB.`, true);
    aviso("Recortando…");
    const dados = new FormData();
    dados.append("imagem", arquivo);               // o nome "imagem" tem que bater com o app.py
    try {
      const resp = await fetch(API, { method: "POST", body: dados });
      if (!resp.ok) { const e = await resp.json().catch(() => ({})); return aviso(e.erro || "Algo deu errado. Tente de novo.", true); }
      const blob = await resp.blob();
      urlAntes = nova(urlAntes, arquivo); urlSaida = nova(urlSaida, blob);
      antes.src = urlAntes; saida.src = urlSaida; baixar.href = urlSaida;
      resultado.hidden = false; aviso("Pronto!");
      guardar(blob);                               // salva no histórico
    } catch { aviso("Sem conexão com o servidor.", true); }
  }
  input.addEventListener("change", () => { if (input.files[0]) enviar(input.files[0]); input.value = ""; });
  zona.addEventListener("keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), input.click()));
  ["dragenter", "dragover"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.add("sobre"); }));
  ["dragleave", "drop"].forEach((t) => zona.addEventListener(t, (e) => { e.preventDefault(); zona.classList.remove("sobre"); }));
  zona.addEventListener("drop", (e) => e.dataTransfer.files[0] && enviar(e.dataTransfer.files[0]));

  /* ---------- Navegação por # (o botão "voltar" do celular funciona) ---------- */
  function rota() {
    const tela = location.hash === "#recortes" ? "recortes" : "home";
    document.querySelectorAll("[data-tela]").forEach((s) => { s.hidden = s.dataset.tela !== tela; });
    if (tela === "recortes") desenharMural();
    window.scrollTo(0, 0);
  }
  addEventListener("hashchange", rota); rota();

})();
