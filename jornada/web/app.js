/* Jornada - interface.
 *
 * Tres pecas, na mesma aba:
 *   - o roteiro: o Markdown do repositorio da disciplina, renderizado aqui;
 *   - o video: links do YouTube que aparecem no roteiro tocam na bancada;
 *   - o terminal: PTYs do servidor local, mostrados com xterm.js.
 *
 * O conteudo vem de repositorios git, entao todo HTML passa pelo DOMPurify e
 * e montado num documento inerte antes de entrar na pagina.
 */
(() => {
  'use strict';

  // ------------------------------------------------------------ utilidades
  const $ = (id) => document.getElementById(id);
  const dec = (s) => { try { return decodeURIComponent(s); } catch { return s; } };

  function h(tag, attrs, ...filhos) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'dataset') Object.assign(el.dataset, v);
      else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : v);
    }
    for (const f of filhos.flat(Infinity)) if (f != null && f !== false) el.append(f);
    return el;
  }

  const memoria = {
    ler(chave, padrao) { try { const v = localStorage.getItem('jornada.' + chave); return v == null ? padrao : JSON.parse(v); } catch { return padrao; } },
    gravar(chave, valor) { try { localStorage.setItem('jornada.' + chave, JSON.stringify(valor)); } catch { /* modo privado */ } },
  };

  async function api(metodo, caminho, corpo, texto) {
    const op = { method: metodo, headers: {} };
    if (texto != null) { op.body = texto; op.headers['Content-Type'] = 'text/plain; charset=utf-8'; }
    else if (corpo !== undefined) { op.body = JSON.stringify(corpo); op.headers['Content-Type'] = 'application/json'; }
    let r;
    try { r = await fetch('/api/' + caminho, op); }
    catch { servidorFora(true); throw new Error('A Jornada não está respondendo.'); }
    let dados = {};
    try { dados = await r.json(); } catch { /* corpo vazio */ }
    if (!r.ok) {
      if (r.status === 401) servidorFora(true, true);
      const e = new Error(dados.erro || ('erro ' + r.status));
      e.status = r.status;
      e.dados = dados;
      throw e;
    }
    return dados;
  }

  function recado(texto, erro) {
    const el = h('div', { class: 'recado' + (erro ? ' erro' : ''), role: erro ? 'alert' : 'status' }, texto);
    $('j-recados').append(el);
    setTimeout(() => el.remove(), erro ? 9000 : 4500);
  }

  function servidorFora(fora, semSessao) {
    const el = $('j-aviso');
    if (!fora) { el.hidden = true; return; }
    el.replaceChildren(semSessao
      ? 'Sua sessão expirou. Abra de novo o endereço que o comando jornada mostrou no terminal.'
      : h('span', null, 'A Jornada foi encerrada no terminal. Rode ', h('code', null, 'jornada'), ' de novo e esta página volta a funcionar.'));
    el.hidden = false;
  }

  // ---------------------------------------------------------------- estado
  const E = {
    inicio: null,        // resposta de /api/inicio
    ambiente: null,      // resposta de /api/ambiente
    noar: null,          // resposta de /api/agora
    sobe: new Set(),     // alvos da disciplina aberta que sobem containers
    rota: { tela: 'inicio' },
    doc: null,           // { id, caminho, raiz, videos }
    comandosDe: null,    // id da disciplina cujos comandos estao na bancada
    video: null,
    bancada: memoria.ler('bancada', null),   // null = automatico
  };
  const disciplina = (id) => E.inicio && E.inicio.disciplinas.find((d) => d.id === id);
  const inicioDe = (d) => (d.tem_inicio === false ? '.' : d.inicio);   // sem README, mostra a pasta
  const progresso = (id) => (E.inicio && E.inicio.progresso[id]) || {};

  // ----------------------------------------------------------------- rotas
  function rotaDoc(id, caminho, ancora) {
    return '#/d/' + encodeURIComponent(id) + (caminho ? '/' + caminho.split('/').map(encodeURIComponent).join('/') : '')
      + (ancora ? '::' + encodeURIComponent(ancora) : '');
  }

  function lerRota() {
    let resto = location.hash.replace(/^#\/?/, '');
    if (!resto.startsWith('d/')) return { tela: 'inicio' };
    resto = resto.slice(2);
    let ancora = '';
    const i = resto.indexOf('::');
    if (i >= 0) { ancora = dec(resto.slice(i + 2)); resto = resto.slice(0, i); }
    const partes = resto.split('/').filter(Boolean).map(dec);
    const id = partes.shift() || '';
    return { tela: 'disciplina', id, caminho: partes.join('/'), ancora };
  }

  /** Junta um link relativo ao caminho do arquivo atual; null se sair da disciplina. */
  function resolver(base, rel) {
    const partes = rel.startsWith('/') ? [] : base.split('/').slice(0, -1);
    for (const p of rel.split('/')) {
      if (p === '' || p === '.') continue;
      if (p === '..') { if (!partes.length) return null; partes.pop(); }
      else partes.push(p);
    }
    return partes.join('/');
  }

  // --------------------------------------------------------------- youtube
  function lerYoutube(href) {
    let u;
    try { u = new URL(href); } catch { return null; }
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return null;
    const host = u.hostname.replace(/^(www|m)\./, '');
    let id = '';
    if (host === 'youtu.be') id = u.pathname.split('/')[1] || '';
    else if (host === 'youtube.com' || host === 'youtube-nocookie.com') {
      const p = u.pathname.split('/');
      if (u.pathname === '/watch') id = u.searchParams.get('v') || '';
      else if (['embed', 'shorts', 'live'].includes(p[1])) id = p[2] || '';
      else if (u.pathname !== '/playlist') return null;
    } else return null;
    let lista = u.searchParams.get('list') || '';
    if (!/^[\w-]{6,20}$/.test(id)) id = '';
    if (!/^[\w-]{10,80}$/.test(lista)) lista = '';
    if (!id && !lista) return null;
    return { id, lista, chave: id || lista, url: href };
  }

  function urlDoPlayer(v) {
    const q = new URLSearchParams({ rel: '0', autoplay: '1' });
    if (v.lista) q.set('list', v.lista);
    return 'https://www.youtube-nocookie.com/embed/' + (v.id || 'videoseries') + '?' + q;
  }

  // -------------------------------------------------------------- markdown
  const TERMINAL = new Set(['bash', 'sh', 'shell', 'zsh', 'console', 'terminal', 'shellsession']);

  function fazSlug(texto) {
    return texto.trim().toLowerCase().replace(/[^\p{L}\p{N}\p{M}\s_-]/gu, '').replace(/\s/g, '-');
  }

  function repoDoCatalogo(href) {
    const m = /^https?:\/\/github\.com\/([\w.-]+)\/([\w.-]+?)(?:\.git)?\/?$/i.exec(href);
    if (!m || !E.inicio) return null;
    const achado = E.inicio.disciplinas.find((d) => d.repo && d.repo.toLowerCase() === ('https://github.com/' + m[1] + '/' + m[2] + '.git').toLowerCase());
    return achado ? achado.id : null;
  }

  /** Markdown -> elemento pronto, com links, imagens e blocos de codigo ja ligados a Jornada. */
  function renderMarkdown(texto, ctx) {
    // <!-- rodar: oltp --> antes de um bloco diz onde ele roda; vira um marcador que sobrevive a limpeza
    const marcado = texto.replace(/^([ \t]*)<!--\s*rodar:\s*([\w-]+)[^>]*-->[ \t]*$/gm, '$1<p data-rodar="$2"></p>\n');
    const html = marked.parse(marcado, { gfm: true, async: false });
    const limpo = DOMPurify.sanitize(html, {
      FORBID_TAGS: ['style', 'form', 'iframe', 'object', 'embed', 'video', 'audio', 'link', 'meta', 'base'],
      FORBID_ATTR: ['style', 'srcset', 'action', 'formaction'],
    });
    // documento inerte: nenhuma imagem e buscada antes de o endereco ser corrigido
    const inerte = new DOMParser().parseFromString('<div class="md">' + limpo + '</div>', 'text/html');
    const raiz = inerte.body.firstElementChild;
    const sumario = [];
    const videos = [];

    const usados = new Map();
    for (const t of raiz.querySelectorAll('h1,h2,h3,h4,h5,h6')) {
      if (!t.id) {
        const base = fazSlug(t.textContent) || 'secao';
        const n = usados.get(base) || 0;
        usados.set(base, n + 1);
        t.id = n ? base + '-' + n : base;
      }
      const nivel = Number(t.tagName[1]);
      if (nivel === 2 || nivel === 3) sumario.push({ nivel, texto: t.textContent.trim(), id: t.id });
    }

    for (const img of raiz.querySelectorAll('img')) {
      const src = (img.getAttribute('src') || '').trim();
      img.setAttribute('loading', 'lazy');
      if (/^(https?:|data:image\/)/i.test(src)) continue;
      const alvo = /^[a-z][a-z0-9+.-]*:/i.test(src) ? null : resolver(ctx.caminho, dec(src.split(/[?#]/)[0]));
      if (alvo) img.setAttribute('src', '/api/disciplinas/' + encodeURIComponent(ctx.id) + '/arquivo?c=' + encodeURIComponent(alvo));
      else img.removeAttribute('src');
    }

    for (const a of raiz.querySelectorAll('a[href]')) {
      const href = a.getAttribute('href').trim();
      const video = lerYoutube(href);
      if (href.startsWith('#')) {
        a.dataset.tipo = 'ancora';
        a.dataset.ancora = dec(href.slice(1));
        a.setAttribute('href', rotaDoc(ctx.id, ctx.caminho, a.dataset.ancora));
      } else if (video) {
        video.titulo = a.textContent.trim() || 'Vídeo';
        a.dataset.tipo = 'video';
        a.dataset.video = String(videos.push(video) - 1);
        a.classList.add('video');
        a.setAttribute('target', '_blank');
        a.setAttribute('rel', 'noopener noreferrer');
      } else if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('//')) {
        const repo = repoDoCatalogo(href);
        if (repo) {
          a.setAttribute('href', rotaDoc(repo, ''));
          a.classList.add('interno');
        } else if (/^(https?:|mailto:)/i.test(href)) {
          a.classList.add('externo');
          a.setAttribute('target', '_blank');
          a.setAttribute('rel', 'noopener noreferrer');
        } else {
          a.removeAttribute('href');
        }
      } else {
        const [semAncora, ancora = ''] = href.split('#');
        const alvo = resolver(ctx.caminho, dec(semAncora.split('?')[0]));
        if (alvo == null) { a.removeAttribute('href'); continue; }
        a.setAttribute('href', rotaDoc(ctx.id, alvo, dec(ancora)));
        a.classList.add('interno');
        a.dataset.caminho = alvo;
      }
    }

    for (const m of raiz.querySelectorAll('p[data-rodar]')) {
      const alvo = m.nextElementSibling;
      if (alvo && alvo.tagName === 'PRE') alvo.dataset.rodar = m.dataset.rodar;
      m.remove();
    }
    for (const pre of raiz.querySelectorAll('pre')) {
      const rodar = pre.dataset.rodar && pre.dataset.rodar !== 'shell' ? pre.dataset.rodar : '';
      const codigo = pre.querySelector('code');
      const lingua = codigo ? (/language-([\w+-]+)/.exec(codigo.className) || [])[1] || '' : '';
      // o clone desta disciplina ja foi feito pela Jornada: colar de novo clonaria o repo dentro dele mesmo
      const clone = new RegExp('^\\s*(?:\\$ )?git clone\\b.*/' + ctx.id.replace(/[.]/g, '\\.') + '(?:\\.git)?(?:\\s|$)', 'm').test(pre.textContent);
      const acoes = h('div', { class: 'bloco-acoes' },
        rodar && h('button', { type: 'button', class: 'rodar', hidden: true, dataset: { acao: 'destino', destino: rodar } }),
        !rodar && lingua.toLowerCase() === 'sql' && h('button', { type: 'button', class: 'rodar so-psql', dataset: { acao: 'psql' }, title: 'Cola a consulta no psql desta disciplina; você confere e aperta Enter' }, 'no psql'),
        !rodar && TERMINAL.has(lingua.toLowerCase()) && !clone && h('button', { type: 'button', class: 'rodar', dataset: { acao: 'terminal' }, title: 'Cola o comando no terminal ao lado; você confere e aperta Enter' }, 'no terminal'),
        h('button', { type: 'button', dataset: { acao: 'copiar' } }, 'copiar'));
      const bloco = h('div', { class: 'bloco' });
      pre.replaceWith(bloco);
      bloco.append(pre, acoes);
      if (clone) bloco.append(h('p', { class: 'bloco-nota' }, 'A Jornada já baixou este repositório para você: pule o git clone. Para subir o ambiente, use Comandos, ao lado.'));
    }

    for (const tabela of raiz.querySelectorAll('table')) {
      const caixa = h('div', { class: 'tabela' });
      tabela.replaceWith(caixa);
      caixa.append(tabela);
    }
    for (const caixa of raiz.querySelectorAll('input')) caixa.setAttribute('disabled', '');

    return { raiz: document.adoptNode(raiz), sumario, videos };
  }

  function notebookComoMarkdown(texto) {
    const nb = JSON.parse(texto);
    const partes = ['> Notebook em modo leitura. Para executar as células, abra-o no JupyterLab da disciplina.'];
    for (const c of nb.cells || []) {
      const fonte = Array.isArray(c.source) ? c.source.join('') : String(c.source || '');
      if (!fonte.trim()) continue;
      if (c.cell_type === 'markdown') partes.push(fonte);
      else if (c.cell_type === 'code') {
        const cerca = '`'.repeat(Math.max(3, ...(fonte.match(/`+/g) || []).map((x) => x.length + 1)));
        partes.push(cerca + 'python\n' + fonte.replace(/\n+$/, '') + '\n' + cerca);
      }
    }
    return partes.join('\n\n');
  }

  function acharAncora(raiz, nome) {
    if (!nome) return null;
    const norm = (s) => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '');
    const alvo = norm(nome);
    let parecido = null;
    for (const el of raiz.querySelectorAll('[id], a[name]')) {
      const id = el.id || el.getAttribute('name') || '';
      if (id === nome) return el;
      if (!parecido && alvo && norm(id) === alvo) parecido = el;
    }
    return parecido;
  }

  // ---------------------------------------------------------------- inicio
  function renderInicio() {
    document.title = 'Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren();
    E.doc = null;
    const { trilhas, disciplinas, pasta } = E.inicio;
    const instaladas = disciplinas.filter((d) => d.instalada).length;
    const caixa = h('div', { class: 'inicio' },
      h('h1', null, 'Escolha por onde começar'),
      h('p', { class: 'abre' }, instaladas
        ? 'Abra uma disciplina para seguir o roteiro, assistir aos vídeos e rodar os comandos na mesma tela.'
        : 'Cada disciplina é um laboratório que roda na sua máquina. Instale as que for cursar: o roteiro, os vídeos e o terminal ficam na mesma tela.'),
      h('div', { id: 'j-maquina' }));
    for (const t of trilhas) {
      const itens = disciplinas.filter((d) => d.trilha === t.id);
      if (!itens.length) continue;
      caixa.append(h('section', { class: 'trilha' }, h('h2', null, t.titulo), h('p', null, t.descricao),
        h('div', { class: 'cartoes' }, itens.map(cartao))));
    }
    if (E.inicio.artigos) caixa.append(artigos(E.inicio.artigos, disciplinas));
    caixa.append(h('p', { class: 'abre', style: 'margin-top:34px;font-size:13px' },
      'As disciplinas ficam em ', h('code', null, pasta), '. São repositórios git comuns: você pode abri-los no seu editor.'));
    $('j-principal').replaceChildren(caixa);
    $('j-principal').scrollTop = 0;
    renderMaquina();
    renderComandos(null);
  }

  /** Os artigos do Medium (catalogo.json): abrem no navegador, fora da Jornada. */
  function artigos({ perfil, grupos }, disciplinas) {
    const titulo = (id) => (disciplinas.find((d) => d.id === id) || {}).titulo || id;
    const fora = (href, ...filhos) => h('a', { class: 'externo', href, target: '_blank', rel: 'noopener noreferrer' }, ...filhos);
    return h('section', { class: 'trilha artigos' },
      h('h2', null, 'Para ler'),
      h('p', null, 'Artigos no Medium que acompanham as disciplinas.', perfil ? [' ', fora(perfil, 'Ver todos')] : ''),
      h('div', { class: 'artigos-grupos' }, grupos.map((g) => h('div', { class: 'grupo' },
        h('h3', null, g.titulo),
        g.descricao ? h('p', null, g.descricao) : null,
        h('ul', null, g.itens.map((a) => h('li', null,
          fora(a.url, a.titulo),
          (a.disciplinas || []).length ? h('span', { class: 'onde' }, a.disciplinas.map((id) => h('span', { class: 'etiqueta' }, titulo(id)))) : null)))))));
  }

  function cartao(d) {
    const p = progresso(d.id);
    const livre = E.ambiente && E.ambiente.memoria_livre_gb;
    const apertado = d.ram_gb && livre != null && livre < d.ram_gb;
    const etiquetas = [
      d.tempo && h('span', { class: 'etiqueta' }, d.tempo),
      d.ram_gb && h('span', { class: 'etiqueta' + (apertado ? ' alerta' : ''), title: apertado ? 'Sua máquina tem ' + livre + ' GB livres agora' : null }, '~' + d.ram_gb + ' GB de RAM'),
      d.disco_gb && h('span', { class: 'etiqueta' }, '~' + d.disco_gb + ' GB de disco'),
      d.docker === false && h('span', { class: 'etiqueta' }, 'sem Docker'),
    ];
    let situacao = null;
    let pe;
    if (d.instalada) {
      const feitas = (p.concluidas || []).length;
      const vistos = (p.videos || []).length;
      situacao = h('div', { class: 'situacao' },
        d.containers ? h('span', { class: 'no-ar' }, d.containers + (d.containers === 1 ? ' container no ar' : ' containers no ar')) : 'Instalada',
        feitas ? ' · ' + feitas + (feitas === 1 ? ' página concluída' : ' páginas concluídas') : '',
        vistos ? ' · ' + vistos + (vistos === 1 ? ' vídeo visto' : ' vídeos vistos') : '');
      pe = h('a', { class: 'botao', href: rotaDoc(d.id, p.ultima || '') , style: 'text-decoration:none' }, p.ultima ? 'Continuar' : 'Abrir');
    } else if (d.disponivel) {
      pe = h('button', { class: 'botao-2', type: 'button', onclick: (ev) => instalar(d, ev.currentTarget) }, 'Instalar');
    } else {
      pe = h('span', { class: 'etiqueta' }, 'Em breve');
    }
    return h('article', { class: 'cartao' + (d.instalada ? ' instalada' : '') },
      h('div', null, h('h3', null, d.titulo), h('span', { class: 'id' }, d.id)),
      h('p', null, d.resumo),
      h('div', { class: 'etiquetas' }, etiquetas),
      situacao,
      h('div', { class: 'pe' }, pe));
  }

  function renderMaquina() {
    const el = $('j-maquina');
    if (!el) return;
    const a = E.ambiente;
    if (!a) { el.replaceChildren(h('div', { class: 'maquina' }, 'Conferindo git, make e Docker…')); return; }
    const de_novo = h('button', { class: 'botao-leve', type: 'button', onclick: () => carregarAmbiente(true) }, 'conferir de novo');
    if (a.ok) {
      el.replaceChildren(h('div', { class: 'maquina' }, h('div', { class: 'maquina-linha' },
        h('span', { class: 'ponto' }), h('span', { class: 'cresce' }, 'Sua máquina está pronta: git, make e Docker ligado',
          a.memoria_livre_gb != null ? ' · ' + String(a.memoria_livre_gb).replace('.', ',') + ' GB de memória livres' : '', '.'), de_novo)));
      return;
    }
    const faltas = a.itens.filter((i) => !i.ok);
    el.replaceChildren(h('div', { class: 'maquina ruim' },
      h('div', { class: 'maquina-linha' }, h('span', { class: 'ponto ruim' }),
        h('strong', { class: 'cresce' }, 'Falta preparar a máquina antes de subir uma disciplina'), de_novo),
      h('ul', null, faltas.map((i) => h('li', null, h('strong', null, i.nome), ': ', i.como)))));
  }

  async function carregarAmbiente(forcar) {
    try {
      E.ambiente = await api('GET', 'ambiente' + (forcar ? '?forcar=1' : ''));
      if (E.rota.tela === 'inicio') renderInicio();
    } catch { /* o aviso do topo ja explica */ }
  }

  async function instalar(d, botao) {
    if (botao) { botao.disabled = true; botao.textContent = 'Baixando…'; }
    try {
      await abrirSessao({ tipo: 'instalar', disciplina: d.id });
    } catch (e) {
      recado(e.message, true);
      if (botao) { botao.disabled = false; botao.textContent = 'Instalar'; }
    }
  }

  // ------------------------------------------------------------ disciplina
  async function renderDisciplina(rota) {
    const d = disciplina(rota.id);
    if (!d) { location.hash = '#/'; return; }
    const caminho = rota.caminho || inicioDe(d);
    if (E.doc && E.doc.id === d.id && E.doc.caminho === caminho) { irParaAncora(rota.ancora); return; }

    const principal = $('j-principal');
    if (!d.instalada) {
      E.doc = null;
      $('j-lateral').hidden = true;
      migalhas(d, '');
      principal.replaceChildren(h('div', { class: 'roteiro' }, h('div', { class: 'md' },
        h('h1', null, d.titulo), h('p', null, d.resumo),
        d.disponivel
          ? h('p', null, h('button', { class: 'botao', type: 'button', onclick: (ev) => instalar(d, ev.currentTarget) }, 'Instalar esta disciplina'))
          : h('p', null, 'Esta disciplina ainda não está disponível.'))));
      renderComandos(null);
      return;
    }

    let doc;
    try {
      doc = await api('GET', 'disciplinas/' + encodeURIComponent(d.id) + '/doc?c=' + encodeURIComponent(caminho));
    } catch (e) {
      if (lerRota().id !== rota.id) return;
      E.doc = null;
      migalhas(d, caminho);
      principal.replaceChildren(h('div', { class: 'roteiro' }, h('p', { class: 'vazio' },
        e.status === 404 ? 'Este arquivo não existe na disciplina: ' + caminho + '. ' : e.message + ' ',
        h('a', { href: rotaDoc(d.id, '') }, 'Voltar ao início da disciplina'))));
      renderLateral(d, null);
      renderComandos(d);
      return;
    }
    const atual = lerRota();
    if (atual.id !== rota.id || (atual.caminho || inicioDe(d)) !== caminho) return;   // o aluno ja foi para outro lugar

    const ctx = { id: d.id, caminho: doc.tipo === 'pasta' ? doc.caminho : (doc.caminho || caminho) };
    const arquivoBruto = '/api/disciplinas/' + encodeURIComponent(d.id) + '/arquivo?c=' + encodeURIComponent(ctx.caminho);
    let r = { raiz: h('div', { class: 'md' }), sumario: [], videos: [] };
    if (doc.tipo === 'markdown') r = renderMarkdown(doc.texto, ctx);
    else if (doc.tipo === 'notebook') {
      try { r = renderMarkdown(notebookComoMarkdown(doc.texto), ctx); }
      catch { r.raiz.append(blocoDeTexto(doc.texto)); }
    } else if (doc.tipo === 'texto') {
      r.raiz.append(h('p', { class: 'arquivo-cabecalho' }, ctx.caminho), blocoDeTexto(doc.texto));
    } else if (doc.tipo === 'imagem') {
      r.raiz.append(h('p', { class: 'arquivo-cabecalho' }, ctx.caminho), h('img', { src: arquivoBruto, alt: ctx.caminho }));
    } else if (doc.tipo === 'pasta') {
      r.raiz.append(h('p', { class: 'arquivo-cabecalho' }, (ctx.caminho || '.') + '/'),
        h('ul', { class: 'pasta' }, doc.itens.map((i) => h('li', null,
          h('a', { class: 'interno', href: rotaDoc(d.id, (ctx.caminho ? ctx.caminho + '/' : '') + i.nome) }, i.nome + (i.pasta ? '/' : ''))))));
    } else {
      r.raiz.append(h('p', { class: 'arquivo-cabecalho' }, ctx.caminho),
        h('p', null, 'Este arquivo não abre aqui. ', h('a', { href: arquivoBruto, download: '' }, 'Baixar o arquivo')));
    }

    E.doc = { id: d.id, caminho: ctx.caminho, raiz: r.raiz, videos: r.videos, sumario: r.sumario, tipo: doc.tipo };
    const ehRoteiro = doc.tipo === 'markdown' || doc.tipo === 'notebook';
    const pe = ehRoteiro ? h('div', { class: 'roteiro-pe', id: 'j-pe' }) : null;
    principal.replaceChildren(h('div', { class: 'roteiro' }, r.raiz, pe));
    const titulo = r.raiz.querySelector('h1');
    document.title = (titulo ? titulo.textContent.trim() + ' · ' : '') + d.titulo + ' · Jornada';
    migalhas(d, ctx.caminho === d.inicio ? '' : ctx.caminho);
    renderLateral(d, E.doc);
    renderComandos(d);
    marcarFeitos();
    marcarDestinos();
    renderPe();
    if (rota.ancora) irParaAncora(rota.ancora); else principal.scrollTop = 0;
    principal.focus({ preventScroll: true });

    if (ehRoteiro) {
      api('PUT', 'progresso/' + encodeURIComponent(d.id), { ultima: ctx.caminho, visitada: ctx.caminho })
        .then((p) => { E.inicio.progresso[d.id] = p; }).catch(() => {});
    }
  }

  /** Mostra o que o git pull vai trazer. Se a versao nova pede leitura antes, o aviso vem primeiro. */
  async function atualizarDisciplina(d, botao) {
    botao.disabled = true;
    try {
      const n = await api('GET', 'disciplinas/' + encodeURIComponent(d.id) + '/novidades');
      if (n.erro) throw new Error(n.erro);
      if (!n.commits.length) { recado(d.titulo + ' já está na versão mais nova.'); return; }
      const dlg = $('j-dialogo');
      const segue = await new Promise((ok) => {
        let sim = false;
        const li = h('input', { type: 'checkbox', id: 'j-li' });
        const ir = h('button', { class: 'botao', type: 'button', disabled: n.leia.length > 0, onclick: () => { sim = true; dlg.close(); } }, 'Atualizar');
        li.addEventListener('change', () => { ir.disabled = !li.checked; });
        dlg.replaceChildren(
          h('h2', null, n.leia.length ? 'Leia antes de atualizar ' + d.titulo : 'O que vai mudar em ' + d.titulo),
          ...n.leia.map((x) => h('div', { class: 'leia' }, renderMarkdown(x.texto, { id: d.id, caminho: 'README.md' }).raiz)),
          n.conflito.length ? h('p', null, 'Você alterou arquivos que também mudaram, e o git vai recusar a atualização até você guardá-los: ', h('strong', null, n.conflito.join(', '))) : '',
          h('p', null, n.commits.length === 1 ? '1 mudança:' : n.commits.length + ' mudanças:'),
          h('ul', null, n.commits.slice(0, 8).map((c) => h('li', null, c)), n.commits.length > 8 ? h('li', null, '…') : null),
          n.leia.length ? h('p', null, li, ' ', h('label', { for: 'j-li' }, 'Li o aviso acima')) : '',
          h('div', { class: 'acoes' }, ir, h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Agora não')));
        dlg.addEventListener('close', () => ok(sim), { once: true });
        dlg.showModal();
      });
      if (!segue) return;
      const r = await abrirSessao({ tipo: 'atualizar', disciplina: d.id });
      if (await r.fim === 0) { E.doc = null; E.comandosDe = null; navegar(); recado(d.titulo + ' atualizada.'); }
    } catch (e) { recado(e.message, true); } finally { botao.disabled = false; }
  }

  function blocoDeTexto(texto) {
    return h('div', { class: 'bloco' }, h('pre', null, h('code', null, texto)),
      h('div', { class: 'bloco-acoes' }, h('button', { type: 'button', dataset: { acao: 'copiar' } }, 'copiar')));
  }

  function irParaAncora(nome) {
    if (!E.doc || !nome) return;
    const el = acharAncora(E.doc.raiz, nome);
    if (el) el.scrollIntoView({ block: 'start' });
  }

  function migalhas(d, caminho) {
    const partes = [h('span', { class: 'sep' }, '/'), h('a', { href: rotaDoc(d.id, '') }, d.titulo)];
    if (caminho) partes.push(h('span', { class: 'sep' }, '/'), h('span', { class: 'arquivo', title: caminho }, caminho));
    $('j-migalhas').replaceChildren(...partes);
  }

  function renderLateral(d, doc) {
    const lateral = $('j-lateral');
    const p = progresso(d.id);
    const partes = [
      h('h2', null, 'Disciplina'),
      h('ul', null,
        h('li', { class: doc && doc.caminho === d.inicio ? 'atual' : '' }, h('a', { href: rotaDoc(d.id, '') }, 'Início do roteiro')),
        p.ultima && p.ultima !== d.inicio && (!doc || doc.caminho !== p.ultima)
          && h('li', null, h('a', { href: rotaDoc(d.id, p.ultima) }, 'Onde parei: ' + p.ultima)),
        h('li', null, h('button', { type: 'button', onclick: (ev) => atualizarDisciplina(d, ev.currentTarget) }, 'Atualizar (git pull)'))),
    ];
    if (doc && doc.sumario.length) {
      partes.push(h('h2', null, 'Nesta página'), h('ul', null, doc.sumario.map((s) =>
        h('li', { class: 'n' + s.nivel }, h('a', { href: rotaDoc(d.id, doc.caminho, s.id), dataset: { tipo: 'ancora', ancora: s.id } }, s.texto)))));
    }
    if (doc && doc.videos.length) {
      partes.push(h('h2', null, 'Vídeos desta página'), h('ul', { id: 'j-lista-videos' }, doc.videos.map((v, i) =>
        h('li', null, h('button', { type: 'button', dataset: { video: String(i) }, onclick: () => tocar(v) }, v.titulo)))));
    }
    partes.push(h('p', { class: 'nota' }, 'Arquivos em ', h('code', null, d.caminho)));
    lateral.replaceChildren(...partes);
    lateral.hidden = false;
  }

  /** Marca no roteiro o que o aluno ja viu ou concluiu. */
  function marcarFeitos() {
    if (!E.doc) return;
    const p = progresso(E.doc.id);
    const concluidas = new Set(p.concluidas || []);
    const vistos = new Set(p.videos || []);
    for (const a of E.doc.raiz.querySelectorAll('a.interno[data-caminho]')) a.classList.toggle('concluida', concluidas.has(a.dataset.caminho));
    for (const a of E.doc.raiz.querySelectorAll('a.video')) {
      const v = E.doc.videos[Number(a.dataset.video)];
      a.classList.toggle('visto', !!v && vistos.has(v.chave));
    }
    const lista = $('j-lista-videos');
    if (lista) for (const b of lista.querySelectorAll('button')) {
      const v = E.doc.videos[Number(b.dataset.video)];
      b.classList.toggle('visto', !!v && vistos.has(v.chave));
    }
  }

  /**
   * Onde o bloco roda: o comando da disciplina que abre esse lugar, e com que parametros.
   *   oltp -> psql-oltp     bash-oltp -> bash-oltp     (alvo com esse nome)
   *   replica1 -> psql n=replica1     bash-replica1 -> bash n=replica1     desligado-x -> bash-desligado n=x
   * Se o psql/bash da disciplina nao tem `n`, so ha um lugar: e nele.
   * O que apaga ou sobe containers nao abre por aqui: so pelo painel, que confirma e avisa.
   */
  function acharDestino(nome) {
    const acha = (n) => (E.alvos || []).find((a) => a.nome === n && !a.perigoso && !a.sobe && !a.parametros.some((p) => p.obrigatorio));
    const direto = acha(nome) || acha('psql-' + nome);
    if (direto) return { alvo: direto, parametros: {}, rotulo: direto.nome };
    const m = /^(bash|desligado)-(.+)$/.exec(nome);
    const alvo = acha(!m ? 'psql' : m[1] === 'bash' ? 'bash' : 'bash-desligado');
    if (!alvo) return null;
    const no = m ? m[2] : nome;
    const temNo = alvo.parametros.some((p) => p.nome === 'n');
    return { alvo, parametros: temNo ? { n: no } : {}, rotulo: temNo ? alvo.nome + ' (' + no + ')' : alvo.nome };
  }

  function marcarDestinos() {
    if (!E.doc || E.comandosDe !== E.doc.id) return;
    for (const b of E.doc.raiz.querySelectorAll('button[data-destino]')) {
      const d = acharDestino(b.dataset.destino);
      b.hidden = !d;
      if (d) { b.textContent = 'no ' + d.rotulo; b.title = 'Cola em ' + d.rotulo + '; você confere e aperta Enter'; }
    }
  }

  function renderPe() {
    const pe = $('j-pe');
    if (!pe || !E.doc) return;
    const { id, caminho } = E.doc;
    const feita = (progresso(id).concluidas || []).includes(caminho);
    pe.replaceChildren(
      h('button', { class: feita ? 'botao-2' : 'botao', type: 'button', onclick: async () => {
        try {
          E.inicio.progresso[id] = await api('PUT', 'progresso/' + encodeURIComponent(id), { concluida: { caminho, valor: !feita } });
          renderPe();
        } catch (e) { recado(e.message, true); }
      } }, feita ? 'Desmarcar' : 'Marcar esta página como concluída'),
      feita ? 'Página concluída. Ela aparece com ✓ nos roteiros que apontam para cá.' : '');
  }

  // ----------------------------------------------------------------- video
  function tocar(v) {
    E.video = v;
    const caixa = $('j-video');
    caixa.replaceChildren(
      h('div', { class: 'video-barra' },
        h('span', { class: 'titulo', title: v.titulo }, v.titulo),
        h('a', { class: 'botao-leve', href: v.url, target: '_blank', rel: 'noopener noreferrer' }, 'YouTube ↗'),
        h('button', { class: 'botao-leve', type: 'button', onclick: fecharVideo, 'aria-label': 'Fechar o vídeo' }, 'fechar')),
      h('div', { class: 'video-quadro' }, h('iframe', {
        src: urlDoPlayer(v), title: v.titulo,
        allow: 'autoplay; encrypted-media; picture-in-picture; fullscreen',
        referrerpolicy: 'strict-origin-when-cross-origin',
      })));
    caixa.hidden = false;
    mostrarBancada();
    if (E.doc) {
      const id = E.doc.id;
      api('PUT', 'progresso/' + encodeURIComponent(id), { video: v.chave })
        .then((p) => { E.inicio.progresso[id] = p; marcarFeitos(); }).catch(() => {});
    }
  }

  function fecharVideo() {
    E.video = null;
    $('j-video').replaceChildren();
    $('j-video').hidden = true;
    ajustarTerminal();
  }

  // -------------------------------------------------------------- comandos
  async function renderComandos(d) {
    const caixa = $('j-comandos');
    const id = d && d.instalada ? d.id : null;
    if (E.comandosDe === id) return;
    E.comandosDe = id;
    caixa.hidden = true;
    caixa.replaceChildren();
    E.psql = [];
    E.alvos = [];
    E.sobe = new Set();
    renderEstado();
    document.body.classList.remove('tem-psql');
    if (!id) return;
    let dados;
    try { dados = await api('GET', 'disciplinas/' + encodeURIComponent(id) + '/comandos'); } catch { return; }
    if (E.comandosDe !== id || !dados.alvos.length) return;
    E.alvos = dados.alvos;
    marcarDestinos();
    E.sobe = new Set(dados.alvos.filter((a) => a.sobe).map((a) => a.nome));
    E.psql = dados.alvos.filter((a) => /^psql\b/.test(a.nome) && !a.parametros.some((p) => p.obrigatorio));
    document.body.classList.toggle('tem-psql', E.psql.length > 0);
    const lista = h('div', { class: 'comandos-lista' });
    let grupo = null;
    // o padrao das disciplinas: `make status` (onde eu parei?) e `make conferir` (fiz certo?)
    const acompanhar = ['status', 'conferir', 'progresso'].map((n) => dados.alvos.find((x) => x.nome === n)).filter(Boolean);
    if (dados.origem === 'Makefile' && acompanhar.length) {
      lista.append(h('div', { class: 'comandos-grupo' }, 'onde eu parei? fiz certo?'), ...acompanhar.map((x) => linhaDeComando(id, x)));
      lista.append(h('div', { class: 'comandos-grupo' }, 'todos os comandos'));
    }
    for (const a of dados.alvos) {
      if (dados.origem === 'Makefile' && acompanhar.includes(a)) continue;
      if (a.grupo !== grupo) { grupo = a.grupo; if (grupo) lista.append(h('div', { class: 'comandos-grupo' }, grupo)); }
      lista.append(linhaDeComando(id, a));
    }
    const detalhes = h('details', { open: memoria.ler('comandos', true) },
      h('summary', { class: 'comandos-titulo' }, h('b', null, 'Comandos'),
        dados.origem === 'Makefile' ? ' do Makefile desta disciplina' : ' do docker compose'),
      lista);
    detalhes.addEventListener('toggle', () => { memoria.gravar('comandos', detalhes.open); ajustarTerminal(); });
    caixa.append(detalhes);
    caixa.hidden = false;
    ajustarTerminal();
  }

  function linhaDeComando(id, a) {
    const texto = a.comando || 'make ' + a.nome;
    const rodar = async (parametros) => {
      if (a.perigoso && !window.confirm(texto + '\n\n' + a.descricao + '\n\nRodar mesmo assim?')) return;
      try { await abrirComAviso({ tipo: 'comando', disciplina: id, alvo: a.nome, parametros }); }
      catch (e) { recado(e.message, true); }
    };
    const botao = h('button', { class: 'comando' + (a.perigoso ? ' perigoso' : ''), type: 'button', title: texto },
      h('span', { class: 'nome' }, a.nome), h('span', { class: 'descricao' }, a.descricao));
    if (!a.parametros.length) {
      botao.addEventListener('click', () => rodar({}));
      return botao;
    }
    // "(make conferir e=3)" na descricao vira a dica do campo e
    const exemplo = (nome) => { const m = new RegExp('\\b' + nome + '=([^\\s),;|]+)').exec(a.descricao); return m ? 'ex.: ' + m[1] : nome; };
    const campos = a.parametros.map((p) => h('input', {
      name: p.nome, placeholder: exemplo(p.nome), required: p.obrigatorio,
      'aria-label': p.nome, autocomplete: 'off', spellcheck: 'false',
    }));
    const form = h('div', { class: 'comando-form', hidden: true }, 'make ' + a.nome,
      a.parametros.map((p, i) => [' ' + p.nome + '=', campos[i]]),
      h('button', { class: 'botao-2', type: 'button', onclick: () => enviar() }, 'rodar'));
    const enviar = () => {
      const valores = {};
      for (const c of campos) {
        if (c.required && !c.value.trim()) { c.focus(); return; }
        if (c.value.trim()) valores[c.name] = c.value.trim();
      }
      rodar(valores);
    };
    for (const c of campos) c.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') enviar(); });
    botao.addEventListener('click', () => { form.hidden = !form.hidden; if (!form.hidden) campos[0].focus(); ajustarTerminal(); });
    return h('div', null, botao, form);
  }

  // ------------------------------------------------------------- terminais
  const T = { mapa: new Map(), ativa: null };
  const TEMA = {
    background: '#00000000', foreground: '#d7dde3', cursor: '#6fe0cd', selectionBackground: '#3b4a5a',
    black: '#1b2026', red: '#f08a80', green: '#7fd49a', yellow: '#e5c07b', blue: '#7fb4f0', magenta: '#c9a0f0',
    cyan: '#6fe0cd', white: '#d7dde3', brightBlack: '#6b7682', brightRed: '#ff9d94', brightGreen: '#98e6b0',
    brightYellow: '#f2d49a', brightBlue: '#9cc6f7', brightMagenta: '#d9b8f7', brightCyan: '#8ff0df', brightWhite: '#ffffff',
  };

  function bytes(b64) {
    const bruto = atob(b64);
    const saida = new Uint8Array(bruto.length);
    for (let i = 0; i < bruto.length; i++) saida[i] = bruto.charCodeAt(i);
    return saida;
  }

  function garantirSessao(s) {
    let r = T.mapa.get(s.id);
    if (r) { if (r.info.viva) Object.assign(r.info, s); pintarAba(r); return r; }   // resposta atrasada nao ressuscita aba terminada
    const tela = h('div', { class: 'tela' });
    $('j-telas').append(tela);
    $('j-telas-vazio').hidden = true;
    const term = new Terminal({
      fontFamily: getComputedStyle(document.documentElement).getPropertyValue('--mono').trim() || 'monospace',
      fontSize: 13, lineHeight: 1.15, cursorBlink: true, scrollback: 8000, allowTransparency: true, theme: TEMA,
    });
    const fit = new FitAddon.FitAddon();
    term.loadAddon(fit);
    term.open(tela);
    r = { info: { ...s }, term, fit, tela, aba: null, fila: '', enviando: false, pronta: null, avisar: null };
    r.pronta = new Promise((ok) => { r.avisar = ok; });
    r.fim = new Promise((ok) => { r.acabou = ok; });
    term.onData((dados) => digitar(r, dados));
    term.onResize(({ cols, rows }) => {
      if (r.info.viva) api('POST', 'sessoes/' + r.info.id + '/tamanho', { cols, linhas: rows }).catch(() => {});
    });
    r.aba = h('div', { class: 'aba', role: 'tab' },
      h('button', { class: 'rotulo', type: 'button', onclick: () => ativar(s.id) }),
      h('span', { class: 'estado', 'aria-hidden': 'true' }),
      h('button', { class: 'fechar', type: 'button', 'aria-label': 'Fechar este terminal', onclick: () => fecharSessao(s.id) }, '×'));
    $('j-abas').append(r.aba);
    T.mapa.set(s.id, r);
    pintarAba(r);
    return r;
  }

  /** `make conferir` sai com codigo diferente de zero quando ha item pendente: e resultado, nao falha. */
  const pendente = (info) => !info.viva && info.codigo > 0 && info.codigo < 126 && /^make conferir\b/.test(info.titulo);

  function pintarAba(r) {
    const { info } = r;
    const d = info.disciplina && disciplina(info.disciplina);
    r.aba.querySelector('.rotulo').textContent = info.titulo;
    r.aba.title = info.titulo + (d ? ' · ' + d.titulo : '');
    r.aba.classList.toggle('ativa', T.ativa === info.id);
    r.aba.classList.toggle('ok', !info.viva && info.codigo === 0);
    r.aba.classList.toggle('pendente', pendente(info));
    r.aba.classList.toggle('falhou', !info.viva && info.codigo !== 0 && !pendente(info));
    r.aba.querySelector('.estado').textContent = info.viva ? '' : (info.codigo === 0 ? '✓' : (pendente(info) ? '!' : '✗'));
    r.aba.setAttribute('aria-selected', String(T.ativa === info.id));
  }

  function ativar(id) {
    if (!T.mapa.has(id)) return;
    T.ativa = id;
    for (const r of T.mapa.values()) { r.tela.classList.toggle('ativa', r.info.id === id); pintarAba(r); }
    const r = T.mapa.get(id);
    r.aba.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    ajustarTerminal();
    r.term.focus();
  }

  function removerSessao(id) {
    const r = T.mapa.get(id);
    if (!r) return;
    r.term.dispose();
    r.tela.remove();
    r.aba.remove();
    T.mapa.delete(id);
    if (T.ativa === id) {
      T.ativa = null;
      const resto = [...T.mapa.keys()];
      if (resto.length) ativar(resto[resto.length - 1]);
    }
    $('j-telas-vazio').hidden = T.mapa.size > 0;
  }

  async function fecharSessao(id) {
    try { await api('DELETE', 'sessoes/' + id); } catch { /* ja nao existe */ }
    removerSessao(id);
  }

  /** O que o aluno digita vai em ordem: um POST por vez, juntando o que chegar no meio. */
  async function digitar(r, dados) {
    if (!r.info.viva) return;
    r.fila += dados;
    if (r.enviando) return;
    r.enviando = true;
    try {
      while (r.fila) {
        const lote = r.fila;
        r.fila = '';
        await api('POST', 'sessoes/' + r.info.id + '/entrada', undefined, lote);
      }
    } catch { r.fila = ''; }
    finally { r.enviando = false; }
  }

  let ajusteMarcado = false;
  function ajustarTerminal() {
    if (ajusteMarcado) return;
    ajusteMarcado = true;
    requestAnimationFrame(() => {
      ajusteMarcado = false;
      const r = T.mapa.get(T.ativa);
      const caixa = $('j-telas');
      if (!r || caixa.clientWidth < 80 || caixa.clientHeight < 40) return;
      try { r.fit.fit(); } catch { /* ainda sem medida */ }
    });
  }

  function tamanhoAtual() {
    const r = T.mapa.get(T.ativa);
    return r ? { cols: r.term.cols, linhas: r.term.rows } : { cols: 100, linhas: 24 };
  }

  /** Saida do processo na tela; de quebra, anota se o terminal aceita colagem em bloco. */
  function receber(r, d) {
    r.term.write(bytes(d), () => { if (r.term.modes.bracketedPasteMode) r.aceitouBloco = true; });
  }

  async function abrirSessao(pedido) {
    const s = await api('POST', 'sessoes', { ...pedido, ...tamanhoAtual() });
    const r = garantirSessao(s);
    mostrarBancada();
    ativar(s.id);
    return r;
  }

  /**
   * Cola o bloco. Quem aceita colagem em bloco (psql e bash atuais) recebe tudo de uma vez e o aluno
   * aperta Enter. Sem isso, cada quebra de linha e um Enter, e ha dois casos:
   *   - o terminal ja aceitou antes: agora esta ocupado (comando rodando, paginador, senha): avisa;
   *   - nunca aceitou: a disciplina (ou o shell) le linha a linha: avisa uma vez por terminal.
   */
  async function colarQuandoPronto(r, texto, novo) {
    const limpo = texto.replace(/\s+$/, '');
    const pronto = () => r.term.modes.bracketedPasteMode;
    const espera = novo ? 4000 : r.aceitouBloco ? 2000 : 0;
    for (let t = 0; t < espera && r.info.viva && !pronto(); t += 100) await new Promise((ok) => setTimeout(ok, 100));
    if (!r.info.viva) return;
    if (!pronto() && limpo.includes('\n') && !(r.linhaALinha && !r.aceitouBloco)) {
      const ok = r.aceitouBloco
        ? await confirmarColar('Este terminal está ocupado', 'Ele pode estar rodando um comando, mostrando um resultado longo (aperte q para sair dele) ou pedindo uma senha. Se colar agora, cada linha executa assim que entra.', 'Colar mesmo assim')
        : await confirmarColar('Neste terminal o bloco executa ao colar', 'Aqui cada linha roda assim que entra, sem esperar o Enter. Leia o bloco antes. Este aviso só aparece uma vez neste terminal.', 'Colar e executar');
      if (!ok || !r.info.viva) return;
      if (!r.aceitouBloco) r.linhaALinha = true;
    }
    r.term.paste(limpo);
    r.term.focus();
  }

  function confirmarColar(titulo, texto, verbo) {
    const dlg = $('j-dialogo');
    return new Promise((ok) => {
      let sim = false;
      dlg.replaceChildren(
        h('h2', null, titulo),
        h('p', null, texto),
        h('div', { class: 'acoes' },
          h('button', { class: 'botao', type: 'button', onclick: () => dlg.close() }, 'Não colar'),
          h('button', { class: 'botao-2', type: 'button', onclick: () => { sim = true; dlg.close(); } }, verbo)));
      dlg.addEventListener('close', () => ok(sim), { once: true });
      dlg.showModal();
    });
  }

  async function colarNoTerminal(texto) {
    const id = E.doc ? E.doc.id : null;
    const sobe = /\bcompose\b[^\n]*\bup\b/.test(texto) || [...texto.matchAll(/\bmake\s+([\w.-]+)/g)].some((m) => E.sobe.has(m[1]));
    if (id && sobe) {
      try {
        const { aviso } = await api('GET', 'disciplinas/' + encodeURIComponent(id) + '/aviso');
        if (aviso) {
          const escolha = await perguntar(id, aviso, 'Colar');
          if (!escolha) return;
          if (escolha === 'parar') await pararTodas(aviso.outras);
        }
      } catch (e) { recado(e.message, true); return; }
    }
    const serve = (r) => r && r.info.viva && r.info.tipo === 'shell' && r.info.disciplina === id;
    let r = T.mapa.get(T.ativa);
    if (!serve(r)) r = [...T.mapa.values()].reverse().find(serve);
    const novo = !r;
    try {
      if (!r) {
        r = await abrirSessao({ tipo: 'shell', disciplina: id });
        await Promise.race([r.pronta, new Promise((ok) => setTimeout(ok, 2500))]);
        await new Promise((ok) => setTimeout(ok, 250));   // deixa o prompt aparecer
      }
      mostrarBancada();
      ativar(r.info.id);
      await colarQuandoPronto(r, texto, novo);
    } catch (e) { recado(e.message, true); }
  }

  /** No psql, um SELECT sem `;` (o que vai para o Metabase, por exemplo) ficaria esperando o resto. */
  function fecharSql(texto) {
    const nu = texto.replace(/--[^\n]*/g, '').trimEnd();
    const ultima = nu.split('\n').pop();
    if (!nu || nu.endsWith(';') || /^\s*\\/.test(ultima) || /\\(?:g|gx|gset|gexec|watch)\b[^\n]*$/.test(ultima)) return texto;
    return texto.trimEnd() + '\n;';
  }

  /** Cola no lugar certo (psql do banco, terminal do container); abre se ainda nao estiver aberto. */
  async function colarEm({ alvo, parametros, rotulo }, texto) {
    if (/^psql\b/.test(alvo.nome)) texto = fecharSql(texto);
    const id = E.doc.id;
    // o titulo tem de ser igual: `make psql` nao serve para quem pediu `make psql n=replica1`, nem o contrario
    const titulo = alvo.comando ? alvo.nome : ['make', alvo.nome, ...Object.entries(parametros).map(([n, v]) => n + '=' + v)].join(' ');
    let r = [...T.mapa.values()].reverse().find((x) => x.info.viva && x.info.disciplina === id && x.info.titulo === titulo);
    const novo = !r;
    try {
      if (!r) {
        r = await abrirSessao({ tipo: 'comando', disciplina: id, alvo: alvo.nome, parametros });
        await Promise.race([r.pronta, new Promise((ok) => setTimeout(ok, 5000))]);
        await new Promise((ok) => setTimeout(ok, 900));
        if (!r.info.viva) { recado(rotulo + ' não abriu. Suba o ambiente em Comandos e tente de novo.', true); return; }
      }
      mostrarBancada();
      ativar(r.info.id);
      await colarQuandoPronto(r, texto, novo);
    } catch (e) { recado(e.message, true); }
  }

  /** Cola SQL num psql aberto desta disciplina; se so ha um psql possivel, abre. */
  async function colarNoPsql(texto) {
    texto = fecharSql(texto);
    const id = E.doc.id;
    const serve = (r) => r && r.info.viva && r.info.disciplina === id && /\bpsql/.test(r.info.titulo);
    let r = T.mapa.get(T.ativa);
    if (!serve(r)) {
      const abertos = [...T.mapa.values()].filter(serve);
      if (abertos.length > 1) { recado('Há mais de um psql aberto: escolha a aba do banco certo e clique de novo.'); return; }
      r = abertos[0];
    }
    const novo = !r;
    try {
      if (!r) {
        if (E.psql.length !== 1) {
          recado('Esta disciplina tem mais de um banco. Abra em Comandos: ' + E.psql.map((a) => a.nome).join(' ou ') + ', e clique de novo.');
          return;
        }
        r = await abrirSessao({ tipo: 'comando', disciplina: id, alvo: E.psql[0].nome, parametros: {} });
        await Promise.race([r.pronta, new Promise((ok) => setTimeout(ok, 5000))]);
        await new Promise((ok) => setTimeout(ok, 700));   // banner e prompt do psql
        if (!r.info.viva) { recado('O psql não abriu. Suba o ambiente em Comandos e tente de novo.', true); return; }
      }
      mostrarBancada();
      ativar(r.info.id);
      await colarQuandoPronto(r, texto, novo);
    } catch (e) { recado(e.message, true); }
  }

  function aoTerminar(r) {
    const { info } = r;
    r.term.write('\r\n\x1b[2m[' + (info.codigo === 0 ? 'terminou' : (pendente(info) ? 'conferência terminou: veja acima o que falta' : 'terminou com erro: código ' + info.codigo)) + ']\x1b[0m\r\n');
    if (info.tipo === 'instalar') {
      const d = disciplina(info.disciplina);
      if (info.codigo === 0) recado((d ? d.titulo : 'Disciplina') + ' instalada.');
      else recado('Não consegui baixar ' + (d ? d.titulo : 'a disciplina') + '. O motivo está no terminal.', true);
    }
    if (info.tipo === 'parar' && info.codigo === 0) recado((disciplina(info.disciplina) || { titulo: 'Disciplina' }).titulo + ' parada. Os dados continuam guardados.');
    if (info.tipo !== 'shell') { recarregarInicio(); atualizarNoAr(); }
  }

  function ligarEventos() {
    const fonte = new EventSource('/api/eventos');
    fonte.onopen = () => servidorFora(false);
    fonte.onerror = () => {
      servidorFora(true);
      if (fonte.readyState === EventSource.CLOSED) setTimeout(ligarEventos, 3000);
    };
    fonte.onmessage = (m) => {
      const e = JSON.parse(m.data);
      if (e.t === 'retrato') {
        const existentes = new Set(e.sessoes.map((s) => s.id));
        for (const id of [...T.mapa.keys()]) if (!existentes.has(id)) removerSessao(id);
        for (const s of e.sessoes) {
          const { d, ...info } = s;
          const r = garantirSessao(info);
          r.term.reset();
          if (d) receber(r, d);
          r.avisar();
          if (!info.viva) r.acabou(info.codigo);
        }
        if (!T.ativa && T.mapa.size) ativar([...T.mapa.keys()].pop());
        atualizarBancada();
      } else if (e.t === 'abriu') {
        garantirSessao(e.sessao);
        if (!T.ativa) ativar(e.sessao.id);
        atualizarBancada();
      } else if (e.t === 'saida') {
        const r = T.mapa.get(e.s);
        if (r) { receber(r, e.d); r.avisar(); }
      } else if (e.t === 'fim') {
        const r = T.mapa.get(e.s);
        if (r && r.info.viva) { r.info.viva = false; r.info.codigo = e.codigo; pintarAba(r); r.acabou(e.codigo); aoTerminar(r); }
      } else if (e.t === 'fechou') {
        removerSessao(e.s);
      }
    };
  }

  // ---------------------------------------------------------------- no ar
  // Regra da Jornada: uma disciplina por vez. Nada e proibido, mas o aluno
  // sempre ve o que esta rodando e e avisado antes de subir a segunda.
  const plural = (n, um, varios) => n + ' ' + (n === 1 ? um : varios);
  const emLista = (nomes) => (nomes.length < 2 ? nomes.join('') : nomes.slice(0, -1).join(', ') + ' e ' + nomes[nomes.length - 1]);
  const gb = (n) => String(n).replace('.', ',') + ' GB';

  let noArAntes = '';
  async function atualizarNoAr() {
    try { E.noar = await api('GET', 'agora'); } catch { return; }
    const retrato = JSON.stringify([E.noar.docker, E.noar.disciplinas, E.noar.outros]);
    if (retrato === noArAntes) return;     // nada mudou: nao mexe na tela
    noArAntes = retrato;
    renderNoAr();
    if (E.inicio) {
      for (const d of E.inicio.disciplinas) {
        const x = E.noar.disciplinas.find((y) => y.id === d.id && y.aqui);
        d.containers = x ? x.no_ar : 0;
      }
      if (E.rota.tela === 'inicio') renderInicio();
    }
  }

  function ativas() { return E.noar ? E.noar.disciplinas.filter((d) => d.no_ar || d.subindo) : []; }

  function renderNoAr() {
    const { docker, disciplinas, outros, memoria_livre_gb: livre } = E.noar;
    const lista = ativas();
    const caidas = disciplinas.filter((d) => d.caidos);
    const botao = $('j-noar');
    botao.className = 'noar' + (!docker || lista.length > 1 || caidas.length ? ' alerta' : (lista.length ? ' ligado' : ''));
    botao.textContent = !docker ? 'Docker desligado'
      : lista.length > 1 ? plural(lista.length, 'disciplina', 'disciplinas') + ' no ar'
      : caidas.length ? caidas[0].titulo + ': ' + plural(caidas[0].caidos, 'container caiu', 'containers caíram')
      : lista.length ? lista[0].titulo + (lista[0].subindo ? ' subindo…' : ' no ar')
      : 'Nada no ar';

    const painel = $('j-noar-painel');
    painel.replaceChildren(
      h('h2', null, 'O que está rodando na sua máquina'),
      !docker ? h('p', { class: 'noar-nota' }, 'O Docker não está respondendo. Ligue-o antes de subir uma disciplina.')
        : !disciplinas.length ? h('p', { class: 'noar-nota' }, 'Nenhuma disciplina no ar. Para subir uma, abra-a e use Comandos.') : '',
      ...disciplinas.map((d) => h('div', { class: 'noar-item' },
        h('header', null, h('a', { href: rotaDoc(d.id, ''), onclick: () => abrirPainel(false) }, d.titulo),
          d.no_ar ? h('button', { class: 'botao-2', type: 'button', onclick: () => pararDisciplina(d.id).catch((e) => recado(e.message, true)) }, 'Parar') : null),
        !d.aqui && h('p', { class: 'noar-nota' }, 'Subida de outra pasta: ' + d.pasta),
        d.subindo && h('p', { class: 'noar-nota' }, 'Subindo: acompanhe no terminal.'),
        d.caidos > 0 && h('p', { class: 'noar-nota' }, 'Há container que caiu. Veja o motivo com o comando logs da disciplina, ou docker logs e o nome dele.'),
        h('ul', null, d.containers.map((c) => h('li', null, h('code', null, c.nome),
          h('span', { class: c.caiu || /problema/.test(c.texto) ? 'ruim' : null }, c.texto),
          c.portas.map((p) => (p.web && c.ligado
            ? h('a', { href: 'http://localhost:' + p.maquina, target: '_blank', rel: 'noopener noreferrer' }, 'localhost:' + p.maquina)
            : h('span', null, 'porta ' + p.maquina)))))))),
      h('p', { class: 'noar-nota' },
        outros ? plural(outros, 'outro container no ar não é', 'outros containers no ar não são') + ' da Jornada. ' : '',
        livre != null ? 'Memória livre: ' + gb(livre) + '. ' : '',
        'Parar mantém os seus dados.'));

    const faixa = $('j-faixa');
    faixa.hidden = lista.length < 2;
    if (lista.length > 1) {
      faixa.replaceChildren(
        h('span', null, h('strong', null, plural(lista.length, 'disciplina', 'disciplinas') + ' no ar ao mesmo tempo'), ': ' + emLista(lista.map((d) => d.titulo))
          + '. O recomendado é uma por vez, porque elas disputam memória e portas.'),
        ...lista.filter((d) => d.no_ar).map((d) => h('button', { class: 'botao-2', type: 'button', onclick: () => pararDisciplina(d.id).catch((e) => recado(e.message, true)) }, 'Parar ' + d.titulo)));
    }
    renderEstado();
    ajustarTerminal();
  }

  /** Uma linha na bancada: a disciplina aberta esta no ar? Ha outra no ar? */
  function renderEstado() {
    const el = $('j-estado');
    const d = E.comandosDe && disciplina(E.comandosDe);
    if (!d || !E.noar || !E.noar.docker || d.docker === false) { el.hidden = true; return; }
    const esta = E.noar.disciplinas.find((x) => x.id === d.id && x.aqui);
    const outras = ativas().filter((x) => x !== esta);
    el.className = 'estado-disciplina' + (outras.length || (esta && esta.caidos) ? ' alerta' : '');
    const situacao = !esta || (!esta.no_ar && !esta.subindo && !esta.caidos) ? 'parada'
      : esta.subindo ? 'subindo…'
      : (esta.no_ar ? 'no ar, ' + plural(esta.no_ar, 'container', 'containers') : 'parada')
        + (esta.caidos ? ', ' + plural(esta.caidos, 'container caiu', 'containers caíram') : '');
    el.replaceChildren(h('span', { class: 'cresce' }, h('b', null, d.titulo + ': '), situacao,
      outras.length ? '. Também no ar: ' + emLista(outras.map((x) => x.titulo + (x.aqui ? '' : ' (outra pasta)'))) + '.' : ''),
      esta && esta.no_ar ? h('button', { class: 'botao-leve', type: 'button', onclick: () => pararDisciplina(d.id).catch((e) => recado(e.message, true)) }, 'parar') : '',
      h('button', { class: 'botao-leve', type: 'button', dataset: { noar: '1' }, onclick: () => abrirPainel(true) }, 'ver tudo'));
    el.hidden = false;
  }

  function abrirPainel(aberto) {
    $('j-noar-painel').hidden = !aberto;
    $('j-noar').setAttribute('aria-expanded', String(aberto));
  }

  async function pararDisciplina(id) {
    let r;
    try { r = await abrirSessao({ tipo: 'parar', disciplina: id }); }
    catch (e) { if (e.dados && e.dados.parada) return; throw e; }
    const codigo = await r.fim;
    await atualizarNoAr();
    if (codigo !== 0) throw new Error('Não consegui parar a disciplina. O motivo está no terminal.');
  }

  async function pararTodas(outras) {
    for (const id of new Set(outras.filter((o) => o.no_ar).map((o) => o.id))) await pararDisciplina(id);
  }

  /** A integracao que junta as duas disciplinas, em qualquer ordem: { dono, com, roteiro } ou null. */
  function integracaoEntre(a, b) {
    for (const [dono, outra] of [[a, b], [b, a]]) {
      const d = disciplina(dono);
      if (d && d.integracao && d.integracao.com === outra && disciplina(outra)) return { dono, com: outra, roteiro: d.integracao.roteiro };
    }
    return null;
  }

  /** Mostra o que o aluno precisa saber. Devolve 'parar', 'seguir' ou null (desistiu). */
  function perguntar(id, aviso, verbo) {
    const d = disciplina(id);
    const dlg = $('j-dialogo');
    const { outras, portas, memoria } = aviso;
    const podeParar = outras.length && outras.every((o) => o.no_ar && !o.subindo);
    const nomes = emLista(outras.map((o) => o.titulo + (o.aqui ? '' : ' (de ' + o.pasta + ')')));
    // a excecao a "uma por vez": a integracao entre duas disciplinas (catalogo.json, campo integracao)
    const par = outras.map((o) => integracaoEntre(id, o.id)).find(Boolean);
    const naIntegracao = par && (progresso(par.dono).ultima || '') === par.roteiro;
    return new Promise((ok) => {
      let escolha = null;
      const opcao = (valor, texto, classe) => h('button', { class: classe, type: 'button', onclick: () => { escolha = valor; dlg.close(); } }, texto);
      dlg.replaceChildren(
        h('h2', null, outras.length ? 'Já há outra disciplina no ar' : 'Antes de subir ' + d.titulo),
        ...(outras.length ? [
          h('p', null, h('strong', null, nomes), outras.some((o) => o.subindo) ? ' ainda está subindo.' : (outras.length > 1 ? ' estão rodando agora.' : ' está rodando agora.')),
          h('p', null, 'O recomendado é uma disciplina por vez: juntas, elas disputam a memória e podem usar as mesmas portas. Parar mantém os seus dados.')] : []),
        ...(par ? [h('p', { class: 'aviso-integracao' }, 'A exceção é a integração de ', h('strong', null, disciplina(par.dono).titulo),
          ' com ', h('strong', null, disciplina(par.com).titulo), ' (', h('code', null, par.roteiro), '): ela precisa das duas no ar. ',
          naIntegracao ? 'Você está nela: escolha ' : 'Se é o que você vai fazer, escolha ', h('strong', null, verbo + ' mesmo assim'), '.')] : []),
        ...(portas.length ? [h('p', null, 'Portas que ' + d.titulo + ' usa e que já estão ocupadas. Enquanto estiverem, parte dela pode não subir:'),
          h('ul', null, portas.map((p) => h('li', null, h('strong', null, String(p.porta)), ': ' + (p.disciplina ? p.disciplina + ' (' + p.quem + ')' : p.quem))))] : []),
        memoria ? h('p', null, d.titulo + ' pede cerca de ' + gb(memoria.precisa) + ' de memória e há ' + gb(memoria.livre) + ' livres. Pode ficar lento ou cair.') : '',
        h('div', { class: 'acoes' },
          naIntegracao ? opcao('seguir', verbo + ' mesmo assim', 'botao') : null,
          podeParar ? opcao('parar', 'Parar ' + emLista(outras.map((o) => o.titulo)) + ' e ' + verbo.toLowerCase(), naIntegracao ? 'botao-2' : 'botao') : null,
          naIntegracao ? null : opcao('seguir', verbo + ' mesmo assim', 'botao-2'),
          opcao(null, 'Cancelar', 'botao-2')));
      dlg.addEventListener('close', () => ok(escolha), { once: true });
      dlg.showModal();
    });
  }

  async function abrirComAviso(pedido) {
    try { return await abrirSessao(pedido); }
    catch (e) {
      const aviso = e.dados && e.dados.aviso;
      if (!aviso) throw e;
      const escolha = await perguntar(pedido.disciplina, aviso, 'Subir');
      if (!escolha) return null;
      if (escolha === 'seguir') return abrirSessao({ ...pedido, ciente: true });
      await pararTodas(aviso.outras);
      return abrirComAviso(pedido);       // confere de novo: pode restar porta ocupada
    }
  }

  function ligarNoAr() {
    $('j-noar').addEventListener('click', () => abrirPainel($('j-noar-painel').hidden));
    document.addEventListener('click', (ev) => {
      if (!ev.target.closest('#j-noar-painel, #j-noar, [data-noar]')) abrirPainel(false);
    });
    document.addEventListener('keydown', (ev) => { if (ev.key === 'Escape') abrirPainel(false); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) atualizarNoAr(); });
    setInterval(() => { if (!document.hidden) atualizarNoAr(); }, 4000);
    atualizarNoAr();
  }

  // --------------------------------------------------------------- bancada
  function atualizarBancada() {
    const automatico = E.rota.tela === 'disciplina' || T.mapa.size > 0 || !!E.video;
    const aberta = E.bancada == null ? automatico : E.bancada;
    $('j-bancada').hidden = !aberta;
    $('j-divisor').hidden = !aberta;
    $('j-alternar-bancada').setAttribute('aria-pressed', String(aberta));
    if (aberta) ajustarTerminal();
  }

  /** Algo novo apareceu na bancada (video, terminal): se o aluno a tinha fechado, volta ao automatico. */
  function mostrarBancada() {
    if (E.bancada === false) { E.bancada = null; memoria.gravar('bancada', null); }
    atualizarBancada();
  }

  function ligarDivisor() {
    const raiz = document.documentElement;
    const guardada = memoria.ler('largura', null);
    if (guardada) raiz.style.setProperty('--largura-bancada', guardada + 'px');
    const divisor = $('j-divisor');
    divisor.addEventListener('pointerdown', (ev) => {
      ev.preventDefault();
      divisor.setPointerCapture(ev.pointerId);
      divisor.classList.add('arrastando');
      const mover = (m) => {
        const largura = Math.max(340, Math.min(window.innerWidth * 0.72, window.innerWidth - m.clientX));
        raiz.style.setProperty('--largura-bancada', Math.round(largura) + 'px');
        ajustarTerminal();
      };
      const soltar = () => {
        divisor.classList.remove('arrastando');
        divisor.removeEventListener('pointermove', mover);
        memoria.gravar('largura', Math.round($('j-bancada').getBoundingClientRect().width));
      };
      divisor.addEventListener('pointermove', mover);
      divisor.addEventListener('pointerup', soltar, { once: true });
      divisor.addEventListener('pointercancel', soltar, { once: true });
    });
  }

  // ------------------------------------------------------------ navegacao
  async function recarregarInicio() {
    try { E.inicio = await api('GET', 'inicio'); } catch { return; }
    for (const r of T.mapa.values()) pintarAba(r);
    const rota = lerRota();
    if (rota.tela === 'inicio') renderInicio();
    else if (!E.doc) navegar();     // estava na tela "instalar esta disciplina"
  }

  function navegar() {
    if (!E.inicio) return;
    E.rota = lerRota();
    if (E.rota.tela === 'inicio') renderInicio(); else renderDisciplina(E.rota);
    atualizarBancada();
  }

  function aoClicarNoConteudo(ev) {
    const botao = ev.target.closest('button[data-acao]');
    if (botao) {
      // o prompt do spark-sql aparece no texto para o aluno saber onde esta, mas nao faz parte do comando
      const codigo = botao.closest('.bloco').querySelector('pre').textContent.replace(/\n+$/, '')
        .replace(/^[ \t]*spark-sql(?: \([\w.]+\))?>[ \t]?/gm, '');
      if (botao.dataset.acao === 'copiar') {
        navigator.clipboard.writeText(codigo).then(() => {
          botao.textContent = 'copiado';
          setTimeout(() => { botao.textContent = 'copiar'; }, 1400);
        }, () => recado('Não consegui copiar: selecione o texto e use Ctrl+C.', true));
      } else if (botao.dataset.acao === 'destino') {
        const destino = acharDestino(botao.dataset.destino);
        if (destino) colarEm(destino, codigo);
      } else if (botao.dataset.acao === 'psql') {
        colarNoPsql(codigo);
      } else {
        colarNoTerminal(codigo.split('\n').map((l) => l.replace(/^\s*\$ /, '')).join('\n'));
      }
      return;
    }
    const a = ev.target.closest('a');
    if (!a || ev.defaultPrevented || ev.button !== 0 || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
    if (a.dataset.tipo === 'video' && E.doc) {
      const v = E.doc.videos[Number(a.dataset.video)];
      if (v) { ev.preventDefault(); tocar(v); }
    } else if (a.dataset.tipo === 'ancora' && E.doc) {
      ev.preventDefault();
      history.replaceState(null, '', rotaDoc(E.doc.id, E.doc.caminho, a.dataset.ancora));
      irParaAncora(a.dataset.ancora);
    }
  }

  async function iniciar() {
    $('j-principal').addEventListener('click', aoClicarNoConteudo);
    $('j-lateral').addEventListener('click', aoClicarNoConteudo);
    $('j-alternar-bancada').addEventListener('click', () => {
      E.bancada = $('j-bancada').hidden;
      memoria.gravar('bancada', E.bancada);
      atualizarBancada();
    });
    $('j-novo-terminal').addEventListener('click', () => {
      const d = E.rota.tela === 'disciplina' && disciplina(E.rota.id);
      abrirSessao({ tipo: 'shell', disciplina: d && d.instalada ? d.id : null }).catch((e) => recado(e.message, true));
    });
    new ResizeObserver(ajustarTerminal).observe($('j-telas'));
    window.addEventListener('hashchange', navegar);
    ligarDivisor();
    try {
      E.inicio = await api('GET', 'inicio');
    } catch (e) {
      $('j-principal').replaceChildren(h('div', { class: 'inicio' }, h('p', { class: 'vazio' }, e.message)));
      return;
    }
    navegar();
    ligarEventos();
    ligarNoAr();
    carregarAmbiente(false);
  }

  iniciar();
})();
