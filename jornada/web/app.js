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

  // O site da Jornada (a vitrine na internet): so leitura. Os dados vem de arquivos que o gerador
  // (python3 -m jornada.site) escreve; nada roda, e o que mudaria algo explica como instalar a Jornada.
  const SITE = window.JORNADA_SITE || null;
  const SO_OLHAR = 'No site da Jornada você só olha. Para fazer, instale a Jornada na sua máquina: é a etapa 1 de Primeiros passos.';
  // O rótulo e o ícone dos tokens de conhecimento (o que o app chamava de "moedas"), num lugar só: trocar o
  // ícone 🪙 depois é uma linha. Nomes internos (classes CSS, rotas, campos de JSON e os códigos CREDITO-) não mudam.
  const TOKEN_ICONE = '🪙';
  // O rótulo antes do nível («<posto> · Júnior»): o título mais alto que a pessoa tem, calculado pelo trabalho.posto (resumo.posto);
  // sem resumo, o padrão. Fica só aqui: o topo, o posto da Liga, o brasão, o cartão para baixar e a carteira usam esta função.
  const POSTO_PADRAO = 'Aspirante';
  const postoDe = (r) => (r && r.posto) || POSTO_PADRAO;
  // o nível escrito ao lado do posto: o título que o Cogno mandou pode passar o da borda do brasão
  const nivelDe = (r) => Math.max((r && r.nivel_titulo) || 0, (r && r.nivel_brasao) || 0);
  // O número do capítulo do Mapa que a pessoa vê: o mesmo da Cronologia (1 «O mundo comum» … 5 «O retorno com o elixir»). O índice interno
  // (t.cap, o id 'cap0' da aba guardada e o campo "modulo" do catálogo, que o Cogno usa) continua de 0 a 4: só a exibição ganha 1.
  const numeroCap = (t) => t.cap + 1;
  const TOKENS = 'tokens de conhecimento';   // a forma longa
  const TOKENS_CURTO = 'tokens';             // onde o espaço é curto
  // O capítulo 6 do Mapa (onde mora A Linhagem; o interruptor segue CAPITULO5_ABERTO): os textos, o ícone e o nome do título que abre, num
  // lugar só. O interruptor é CAPITULO5_ABERTO, no trabalho.py (o servidor e o gerador do site dizem em inicio.linhagem se abre).
  const CAP5 = {
    rota: '#/capitulo6',
    guardioes: 'Guardiões',           // o nome do título (Mestre dos Dados) que abre; pode mudar
    icone: '⛔',                      // bloqueado por falta de permissão
    iconeLiberado: '✔',
    capitulo: 'Capítulo 6',
    titulo: 'O final — e agora?',
    linhagem: 'A Linhagem',
    negado: () => 'sem permissão — somente ' + CAP5.guardioes,   // a saída de terminal, em monoespaçada
    liberado: 'acesso liberado ▶',
  };
  const segmentos = (s) => String(s).split('/').map(encodeURIComponent).join('/');
  function arquivoSite(caminho) {
    const [base, consulta = ''] = caminho.split('?');
    const p = base.split('/').map(decodeURIComponent);
    if (p.length === 1) return 'dados/' + p[0] + '.json';
    if (p[0] === 'disciplinas' && p[2] === 'doc') return 'dados/doc/' + encodeURIComponent(p[1]) + '/' + segmentos(new URLSearchParams(consulta).get('c') || 'README.md') + '.json';
    return null;
  }
  // No site, todo arquivo que a pagina busca leva ?v=<carimbo da geracao> (o gerador poe em JORNADA_SITE.v): o GitHub Pages deixa o
  // navegador guardar por 10 minutos e, sem isso, quem abre logo apos uma publicacao ve o app.js e os dados velhos. No app local, nada muda.
  const versao = (arq) => (SITE && SITE.v ? arq + '?v=' + encodeURIComponent(SITE.v) : arq);
  async function apiSite(metodo, caminho) {
    const arq = metodo === 'GET' && arquivoSite(caminho);
    if (!arq) throw Object.assign(new Error(SO_OLHAR), { status: 403 });
    const r = await fetch(versao(arq));
    if (!r.ok) throw Object.assign(new Error('Este arquivo só abre na Jornada instalada na sua máquina.'), { status: r.status });
    return r.json();
  }
  const rotaEtapa1 = () => '#/d/' + encodeURIComponent((SITE && SITE.etapa1 && SITE.etapa1[0]) || 'jornada_primeiros_passos') + '/' + segmentos((SITE && SITE.etapa1 && SITE.etapa1[1]) || 'README.md');

  const memoria = {
    ler(chave, padrao) { try { const v = localStorage.getItem('jornada.' + chave); return v == null ? padrao : JSON.parse(v); } catch { return padrao; } },
    gravar(chave, valor) { try { localStorage.setItem('jornada.' + chave, JSON.stringify(valor)); } catch { /* modo privado */ } },
  };

  let gravacoes = 0;   // quantas gravacoes do Meu trabalho ja responderam (ver pedirResumo)
  async function api(metodo, caminho, corpo, texto) {
    if (SITE) return apiSite(metodo, caminho);
    const op = { method: metodo, headers: {} };
    if (texto != null) { op.body = texto; op.headers['Content-Type'] = 'text/plain; charset=utf-8'; }
    else if (corpo !== undefined) { op.body = JSON.stringify(corpo); op.headers['Content-Type'] = 'application/json'; }
    let r;
    try { r = await fetch('/api/' + caminho, op); }
    catch { servidorFora(true); throw new Error('A Jornada não está respondendo.'); }
    finally { if (metodo !== 'GET' && caminho.startsWith('trabalho')) gravacoes++; }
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

  /** fica: o aviso que o aluno precisa ler (algo do que colou nao entrou); sai no Fechar ou quando ele cola outro codigo. */
  function recado(texto, erro, fica) {
    const el = h('div', { class: 'recado' + (erro ? ' erro' : '') + (fica ? ' fica' : ''), role: erro ? 'alert' : 'status' }, texto,
      fica ? h('button', { class: 'recado-fechar', type: 'button', onclick: () => el.remove() }, 'Fechar') : null);
    $('j-recados').append(el);
    while ($('j-recados').children.length > 3 && $('j-recados').querySelector('.recado:not(.fica)')) $('j-recados').querySelector('.recado:not(.fica)').remove();
    if (!fica) setTimeout(() => el.remove(), erro ? 9000 : 4500);
  }
  const fecharAvisosQueFicam = () => $('j-recados').querySelectorAll('.recado.fica').forEach((el) => el.remove());

  function servidorFora(fora, semSessao) {
    if (SITE) return;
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
    if (resto === 'evoluir') return { tela: 'evoluir' };
    if (resto === 'moedas' || resto === 'tokens') return { tela: 'moedas' };
    if (resto === 'cronologia') return { tela: 'cronologia' };
    if (resto === CAP5.rota.slice(2)) return { tela: 'capitulo6' };
    if (resto === 'mapa') return { tela: 'mapa' };
    if (resto.startsWith('mapa/')) return { tela: 'mapa', curso: dec(resto.slice(5)) };
    if (resto === 'como') return { tela: 'como' };
    if (resto === 'herois') return { tela: 'herois' };
    if (resto.startsWith('herois/')) return { tela: 'herois', slug: dec(resto.slice(7)) };
    if (SITE && resto === 'entrar') return { tela: 'entrar' };   // o cadastro do aluno no site, com o certificado de aluno
    if (SITE && resto === 'heroi') return { tela: 'heroi' };   // o Certificado de Herói, a partir do código BRASAO- do Cogno
    if (resto === 'liga' || resto.startsWith('liga/')) return { tela: 'liga', sala: resto.slice(5) };
    if (resto.startsWith('t/')) {
      const [id = '', sub = '', c = ''] = resto.slice(2).split('/').filter(Boolean).map(dec);
      return { tela: 'trabalho', id, sub, c };
    }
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
      if (alvo) img.setAttribute('src', SITE ? 'dados/arquivo/' + encodeURIComponent(ctx.id) + '/' + segmentos(alvo) : '/api/disciplinas/' + encodeURIComponent(ctx.id) + '/arquivo?c=' + encodeURIComponent(alvo));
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
        !SITE && rodar && h('button', { type: 'button', class: 'rodar', hidden: true, dataset: { acao: 'destino', destino: rodar } }),
        !SITE && !rodar && lingua.toLowerCase() === 'sql' && h('button', { type: 'button', class: 'rodar so-psql', dataset: { acao: 'psql' }, title: 'Cola a consulta no psql desta disciplina; você confere e aperta Enter' }, 'no psql'),
        !SITE && !rodar && TERMINAL.has(lingua.toLowerCase()) && !clone && h('button', { type: 'button', class: 'rodar', dataset: { acao: 'terminal' }, title: 'Cola o comando no terminal ao lado; você confere e aperta Enter' }, 'no terminal'),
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
    // no fork, a abertura começa só com o nome; o estado conferido no herois.json decide o resto
    const forkAbre = HEROI ? h('span', { class: 'fork-abre' }, 'Esta é a página de ' + HEROI.nome + '. ') : null;
    if (HEROI) comEstadoFork((e) => {
      const q = textosFork(e).qual;
      forkAbre.textContent = e.chave === 'validado'
        ? 'Esta é a página de um Herói da Liga Sudoers, a sua Jornada no nível máximo. '
        : q ? 'Esta é a página de ' + q + '. '
        : 'Esta é a página de ' + HEROI.nome + '. ';
    });
    const heroi = h('div', { class: 'heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      chamadaLiga(),
      h('h1', null, 'Escolha por onde começar'),
      SITE ? h('p', { class: 'abre' }, HEROI
        ? [forkAbre, h('a', { href: rotaEtapa1() }, 'Para fazer a sua, instale a Jornada na sua máquina ▶')]
        : ['Esta é a Jornada de um Mestre dos Dados, com tudo concluído: as jornadas, os roteiros, a Liga e as insígnias. Aqui você só olha. ',
          h('a', { href: rotaEtapa1() }, 'Para fazer, instale a Jornada na sua máquina ▶')])
      : h('p', { class: 'abre' }, instaladas
        ? 'Abra uma disciplina para seguir o roteiro, assistir aos vídeos e rodar os comandos na mesma tela.'
        : 'Cada disciplina é um laboratório que roda na sua máquina. Instale as que for cursar: o roteiro, os vídeos e o terminal ficam na mesma tela.'));
    const caixa = h('div', { class: 'inicio' }, heroi, HEROI ? bannerHeroi(HEROI, { validar: true }) : null,
      SITE && !HEROI ? destaquePrimeirosPassos() : null, SITE ? perguntaIA() : null, painelAluno(), SITE ? null : h('div', { id: 'j-maquina' }));
    // as jornadas, em abas proprias: Fundamentos, as de carreira (cada uma com o seu badge) e os outros laboratorios.
    // Uma disciplina pode estar em mais de uma; a que ainda nao tem repositorio aparece em breve.
    const breve = (E.inicio.em_breve || []).map(itemEmBreve);
    const achar = (id) => disciplinas.find((d) => d.id === id) || breve.find((e) => e.id === id);
    const jornadas = trilhas.map((t) => ({ t, itens: (t.disciplinas || []).map(achar).filter(Boolean) })).filter((j) => j.itens.length);
    if (jornadas.length) caixa.append(painelVisoes(jornadas));
    if (E.inicio.artigos) caixa.append(artigos(E.inicio.artigos, disciplinas));
    caixa.append(chamadaEvoluir());
    caixa.append(h('p', { class: 'inicio-crono' }, h('a', { href: '#/cronologia' }, 'Cronologia da Jornada ▶')));
    caixa.append(h('p', { class: 'abre', style: 'margin-top:34px;font-size:13px' },
      'As disciplinas ficam em ', h('code', null, pasta), '. São repositórios git comuns: você pode abri-los no seu editor.'), criador());
    $('j-principal').replaceChildren(caixa);
    $('j-principal').scrollTop = 0;
    chuva(heroi.querySelector('canvas'));
    renderMaquina();
    renderComandos(null);
  }

  /** Quem criou a Jornada. */
  function criador() {
    return h('p', { class: 'criador' }, 'Criado por ', h('a', { class: 'externo', href: 'https://www.viniciusvale.com/', target: '_blank', rel: 'noopener noreferrer' }, 'Vinicius Vale'), ' · Sudoers AI · ',
      h('a', { href: '#/herois' }, 'A Galeria dos Heróis'), ' · ',
      h('a', { href: '#/evoluir' }, 'Ajude-nos a evoluir'));
  }

  // ------------------------------------------------------------ ajude-nos a evoluir
  const GITHUB = 'https://github.com/sudoers-ai/';
  const GUIA_DISCIPLINA = GITHUB + 'jornada_app/blob/main/CLAUDE.md#como-criar-o-repositório-de-uma-disciplina';

  /** Na tela inicial: o convite para ajudar a Jornada a evoluir. */
  function chamadaEvoluir() {
    return h('section', { class: 'trilha ev-chamada' },
      h('div', { class: 'cresce' },
        h('h2', null, 'Ajude-nos a evoluir'),
        h('p', null, 'A Jornada é aberta. Aponte um erro, crie um chamado, proponha ou construa uma disciplina: a próxima turma agradece.'),
        h('p', { class: 'ev-chamada-jeitos' }, ['🐞 apontar um erro', '🎫 criar um chamado', '🏗️ construir uma disciplina'].map((t) => h('span', null, t)))),
      h('a', { class: 'botao', href: '#/evoluir', style: 'text-decoration:none' }, 'Ver como ajudar ▶'));
  }

  /** Os jeitos de ajudar e o padrao de uma disciplina: na pagina Ajude-nos a evoluir e na sala Evoluir da Liga. */
  function conteudoEvoluir() {
    const ir = (id) => () => { const alvo = document.getElementById(id); if (alvo) alvo.scrollIntoView({ behavior: 'smooth', block: 'start' }); };
    const botaoIr = (texto, id) => h('button', { class: 'ev-ir', type: 'button', onclick: ir(id) }, texto);
    const linkFora = (href, texto) => h('a', { class: 'externo ev-ir', href, target: '_blank', rel: 'noopener noreferrer' }, texto);
    const jeitos = [
      ['🐞', 'Apontar um erro', '5 minutos', 'Comando que não funciona, texto confuso, link quebrado, número que não bate. Abra uma issue no repositório da disciplina com o comando, a saída e o seu sistema (Windows com WSL, Mac ou Linux).', botaoIr('Escolher o repositório ▾', 'ev-repos')],
      ['🧪', 'Testar no seu sistema', 'uma tarde', 'Faça a trilha do zero (make limpar e siga o README) e conte onde travou. Nenhuma disciplina entra no catálogo sem alguém testar no Windows com WSL.', null],
      ['✍️', 'Corrigir você mesmo', '30 minutos', 'Achou o erro e sabe a correção? Faça um fork, corrija num branch e abra um pull request. Tudo entra por pull request, revisado pelo coordenador.', botaoIr('Como mandar ▾', 'ev-mandar')],
      ['🎫', 'Criar um chamado', 'um dia', 'Viveu um problema de verdade no trabalho? Ele pode virar um chamado júnior, pleno ou sênior: o pedido, as 3 dicas e a conferência.', botaoIr('As regras dos chamados ▾', 'ev-chamados')],
      ['🏗️', 'Propor ou construir uma disciplina', '10 minutos ou semanas', 'Falta um assunto? Conte numa issue do jornada_app: o assunto, para quem é e o que se constrói no fim. Quer construir? Siga o padrão abaixo.', h('span', { class: 'ev-acoes' }, linkFora(GITHUB + 'jornada_app/issues/new', 'Propor'), botaoIr('Ver o padrão ▾', 'ev-padrao'))],
      ['📣', 'Espalhar a palavra', '1 minuto', 'Indique a Jornada a quem está começando. Na Liga, é o Mandamento 4: sempre revelar nossos ensinamentos.', null],
    ];
    const principios = [
      ['Autocontido', 'Roda sozinho, sem depender de outro repositório. Dados, gerador, DDL e ETL ficam dentro dele.'],
      ['100% Docker', 'Na máquina do aluno, só Docker, make e git. Todo o resto roda em container.'],
      ['Windows primeiro', 'WSL2 com Docker Desktop, o repositório em ~ (não em /mnt/c): é o caminho principal da documentação.'],
      ['Passo a passo', 'O README guia a tarefa inteira. Cada etapa explica o porquê antes do comando, mostra a saída esperada e o "se deu errado".'],
      ['Portas só em 127.0.0.1', 'Sem colidir com as outras disciplinas, e com troca pelo .env.'],
      ['Versões fixas', 'Imagens com versão, nunca latest.'],
      ['Números exatos', 'Dados gerados com data e semente fixas, para o roteiro e a conferência poderem citar números.'],
    ];
    const niveis = [
      ['Iniciante', 'a trilha', 'O passo a passo, uma pasta por etapa. make conferir e=N diz se a etapa está certa.'],
      ['Júnior', 'j1 a j3', 'Alguém da empresa pede algo e o problema aparece no ambiente do aluno.'],
      ['Pleno', 'p1 a p3', 'O erro não está onde parece. O relatório bate, mas o número mente.'],
      ['Sênior', 's1 a s3', 'Proteger do que ainda não quebrou: testes, processos que se refazem, dados que não enganam.'],
    ];
    const arvore = [
      ['jornada_<assunto>/', ''],
      ['├── README.md', 'o que se aprende, Começando em 5 minutos, a trilha'],
      ['├── Makefile', 'ajuda, verificar, subir, status, conferir, parar, limpar'],
      ['├── docker-compose.yml', 'tudo em container, portas em 127.0.0.1'],
      ['├── trilha/', ''],
      ['│   ├── 01_…/README.md', 'Etapa 1 de N: o porquê, o comando, a saída'],
      ['│   └── 02_…/README.md', '"Antes de seguir" e "➡️ Continue em…"'],
      ['├── cenarios/', 'os 9 chamados do dia a dia'],
      ['│   └── j1/', 'chamado.md, dica1.md a dica3.md, abrir, desfazer, conferir'],
      ['├── scripts/', 'o que cada make faz por baixo'],
      ['└── docs/', 'checklist.md, comandos.md, desafios e FAQ'],
    ];
    const leitura = [
      ['README.md e os .md ligados a ele', 'o roteiro'],
      ['link do YouTube num .md', 'vídeo ao lado do roteiro'],
      ['alvo: ## descrição no Makefile', 'botão em Comandos'],
      ['$(e), $(c)… na receita', 'campo para preencher'],
      ['descrição que diz que apaga', 'pedido de confirmação'],
      ['make conferir e=N / c=j1', 'o resultado em Meu trabalho'],
    ];
    const regras = [
      ['Nenhum atalho resolve', 'Gabarito, recarga ou reiniciar os serviços não fecham o chamado: o defeito fica numa peça nova, criada por ele.'],
      ['Só vale com o chamado aberto', 'E sempre dá para desfazer sem perder o trabalho da trilha.'],
      ['Sem estragar o resto', 'A conferência reprova quem "resolve" mexendo nos dados de origem.'],
      ['Sem solução no repositório', 'Ele é público. As soluções ficam num lugar privado, e um teste de manutenção abre, reprova, aplica a solução e desfaz cada chamado.'],
      ['É um jogo, não uma prova', 'Quem procurar pode ler o código. Tudo bem: quem lê também aprende.'],
    ];
    const antes = [
      'A trilha inteira roda do zero (make limpar e seguir o README), com make conferir certo em cada etapa.',
      'Os testes do repositório passam.',
      'Os chamados passam no make testar-cenarios, com as soluções.',
      'Alguém testa no Windows com WSL.',
      'O professor da disciplina faz a trilha e os chamados.',
      'Pull request para o coordenador aprovar; só então a disciplina entra no catálogo da Jornada.',
    ];
    const modelos = [
      ['jornada_primeiros_passos', 'O menor modelo', 'Etapas e os 9 chamados que se conferem em segundos, sem Docker. Bom para ver o padrão inteiro de uma vez.'],
      ['jornada_dados', 'Chamados em Bash puro', 'scripts/cenario.sh, com abrir.sh, desfazer.sh e conferir.sh em cada pasta. Para repositórios sem Python em container.'],
      ['jornada_dados_modelagem_ds', 'Chamados em Python no container', 'liga/cenarios.py, com o defeito em consulta.sql e a conferência em conferir.sql.'],
    ];
    const passos = [
      ['Conte a ideia', 'Numa issue: o que muda e por quê. Para uma disciplina nova, no jornada_app.'],
      ['Fork e branch', 'Trabalhe na sua cópia, num branch com nome do que muda.'],
      ['Teste do zero', 'make limpar, a trilha inteira e os testes do repositório.'],
      ['Pull request', 'O coordenador revisa e aprova. Nada vai direto no main.'],
    ];
    const repos = ((E.inicio && E.inicio.disciplinas) || []).filter((d) => d.repo);
    const endereco = (repo) => repo.replace(/\.git$/, '');
    return [
      h('section', { class: 'ev-secao' },
        h('h2', { class: 'liga-h2' }, 'Jeitos de ajudar'),
        h('ul', { class: 'ev-jeitos' }, jeitos.map(([icone, titulo, tempo, texto, acao]) => h('li', null,
          h('div', { class: 'ev-jeito-topo' }, h('span', { class: 'ev-icone', 'aria-hidden': 'true' }, icone), h('span', { class: 'ev-tempo' }, tempo)),
          h('b', null, titulo), h('p', null, texto), acao)))),
      h('section', { class: 'ev-secao', id: 'ev-padrao' },
        h('h2', { class: 'liga-h2' }, 'O padrão de uma disciplina'),
        h('p', { class: 'ev-intro' }, 'Toda disciplina da Jornada é um repositório git comum, na organização sudoers-ai. A Jornada não exige nada especial: ela lê o que o repositório já tem. Para o aluno ter a mesma experiência em todas, elas seguem este padrão.'),
        h('h3', { class: 'ev-h3' }, 'Os 7 princípios'),
        h('ol', { class: 'ev-principios' }, principios.map(([t, p], i) => h('li', null, h('span', { class: 'ev-num' }, '0' + (i + 1)), h('b', null, t), h('p', null, p)))),
        h('h3', { class: 'ev-h3' }, 'Os 4 níveis'),
        h('ol', { class: 'ev-niveis' }, niveis.map(([n, sub, p]) => h('li', null, h('span', { class: 'liga-nivel' }, n), h('b', null, sub), h('p', null, p)))),
        h('p', { class: 'ev-nota' }, 'Cada chamado tem o pedido (chamado.md, com quem pediu e "Está resolvido quando") e 3 dicas: onde olhar, o que está errado, como resolver.'),
        h('div', { class: 'ev-duas' },
          h('div', null, h('h3', { class: 'ev-h3' }, 'A estrutura do repositório'),
            h('div', { class: 'ev-terminal', role: 'img', 'aria-label': 'A árvore de pastas de uma disciplina' },
              h('div', { class: 'ev-terminal-barra', 'aria-hidden': 'true' }, h('span'), h('span'), h('span'), h('small', null, '$ tree jornada_<assunto>')),
              h('pre', null, arvore.map(([c, d]) => h('span', { class: 'ev-linha' }, h('span', { class: 'ev-caminho' }, c), d ? h('span', { class: 'ev-desc' }, '# ' + d) : null))))),
          h('div', null, h('h3', { class: 'ev-h3' }, 'O que a Jornada lê'),
            h('table', { class: 'ev-tabela' }, h('thead', null, h('tr', null, h('th', null, 'No repositório'), h('th', null, 'Vira'))),
              h('tbody', null, leitura.map(([a, b]) => h('tr', null, h('td', null, h('code', null, a)), h('td', null, b))))))),
        h('div', { class: 'ev-coracao' },
          h('span', { class: 'ev-coracao-rotulo' }, 'O coração do padrão'),
          h('h3', null, h('code', null, 'make conferir')),
          h('ul', null, [
            'Olha o estado do ambiente (tabelas, arquivos, conectores), não o que o aluno digitou.',
            'Não altera nada.',
            'Sai com 0 quando está certo.',
            'A última linha diz, em português, o que falta: é ela que a Jornada mostra.',
          ].map((t) => h('li', null, t)))),
        h('h3', { class: 'ev-h3', id: 'ev-chamados' }, 'As regras dos chamados'),
        h('ul', { class: 'ev-regras' }, regras.map(([t, p]) => h('li', null, h('b', null, t), h('p', null, p)))),
        h('h3', { class: 'ev-h3' }, 'Antes de entrar no catálogo'),
        h('ol', { class: 'ev-checklist' }, antes.map((t) => h('li', null, t))),
        h('h3', { class: 'ev-h3' }, 'Comece por um modelo'),
        h('ul', { class: 'ev-modelos' }, modelos.map(([id, t, p]) => h('li', null,
          h('small', null, t), h('b', null, id), h('p', null, p), linkFora(GITHUB + id, 'Ver no GitHub')))),
        h('div', { class: 'ev-guia' },
          h('div', { class: 'cresce' }, h('b', null, 'O guia completo'),
            h('p', null, 'Os detalhes de cada peça (o README, o Makefile, os chamados e a entrada no catálogo) estão no guia do jornada_app. Ele foi escrito para pessoas e para assistentes de IA: você pode pedir a um assistente que monte o esqueleto seguindo o guia, e depois revisar o resultado.')),
          h('a', { class: 'botao externo', href: GUIA_DISCIPLINA, target: '_blank', rel: 'noopener noreferrer', style: 'text-decoration:none' }, 'Abrir o guia'))),
      h('section', { class: 'ev-secao', id: 'ev-mandar' },
        h('h2', { class: 'liga-h2' }, 'Como mandar a sua contribuição'),
        h('ol', { class: 'ev-passos' }, passos.map(([t, p], i) => h('li', null, h('span', { class: 'ev-num' }, String(i + 1)), h('b', null, t), h('p', null, p)))),
        h('p', { class: 'ev-aviso' }, '⚠ Não ponha no repositório dados pessoais, senhas nem documentos internos. O repositório é público.')),
      h('section', { class: 'ev-secao', id: 'ev-repos' },
        h('h2', { class: 'liga-h2' }, 'Onde abrir a issue'),
        h('p', null, 'No repositório do que você quer melhorar. Sobre o app em si ou uma disciplina nova: no jornada_app.'),
        h('ul', { class: 'ev-repos' },
          h('li', { class: 'ev-repo-app' }, h('b', null, 'Jornada (o app)'), h('small', null, 'jornada_app'),
            h('span', { class: 'ev-acoes' }, linkFora(GITHUB + 'jornada_app/issues/new', 'Abrir issue'), linkFora(GITHUB + 'jornada_app', 'Código'))),
          repos.map((d) => h('li', null, h('b', null, d.titulo), h('small', null, d.id),
            h('span', { class: 'ev-acoes' }, linkFora(endereco(d.repo) + '/issues/new', 'Abrir issue'), linkFora(endereco(d.repo), 'Código'))))))];
  }

  /** A pagina Ajude-nos a evoluir. Na Liga, o mesmo conteudo e a sala Evoluir, o complemento do primeiro mandamento. */
  function renderEvoluir() {
    document.title = 'Ajude-nos a evoluir · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'Ajude-nos a evoluir'));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi ev-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'Código aberto · a forja da Liga'),
      h('h1', null, 'Ajude-nos a evoluir'),
      h('p', { class: 'abre' }, 'A Jornada e todas as disciplinas são repositórios abertos no GitHub. Cada erro apontado, cada chamado novo e cada disciplina nova deixam a Liga mais forte para a próxima turma.'),
      h('p', { class: 'ev-liga' }, 'Na Liga, ajudar a evoluir é o complemento do primeiro mandamento. ', h('a', { href: '#/liga/evoluir' }, 'Ver na Liga ▶')));
    const raiz = h('div', { class: 'trabalho evoluir' }, topo, ...conteudoEvoluir(), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  /** Na tela inicial: o convite para a Liga (Os escolhidos), ou o resumo do trabalho de quem ja entrou. */
  /** O caminho do aluno ate as moedas, desenhado. Sem resumo (tutorial), so mostra os passos. */
  function caminhoMoedas(r) {
    const lista = (E.inicio && E.inicio.disciplinas) || [];
    const portoes = lista.filter((d) => d.portao);
    const itens = r ? r.disciplinas : [];
    const doPortao = portoes.map((d) => itens.find((x) => x.id === d.id));
    const passou = doPortao.every((x) => x && x.niveis[0].total && x.niveis[0].feitos >= x.niveis[0].total);
    const trabalho = itens.filter((x) => !portoes.some((d) => d.id === x.id));
    const comCodigo = trabalho.find((x) => x.niveis.some((n) => n.estado !== 'sem_codigo'));
    // sem código nenhum, Primeiros passos vem primeiro: a apresentação diz o mesmo
    const alvo = comCodigo || trabalho.find((x) => x.id === PRIMEIROS_PASSOS) || trabalho.find((x) => CURSO_ANTERIOR[x.id]) || trabalho[0];
    // terminou e confirmou um curso da ordem, e o seguinte ainda não abriu: o próximo passo é o certificado
    const ordem = Object.keys(CURSO_ANTERIOR);
    const abriu = (id) => itens.some((x) => x.id === id && x.niveis.some((n) => n.estado !== 'sem_codigo'))
      || !!(r && (r.certificados || []).some((c) => c.disciplina === id && c.feitas));   // vale também para o curso que saiu da máquina
    const fechou = (id) => itens.some((x) => x.id === id && x.niveis[0].estado !== 'sem_codigo' && x.niveis[0].total && x.niveis[0].feitos >= x.niveis[0].total && !x.niveis[0].a_confirmar);
    const seguinte = ordem.find((id, i) => i && disciplina(id) && fechou(ordem[i - 1]) && !abriu(id));
    const comeco = !lista.some((d) => d.instalada && comEntrega(d)) && lista.find((d) => d.id === PRIMEIROS_PASSOS);
    const irPara = (texto, href) => h('a', { class: 'botao', href, style: 'text-decoration:none' }, texto);
    const verCartoes = () => {
      // o Mapa (visão padrão) não tem o botão de instalar: vá para a visão por perfis, abra a jornada do cartão e role até ele
      if (memoria.ler('home_visao', 'mapa') !== 'perfis') { memoria.gravar('home_visao', 'perfis'); renderInicio(); }
      const temEntrega = (x) => [...x.querySelectorAll('.etiqueta')].some((e) => e.textContent === 'com entrega');
      requestAnimationFrame(() => {
        let c = [...document.querySelectorAll('.jornada-painel .cartao')].find(temEntrega);
        if (!c) return;
        const painel = c.closest('.jornada-painel');
        if (painel && painel.hidden) {
          const aba = document.getElementById('aba-' + painel.id);
          if (aba) { aba.click(); c = [...painel.querySelectorAll('.cartao')].find(temEntrega) || c; }
        }
        c.scrollIntoView({ behavior: 'smooth', block: 'center' });
        c.classList.add('piscar'); setTimeout(() => c.classList.remove('piscar'), 1800);
      });
    };
    const passos = [
      seguinte ? null : { t: 'Cadastro', s: 'nome e e-mail', ok: !!r },   // no celular só cabem 5 colunas
      portoes.length ? { t: 'Portão', s: portoes.map((d) => d.titulo).join(' e '), ok: r && passou,
        diz: 'Antes das disciplinas do MBA, a Liga pede o passo a passo dos introdutórios: ' + portoes.map((d) => d.titulo).join(' e ') + '. É o portão de entrada.',
        acao: () => { const d = portoes.find((p, i) => !(doPortao[i] && doPortao[i].niveis[0].feitos >= doPortao[i].niveis[0].total)) || portoes[0];
          return itens.some((x) => x.id === d.id) ? irPara('Abrir ' + d.titulo + ' ▶', rotaTrabalho(d.id)) : h('button', { class: 'botao', type: 'button', onclick: verCartoes }, 'Instalar ' + d.titulo + ' ▾'); } } : null,
      { t: 'Instalar a disciplina', s: 'as que dizem "com entrega"', ok: trabalho.length > 0,
        diz: 'Na lista abaixo, escolha uma disciplina e instale. ' + (comeco ? 'Comece por ' + comeco.titulo + '. ' : '') + 'As que contam tokens de conhecimento têm a etiqueta "com entrega".',
        acao: () => h('button', { class: 'botao', type: 'button', onclick: verCartoes }, 'Ver as disciplinas ▾') },
      // em Primeiros passos pedir por texto não gera o código: ele sai do certificado de aluno
      { t: 'Código do Cogno', s: comCodigo ? 'código colado' : alvo && alvo.id === PRIMEIROS_PASSOS ? 'envie a mensagem e cole' : alvo && !CURSO_ANTERIOR[alvo.id] ? 'ainda não abre nesta fase' : 'cole o certificado no grupo', ok: !!comCodigo,
        diz: alvo && alvo.id === PRIMEIROS_PASSOS
          ? ['Cole a mensagem do seu certificado, inteira, no ', grupoLiga(), ' ou no privado do Oráculo. ' + COMO_CHEGA + CONVITE_ENTRADA + ' Depois cole o código em Meu trabalho. Sem ele, as etapas ficam guardadas, mas ainda não valem tokens. ', ...semCertificado()]
          : [...comoAbre(alvo && alvo.id), ' Sem o código de abertura, as etapas ficam guardadas, mas ainda não valem tokens.'],
        // curso que ainda não abre: o caminho é começar por Primeiros passos, e não a tela que pede o código dele
        acao: () => alvo && (alvo.id === PRIMEIROS_PASSOS || CURSO_ANTERIOR[alvo.id] ? irPara('Abrir Meu trabalho ▶', rotaTrabalho(alvo.id))
          : irPara('Ir para Primeiros passos ▶', rotaDoc(PRIMEIROS_PASSOS))) },
      { t: 'Etapas', s: 'faça e clique em Conferir', ok: !!(r && r.disciplinas.some((x) => x.saldo > 0)),
        diz: 'Siga o roteiro e clique em Conferir em cada etapa. Cada etapa certa rende tokens, que o Cogno confirma quando você entrega a chave.',
        acao: () => alvo && irPara('Abrir Meu trabalho ▶', rotaTrabalho(alvo.id)) },
      seguinte ? { t: 'Próximo curso', s: disciplina(seguinte).titulo, ok: false,
        diz: ['Agora abra o ' + disciplina(seguinte).titulo + '. ', ...comoAbre(seguinte)],
        acao: () => irPara('Ver o certificado ▶', '#/liga/certificados') } : null,
    ].filter(Boolean);
    const atual = r ? passos.findIndex((p) => !p.ok) : -1;
    const trilha = h('ol', { class: 'caminho-moedas' + (r ? '' : ' compacto') },
      passos.map((p, i) => h('li', { class: p.ok ? 'feito' : i === atual ? 'atual' : '' },
        h('span', { class: 'bola' }, p.ok ? '✓' : String(i + 1)), h('b', null, p.t), h('small', null, p.s))),
      h('li', { class: 'final' + (r && r.total > 0 ? ' feito' : '') }, h('span', { class: 'bola' }, '🪙'), h('b', null, r ? moeda(r.total) : 'Tokens'), h('small', null, 'da Liga')));
    if (!r || atual < 0) return trilha;
    const p = passos[atual];
    return h('div', { class: 'caminho-caixa' }, trilha,
      h('div', { class: 'proximo' }, h('div', { class: 'cresce' }, h('span', { class: 'rotulo-proximo' }, 'Agora: ' + p.t), h('p', null, ...[].concat(p.diz))), p.acao ? p.acao() : null));
  }

  // No site, Primeiros passos em destaque: a etapa 1 instala a Jornada na maquina, e e la que o laboratorio existe
  const PRIMEIROS_PASSOS = 'jornada_primeiros_passos';
  function destaquePrimeirosPassos() {
    const d = disciplina(PRIMEIROS_PASSOS);
    if (!d) return null;
    const etapas = (d.avaliacao && d.avaliacao.etapas) || [];
    return h('section', { class: 'destaque-pp', 'aria-label': 'Comece aqui: ' + d.titulo },
      h('a', { class: 'destaque-pp-selo', href: rotaEtapa1(), title: 'A etapa 1 vale a insígnia Base própria' },
        svgDe(svgInsignia('base_propria', true), 'destaque-pp-icone', 96), h('span', null, 'Base própria')),
      h('div', { class: 'destaque-pp-texto' },
        h('span', { class: 'destaque-pp-rotulo' }, '▶ Comece aqui'),
        h('h2', null, d.titulo),
        h('p', null, d.resumo),
        etapas.length ? h('ol', { class: 'destaque-pp-etapas' }, etapas.map((e, i) =>
          h('li', { class: i === 0 ? 'primeira' : null }, h('a', { href: rotaDoc(PRIMEIROS_PASSOS, e.roteiro) }, e.titulo),
            i === 0 ? h('span', null, ' · vale a insígnia Base própria') : null))) : null,
        h('div', { class: 'destaque-pp-acoes' },
          h('a', { class: 'botao', href: rotaEtapa1(), style: 'text-decoration:none' }, 'Começar pela etapa 1 ▶'),
          h('a', { class: 'botao-2', href: rotaDoc(PRIMEIROS_PASSOS, ''), style: 'text-decoration:none' }, 'Ver o roteiro'),
          linkWhatsapp('botao-2 whatsapp', '💬 Grupo da Liga no WhatsApp'),
          h('span', { class: 'destaque-pp-tempo' }, [d.tempo && '⏱ ' + d.tempo, d.docker === false && 'sem Docker'].filter(Boolean).join(' · ')))));
  }

  // O convite «Pergunte à sua IA» (ideia do dono, 22/12): um texto pronto que o visitante cola no ChatGPT, no Gemini ou no Claude.
  // A IA abre o site, acha o llms.txt e vira a parceira de estudo da Jornada. So no site: a Jornada instalada ja tem o roteiro ao lado.
  const PERGUNTA_IA = 'Acesse https://sudoers-ai.github.io e me explique o que é a Jornada de Dados da Liga Sudoers: para quem é, quanto custa e por onde começo. Se fizer sentido, conte a história por trás dela. Depois me acompanhe passo a passo, sem me dar as respostas prontas.';
  function perguntaIA() {
    return h('section', { class: 'pergunte-ia', 'aria-label': 'Pergunte à sua IA' },
      h('span', { class: 'destaque-pp-rotulo' }, '🤖 Pergunte à sua IA'),
      h('p', null, 'Cole este texto no ChatGPT, no Gemini ou no Claude. A IA lê a Jornada e vira a sua parceira de estudo: explica, conta a história e faz junto com você, sem entregar as respostas.'),
      h('pre', { class: 'pergunte-ia-texto' }, PERGUNTA_IA),
      h('button', { class: 'botao-2', type: 'button', onclick: () => copiarParaColar(PERGUNTA_IA, 'Copiado. Agora é só colar na sua IA.') }, 'Copiar o texto'));
  }

  function painelAluno() {
    if (!ehAluno()) {
      return h('div', { class: 'convite' }, h('span', null, h('b', null, 'É da Liga Sudoers (Os escolhidos)? '), 'Alunos e mentorandos entram aqui para entregar o trabalho pelo app e ganhar tokens de conhecimento.'),
        h('button', { class: 'botao-2', type: 'button', onclick: () => entrarNaLiga(() => navegar()) }, 'Entrar na Liga (Os escolhidos)'),
        linkWhatsapp('botao-2 whatsapp', '💬 Grupo da Liga no WhatsApp'));
    }
    const r = W.resumo;
    // o «Olá» reúne quem você é, o que já fez para entrar (Comece aqui) e o saldo; os cursos ficam na visão
    // «A Jornada por perfis», logo abaixo, onde cada cartão de disciplina leva ao Meu trabalho.
    return h('section', { class: 'painel-aluno', 'aria-label': 'Quem você é e por onde começar' },
      h('header', null, h('h2', null, 'Olá, ' + E.inicio.aluno.nome.split(' ')[0]), r ? h('a', { href: '#/tokens', class: 'moedas' }, moeda(r.total)) : null),
      h('p', { class: 'painel-aluno-sub' }, 'Comece aqui: os passos de entrada, o seu saldo e o seu brasão. Os cursos estão logo abaixo, na Jornada.'),
      r ? caminhoMoedas(r) : null,
      r ? h('a', { class: 'linha-brasao', href: '#/liga' }, brasao(r.aluno, r.nivel_brasao, 30),
        h('span', { class: 'cresce' }, h('b', null, 'Seu brasão e suas insígnias'),
          h('small', null, postoDe(r) + ' · ' + BRASAO.niveis[nivelDe(r)] + ' · ' + r.insignias.filter((i) => i.ganhou).length + ' de ' + r.insignias.length + ' insígnias')),
        h('span', { class: 'botao-2' }, 'Ver ▶')) : h('p', { class: 'noar-nota' }, r ? '' : 'Carregando o seu trabalho…'));
  }

  /** Os artigos do Medium (catalogo.json): abrem no navegador, fora da Jornada. */
  /** Para ler, contado como uma descida: a superficie (leitura geral), as camadas da Historia do Bit (um capitulo
   *  por camada, da caverna a inteligencia que evolui) e as inscricoes nas paredes (os outros artigos dos roteiros).
   *  Ler um capitulo e uma missao da Liga: o aluno abre no Medium e marca; a camada acende. */
  function artigos({ perfil, grupos }, disciplinas) {
    const titulo = (id) => (disciplinas.find((d) => d.id === id) || {}).titulo || id;
    const fora = (href, ...filhos) => h('a', { class: 'externo', href, target: '_blank', rel: 'noopener noreferrer' }, ...filhos);
    const chave = (u) => String(u || '').toLowerCase().replace(/[?#].*$/, '').replace(/\/+$/, '');
    // cada capitulo da Historia do Bit e uma camada; o catalogo diz que disciplina cita qual
    const doCatalogo = new Map();
    for (const g of grupos) for (const a of g.itens) doCatalogo.set(chave(a.url), a);
    const camadas = SAGA.historia.map(([m, t, video, url], i) => {
      const a = doCatalogo.get(chave(url));
      return { n: i + 1, ler: 'hl' + m.slice(2), ver: m, video, url, titulo: ((a && a.titulo) || t).replace(/^Cap[íi]tulo\s*0?\d+\s*[:—–-]\s*/i, ''), disciplinas: (a && a.disciplinas) || [] };
    });
    const naSerie = new Set(camadas.map((c) => chave(c.url)));
    const [geral, , ...resto] = grupos;
    const superficie = (geral ? geral.itens : []).filter((a) => !naSerie.has(chave(a.url)));
    const paredes = resto.flatMap((g) => g.itens).filter((a) => !naSerie.has(chave(a.url)));
    const onde = (ids) => (ids.length ? h('span', { class: 'onde' }, h('small', null, 'usado em'), ids.map((id) => h('span', { class: 'etiqueta' }, titulo(id)))) : null);
    const camada = (c) => {
      const li = h('button', { class: 'botao-leve', type: 'button', disabled: feita(c.ler) ? '' : null, onclick: async (ev) => {
        await cumprir(c.ler);
        ev.currentTarget.disabled = true;
        no.classList.add('lida');
        medidor.atualizar();
      } }, feita(c.ler) ? '✓ lida' : '✓ Li');
      const no = h('li', { class: 'camada' + (feita(c.ler) ? ' lida' : ''), style: '--n:' + c.n, 'data-missao': c.ler },
        h('span', { class: 'camada-prof', 'aria-hidden': 'true' }, '−' + String(c.n).padStart(2, '0')),
        h('div', { class: 'camada-corpo' },
          h('small', { class: 'camada-num' }, 'Camada ' + c.n + (c.n === camadas.length ? ' · o fundo, por enquanto' : '')),
          h('b', null, c.titulo),
          onde(c.disciplinas),
          h('span', { class: 'camada-acoes' },
            fora(c.url, 'Ler no Medium'),
            c.video ? h('button', { class: 'botao-leve', type: 'button', onclick: () => { tocar({ id: c.video, titulo: 'A História do Bit · ' + c.titulo }); cumprir(c.ver); } }, '▶ vídeo') : null,
            li)));
      return no;
    };
    const barra = h('i');
    const texto = h('span');
    const medidor = h('div', { class: 'toca-medidor', 'aria-live': 'polite' }, h('span', { class: 'toca-barra', 'aria-hidden': 'true' }, barra), texto);
    medidor.atualizar = () => {
      const n = camadas.filter((c) => feita(c.ler)).length;
      barra.style.width = Math.round(100 * n / camadas.length) + '%';
      texto.textContent = n ? 'Você já desceu ' + n + ' de ' + camadas.length + ' camadas.' : 'Você ainda está na superfície: ' + camadas.length + ' camadas abaixo.';
    };
    medidor.atualizar();
    const lista = h('ol', { class: 'toca-descida' }, camadas.map(camada));
    const caixa = h('section', { class: 'trilha toca', id: 'j-toca' },
      h('p', { class: 'toca-rotulo' }, '🕳️ Para ler · a toca do coelho'),
      h('h2', null, 'Até onde vai a toca?'),
      h('p', { class: 'toca-abre' }, 'Todo Aspirante começa na superfície, achando que dado é só uma tabela. ',
        h('b', null, 'Desça.'), ' A cada camada, a história do dado fica mais funda: da fogueira na caverna à inteligência que aprende a evoluir. Quem chega ao fundo entende por que as disciplinas são do jeito que são.'),
      medidor,
      superficie.length ? h('div', { class: 'toca-superficie' }, h('h3', null, 'Na superfície'), h('p', null, 'Para ler antes de qualquer disciplina.'),
        h('ul', null, superficie.map((a) => h('li', null, fora(a.url, a.titulo), onde(a.disciplinas || []))))) : null,
      h('h3', { class: 'toca-h3' }, 'A descida: A História do Bit, camada por camada'),
      lista,
      paredes.length ? h('div', { class: 'toca-paredes' }, h('h3', null, 'Inscrições nas paredes'), h('p', null, 'Os outros textos que os roteiros citam no caminho.'),
        h('ul', null, paredes.map((a) => h('li', null, fora(a.url, a.titulo), onde(a.disciplinas || []))))) : null,
      perfil ? h('p', { class: 'toca-fim' }, 'Tudo no Medium: ', fora(perfil, perfil.replace(/^https:\/\//, ''))) : null);
    // as camadas acendem quando entram na tela, uma depois da outra (quem pediu menos movimento ve tudo parado)
    if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      lista.classList.add('animada');
      const ob = new IntersectionObserver((vistas) => vistas.forEach((v) => { if (v.isIntersecting) { v.target.classList.add('visivel'); ob.unobserve(v.target); } }), { rootMargin: '0px 0px -8% 0px' });
      setTimeout(() => lista.querySelectorAll('.camada').forEach((c) => ob.observe(c)), 0);
    }
    return caixa;
  }

  /** Na tela inicial: o passo a passo da disciplina esta todo certo (pelo resumo do Meu trabalho). */
  function trilhaCheia(id) {
    const x = W.resumo && (W.resumo.disciplinas || []).find((i) => i.id === id);
    const n = x && x.niveis.find((i) => i.nivel === 'iniciante');
    return !!(n && n.total && n.feitos >= n.total);
  }

  // a etiqueta de tokens do curso: o teto N (d.tokens, calculado pelo servidor com a tabela do trabalho.py) e,
  // para quem já tem crédito confirmado, o X da tela "Seus tokens" (o saldo da disciplina no resumo).
  function etiquetaTokens(d) {
    const rd = W.resumo && (W.resumo.disciplinas || []).find((i) => i.id === d.id);
    // o teto N é sempre a fórmula do catálogo (d.tokens): 20×etapas que contam + os chamados + as perguntas do
    // Cogno. O máximo do painel (rd.maximo) deixa de fora as perguntas e os extras que o rd.saldo já conta, então
    // usá-lo faria o teto cair ao instalar e o saldo passar do teto. Se os extras levarem o saldo além de N,
    // mostra só o X (sem o "de N"), nunca "X de N" com X maior que N.
    const N = d.tokens;
    if (!N) return null;
    const saldo = rd && rd.saldo > 0 ? rd.saldo : 0;
    const txt = !saldo ? TOKEN_ICONE + ' até ' + fmt(N) + ' ' + TOKENS_CURTO
      : saldo > N ? TOKEN_ICONE + ' ' + fmt(saldo) + ' ' + TOKENS_CURTO
      : TOKEN_ICONE + ' ' + fmt(saldo) + ' de ' + fmt(N);
    return h('span', { class: 'etiqueta tokens', title: 'Tokens de conhecimento deste curso' }, txt);
  }

  function cartao(d, opts) {
    const p = progresso(d.id);
    const livre = E.ambiente && E.ambiente.memoria_livre_gb;
    const apertado = d.ram_gb && livre != null && livre < d.ram_gb;
    const etiquetas = [
      d.sigla && h('span', { class: 'etiqueta sigla', title: 'Disciplina do MBA' }, d.sigla + (d.modulo ? ' · Módulo ' + d.modulo : '')),
      etiquetaTokens(d),
      d.tempo && h('span', { class: 'etiqueta' }, d.tempo),
      d.ram_gb && h('span', { class: 'etiqueta' + (apertado ? ' alerta' : ''), title: apertado ? 'Sua máquina tem ' + livre + ' GB livres agora' : null }, '~' + d.ram_gb + ' GB de RAM'),
      d.disco_gb && h('span', { class: 'etiqueta' }, '~' + (d.disco_gb < 1 ? d.disco_gb * 1000 + ' MB' : gb(d.disco_gb)) + ' de disco'),
      d.docker === false && h('span', { class: 'etiqueta' }, 'sem Docker'),
      ehAluno() && comEntrega(d) && h('span', { class: 'etiqueta' }, 'com entrega'),
      trilhaCheia(d.id) && h('span', { class: 'etiqueta trilha-cheia' }, '🏁 trilha 100%'),
    ];
    let situacao = null;
    let pe;
    if (SITE && d.id === PRIMEIROS_PASSOS) {
      etiquetas.unshift(h('span', { class: 'etiqueta comece' }, '▶ Comece aqui'));
      pe = [h('a', { class: 'botao', href: rotaEtapa1(), style: 'text-decoration:none' }, 'Começar pela etapa 1 ▶'),
        h('a', { class: 'botao-2', href: rotaDoc(d.id, ''), style: 'text-decoration:none' }, 'Ver o roteiro')];
    } else if (SITE && d.instalada) {
      pe = h('a', { class: 'botao', href: rotaDoc(d.id, ''), style: 'text-decoration:none' }, 'Ver o roteiro');
    } else if (d.instalada) {
      const feitas = (p.concluidas || []).length;
      const vistos = (p.videos || []).length;
      situacao = h('div', { class: 'situacao' },
        d.containers ? h('span', { class: 'no-ar' }, d.containers + (d.containers === 1 ? ' container no ar' : ' containers no ar')) : 'Instalada',
        feitas ? ' · ' + feitas + (feitas === 1 ? ' página concluída' : ' páginas concluídas') : '',
        vistos ? ' · ' + vistos + (vistos === 1 ? ' vídeo visto' : ' vídeos vistos') : '');
      pe = [h('a', { class: 'botao', href: rotaDoc(d.id, p.ultima || '') , style: 'text-decoration:none' }, p.ultima ? 'Continuar' : 'Abrir'),
        ehAluno() && comEntrega(d) ? h('a', { class: 'botao-2', href: rotaTrabalho(d.id), style: 'text-decoration:none' }, 'Meu trabalho') : null];
    } else if (d.disponivel) {
      pe = h('button', { class: 'botao-2', type: 'button', onclick: (ev) => instalar(d, ev.currentTarget) }, 'Instalar');
    } else {
      pe = h('span', { class: 'etiqueta' }, 'Em breve');
    }
    return h('article', { class: 'cartao' + (d.instalada ? ' instalada' : '') + (SITE && d.id === PRIMEIROS_PASSOS ? ' comece' : '') },
      h('div', null, h('h3', null, d.titulo), h('span', { class: 'id' }, d.id)),
      h('p', null, d.resumo),
      h('div', { class: 'etiquetas' }, etiquetas),
      situacao,
      h('div', { class: 'pe' }, pe),
      (opts && opts.semVitrine) ? null : blocoCenarios(d));
  }

  // a cor de cada jornada: o destaque da aba, do painel e do titulo
  const COR_JORNADA = { fundamentos: '#3DFF8F', data_engineer: '#38D6FF', analytics_engineer: '#B98CFF', data_analyst: '#FFD166',
    data_scientist: '#FF6FB5', machine_learning: '#FF9F43', dbre: '#FF6B6B', laboratorios: '#94C4A8' };
  const ICONE_JORNADA = { fundamentos: '🧭', laboratorios: '🧪' };

  /** As jornadas em abas proprias. Cada uma abre com o seu destaque: o badge grande, o que a jornada faz,
   * quantas disciplinas ja estao no ar e o progresso do aluno; embaixo, as disciplinas. O app lembra a ultima aba. */
  /** A home com duas visões: o Mapa da Jornada (capítulos recolhíveis) e a Jornada por perfis (as trilhas).
   *  Um seletor no topo troca a visão e a escolha fica no navegador; quem chega pela primeira vez vê o Mapa. */
  function painelVisoes(jornadas) {
    let visao = memoria.ler('home_visao', 'mapa');
    if (visao !== 'mapa' && visao !== 'perfis') visao = 'mapa';
    const conteudo = h('div', { class: 'visao-conteudo' });
    const montar = () => {
      if (visao === 'mapa') {
        const topo = h('div', { class: 'visao-mapa-topo' },
          h('h2', null, 'O Mapa da Jornada'),
          h('p', null, 'Cada curso é um obstáculo a vencer, do mundo comum ao retorno com o elixir.'),
          h('p', { class: 'mapa-ordem' }, FRASE_ORDEM));
        conteudo.replaceChildren(topo, painelGrupos(mapaCapitulos(), { mapa: true }));
      } else {
        conteudo.replaceChildren(painelGrupos(jornadas, {}));
      }
    };
    const abas = h('div', { class: 'visao-abas', role: 'group', 'aria-label': 'Como enxergar a jornada' });
    const pintar = () => { for (const b of abas.children) b.setAttribute('aria-pressed', String(b.dataset.visao === visao)); };
    const aba = (chave, rotulo) => h('button', { type: 'button', class: 'visao-aba', 'data-visao': chave, 'aria-pressed': String(visao === chave),
      onclick: () => { if (visao === chave) return; visao = chave; memoria.gravar('home_visao', chave); pintar(); montar(); } }, rotulo);
    abas.append(aba('mapa', 'Mapa da Jornada'), aba('perfis', 'A Jornada por perfis'));
    montar();
    return h('div', { class: 'home-visoes' },
      h('div', { class: 'visao-seletor' }, h('span', { class: 'visao-rotulo' }, 'Como você quer enxergar a jornada?'), abas),
      conteudo);
  }

  // O cartão no Mapa é o MESMO da visão por perfis; só ganha no alto uma linha com o número, o nome de
  // jornada (quando houver) e o link "ver o obstáculo", e o "Comece aqui" no Primeiros Passos.
  function envolverMapa(d, n) {
    const card = d.emBreve ? cartaoEmBreve(d) : cartao(d);
    const nome = d.jornada && d.jornada.nome;
    const comece = d.id === PRIMEIROS_PASSOS;
    const linha = h('div', { class: 'mapa-cartao-linha' },
      h('span', { class: 'mapa-cartao-num', 'aria-hidden': 'true' }, String(n)),
      comece && !SITE ? h('span', { class: 'mapa-cartao-comece' }, '▶ Comece aqui') : null,
      nome ? h('span', { class: 'mapa-cartao-jornada' }, nome) : null,
      h('a', { class: 'mapa-cartao-obst', href: '#/mapa/' + encodeURIComponent(d.id) }, 'ver o obstáculo'));
    return h('div', { class: 'mapa-cartao-env' + (d.emBreve ? ' em-breve' : '') + (comece ? ' comece' : '') }, linha, card);
  }

  /** As duas visões da inicial são a MESMA trilha (os mesmos cartões e o mesmo cabeçalho); só o agrupamento
   *  muda: por perfil (perfis) ou por capítulo (Mapa). opts.mapa liga os acréscimos do Mapa. */
  function painelGrupos(grupos, opts) {
    const mapa = !!(opts && opts.mapa);
    const chave = mapa ? 'mapa_aberto' : 'jornada_aberta';
    const guardada = memoria.ler(chave, null);
    let aberta = grupos.some((j) => j.t.id === guardada) ? guardada : grupos[0].t.id;
    const abas = h('div', { class: 'jornadas-abas', role: 'tablist', 'aria-label': mapa ? 'Os capítulos' : 'As jornadas' });
    const paineis = grupos.map(({ t, itens }) => {
      const noAr = itens.filter((d) => !d.emBreve).length;
      // só as disciplinas COM ENTREGA contam como concluídas: as "em breve" e os laboratórios ficam de fora
      const comItens = itens.filter((d) => !d.emBreve && comEntrega(d));
      const feitas = comItens.filter((d) => trilhaCheia(d.id)).length;
      const aluno = ehAluno() && W.resumo;
      const numeros = [
        itens.length + (itens.length === 1 ? ' disciplina' : ' disciplinas'),
        noAr + ' no ar',
        noAr < itens.length ? (itens.length - noAr) + ' em breve' : null,
        aluno && comItens.length ? 'você concluiu ' + feitas + ' de ' + comItens.length : null,
      ].filter(Boolean);
      return h('section', { class: 'trilha jornada-painel' + (mapa ? ' mapa-painel' : ''), id: 'jornada-' + t.id, role: 'tabpanel', 'aria-labelledby': 'aba-jornada-' + t.id,
        style: '--cor:' + (mapa ? 'var(--destaque)' : (COR_JORNADA[t.id] || 'var(--destaque)')) },
        h('div', { class: 'jornada-destaque' },
          t.insignia ? badgeJornada(t, itens) : h('span', { class: 'jornada-icone', 'aria-hidden': 'true' }, mapa ? String(numeroCap(t)) : (ICONE_JORNADA[t.id] || '◆')),
          h('div', { class: 'jornada-texto' },
            h('small', { class: 'jornada-rotulo' }, mapa ? 'Capítulo ' + numeroCap(t) + ' do Mapa' : t.insignia ? 'Jornada de carreira' : t.id === 'fundamentos' ? 'Por onde todo mundo começa' : 'Para ir além'),
            h('h2', null, t.titulo),
            h('p', null, t.descricao),
            h('div', { class: 'jornada-numeros' }, numeros.map((n) => h('span', null, n))),
            t.insignia && aluno ? h('span', { class: 'jornada-barra', style: '--p:' + Math.round(100 * feitas / (comItens.length || 1)) + '%', 'aria-hidden': 'true' }) : null)),
        h('div', { class: 'cartoes' }, itens.map((d, i) => (mapa ? envolverMapa(d, i + 1) : (d.emBreve ? cartaoEmBreve(d) : cartao(d))))));
    });
    const pintar = () => {
      for (const b of abas.children) { const sim = b.dataset.jornada === aberta; b.setAttribute('aria-selected', String(sim)); b.tabIndex = sim ? 0 : -1; }
      for (const p of paineis) p.hidden = p.id !== 'jornada-' + aberta;
    };
    for (const { t, itens } of grupos) {
      const ins = t.insignia && W.resumo && (W.resumo.insignias || []).find((i) => i.id === t.insignia);
      abas.append(h('button', { type: 'button', role: 'tab', class: 'jornadas-aba' + (mapa ? ' mapa-aba' : ''), id: 'aba-jornada-' + t.id, 'data-jornada': t.id, 'aria-controls': 'jornada-' + t.id,
        style: '--cor:' + (mapa ? 'var(--destaque)' : (COR_JORNADA[t.id] || 'var(--destaque)')),
        onclick: () => { aberta = t.id; memoria.gravar(chave, t.id); pintar(); } },
        t.insignia ? insignia({ id: t.insignia, ganhou: !!(ins && ins.ganhou) }, 34) : h('span', { class: 'jornadas-aba-icone' + (mapa ? ' mapa-aba-num' : ''), 'aria-hidden': 'true' }, mapa ? String(numeroCap(t)) : (ICONE_JORNADA[t.id] || '◆')),
        h('span', null, h('b', null, mapa ? t.titulo : t.titulo.replace(/^Jornada /, '')), h('small', null, itens.length + (itens.length === 1 ? ' disciplina' : ' disciplinas')))));
    }
    pintar();
    return h('div', { class: 'jornadas' + (mapa ? ' mapa-jornadas' : '') },
      mapa ? null : h('div', { class: 'jornadas-topo' }, h('h2', null, 'Escolha a sua jornada'),
        h('p', null, 'Comece pelos Fundamentos. Cada jornada de carreira termina num badge, que acende quando o passo a passo de todas as disciplinas dela está confirmado pelo Cogno.')),
      abas, ...paineis,
      mapa ? cartaoCapitulo5(CAP5.capitulo + ' — ' + CAP5.titulo, null, 'c5-mapa') : null);
  }

  /** O badge da jornada, no destaque: acende quando o passo a passo de todas as disciplinas dela esta confirmado pelo Cogno. */
  function badgeJornada(t, itens) {
    const ins = W.resumo && (W.resumo.insignias || []).find((i) => i.id === t.insignia);
    const ganhou = !!(ins && ins.ganhou);
    const nome = t.titulo.replace(/^Jornada /, '');
    const comItens = itens.filter((d) => !d.emBreve && comEntrega(d));
    const feitas = comItens.filter((d) => trilhaCheia(d.id)).length;
    const linha = ganhou ? 'Conquistado!'
      : ehAluno() && W.resumo ? feitas + ' de ' + comItens.length + ' disciplinas'
      : 'Conclua as ' + comItens.length + ' disciplinas';
    return h('div', { class: 'jornada-badge' + (ganhou ? ' ganhou' : ''), 'data-insignia': t.insignia },
      insignia({ id: t.insignia, ganhou }, 104),
      h('b', null, 'Badge ' + nome), h('small', null, linha));
  }

  /** A disciplina que ainda nao tem repositorio: aparece na jornada, sem instalar. */
  function cartaoEmBreve(e, opts) {
    return h('article', { class: 'cartao em-breve' },
      h('div', null, h('h3', null, e.titulo), h('span', { class: 'id' }, e.id)),
      h('p', null, e.resumo),
      h('div', { class: 'etiquetas' }, e.sigla ? h('span', { class: 'etiqueta sigla' }, e.sigla + (e.modulo ? ' · Módulo ' + e.modulo : '')) : null),
      h('div', { class: 'pe' }, h('span', { class: 'etiqueta em-breve-selo' }, '🔒 em breve')),
      (opts && opts.semVitrine) ? null : blocoCenarios(e));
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
    if (SITE) { recado(SO_OLHAR); return; }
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
    // o aluno ja foi para outra pagina enquanto esta carregava: a antiga nao toma o lugar da nova
    const agora = lerRota();
    if (agora.id !== rota.id || (agora.caminho || inicioDe(d)) !== caminho) return;
    const atual = lerRota();
    if (atual.id !== rota.id || (atual.caminho || inicioDe(d)) !== caminho) return;   // o aluno ja foi para outro lugar

    const ctx = { id: d.id, caminho: doc.tipo === 'pasta' ? doc.caminho : (doc.caminho || caminho) };
    const arquivoBruto = SITE ? 'dados/arquivo/' + encodeURIComponent(d.id) + '/' + segmentos(ctx.caminho) : '/api/disciplinas/' + encodeURIComponent(d.id) + '/arquivo?c=' + encodeURIComponent(ctx.caminho);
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

    const ehRoteiro = doc.tipo === 'markdown' || doc.tipo === 'notebook';
    // o short da etapa (videos.json), logo abaixo do titulo do roteiro dela; sem o arquivo, a pagina abre igual
    const apoio = ehRoteiro ? blocoVideosEtapa(await carregarVideos(), d.id, ctx.caminho) : null;
    const depois = lerRota();
    if (depois.id !== rota.id || (depois.caminho || inicioDe(d)) !== caminho) return;   // o aluno saiu enquanto os videos chegavam
    if (apoio) { const t1 = r.raiz.querySelector('h1'); if (t1) t1.after(apoio); else r.raiz.prepend(apoio); }
    E.doc = { id: d.id, caminho: ctx.caminho, raiz: r.raiz, videos: r.videos, sumario: r.sumario, tipo: doc.tipo };
    const pe = ehRoteiro ? h('div', { class: 'roteiro-pe', id: 'j-pe' }) : null;
    // no inicio do roteiro, a trilha da disciplina vem antes do README (a mesma do cartao/obstaculo)
    const trilha = ehRoteiro && ctx.caminho === d.inicio ? trilhaDoRoteiro(d) : null;
    principal.replaceChildren(h('div', { class: 'roteiro' }, ehRoteiro && ctx.caminho !== d.inicio ? avisoAmbiente(d) : null, trilha, r.raiz, pe));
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
      mudarProgresso(d.id, { ultima: ctx.caminho, visitada: ctx.caminho }).catch(() => {});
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
      // a Jornada aberta desde antes de atualizar o app nao manda voltam, e nela o botao ainda e o git pull, que recusa
      const alterou = n.voltam ? 'Você alterou arquivos que também mudaram no curso; ao atualizar, ficam os seus, com uma cópia guardada: '
        : 'Você alterou arquivos que também mudaram, e o git vai recusar a atualização até você guardá-los: ';
      const voltam = n.voltam || [];
      const segue = await new Promise((ok) => {
        let sim = false;
        const li = h('input', { type: 'checkbox', id: 'j-li' });
        const ir = h('button', { class: 'botao', type: 'button', disabled: n.leia.length > 0, onclick: () => { sim = true; dlg.close(); } }, 'Atualizar');
        li.addEventListener('change', () => { ir.disabled = !li.checked; });
        dlg.replaceChildren(
          h('h2', null, n.leia.length ? 'Leia antes de atualizar ' + d.titulo : 'O que vai mudar em ' + d.titulo),
          ...n.leia.map((x) => h('div', { class: 'leia' }, renderMarkdown(x.texto, { id: d.id, caminho: 'README.md' }).raiz)),
          n.conflito.length ? h('p', null, alterou, h('strong', null, n.conflito.join(', '))) : '',
          voltam.length ? h('p', null, 'Estes arquivos do curso, que você apagou, voltam: ', h('strong', null, voltam.join(', '))) : '',
          h('p', null, n.commits.length === 1 ? '1 mudança:' : n.commits.length + ' mudanças:'),
          h('ul', null, n.commits.slice(0, 8).map((c) => h('li', null, c)), n.commits.length > 8 ? h('li', null, '…') : null),
          n.leia.length ? h('p', null, li, ' ', h('label', { for: 'j-li' }, 'Li o aviso acima')) : '',
          h('p', null, 'Salve e feche os arquivos do curso antes de atualizar.'),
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
        ehAluno() && comEntrega(d) && h('li', { class: E.rota.tela === 'trabalho' ? 'atual' : '' }, h('a', { href: rotaTrabalho(d.id) }, 'Meu trabalho')),
        p.ultima && p.ultima !== d.inicio && (!doc || doc.caminho !== p.ultima)
          && h('li', null, h('a', { href: rotaDoc(d.id, p.ultima) }, 'Onde parei: ' + p.ultima)),
        !SITE && h('li', null, h('button', { type: 'button', onclick: (ev) => atualizarDisciplina(d, ev.currentTarget) }, 'Atualizar (git pull)'))),
    ];
    if (doc && doc.sumario.length) {
      partes.push(h('h2', null, 'Nesta página'), h('ul', null, doc.sumario.map((s) =>
        h('li', { class: 'n' + s.nivel }, h('a', { href: rotaDoc(d.id, doc.caminho, s.id), dataset: { tipo: 'ancora', ancora: s.id } }, s.texto)))));
    }
    if (doc && doc.videos.length) {
      partes.push(h('h2', null, 'Vídeos desta página'), h('ul', { id: 'j-lista-videos' }, doc.videos.map((v, i) =>
        h('li', null, h('button', { type: 'button', dataset: { video: String(i) }, onclick: () => tocar(v) }, v.titulo)))));
    }
    partes.push(SITE ? h('p', { class: 'nota' }, h('a', { href: rotaEtapa1() }, 'Instale a Jornada'), ' para rodar os comandos desta disciplina.')
      : h('p', { class: 'nota' }, 'Arquivos em ', h('code', null, d.caminho)));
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

  // O progresso da disciplina vem na resposta de cada mudanca. A resposta de uma mudanca mais antiga (a visita
  // da pagina, que nao espera) nao apaga a de uma mais nova (marcar como concluida).
  let ultimaMudanca = 0;
  async function mudarProgresso(id, mudanca) {
    const n = ++ultimaMudanca;
    const p = await api('PUT', 'progresso/' + encodeURIComponent(id), mudanca);
    if (n === ultimaMudanca) E.inicio.progresso[id] = p;
    return p;
  }

  /** A proxima pagina do roteiro: o link do "➡️ Continue em" (ou "Comece em") do fim da pagina, se houver. */
  function proximaPagina() {
    const comSeta = [...E.doc.raiz.querySelectorAll('h1, h2, h3, h4, p')].filter((el) => el.textContent.includes('➡️'));
    for (const el of comSeta.reverse()) {
      const a = el.querySelector('a.interno[href^="#/d/"]');
      if (a) return a.getAttribute('href');
    }
    return null;
  }

  function renderPe() {
    const pe = $('j-pe');
    if (!pe || !E.doc) return;
    if (SITE) {
      pe.replaceChildren(h('a', { class: 'botao', href: rotaEtapa1(), style: 'text-decoration:none' }, 'Instale a Jornada para fazer'),
        'No site você só lê. Na sua Jornada, você marca as páginas, roda os comandos e confere o trabalho.');
      return;
    }
    const { id, caminho } = E.doc;
    const feita = (progresso(id).concluidas || []).includes(caminho);
    pe.replaceChildren(
      h('button', { class: feita ? 'botao-2' : 'botao', type: 'button', onclick: async () => {
        try {
          await mudarProgresso(id, { concluida: { caminho, valor: !feita } });
        } catch (e) { recado(e.message, true); return; }
        if (feita) { renderPe(); return; }
        // concluiu: segue para a proxima pagina do roteiro; sem proxima, volta para a tela anterior
        const proxima = proximaPagina();
        recado(proxima ? 'Página concluída ✓ Seguindo para a próxima.' : 'Página concluída ✓');
        if (proxima) location.hash = proxima;
        else $('j-voltar').click();
      } }, feita ? 'Desmarcar' : 'Marcar esta página como concluída'),
      feita ? 'Página concluída. Ela aparece com ✓ nos roteiros que apontam para cá.'
        : proximaPagina() ? 'Ao marcar, você segue para a próxima página do roteiro.' : 'Ao marcar, você volta para a tela anterior.');
  }

  // ----------------------------------------------------- videos e artigos do catalogo (videos.json)
  // O videos.json (gerado por `python3 -m jornada.videos`) diz que short e que artigo vai em cada etapa e em cada
  // chamado. Os titulos vem do catalogo do canal e do Medium, nunca daqui. No app a leitura e /api/videos; no site,
  // dados/videos.json. Nada aqui custa tokens nem conta como dica vista ou como video visto.
  let videosPromessa = null;
  function carregarVideos() {
    if (!videosPromessa) videosPromessa = api('GET', 'videos').then((v) => (v && v.cursos) || {}).catch(() => { videosPromessa = null; return {}; });
    return videosPromessa;
  }

  const idVideoValido = (id) => /^[\w-]{6,20}$/.test(String(id || ''));
  const urlArtigoValida = (u) => /^https:\/\/([\w-]+\.)*medium\.com\//.test(String(u || ''));

  /** O que um grupo (uma etapa ou um chamado) mostra: so os shorts do canal e os artigos do Medium. */
  function apoioDoGrupo(g) {
    return { curtos: ((g && g.videos) || []).filter((v) => v.curto && idVideoValido(v.id)),
      artigos: ((g && g.artigos) || []).filter((a) => urlArtigoValida(a.url)) };
  }

  /** O short na tela: um cartao com o titulo do catalogo; so ao clicar o YouTube (youtube-nocookie) carrega ali mesmo. */
  function cartaoVideo(v) {
    const url = 'https://www.youtube.com/shorts/' + v.id;
    const caixa = h('div', { class: 'video-cartao' });
    const abrir = () => {
      caixa.classList.add('tocando');
      caixa.replaceChildren(
        h('div', { class: 'video-cartao-quadro' }, h('iframe', {
          src: urlDoPlayer({ id: v.id, lista: '' }), title: v.titulo, loading: 'lazy',
          allow: 'autoplay; encrypted-media; picture-in-picture; fullscreen',
          referrerpolicy: 'strict-origin-when-cross-origin',
        })),
        h('div', { class: 'video-cartao-pe' }, h('span', { class: 'titulo' }, v.titulo),
          h('a', { class: 'botao-leve', href: url, target: '_blank', rel: 'noopener noreferrer' }, 'YouTube ↗')));
    };
    caixa.append(h('button', { class: 'video-cartao-abrir', type: 'button', onclick: abrir, title: 'Assistir aqui' },
      h('span', { class: 'video-cartao-play', 'aria-hidden': 'true' }, '▶'),
      h('span', { class: 'video-cartao-texto' }, h('b', null, v.titulo), h('small', null, 'Short do canal · toque para assistir aqui'))));
    return caixa;
  }

  function linkArtigo(a) {
    return h('p', { class: 'artigo-apoio' }, '📰 Artigo no Medium: ', h('a', { href: a.url, target: '_blank', rel: 'noopener noreferrer' }, a.titulo + ' ↗'));
  }

  /** O short da etapa, no alto do roteiro dela (a pasta da etapa e a chave do videos.json). Sem short, sem bloco. */
  function blocoVideosEtapa(cursos, id, caminho) {
    const etapas = ((cursos[id] || {}).etapas) || {};
    const partes = String(caminho || '').split('/');
    const chave = Object.keys(etapas).find((k) => partes.includes(k) || (/^\d+$/.test(k) && partes.some((p) => p.startsWith(k.padStart(2, '0') + '_'))));
    if (!chave) return null;
    const { curtos, artigos } = apoioDoGrupo(etapas[chave]);
    if (!curtos.length && !artigos.length) return null;
    return h('section', { class: 'videos-etapa' },
      curtos.length ? h('p', { class: 'videos-etapa-titulo' }, curtos.length > 1 ? '🎬 Shorts desta etapa' : '🎬 Short desta etapa') : null,
      curtos.map(cartaoVideo), artigos.map(linkArtigo));
  }

  /** A «Dica de apoio (grátis)» de um chamado: o short e o artigo que explicam o conceito, nunca a resposta. */
  function conteudoDicaApoio(g) {
    const { curtos, artigos } = apoioDoGrupo(g);
    if (!curtos.length && !artigos.length) return null;
    return h('div', { class: 'dica-apoio-corpo' }, curtos.map(cartaoVideo), artigos.map(linkArtigo));
  }

  /** O quadro ao lado das 3 dicas de codigo. Nao e dica: nao custa tokens e nao conta como dica vista.
   *  Nasce escondido e aparece quando o videos.json chega, se o chamado tiver short ou artigo. */
  function caixaDicaApoio(d, c) {
    const caixa = h('div', { class: 'caixa dica-apoio', hidden: true, dataset: { chamado: c.id } });
    carregarVideos().then((cursos) => {
      const corpo = conteudoDicaApoio((((cursos[d.id] || {}).chamados) || {})[c.id]);
      if (!corpo) return;
      caixa.append(h('h3', null, '💡 Dica de apoio (grátis)'),
        h('p', { class: 'noar-nota' }, 'Esta dica é grátis: o material explica o conceito por trás do chamado, não a resposta. Ela não conta como dica vista e não tira ' + TOKENS + '.'),
        corpo);
      caixa.hidden = false;
    });
    return caixa;
  }

  /** O mesmo conteudo na vitrine (site e obstaculo): um «💡 Dica de apoio (grátis)» que abre dentro do chamado. */
  function dicaApoioVitrine(d, c) {
    const det = h('details', { class: 'dica-apoio-vitrine', hidden: true, dataset: { chamado: c.id } });
    carregarVideos().then((cursos) => {
      const corpo = conteudoDicaApoio((((cursos[d.id] || {}).chamados) || {})[c.id]);
      if (!corpo) return;
      det.append(h('summary', null, '💡 Dica de apoio (grátis)'),
        h('p', { class: 'noar-nota' }, 'Grátis: explica o conceito por trás do chamado, não a resposta. Não conta como dica vista e não tira ' + TOKENS + '.'),
        corpo);
      det.hidden = false;
    });
    return det;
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
      mudarProgresso(id, { video: v.chave }).then(marcarFeitos).catch(() => {});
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
    if (SITE) return;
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
      dados.origem === 'Makefile' ? oQueEMake(dados.alvos) : null,
      lista);
    detalhes.addEventListener('toggle', () => { memoria.gravar('comandos', detalhes.open); ajustarTerminal(); });
    caixa.append(detalhes);
    caixa.hidden = false;
    ajustarTerminal();
  }

  /** Para quem nunca viu o make: o que e, onde digitar, exemplos desta disciplina e os erros comuns. */
  function oQueEMake(alvos) {
    const tem = (n) => alvos.some((a) => a.nome === n);
    const exemplos = [
      tem('ajuda') && ['make ajuda', 'lista todos os comandos da disciplina'],
      tem('subir') && ['make subir', 'baixa e liga o ambiente (a 1ª vez demora: baixa as imagens)'],
      tem('status') && ['make status', 'mostra onde você parou e a próxima etapa'],
      tem('conferir') && ['make conferir e=1', 'confere a etapa 1 e diz o que falta'],
      tem('parar') && ['make parar', 'desliga o ambiente, sem apagar os seus dados'],
    ].filter(Boolean);
    const det = h('details', { class: 'o-que-e-make' },
      h('summary', null, 'O que é o make? Como uso estes comandos?'),
      h('p', null, 'Cada botão abaixo é um atalho da disciplina. Por baixo, ele roda ', h('code', null, 'make'), ' + o nome do atalho. ',
        'Os atalhos ficam num arquivo chamado ', h('code', null, 'Makefile'), ', na pasta da disciplina.'),
      h('p', null, h('b', null, 'Clicar ou digitar dá no mesmo.'), ' Para digitar, abra um ', h('b', null, '+ terminal'),
        ' na bancada: ele já começa dentro da pasta da disciplina. Escreva o comando e aperte Enter.'),
      exemplos.length ? h('ul', { class: 'exemplos-make' }, exemplos.map(([c, o]) => h('li', null, h('code', null, c), h('span', null, o)))) : null,
      h('p', { class: 'make-erros' }, h('b', null, 'Deu erro?')),
      h('ul', { class: 'make-erros' },
        h('li', null, h('code', null, 'make: command not found'), ' — o make não está instalado. Linux ou Windows (WSL): ',
          h('code', null, 'sudo apt install make'), '. Mac: ', h('code', null, 'xcode-select --install'), '.'),
        h('li', null, h('code', null, 'No rule to make target'), ' — o nome do atalho está errado, ou o terminal está fora da pasta da disciplina. Rode ',
          h('code', null, 'make ajuda'), ' para ver os nomes certos.')));
    det.addEventListener('toggle', ajustarTerminal);
    return det;
  }

  function linhaDeComando(id, a) {
    const texto = a.comando || 'make ' + a.nome;
    const rodar = async (parametros) => {
      if (a.perigoso && !window.confirm(texto + '\n\n' + a.descricao + '\n\nRodar mesmo assim?')) return;
      try { await abrirComAviso({ tipo: 'comando', disciplina: id, alvo: a.nome, parametros }); }
      catch (e) {
        if (e.dados && e.dados.trabalho_dica) location.hash = rotaTrabalho(id, 'c/' + e.dados.trabalho_dica);
        recado(e.message, true);
      }
    };
    const botao = h('button', { class: 'comando' + (a.perigoso ? ' perigoso' : ''), type: 'button', title: texto },
      h('span', { class: 'nome' }, a.comando ? null : h('i', { class: 'mk' }, 'make '), h('span', null, a.nome)), h('span', { class: 'descricao' }, a.descricao));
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
  // dois paineis: Terminal (o aluno digita: shell, psql) e Saida dos comandos (Conferir, Comandos, Atualizar)
  const T = { mapa: new Map(), visivel: { terminal: null, saida: null } };
  const grupoDe = (info) => (info.tipo === 'shell' || info.interativo ? 'terminal' : 'saida');
  const PAINEL = { terminal: { abas: 'j-abas', telas: 'j-telas' }, saida: { abas: 'j-abas-saida', telas: 'j-telas-saida' } };
  const doGrupo = (g) => [...T.mapa.values()].filter((x) => x.grupo === g);

  function atualizarPaineis() {
    const temTerminal = doGrupo('terminal').length > 0;
    $('j-telas-vazio').hidden = temTerminal;
    $('j-terminais').classList.toggle('sem-terminal', !temTerminal);
    $('j-painel-saida').hidden = doGrupo('saida').length === 0;
  }
  const TEMA = {
    background: '#00000000', foreground: '#c9f5da', cursor: '#3dff8f', selectionBackground: '#1d5236',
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
    const grupo = grupoDe(s);
    const tela = h('div', { class: 'tela' });
    $(PAINEL[grupo].telas).append(tela);
    const term = new Terminal({
      fontFamily: getComputedStyle(document.documentElement).getPropertyValue('--mono').trim() || 'monospace',
      fontSize: 13, lineHeight: 1.15, cursorBlink: true, scrollback: 8000, allowTransparency: true, theme: TEMA,
    });
    const fit = new FitAddon.FitAddon();
    term.loadAddon(fit);
    term.open(tela);
    r = { info: { ...s }, grupo, term, fit, tela, aba: null, fila: '', enviando: false, pronta: null, avisar: null };
    r.pronta = new Promise((ok) => { r.avisar = ok; });
    r.fim = new Promise((ok) => { r.acabou = ok; });
    term.onData((dados) => digitar(r, dados));
    term.onResize(({ cols, rows }) => {
      if (r.info.viva) api('POST', 'sessoes/' + r.info.id + '/tamanho', { cols, linhas: rows }).catch(() => {});
    });
    r.aba = h('div', { class: 'aba', role: 'tab' },
      h('button', { class: 'rotulo', type: 'button', onclick: () => ativar(s.id) }),
      h('span', { class: 'estado', 'aria-hidden': 'true' }),
      h('button', { class: 'fechar', type: 'button', 'aria-label': grupo === 'terminal' ? 'Fechar este terminal' : 'Fechar esta saída', onclick: () => fecharSessao(s.id) }, '×'));
    $(PAINEL[grupo].abas).append(r.aba);
    T.mapa.set(s.id, r);
    pintarAba(r);
    atualizarPaineis();
    return r;
  }

  /** `make conferir` sai com codigo diferente de zero quando ha item pendente: e resultado, nao falha. */
  const pendente = (info) => !info.viva && info.codigo > 0 && info.codigo < 126 && /^make conferir\b/.test(info.titulo);

  function pintarAba(r) {
    const { info } = r;
    const d = info.disciplina && disciplina(info.disciplina);
    r.aba.querySelector('.rotulo').textContent = info.titulo;
    r.aba.title = info.titulo + (d ? ' · ' + d.titulo : '');
    r.aba.classList.toggle('ativa', T.visivel[r.grupo] === info.id);
    r.aba.classList.toggle('ok', !info.viva && info.codigo === 0);
    r.aba.classList.toggle('pendente', pendente(info));
    r.aba.classList.toggle('falhou', !info.viva && info.codigo !== 0 && !pendente(info));
    r.aba.querySelector('.estado').textContent = info.viva ? '' : (info.codigo === 0 ? '✓' : (pendente(info) ? '!' : '✗'));
    r.aba.setAttribute('aria-selected', String(T.visivel[r.grupo] === info.id));
  }

  /** Mostra a sessao no painel dela. O teclado so vai para o Terminal: abrir uma saida (Conferir) nao o tira de la. */
  function ativar(id, focar = true) {
    const r = T.mapa.get(id);
    if (!r) return;
    T.visivel[r.grupo] = id;
    for (const x of T.mapa.values()) { if (x.grupo === r.grupo) x.tela.classList.toggle('ativa', x.info.id === id); pintarAba(x); }
    atualizarPaineis();
    r.aba.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    ajustarTerminal();
    // o teclado fica no Terminal: depois do Conferir, o aluno continua digitando onde estava
    const teclado = r.grupo === 'terminal' ? r : T.mapa.get(T.visivel.terminal);
    if (focar && teclado) teclado.term.focus();
  }

  function removerSessao(id) {
    const r = T.mapa.get(id);
    if (!r) return;
    r.term.dispose();
    r.tela.remove();
    r.aba.remove();
    T.mapa.delete(id);
    if (T.visivel[r.grupo] === id) {
      T.visivel[r.grupo] = null;
      const resto = doGrupo(r.grupo);
      if (resto.length) ativar(resto[resto.length - 1].info.id);
    }
    atualizarPaineis();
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
      for (const g of ['terminal', 'saida']) {
        const r = T.mapa.get(T.visivel[g]);
        const caixa = $(PAINEL[g].telas);
        if (!r || caixa.clientWidth < 80 || caixa.clientHeight < 40) continue;
        try { r.fit.fit(); } catch { /* ainda sem medida */ }
      }
    });
  }

  function tamanhoAtual() {
    const r = T.mapa.get(T.visivel.terminal) || T.mapa.get(T.visivel.saida);
    return r ? { cols: r.term.cols, linhas: r.term.rows } : { cols: 100, linhas: 24 };
  }

  /** Saida do processo na tela; de quebra, anota se o terminal aceita colagem em bloco. */
  function receber(r, d) {
    r.term.write(bytes(d), () => { if (r.term.modes.bracketedPasteMode) r.aceitouBloco = true; });
  }

  async function abrirSessao(pedido) {
    if (SITE) throw new Error(SO_OLHAR);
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

  /** A disciplina da tela: a do roteiro aberto ou a do Meu trabalho (os chamados tambem tem comandos). */
  function disciplinaDaTela() {
    if (E.doc) return E.doc.id;
    return E.rota.tela === 'trabalho' && E.rota.id ? E.rota.id : null;
  }

  async function colarNoTerminal(texto) {
    const id = disciplinaDaTela();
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
    let r = T.mapa.get(T.visivel.terminal);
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
    const id = disciplinaDaTela();
    if (!id) { recado('Use o botão copiar e cole no terminal da disciplina.'); return; }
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
    const id = disciplinaDaTela();
    if (!id) { recado('Use o botão copiar e cole no psql da disciplina.'); return; }
    const serve = (r) => r && r.info.viva && r.info.disciplina === id && /\bpsql/.test(r.info.titulo);
    let r = T.mapa.get(T.visivel.terminal);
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
    if (SITE) return;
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
        for (const g of ['terminal', 'saida']) {
          const lista = doGrupo(g);
          if (!T.visivel[g] && lista.length) ativar(lista[lista.length - 1].info.id, false);
        }
        atualizarBancada();
      } else if (e.t === 'abriu') {
        const r = garantirSessao(e.sessao);
        if (!T.visivel[r.grupo]) ativar(r.info.id, false);
        atualizarBancada();
      } else if (e.t === 'saida') {
        const r = T.mapa.get(e.s);
        if (r) { receber(r, e.d); r.avisar(); }
      } else if (e.t === 'fim') {
        const r = T.mapa.get(e.s);
        if (e.trabalho) aoTrabalho(e.trabalho);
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
    if (SITE) return;
    try { E.noar = await api('GET', 'agora'); } catch { return; }
    const retrato = JSON.stringify([E.noar.docker, E.noar.disciplinas, E.noar.outros]);
    if (retrato === noArAntes) return;     // nada mudou: nao mexe na tela
    noArAntes = retrato;
    renderNoAr();
    pintarAmbiente();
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
    const automatico = E.rota.tela === 'disciplina' || E.rota.tela === 'trabalho' || T.mapa.size > 0 || !!E.video;
    // no site, a bancada so abre para o video: nao ha terminal nem comandos
    const aberta = SITE ? !!E.video : E.bancada == null ? automatico : E.bancada;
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


  // ---------------------------------------------------------- meu trabalho
  // Para o aluno do MBA: cadastro, codigos do Cogno, etapas, chamados com
  // relogio e dicas, e a chave de entrega. Quem nao se cadastra nao ve nada disto.
  const W = { resumo: null, painel: null, recebido: 0, resultado: null, rodando: new Set(), ganhou: false };
  const fmt = (n) => Number(n || 0).toLocaleString('pt-BR');
  const moeda = (n) => h('span', { class: 'm' }, TOKEN_ICONE + ' ' + fmt(n));
  const dataBR = (iso) => (iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : '');
  const quandoBR = (iso) => (iso ? dataBR(iso) + ' às ' + iso.slice(11, 16) : '');
  const duracao = (s) => { s = Math.max(0, Math.floor(s)); return Math.floor(s / 3600) + 'h' + String(Math.floor((s % 3600) / 60)).padStart(2, '0'); };
  const ehAluno = () => !!(E.inicio && E.inicio.aluno);
  const comEntrega = (d) => !!(d && d.avaliacao);
  const rotaTrabalho = (id, resto) => '#/t/' + encodeURIComponent(id) + (resto ? '/' + resto : '');
  const NIVEL_COR = { junior: '🟢', pleno: '🟡', senior: '🔴' };

  /** Botao "?" e o texto que ele mostra: uma frase e, se der, um exemplo. */
  function ajuda(texto) {
    const p = h('p', { class: 'ajuda-texto', hidden: true }, texto);
    const botao = h('button', { class: 'ajuda', type: 'button', 'aria-label': 'O que é isso?', 'aria-expanded': 'false',
      onclick: () => { p.hidden = !p.hidden; botao.setAttribute('aria-expanded', String(!p.hidden)); } }, '?');
    return { botao, texto: p };
  }

  /** O som da entrada, sintetizado aqui mesmo (nenhum arquivo de audio): um zumbido grave, os bipes da chuva de
   *  dados e, no mergulho, um whoosh com uma queda grave. Devolve null se o navegador nao tem Web Audio. */
  function somDaEntrada() {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    let ac;
    try { ac = new AC(); } catch { return null; }
    if (ac.state === 'suspended') ac.resume().catch(() => {});
    const VOLUME = 0.22;
    const t0 = ac.currentTime;
    const mestre = ac.createGain();
    mestre.gain.setValueAtTime(0, t0);
    mestre.gain.linearRampToValueAtTime(VOLUME, t0 + 0.4);
    mestre.connect(ac.destination);
    // o zumbido: tres ondas graves, um pouco desafinadas, abafadas por um filtro que respira devagar
    const filtro = ac.createBiquadFilter();
    filtro.type = 'lowpass';
    filtro.frequency.value = 320;
    const zumbido = ac.createGain();
    zumbido.gain.value = 0.35;
    filtro.connect(zumbido);
    zumbido.connect(mestre);
    const ondas = [55, 82.4, 110.6].map((f, i) => {
      const o = ac.createOscillator();
      o.type = i === 2 ? 'sine' : 'sawtooth';
      o.frequency.value = f;
      o.detune.value = (i - 1) * 7;
      o.connect(filtro);
      o.start(t0);
      return o;
    });
    const respiro = ac.createOscillator();
    const fundo = ac.createGain();
    respiro.frequency.value = 0.35;
    fundo.gain.value = 120;
    respiro.connect(fundo);
    fundo.connect(filtro.frequency);
    respiro.start(t0);
    // os bipes da chuva: curtos, agudos, cada um num lado
    let vivo = true;
    const bipe = () => {
      if (!vivo) return;
      const t = ac.currentTime;
      const o = ac.createOscillator();
      o.type = 'square';
      o.frequency.setValueAtTime(700 + Math.random() * 2300, t);
      const g = ac.createGain();
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.04 + Math.random() * 0.05, t + 0.005);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.04 + Math.random() * 0.05);
      o.connect(g);
      if (ac.createStereoPanner) {
        const lado = ac.createStereoPanner();
        lado.pan.value = Math.random() * 2 - 1;
        g.connect(lado);
        lado.connect(mestre);
      } else g.connect(mestre);
      o.start(t);
      o.stop(t + 0.12);
      setTimeout(bipe, 40 + Math.random() * 110);
    };
    bipe();
    return {
      mudo(sim) {
        const t = ac.currentTime;
        mestre.gain.cancelScheduledValues(t);
        mestre.gain.setTargetAtTime(sim ? 0 : VOLUME, t, 0.05);
      },
      mergulho() {
        vivo = false;
        const t = ac.currentTime;
        const ruido = ac.createBuffer(1, Math.floor(ac.sampleRate * 0.9), ac.sampleRate);
        const d = ruido.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        const fonte = ac.createBufferSource();
        fonte.buffer = ruido;
        const faixa = ac.createBiquadFilter();
        faixa.type = 'bandpass';
        faixa.Q.value = 1.2;
        faixa.frequency.setValueAtTime(300, t);
        faixa.frequency.exponentialRampToValueAtTime(5000, t + 0.6);
        const g = ac.createGain();
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(0.9, t + 0.25);
        g.gain.exponentialRampToValueAtTime(0.001, t + 0.85);
        fonte.connect(faixa);
        faixa.connect(g);
        g.connect(mestre);
        fonte.start(t);
        const queda = ac.createOscillator();
        queda.frequency.setValueAtTime(220, t);
        queda.frequency.exponentialRampToValueAtTime(40, t + 0.7);
        const g2 = ac.createGain();
        g2.gain.setValueAtTime(0.6, t);
        g2.gain.exponentialRampToValueAtTime(0.001, t + 0.8);
        queda.connect(g2);
        g2.connect(mestre);
        queda.start(t);
        queda.stop(t + 0.85);
        zumbido.gain.setTargetAtTime(0, t, 0.15);
      },
      parar() {
        vivo = false;
        const t = ac.currentTime;
        mestre.gain.cancelScheduledValues(t);
        mestre.gain.setTargetAtTime(0, t, 0.08);
        setTimeout(() => {
          for (const o of [...ondas, respiro]) { try { o.stop(); } catch { /* ja parou */ } }
          ac.close().catch(() => {});
        }, 500);
      },
    };
  }

  /** Entrar numa disciplina pela tela inicial: a chuva de codigo cai, o nome dela se decifra no meio, uma barra
   *  mostra a missao carregando e a tela mergulha para dentro. Dura de 3 a 5 s (sorteado), com som; um clique ou uma
   *  tecla pula, e o botao do canto desliga o som (fica guardado). cobriu() desenha a disciplina por baixo quando a
   *  tela ja esta escura. Devolve false para quem pediu menos movimento ao sistema: ai a tela troca direto. */
  function entrarNaMatrix(titulo, cobriu) {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
    const velha = document.querySelector('.entrada-matrix');
    if (velha) velha.remove();
    const DURA = 3000 + Math.floor(Math.random() * 2001);
    const cv = h('canvas', { 'aria-hidden': 'true' });
    const texto = h('span');
    const carga = h('div', { class: 'entrada-carga' });
    let comSom = memoria.ler('som_entrada', true) !== false;
    const botaoSom = h('button', { class: 'entrada-som', type: 'button' });
    const pintarBotao = () => {
      botaoSom.textContent = comSom ? '🔊 som' : '🔇 sem som';
      botaoSom.setAttribute('aria-label', comSom ? 'Desligar o som da entrada' : 'Ligar o som da entrada');
      botaoSom.setAttribute('aria-pressed', comSom ? 'false' : 'true');
    };
    pintarBotao();
    const caixa = h('div', { class: 'entrada-matrix' }, cv,
      h('div', { class: 'entrada-titulo', 'aria-hidden': 'true' }, h('small', null, 'conectando à missão'), texto, carga),
      h('span', { class: 'entrada-pular', 'aria-hidden': 'true' }, 'clique ou tecle para pular'), botaoSom);
    document.body.append(caixa);
    let som = comSom ? somDaEntrada() : null;
    botaoSom.addEventListener('click', (ev) => {
      ev.stopPropagation();
      comSom = !comSom;
      memoria.gravar('som_entrada', comSom);
      pintarBotao();
      if (comSom && !som) som = somDaEntrada();
      if (som) som.mudo(!comSom);
    });
    const ctx = cv.getContext('2d');
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = Math.max(1, Math.floor(window.innerWidth * dpr));
    cv.height = Math.max(1, Math.floor(window.innerHeight * dpr));
    const simbolos = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉ01234567890$_<>{}=+*'.split('');
    const sorteio = () => simbolos[(Math.random() * simbolos.length) | 0];
    const mono = getComputedStyle(document.documentElement).getPropertyValue('--mono').trim() || 'monospace';
    // tres camadas dao a profundidade: longe (pequena, lenta, apagada), meio e perto (grande, rapida, clara)
    const camadas = [[11, 0.8, 0.35], [16, 1.3, 0.7], [24, 2, 1]].map(([px, passo, luz]) => {
      const f = Math.round(px * dpr);
      const linhas = cv.height / f;
      return { f, passo, luz, y: Array.from({ length: Math.ceil(cv.width / f) }, () => Math.random() * linhas * 1.2 - linhas * 0.9) };
    });
    const pintar = () => {
      ctx.globalAlpha = 1;
      ctx.fillStyle = 'rgba(0, 0, 0, 0.14)';
      ctx.fillRect(0, 0, cv.width, cv.height);
      for (const c of camadas) {
        ctx.font = c.f + 'px ' + mono;
        ctx.globalAlpha = c.luz;
        for (let i = 0; i < c.y.length; i++) {
          const y = c.y[i] * c.f;
          if (y > 0) {
            ctx.fillStyle = '#22c873';
            ctx.fillText(sorteio(), i * c.f, y - c.f);
            ctx.fillStyle = '#e2ffef';
            ctx.fillText(sorteio(), i * c.f, y);
          }
          c.y[i] = y > cv.height && Math.random() > 0.9 ? Math.random() * -8 : c.y[i] + c.passo;
        }
      }
    };
    const t0 = performance.now();
    let pronto = 0;
    const decifrar = (agora) => {
      const k = Math.max(0, Math.min(titulo.length, Math.floor((agora - t0 - 150) / (DURA * 0.5) * titulo.length)));
      texto.textContent = titulo.slice(0, k) + Array.from(titulo.slice(k), (ch) => (ch === ' ' ? ' ' : sorteio())).join('');
      // a barra anda aos trancos, como um carregamento de verdade, e chega a 100% antes do mergulho
      const alvo = Math.min(1, (agora - t0) / (DURA - 700));
      if (pronto < alvo && Math.random() < 0.6) pronto += (alvo - pronto) * (0.2 + Math.random() * 0.5);
      if (alvo >= 1) pronto = 1;
      const cheios = Math.round(pronto * 16);
      carga.textContent = '▰'.repeat(cheios) + '▱'.repeat(16 - cheios) + ' ' + String(Math.floor(pronto * 100)).padStart(3) + '%';
    };
    let antes = 0;
    let fim = false;
    let avisou = false;
    let mergulhou = false;
    const avisar = () => { if (!avisou) { avisou = true; cobriu(); } };
    const quadro = (agora) => {
      if (fim) return;
      requestAnimationFrame(quadro);
      if (agora - antes < 33) return;
      antes = agora;
      pintar();
      decifrar(agora);
    };
    const acabar = () => {
      if (fim) return;
      fim = true;
      caixa.remove();
      window.removeEventListener('keydown', aoTeclar, true);
      if (som) som.parar();
    };
    const mergulhar = (rapido) => {
      avisar();
      if (rapido) caixa.classList.add('rapido');
      if (mergulhou) return;
      mergulhou = true;
      caixa.classList.add('mergulho');
      if (som) som.mergulho();
      setTimeout(acabar, rapido ? 300 : 620);
    };
    const aoTeclar = (ev) => {
      if (ev.target === botaoSom || ['Tab', 'Shift', 'Control', 'Alt', 'Meta'].includes(ev.key)) return;
      mergulhar(true);
    };
    caixa.addEventListener('click', () => mergulhar(true));
    window.addEventListener('keydown', aoTeclar, true);
    requestAnimationFrame(quadro);
    setTimeout(avisar, 260);
    setTimeout(() => mergulhar(false), DURA - 620);
    return true;
  }

  /** A chuva de caracteres do topo. Para sozinha quando o canvas sai da pagina. */
  function chuva(canvas) {
    const ctx = canvas.getContext('2d');
    const simbolos = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉ01234567890$_<>{}=+*'.split('');
    const mono = getComputedStyle(document.documentElement).getPropertyValue('--mono').trim() || 'monospace';
    let colunas = [];
    let largura = 0;
    let fonte = 14;
    let antes = 0;
    const medir = () => {
      const r = canvas.getBoundingClientRect();
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.max(1, Math.floor(r.width * dpr));
      canvas.height = Math.max(1, Math.floor(r.height * dpr));
      largura = r.width;
      fonte = Math.round(14 * dpr);
      colunas = Array.from({ length: Math.ceil(canvas.width / fonte) }, () => Math.floor(Math.random() * -40));
    };
    const pintar = () => {
      // apaga devagar o que ja foi desenhado: o canvas continua transparente, sem caixa escura
      ctx.globalCompositeOperation = 'destination-out';
      ctx.fillStyle = 'rgba(0, 0, 0, 0.16)';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.globalCompositeOperation = 'source-over';
      ctx.font = fonte + 'px ' + mono;
      for (let i = 0; i < colunas.length; i++) {
        const y = colunas[i] * fonte;
        ctx.fillStyle = Math.random() < 0.05 ? '#e2ffef' : '#22c873';
        ctx.fillText(simbolos[(Math.random() * simbolos.length) | 0], i * fonte, y);
        colunas[i] = y > canvas.height && Math.random() > 0.97 ? 0 : colunas[i] + 1;
      }
    };
    medir();
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { for (let k = 0; k < 60; k++) pintar(); return; }
    const quadro = (t) => {
      if (!canvas.isConnected) return;
      requestAnimationFrame(quadro);
      if (t - antes < 60) return;
      antes = t;
      if (Math.abs(canvas.getBoundingClientRect().width - largura) > 2) medir();
      pintar();
    };
    requestAnimationFrame(quadro);
  }

  /** O resumo do Meu trabalho, nunca mais velho do que o que a tela ja recebeu. Se algo foi gravado enquanto ele vinha
   *  (um credito colado), a resposta pode ser a de antes: pede de novo. Se chegou depois da de um pedido mais novo, vale
   *  a mais nova. */
  let pedidos = 0;
  let ultimo = { n: 0, resumo: null };
  async function pedirResumo() {
    for (;;) {
      const antes = gravacoes;
      const n = ++pedidos;
      const resumo = await api('GET', 'trabalho');
      if (antes !== gravacoes) continue;
      if (n > ultimo.n) ultimo = { n, resumo };
      return ultimo.resumo;
    }
  }

  /** Redesenha uma secao em volta da caixa onde o aluno cola o codigo, sem tocar nela: trocar a caixa no meio do colar
   *  ou do clique perderia o texto, o cursor ou o clique. */
  function redesenharEmVolta(velha, nova, caixa) {
    const fica = velha.querySelector(':scope > ' + caixa);
    const partes = [...nova.childNodes];
    const i = partes.indexOf(nova.querySelector(':scope > ' + caixa));
    if (!fica || i < 0) { velha.replaceWith(nova); return; }
    while (fica.previousSibling) fica.previousSibling.remove();
    while (fica.nextSibling) fica.nextSibling.remove();
    fica.before(...partes.slice(0, i));
    fica.after(...partes.slice(i + 1));
  }

  async function carregarResumo() {
    if (!ehAluno()) { W.resumo = null; pintarMoedas(); return; }
    try { W.resumo = await pedirResumo(); } catch { return; }
    pintarMoedas();
    if (E.rota.tela === 'inicio' && E.inicio) renderInicio();
    else atualizarTrilhaRoteiro();
  }

  function pintarMoedas() {
    const el = $('j-moedas');
    const br = $('j-brasao');
    el.hidden = br.hidden = !W.resumo || !W.resumo.aluno;
    if (!el.hidden) {
      const falta = W.resumo.a_confirmar || 0;
      br.replaceChildren(brasao(W.resumo.aluno, W.resumo.nivel_brasao, 22));
      br.title = 'Seu brasão e insígnias: ' + W.resumo.insignias.filter((i) => i.ganhou).length + ' de ' + W.resumo.insignias.length;
      el.replaceChildren(moeda(W.resumo.total),
        falta ? h('small', { class: 'a-confirmar' }, '+' + fmt(falta)) : '');
      el.title = 'Seus tokens de conhecimento confirmados pelo Cogno' + (falta ? '; +' + fmt(falta) + ' a confirmar: entregue a chave' : '');
    }
  }

  // ------------------------------------------------------- apresentacao
  /** A primeira vez: 4 passos curtos, com o cadastro no meio. */
  function apresentacao(depois, comeco) {
    const dlg = $('j-dialogo');
    let passo = comeco || 0;
    let fechouCerto = false;
    let temCodigo = false;   // o que o cadastro responde
    const nome = h('input', { id: 'j-nome', autocomplete: 'name', maxlength: '80', value: (E.inicio.aluno || {}).nome || '' });
    const email = h('input', { id: 'j-email', type: 'email', autocomplete: 'email', maxlength: '120', value: (E.inicio.aluno || {}).email || '' });
    const erroNome = h('p', { class: 'campo-erro', hidden: true });
    const erroEmail = h('p', { class: 'campo-erro', hidden: true });
    const indicado = h('input', { id: 'j-indicado', maxlength: '20', placeholder: 'LIGA-……', autocomplete: 'off', value: (E.inicio.aluno || {}).indicado || '' });
    const erroIndicado = h('p', { class: 'campo-erro', hidden: true });
    let escolhido = (E.inicio.aluno || {}).brasao || { emblema: 0, cor: 0 };
    const seletor = escolhaBrasao(escolhido, (e) => { escolhido = Object.assign({}, e); }, () => nome.value);
    nome.addEventListener('input', () => seletor.atualizar());
    const botoes = (...b) => h('div', { class: 'acoes' }, ...b);
    const voltar = () => h('button', { class: 'botao-2', type: 'button', onclick: () => { passo--; desenhar(); } }, '◀ Voltar');
    const seguir = (texto, acao) => h('button', { class: 'botao', type: 'button', onclick: acao || (() => { passo++; desenhar(); }) }, texto);
    const salvar = async () => {
      for (const [c, e] of [[nome, erroNome], [email, erroEmail], [indicado, erroIndicado]]) { c.parentElement.classList.remove('ruim'); e.hidden = true; }
      try {
        const r = await api('POST', 'trabalho/cadastro', { nome: nome.value, email: email.value, indicado: indicado.value, brasao: escolhido });
        E.inicio.aluno = r.aluno;
        temCodigo = !!r.tem_codigo;
        passo++;
        desenhar();
      } catch (e) {
        const qual = e.dados && e.dados.campo;
        const campo = qual === 'nome' ? [nome, erroNome] : qual === 'indicado' ? [indicado, erroIndicado] : [email, erroEmail];
        campo[0].parentElement.classList.add('ruim');
        campo[1].textContent = e.message;
        campo[1].hidden = false;
        campo[0].focus();
      }
    };
    // sem curso aberto, quem ainda não colou nenhum código começa por Primeiros passos, se ele estiver instalado
    // ou se não houver curso com entrega (quem só tem outro curso com entrega continua pedindo o código dele)
    const dePrimeirosPassos = () => {
      const aberto = lerRota().id;
      if (aberto) return aberto === PRIMEIROS_PASSOS;
      const instalados = E.inicio.disciplinas.filter((d) => d.instalada && comEntrega(d));
      return !temCodigo && (!instalados.length || instalados.some((d) => d.id === PRIMEIROS_PASSOS));
    };
    // quem já colou código (do curso aberto ou, sem curso aberto, de qualquer um) não lê como abrir: só de onde vem o próximo
    const jaAbriu = () => {
      const id = lerRota().id;
      const rd = id && (W.painel && W.painel.disciplina === id ? W.painel : W.resumo && (W.resumo.disciplinas || []).find((x) => x.id === id));
      return id ? !!(rd && rd.niveis.some((n) => n.estado !== 'sem_codigo')) : temCodigo;
    };
    const corpos = [
      () => [h('h2', null, 'Bem-vindo à Liga Sudoers'),
        h('p', null, 'A Liga Sudoers está formando Guardiões para reconstruir o Pergaminho Sagrado, e você entra como recruta: primeiro faz o passo a passo da disciplina, depois resolve chamados de verdade, como no dia a dia de uma empresa.'),
        h('div', { class: 'mini-caminho' }, [['Iniciante', 'passo a passo'], ['Júnior', '3 chamados'], ['Pleno', '3 chamados'], ['Sênior', '3 chamados']]
          .map(([n, s]) => h('div', null, h('b', null, n), h('small', null, s)))),
        h('p', null, 'Cada tarefa rende ', h('span', { class: 'm' }, TOKEN_ICONE + ' tokens de conhecimento'), ', que o Cogno confirma quando você entrega. Eles não são dinheiro e não mudam a sua nota: mostram o quanto você trabalhou.'),
        botoes(seguir('Próximo ▶'), h('a', { class: 'botao-leve', href: '#/liga', onclick: () => dlg.close() }, 'Conhecer a história da Liga')), criador()],
      () => [h('h2', null, 'Quem é você?'),
        h('p', null, 'Use o mesmo e-mail com que você fala com o Cogno. Os códigos que ele manda são feitos para esse e-mail.'),
        h('label', { class: 'campo' }, h('span', null, 'Nome completo'), nome, erroNome),
        h('label', { class: 'campo' }, h('span', null, 'E-mail'), email, erroEmail),
        h('label', { class: 'campo' }, h('span', null, 'Código de quem indicou você (se alguém indicou)'), indicado, erroIndicado),
        h('div', { class: 'campo' }, h('span', null, 'Seu brasão de Aspirante (dá para trocar depois)'), seletor,
          h('p', { class: 'noar-nota' }, 'É a sua marca na Liga: aparece no topo da tela, no cartão que você pode baixar e na chave de entrega. Escolha um emblema e uma cor; as suas iniciais vão no centro. A borda cresce quando você fecha um nível e o Cogno confirma.')),
        h('p', { class: 'noar-nota' }, 'Fica só na sua máquina, em ~/.jornada. A chave de entrega leva só o seu código de herói, feito a partir do e-mail, para o Cogno saber que o trabalho é seu.'),
        botoes(voltar(), seguir('Salvar e continuar ▶', salvar))],
      () => [h('h2', null, 'O código de abertura'),
        h('p', null, 'Cada nível começa com um código que o Cogno manda no seu privado. Ele libera o nível e traz o prazo.'),
        h('ol', { class: 'lista-passos' },
          dePrimeirosPassos()
            ? h('li', null, lerRota().id ? 'Cole' : 'Em Primeiros passos, cole', ' a mensagem do seu certificado, inteira, no ', grupoLiga(), ' ou no privado do Oráculo. ' + COMO_CHEGA + CONVITE_ENTRADA + ' ', ...semCertificado())
            : jaAbriu() ? h('li', null, 'O código do próximo nível chega no seu privado, depois que você entrega a chave com o nível completo.')
            : h('li', null, ...comoAbre(lerRota().id || (E.inicio.disciplinas.find((d) => d.instalada && CURSO_ANTERIOR[d.id]) || {}).id)),
          h('li', null, 'Copie o código. Ele começa assim: ', h('span', { class: 'exemplo-codigo' }, 'OS-3T8H…')),
          h('li', null, 'No app, abra ', h('b', null, 'Meu trabalho'), ' na disciplina e cole no campo ', h('b', null, 'Código do Cogno'), '.')),
        botoes(voltar(), seguir('Próximo ▶'))],
      () => [h('h2', null, 'Como entregar'),
        h('ol', { class: 'lista-passos' },
          h('li', null, 'Em cada etapa, clique em ', h('b', null, 'Conferir'), '. Só conta o que passa pelo app.'),
          h('li', null, 'Terminou um nível? Clique em ', h('b', null, 'Entregar'), ' e copie a chave.'),
          h('li', null, 'Cole a chave no grupo da Liga ou, se preferir, no privado do Cogno. Ele pode fazer uma pergunta sobre o que você fez, que no grupo vale o dobro. Depois confere e responde com o crédito dos seus tokens. Com o nível completo, o código do próximo chega no seu privado.')),
        h('p', null, 'Errar não custa nada. Nos chamados, as dicas ajudam quando você travar: a 1ª é sempre grátis.'),
        botoes(voltar(), seguir('Começar ▶', () => { fechouCerto = true; dlg.close(); }))],
    ];
    const desenhar = () => {
      const topo = h('div', { class: 'apres-topo' }, h('canvas', { class: 'chuva' }), h('div', { class: 'marca-grande' }, h('img', { src: '/logo.jpg', alt: '', width: '40', height: '40' }), 'Liga Sudoers'));
      const corpo = h('div', { class: 'apres-corpo' },
        h('div', { class: 'passos' }, [0, 1, 2, 3].map((i) => h('i', { class: i === passo ? 'atual' : i < passo ? 'feito' : '' })),
          h('span', { class: 'passos-rotulo' }, 'passo ' + (passo + 1) + ' de 4')),
        ...corpos[passo]());
      dlg.replaceChildren(h('div', { class: 'apresentacao' }, topo, corpo));
      chuva(topo.querySelector('canvas'));
      const primeiro = corpo.querySelector('input, .botao');
      if (primeiro) primeiro.focus();
    };
    dlg.addEventListener('close', () => {
      if (ehAluno()) carregarResumo().then(() => { if (fechouCerto && depois) depois(); else navegar(); });
    }, { once: true });
    desenhar();
    dlg.showModal();
  }

  // --------------------------------------------------------------- telas
  function migalhasTrabalho(d, rota) {
    const partes = [h('span', { class: 'sep' }, '/'), h('a', { href: rotaDoc(d.id, '') }, d.titulo),
      h('span', { class: 'sep' }, '/'), h('a', { href: rotaTrabalho(d.id) }, 'Meu trabalho')];
    if (rota.sub === 'c') partes.push(h('span', { class: 'sep' }, '/'), h('span', null, 'Chamado ' + rota.c));
    if (rota.sub === 'entregar') partes.push(h('span', { class: 'sep' }, '/'), h('span', null, 'Entregar'));
    $('j-migalhas').replaceChildren(...partes);
  }

  function semCadastro(d) {
    return h('div', { class: 'trabalho' },
      h('p', { class: 'sobre' }, 'Meu trabalho'), h('h1', null, d ? d.titulo : 'Seus tokens de conhecimento'),
      h('p', null, 'Esta parte é para a Liga Sudoers (Os escolhidos), os alunos e mentorandos: o app registra o que você conferir, os chamados que resolver, e gera a chave que você entrega no ', grupoLiga(), ' ou no privado do Cogno.'),
      h('p', null, h('button', { class: 'botao', type: 'button', onclick: () => apresentacao(() => navegar()) }, 'Entrar como aluno')));
  }

  async function renderTrabalho(rota) {
    const d = disciplina(rota.id);
    if (!d) { location.hash = '#/'; return; }
    if (SITE) {
      E.doc = null;
      migalhas(d, '');
      document.title = 'Meu trabalho · ' + d.titulo + ' · Jornada';
      await carregarResumo();
      const agora = lerRota();
      if (agora.tela !== 'trabalho' || agora.id !== rota.id) return;
      // o Meu trabalho no site e a mesma tela, em modo vitrine (sem botoes), com o convite para instalar no fim
      $('j-principal').replaceChildren(telaPainel(d, painelSintetico(d), { vitrine: true }));
      $('j-principal').scrollTop = 0;
      return;
    }
    if (!d.instalada) { location.hash = rotaDoc(d.id, ''); return; }
    E.doc = null;
    migalhasTrabalho(d, rota);
    renderLateral(d, null);
    renderComandos(d);
    const principal = $('j-principal');
    document.title = 'Meu trabalho · ' + d.titulo + ' · Jornada';
    if (!ehAluno()) { principal.replaceChildren(semCadastro(d)); return; }
    if (!comEntrega(d)) {
      principal.replaceChildren(h('div', { class: 'trabalho' }, h('h1', null, d.titulo),
        h('p', null, 'Esta disciplina ainda não tem entrega pelo app. ', h('a', { href: rotaDoc(d.id, '') }, 'Voltar ao roteiro'))));
      return;
    }
    let p;
    const mudancas = W.mudancas || 0;
    try { p = await api('GET', 'trabalho/' + encodeURIComponent(d.id)); }
    catch (e) { principal.replaceChildren(h('div', { class: 'trabalho' }, h('p', { class: 'vazio' }, e.message))); return; }
    const agora = lerRota();
    if (agora.tela !== 'trabalho' || agora.id !== rota.id) return;
    // o aluno mudou o painel (colou, abriu chamado, pediu dica) enquanto este pedido ia: o que chegou e velho
    if ((W.mudancas || 0) !== mudancas && W.painel && W.painel.disciplina === d.id) { desenharTrabalho(); return; }
    W.painel = p;
    W.recebido = Date.now() / 1000;
    desenharTrabalho();
  }

  /** O painel que volta de uma acao do aluno vale mais que um pedido que saiu antes dela. */
  function novoPainel(p) {
    W.painel = p;
    W.recebido = Date.now() / 1000;
    W.mudancas = (W.mudancas || 0) + 1;
  }

  /** Desenha de novo a partir do que ja chegou, sem perder a rolagem. */
  function desenharTrabalho() {
    const rota = lerRota();
    const d = disciplina(rota.id);
    const p = W.painel;
    if (rota.tela !== 'trabalho' || !d || !p || p.disciplina !== d.id) return;
    const principal = $('j-principal');
    const chave = rota.sub + '/' + rota.c;
    const rolagem = principal.dataset.tela === chave ? principal.scrollTop : 0;
    let tela;
    if (rota.sub === 'c') tela = telaChamado(d, p, rota.c);
    else if (rota.sub === 'entregar') tela = telaEntregar(d, p);
    else tela = telaPainel(d, p);
    principal.replaceChildren(tela);
    principal.dataset.tela = chave;
    principal.scrollTop = rolagem;
    atualizarRelogios();
    W.ganhou = false;
  }

  function situacao(p) {
    const nv = p.niveis.find((n) => n.nivel === p.atual);
    if (!nv) return h('p', { class: 'situacao-linha' }, p.disciplina === PRIMEIROS_PASSOS
      ? ['Para começar, cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Oráculo. Depois cole o código de abertura (começa com OS-) no campo Código do Cogno. ', ...semCertificado()]
      : comoAbre(p.disciplina));
    const atrasado = nv.faltam < 0 && nv.estado !== 'feito';
    const prazo = nv.faltam > 1 ? ' (faltam ' + nv.faltam + ' dias)' : nv.faltam === 1 ? ' (falta 1 dia)' : nv.faltam === 0 ? ' (é hoje)' : '';
    return h('p', { class: 'situacao-linha' + (atrasado ? ' alerta' : '') },
      'Você está no ', h('b', null, nv.nome.toUpperCase()), ' · prazo ' + dataBR(nv.prazo) + prazo,
      atrasado ? '. O prazo passou há ' + (-nv.faltam) + (nv.faltam === -1 ? ' dia' : ' dias') + ': o que você resolver agora vale ' + (nv.faltam >= -7 ? '75%' : '50%') + '.' : '');
  }

  function caminhoNiveis(p) {
    const icone = { feito: '✓', aberto: '▶', sem_codigo: '🔒' };
    return h('ol', { class: 'caminho', 'aria-label': 'O seu caminho na disciplina' }, p.niveis.map((n) => {
      // o circulo e um anel de progresso: fecha na proporcao do que foi feito no nivel; so completo (feito) leva o ✓
      const frac = n.total ? Math.max(0, Math.min(1, n.feitos / n.total)) : 0;
      return h('li', {
      class: 'no ' + n.estado + (p.atual === n.nivel && n.estado === 'aberto' ? ' atual' : '') + (frac > 0 && frac < 1 ? ' parcial' : ''),
      style: '--frac:' + frac,
    },
      h('span', { class: 'no-icone', 'aria-hidden': 'true' }, n.nivel === 'iniciante' && n.estado === 'sem_codigo' ? '○' : icone[n.estado]),
      h('span', { class: 'no-nome' }, n.nome),
      h('span', { class: 'no-sub' }, n.estado === 'sem_codigo' ? (n.nivel === 'iniciante' ? 'falta o código' : (n.total ? 'trancado' : 'em breve'))
        : n.feitos + ' de ' + n.total + (n.moedas || n.a_confirmar ? ' · ' : ''), n.estado !== 'sem_codigo' && n.moedas ? moeda(n.moedas) : '',
        n.estado !== 'sem_codigo' && n.a_confirmar ? h('small', { class: 'a-confirmar' }, ' +' + fmt(n.a_confirmar)) : ''));
    }));
  }

  function botaoProximo(d, p) {
    const x = p.proximo;
    if (x.acao === 'codigo') return h('button', { class: 'botao', type: 'button', onclick: () => { const i = $('j-codigo'); i.scrollIntoView({ block: 'center' }); i.focus(); } }, x.rotulo);
    if (x.acao === 'certificado') return h('a', { class: 'botao', href: '#/liga/certificados', style: 'text-decoration:none' }, x.rotulo + ' ▶');
    if (x.acao === 'primeiros') return h('a', { class: 'botao', href: rotaDoc(PRIMEIROS_PASSOS), style: 'text-decoration:none' }, x.rotulo + ' ▶');
    if (x.acao === 'etapa') return botaoConferirEtapa(d, x.id, 'botao', x.rotulo);
    if (x.acao === 'chamado') return h('a', { class: 'botao', href: rotaTrabalho(d.id, 'c/' + x.id), style: 'text-decoration:none' }, x.rotulo + ' ▶');
    return h('a', { class: 'botao', href: rotaTrabalho(d.id, 'entregar'), style: 'text-decoration:none' }, x.rotulo + ' ▶');
  }

  /** O ambiente (Docker) da disciplina esta no ar? Sem a informacao ainda, nao trava nada. */
  function ambienteNoAr(id) {
    const d = disciplina(id);
    if (!d || d.docker === false || !E.noar) return true;
    const x = E.noar.disciplinas.find((y) => y.id === id && y.aqui);
    return !!(x && x.no_ar && !x.subindo);
  }

  /** O aviso no alto do roteiro e do Meu trabalho: sem ambiente, nada de conferir. */
  function avisoAmbiente(d) {
    const ligar = async () => {
      const alvo = ['subir', 'up'].find((n) => E.alvos.some((a) => a.nome === n)) || [...E.sobe][0];
      if (!alvo) { recado('Esta disciplina não tem um atalho para ligar o ambiente: siga o README.', true); return; }
      try { await abrirComAviso({ tipo: 'comando', disciplina: d.id, alvo, parametros: {} }); } catch (e) { recado(e.message, true); }
    };
    return h('div', { class: 'aviso-ambiente', 'data-d': d.id, hidden: ambienteNoAr(d.id) },
      h('span', { class: 'cresce' }, h('b', null, '⚠ O ambiente desta disciplina não está no ar.'),
        ' Antes de começar, ligue o ambiente. Na primeira vez ele baixa as imagens e pode levar alguns minutos. ',
        'Dá para ir lendo o roteiro, mas o ', h('b', null, 'Conferir'), ' só funciona com o ambiente ligado.'),
      h('button', { class: 'botao', type: 'button', onclick: ligar }, '▶ Ligar o ambiente'));
  }

  function pintarAmbiente() {
    document.querySelectorAll('.aviso-ambiente').forEach((el) => { el.hidden = ambienteNoAr(el.dataset.d); });
    document.querySelectorAll('[data-precisa-ambiente]').forEach((b) => {
      const ok = ambienteNoAr(b.dataset.precisaAmbiente);
      if (!b.textContent.startsWith('Conferindo')) b.disabled = !ok;
      b.title = ok ? '' : 'Ligue o ambiente da disciplina antes de conferir.';
    });
  }

  function botaoConferirEtapa(d, e, classe, rotulo) {
    const ocupado = W.rodando.has('e:' + e);
    return h('button', { class: classe, type: 'button', disabled: ocupado || !ambienteNoAr(d.id), 'data-precisa-ambiente': d.id,
      onclick: () => rodarNoTrabalho(d, 'e:' + e, 'conferir', { e }) }, ocupado ? 'Conferindo…' : rotulo || 'Conferir');
  }

  /** Roda o comando (a saida aparece no painel Saida dos comandos) e redesenha quando ele termina. */
  async function rodarNoTrabalho(d, chave, alvo, parametros) {
    if (W.rodando.has(chave)) return;
    W.rodando.add(chave);
    desenharTrabalho();
    try {
      const r = await abrirComAviso({ tipo: 'comando', disciplina: d.id, alvo, parametros });
      if (r) await r.fim;
    } catch (e) {
      if (e.dados && e.dados.trabalho_dica) location.hash = rotaTrabalho(d.id, 'c/' + e.dados.trabalho_dica);
      recado(e.message, true);
    } finally {
      W.rodando.delete(chave);
      desenharTrabalho();
    }
  }

  function resultado(r) {
    if (!r) return null;
    const nome = r.tipo === 'etapa' ? 'Etapa ' + r.id : 'Chamado ' + r.id;
    if (r.certo) {
      return h('div', { class: 'resultado ok', role: 'status' }, h('span', { class: 'icone-resultado' }, '✅'),
        h('div', { class: 'cresce' }, h('p', null, h('b', null, nome + (r.tipo === 'etapa' ? (r.primeira ? ' certa!' : ' continua certa.') : (r.primeira ? ' resolvido!' : ' continua resolvido.'))), r.primeira && r.moedas ? [' Rendeu ', moeda(r.moedas), ', a confirmar: entregue a chave no grupo da Liga ou no privado do Cogno.'] : ''),
          r.mensagem ? h('p', null, r.mensagem) : null));
    }
    return h('div', { class: 'resultado erro', role: 'status' }, h('span', { class: 'icone-resultado' }, '❌'),
      h('div', { class: 'cresce' }, h('p', null, /^ainda n[aã]o/i.test(r.mensagem || '') ? '' : h('b', null, 'Ainda não. '), r.mensagem || 'Veja em Saída dos comandos, ao lado, o que falta.'),
        h('p', null, r.contou === false ? '' : 'Errar não custa tokens. Corrija e confira de novo.')));
  }

  /** O campo Código do Cogno. Sem disciplina (d null), é o campo da página da Liga: o crédito das tarefas da Liga. */
  function caixaCodigo(d) {
    const guardado = d ? d.id : 'liga';
    const entrada = h('input', { id: 'j-codigo', placeholder: d ? 'cole aqui: OS-… ou CREDITO-…' : 'cole aqui: CREDITO-…', autocomplete: 'off', spellcheck: 'false', 'aria-label': 'Código do Cogno' });
    // o painel se redesenha sozinho (fim de uma conferencia, relogio): o que o aluno colou nao pode sumir
    W.digitado = W.digitado || {};
    entrada.value = W.digitado[guardado] || '';
    entrada.addEventListener('input', () => { W.digitado[guardado] = entrada.value; });
    const erro = h('p', { class: 'codigo-erro', role: 'alert', hidden: true });
    const aj = ajuda(d ? 'O Cogno manda dois tipos de código: o de abertura (começa com OS-) libera um nível e traz o prazo; o crédito (CREDITO-) confirma os seus tokens depois que você entrega a chave, ou soma um extra quando você acerta uma pergunta dele.'
      : 'Aqui entra só o crédito das tarefas da Liga. O código de abertura (OS-) e os créditos de uma disciplina vão no Meu trabalho dela.');
    const colar = async () => {
      erro.hidden = true;
      if (!entrada.value.trim()) { entrada.focus(); return; }
      fecharAvisosQueFicam();
      try {
        if (!d) {
          const r = await api('POST', 'trabalho/liga/codigo', { codigo: entrada.value });
          W.digitado[guardado] = '';
          W.resumo = r.resumo;
          recado(r.mensagem, false, r.fica);
          pintarMoedas();
          if (r.tipo === 'brasao') { renderLiga(); return; }
          const velho = document.querySelector('.creditos-liga');
          if (velho) {
            velho.querySelector('#j-codigo').value = '';
            redesenharEmVolta(velho, creditosDaLiga(), '.codigo-caixa');
          }
          return;
        }
        const r = await api('POST', 'trabalho/' + encodeURIComponent(d.id) + '/codigo', { codigo: entrada.value });
        novoPainel(r.painel);
        W.ganhou = r.tipo === 'credito' && !r.liga;
        W.digitado[guardado] = '';
        recado(r.mensagem, false, r.fica);
        carregarResumo();
        desenharTrabalho();
      } catch (e) {
        erro.textContent = e.message;
        erro.hidden = false;
        entrada.focus();
      }
    };
    entrada.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') colar(); });
    return h('div', { class: 'codigo-caixa' },
      h('label', { for: 'j-codigo' }, 'Código do Cogno'), aj.botao, aj.texto,
      h('div', { class: 'codigo-linha' }, entrada, h('button', { class: 'botao-2', type: 'button', onclick: colar }, 'Colar')), erro);
  }

  // ------------------------------------------------------- trilha concluida
  /** O passo a passo inteiro certo: a trilha da disciplina esta 100% concluida. */
  const contamNota = (p) => p.etapas.filter((e) => !e.extra);  // as etapas extra sao opcionais: fora da trilha completa, da nota e das moedas a fazer
  const trilhaCompleta = (p) => contamNota(p).length > 0 && contamNota(p).every((e) => e.certo_em);
  const fimDaTrilha = (p) => contamNota(p).map((e) => e.certo_em).sort().pop() || '';

  /** Quebra o texto em ate max linhas que cabem na largura; a ultima ganha reticencias se sobrar. */
  function linhasQueCabem(g, texto, largura, max) {
    const linhas = [];
    let atual = '';
    for (const p of texto.split(/\s+/)) {
      const tenta = atual ? atual + ' ' + p : p;
      if (g.measureText(tenta).width <= largura || !atual) atual = tenta;
      else { linhas.push(atual); atual = p; }
    }
    if (atual) linhas.push(atual);
    if (linhas.length > max) {
      linhas.length = max;
      let u = linhas[max - 1];
      while (u && g.measureText(u + '…').width > largura) u = u.slice(0, -1);
      linhas[max - 1] = u + '…';
    }
    return linhas;
  }

  /** A imagem da trilha concluida, 1200x630 (o tamanho que as redes mostram inteiro), para guardar e postar. */
  async function imagemTrilha(d, p) {
    const W_ = 1200, H_ = 630;
    const cv = h('canvas', { width: W_, height: H_ });
    const g = cv.getContext('2d');
    const mono = 'ui-monospace, "DejaVu Sans Mono", monospace', sans = 'system-ui, "DejaVu Sans", sans-serif';
    const fundo = g.createRadialGradient(290, 315, 0, 290, 315, 950);
    fundo.addColorStop(0, '#0d3320'); fundo.addColorStop(0.55, '#04100a'); fundo.addColorStop(1, '#020A05');
    g.fillStyle = fundo; g.fillRect(0, 0, W_, H_);
    // a chuva de codigo ao fundo, bem apagada (fixa: a mesma imagem toda vez)
    const simbolos = '01ｱｲｳｴｵｶｷｸｹｺｻｼｽ$<>{}=+*';
    g.font = '18px ' + mono;
    for (let x = 12, i = 0; x < W_; x += 28, i++) {
      const n = 5 + (i * 7) % 11;
      for (let k = 0, y = ((i * 97) % 420) - 60; k < n; k++, y += 24) {
        g.fillStyle = 'rgba(61, 255, 143, ' + (0.025 + 0.09 * k / n).toFixed(3) + ')';
        g.fillText(simbolos[(i * 5 + k * 3) % simbolos.length], x, y);
      }
    }
    g.strokeStyle = '#2a6e48'; g.lineWidth = 3; g.strokeRect(1.5, 1.5, W_ - 3, H_ - 3);
    // o anel cheio, com 100% no meio
    const cx = 290, cy = 315, raio = 170;
    g.lineWidth = 26; g.strokeStyle = '#11331f'; g.beginPath(); g.arc(cx, cy, raio, 0, Math.PI * 2); g.stroke();
    g.save();
    g.shadowColor = 'rgba(61, 255, 143, .85)'; g.shadowBlur = 34; g.strokeStyle = '#3DFF8F';
    g.beginPath(); g.arc(cx, cy, raio, 0, Math.PI * 2); g.stroke();
    g.shadowBlur = 26; g.fillStyle = '#E8FFF0'; g.textAlign = 'center'; g.font = 'bold 100px ' + mono; g.fillText('100%', cx, cy + 20);
    g.restore();
    g.textAlign = 'center'; g.fillStyle = '#3DFF8F'; g.font = '22px ' + mono; g.fillText('CONCLUÍDA', cx, cy + 66);
    // o texto
    g.textAlign = 'right'; g.fillStyle = '#3DFF8F'; g.font = '20px ' + mono; g.fillText('LIGA SUDOERS', W_ - 40, 50);
    g.textAlign = 'left';
    const x0 = 535, largura = W_ - x0 - 50;
    g.fillStyle = '#3DFF8F'; g.font = '22px ' + mono; g.fillText('TRILHA CONCLUÍDA', x0, 150);
    g.fillStyle = '#E8FFF0'; g.font = 'bold 48px ' + mono;
    const titulo = linhasQueCabem(g, d.titulo, largura, 2);
    titulo.forEach((l, i) => g.fillText(l, x0, 214 + i * 58));
    let y = 214 + titulo.length * 58 + 6;
    g.fillStyle = '#9cc7ad'; g.font = '24px ' + sans;
    const n = contamNota(p).length;
    g.fillText((n === 1 ? 'A etapa' : 'As ' + n + ' etapas') + ' do passo a passo, conferidas', x0, y);
    const fim = fimDaTrilha(p);
    if (fim) g.fillText('concluída em ' + fim.slice(8, 10) + '/' + fim.slice(5, 7) + '/' + fim.slice(0, 4), x0, y + 34);
    // quem concluiu, com o brasao
    const r = W.resumo;
    const img = (texto) => new Promise((ok, falha) => { const i = new Image(); i.onload = () => ok(i); i.onerror = falha; i.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(texto); });
    const b = dadosBrasao(p.aluno, r ? r.nivel_brasao : 0);
    try { g.drawImage(await img(svgTexto(b.cor, b.emblema, b.nivel, b.ini)), x0, 432, 86, 106); } catch { /* sem o brasao, a imagem continua */ }
    g.fillStyle = '#E8FFF0'; g.font = 'bold 32px ' + sans;
    g.fillText(linhasQueCabem(g, p.aluno.nome, largura - 110, 1)[0], x0 + 108, 482);
    g.fillStyle = b.cor; g.font = '22px ' + sans; g.fillText(postoDe(r) + ' da Liga Sudoers', x0 + 108, 516);
    const codigo = r && r.missoes && r.missoes.codigo;
    if (codigo) {
      g.fillStyle = '#78AA8C'; g.font = '18px ' + mono; g.textAlign = 'right';
      g.fillText('#' + codigo.replace('-', ''), W_ - 40, H_ - 30);
    }
    return cv;
  }

  /** A comemoracao: a imagem da trilha 100% concluida, para baixar. */
  async function celebrarTrilha(d, p) {
    const dlg = $('j-dialogo');
    if (dlg.open) return false;
    let url = null;
    try { url = (await imagemTrilha(d, p)).toDataURL('image/png'); } catch { /* o navegador nao gerou: fica so o texto */ }
    if (dlg.open) return false;
    const n = contamNota(p).length;
    dlg.classList.add('largo');
    dlg.addEventListener('close', () => dlg.classList.remove('largo'), { once: true });
    dlg.replaceChildren(h('div', { class: 'trilha-100' },
      h('h2', null, '🏁 Trilha 100% concluída!'),
      url ? h('img', { class: 'trilha-imagem', src: url, alt: 'Trilha 100% concluída: ' + d.titulo + ', ' + p.aluno.nome }) : null,
      h('p', null, 'Você fez ' + (n === 1 ? 'a etapa' : 'as ' + n + ' etapas') + ' do passo a passo de ', h('b', null, d.titulo), '. ',
        p.a_confirmar ? 'Entregue a chave no grupo da Liga ou no privado do Cogno para confirmar os tokens.' : ''),
      h('p', { class: 'noar-nota' }, 'Baixe a imagem e poste com o seu # de herói: a Liga gosta de ver quem chega ao fim.'),
      h('div', { class: 'acoes' },
        url ? h('a', { class: 'botao', href: url, download: 'trilha-concluida-' + d.id + '.png', style: 'text-decoration:none' }, 'Baixar a imagem') : null,
        h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Continuar'))));
    dlg.showModal();
    return true;
  }

  /** No Meu trabalho: a faixa da trilha concluida. A comemoracao abre sozinha uma vez, na primeira vez que o app ve os 100%. */
  function faixaTrilha(d, p, opts) {
    if (!trilhaCompleta(p)) return null;
    const vitrine = !!(opts && opts.vitrine);
    if (!vitrine) {
      const vistas = memoria.ler('trilha_100', {});
      if (!vistas[d.id]) {
        setTimeout(() => celebrarTrilha(d, p).then((abriu) => {
          if (abriu) memoria.gravar('trilha_100', Object.assign(memoria.ler('trilha_100', {}), { [d.id]: true }));
        }), 0);
      }
    }
    return h('div', { class: 'trilha-100-faixa' },
      h('span', { class: 'trilha-100-selo', 'aria-hidden': 'true' }, '100%'),
      h('div', { class: 'cresce' }, h('b', null, 'Trilha 100% concluída'),
        // no painel sintetico (site, vitrine) nao ha data real de conclusao: nao mostra "concluída em DD/MM/AAAA"
        h('small', null, (contamNota(p).length === 1 ? 'a etapa' : 'as ' + contamNota(p).length + ' etapas') + ' do passo a passo' + (p.sintetico ? '' : ' · concluída em ' + dataBR(fimDaTrilha(p))))),
      vitrine ? null : h('button', { class: 'botao-2', type: 'button', onclick: () => celebrarTrilha(d, p) }, 'Ver a imagem'),
      !vitrine && W.resumo && (W.resumo.certificados || []).some((c) => c.disciplina === d.id && c.estado === 'emitido')
        ? h('a', { class: 'botao-2', href: '#/liga/certificados', style: 'text-decoration:none' }, '📜 Ver o certificado') : null);
  }

  // ---------------------------------------------- vitrine (modo so-olhar: cartao, obstaculo, Meu trabalho no site)
  // As mesmas pecas do Meu trabalho (a caixa de tokens, a trilha, o passo a passo e os chamados por nivel), em
  // modo vitrine: sem botoes de acao. Os valores sao a tabela aprovada do trabalho.py (contrato); quando a
  // Jornada esta instalada, o estado real vem do painel (so carregado ao abrir "Ver os 9 cenarios").
  const MAPA_BREVE = {};   // id -> {etapas, nome, obstaculo, titulo} do jornada/web/mapa_em_breve.json, carregado uma vez
  const cenariosAbertos = new Set();   // ids com "Ver os cenarios" aberto: sobrevive a um redesenho da home
  const cenariosInstancias = new Map();   // id -> Set de {corpo, seta, btn, d}: o mesmo curso aparece em varios paineis (Modelagem em DE, AE, DBRE)
  const cenariosPromessa = new Map();   // id -> Promise<painel>: um pedido por curso, compartilhado por todas as instancias (sem 3 GET)
  const NIVEIS_V = ['iniciante', 'junior', 'pleno', 'senior'];
  const NOME_V = { iniciante: 'Iniciante', junior: 'Júnior', pleno: 'Pleno', senior: 'Sênior' };
  const VALOR_ITEM = { iniciante: 20, junior: 40, pleno: 140, senior: 360 };   // por etapa/chamado (trabalho.valor_item)
  const PERGUNTA_V = { iniciante: 10, junior: 20, pleno: 35, senior: 60 };      // 1 pergunta do Cogno por nivel
  const REGRA_V = { iniciante: { hora: 20, minutos: 0, dica: 0 }, junior: { hora: 40, minutos: 60, dica: 10 },
    pleno: { hora: 70, minutos: 120, dica: 20 }, senior: { hora: 120, minutos: 180, dica: 30 } };

  // o teto de um curso pela mesma conta do trabalho.py (maximo_por_etapas): etapas do iniciante, 3 chamados por
  // nivel de carreira e 1 pergunta do Cogno por nivel.
  function maximoCurso(etapas) {
    return etapas * VALOR_ITEM.iniciante + PERGUNTA_V.iniciante
      + ['junior', 'pleno', 'senior'].reduce((s, n) => s + 3 * VALOR_ITEM[n] + PERGUNTA_V[n], 0);
  }

  // quais cursos tem a vitrine: os que tem entrega (avaliacao) ou os "em breve" do Mapa.
  function temVitrine(d) {
    return !!(d && (d.emBreve || d.avaliacao || (d.jornada && d.jornada.problemas)));
  }

  /** Um painel no formato do Meu trabalho, montado sem servidor, para a vitrine. No site, tudo concluido, com
   *  os valores de #/tokens; para o aluno, o resumo que a pagina ja tem (W.resumo); em breve, a trilha apagada. */
  function painelSintetico(d) {
    const rd = W.resumo && (W.resumo.disciplinas || []).find((i) => i.id === d.id);
    const done = !!SITE;
    const breve = !!d.emBreve;
    const prob = (d.jornada && d.jornada.problemas) || {};
    const bv = (breve && MAPA_BREVE[d.id]) || null;
    const avalEtapas = (!breve && d.avaliacao && d.avaliacao.etapas) || [];
    // só as etapas que contam (sem as "extra", opcionais) rendem tokens e entram no teto, como no trabalho.py
    const nEtapas = breve ? ((bv && bv.etapas) || 0) : avalEtapas.filter((e) => !e.extra).length;
    const niveis = NIVEIS_V.map((n) => {
      const total = n === 'iniciante' ? nEtapas : 3;
      const nr = rd && (rd.niveis || []).find((x) => x.nivel === n);
      if (nr) return Object.assign({}, nr, { regra: REGRA_V[n], prazo: null, faltam: null });
      return { nivel: n, nome: NOME_V[n], estado: done ? 'feito' : 'sem_codigo',
        feitos: done ? total : 0, total, moedas: done ? total * VALOR_ITEM[n] + (total ? PERGUNTA_V[n] : 0) : 0,
        a_confirmar: 0, calculado: 0, extras: 0, prazo: null, faltam: null, regra: REGRA_V[n] };
    });
    const etapas = avalEtapas.map((e) => ({ id: String(e.e), titulo: e.titulo || ('Etapa ' + e.e), roteiro: e.roteiro,
      insignia: e.insignia, extra: !!e.extra, certo_em: done ? '2026-01-01' : null, tentativas: 0, mensagem: null,
      moedas: done ? VALOR_ITEM.iniciante : null, vale: VALOR_ITEM.iniciante }));
    const chamados = [];
    for (const n of ['junior', 'pleno', 'senior']) {
      const tits = prob[n] || [];
      for (let i = 0; i < 3; i++) chamados.push({ id: n[0] + (i + 1), nivel: n, titulo: tits[i] || '', de: null,
        contagem: !tits[i], estado: done ? 'resolvido' : breve ? 'trancado' : 'novo', segundos: 0, rodando: false,
        moedas: done ? VALOR_ITEM[n] : null, vale: VALOR_ITEM[n], dicas_vistas: [], faixas: [], precos: [] });
    }
    const maximo = d.tokens || maximoCurso(nEtapas);
    const saldo = rd ? rd.saldo : done ? niveis.reduce((s, x) => s + x.moedas, 0) : 0;
    const proximo = done ? { texto: 'Você venceu todos os obstáculos deste curso.' }
      : breve ? { texto: 'Este obstáculo chega em breve.' }
      : { texto: d.id === PRIMEIROS_PASSOS || (rd && rd.atual) ? 'Instale o curso e cole o código de abertura no Meu trabalho para começar.'
        : CURSO_ANTERIOR[d.id] ? 'Este curso abre com o certificado de conclusão de ' + CURSO_ANTERIOR[d.id] + '. Depois, instale o curso e cole o código de abertura no Meu trabalho.'
        : NAO_ABRE };
    return { aluno: (W.resumo && W.resumo.aluno) || { nome: '' }, disciplina: d.id, titulo: d.titulo || d.id,
      saldo, a_confirmar: rd ? rd.a_confirmar : 0, maximo, niveis, atual: (rd && rd.atual) || (done ? 'senior' : null),
      etapas, chamados, creditos: [], proximo, agora: '', relogio: 0, sintetico: true };
  }

  /** A caixa de tokens da disciplina (o saldo e "o maximo e N"), compartilhada pelo Meu trabalho e pela vitrine. */
  function caixaSaldo(d, p, opts) {
    const vitrine = !!(opts && opts.vitrine);
    const C = vitrine ? { box: 'tokens-caixa', rotulo: 'tokens-rotulo', falta: 'tokens-falta', max: 'tokens-max' }
      : { box: 'saldo', rotulo: 'saldo-rotulo', falta: 'saldo-falta', max: 'saldo-max' };
    const aj = ajuda('Os tokens de conhecimento mostram o quanto você trabalhou. Não são dinheiro e não mudam a nota. O app calcula o que você fez; os tokens entram no saldo quando você entrega a chave e cola o crédito que o Cogno devolve.');
    const box = h('div', { class: C.box + (W.ganhou && !vitrine ? ' ganhou' : '') },
      h('span', { class: C.rotulo }, 'seus tokens nesta disciplina', aj.botao),
      h('strong', null, moeda(p.saldo)),
      p.a_confirmar ? (vitrine ? h('span', { class: C.falta }, '+ ', moeda(p.a_confirmar), ' a confirmar')
        : h('a', { class: C.falta, href: rotaTrabalho(d.id, 'entregar'), title: 'Entregue a chave no grupo da Liga ou no privado do Cogno para confirmar' }, '+ ', moeda(p.a_confirmar), ' a confirmar · como confirmar?')) : null,
      // na vitrine o teto é sempre a fórmula do catálogo (d.tokens), como a etiquetaTokens: o p.maximo do painel
      // real deixa de fora as perguntas do Cogno e faria o número cair quando o painel chega
      h('span', { class: C.max }, 'o máximo é ' + fmt(vitrine && d.tokens ? d.tokens : p.maximo)));
    return { box, texto: aj.texto };
  }

  /** O convite para instalar, no fim do Meu trabalho no site. */
  function conviteInstalar(d) {
    return h('section', { class: 'vitrine-convite' },
      h('p', null, 'O Meu trabalho é onde você confere as etapas, resolve os chamados e entrega ao Cogno. Ele só existe na Jornada instalada na sua máquina.'),
      h('a', { class: 'botao', href: rotaEtapa1(), style: 'text-decoration:none' }, 'Instale a Jornada na sua máquina ▶'));
  }

  /** O "Proximo passo" na vitrine: so o texto; para o aluno instalado, leva ao Meu trabalho. */
  function proximoVitrine(d, p) {
    if (!p.proximo) return null;
    const alvo = !SITE && !d.emBreve && ehAluno() && d.instalada && comEntrega(d);
    return h('section', { class: 'proximo vitrine' },
      h('div', { class: 'cresce' }, h('span', { class: 'rotulo-proximo' }, 'Próximo passo'), h('p', null, ...comEntrar(p.proximo.texto))),
      alvo ? h('a', { class: 'botao-2', href: rotaTrabalho(d.id), style: 'text-decoration:none' }, 'Abrir o Meu trabalho ▶') : null);
  }

  /** Abre "Ver os cenarios": o painel real do aluno instalado (um pedido so por curso, em cache), ou o sintetico. */
  async function carregarCenarios(d, corpo) {
    let p;
    if (!SITE && !d.emBreve && ehAluno() && d.instalada && comEntrega(d)) {
      corpo.replaceChildren(h('p', { class: 'cenarios-carregando' }, 'Carregando…'));
      try {
        // o mesmo curso em varios paineis (DE, AE, DBRE) compartilha um unico GET: a promessa fica em cache
        let pedido = cenariosPromessa.get(d.id);
        if (!pedido) { pedido = api('GET', 'trabalho/' + encodeURIComponent(d.id)); cenariosPromessa.set(d.id, pedido); }
        p = await pedido;
      } catch (e) { cenariosPromessa.delete(d.id); corpo.dataset.pronto = ''; corpo.replaceChildren(h('p', { class: 'vazio-nivel' }, e.message)); return; }
    } else {
      p = painelSintetico(d);
    }
    const nos = [];
    const ft = faixaTrilha(d, p, { vitrine: true });
    if (ft) nos.push(ft);
    for (const n of ['junior', 'pleno', 'senior']) nos.push(secaoNivel(d, p, n, { vitrine: true }));
    nos.push(proximoVitrine(d, p));
    corpo.replaceChildren(...nos);
  }

  /** Guarda cada instancia do bloco de cenarios de um curso (um por painel), para abri-las/fecha-las juntas. */
  function registrarCenarios(d, inst) {
    let set = cenariosInstancias.get(d.id);
    if (!set) { set = new Set(); cenariosInstancias.set(d.id, set); }
    set.add(inst);
  }

  /** Abre ou fecha TODAS as instancias do curso de uma vez (o mesmo cartao aparece em varios paineis). */
  function alternarCenarios(id) {
    const aberto = !cenariosAbertos.has(id);
    if (aberto) cenariosAbertos.add(id); else cenariosAbertos.delete(id);
    const set = cenariosInstancias.get(id);
    if (!set) return;
    for (const inst of set) {
      if (!inst.corpo.isConnected) { set.delete(inst); continue; }   // instancias de um redesenho anterior
      inst.corpo.hidden = !aberto;
      inst.btn.setAttribute('aria-expanded', String(aberto));
      inst.seta.textContent = aberto ? '▴' : '▾';
      if (inst.trilha) { inst.trilha.classList.toggle('inerte', aberto); inst.trilha.setAttribute('aria-disabled', String(aberto)); }
      if (aberto) carregarCenarios(inst.d, inst.corpo);
    }
  }

  /** O bloco da vitrine no cartao: a caixa de tokens e a trilha sempre visiveis; "Ver os 9 cenarios" abre a lista. */
  function blocoCenarios(d) {
    if (!temVitrine(d)) return null;
    const p = painelSintetico(d);
    const box = caixaSaldo(d, p, { vitrine: true });
    // os cursos "em breve" ficam sem botao nenhum (regra do cartao travado): so o maximo e a trilha, apagados
    if (d.emBreve) return h('div', { class: 'vitrine-bloco apagada' },
      h('div', { class: 'vitrine-tokens' }, h('div', { class: 'tokens-caixa' },
        h('span', { class: 'tokens-rotulo' }, 'tokens deste curso'), h('strong', null, moeda(0)),
        h('span', { class: 'tokens-max' }, 'o máximo é ' + fmt(p.maximo)))),
      h('div', { class: 'vitrine-trilha' }, caminhoNiveis(p)));
    const aberto0 = cenariosAbertos.has(d.id);
    const corpo = h('div', { class: 'cenarios-corpo', hidden: !aberto0 });
    const seta = h('span', { class: 'seta', 'aria-hidden': 'true' }, aberto0 ? '▴' : '▾');
    // o botão conta os cenários reais (os 3 níveis de carreira); só o painel sintético chega a 9. Sem nenhum, "Ver os cenários".
    const nCen = ['junior', 'pleno', 'senior'].reduce((s, n) => { const nv = p.niveis.find((x) => x.nivel === n); return s + (nv && nv.total ? nv.total : 0); }, 0);
    const btn = h('button', { class: 'cenarios-ver botao-leve', type: 'button', 'aria-expanded': String(aberto0) }, (nCen ? 'Ver os ' + nCen + ' cenários ' : 'Ver os cenários '), seta);
    // com a lista aberta, a fileira dos níveis fica inerte (apagada, sem clique): a lista já mostra cada nível em detalhe
    const trilha = h('div', { class: 'vitrine-trilha' + (aberto0 ? ' inerte' : ''), 'aria-disabled': aberto0 ? 'true' : 'false' }, caminhoNiveis(p));
    registrarCenarios(d, { corpo, seta, btn, d, trilha });
    if (aberto0) carregarCenarios(d, corpo);   // um redesenho da home (o resumo que chega) recria o cartao: reabre e recarrega
    btn.addEventListener('click', () => alternarCenarios(d.id));   // abre/fecha todas as instancias deste curso juntas
    return h('div', { class: 'vitrine-bloco' },
      h('div', { class: 'vitrine-tokens' }, box.box, box.texto),
      trilha, btn, corpo);
  }

  /** A trilha no topo do roteiro: as MESMAS pecas do cartao (caixa de tokens, os 4 niveis e "Ver os cenarios"
   *  fechado por padrao), compacta, antes do README. So nas disciplinas com entrega; nos cursos em breve, nada. */
  function trilhaDoRoteiro(d) {
    if (!d || d.emBreve || !comEntrega(d)) return null;
    const bloco = blocoCenarios(d);
    if (!bloco) return null;
    return h('section', { class: 'roteiro-trilha' },
      h('h2', { class: 'roteiro-trilha-titulo' }, 'A sua trilha nesta disciplina'),
      bloco);
  }

  /** O resumo (W.resumo) chega depois da primeira pintura: quando o aluno abre o início de um roteiro direto
   *  (recarregar, favorito, primeira tela), a trilha já está na tela zerada. Ao chegar o resumo, troca o bloco
   *  pelos tokens e níveis reais. Não faz nada quando não há .roteiro-trilha na tela. */
  function atualizarTrilhaRoteiro() {
    const atual = $('j-principal').querySelector('.roteiro-trilha');
    if (!atual) return;
    const d = E.rota && E.rota.tela === 'disciplina' && E.rota.id && disciplina(E.rota.id);
    if (!d) return;
    const nova = trilhaDoRoteiro(d);
    if (nova) atual.replaceWith(nova);
  }

  /** No obstaculo: a vitrine inteira ja aberta (caixa, trilha, passo a passo e os chamados por nivel). */
  function montarVitrineObstaculo(d, cont) {
    const desenhar = (p) => {
      const box = caixaSaldo(d, p, { vitrine: true });
      const nos = [h('div', { class: 'vitrine-tokens' }, box.box, box.texto),
        h('div', { class: 'vitrine-trilha' }, caminhoNiveis(p))];
      const ft = faixaTrilha(d, p, { vitrine: true });
      if (ft) nos.push(ft);
      nos.push(secaoEtapas(d, p, { vitrine: true }));
      for (const n of ['junior', 'pleno', 'senior']) nos.push(secaoNivel(d, p, n, { vitrine: true }));
      cont.replaceChildren(...nos);
    };
    desenhar(painelSintetico(d));
    if (!SITE && !d.emBreve && ehAluno() && d.instalada && comEntrega(d)) {
      api('GET', 'trabalho/' + encodeURIComponent(d.id)).then((p) => { if (location.hash.indexOf('/mapa/') >= 0) desenhar(p); }).catch(() => {});
    }
  }

  function telaPainel(d, p, opts) {
    const vitrine = !!(opts && opts.vitrine);
    const s = caixaSaldo(d, p, opts);
    const raiz = h('div', { class: 'trabalho' + (vitrine ? ' vitrine' : '') }, vitrine ? null : avisoAmbiente(d),
      h('header', { class: 'cabeca' },
        h('div', { class: 'cabeca-texto' }, h('p', { class: 'sobre' }, 'Meu trabalho'), h('h1', null, d.titulo), h('p', { class: 'quem' }, p.aluno ? p.aluno.nome : '')),
        s.box),
      s.texto, caminhoNiveis(p), faixaTrilha(d, p, opts), vitrine ? null : situacao(p));
    if (vitrine) {
      raiz.append(secaoEtapas(d, p, opts));
      for (const n of ['junior', 'pleno', 'senior']) raiz.append(secaoNivel(d, p, n, opts));
      raiz.append(conviteInstalar(d));
      return raiz;
    }
    const r = W.resultado;
    if (r && r.disciplina === d.id && r.tipo === 'etapa') raiz.append(resultado(r));
    raiz.append(h('section', { class: 'proximo', 'aria-label': 'Próximo passo' },
      h('div', { class: 'cresce' }, h('span', { class: 'rotulo-proximo' }, 'Próximo passo'), h('p', null, ...comEntrar(p.proximo.texto))),
      h('div', { class: 'acoes' }, p.proximo.roteiro ? h('a', { class: 'botao-2', href: rotaDoc(d.id, p.proximo.roteiro), style: 'text-decoration:none' }, 'Ler o roteiro') : null, botaoProximo(d, p))));
    raiz.append(caixaCodigo(d));
    raiz.append(secaoEtapas(d, p));
    for (const n of ['junior', 'pleno', 'senior']) raiz.append(secaoNivel(d, p, n));
    raiz.append(secaoCreditos(d, p));
    raiz.append(h('footer', { class: 'rodape-trabalho' },
      h('span', null, 'Só conta o que você confere por aqui. Um make conferir digitado direto no terminal não entra na entrega.'),
      h('a', { class: 'botao-2', href: rotaTrabalho(d.id, 'entregar'), style: 'text-decoration:none' }, 'Entregar'),
      h('a', { class: 'botao-leve', href: '#/como', style: 'text-decoration:none' }, 'Como a Jornada funciona'),
      h('button', { class: 'botao-leve', type: 'button', onclick: () => apresentacao(() => navegar()) }, 'Como funciona')));
    return raiz;
  }

  function secaoEtapas(d, p, opts) {
    const vitrine = !!(opts && opts.vitrine);
    const nv = p.niveis[0];
    const aj = vitrine ? null : ajuda('Faça cada etapa seguindo o roteiro e clique em Conferir. Cada etapa certa vale 🪙 ' + nv.regra.hora + ' (no prazo). Errar não custa nada: confira quantas vezes precisar.');
    const cab = h('header', null, h('h2', null, 'Passo a passo'), vitrine ? null : aj.botao,
      vitrine ? null : h('span', { class: 'regra' }, '🪙 ' + nv.regra.hora + ' por etapa · só o prazo conta'),
      !vitrine && nv.prazo ? h('span', { class: 'prazo' }, 'prazo ' + dataBR(nv.prazo)) : null);
    const classe = 'secao-trabalho' + (vitrine ? ' vitrine' : '') + (vitrine && d.emBreve ? ' apagada' : '');
    if (!p.etapas.length) return h('section', { class: classe }, cab,
      h('p', { class: 'vazio-nivel' }, vitrine ? (nv.total || 0) + (nv.total === 1 ? ' etapa' : ' etapas') : 'As etapas desta disciplina chegam em breve.'));
    return h('section', { class: classe }, cab, vitrine ? null : aj.texto,
      h('ul', { class: 'itens' }, p.etapas.map((e) => {
        const feito = !!e.certo_em;
        const sub = feito ? 'certa em ' + quandoBR(e.certo_em)
          : e.tentativas ? (e.mensagem || 'Ainda não passou.') + ' · ' + e.tentativas + (e.tentativas === 1 ? ' tentativa' : ' tentativas') : 'ainda não conferida';
        return h('li', { class: 'item' + (feito ? ' feito' : '') + (e.extra ? ' extra' : '') },
          h('span', { class: 'estado-icone', 'aria-hidden': 'true' }, feito ? '✓' : e.id),
          h('span', { class: 'titulo-item' }, h('code', null, 'e=' + e.id), e.titulo, vitrine ? null : h('span', { class: 'sub-item' + (!feito && e.tentativas ? ' ruim' : '') }, sub)),
          h('span', { class: 'valor' }, e.extra ? 'extra, opcional' : feito && e.moedas != null ? ['rendeu ', moeda(e.moedas)] : nv.estado === 'sem_codigo' ? '' : ['vale ', moeda(e.vale)]),
          vitrine ? null : h('span', { class: 'acoes-item' },
            e.roteiro ? h('a', { class: 'botao-leve', href: rotaDoc(d.id, e.roteiro) }, 'Roteiro') : null,
            botaoConferirEtapa(d, e.id, feito ? 'botao-leve' : 'botao-2', feito ? 'Conferir de novo' : 'Conferir')));
      })));
  }

  function regraNivel(nv) {
    const r = nv.regra;
    return '🪙 ' + r.hora + ' por hora · ' + (r.minutos / 60) + ' h por chamado · dica paga −' + r.dica + '%';
  }

  function secaoNivel(d, p, n, opts) {
    const vitrine = !!(opts && opts.vitrine);
    const nv = p.niveis.find((x) => x.nivel === n);
    const itens = p.chamados.filter((c) => c.nivel === n);
    const cab = h('header', null, h('h2', null, NIVEL_COR[n] + ' ' + nv.nome),
      vitrine ? null : h('span', { class: 'regra' }, regraNivel(nv)),
      !vitrine && nv.prazo ? h('span', { class: 'prazo' }, 'prazo ' + dataBR(nv.prazo)) : null);
    const classe = 'secao-trabalho' + (vitrine ? ' vitrine' : '') + (vitrine && d.emBreve ? ' apagada' : '');
    if (!itens.length) return h('section', { class: classe }, cab,
      // sem chamados: o painel REAL (nv.total 0) diz "chegam em breve"; só o sintético (com 3 itens) chega a "N chamados" (linha abaixo)
      h('p', { class: 'vazio-nivel' }, 'Os chamados do ' + nv.nome + ' desta disciplina chegam em breve.'));
    // na vitrine, cursos sem titulos de negocio (os gratuitos) mostram so a contagem, sem inventar titulos
    if (vitrine && itens.every((c) => c.contagem)) return h('section', { class: classe }, cab,
      h('p', { class: 'vazio-nivel' }, itens.length + ' chamados'));
    const icone = { resolvido: '✓', aberto: '▶', pausado: '❚❚', novo: '○', trancado: '🔒' };
    const lista = h('ul', { class: 'itens' }, itens.map((c) => h('li', {
      class: 'item' + (c.estado === 'resolvido' ? ' feito' : c.estado === 'aberto' || c.estado === 'pausado' ? ' andando' : c.estado === 'trancado' ? ' trancado' : ''),
    },
      h('span', { class: 'estado-icone', 'aria-hidden': 'true' }, icone[c.estado]),
      h('span', { class: 'titulo-item' }, h('code', null, c.id), c.titulo, vitrine ? dicaApoioVitrine(d, c) : null, vitrine ? null : h('span', { class: 'sub-item' }, '📨 ' + (c.de || 'a Liga'),
        c.estado === 'aberto' ? ' · relógio andando' : c.estado === 'pausado' ? ' · pausado em ' + duracao(c.segundos) : '')),
      h('span', { class: 'valor' }, c.estado === 'resolvido' ? ['rendeu ', moeda(c.moedas)] : ['vale ', moeda(c.vale)]),
      vitrine ? null : h('span', { class: 'acoes-item' }, c.estado === 'trancado' ? null
        : h('a', { class: c.estado === 'resolvido' ? 'botao-leve' : 'botao-2', href: rotaTrabalho(d.id, 'c/' + c.id), style: 'text-decoration:none' },
          c.estado === 'novo' ? 'Abrir' : c.estado === 'resolvido' ? 'Ver' : 'Continuar')))));
    return h('section', { class: classe }, cab,
      !vitrine && nv.estado === 'sem_codigo' ? h('p', { class: 'trancado-caixa' }, '🔒 Trancado. Quando terminar o nível anterior, entregue a chave no ', grupoLiga(), ' ou no privado do Cogno. O código de abertura do ' + nv.nome + ' chega no seu privado.') : null,
      lista);
  }

  function secaoCreditos(d, p) {
    const aj = ajuda('Depois que você entrega a chave, o Cogno refaz a conta e devolve um crédito (CREDITO-) com o total confirmado do nível: cole no campo Código do Cogno. Colar de novo não dobra: vale o maior total. Acertou uma pergunta dele? Vem um crédito extra, que soma. Para responder, segure a mensagem dele, toque em Responder e mande só a letra.');
    const nome = { trabalho: (c) => 'Trabalho do ' + c.nome + ': total confirmado', pergunta: (c) => 'Pergunta do ' + c.nome, extra: (c) => 'Extra do ' + c.nome };
    return h('section', { class: 'secao-trabalho', id: 'j-creditos' },
      h('header', null, h('h2', null, 'Créditos do Cogno'), aj.botao), aj.texto,
      p.a_confirmar ? comoConfirmar(d, p) : null,
      p.creditos.length ? h('ul', { class: 'itens' }, p.creditos.map((c) => h('li', { class: 'item feito' },
        h('span', { class: 'estado-icone' }, c.classe === 'trabalho' ? '✓' : '★'),
        h('span', { class: 'titulo-item' }, nome[c.classe](c), h('span', { class: 'sub-item' }, 'colado em ' + quandoBR(c.colado_em))),
        h('span', { class: 'valor' }, c.classe === 'trabalho' ? moeda(c.valor) : ['+', moeda(c.valor)]), h('span'))))
        : p.a_confirmar ? null : h('p', { class: 'vazio-nivel' }, 'Nenhum crédito ainda.'));
  }

  /** O caminho do "a confirmar" ao saldo: entregar a chave, o Cogno confere e devolve o credito. */
  function comoConfirmar(d, p) {
    return h('div', { class: 'como-confirmar' },
      h('p', null, h('b', null, 'Como confirmar as suas '), moeda(p.a_confirmar), h('b', null, ' a confirmar')),
      h('ol', null,
        h('li', null, 'Em ', h('a', { href: rotaTrabalho(d.id, 'entregar') }, 'Entregar'), ', copie a sua chave.'),
        h('li', null, 'Cole a chave no grupo da Liga: lá a pergunta do Cogno vale o dobro. Se preferir, cole no privado do Cogno. Ele confere o que você fez e refaz a conta.'),
        h('li', null, 'O Cogno responde com um crédito (', h('code', null, 'CREDITO-…'), '). Cole no campo ', h('b', null, 'Código do Cogno'), ', aqui ou na tela Entregar. Os tokens passam para o saldo.')),
      h('p', { class: 'noar-nota' }, 'O crédito traz o total do nível. Avançou e entregou de novo? Vem um crédito novo com o total atualizado: nada conta duas vezes.'));
  }

  // ------------------------------------------------------------- chamado
  function valeAgora(c, segundos) {
    const f = (c.faixas || []).find((x) => x.ate == null || segundos <= x.ate);
    return f ? f.valor : c.vale;
  }

  function atualizarRelogios() {
    const agora = Date.now() / 1000;
    for (const el of document.querySelectorAll('[data-relogio]')) {
      const c = W.painel && W.painel.chamados.find((x) => x.id === el.dataset.relogio);
      if (!c) continue;
      const s = c.segundos + (c.rodando ? agora - W.recebido : 0);
      el.querySelector('.tempo').textContent = duracao(s) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
      const vale = document.querySelector('[data-vale="' + c.id + '"]');
      if (vale) vale.replaceChildren(moeda(valeAgora(c, s)));
      for (const f of document.querySelectorAll('[data-faixa]')) {
        const ate = f.dataset.faixa === '' ? Infinity : Number(f.dataset.faixa);
        const anterior = Number(f.dataset.de || 0);
        f.classList.toggle('agora', s > anterior && s <= ate || (s === 0 && anterior === 0));
      }
    }
  }

  function telaChamado(d, p, id) {
    const c = p.chamados.find((x) => x.id === id);
    const voltar = h('a', { class: 'voltar', href: rotaTrabalho(d.id) }, '← Meu trabalho');
    if (!c) return h('div', { class: 'trabalho' }, voltar, h('p', { class: 'vazio' }, 'Este chamado não existe nesta disciplina.'));
    const nv = p.niveis.find((x) => x.nivel === c.nivel);
    const nomeEstado = { novo: 'novo', aberto: 'relógio andando', pausado: 'pausado', resolvido: 'resolvido', trancado: 'trancado' }[c.estado];
    const pedido = renderMarkdown(c.texto, { id: d.id, caminho: c.caminho }).raiz;
    const raiz = h('div', { class: 'trabalho' }, voltar,
      h('div', { class: 'chamado-cabeca' }, h('h1', null, 'Chamado ' + c.id + ' · ' + nv.nome), h('span', { class: 'etiqueta-estado ' + c.estado }, nomeEstado)),
      h('p', { class: 'de' }, '📨 De: ', h('b', null, c.de || 'a Liga'), ' · ', c.titulo),
      h('div', { class: 'pedido' }, pedido));
    if (c.estado === 'trancado') {
      raiz.append(h('p', { class: 'trancado-caixa' }, '🔒 O ' + nv.nome + ' ainda está trancado. Cole o código de abertura do ' + nv.nome + ' em Meu trabalho: o Cogno manda no seu privado.'));
      return raiz;
    }
    const r = W.resultado;
    if (r && r.disciplina === d.id && r.tipo === 'chamado' && r.id === c.id) raiz.append(resultado(r));
    else if (c.estado !== 'resolvido' && c.tentativas && c.mensagem) raiz.append(resultado({ tipo: 'chamado', id: c.id, certo: false, mensagem: c.mensagem }));

    if (c.estado === 'novo') {
      const ocupado = W.rodando.has('abrir:' + c.id);
      raiz.append(h('div', { class: 'proximo' },
        h('div', { class: 'cresce' }, h('span', { class: 'rotulo-proximo' }, 'Próximo passo'),
          h('p', null, 'Leia o pedido com calma. Quando abrir o chamado, o relógio começa: dentro de ' + duracao(c.previsto) + ' ele vale ', moeda(c.vale), '.')),
        h('button', { class: 'botao', type: 'button', disabled: ocupado, onclick: () => rodarNoTrabalho(d, 'abrir:' + c.id, 'cenario', { c: c.id }) },
          ocupado ? 'Abrindo…' : 'Abrir o chamado ▶')));
      return raiz;
    }

    if (c.estado === 'resolvido') {
      const pagas = Math.max(0, Math.min(c.dicas_contam || 0, 3) - 1);
      const resumo = 'Resolvido em ' + duracao(c.segundos) + ', ' + (c.dicas_contam ? 'com ' + c.dicas_contam + (c.dicas_contam === 1 ? ' dica' : ' dicas') + (pagas ? ' (' + pagas + ' paga' + (pagas > 1 ? 's' : '') + ')' : ' (grátis)') : 'sem dicas') + '.';
      const prox = p.chamados.find((x) => x.nivel === c.nivel && x.estado !== 'resolvido' && x.estado !== 'trancado');
      if (!(r && r.tipo === 'chamado' && r.id === c.id)) {
        raiz.append(h('div', { class: 'resultado ok' }, h('span', { class: 'icone-resultado' }, '✅'),
          h('div', { class: 'cresce' }, h('p', null, h('b', null, resumo), ' Rendeu ', moeda(c.moedas), ', a confirmar pelo Cogno quando você entregar.'))));
      }
      raiz.append(h('div', { class: 'acoes-chamado' },
        prox ? h('a', { class: 'botao', href: rotaTrabalho(d.id, 'c/' + prox.id), style: 'text-decoration:none' }, 'Próximo chamado: ' + prox.id + ' ▶')
          : h('a', { class: 'botao', href: rotaTrabalho(d.id), style: 'text-decoration:none' }, 'Voltar ao Meu trabalho'),
        c.dicas < c.dicas_existem ? h('button', { class: 'botao-2', type: 'button', onclick: () => pedirDica(d, c) }, 'Ver a dica ' + (c.dicas + 1) + ' (grátis agora)') : null));
      if (c.dicas_vistas.length) raiz.append(caixaDicas(d, c, true));
      raiz.append(caixaDicaApoio(d, c));
      return raiz;
    }

    // aberto ou pausado
    const ajR = ajuda('O relógio só anda com o app aberto. Na hora do intervalo, clique em Pausar. Quanto antes resolver, mais o chamado vale.');
    const faixas = c.faixas.map((f, i) => h('span', { class: 'faixa-valor', dataset: { faixa: f.ate == null ? '' : String(f.ate), de: String(i ? c.faixas[i - 1].ate : 0) } },
      (f.ate == null ? 'depois: ' : 'até ' + duracao(f.ate) + ': ') + '🪙 ' + fmt(f.valor)));
    const relogio = h('div', { class: 'caixa' }, h('h3', null, '⏱ Tempo', ajR.botao), ajR.texto,
      h('div', { class: 'relogio' + (c.rodando ? '' : ' parado'), dataset: { relogio: c.id } }, h('span', { class: 'tempo' }, duracao(c.segundos)),
        h('small', null, ' de ' + duracao(c.previsto))),
      h('p', { class: 'vale-agora' }, 'vale agora ', h('span', { dataset: { vale: c.id } }, moeda(c.vale))),
      h('div', { class: 'faixas' }, faixas),
      h('button', { class: 'botao-2', type: 'button', onclick: () => mexerNoRelogio(d, c, c.rodando ? 'pausar' : 'continuar') }, c.rodando ? '❚❚ Pausar' : '▶ Continuar'));
    const conferindo = W.rodando.has('c:' + c.id);
    raiz.append(h('div', { class: 'paineis-chamado' }, relogio, h('div', { class: 'coluna-dicas' }, caixaDicas(d, c, false), caixaDicaApoio(d, c))),
      h('div', { class: 'acoes-chamado' },
        h('button', { class: 'botao', type: 'button', disabled: conferindo || !ambienteNoAr(d.id), 'data-precisa-ambiente': d.id, onclick: () => rodarNoTrabalho(d, 'c:' + c.id, 'conferir', { c: c.id }) },
          conferindo ? 'Conferindo…' : 'Conferir'),
        h('span', { class: 'noar-nota' }, 'O resultado da conferência aparece em Saída dos comandos, ao lado. Errar não custa tokens.')));
    return raiz;
  }

  function caixaDicas(d, c, resolvido) {
    const ajD = ajuda('A 1ª dica diz onde olhar, a 2ª diz o que está errado e a 3ª diz como resolver. A 1ª é grátis; as outras tiram tokens deste chamado, e o app sempre mostra o preço antes.');
    const precos = c.precos.length ? [1, 2, 3].map((k) => (k <= c.dicas ? k + 'ª vista' : !c.precos[k - 1] ? k + 'ª grátis' : k + 'ª custa 🪙 ' + c.precos[k - 1])).join(' · ') : '';
    const proxima = c.dicas + 1;
    return h('div', { class: 'caixa' }, h('h3', null, '💡 Dicas', ajD.botao), ajD.texto,
      precos && !resolvido ? h('p', { class: 'precos' }, precos) : null,
      c.dicas_vistas.map((x) => h('div', { class: 'dica-vista' }, renderMarkdown(x.texto, { id: d.id, caminho: 'cenarios/' + c.id + '/dica' + x.n + '.md' }).raiz)),
      !resolvido && proxima <= c.dicas_existem ? h('button', { class: 'botao-2', type: 'button', onclick: () => pedirDica(d, c) }, 'Pedir a dica ' + proxima)
        : !resolvido ? h('p', { class: 'noar-nota' }, c.dicas >= 3 ? 'Você já viu as 3 dicas.' : '') : null);
  }

  async function mexerNoRelogio(d, c, acao) {
    try {
      novoPainel(await api('POST', 'trabalho/' + encodeURIComponent(d.id) + '/chamado', { c: c.id, acao }));
      desenharTrabalho();
    } catch (e) { recado(e.message, true); }
  }

  async function pedirDica(d, c, custo) {
    try {
      const r = await api('POST', 'trabalho/' + encodeURIComponent(d.id) + '/dica', { c: c.id, custo });
      novoPainel(r.painel);
      recado(r.custo ? 'Dica ' + r.n + ' aberta. O chamado agora vale 🪙 ' + r.para + '.' : 'Dica ' + r.n + ' aberta.');
      carregarResumo();
      desenharTrabalho();
    } catch (e) {
      if (e.status === 409 && e.dados && e.dados.confirmar) {
        if (await confirmarDica(e.dados.confirmar)) return pedirDica(d, c, e.dados.confirmar.custo);
        return;
      }
      recado(e.message, true);
    }
  }

  function confirmarDica({ n, custo, de, para }) {
    const dlg = $('j-dialogo');
    return new Promise((ok) => {
      let sim = false;
      dlg.replaceChildren(
        h('h2', null, '💡 Dica ' + n + ' de 3'),
        h('p', null, 'Esta dica custa ', moeda(custo), ' ' + TOKENS + '.'),
        h('p', null, 'O chamado passa de ', moeda(de), ' para ', moeda(para), '.'),
        h('div', { class: 'acoes' },
          h('button', { class: 'botao', type: 'button', onclick: () => { sim = true; dlg.close(); } }, 'Mostrar a dica'),
          h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Tentar sozinho')));
      dlg.addEventListener('close', () => ok(sim), { once: true });
      dlg.showModal();
    });
  }

  // ------------------------------------------------------------ entregar
  function telaEntregar(d, p) {
    const caixa = h('textarea', { class: 'chave', readonly: true, rows: '4', 'aria-label': 'Sua chave de entrega', spellcheck: 'false' }, 'Gerando a sua chave…');
    const copiar = h('button', { class: 'botao', type: 'button', disabled: true }, 'Copiar a chave');
    api('GET', 'trabalho/' + encodeURIComponent(d.id) + '/chave').then((r) => {
      caixa.value = r.chave;
      copiar.disabled = false;
    }).catch((e) => { caixa.value = e.message; });
    copiar.addEventListener('click', () => {
      copiarParaColar(caixa.value, 'Chave copiada. Cole no grupo da Liga (lá a pergunta do Cogno vale o dobro) ou no privado do Cogno.').then((ok) => {
        if (!ok) return;
        copiar.textContent = 'Copiada ✓';
        setTimeout(() => { copiar.textContent = 'Copiar a chave'; }, 2500);
      });
    });
    const icone = (n) => (n.estado === 'feito' ? '✅' : n.estado === 'sem_codigo' ? (n.total ? '🔒' : '○') : n.feitos ? '◐' : '○');
    const depois = p.proximo.acao === 'entregar' && p.proximo.nivel
      ? h('p', null, 'Depois de entregar, o código de abertura do ' + p.niveis.find((n) => n.nivel === p.proximo.nivel).nome + ' chega no seu privado. Cole em Meu trabalho.') : null;
    return h('div', { class: 'trabalho' }, h('a', { class: 'voltar', href: rotaTrabalho(d.id) }, '← Meu trabalho'),
      h('p', { class: 'sobre' }, 'Entregar'), h('h1', null, d.titulo),
      h('ul', { class: 'progresso-niveis' }, p.niveis.map((n) => h('li', null, h('span', null, icone(n)), h('b', null, n.nivel === 'iniciante' ? 'Passo a passo' : n.nome),
        h('span', { class: 'barra', 'aria-hidden': 'true' }, h('i', { style: 'width:' + (n.total ? Math.round(100 * n.feitos / n.total) : 0) + '%' })),
        h('span', null, n.feitos + ' de ' + n.total)))),
      h('ol', { class: 'passos-entrega' },
        h('li', null, 'Copie a sua chave de entrega. ', copiar),
        h('li', null, 'Cole no ', grupoLiga(), ': lá a pergunta do Cogno vale o dobro. Se preferir, cole no privado do Cogno.'),
        h('li', null, 'O Cogno pode fazer uma pergunta. Se fizer, segure a mensagem dele, toque em ', h('b', null, 'Responder'), ' e mande só a letra.'),
        h('li', null, 'O Cogno confere e responde com um crédito (CREDITO-). Cole o crédito no campo Código do Cogno, aqui embaixo: os tokens entram no saldo.')),
      caixa, depois,
      caixaCodigo(d),
      h('ul', { class: 'notas' },
        h('li', null, 'A chave é curta e leva só o seu código de herói e o que você fez: nem nome, nem e-mail. Ela só vale para você.'),
        h('li', null, 'Pode entregar de novo quando avançar: o Cogno credita só a diferença, e nada conta duas vezes.'),
        h('li', null, 'Confirmadas: ', moeda(p.saldo), p.a_confirmar ? [' · a confirmar: ', moeda(p.a_confirmar)] : '', '.')));
  }

  // -------------------------------------------------------------- moedas
  async function renderMoedas() {
    document.title = 'Seus tokens de conhecimento · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'Seus tokens de conhecimento'));
    E.doc = null;
    renderComandos(null);
    const principal = $('j-principal');
    if (!ehAluno()) { principal.replaceChildren(semCadastro(null)); return; }
    await carregarResumo();
    const r = W.resumo;
    if (!r || lerRota().tela !== 'moedas') return;
    // os creditos das tarefas da Liga: no total, fora das disciplinas
    const liga = r.liga && r.liga.saldo ? h('li', { class: 'item' },
      h('span', { class: 'estado-icone' }, '🪙'),
      h('span', { class: 'titulo-item' }, 'Créditos da Liga', h('span', { class: 'sub-item' }, 'tarefas da Liga, fora das disciplinas')),
      h('span', { class: 'valor' }, moeda(r.liga.saldo)),
      h('span', { class: 'acoes-item' }, h('a', { class: 'botao-2', href: '#/liga/missoes', style: 'text-decoration:none' }, 'A Liga'))) : null;
    principal.replaceChildren(h('div', { class: 'trabalho' },
      h('header', { class: 'cabeca' }, h('div', { class: 'cabeca-texto' }, h('p', { class: 'sobre' }, 'Seus tokens de conhecimento'), h('h1', null, r.aluno.nome)),
        h('div', { class: 'saldo' }, h('span', { class: 'saldo-rotulo' }, liga ? 'nas disciplinas e na Liga' : 'em todas as disciplinas'), h('strong', null, moeda(r.total)),
          r.a_confirmar ? h('span', { class: 'saldo-falta' }, '+ ', moeda(r.a_confirmar), ' a confirmar') : null)),
      h('p', null, 'Os tokens de conhecimento mostram o quanto você trabalhou. Não são dinheiro e não mudam a nota. Eles entram no saldo quando você entrega a chave e cola o crédito que o Cogno devolve.'),
      r.a_confirmar ? h('p', { class: 'como-confirmar' }, h('b', null, 'Para confirmar as '), moeda(r.a_confirmar), h('b', null, ' a confirmar: '),
        'abra o Meu trabalho da disciplina e clique em Entregar. Copie a chave, cole no grupo da Liga (ou no privado do Cogno) e cole no campo Código do Cogno o crédito que o Cogno devolver.') : null,
      r.disciplinas.length || liga ? h('ul', { class: 'itens' }, r.disciplinas.map((x) => h('li', { class: 'item' },
        h('span', { class: 'estado-icone' }, '🪙'),
        h('span', { class: 'titulo-item' }, x.titulo, h('span', { class: 'sub-item' }, x.niveis.filter((n) => n.moedas || n.a_confirmar).map((n) => n.nome + ' ' + fmt(n.moedas) + (n.a_confirmar ? ' (+' + fmt(n.a_confirmar) + ' a confirmar)' : '')).join(' · ') || 'nada ainda')),
        h('span', { class: 'valor' }, moeda(x.saldo)),
        h('span', { class: 'acoes-item' }, h('a', { class: 'botao-2', href: rotaTrabalho(x.id), style: 'text-decoration:none' }, 'Meu trabalho')))), liga)
        : h('p', { class: 'vazio-nivel' }, 'Instale uma disciplina para começar.'),
      (r.em_breve_mestre && r.em_breve_mestre.length) ? h('section', { class: 'em-breve-mestre' },
        h('h2', null, 'Cursos em construção'),
        h('p', { class: 'em-breve-mestre-nota' }, 'Contados como concluídos pelo Mestre. Ainda não estão no ar.'),
        h('ul', { class: 'itens' }, r.em_breve_mestre.map((b) => h('li', { class: 'item' },
          h('span', { class: 'estado-icone' }, '🔒'),
          h('span', { class: 'titulo-item' }, b.nome || b.titulo, h('span', { class: 'sub-item' }, b.titulo)),
          h('span', { class: 'valor' }, moeda(b.valor)))))) : null));
  }

  /** O resultado de um make conferir que a tela registrou. */
  function aoTrabalho(t) {
    W.resultado = t;
    if ((t.tipo === 'etapa' || t.tipo === 'chamado') && t.contou !== false) {
      const nome = (t.tipo === 'etapa' ? 'Etapa ' : 'Chamado ') + t.id;
      if (t.certo && t.primeira) { W.ganhou = true; recado('✅ ' + nome + (t.tipo === 'etapa' ? ' certa' : ' resolvido') + '! +🪙 ' + fmt(t.moedas) + ' a confirmar: entregue a chave no grupo da Liga ou no privado do Cogno.'); }
      else if (!t.certo) recado('❌ ' + nome + ': ainda não. Errar não custa tokens.');
    } else if (t.mensagem) recado(t.mensagem, t.contou === false);
    carregarResumo();
  }



  // ------------------------------------------------------------ tutorial
  /** A primeira vez de qualquer pessoa: a historia da Liga e como usar a tela, em 7 passos. */
  function tutorial() {
    const dlg = $('j-dialogo');
    let passo = 0;
    let depois = null;
    const caixas = (...nomes) => h('div', { class: 'esquema' }, nomes.map(([t, s, destaque]) => h('div', { class: destaque ? 'destaque' : '' }, h('b', null, t), s ? h('small', null, s) : null)));
    const passos = [
      ['A Liga Sudoers precisa de você', () => [
        h('p', null, 'Quando o Bit Inicial brilhou pela primeira vez, a criação se abriu em doze camadas. Com cada bit que despertava, nascia também a sombra que buscava corrompê-lo.'),
        h('p', null, 'A Guerra dos Dados começou: a ', h('b', null, 'Legião do Dado Sujo'), ', a serviço do Pai da Mentira, fragmentou o Pergaminho Sagrado e anda distorcendo os números. A ', h('b', null, 'Liga Sudoers'), ' procura o novo ', h('b', null, 'Mestre dos Dados'), ' e está formando Guardiões: gente que não tem medo do terminal e desce até a última camada para entender o que aconteceu.'),
        episodio('A Guerra dos Dados', SAGA.guerra[0]),
        h('p', null, 'Assista ao episódio 00, se quiser, e siga: em um minuto, este tutorial mostra como a sua jornada funciona.')]],
      ['Cada disciplina é uma missão', () => [
        caixas(['Escolha', 'na tela inicial'], ['Instalar', 'baixa para a sua máquina', true], ['Abrir', 'e começar']),
        h('p', null, 'Na tela inicial, escolha a disciplina e clique em ', h('b', null, 'Instalar'), '. Ela é um repositório git que roda na sua máquina; a maioria usa Docker. Depois é só clicar em ', h('b', null, 'Abrir'), '.')]],
      ['O roteiro e o terminal, lado a lado', () => [
        h('div', { class: 'esquema tela-esquema' }, h('div', null, h('b', null, 'Roteiro'), h('small', null, 'o que fazer, passo a passo')),
          h('div', { class: 'destaque' }, h('b', null, 'Bancada'), h('small', null, 'vídeo · Comandos · terminal'))),
        h('p', null, 'À esquerda, o roteiro diz o que fazer. À direita, a bancada: os vídeos tocam ali, ', h('b', null, 'Comandos'), ' roda os atalhos da disciplina com um clique e o terminal mostra tudo o que acontece.'),
        h('p', null, 'Nos blocos de código, o botão ', h('span', { class: 'exemplo-codigo' }, 'no terminal'), ' cola o comando para você. Você confere e aperta Enter.')]],
      ['Fiz certo?', () => [
        h('pre', { class: 'mini-terminal' }, h('span', { class: 'p' }, '$ '), 'make conferir e=1\n', h('span', { class: 'ok' }, '✓ tabela criada\n'), h('span', { class: 'ruim' }, '✗ falta a coluna dt_pedido')),
        h('p', null, h('b', null, 'make conferir'), ' confere a etapa e diz exatamente o que falta. ', h('b', null, 'Errar não custa nada'), ': corrija e confira de novo. Perdeu o fio? ', h('b', null, 'make status'), ' mostra onde você parou.')]],
      ['Uma missão por vez', () => [
        caixas(['● Nada no ar', 'botão no topo', true], ['Parar', 'mantém os seus dados']),
        h('p', null, 'O botão no topo mostra o que está rodando na sua máquina. Rode ', h('b', null, 'uma disciplina por vez'), ': juntas, elas disputam memória e portas. Antes de subir a segunda, o app avisa e oferece parar a primeira.')]],
      ['Brasão, tokens e insígnias', () => [
        h('div', { class: 'mini-insignias' }, insignia({ id: 'treino', ganhou: true }, 56), insignia({ id: 'maratona', ganhou: false }, 56), insignia({ id: 'youtube', ganhou: false }, 56)),
        h('p', null, 'Na Liga, os ', h('span', { class: 'm' }, TOKEN_ICONE + ' tokens de conhecimento'), ' mostram o valor do seu trabalho. O ', h('b', null, 'brasão'), ' e as ', h('b', null, 'insígnias'), ' mostram a sua resiliência: errar, voltar e não largar o problema.'),
        h('p', null, h('b', null, 'Clique numa insígnia'), ' para ver a tarefa que a conquista. A Recruta vem das missões: assista aos 3 episódios de A Guerra dos Dados. As de resiliência acendem quando o Cogno confirma o seu trabalho. As das redes da Liga (YouTube, Medium, LinkedIn, X, Facebook, Instagram, TikTok e GitHub) pedem o seu ', h('b', null, '# de herói'), ' num comentário (no GitHub, na bio do perfil): você manda o link ao Cogno, ele confere e responde com o código da insígnia, que você cola no app.'),
        h('p', null, 'Cada ', h('b', null, 'mandamento do Guardião'), ' pede uma insígnia, e as dos 8 mandamentos são obrigatórias para se tornar Mestre dos Dados. A borda do brasão cresce quando você fecha um nível e o Cogno confirma. Tudo fica na página ', h('a', { href: '#/liga', onclick: () => dlg.close() }, 'A Liga Sudoers'), '.')]],
      ['Escolha o seu caminho', () => [
        h('div', { class: 'mini-caminho' }, [['Iniciante', 'o recruta'], ['Júnior', 'o 1º chamado'], ['Pleno', 'o que se esconde'], ['Sênior', 'rumo a Mestre']]
          .map(([n, s]) => h('div', null, h('b', null, n), h('small', null, s)))),
        h('p', null, h('b', null, 'É da Liga Sudoers (Os escolhidos)?'), ' Alunos e mentorandos entram pelo botão abaixo. O caminho até os ', h('span', { class: 'm' }, TOKEN_ICONE + ' tokens de conhecimento'), ' é este, e a tela inicial mostra em que passo você está:'),
        caminhoMoedas(null),
        h('p', null, 'Em ', h('a', { href: '#/liga', onclick: () => dlg.close() }, 'A Liga Sudoers'), ' estão a saga em vídeo e as ', h('b', null, 'missões'), ': assista aos episódios, leia os capítulos, siga o canal e ganhe ⭐ pontos de herói.')]],
    ];
    const desenhar = () => {
      const [titulo, corpo] = passos[passo];
      const ultimo = passo === passos.length - 1;
      const topo = h('div', { class: 'apres-topo' }, h('canvas', { class: 'chuva' }),
        h('div', { class: 'marca-grande' }, h('img', { src: '/logo.jpg', alt: '', width: '40', height: '40' }), 'Liga Sudoers'));
      const acoes = ultimo
        ? [ehAluno() ? h('button', { class: 'botao', type: 'button', onclick: () => dlg.close() }, 'Começar ▶')
          : h('button', { class: 'botao', type: 'button', onclick: () => { depois = 'aluno'; dlg.close(); } }, 'Sou da Liga (Os escolhidos) ▶'),
          ehAluno() ? null : h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Vou estudar por conta própria')]
        : [h('button', { class: 'botao', type: 'button', onclick: () => { passo++; desenhar(); } }, passo ? 'Próximo ▶' : 'Começar o tutorial ▶'),
          passo ? h('button', { class: 'botao-2', type: 'button', onclick: () => { passo--; desenhar(); } }, '◀ Voltar') : null,
          h('button', { class: 'botao-leve', type: 'button', onclick: () => dlg.close() }, 'Pular o tutorial')];
      dlg.replaceChildren(h('div', { class: 'apresentacao' }, topo, h('div', { class: 'apres-corpo' },
        h('div', { class: 'passos' }, passos.map((_, i) => h('i', { class: i === passo ? 'atual' : i < passo ? 'feito' : '' })),
          h('span', { class: 'passos-rotulo' }, 'tutorial · ' + (passo + 1) + ' de ' + passos.length)),
        h('h2', null, titulo), ...corpo(), h('div', { class: 'acoes' }, ...acoes), ultimo ? criador() : null)));
      chuva(topo.querySelector('canvas'));
      dlg.querySelector('.botao').focus();
    };
    dlg.addEventListener('close', () => {
      memoria.gravar('tutorial', 1);
      if (depois === 'aluno') setTimeout(() => apresentacao(() => navegar(), 1), 0);
    }, { once: true });
    desenhar();
    dlg.showModal();
  }

  // ------------------------------------------------------------- brasao
  // O brasao do aluno (emblema e cor, escolhidos no cadastro) e as insignias que ele ganha.
  // A borda cresce com o nivel mais alto que o aluno ja abriu. Tudo desenhado aqui, sem imagem.
  const BRASAO = {
    cores: [['Verde Liga', '#3DFF8F'], ['Ciano', '#3DD8FF'], ['Azul', '#6E9BFF'], ['Roxo', '#B784FF'],
      ['Magenta', '#FF5CC8'], ['Vermelho', '#FF6161'], ['Laranja', '#FFA23D'], ['Amarelo', '#FFE14D']],
    emblemas: [
      ['Terminal', '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M6 9l4 3-4 3"/><path d="M12 16h6"/>'],
      ['Banco de dados', '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>'],
      ['Gráfico', '<path d="M3 21h18"/><rect x="5" y="12" width="3" height="7"/><rect x="10.5" y="7" width="3" height="12"/><rect x="16" y="3" width="3" height="16"/>'],
      ['Chave', '<circle cx="8" cy="15" r="4.5"/><path d="M11.2 11.8L20 3"/><path d="M17 6l3 3"/><path d="M14.5 8.5l2 2"/>'],
      ['Raio', '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>'],
      ['Engrenagem', '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="6.5"/>' + [0, 1, 2, 3, 4, 5, 6, 7].map((k) => {
        const a = k * Math.PI / 4, c = Math.cos(a), s = Math.sin(a);
        return '<path d="M' + (12 + 6.5 * c).toFixed(2) + ' ' + (12 + 6.5 * s).toFixed(2) + 'L' + (12 + 9.8 * c).toFixed(2) + ' ' + (12 + 9.8 * s).toFixed(2) + '"/>';
      }).join('')],
      ['Pergaminho', '<path d="M8 4h11v13a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3v-1h11v1a3 3 0 0 0 3 3"/><path d="M8 4a3 3 0 0 0-3 3v9"/><path d="M11 9h5M11 13h5"/>'],
      ['Camadas', '<path d="M12 2l10 5-10 5L2 7z"/><path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/>'],
    ],
    niveis: ['Iniciante', 'Júnior', 'Pleno', 'Sênior'],
  };
  const ESCUDO = 'M50 4 L92 18 V58 C92 88 72 106 50 116 C28 106 8 88 8 58 V18 Z';
  let svgSeq = 0;

  /** O numero do Guardiao, que vai no brasao: o codigo de heroi sem o LIGA- (LIGA-BBD501 vira BBD501). */
  function numeroBrasao(aluno) {
    const c = (aluno && aluno.codigo) || (W.missoes && W.missoes.codigo) || '';
    return c.replace(/^LIGA-/, '');
  }

  function iniciais(nome) {
    const p = String(nome || '').normalize('NFD').replace(/[^A-Za-z ]/g, '').trim().split(/\s+/).filter(Boolean);
    return ((p[0] || '?')[0] + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase();
  }

  function svgTexto(cor, emblema, nivel, ini) {
    const id = 'br' + (svgSeq++);
    const esc = (k) => 'transform="translate(50 60) scale(' + k + ') translate(-50 -60)"';
    let s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-12 -24 124 152">';
    s += '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="' + cor + '" stop-opacity=".22"/><stop offset="1" stop-color="' + cor + '" stop-opacity=".04"/></linearGradient></defs>';
    if (nivel >= 3) {
      for (const lado of [-1, 1]) for (let i = 0; i < 7; i++) {
        const a = (lado < 0 ? 112 + i * 15 : 68 - i * 15) * Math.PI / 180;
        const x = (50 + 57 * Math.cos(a)).toFixed(1), y = (64 + 57 * Math.sin(a)).toFixed(1);
        const rot = (a * 180 / Math.PI + 90 * lado + (lado < 0 ? 0 : 180)).toFixed(1);
        s += '<ellipse cx="' + x + '" cy="' + y + '" rx="6.5" ry="2.6" transform="rotate(' + rot + ' ' + x + ' ' + y + ')" fill="' + cor + '" opacity=".85"/>';
      }
      s += '<path d="M33 -1 L37 -17 L44.5 -7 L50 -21 L55.5 -7 L63 -17 L67 -1 Z" fill="' + cor + '"/>';
    }
    s += '<path d="' + ESCUDO + '" fill="#06140C"/><path d="' + ESCUDO + '" fill="url(#' + id + ')" stroke="' + cor + '" stroke-width="' + (nivel >= 2 ? 3.4 : 3) + '" stroke-linejoin="round"/>';
    if (nivel >= 1) s += '<path d="' + ESCUDO + '" ' + esc(0.86) + ' fill="none" stroke="' + cor + '" stroke-width="1.6" opacity=".9"/>';
    if (nivel >= 3) s += '<path d="' + ESCUDO + '" ' + esc(0.75) + ' fill="none" stroke="' + cor + '" stroke-width="1" opacity=".55"/>';
    if (nivel >= 2) for (const [x, y] of [[31, 24], [50, 18.5], [69, 24]]) s += '<path d="M' + x + ' ' + (y - 3.2) + 'l.95 2.2 2.3.2-1.75 1.5.55 2.3-2.05-1.25-2.05 1.25.55-2.3-1.75-1.5 2.3-.2z" fill="' + cor + '"/>';
    s += '<g transform="translate(31 ' + (nivel >= 2 ? 34 : 30) + ') scale(1.6)" fill="none" stroke="' + cor + '" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">' + emblema + '</g>';
    const longo = String(ini).length > 3;  // o numero do Guardiao tem 6 caracteres: letra menor para caber no escudo
    s += '<text x="50" y="' + (nivel >= 2 ? 92 : 90) + '" text-anchor="middle" font-family="ui-monospace, DejaVu Sans Mono, monospace" font-weight="bold" font-size="' + (longo ? 11 : 13) + '" fill="' + cor + '" letter-spacing="' + (longo ? 0.8 : 1.5) + '">' + ini + '</text></svg>';
    return s;
  }

  function svgDe(texto, classe, tam) {
    const doc = new DOMParser().parseFromString(texto, 'image/svg+xml');
    const el = document.importNode(doc.documentElement, true);
    el.setAttribute('class', classe);
    el.setAttribute('width', tam);
    el.setAttribute('height', Math.round(tam * 152 / 124));
    el.setAttribute('aria-hidden', 'true');
    return el;
  }

  function dadosBrasao(aluno, nivel) {
    const b = (aluno && aluno.brasao) || { emblema: 0, cor: 0 };
    // no escudo vai o numero do Guardiao (o codigo de heroi sem o LIGA-); sem ele, as iniciais
    return { cor: BRASAO.cores[b.cor][1], emblema: BRASAO.emblemas[b.emblema][1], nivel: nivel || 0, ini: numeroBrasao(aluno) || iniciais(aluno && aluno.nome) };
  }

  function brasao(aluno, nivel, tam) {
    const d = dadosBrasao(aluno, nivel);
    return svgDe(svgTexto(d.cor, d.emblema, d.nivel, d.ini), 'brasao', tam);
  }

  function brasaoMini(resumo) {
    return brasao(resumo.aluno, resumo.nivel_brasao, 18);
  }

  /** Escolher emblema e cor, com o brasao ao vivo. ao(escolha) e chamado a cada troca. */
  function escolhaBrasao(inicial, ao, nome) {
    const escolha = Object.assign({ emblema: 0, cor: 0 }, inicial || {});
    const previa = h('div', { class: 'brasao-previa' });
    const pintar = () => {
      previa.replaceChildren(brasao({ nome: nome(), brasao: escolha }, 0, 76));
      emblemas.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(i === escolha.emblema)));
      cores.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(i === escolha.cor)));
      ao(escolha);
    };
    const icone = (e) => svgDe('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + e + '</svg>', 'icone-emblema', 22);
    const emblemas = h('div', { class: 'brasao-opcoes', role: 'group', 'aria-label': 'Emblema' }, BRASAO.emblemas.map(([n, e], i) =>
      h('button', { type: 'button', class: 'opcao-emblema', title: n, 'aria-label': n, onclick: () => { escolha.emblema = i; pintar(); } }, icone(e))));
    const cores = h('div', { class: 'brasao-opcoes', role: 'group', 'aria-label': 'Cor' }, BRASAO.cores.map(([n, c], i) =>
      h('button', { type: 'button', class: 'opcao-cor', title: n, 'aria-label': n, style: 'background:' + c, onclick: () => { escolha.cor = i; pintar(); } })));
    const raiz = h('div', { class: 'brasao-escolha' }, previa, h('div', { class: 'cresce' }, h('small', null, 'Emblema'), emblemas, h('small', null, 'Cor'), cores));
    pintar();
    raiz.atualizar = pintar;
    return raiz;
  }

  const ICONE_INSIGNIA = {
    recruta: '<path d="M5 11l7-5 7 5"/><path d="M5 17l7-5 7 5"/>',
    base_propria: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M9 14l2 2-2 2M13 18h3"/>',
    // PROVISORIA (ver BILINGUE no trabalho.py): dois baloes de conversa
    bilingue: '<path d="M3 4h11a1.5 1.5 0 0 1 1.5 1.5v5A1.5 1.5 0 0 1 14 12H8l-3.5 3v-3H3a1.5 1.5 0 0 1-1.5-1.5v-5A1.5 1.5 0 0 1 3 4z"/><path d="M9 15.5v1A1.5 1.5 0 0 0 10.5 18H16l3.5 3v-3H21a1.5 1.5 0 0 0 1.5-1.5v-5A1.5 1.5 0 0 0 21 12.5h-2.5"/>',
    treino: '<path d="M4 12.5l5 5L20 6.5"/>',
    humildade: '<path d="M12 21v-9"/><path d="M12 12C12 8 9.5 6 5 6c0 4 2.5 6 7 6z"/><path d="M12 14.5c0-3.6 2.4-5.5 6.5-5.5 0 3.6-2.4 5.5-6.5 5.5z"/><path d="M7 21h10"/>',
    sozinho: '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-4 10.5c.7.7 1 1.5 1 2.5h6c0-1 .3-1.8 1-2.5A6 6 0 0 0 12 3z"/><path d="M4 4l16 16"/>',
    maratona: '<path d="M6 3h12M6 21h12"/><path d="M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9"/>',
    recuperacao: '<path d="M20 12a8 8 0 1 1-2.3-5.7"/><path d="M20 4v5h-5"/>',
    constancia: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/><path d="M7 14h2M11 14h2M15 14h2M7 18h2M11 18h2"/>',
    reconhecido: 'E12,12,1',
    mestre: '<path d="M3 18h18l-2-11-5 5-2-7-2 7-5-5z"/><path d="M3 21h18"/>',
    youtube: '<rect x="2.5" y="5.5" width="19" height="13" rx="4"/><path d="M10 9.3v5.4l4.6-2.7z"/>',
    medium: '<circle cx="7" cy="12" r="4.5"/><ellipse cx="15.6" cy="12" rx="2.2" ry="4.3"/><path d="M21 7.8v8.4"/>',
    linkedin: '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10.5V17M8 7.3v.1M12 17v-6.5M12 13.6c0-2 1.2-3 2.6-3s2.4 1 2.4 3V17"/>',
    x: '<path d="M5 4l14 16M19 4L5 20"/>',
    facebook: '<path d="M14.5 21v-8h2.7l.4-3h-3.1V8.2c0-.9.3-1.5 1.6-1.5h1.6V4.1c-.3 0-1.2-.1-2.3-.1-2.3 0-3.9 1.4-3.9 4V10H9v3h2.5v8"/>',
    instagram: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><path d="M17.3 6.7v.1"/>',
    tiktok: '<path d="M13 3v11.5a3.5 3.5 0 1 1-3.5-3.5"/><path d="M13 3c.5 2.6 2.2 4.3 5 4.6"/>',
    github: '<circle cx="6" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="18" cy="7" r="2"/><path d="M6 7v10"/><path d="M18 9v1a4 4 0 0 1-4 4H9a3 3 0 0 0-3 3"/>',
    segunda: '<path d="M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3"/><path d="M18 3v4h-4M6 21v-4h4"/>',
    recrutador: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M18 8v6M15 11h6"/>',
    guardiao: '<path d="M7 4h11a2 2 0 0 1 0 4H7"/><path d="M7 4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h11"/><path d="M9 12h7M9 16h5"/>',
    decisao: '<circle cx="12" cy="14.5" r="6"/><path d="M8.5 3h2l1.5 5.5M15.5 3h-2L12 8.5"/><path d="M12 11.8l.9 1.8 2 .3-1.45 1.4.35 2L12 16.4l-1.8.9.35-2-1.45-1.4 2-.3z"/>',
    nova: '<circle cx="12" cy="12" r="8"/><path d="M12 8v4.5M12 16v.1"/>',
    segredo: '<rect x="4" y="3" width="16" height="18" rx="3"/><circle cx="12" cy="10" r="2.6"/><path d="M12 12.6V17"/>',
    // os badges das jornadas
    data_engineer: '<ellipse cx="12" cy="5" rx="7" ry="2.5"/><path d="M5 5v6c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V5"/><path d="M12 13.5V21M8.5 17.5L12 21l3.5-3.5"/>',
    analytics_engineer: '<path d="M12 3l9 4.5-9 4.5-9-4.5z"/><path d="M3 12l9 4.5 9-4.5"/><path d="M3 16.5L12 21l9-4.5"/>',
    data_analyst: '<path d="M3 21h18"/><path d="M6 21v-6M10 21v-9M14 21v-5"/><circle cx="17" cy="7" r="3.2"/><path d="M19.3 9.3L21.5 11.5"/>',
    data_scientist: '<path d="M9 3h6M10 3v6.5L5 18a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-8.5V3"/><path d="M7.3 15h9.4"/>',
    machine_learning: '<circle cx="5" cy="7" r="2"/><circle cx="5" cy="17" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="7" r="2"/><circle cx="19" cy="17" r="2"/><path d="M6.8 8l3.4 3M6.8 16l3.4-3M13.8 11l3.4-3M13.8 13l3.4 3"/>',
    dbre: '<ellipse cx="12" cy="5" rx="7" ry="2.5"/><path d="M5 5v14c0 1.4 3.1 2.5 7 2.5s7-1.1 7-2.5V5"/><path d="M8 13h2l1.2-2.5 2 5 1.3-2.5H16"/>',
  };
  const GRUPOS_INSIGNIA = [['missoes', 'Missões da Liga', 'Atenda ao chamado: assista à saga, leia o livro e responda ao Cogno.'],
    ['resiliencia', 'Resiliência', 'Acendem quando o Cogno confirma o seu trabalho, com o crédito colado.'],
    ['jornadas', 'Badges das jornadas', 'Um por jornada de carreira: acende quando o passo a passo de todas as disciplinas da jornada está concluído e confirmado pelo Cogno.'],
    ['redes', 'Nas redes da Liga', 'Siga a Liga, comente com o seu # de herói e mande o link ao Cogno. Ele confere e manda a insígnia.'],
    ['professor', 'Dos professores', 'Raras por natureza: chegam quando professores de duas disciplinas diferentes, ou mais, indicam você por uma apresentação ou um boletim.']];
  const ABA_INSIGNIA = { missoes: 'Missões', resiliencia: 'Resiliência', jornadas: 'Jornadas', redes: 'Redes', professor: 'Professores' };

  /** As insignias em sub-grupos, uma aba por grupo (missoes, resiliencia, jornadas, redes e professores), com
   * quantas ja foram ganhas. Uma aba aberta por vez; o app lembra a ultima. */
  function gruposInsignias(r) {
    // a Recrutador so vem do servidor quando chega: ao aluno, ela aparece apagada, com o caminho
    const todas = SITE || r.insignias.some((i) => i.id === 'recrutador') ? r.insignias : r.insignias.concat(INSIGNIA_FALTA.recrutador);
    const grupos = GRUPOS_INSIGNIA.filter(([g]) => todas.some((i) => i.grupo === g));
    const guardada = memoria.ler('grupo_insignias', null);
    let aberta = grupos.some(([g]) => g === guardada) ? guardada : (grupos[0] || [])[0];
    const abas = h('div', { class: 'insignias-abas', role: 'tablist', 'aria-label': 'Grupos de insígnias' });
    const paineis = grupos.map(([g, , texto]) => h('div', { class: 'grupo-insignias', 'data-grupo': g, role: 'tabpanel', id: 'insignias-' + g, 'aria-labelledby': 'aba-insignias-' + g },
      h('small', null, texto),
      h('ul', { class: 'insignias' }, todas.filter((i) => i.grupo === g).map((i) => h('li', { class: i.ganhou ? 'ganhou' : 'falta' },
        h('button', { class: 'insignia-botao', type: 'button', onclick: () => abrirInsignia(i) }, insignia(i, 64), h('b', null, i.nome), h('small', null, i.como), !i.ganhou && i.em_breve ? h('small', { class: 'insignia-em-breve' }, 'Em breve') : null))))));
    const pintar = () => {
      for (const b of abas.children) { const sim = b.dataset.grupo === aberta; b.setAttribute('aria-selected', String(sim)); b.tabIndex = sim ? 0 : -1; }
      for (const p of paineis) p.hidden = p.dataset.grupo !== aberta;
    };
    for (const [g, titulo] of grupos) {
      const lista = todas.filter((i) => i.grupo === g);
      const ganhas = lista.filter((i) => i.ganhou).length;
      abas.append(h('button', { type: 'button', role: 'tab', class: 'insignias-aba' + (ganhas ? ' tem' : ''), id: 'aba-insignias-' + g, 'data-grupo': g, 'aria-controls': 'insignias-' + g, title: titulo,
        onclick: () => { aberta = g; memoria.gravar('grupo_insignias', g); pintar(); } },
        h('b', null, ABA_INSIGNIA[g] || titulo), h('small', null, ganhas + ' de ' + lista.length)));
    }
    pintar();
    return h('div', { class: 'insignias-grupos' }, abas, ...paineis);
  }

  /** O # de heroi: o codigo LIGA-XXXXXX sem o traco, que as redes cortam. */
  const hashtag = () => (W.resumo && W.resumo.missoes && W.resumo.missoes.codigo ? '#' + W.resumo.missoes.codigo.replace('-', '') : null);

  /** A caixa onde o aluno cola a resposta do Cogno com o BRASAO- (insignia, pontos ou borda). */
  function caixaBrasao(depois) {
    const campo = h('textarea', { class: 'campo-brasao', rows: '2', placeholder: 'BRASAO-…  «mensagem do Cogno»', 'aria-label': 'Resposta do Cogno com o código BRASAO-' });
    return h('div', { class: 'caixa-brasao' }, campo, h('button', { class: 'botao', type: 'button', onclick: async () => {
      fecharAvisosQueFicam();
      try {
        const x = await api('POST', 'trabalho/insignia', { codigo: campo.value });
        W.resumo = x.resumo; if (E.inicio) E.inicio.aluno = x.resumo.aluno;
        recado(x.mensagem, false, x.fica);
        if (depois) depois();
        pintarMoedas();
        if (location.hash.startsWith('#/liga')) renderLiga();
      } catch (e) { recado(e.message, true); }
    } }, 'Colar'));
  }

  /** Clicou na insignia: o que ela mostra, a tarefa que a conquista e, se o Cogno escreveu, a mensagem dele. */
  function abrirInsignia(i) {
    const dlg = $('j-dialogo');
    const tag = hashtag();
    const rede = REDES[i.id];
    const passos = [];
    if (rede && !i.ganhou) {
      passos.push(h('ol', { class: 'insignia-passos' },
        h('li', null, rede.url ? ['Abra a Liga no ' + i.nome + ': ', fora(rede.url, rede.url.replace(/^https:\/\/(www\.)?/, '')),
          rede.school ? [' (também vale na Sudoers School: ', fora(rede.school, rede.school.replace(/^https:\/\/(www\.)?/, '')), ')'] : '']
          : 'O endereço da Liga no ' + i.nome + ' entra aqui em breve.'),
        h('li', null, (rede.passo || 'Siga a Liga e ' + rede.tarefa + ' com o seu # de herói') + ': ',
          tag ? [h('code', { class: 'chip-heroi' }, tag), ' ', h('button', { class: 'botao-leve', type: 'button', onclick: () => copiarParaColar(tag, 'Seu # copiado.') }, 'Copiar')]
            : 'ele aparece depois do cadastro na Liga.'),
        h('li', null, comChat('Mande no chat do Cogno ' + (rede.envio || 'o link do seu comentário') + '.')),
        h('li', null, (i.id === 'github' ? 'O Cogno confere e responde com um código' : 'A equipe da Liga confere, e o Cogno manda no seu privado um código') + ' que começa com BRASAO-. Copie a resposta inteira e cole aqui:')),
      caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou && i.id === 'recruta') {
      const eps = SAGA.guerra.map(([m, t]) => h('li', { class: feita(m) ? 'feita' : '' }, (feita(m) ? '✓ ' : '') + t));
      passos.push(h('ul', { class: 'insignia-passos' }, ...eps),
        h('p', { class: 'noar-nota' }, 'Os episódios estão aqui na página da Liga. Cada um conta quando você dá o play.'));
    } else if (!i.ganhou && i.id === 'guardiao') {
      passos.push(h('ol', { class: 'insignia-passos' },
        h('li', null, 'Leia O Pergaminho Sagrado dos Dados e os capítulos 1 a 4 de O Despertar do Bit, aqui na página da Liga.'),
        h('li', null, 'No privado do Cogno, escreva «pergunta da saga» e responda com a letra.'),
        h('li', null, 'Acertou? O Cogno responde com um código que começa com BRASAO-. Copie a resposta inteira e cole aqui:')),
      caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou && i.em_breve) {
      // o interruptor e BILINGUE_ABERTA no trabalho.py: ligado, o campo "em_breve" some e vale o pedido de codigo abaixo
      passos.push(h('p', { class: 'insignia-em-breve' }, 'Em breve: o Cogno avisa quando o desafio começar.'));
    } else if (!i.ganhou && i.id === 'bilingue') {
      passos.push(h('ol', { class: 'insignia-passos' },
        h('li', null, 'Leia um artigo em inglês.'),
        h('li', null, comChat('No chat do Cogno, converse sobre o artigo, em inglês.')),
        h('li', null, 'Se o Cogno achar que você leu e entendeu, ele responde com um código que começa com BRASAO-. Copie a resposta inteira e cole aqui:')),
      caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou && i.id === 'segredo') {
      passos.push(h('p', { class: 'noar-nota' }, 'Não há tarefa escrita: cada Aspirante precisa descobrir este mandamento por si próprio. Quem o cumpre recebe a insígnia do Cogno.'));
    } else if (!i.ganhou && i.id === 'segunda') {
      passos.push(h('p', { class: 'noar-nota' }, 'Errou a pergunta do Cogno? Estude e tente de novo. Acertando na segunda tentativa, ele responde com um código que começa com BRASAO-. Copie a resposta inteira e cole aqui:'),
        caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou && i.id === 'decisao') {
      passos.push(h('p', { class: 'noar-nota' }, 'Cada professor pode indicar você por uma apresentação ou um boletim. Quando professores de duas disciplinas diferentes indicarem, o Cogno manda um código que começa com BRASAO-. Copie a resposta inteira e cole aqui:'),
        caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou && i.id === 'recrutador') {
      passos.push(h('p', { class: 'noar-nota' }, 'Passe o seu # de herói a um colega: ele digita no cadastro da Jornada. Quando o Cogno confirmar a primeira entrega dele, você recebe no privado um código que começa com BRASAO-. Copie a resposta inteira e cole aqui:'),
        caixaBrasao(() => dlg.close()));
    } else if (!i.ganhou) {
      passos.push(h('p', { class: 'noar-nota' }, 'Esta acende sozinha: quando o Cogno confirma o nível, com o crédito colado, o app confere e acende.'));
    }
    dlg.replaceChildren(h('div', { class: 'dialogo-insignia' },
      h('div', { class: 'insignia-cabeca' }, insignia(i, 88), h('div', null, h('h2', null, i.nome),
        h('p', { class: i.ganhou ? 'insignia-ganhou' : 'insignia-falta' }, i.ganhou ? '✓ Você ganhou esta insígnia.' : 'Ainda falta.'))),
      h('p', null, i.como),
      mandamentoDe(i.id) ? (([n, titulo, , citacao, , ids]) => h('div', { class: 'insignia-mandamento' }, h('b', null, 'Mandamento ' + n + ' · ' + titulo), citacao ? h('p', null, citacao) : null,
        h('small', null, (ids.length > 1 ? 'Este mandamento pede as 7 insígnias das redes. ' : '') + 'As insígnias dos 8 mandamentos são obrigatórias para se tornar Mestre dos Dados.')))(mandamentoDe(i.id)) : null,
      i.frase ? h('blockquote', { class: 'insignia-frase' }, '«' + i.frase + '»', h('small', null, 'mensagem do Cogno')) : null,
      ...passos,
      h('div', { class: 'acoes' }, h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Fechar'))));
    dlg.showModal();
  }
  const ESTRELA = 'M12 2l3 6.5 7 .9-5.1 4.8 1.3 7L12 17.8 5.8 21.2l1.3-7L2 9.4l7-.9z';

  // O «SU» de Sudoers (a marca do logo do site) dentro da insignia do titulo mais alto (Mestre dos Dados), no verde das outras
  // (apagado quando bloqueada), 25% menor que o quadro do icone e centrado nele.
  const MARCA_SU = '<path d="M10.5 7C9.8 5.8 8.5 5 6.8 5 4.7 5 3.2 6.1 3.2 7.8c0 3.6 7.6 2.4 7.6 6.4 0 1.8-1.6 3.1-3.9 3.1-1.9 0-3.3-.8-4-2.2"/><path d="M13.5 5v8.5a4.5 4.5 0 0 0 9 0V5"/>';

  function svgInsignia(id, ganhou) {
    const c = ganhou ? '#3DFF8F' : '#3a4d41';
    const ic = ICONE_INSIGNIA[id] || '';
    const corpo = id === 'mestre_dados'
      ? '<g fill="none" stroke="' + c + '" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" transform="translate(3 3) scale(.75)">' + MARCA_SU + '</g>'
      : ic.startsWith('E')
      ? '<g fill="' + c + '">' + ic.slice(1).split(';').map((p) => { const [x, y, k] = p.split(','); return '<path transform="translate(' + x + ' ' + y + ') scale(' + k + ') translate(-12 -12)" d="' + ESTRELA + '"/>'; }).join('') + '</g>'
      : '<g fill="none" stroke="' + c + '" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' + ic + '</g>';
    let s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M50 3 L92 27 V73 L50 97 L8 73 V27 Z" fill="' + (ganhou ? '#0b2a18' : '#0a120d') + '" stroke="' + (ganhou ? '#3DFF8F' : '#2a3d31') + '" stroke-width="3"' + (ganhou ? '' : ' stroke-dasharray="6 5"') + '/>';
    s += '<g transform="translate(26 26) scale(2)">' + corpo + '</g>';
    if (!ganhou) s += '<g transform="translate(66 64)"><rect x="0" y="8" width="20" height="15" rx="3" fill="#1a2620" stroke="#4b5d52" stroke-width="1.5"/><path d="M4 8V5a6 6 0 0 1 12 0v3" fill="none" stroke="#4b5d52" stroke-width="1.8"/></g>';
    return s + '</svg>';
  }

  function insignia(i, tam) {
    const el = svgDe(svgInsignia(i.id, i.ganhou), 'insignia-icone', tam);
    el.setAttribute('height', tam);
    return el;
  }

  /** O cartao de Guardiao, 1200x630, para baixar e postar. */
  async function baixarCartao(r) {
    const W_ = 1200, H_ = 630;
    const cv = h('canvas', { width: W_, height: H_ });
    const g = cv.getContext('2d');
    const fundo = g.createRadialGradient(260, 250, 0, 260, 250, 900);
    fundo.addColorStop(0, '#0d3320'); fundo.addColorStop(0.55, '#04100a'); fundo.addColorStop(1, '#020A05');
    g.fillStyle = fundo; g.fillRect(0, 0, W_, H_);
    g.strokeStyle = '#2a6e48'; g.lineWidth = 3; g.strokeRect(1.5, 1.5, W_ - 3, H_ - 3);
    const img = (texto) => new Promise((ok, falha) => { const i = new Image(); i.onload = () => ok(i); i.onerror = falha; i.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(texto); });
    const d = dadosBrasao(r.aluno, r.nivel_brasao);
    g.drawImage(await img(svgTexto(d.cor, d.emblema, d.nivel, d.ini)), 70, 115, 300, 368);
    const mono = 'ui-monospace, "DejaVu Sans Mono", monospace', sans = 'system-ui, "DejaVu Sans", sans-serif';
    g.fillStyle = '#3DFF8F'; g.font = '20px ' + mono; g.textAlign = 'right'; g.fillText('LIGA SUDOERS', W_ - 40, 50);
    g.textAlign = 'left';
    g.fillStyle = '#E8FFF0'; g.font = 'bold 52px ' + mono; g.fillText(r.aluno.nome, 420, 220, W_ - 460);
    g.fillStyle = d.cor; g.font = '24px ' + sans; g.fillText(postoDe(r) + ' · ' + BRASAO.niveis[nivelDe(r)], 420, 262);
    const ganhas = r.insignias.filter((i) => i.ganhou);
    [[fmt(r.total), 'tokens de conhecimento'], [String(ganhas.length), 'insígnias']].forEach(([v, t], k) => {
      g.fillStyle = '#FFE14D'; g.font = 'bold 34px ' + mono; g.fillText(v, 420 + k * 220, 330);
      g.fillStyle = '#9cc7ad'; g.font = '20px ' + sans; g.fillText(t, 420 + k * 220, 360);
    });
    let x = 420;
    for (const i of ganhas.slice(0, 9)) { g.drawImage(await img(svgInsignia(i.id, true)), x, 395, 64, 64); x += 72; }
    g.fillStyle = '#78AA8C'; g.font = '18px ' + mono; g.textAlign = 'right';
    g.fillText('entre na Liga com o meu código: ' + (r.missoes.codigo || ''), W_ - 40, H_ - 30);
    const a = h('a', { href: cv.toDataURL('image/png'), download: 'cartao-guardiao.png' });
    document.body.append(a); a.click(); a.remove();
  }

  /** Na pagina da Liga: o brasao, a troca, o cartao e as insignias. */
  function secaoBrasao() {
    const r = W.resumo;
    if (!r || !r.aluno) return null;
    const grande = h('div', { class: 'brasao-grande' }, brasao(r.aluno, r.nivel_brasao, 150));
    const troca = h('div', { class: 'brasao-troca', hidden: true });
    let escolhido = r.aluno.brasao;
    const abrirTroca = () => {
      troca.hidden = !troca.hidden;
      if (troca.hidden) return;
      troca.replaceChildren(escolhaBrasao(r.aluno.brasao, (e) => { escolhido = Object.assign({}, e); }, () => r.aluno.nome),
        h('div', { class: 'acoes' }, h('button', { class: 'botao', type: 'button', onclick: async () => {
          try {
            const x = await api('POST', 'trabalho/brasao', { brasao: escolhido });
            r.aluno = x.aluno; E.inicio.aluno = x.aluno;
            recado('Brasão trocado.');
            pintarMoedas(); renderLiga();
          } catch (e) { recado(e.message, true); }
        } }, 'Salvar o brasão'), h('button', { class: 'botao-2', type: 'button', onclick: () => { troca.hidden = true; } }, 'Cancelar')));
    };
    const ganhas = r.insignias.filter((i) => i.ganhou).length;
    return h('section', { class: 'secao-brasao' },
      h('div', { class: 'brasao-cabeca' }, grande,
        h('div', { class: 'cresce' }, h('p', { class: 'sobre' }, 'Seu brasão'), h('h2', { class: 'liga-h2' }, r.aluno.nome),
          h('p', null, postoDe(r) + ' · ' + BRASAO.niveis[nivelDe(r)] + ' · ' + ganhas + ' de ' + r.insignias.length + ' insígnias' +
            (r.resiliencia ? ' · ' + r.resiliencia + ' pontos de resiliência' : '') + '.'),
          h('p', { class: 'brasao-explica' }, 'O brasão é a sua marca na Liga Sudoers. Ele aparece no topo da tela, no cartão que você baixa para postar e vai junto na chave de entrega, para o Cogno saber quem é você. Não vale tokens nem nota: mostra quem você é e até onde já chegou.'),
          h('div', { class: 'acoes' }, h('button', { class: 'botao-2', type: 'button', onclick: abrirTroca }, 'Trocar o brasão'),
            h('button', { class: 'botao-2', type: 'button', onclick: () => baixarCartao(r).catch(() => recado('Não consegui gerar o cartão neste navegador.', true)) }, 'Baixar meu cartão')))),
      troca,
      h('h3', { class: 'brasao-h3' }, 'Insígnias'),
      h('p', null, 'As insígnias mostram a sua resiliência: errar, voltar e não largar o problema. ', h('b', null, 'Clique numa insígnia'), ' para ver a tarefa que a conquista. As apagadas, com cadeado, ainda faltam; as que você ganha aparecem no seu cartão.'),
      gruposInsignias(r),
      h('div', { class: 'colar-brasao' }, h('b', null, 'Recebeu um código BRASAO- do Cogno?'), h('small', null, ' Copie a resposta inteira e cole aqui.'), caixaBrasao()),
      h('h3', { class: 'brasao-h3' }, 'Como o brasão cresce'),
      h('p', null, 'O emblema e a cor você escolhe e troca quando quiser. A borda é conquistada: muda quando você fecha um nível e cola o crédito do Cogno, em qualquer disciplina. Resolveu os 3 chamados do Júnior e colou o crédito? A borda dupla aparece.'),
      h('ol', { class: 'brasao-niveis' }, BRASAO.niveis.map((nome, i) => h('li', { class: i === r.nivel_brasao ? 'atual' : i > r.nivel_brasao ? 'falta' : 'feito' },
        brasao(r.aluno, i, 56), h('b', null, nome), h('small', null, ['o escudo', 'borda dupla', 'três estrelas', 'louros e coroa'][i] + (i === r.nivel_brasao ? ' · você está aqui' : ''))))));
  }

  // ------------------------------------------------------------ a liga
  const SAGA = {
    canal: 'https://www.youtube.com/@TalkSudoers',   // a inscricao e aqui; o comentario com o # vale nos dois canais (este e @aquinovale)
    // A Guerra dos Dados: jogos de airsoft que contam a historia da Liga. [missao, titulo, video]
    guerra: [
      ['ep0', 'Episódio 00 · A Jornada Sudoers começou', 'jGAaCVwtJ60'],
      ['ep1', 'Episódio 01 · A busca pelo novo Mestre dos Dados', 'qPfhfPeDjEk'],
      ['ep2', 'Episódio 02 · O Desafio para se tornar Mestre dos Dados', 'PDId5bGoqTg'],
    ],
    bit: ['bit1', 'Capítulo 01', 'VRCMEM_8PVQ'],
    // A Historia do Bit: a historia do dado, da tabua de argila a IA. [missao, titulo, video ou null, Medium]
    // Assistir conta hbN; ler conta hlN.
    historia: [
      ['hb1', 'Capítulo 01 — A Energia da Informação e o Alvorecer da Linguagem', 'mLJqlp5fVeM', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-1-a-energia-da-informa%C3%A7%C3%A3o-e-o-alvorecer-da-linguagem-7da25ad2c771'],
      ['hb2', 'Capítulo 02 — As Rotas do Comércio e os Protocolos da Conexão', 'GS_rhAobD1E', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-2-as-rotas-do-com%C3%A9rcio-e-os-protocolos-da-conex%C3%A3o-5638d79707ac'],
      ['hb3', 'Capítulo 03 — O Grão, o Dado e a Máquina: a nova cadeia produtiva digital', 'G5k9r8bG_yQ', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-3-o-gr%C3%A3o-o-dado-e-a-m%C3%A1quina-a-nova-cadeia-produtiva-digital-8bac3aab6705'],
      ['hb4', 'Capítulo 04 — A Forma do Conhecimento: da Tábua de Argila ao Data Vault', 'N4nfVag-UWY', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-4-a-forma-do-conhecimento-da-t%C3%A1bua-de-argila-ao-data-vault-7ab29ea18c50'],
      ['hb5', 'Capítulo 05 — A Indústria da Transformação: do Petróleo ao SQL', 'LEXKfVSdZ2c', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-05-a-ind%C3%BAstria-da-transforma%C3%A7%C3%A3o-do-petr%C3%B3leo-ao-sql-fce91374c7b0'],
      ['hb6', 'Capítulo 06 — A Era da Análise: quando os dados se tornaram território', 'IIWcsmJIFgw', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-06-a-era-da-an%C3%A1lise-quando-os-dados-se-tornaram-territ%C3%B3rio-30b7c5f8585e'],
      ['hb7', 'Capítulo 07 — A Era da Previsão: quando os dados aprenderam a antecipar', 'jgKQvyZ1Lco', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-07-a-era-da-previs%C3%A3o-quando-os-dados-aprenderam-a-antecipar-419e235acc4f'],
      ['hb8', 'Capítulo 08 — A Era da Inteligência: quando os sistemas começaram a decidir', 'ocJKaszdTgA', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-08-a-era-da-intelig%C3%AAncia-quando-os-sistemas-come%C3%A7aram-a-decidir-2d597759678c'],
      ['hb9', 'Capítulo 09 — A Era dos Agentes: quando a inteligência aprendeu a agir', null, 'https://medium.com/@aquino.vale/cap%C3%ADtulo-09-a-era-dos-agentes-quando-a-intelig%C3%AAncia-aprendeu-a-agir-57b36771e457'],
      ['hb10', 'Capítulo 10 — A Inteligência Distribuída: quando a civilização aprendeu a pensar', null, 'https://medium.com/@aquino.vale/cap%C3%ADtulo-10-a-intelig%C3%AAncia-distribu%C3%ADda-quando-a-civiliza%C3%A7%C3%A3o-aprendeu-a-pensar-172bf7d74f24'],
      ['hb11', 'Capítulo 11 — A Célula Inteligente: quando as máquinas aprenderam a evoluir', null, 'https://medium.com/@aquino.vale/cap%C3%ADtulo-11-a-c%C3%A9lula-inteligente-quando-as-m%C3%A1quinas-aprenderam-a-evoluir-7c64a1560619'],
    ],
    // O Despertar do Bit, em texto. [missao, titulo, Medium]
    capitulos: [
      ['ler1', 'Capítulo 1: A Última Camada', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-1-a-%C3%BAltima-camada-5a15c8c3da73'],
      ['ler2', 'O Pergaminho Sagrado dos Dados', 'https://medium.com/@aquino.vale/o-pergaminho-sagrado-dos-dados-83563788bb55'],
      ['ler3', 'Capítulo 2: As Camadas Esquecidas', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-2-as-camadas-esquecidas-8d3a2ff38174'],
      ['ler4', 'Capítulo 3: O Despertar Abaixo dos Ecos', 'https://medium.com/@aquino.vale/cap%C3%ADtulo-3-o-despertar-abaixo-dos-ecos-edc667d8541c'],
      ['ler5', 'Capítulo 4: A Extração da Verdade', 'https://medium.com/@aquino.vale/o-despertar-do-bit-cap%C3%ADtulo-4-a-extra%C3%A7%C3%A3o-da-verdade-686e701a7f0e'],
    ],
  };
  // As redes da Liga: cada uma vale uma insignia, que o Cogno entrega depois de conferir o comentario com o # do aluno.
  // o grupo da Liga no WhatsApp: por onde o aluno entra
  const GRUPO_WHATSAPP = 'https://chat.whatsapp.com/H4YLXAEe17L5ZasNJ1jmXf';
  // o chat do Cogno e esse grupo: e la que o aluno entrega a chave (que tambem vale no privado); os codigos de abertura chegam no privado
  const chatCogno = () => h('a', { class: 'chat-cogno', href: GRUPO_WHATSAPP, target: '_blank', rel: 'noopener' }, 'chat do Cogno');
  const grupoLiga = () => h('a', { class: 'chat-cogno', href: GRUPO_WHATSAPP, target: '_blank', rel: 'noopener' }, 'grupo da Liga');
  const comChat = (texto) => String(texto).split('chat do Cogno').flatMap((p, i) => (i ? [chatCogno(), p] : [p]));
  const linkWhatsapp = (classe, texto) => h('a', { class: classe, href: GRUPO_WHATSAPP, target: '_blank', rel: 'noopener', style: 'text-decoration:none' }, texto);
  const REDES = {
    youtube: { url: SAGA.canal, tarefa: 'comente num episódio' },
    medium: { url: 'https://medium.com/@aquino.vale', tarefa: 'comente num capítulo' },
    linkedin: { url: 'https://www.linkedin.com/company/sudoers-ai/', school: 'https://www.linkedin.com/company/sudoers-school/', tarefa: 'comente num post',
      envio: 'o link do seu comentário (nos três pontinhos dele, toque em «Copiar link do comentário»)' },
    x: { url: 'https://x.com/sudoers_ai', tarefa: 'responda a um post' },
    facebook: { url: 'https://www.facebook.com/profile.php?id=61598304747876', school: 'https://www.facebook.com/profile.php?id=61597852487599', tarefa: 'comente num post' },
    instagram: { url: 'https://www.instagram.com/sudoers_ai/', school: 'https://www.instagram.com/sudoers_school/', tarefa: 'comente num post' },
    tiktok: { url: 'https://www.tiktok.com/@sudoers_ai', tarefa: 'comente num vídeo' },
    // no GitHub nao ha comentario: o # vai na bio do perfil, e o Cogno confere a estrela e a bio
    github: { url: 'https://github.com/sudoers-ai', tarefa: 'dê uma ⭐ no jornada_app',
      passo: 'Siga a Liga, dê uma ⭐ no jornada_app e ponha o seu # de herói na bio do seu perfil', envio: 'o link do seu perfil no GitHub' },
  };
  const veja = (id) => 'https://www.youtube.com/watch?v=' + id;
  const fora = (href, texto, aoAbrir) => h('a', { class: 'externo', href, target: '_blank', rel: 'noopener noreferrer', onclick: aoAbrir }, texto);
  const feita = (m) => !!(W.missoes && W.missoes.feitas.includes(m));
  const SITE_LIGA = 'https://a-liga-sudoers-herois-do-6y167n9.gamma.site/';
  const SITE_JORNADA = 'https://sudoers-ai.github.io/';
  // onde o certificado de aluno é feito: vai ao lado de quem manda colá-lo (Primeiros passos)
  const linkEntrar = () => fora(SITE_JORNADA + '#/entrar', SITE_JORNADA + '#/entrar');
  const semCertificado = () => ['Ainda não tem o certificado? Faça o cadastro em Entrar na Liga (', linkEntrar(), ').'];
  const comEntrar = (texto) => String(texto).split(SITE_JORNADA + '#/entrar').flatMap((p, i) => (i ? [linkEntrar(), p] : [p]));
  // como chega o código de abertura de Primeiros passos: a mesma frase onde se manda colar o certificado
  const COMO_CHEGA = 'O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta.';

  // o convite do grupo vem só com o certificado de entrada: os de conclusão, que abrem os outros cursos, não trazem convite
  const CONVITE_ENTRADA = ' Junto com o código vem o convite do seu grupo ou o aviso de que você entrou na lista de espera. O convite é só para você: não repasse.';

  // A regra «um curso por vez»: o certificado de conclusão de um curso abre o seguinte. Os outros ainda não abrem.
  // É a mesma ordem de ORDEM_CURSOS, em trabalho.py (os testes conferem).
  const CURSO_ANTERIOR = {
    jornada_primeiros_passos: '',
    jornada_sql_do_zero: 'Primeiros Passos',
    jornada_python_do_zero: 'SQL do zero',
    jornada_linux_do_zero: 'Python do zero',
  };
  const NAO_ABRE = 'Este curso ainda não abre nesta fase da Liga. Comece por Primeiros Passos, SQL do zero, Python do zero e Linux do zero, nesta ordem.';
  const linkCertificados = () => h('a', { href: '#/liga/certificados',
    onclick: () => { const dlg = $('j-dialogo'); if (dlg && dlg.open) dlg.close(); } }, 'Certificados');   // na apresentação, o diálogo cobriria a página
  /** Como abrir um curso que não é o Primeiros passos (esse abre com o certificado de aluno). */
  const comoAbre = (id) => (CURSO_ANTERIOR[id]
    ? ['Este curso abre com o certificado de conclusão de ', h('b', null, CURSO_ANTERIOR[id]), '. Em ', linkCertificados(), ', clique em Copiar token e cole no ', grupoLiga(), ' ou no privado do Cogno. ' + COMO_CHEGA + (disciplina(id) && disciplina(id).instalada ? ' Depois cole o código em Meu trabalho.' : ' Depois instale o curso e cole o código no Meu trabalho dele.')]
    : [NAO_ABRE]);

  /** Os Mandamentos do Guardiao, do site da Liga (la estao as historias inteiras).
   *  Cada um pede uma insignia, e as dos 8 sao obrigatorias para se tornar Mestre dos Dados.
   *  O primeiro e selado: um segredo, sem texto nem tarefa; so o Cogno entrega (insignia 18).
   *  [numero, titulo, subtitulo, citacao, licao, insignias que o cumprem, todas (no 4, as 7 das redes)] */
  const MANDAMENTOS = [
    [1, '🔒 Selado', '', '', 'O primeiro mandamento é um segredo: a visão final da jornada. Cada Aspirante precisa descobri-lo por si próprio.', ['segredo']],
    [2, 'Eu posso', '', '«Quando a muralha se ergueu, o Guardião não fugiu. Ele firmou os pés no chão e disse: Eu posso.»',
      'O mandamento da decisão. O pior inimigo é o de dentro, o que sussurra «você não consegue». Eu posso não é arrogância: é coragem com propósito.', ['sozinho']],
    [3, 'Eu consigo', '', '«Ninguém queria descer ao pântano. Mas ele foi. E quando voltou, os dados brilhavam como ouro.»',
      'Não é sobre facilidade, é sobre entrega. O Guardião entra onde ninguém entra, porque um dado esquecido pode decidir um crédito, um diagnóstico, um futuro.', ['maratona']],
    [4, 'Sempre revelar nossos ensinamentos', '', '«O Guardião que guardou, isolou-se. O Guardião que compartilhou, multiplicou-se.»',
      'Compartilhar não é perder, é multiplicar. Nada ameaça mais a desinformação do que a educação verdadeira.', ['youtube', 'medium', 'linkedin', 'x', 'facebook', 'instagram', 'tiktok']],
    [5, 'Ter honra e dignidade', '', '«Nem todos são Guardiões. Mas quem o é carrega a verdade na alma e a postura na presença.»',
      'A postura fala antes do código: corrigir com firmeza, sem humilhar. O Guardião é uma ponte, não um pedestal.', ['decisao']],
    [6, 'Paz na mente, serenidade no espírito', '', '«Enquanto a torre ruía e os logs gritavam, ele apenas respirava.»',
      'A mente confusa não limpa dado algum. O Pai da Mentira age no barulho; o Guardião responde com calma, mesmo com o prazo estourado.', ['recuperacao']],
    [7, 'Treinar sem perguntas', 'praticar antes de ter todas as respostas', '«Quem treina sem perguntas, um dia responde sem hesitar.»',
      'Não é calar a mente crítica: é praticar mesmo sem entender tudo ainda. O entendimento vem da repetição.', ['constancia']],
    [8, 'Ser firme como a rocha, flexível como a água', '', '«O Guardião não se quebra. Ele molda. Ele resiste. E flui.»',
      'Firme nos princípios, flexível na prática: não quebra no erro, ajusta; não desmorona no feedback, aprende. Nem sempre vence o mais rápido; vence o mais constante.', ['segunda']],
  ];
  /** As insignias que so aparecem na lista quando chegam: o mandamento mostra apagadas, com a tarefa. */
  const INSIGNIA_FALTA = {
    segredo: { id: 'segredo', nome: 'Segredo', como: 'A visão final da jornada. Ninguém conta como se conquista: cada Aspirante descobre por si próprio.', grupo: 'resiliencia' },
    recrutador: { id: 'recrutador', nome: 'Recrutador', como: 'Um colega que você indicou entregou a primeira chave.', grupo: 'resiliencia', ganhou: false },
    segunda: { id: 'segunda', nome: 'Segunda chance', como: 'Acertou a pergunta do Cogno na segunda tentativa.', grupo: 'resiliencia' },
    decisao: { id: 'decisao', nome: 'Honra e dignidade', como: 'Rara por natureza: professores de duas disciplinas diferentes, ou mais, indicaram você por uma apresentação ou um boletim.', grupo: 'professor' },
  };
  const NOME_MANDAMENTO = { sozinho: 'Por conta própria', maratona: 'Maratona', recuperacao: 'Recuperação', constancia: 'Constância',
    youtube: 'YouTube', medium: 'Medium', linkedin: 'LinkedIn', x: 'X', facebook: 'Facebook', instagram: 'Instagram', tiktok: 'TikTok', github: 'GitHub' };
  const mandamentoDe = (id) => MANDAMENTOS.find((m) => m[5].includes(id));
  const ganhouInsignia = (id) => !!(W.resumo && W.resumo.insignias && W.resumo.insignias.some((i) => i.id === id && i.ganhou));
  const cumprido = (m) => m[5].every(ganhouInsignia);

  /** Na pagina da Liga: os mandamentos, cada um com a insignia que o cumpre, e o caminho ate Mestre dos Dados. */
  function secaoMandamentos() {
    const aluno = !!(W.resumo && W.resumo.aluno);
    const lista = (W.resumo && W.resumo.insignias) || [];
    const chip = (id) => {
      const i = lista.find((x) => x.id === id) || Object.assign({ ganhou: false }, INSIGNIA_FALTA[id] || { id, nome: NOME_MANDAMENTO[id] || id, como: '' });
      const corpo = [insignia({ id: i.id, ganhou: i.ganhou }, 26), h('span', null, i.nome)];
      return aluno ? h('button', { class: 'chip-insignia' + (i.ganhou ? ' ganhou' : ''), type: 'button', onclick: () => abrirInsignia(i) }, ...corpo)
        : h('span', { class: 'chip-insignia' }, ...corpo);
    };
    const feitos = MANDAMENTOS.filter(cumprido).length;
    return h('section', { class: 'secao-mandamentos' },
      h('div', { class: 'missoes-topo' }, h('h2', { class: 'liga-h2' }, 'Os Mandamentos do Guardião'),
        aluno ? h('span', { class: 'mestre-progresso' }, 'Rumo a Mestre dos Dados: ' + feitos + ' de ' + MANDAMENTOS.length) : null),
      h('p', null, 'No capítulo 3 de O Despertar do Bit, Sudoers proclama os 8 mandamentos do Mestre dos Dados. Cada um guarda uma história e pede uma insígnia. ',
        h('b', null, 'As insígnias dos 8 mandamentos abaixo são obrigatórias para se tornar Mestre dos Dados.')),
      h('ol', { class: 'liga-mandamentos' }, MANDAMENTOS.map((m) => {
        const [n, titulo, sub, citacao, licao, ids] = m;
        const ok = aluno && cumprido(m);
        const parcial = aluno && ids.length > 1 && !ok ? ' · ' + ids.filter(ganhouInsignia).length + ' de ' + ids.length + ' redes' : '';
        return h('li', { class: [ok ? 'cumprido' : '', n === 1 ? 'selado' : ''].join(' ').trim() },
          h('span', { class: 'mandamento-num' }, 'Mandamento ' + n + (ok ? ' · ✓ cumprido' : parcial)),
          h('b', null, titulo), sub ? h('small', { class: 'sub' }, sub) : null,
          citacao ? h('blockquote', null, citacao) : null, h('p', null, licao),
          n === 1 ? h('div', { class: 'mandamento-complemento' },
            h('p', null, h('b', null, 'O complemento não é segredo: '), 'cuidar de quem vem depois. Ajudar a Liga a evoluir é cumprir esse complemento.'),
            h('button', { class: 'botao-2', type: 'button', onclick: () => abrirSalaLiga('evoluir') }, 'Ajudar a Liga a evoluir ▶')) : null,
          h('div', { class: 'mandamento-insignias' }, ids.map(chip)));
      })),
      h('p', { class: 'noar-nota' }, 'As histórias completas dos mandamentos estão no ', fora(SITE_LIGA, 'site da Liga Sudoers'), '.'));
  }

  async function carregarMissoes() {
    try {
      const r = await pedirResumo();
      W.missoes = r.missoes;
      if (r.aluno) { W.resumo = r; pintarMoedas(); }
    } catch { /* sem pontos, a tela segue */ }
    const t = $('j-transmissao');
    if (t && E.rota && E.rota.tela === 'inicio' && !t.querySelector('iframe')) t.replaceWith(chamadaLiga());
    pintarPontos();
  }
  function pintarPontos() {
    const m = W.missoes;
    document.querySelectorAll('.pontos-total').forEach((el) => {
      el.textContent = m ? '⭐ ' + m.pontos + ' de ' + m.maximo + ' pontos de herói' : '⭐ pontos de herói';
    });
    document.querySelectorAll('[data-missao]').forEach((el) => el.classList.toggle('feita', feita(el.dataset.missao)));
    document.querySelectorAll('.toca-medidor').forEach((el) => el.atualizar && el.atualizar());
    const hud = $('j-liga-hud');
    if (hud) hud.replaceWith(hudLiga());
    const hist = SAGA.historia.flatMap(([m, t, id]) => (id ? [m] : []).concat('hl' + m.slice(2)));
    document.querySelectorAll('.grupo-progresso').forEach((el) => { el.textContent = ' · ' + hist.filter(feita).length + ' de ' + hist.length + ' missões'; });
  }
  async function cumprir(m) {
    if (feita(m) || SITE) return;
    try {
      const r = await api('POST', 'trabalho/missao', { m });
      W.missoes = r;
      if (r.ganhou) recado('Missão cumprida! +⭐ ' + r.ganhou + '. Você tem ⭐ ' + r.pontos + ' pontos de herói.');
    } catch (e) { recado(e.message, true); }
    pintarPontos();
  }

  /** Um episodio da saga, tocando ali mesmo. So carrega o YouTube quando o aluno clica. */
  function episodio(serie, [m, titulo, id]) {
    const caixa = h('div', { class: 'episodio', 'data-missao': m });
    caixa.append(h('button', { class: 'episodio-capa', type: 'button', onclick: () => {
      caixa.replaceChildren(h('iframe', { src: urlDoPlayer({ id }), title: titulo,
        allow: 'autoplay; encrypted-media; picture-in-picture; fullscreen', referrerpolicy: 'strict-origin-when-cross-origin' }));
      cumprir(m);
    } }, h('span', { class: 'episodio-play', 'aria-hidden': 'true' }, '▶'), h('span', null, h('small', null, serie), h('b', null, titulo))));
    return caixa;
  }

  /** O jeito antigo de copiar, que funciona em navegadores dentro de outros aplicativos (WhatsApp, Instagram),
      onde navigator.clipboard falta ou é negado. Precisa rodar dentro do toque, sem esperar nada antes. */
  function copiarDoJeitoAntigo(texto) {
    const antes = document.activeElement;
    const t = h('textarea', { readonly: true, 'aria-hidden': 'true', tabindex: '-1', style: 'position:fixed;top:0;left:0;opacity:0;font-size:16px' });
    t.value = texto;
    // com um diálogo aberto, o que está fora dele não recebe foco (e no Safari o botão tocado não fica com o foco)
    ([...document.querySelectorAll('dialog[open]')].pop() || document.body).append(t);
    let ok = false;
    try { t.focus({ preventScroll: true }); t.select(); t.setSelectionRange(0, texto.length); ok = document.activeElement === t && document.execCommand('copy'); } catch { /* sem o comando */ }
    t.remove();
    if (antes && antes.focus) antes.focus({ preventScroll: true });
    return ok;
  }

  /** Copia o texto; devolve se deu certo. Alguns navegadores nem respondem ao pedido: não espera mais de 1,5 s (0,3 s se o jeito antigo já copiou). */
  async function copiarTexto(texto) {
    const antigo = copiarDoJeitoAntigo(texto);
    try {
      await Promise.race([navigator.clipboard.writeText(texto), new Promise((_, nao) => setTimeout(() => nao(new Error('sem resposta')), antigo ? 300 : 1500))]);
      return true;
    } catch { return antigo; }
  }

  /** Quando o navegador não deixa copiar: o texto inteiro, já selecionado, para a pessoa copiar com o dedo. */
  function copiarNaMao(texto) {
    document.querySelectorAll('.copiar-na-mao').forEach((d) => d.remove());   // dois toques, uma janela só
    const caixa = h('textarea', { class: 'chave', readonly: true, rows: '6', 'aria-label': 'Texto para copiar', spellcheck: 'false' });
    caixa.value = texto;
    const marcar = () => { caixa.focus(); caixa.select(); caixa.setSelectionRange(0, texto.length); };
    const dlg = h('dialog', { class: 'dialogo copiar-na-mao', 'aria-label': 'Copie o texto' },
      h('h2', null, 'Copie o texto'),
      h('p', null, 'Este navegador não deixou copiar sozinho. Toque e segure no texto abaixo e escolha Copiar. No computador, use Ctrl+C (no Mac, Cmd+C).'),
      caixa,
      h('div', { class: 'acoes' },
        h('button', { class: 'botao', type: 'button', onclick: marcar }, 'Selecionar tudo'),
        h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Fechar')));
    dlg.addEventListener('close', () => dlg.remove());
    document.body.append(dlg);
    dlg.showModal();
    marcar();
  }

  async function copiarParaColar(texto, aviso) {
    if (await copiarTexto(texto)) { recado(aviso); return true; }
    copiarNaMao(texto);
    return false;
  }

  /** As missoes da Liga. Assistir o app ve; o resto o Cogno confere no chat, cada uma do seu jeito. */
  function missoesDaLiga() {
    // no site, W.missoes e a vitrine do Mestre: o codigo dele nunca aparece como "seu". Vale o do cadastro feito neste navegador
    const cod = SITE ? (alunoSite() || {}).heroi : W.missoes && W.missoes.codigo;
    const pts = { ler1: 20, ler2: 20, ler3: 20, ler4: 20, ler5: 20, inscrever: 30, comentar: 30, compartilhar: 30 };
    const linha = (m, texto, como, acao) => h('li', { 'data-missao': m }, h('span', { class: 'missao-check', 'aria-hidden': 'true' }),
      h('span', { class: 'cresce' }, h('span', { class: 'missao-titulo' }, texto), h('small', { class: 'missao-como' }, ...[].concat(como))),
      h('span', { class: 'missao-pontos' }, '+⭐ ' + (pts[m] || 10)), acao);
    // abrir o link libera o "feito": o app nao enxerga o YouTube nem o Medium
    const comLink = (m, href, rotulo, feito) => {
      const ok = h('button', { class: 'botao-2', type: 'button', disabled: '', onclick: () => cumprir(m) }, feito);
      return h('span', { class: 'missao-acoes' }, fora(href, rotulo, () => ok.removeAttribute('disabled')), ok);
    };
    const chip = h('code', { class: 'chip-heroi' }, cod || 'LIGA-……');
    const convite = 'A Liga Sudoers está formando novos heróis de dados. Assista a A Guerra dos Dados: ' + veja(SAGA.guerra[0][2]) +
      (cod ? ' . No cadastro do app Jornada, use o meu código de herói: ' + cod : '');
    const semCodigo = 'Entre na Liga (Os escolhidos) para ter o seu código de herói.';
    return h('div', { class: 'missoes-caixa' },
      cod ? h('div', { class: 'codigo-heroi' }, h('span', null, 'Seu código de herói'), h('code', null, cod),
        h('button', { class: 'botao-2', type: 'button', onclick: () => copiarParaColar(cod, 'Código copiado.') }, 'Copiar'),
        h('small', null, 'É ele que vai no seu comentário, e é ele que o colega que você indicar digita no cadastro.'))
        : h('p', { class: 'noar-nota' }, semCodigo + ' É ele que vai no comentário e no cadastro de quem você indicar.'),
      h('ul', { class: 'missoes' },
        SAGA.guerra.concat([SAGA.bit]).map(([m, t, id]) => linha(m, 'Assista: ' + (m === 'bit1' ? 'O Despertar do Bit, ' : '') + t,
          'Conta sozinho quando você dá o play.',
          h('button', { class: 'botao-2', type: 'button', onclick: () => { tocar({ id, titulo: t }); cumprir(m); } }, '▶ Assistir'))),
        SAGA.capitulos.map(([m, t, u]) => linha(m, 'Leia: ' + t, 'Abra no Medium e marque quando terminar.', comLink(m, u, 'Abrir no Medium', '✓ Li'))),
        linha('inscrever', 'Inscreva-se no canal da Liga no YouTube', 'Inscreva-se no Talk Sudoers e marque aqui. Se você já se inscreveu no canal anterior, vale: é só marcar.',
          comLink('inscrever', SAGA.canal + '?sub_confirmation=1', 'Abrir o canal', '✓ Inscrito')),
        linha('curtir', 'Curta o Episódio 00', 'Curta o vídeo e marque aqui.',
          comLink('curtir', veja(SAGA.guerra[0][2]), 'Abrir o vídeo', '✓ Curti')),
        linha('comentar', 'Comente no Episódio 01: a que nível você quer chegar?',
          cod ? ['Escreva ', chip, ' no comentário e marque aqui.'] : semCodigo,
          comLink('comentar', veja(SAGA.guerra[1][2]), 'Abrir o vídeo', '✓ Comentei')),
        linha('compartilhar', 'Indique um colega', 'No app, ele digita o seu código no cadastro. A missão conta quando você copia o convite.',
          h('button', { class: 'botao-2', type: 'button', onclick: async () => { if (await copiarParaColar(convite, 'Convite copiado. Cole para um colega.')) cumprir('compartilhar'); } }, 'Copiar convite'))),
      h('details', { class: 'missoes-grupo' },
        h('summary', null, h('b', null, 'A História do Bit'), h('small', { class: 'grupo-progresso' })),
        h('ul', { class: 'missoes' }, SAGA.historia.flatMap(([m, t, id, u]) => [
          id ? linha(m, 'Assista: ' + t, 'Conta sozinho quando você dá o play.',
            h('button', { class: 'botao-2', type: 'button', onclick: () => { tocar({ id, titulo: t }); cumprir(m); } }, '▶ Assistir')) : null,
          linha('hl' + m.slice(2), 'Leia: ' + t, 'Abra no Medium e marque quando terminar.', comLink('hl' + m.slice(2), u, 'Abrir no Medium', '✓ Li'))].filter(Boolean)))));
  }

  /** A identidade do aluno na Liga, logo na tela inicial: o brasao com o numero do Guardiao, o nome e o posto. */
  function carteiraGuardiao() {
    if (!ehAluno()) {
      return h('div', { class: 'carteira vazia' },
        h('div', { class: 'carteira-escudo' }, svgDe(svgTexto('#4b5d52', '', 0, '?'), 'brasao', 86)),
        h('div', { class: 'cresce' }, h('small', null, 'Carteira de Aspirante'), h('b', null, 'Sem identidade ainda'),
          h('span', null, 'Entre na Liga para receber o seu brasão e o seu número de Aspirante. '),
          h('button', { class: 'botao-leve', type: 'button', onclick: () => entrarNaLiga(() => navegar()) }, 'Entrar na Liga ▶')));
    }
    const al = E.inicio.aluno;
    const r = W.resumo;
    const nivel = r ? r.nivel_brasao : 0;
    const num = numeroBrasao(al);
    const ganhas = r ? r.insignias.filter((i) => i.ganhou).length : null;
    // no fork, o posto vem do registro: só o Herói validado e o aluno com título mostram um; senão, só o nome
    const postoEl = HEROI ? h('span', { class: 'carteira-posto', hidden: true }, '') : h('span', null, postoDe(r) + ' · ' + BRASAO.niveis[nivelDe(r)]);
    if (HEROI) comEstadoFork((e) => { const t = textosFork(e).titulo; postoEl.textContent = t; postoEl.hidden = !t; });
    return h('a', { class: 'carteira', href: '#/liga', title: 'Seu brasão e suas insígnias, na página da Liga' },
      h('div', { class: 'carteira-escudo' }, brasao(al, nivel, 86)),
      h('div', { class: 'cresce' }, h('small', null, 'Carteira de ' + (HEROI ? POSTO_PADRAO : postoDe(r))),
        h('b', null, al.nome),
        postoEl,
        h('span', { class: 'carteira-num' }, [num ? 'Nº ' + num : '', ganhas != null ? ganhas + ' de ' + r.insignias.length + ' insígnias' : ''].filter(Boolean).join(' · '))));
  }

  /** Na tela inicial: a transmissao do Oraculo da Liga. Entra no clima logo de cara: a mensagem se digita (so na
   *  primeira vez de cada visita), a proxima missao de video toca ali mesmo e a primeira insignia mostra o caminho. */
  function chamadaLiga() {
    const nome = ehAluno() ? E.inicio.aluno.nome.split(' ')[0] : 'Aspirante';
    const linhas = [
      nome + ', aqui é o Oráculo da Liga Sudoers.',
      'A Legião do Dado Sujo, a serviço do Pai da Mentira, atacou o Templo da Integridade e fragmentou o Pergaminho Sagrado dos Dados.',
      'Os números estão sendo distorcidos, e o antigo Mestre desapareceu.',
      'A Liga procura o novo Mestre dos Dados. Você foi convocado.',
    ];
    const tela = h('div', { class: 'transmissao-texto', role: 'text' }, linhas.map(() => h('p', null)));
    const recruta = SAGA.guerra.map(([m]) => m);
    const vistos = recruta.filter(feita).length;
    const proxima = SAGA.guerra.concat([SAGA.bit]).find(([m]) => !feita(m));
    const missao = !proxima ? h('div', { class: 'transmissao-fim' }, h('b', null, 'Todos os episódios assistidos.'),
      h('span', null, ' A próxima missão é ler O Despertar do Bit, na página da Liga.'))
      : episodio(proxima[0] === 'bit1' ? 'O Despertar do Bit · missão de vídeo' : 'A Guerra dos Dados · sua missão agora', proxima);
    const caixa = h('section', { class: 'transmissao', id: 'j-transmissao', 'aria-label': 'Transmissão da Liga Sudoers' },
      h('div', { class: 'transmissao-barra' },
        h('a', { class: 'ao-vivo', href: '#/liga/oraculo', title: 'Quem é o Oráculo?' }, h('i', { 'aria-hidden': 'true' }), 'Transmissão do Oráculo'),
        h('span', { class: 'ameaca' }, '⚠ Invasão em curso · Legião do Dado Sujo')),
      h('div', { class: 'transmissao-corpo' },
        h('div', { class: 'cresce' },
          h('h2', { class: 'transmissao-titulo', 'data-texto': 'A Guerra dos Dados começou' }, 'A Guerra dos Dados começou'),
          tela,
          h('div', { class: 'acoes' },
            h('a', { class: 'botao', href: '#/liga', style: 'text-decoration:none' }, 'Conhecer a Liga ▶'),
            h('span', { class: 'pontos-total' }, '⭐ pontos de herói'))),
        h('div', { class: 'transmissao-missao' }, carteiraGuardiao(), missao,
          h('div', { class: 'transmissao-recruta' },
            h('span', null, h('b', null, 'Primeira insígnia: Recruta'), h('small', null, vistos + ' de ' + recruta.length + ' episódios de A Guerra dos Dados')),
            h('span', { class: 'pontos-recruta', 'aria-hidden': 'true' }, recruta.map((m) => h('i', { 'data-missao': m })))))));
    // a mensagem se digita uma vez por visita; quem pediu menos movimento, ou ja viu, le direto
    const ps = tela.querySelectorAll('p');
    const direto = () => linhas.forEach((l, i) => { ps[i].textContent = l; ps[i].classList.remove('digitando'); });
    if (E.transmitiu || window.matchMedia('(prefers-reduced-motion: reduce)').matches) direto();
    else {
      E.transmitiu = true;
      let i = 0, k = 0, parar = false;
      tela.addEventListener('click', () => { parar = true; direto(); }, { once: true });
      const passo = () => {
        if (parar || !tela.isConnected) { if (!parar) direto(); return; }
        ps[i].classList.add('digitando');
        ps[i].textContent = linhas[i].slice(0, ++k);
        if (k >= linhas[i].length) { ps[i].classList.remove('digitando'); i++; k = 0; if (i >= linhas.length) return; setTimeout(passo, 380); return; }
        setTimeout(passo, 18 + Math.random() * 26);
      };
      setTimeout(passo, 500);
    }
    setTimeout(pintarPontos, 0);
    return caixa;
  }

  // As salas da pagina da Liga: uma de cada vez, em abas de terminal. [id, nome, o que tem]
  const SALAS_LIGA = [
    ['identidade', 'Identidade', 'brasão e insígnias'],
    ['certificados', 'Certificados', 'trilhas concluídas'],
    ['lenda', 'A lenda', 'a Liga contra a Legião'],
    ['oraculo', 'O Oráculo', 'quem é o Cogno'],
    ['saga', 'A saga', 'vídeos e livros'],
    ['mandamentos', 'Mandamentos', 'o caminho do Mestre'],
    ['missoes', 'Missões', 'pontos de herói'],
    ['evoluir', 'Evoluir', 'a forja da Liga'],
  ];

  /** Abre uma sala da Liga: na propria pagina, pela aba; de fora, pelo endereco. */
  function abrirSalaLiga(id) {
    const aba = document.getElementById('aba-' + id);
    if (aba) aba.click(); else location.hash = '#/liga/' + id;
  }

  /** O codigo de heroi do aluno (LIGA-XXXXXX), o mesmo do brasao e das missoes. */
  const codigoDoAluno = () => (W.missoes && W.missoes.codigo) || (W.resumo && W.resumo.missoes && W.resumo.missoes.codigo) || '';
  const dataCompleta = (iso) => (iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4) : '');

  /** A sala Evoluir: o complemento do primeiro mandamento, com os jeitos de ajudar e o padrao. */
  function salaEvoluir() {
    return h('div', { class: 'evoluir' },
      h('section', { class: 'ev-forja' },
        h('small', null, 'Mandamento 1 · o complemento'),
        h('h2', null, 'A forja da Liga'),
        h('p', null, 'O primeiro mandamento continua selado: cada Aspirante descobre por si próprio. Mas ele tem um complemento, e esse não é segredo: ',
          h('b', null, 'cuidar de quem vem depois.'), ' Ajudar a Liga a evoluir é cumprir esse complemento.')),
      ...conteudoEvoluir());
  }

  /** No site do Mestre, um resumo das habilidades lidas do currículo no LinkedIn (campo opcional
   *  "curriculo" do mestre.json): leitura do currículo, não medição da Jornada. Sem o campo, nada aparece. */
  function blocoCurriculo(cur) {
    return h('section', { class: 'curriculo' },
      h('h3', { class: 'ev-h3' }, 'Antes da Jornada: o que o currículo mostra'),
      h('p', { class: 'cur-nota' }, 'Leitura do currículo no LinkedIn, não medição da Jornada.'),
      (cur.jornadas && cur.jornadas.length) ? h('ul', { class: 'cur-lista' }, cur.jornadas.map((j) =>
        h('li', null, h('b', null, j.perfil + ': ' + j.nivel + '.'), j.evidencias ? ' ' + j.evidencias : null))) : null,
      (cur.alem && cur.alem.length) ? h('h4', { class: 'cur-alem' }, 'Além dos perfis') : null,
      (cur.alem && cur.alem.length) ? h('ul', { class: 'cur-lista' }, cur.alem.map((a) =>
        h('li', null, h('b', null, a.tema + ':'), ' ' + a.evidencias))) : null,
      (cur.link && cur.link.indexOf('https://') === 0) ? h('p', { class: 'cur-link' }, h('a',
        { class: 'externo', href: cur.link, target: '_blank', rel: 'noopener noreferrer' }, 'Ver o perfil no LinkedIn')) : null);
  }

  /** A sala Certificados: cada trilha concluida e confirmada pelo Cogno, com o codigo do aluno e um token unico. */
  function salaCertificados() {
    const r = W.resumo;
    if (!r || !r.aluno) {
      return h('div', { class: 'sem-identidade' },
        h('span', { class: 'hud-vazio grande', 'aria-hidden': 'true' }, '?'),
        h('div', { class: 'cresce' }, h('h2', { class: 'liga-h2' }, 'Certificados são de quem tem identidade na Liga'),
          h('p', null, 'Entre na Liga Sudoers (Os escolhidos), conclua a trilha de uma disciplina e entregue a chave no grupo da Liga ou no privado do Cogno: o certificado aparece aqui, com o seu código de Aspirante.'),
          h('button', { class: 'botao', type: 'button', onclick: () => entrarNaLiga(() => navegar()) }, 'Entrar na Liga (Os escolhidos) ▶')));
    }
    const lista = r.certificados || [];
    const emitidos = lista.filter((c) => c.estado === 'emitido');
    const caminho = lista.filter((c) => c.estado !== 'emitido');
    return h('div', { class: 'certificados' },
      h('div', { class: 'missoes-topo' }, h('h2', { class: 'liga-h2' }, 'Seus certificados'),
        h('span', { class: 'cert-conta' }, emitidos.length === 1 ? '1 certificado' : emitidos.length + ' certificados')),
      h('p', null, 'Cada trilha concluída e confirmada pelo Cogno vira um certificado, com o seu código de Aspirante', SITE ? null : [' (', h('code', null, codigoDoAluno()), ')'],
        ' e um ', h('b', null, 'token único'), '. Quem quiser conferir um certificado cola o token no privado do Cogno.'),
      h('p', null, 'O certificado de um curso abre o próximo, nesta ordem: Primeiros Passos, SQL do zero, Python do zero e Linux do zero. ', SITE
        ? 'Aqui você só olha: o token que abre o próximo curso é o do seu certificado, na Jornada instalada na sua máquina.'
        : ['Clique em Copiar token e cole no ', grupoLiga(), ' ou no privado do Cogno. Cole o texto: a imagem não é lida. O código do próximo curso chega no seu privado.']),
      emitidos.length ? h('ul', { class: 'cert-lista' }, emitidos.map(cartaoCertificado))
        : h('p', { class: 'cert-vazio' }, 'Nenhum certificado ainda. Conclua a trilha (o passo a passo) de uma disciplina e entregue a chave no grupo da Liga ou no privado do Cogno: o certificado aparece aqui.'),
      caminho.length ? h('h3', { class: 'ev-h3' }, 'A caminho') : null,
      caminho.length ? h('ul', { class: 'cert-caminho' }, caminho.map((c) => h('li', null,
        h('span', { class: 'cert-cadeado', 'aria-hidden': 'true' }, c.estado === 'a_confirmar' ? '⏳' : '🔒'),
        h('div', { class: 'cresce' }, h('b', null, c.titulo),
          h('small', null, c.estado === 'a_confirmar' ? 'Trilha completa: entregue a chave no grupo da Liga ou no privado do Cogno para emitir o certificado.' : c.feitas + ' de ' + c.etapas + ' etapas da trilha'),
          h('span', { class: 'cert-barra', style: '--p:' + Math.round(100 * c.feitas / c.etapas) + '%' })),
        h('a', { class: 'botao-2', href: rotaTrabalho(c.disciplina, c.estado === 'a_confirmar' ? 'entregar' : ''), style: 'text-decoration:none' },
          c.estado === 'a_confirmar' ? 'Entregar a chave' : 'Continuar')))) : null,
      SITE && r.curriculo ? blocoCurriculo(r.curriculo) : null);
  }

  function cartaoCertificado(c) {
    const r = W.resumo;
    return h('li', { class: 'cert' + (c.mestre ? ' mestre' : '') },
      h('div', { class: 'cert-folha' },
        h('span', { class: 'cert-selo', 'aria-hidden': 'true' }, brasao(r.aluno, r.nivel_brasao, 50)),
        h('small', { class: 'cert-rotulo' }, c.mestre ? 'Título da Liga Sudoers' : 'Certificado de conclusão'),
        h('b', { class: 'cert-titulo' }, c.titulo),
        h('span', { class: 'cert-meta' }, c.mestre ? 'Os 8 mandamentos do Guardião · ' + dataCompleta(c.dia) : 'Trilha completa · ' + c.etapas + ' etapas · ' + dataCompleta(c.dia)),
        h('span', { class: 'cert-quem' }, r.aluno.nome, ' · ', h('b', null, codigoDoAluno())),
        h('code', { class: 'cert-token' }, c.token)),
      h('div', { class: 'cert-acoes' },
        h('button', { class: 'botao-2', type: 'button', onclick: () => abrirCertificado(c) }, 'Ver e baixar'),
        h('button', { class: 'botao-2', type: 'button', onclick: () => copiarParaColar(c.token, 'Token copiado: ' + c.token) }, 'Copiar token')));
  }

  /** O certificado em imagem, A4 deitado (1400x990), para guardar, imprimir e postar. */
  async function imagemCertificado(c) {
    const W_ = 1400, H_ = 990;
    const cv = h('canvas', { width: W_, height: H_ });
    const g = cv.getContext('2d');
    const mono = 'ui-monospace, "DejaVu Sans Mono", monospace', sans = 'system-ui, "DejaVu Sans", sans-serif';
    const r = W.resumo;
    const fundo = g.createRadialGradient(W_ / 2, 300, 0, W_ / 2, 300, 1000);
    fundo.addColorStop(0, '#0d3320'); fundo.addColorStop(0.6, '#04100a'); fundo.addColorStop(1, '#020A05');
    g.fillStyle = fundo; g.fillRect(0, 0, W_, H_);
    const simbolos = '01ｱｲｳｴｵｶｷｸｹｺｻｼｽ$<>{}=+*';
    g.font = '18px ' + mono;
    for (let x = 14, i = 0; x < W_; x += 30, i++) {
      const n = 4 + (i * 7) % 9;
      for (let k = 0, y = ((i * 89) % 520) - 60; k < n; k++, y += 24) {
        g.fillStyle = 'rgba(61, 255, 143, ' + (0.02 + 0.06 * k / n).toFixed(3) + ')';
        g.fillText(simbolos[(i * 5 + k * 3) % simbolos.length], x, y);
      }
    }
    // a moldura dupla, com cantos
    g.strokeStyle = '#2a6e48'; g.lineWidth = 3; g.strokeRect(24, 24, W_ - 48, H_ - 48);
    g.strokeStyle = '#3DFF8F'; g.lineWidth = 1.5; g.strokeRect(40, 40, W_ - 80, H_ - 80);
    g.lineWidth = 5;
    for (const [x, y, dx, dy] of [[40, 40, 1, 1], [W_ - 40, 40, -1, 1], [40, H_ - 40, 1, -1], [W_ - 40, H_ - 40, -1, -1]]) {
      g.beginPath(); g.moveTo(x, y + dy * 60); g.lineTo(x, y); g.lineTo(x + dx * 60, y); g.stroke();
    }
    g.textAlign = 'center';
    g.fillStyle = '#3DFF8F'; g.font = '22px ' + mono; g.fillText('L I G A   S U D O E R S', W_ / 2, 112);
    g.save(); g.shadowColor = 'rgba(61, 255, 143, .8)'; g.shadowBlur = 24;
    g.fillStyle = '#E8FFF0'; g.font = 'bold ' + (c.mestre ? 50 : 58) + 'px ' + mono; g.fillText(c.mestre ? 'CERTIFICADO DE MESTRE DOS DADOS' : 'CERTIFICADO DE CONCLUSÃO', W_ / 2, 190);
    g.restore();
    g.fillStyle = '#9cc7ad'; g.font = '26px ' + sans; g.fillText('Certificamos que', W_ / 2, 262);
    g.fillStyle = '#E8FFF0'; g.font = 'bold 56px ' + sans; g.fillText(linhasQueCabem(g, r.aluno.nome, W_ - 240, 1)[0], W_ / 2, 334);
    const b = dadosBrasao(r.aluno, r.nivel_brasao);
    g.fillStyle = b.cor; g.font = '26px ' + mono; g.fillText(postoDe(r) + ' da Liga Sudoers · ' + codigoDoAluno(), W_ / 2, 380);
    g.fillStyle = '#9cc7ad'; g.font = '26px ' + sans; g.fillText(c.mestre ? 'recebeu o título de' : 'concluiu a trilha completa da disciplina', W_ / 2, 442);
    g.fillStyle = c.mestre ? '#FFD166' : '#3DFF8F'; g.font = 'bold ' + (c.mestre ? 54 : 44) + 'px ' + mono;
    if (c.mestre) { g.shadowColor = 'rgba(255, 209, 102, .7)'; g.shadowBlur = 22; }
    const titulo = linhasQueCabem(g, c.mestre ? 'MESTRE DOS DADOS' : c.titulo, W_ - 260, 2);
    titulo.forEach((l, i) => g.fillText(l, W_ / 2, 506 + i * 54));
    g.shadowBlur = 0;
    const y = 506 + titulo.length * 54 + 4;
    g.fillStyle = '#c8e6d4'; g.font = '24px ' + sans;
    if (c.mestre) {
      g.fillText('Cumpriu os 8 mandamentos do Guardião, com as insígnias confirmadas pelo Cogno, o Oráculo da Liga.', W_ / 2, y);
      g.fillText('Título concedido em ' + dataCompleta(c.dia) + '.', W_ / 2, y + 36);
    } else {
      g.fillText('As ' + c.etapas + ' etapas do passo a passo, conferidas pela Jornada e confirmadas pelo Cogno, o Oráculo da Liga.', W_ / 2, y);
      g.fillText('Concluída em ' + dataCompleta(c.dia) + '.', W_ / 2, y + 36);
    }
    // o brasao a esquerda, o token no meio, o Cogno a direita
    const img = (texto) => new Promise((ok, falha) => { const i = new Image(); i.onload = () => ok(i); i.onerror = falha; i.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(texto); });
    try { g.drawImage(await img(svgTexto(b.cor, b.emblema, b.nivel, b.ini)), 110, 760, 120, 148); } catch { /* sem o brasao, o certificado continua */ }
    g.strokeStyle = '#2a6e48'; g.lineWidth = 2; g.fillStyle = 'rgba(61, 255, 143, .06)';
    g.fillRect(410, 786, 580, 112); g.strokeRect(410, 786, 580, 112);
    g.fillStyle = '#78AA8C'; g.font = '18px ' + mono; g.fillText('TOKEN ÚNICO DE VERIFICAÇÃO', W_ / 2, 818);
    g.fillStyle = '#E8FFF0'; g.font = 'bold 34px ' + mono; g.fillText(c.token, W_ / 2, 862);
    g.fillStyle = '#78AA8C'; g.font = '17px ' + sans; g.fillText('Para conferir, cole o token no chat do Cogno.', W_ / 2, 888);
    g.strokeStyle = '#3DFF8F'; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(1060, 850); g.lineTo(1290, 850); g.stroke();
    g.fillStyle = '#E8FFF0'; g.font = 'bold 24px ' + mono; g.fillText('Cogno', 1175, 836);
    g.fillStyle = '#9cc7ad'; g.font = '18px ' + sans; g.fillText('Oráculo da Liga Sudoers', 1175, 878);
    return cv;
  }

  async function abrirCertificado(c) {
    const dlg = $('j-dialogo');
    if (dlg.open) return;
    let url = null;
    try { url = (await imagemCertificado(c)).toDataURL('image/png'); } catch { /* o navegador nao gerou: fica so o texto */ }
    if (dlg.open) return;
    dlg.classList.add('largo');
    dlg.addEventListener('close', () => dlg.classList.remove('largo'), { once: true });
    dlg.replaceChildren(h('div', { class: 'trilha-100' },
      h('h2', null, '📜 Certificado: ' + c.titulo),
      url ? h('img', { class: 'certificado-imagem', src: url, alt: 'Certificado de conclusão de ' + c.titulo + ', ' + W.resumo.aluno.nome + ', ' + codigoDoAluno() + ', token ' + c.token }) : null,
      h('p', null, 'Token único: ', h('code', null, c.token), '. Quem quiser conferir cola o token no ', chatCogno(), '.'),
      h('div', { class: 'acoes' },
        url ? h('a', { class: 'botao', href: url, download: 'certificado-' + c.disciplina + '.png', style: 'text-decoration:none' }, 'Baixar o certificado') : null,
        h('button', { class: 'botao-2', type: 'button', onclick: () => dlg.close() }, 'Fechar'))));
    dlg.showModal();
  }

  /** O painel de status da Liga: posto, pontos de heroi, insignias e mandamentos, como num HUD. */
  function hudLiga() {
    const r = W.resumo, m = W.missoes;
    const aluno = !!(r && r.aluno);
    const item = (rotulo, valor, icone, classe) => h('div', { class: 'hud-item' + (classe ? ' ' + classe : '') }, icone || null,
      h('span', null, h('small', null, rotulo), h('b', null, valor)));
    return h('div', { class: 'liga-hud', id: 'j-liga-hud', 'aria-label': 'Seu status na Liga' },
      aluno ? item('Posto', postoDe(r) + ' · ' + BRASAO.niveis[nivelDe(r)], brasao(r.aluno, r.nivel_brasao, 36), 'hud-posto')
        : item('Posto', 'sem identidade', h('span', { class: 'hud-vazio', 'aria-hidden': 'true' }, '?'), 'hud-posto'),
      item('Pontos de herói', m ? '⭐ ' + m.pontos + ' / ' + m.maximo : '⭐ —'),
      item('Insígnias', aluno ? r.insignias.filter((i) => i.ganhou).length + ' / ' + r.insignias.length : '—'),
      item('Mandamentos', aluno ? MANDAMENTOS.filter(cumprido).length + ' / ' + MANDAMENTOS.length : '— / ' + MANDAMENTOS.length),
      item('Certificados', aluno ? '📜 ' + (r.certificados || []).filter((c) => c.estado === 'emitido').length : '📜 —'));
  }

  function salaIdentidade() {
    return secaoBrasao() || h('div', { class: 'sem-identidade' },
      h('span', { class: 'hud-vazio grande', 'aria-hidden': 'true' }, '?'),
      h('div', { class: 'cresce' }, h('h2', { class: 'liga-h2' }, 'Você ainda não tem identidade na Liga'),
        h('p', null, 'Quem entra na Liga Sudoers (Os escolhidos) recebe um brasão com o seu número de Aspirante, junta insígnias e entrega o trabalho pelo app.'),
        h('button', { class: 'botao', type: 'button', onclick: () => entrarNaLiga(() => navegar()) }, 'Entrar na Liga (Os escolhidos) ▶')));
  }

  // O Pergaminho Sagrado: 4 fragmentos, cada um revelado pelo Cogno (o BRASAO- regra 29 a 32). Nao sao insignias.
  const PERGAMINHO = ['Os Sete Selos', '', '', ''];

  function muralPergaminho() {
    const lista = (W.resumo && W.resumo.pergaminho) || PERGAMINHO.map((nome, i) => ({ fragmento: i + 1, nome, revelado: false }));
    return h('section', { class: 'pergaminho-mural' },
      h('h2', { class: 'liga-h2' }, 'O Pergaminho Sagrado'),
      h('p', null, 'Quatro fragmentos, ainda selados.'),
      h('ol', { class: 'fragmentos' }, lista.map((f) => h('li', { class: 'fragmento ' + (f.revelado ? 'revelado' : 'selado') },
        h('span', { class: 'fragmento-selo', 'aria-hidden': 'true' }, f.revelado ? '📜' : '🔒'),
        h('small', null, 'Fragmento ' + f.fragmento),
        f.nome ? h('b', null, f.nome) : null,
        h('span', { class: 'fragmento-estado' }, f.revelado ? 'Revelado' : 'Selado')))));
  }

  function salaLenda() {
    const ficha = ([nome, classe, texto, caido]) => h('li', { class: 'ficha' + (caido ? ' caido' : '') },
      h('span', { class: 'sigilo', 'aria-hidden': 'true' }, iniciais(nome)),
      h('div', null, h('small', null, classe), h('b', null, nome), h('p', null, texto)));
    return h('div', { class: 'lenda' },
      h('blockquote', { class: 'lenda-pergaminho' }, h('small', null, 'Do Pergaminho Sagrado dos Dados'),
        h('p', null, '«Quando o Bit Inicial brilhou pela primeira vez, a criação se abriu em doze camadas. Mas, à medida que cada bit despertava, também nascia a sombra que buscava corrompê-lo.»')),
      h('div', { class: 'lenda-texto' },
        h('p', null, 'A ', h('b', null, 'Liga Sudoers'), ' é o braço armado da Sudoers Army: os ', h('b', null, 'Guardiões Digitais'), ', treinados no Método Sudoers para proteger o ', h('b', null, 'Pergaminho Sagrado'), ', o artefato que guarda o verdadeiro conhecimento sobre como tratar, proteger e usar os dados.'),
        h('p', null, 'A Guerra dos Dados começou quando a ', h('b', null, 'Legião do Dado Sujo'), ', a serviço do Pai da Mentira, atacou o Templo da Integridade. O Pergaminho foi fragmentado: parte caiu em mãos erradas, parte está sob a proteção da Liga. O antigo Mestre já havia desaparecido, e o sistema clama por um novo ', h('b', null, 'Mestre dos Dados'), '.'),
        h('p', null, 'Nas disciplinas, a Liga também é um e-commerce que entrega em SP, MG e RJ. Cada pedido, cada cliente e cada entrega vira dado, e alguém precisa cuidar dele: levar do banco ao lake, dar forma, encontrar a fraude, ensinar o modelo a prever sem ser enganado.'),
        h('p', null, 'Você entra como recruta. Cada disciplina é uma missão e, fragmento por fragmento, você ajuda a reconstruir o Pergaminho. Quem confere cada passo é ', h('a', { href: '#/liga/oraculo' }, 'o Cogno, o Oráculo da Liga'), '.')),
      muralPergaminho(),
      h('div', { class: 'versus' },
        h('section', { class: 'lado lado-liga' },
          h('p', { class: 'lado-rotulo' }, 'Os Guardiões'), h('h2', null, 'A Liga Sudoers'),
          h('ul', { class: 'fichas' }, [
            ['Sudoers', 'O Guardião da Integridade', 'Fundador da Liga. Protege o acesso privilegiado e mantém o equilíbrio entre os dados.'],
            ['Capitão Manza', 'O Mestre da Governança', 'Prevê bugs antes que aconteçam e cria contramedidas.'],
            ['A Fera', 'A força bruta da Engenharia', 'Enfrenta os invasores de frente e rastreia ameaças em tempo real.'],
            ['Thalyra', 'A Guardiã da Memória', 'Ao lado de Sudoers, recuperou o primeiro fragmento do Pergaminho.'],
            ['Aelthar', 'O Estrategista da Lógica', 'A primeira perda da Guerra dos Dados.', true],
          ].map(ficha))),
        h('div', { class: 'versus-x', 'aria-hidden': 'true' }, h('span', null, 'VS')),
        h('section', { class: 'lado lado-sombra' },
          h('p', { class: 'lado-rotulo' }, 'A sombra'), h('h2', null, 'A Legião do Dado Sujo'),
          h('p', null, 'Serve ao ', h('b', null, 'Pai da Mentira'), '. Ele não destrói os dados: ele os contamina. Injeta falsos positivos, esconde os nulos, manipula os filtros. O maior truque é fazer parecer que tudo está certo, quando tudo está corrompido.'),
          h('p', { class: 'liga-citacao' }, '«Não é necessário apagar a verdade, basta poluí-la com dúvidas.»'),
          h('ul', { class: 'fichas fichas-sombra' }, [
            ['Manipulação de dados', 'Tática 1', 'Corrompem informações críticas para vender soluções falsas, com promessas vazias.'],
            ['Infiltração silenciosa', 'Tática 2', 'Agem nas sombras do sistema e deixam portas dos fundos que olhos destreinados não veem.'],
            ['Exploração comercial', 'Tática 3', 'Vendem fórmulas fáceis para problemas que eles mesmos criaram, num ciclo que só aumenta a insegurança.'],
          ].map(ficha)))));
  }

  // O Oraculo: quem e o Cogno. A mente dele e de verdade e tem codigo aberto (os repositorios publicos cogno-* da sudoers-ai)
  const REPO_COGNO = (r) => 'https://github.com/sudoers-ai/' + r;
  const MENTE_ORACULO = [
    ['NOUMENO', 'percebe', 'Entende a gíria e o idioma e reescreve a sua mensagem do jeito mais claro.'],
    ['NER', 'entende', 'Acha a intenção, o sentimento, os nomes e os dados pessoais. Os dados pessoais são achados por regra, nunca pelo modelo.'],
    ['ID', 'decide o caminho', 'Lembra o objetivo da conversa, presta atenção e barra o que não é seguro, sem usar modelo de linguagem.'],
    ['EGO', 'age', 'Chama as ferramentas e junta os dados. Ele não escreve a resposta.'],
    ['SUPEREGO', 'julga e fala', 'Confere se é verdade, se está no escopo e se bate com os dados. Só então responde, na voz do Oráculo.'],
  ];
  const CORPO_ORACULO = [
    ['A mente', [['cogno-anima', 'as cinco etapas acima: o cérebro do Oráculo'], ['cogno-soma', 'roda as etapas na ordem e devolve ao EGO o que o SUPEREGO não aprovou'], ['cogno-persona', 'quem ele é em cada lugar: o escopo, os limites e a voz']]],
    ['A memória', [['cogno-engram', 'as lembranças, o mapa do que ele sabe e a conversa recente. O hypnos arruma tudo enquanto ele dorme']]],
    ['Os sentidos', [['cogno-gateway', 'os canais: WhatsApp, Telegram e web. É por aqui que você fala com ele'], ['cogno-vox', 'a boca e os ouvidos: transforma áudio em texto e texto em áudio'], ['cogno-synapse', 'as sinapses: ligam a mente aos modelos de linguagem, locais ou na nuvem, com reserva se um falhar']]],
    ['As mãos', [['cogno-cortex', 'as habilidades que ele aprende'], ['cogno-mcp', 'as ferramentas de fora, pelo protocolo MCP'], ['cogno-praxis', 'os ofícios prontos; o primeiro é a recepção e a agenda']]],
    ['O escudo', [['cogno-aegis', 'a segurança: criptografia e conferência de segredos'], ['cogno-homeo', 'a homeostase: mantém tudo de pé quando um serviço cai'], ['cogno-sync', 'a coordenação quando ele roda em vários lugares ao mesmo tempo']]],
    ['Quem cuida dele', [['cogno-observability', 'os olhos de quem opera o Oráculo'], ['cogno-meter', 'a medida do uso'], ['cogno-herald', 'o mensageiro: e-mail e convites de agenda']]],
  ];

  function salaOraculo() {
    const fazer = [
      ['🔓', 'Manda o código de abertura', 'Um curso por vez: o certificado de conclusão de um abre o próximo. O código (começa com OS-) chega no seu privado. Sem ele, as etapas ficam guardadas, mas não valem tokens.'],
      ['🗝️', 'Recebe a sua chave', 'A Jornada gera a chave em Meu trabalho (começa com LIGA2). Ele confere tudo e confirma os tokens do trabalho.'],
      ['❓', 'Pode fazer uma pergunta', 'Sobre a disciplina.'],
      ['🪙', 'Entrega tokens de conhecimento, insígnias e brasões', 'Quando você conquista. O Oráculo entrega; ninguém pede.'],
      ['📜', 'Confere certificados', 'Cole o token do certificado de conclusão (CERT-) no privado do Cogno, e ele diz se é verdadeiro.'],
    ];
    const exemplos = [
      ['Entrar na Liga', 'Sou Ana Souza e entrei na Liga Sudoers como Recruta. Meu certificado de aluno: CERT-…'],
      ['Abrir o próximo curso', 'Cole o token do certificado do curso que você concluiu: CERT-…'],
      ['Receber de novo, no privado do Cogno, o código de um nível já liberado', 'Quero o código do Júnior de Primeiros Passos'],
      ['Entregar o trabalho', 'Cole a chave que a Jornada copiou em Meu trabalho.'],
      ['Conferir, no privado do Cogno, um certificado de conclusão', 'Este certificado é válido? CERT-…'],
    ];
    return h('div', { class: 'oraculo' },
      h('blockquote', { class: 'lenda-pergaminho' }, h('small', null, 'Transmissão do Oráculo'),
        h('p', null, '«A Legião polui a verdade com dúvidas. Eu não acredito no que não posso conferir.»')),
      h('div', { class: 'oraculo-intro' },
        h('p', null, 'O Oráculo da Liga se chama ', h('b', null, 'Cogno'), '. Ele é uma ', h('b', null, 'inteligência artificial'), ' feita pela Sudoers: é quem fala na Transmissão, quem confere cada passo da sua jornada e quem, no fim, reconhece o novo ', h('b', null, 'Mestre dos Dados'), '.'),
        h('p', null, 'A Legião do Dado Sujo vence quando ninguém confere. Por isso o Oráculo foi feito para conferir: o que dá para conferir por regra, ele confere por regra, e o modelo de linguagem só fala depois que o juiz aprova.'),
        h('p', null, 'Por trás dele estão os professores e a coordenação. As insígnias dos professores e o primeiro mandamento dependem de gente, não de máquina.')),
      h('h2', { class: 'liga-h2' }, 'Como o Oráculo pensa'),
      h('ol', { class: 'oraculo-mente' }, MENTE_ORACULO.map(([nome, faz, texto]) =>
        h('li', null, h('small', null, faz), h('b', null, nome), h('p', null, texto)))),
      h('p', { class: 'oraculo-drift' }, 'E o ', h('b', null, 'Drift'), ', atravessando tudo: percebe quando a conversa se desvia do objetivo.'),
      h('p', { class: 'oraculo-aula' }, h('b', null, 'Para quem estuda dados e IA: '), 'o Oráculo é um caso real. O código das partes abaixo é aberto, no GitHub da Sudoers. Abra, leia e compare com o que você aprende nas disciplinas.'),
      h('h2', { class: 'liga-h2' }, 'O corpo do Oráculo'),
      h('div', { class: 'oraculo-corpo' }, CORPO_ORACULO.map(([titulo, partes]) =>
        h('section', null, h('h3', null, titulo), h('ul', null, partes.map(([repo, texto]) =>
          h('li', null, fora(REPO_COGNO(repo), repo), h('span', null, texto))))))),
      h('h2', { class: 'liga-h2' }, 'O que ele faz por você'),
      h('ul', { class: 'oraculo-faz' }, fazer.map(([icone, titulo, texto]) =>
        h('li', null, h('span', { class: 'icone', 'aria-hidden': 'true' }, icone), h('div', null, h('b', null, titulo), h('p', null, texto))))),
      h('h2', { class: 'liga-h2' }, 'Fale com ele'),
      h('div', { class: 'oraculo-fale' },
        h('div', null,
          h('p', null, 'O Oráculo atende no ', chatCogno(), ', o grupo da Liga no WhatsApp. É lá que você entrega o trabalho (lá a pergunta do Cogno vale o dobro; se preferir, cole a chave no privado do Cogno). Os códigos de abertura chegam no seu privado.'),
          linkWhatsapp('botao whatsapp', '💬 Entrar no grupo da Liga')),
        h('div', null,
          h('dl', null, exemplos.map(([quando, frase]) => [h('dt', null, quando), h('dd', null, frase)])),
          h('p', { class: 'fale-cadastro' }, SITE ? h('a', { href: '#/entrar' }, 'Ainda não tem o certificado de aluno? Faça o cadastro ▶')
            : ['O certificado de aluno sai no cadastro do site da Jornada: ', fora(SITE_JORNADA + '#/entrar', 'sudoers-ai.github.io/#/entrar'), '.']))),
      h('h2', { class: 'liga-h2' }, 'O que ele não faz'),
      h('ul', { class: 'oraculo-nao' },
        h('li', null, 'Não dá tokens a quem pede: o Oráculo entrega, ninguém pede.'),
        h('li', null, 'Não dá nota. A 2ª e a 3ª dica de um chamado só tiram tokens.'),
        h('li', null, 'Não recebe os seus arquivos: só a chave que você cola. Ele guarda a conversa, a chave e os tokens que confirmou.'),
        h('li', null, 'Não vê a sua máquina: quem confere os passos é a Jornada, com o ', h('code', null, 'make conferir'), '.')));
  }

  function salaSaga() {
    const canal = (titulo, rotulo, texto, ...corpo) => h('section', { class: 'canal' },
      h('div', { class: 'canal-topo' }, h('span', { class: 'canal-rotulo' }, rotulo), h('h2', { class: 'liga-h2' }, titulo)), h('p', null, texto), ...corpo);
    return h('div', { class: 'saga' },
      canal('A Guerra dos Dados', 'série em vídeo', 'Gravada em campo: a Liga em missão, atrás do novo Mestre dos Dados. Assistir aos 3 episódios faz de você Recruta.',
        h('div', { class: 'liga-episodios tres' }, SAGA.guerra.map((ep) => episodio('A Guerra dos Dados', ep)))),
      canal('O Despertar do Bit', 'o livro da Liga', 'Como o Pergaminho Sagrado foi fragmentado e por que a Liga procura um novo Mestre. O primeiro capítulo também virou vídeo.',
        h('div', { class: 'liga-episodios' }, episodio('O Despertar do Bit', SAGA.bit),
          h('ul', { class: 'liga-capitulos arquivos' }, SAGA.capitulos.map(([m, t, u]) => h('li', { 'data-missao': m }, fora(u, t)))))),
      canal('A História do Bit', 'a história do dado', 'Da tábua de argila à inteligência artificial, em capítulos no Medium. Os primeiros também viraram vídeo.',
        h('div', { class: 'liga-episodios tres' }, SAGA.historia.filter((c) => c[2]).map((ep) => episodio('A História do Bit', ep))),
        h('ul', { class: 'liga-capitulos arquivos' }, SAGA.historia.map(([m, t, id, u]) => h('li', { 'data-missao': 'hl' + m.slice(2) }, fora(u, t)))),
        h('p', { class: 'saga-podcast' }, h('b', null, 'Ouça: A História do Bit, no Spotify'), ' ',
          fora('https://open.spotify.com/show/4smApnNennrZZKvxcl3CKg', 'Abrir o programa'), ' ',
          fora('https://open.spotify.com/episode/6NjNuv5PYRGLi9j23oKYvA', 'Ouvir o Episódio 02: A Máquina que Sonha'))),
      h('p', { class: 'saga-crono' }, 'A trajetória completa, do primeiro computador ao app: ',
        h('a', { href: '#/cronologia' }, 'Cronologia da Jornada ▶')));
  }

  function salaMissoes() {
    const niveis = [
      ['Iniciante', 'O recruta', 'Você recebe o mapa e aprende o caminho, etapa por etapa: subir o ambiente, consultar, transformar, conferir. Errar faz parte do treino.'],
      ['Júnior', 'O primeiro chamado', 'Alguém da Liga pede ajuda com um problema de verdade. Você investiga sozinho e, se travar, pede uma dica.'],
      ['Pleno', 'O que se esconde', 'O erro não está onde parece. O relatório bate, mas o número mente. Você aprende a desconfiar e a provar.'],
      ['Sênior', 'Rumo a Mestre dos Dados', 'Você protege a Liga do que ainda não quebrou: testes, processos que se refazem sozinhos, dados que não enganam o modelo. Para ser Mestre, faltam as insígnias dos 8 mandamentos.'],
    ];
    return h('div', null,
      h('h2', { class: 'liga-h2' }, 'A sua jornada na Liga'),
      h('ol', { class: 'liga-niveis' }, niveis.map(([n, papel, texto]) => h('li', null,
        h('span', { class: 'liga-nivel' }, n), h('b', null, papel), h('p', null, texto)))),
      h('div', { class: 'missoes-topo' }, h('h2', { class: 'liga-h2' }, 'Missões da Liga'), h('span', { class: 'pontos-total' })),
      h('p', null, 'Desafios fora das disciplinas. Os ', h('b', null, 'pontos de herói'), ' mostram o quanto você vive a Liga: não são tokens e não mudam a sua nota. ' + (SITE ? 'Aqui você só vê; as missões se marcam na Jornada instalada.' : 'Assistir conta sozinho; nas outras, quem marca é você.')),
      missoesDaLiga(),
      ehAluno() ? creditosDaLiga() : null,
      h('div', { class: 'proximo' },
        h('div', { class: 'cresce' }, h('span', { class: 'rotulo-proximo' }, 'Pronto para começar?'),
          h('p', null, ehAluno() ? 'Abra a sua disciplina e vá em Meu trabalho.' : 'Escolha uma disciplina. Se você é da Liga Sudoers (Os escolhidos), entre para entregar o trabalho pelo app.')),
        ehAluno() ? h('a', { class: 'botao', href: '#/', style: 'text-decoration:none' }, 'Escolher a disciplina ▶')
          : h('button', { class: 'botao', type: 'button', onclick: () => entrarNaLiga(() => { location.hash = '#/'; }) }, 'Entrar na Liga (Os escolhidos) ▶')));
  }

  /** Na sala Missões: o campo do crédito das tarefas da Liga, fora das disciplinas, e quanto ele já somou. */
  function creditosDaLiga() {
    const liga = W.resumo && W.resumo.liga;
    const n = liga ? liga.creditos.length : 0;
    if (!n) return null;   // o primeiro credito da Liga se cola no campo de qualquer curso
    return h('section', { class: 'creditos-liga' },
      h('h2', { class: 'liga-h2' }, 'Créditos da Liga'),
      h('p', null, 'Algumas tarefas da Liga, fora das disciplinas, valem ', h('span', { class: 'm' }, TOKEN_ICONE + ' tokens de conhecimento'),
        '. Quando o Cogno confirma, ele manda um crédito (CREDITO-): cole aqui. Os tokens entram no seu saldo, sem entrar em nenhuma disciplina.'),
      h('p', { class: 'noar-nota' }, 'Já somados: ', moeda(liga.saldo), ' em ' + n + (n === 1 ? ' crédito.' : ' créditos.')),
      caixaCodigo(null));
  }

  function renderLiga() {
    document.title = 'A Liga Sudoers · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'A Liga Sudoers'));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('img', { class: 'liga-logo', src: '/logo.jpg', alt: 'Sudoers AI', width: '72', height: '72' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · central dos Guardiões'),
      h('h1', null, 'Procuram-se novos Guardiões'));
    const pedida = lerRota().sala;
    let sala = SALAS_LIGA.some(([id]) => id === pedida) ? pedida : (ehAluno() ? 'identidade' : 'lenda');
    const conteudo = { identidade: salaIdentidade, certificados: salaCertificados, lenda: salaLenda, oraculo: salaOraculo, saga: salaSaga, mandamentos: secaoMandamentos, missoes: salaMissoes, evoluir: salaEvoluir };
    const salas = SALAS_LIGA.map(([id]) => h('section', { class: 'liga-sala', id: 'sala-' + id, role: 'tabpanel', 'aria-labelledby': 'aba-' + id, hidden: id !== sala }, conteudo[id]()));
    const abas = h('div', { class: 'liga-abas', role: 'tablist', 'aria-label': 'Salas da Liga' }, SALAS_LIGA.map(([id, nome, sub], i) =>
      h('button', { class: 'liga-aba', type: 'button', role: 'tab', id: 'aba-' + id, 'aria-controls': 'sala-' + id, 'aria-selected': String(id === sala),
        onclick: () => abrirSala(id) }, h('span', { class: 'aba-num' }, '0' + (i + 1)), h('b', null, nome), h('small', null, sub))));
    const abrirSala = (id) => {
      sala = id;
      for (const b of abas.children) b.setAttribute('aria-selected', String(b.id === 'aba-' + id));
      for (const s of salas) {
        s.hidden = s.id !== 'sala-' + id;
        if (!s.hidden) { s.classList.remove('entrando'); void s.offsetWidth; s.classList.add('entrando'); }
      }
      history.replaceState(null, '', '#/liga/' + id);
      E.rota = lerRota();
      if (abas.getBoundingClientRect().top < $('j-principal').getBoundingClientRect().top) abas.scrollIntoView({ block: 'start' });
    };
    const raiz = h('div', { class: 'trabalho liga' }, topo, hudLiga(), abas, ...salas, criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
    pintarPontos();
    carregarMissoes().then(() => {
      if (!raiz.isConnected) return;
      const caixa = raiz.querySelector('.missoes-caixa');
      if (caixa) caixa.replaceWith(missoesDaLiga());
      const novo = secaoBrasao();
      const velho = raiz.querySelector('.secao-brasao');
      if (novo) { if (velho) redesenharEmVolta(velho, novo, '.colar-brasao'); else raiz.querySelector('#sala-identidade').replaceChildren(novo); }
      const mand = raiz.querySelector('.secao-mandamentos');
      if (mand) mand.replaceWith(secaoMandamentos());
      const cert = raiz.querySelector('#sala-certificados');
      if (cert) cert.replaceChildren(salaCertificados());
      const creditos = raiz.querySelector('.creditos-liga');
      const somados = ehAluno() ? creditosDaLiga() : null;
      if (creditos && somados) redesenharEmVolta(creditos, somados, '.codigo-caixa');
      else if (somados) raiz.querySelector('#sala-missoes .missoes-caixa').after(somados);
      pintarPontos();
    });
  }

  // ------------------------------------------------------ entrar no site
  // No site da Jornada, o aluno entra na Liga sem instalar nada: o cadastro gera o certificado de aluno, o CERT-
  // versao 2 com o titulo Recruta (o contrato esta no trabalho.py). Tudo e calculado aqui, no navegador: o nome e o
  // e-mail nao vao para servidor nenhum e ficam so neste navegador, numa chave propria (nada do Mestre). O aluno cola
  // a mensagem no grupo da Liga, e o Cogno responde com o codigo de abertura de Primeiros passos.
  const ALUNO_SITE = 'aluno_site';   // localStorage: jornada.aluno_site
  const PADRINHO_RE = /^LIGA-[0-9A-HJKMNP-TV-Z]{6}$/;   // o mesmo formato do codigo de heroi (_HEROI do trabalho.py)
  // O apadrinhamento (dono, 18/12; formato do Cogno, 22/12): o padrinho gera no Cogno um codigo AFIL- so para o afilhado,
  // de uso unico. O site so confere a forma; quem confere o uso unico e a quem pertence e o Cogno. Sem digito de conferencia.
  const AFIL_RE = /^AFIL-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$/;
  /** O codigo do padrinho como o Cogno quer: sem espacos, em maiusculas, I e L viram 1, O vira 0, regravado AFIL-XXXX-XXXX.
   *  Devolve '' para vazio e null para o que nao tem a forma, inclusive o codigo de heroi (LIGA-): o Cogno nao o le. */
  function normalizarPadrinho(texto) {
    const t = String(texto || '').replace(/\s+/g, '').toUpperCase();
    if (!t) return '';
    if (!t.startsWith('AFIL')) return null;
    const corpo = t.replace(/^AFIL/, '').replace(/-/g, '').replace(/[IL]/g, '1').replace(/O/g, '0');
    const afil = corpo.length === 8 ? 'AFIL-' + corpo.slice(0, 4) + '-' + corpo.slice(4) : '';
    return AFIL_RE.test(afil) ? afil : null;
  }
  const GITHUB_RE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/;   // usuario do GitHub
  const FAIXAS_IDADE = ['não informada', 'até 12 anos', '13 a 17 anos', '18 a 24 anos', '25 a 34 anos', '35 a 44 anos', '45 a 59 anos', '60 anos ou mais'];
  const CERT_EPOCA = Date.UTC(2026, 0, 1);
  const BASE32 = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';   // a base 32 de Crockford, como o _b32 do trabalho.py
  const TABELA_CRC = Array.from({ length: 256 }, (_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xEDB88320 ^ (n >>> 1) : n >>> 1;
    return n >>> 0;
  });
  /** O CRC-32 do zlib. */
  const crc32 = (bytes) => (bytes.reduce((c, b) => TABELA_CRC[(c ^ b) & 0xFF] ^ (c >>> 8), 0xFFFFFFFF) ^ 0xFFFFFFFF) >>> 0;
  /** O valor (BigInt) em base 32, completado com zeros a direita ate fechar 5 bits, como o _b32. */
  function base32(valor, bits) {
    const sobra = (5 - (bits % 5)) % 5;
    let v = BigInt(valor) << BigInt(sobra);
    let s = '';
    for (let i = 0; i < (bits + sobra) / 5; i++) { s = BASE32[Number(v & 31n)] + s; v >>= 5n; }
    return s;
  }
  const normalizarEmail = (email) => String(email || '').trim().toLowerCase();
  /** O numero do codigo de heroi: os 30 primeiros bits do SHA-256 de 'liga1:email:' + o e-mail (codigo_email). */
  async function codigoEmail(email) {
    const h_ = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode('liga1:email:' + normalizarEmail(email))));
    return ((h_[0] << 24) | (h_[1] << 16) | (h_[2] << 8) | h_[3]) >>> 2;
  }
  /** O CERT- versao 2 (token_aluno): heroi(30) | versao(3) | titulo(5) faixa(3) reservado(12) | dia(14), e o CRC. */
  async function tokenAluno(email, titulo, faixa, dia) {
    const heroi = BigInt(await codigoEmail(email));
    const [a, m, d] = dia.split('-').map(Number);
    const dias = BigInt(Math.max(0, Math.round((Date.UTC(a, m - 1, d) - CERT_EPOCA) / 864e5)));
    const n = (heroi << 37n) | (2n << 34n) | (BigInt((titulo << 15) | (faixa << 12)) << 14n) | dias;
    const bytes = [67, 69, 82, 84];   // 'CERT' e os 9 bytes de n
    for (let i = 8; i >= 0; i--) bytes.push(Number((n >> BigInt(8 * i)) & 255n));
    const corpo = base32(((n & ((1n << 37n) - 1n)) << 16n) | BigInt(crc32(bytes) & 0xFFFF), 53);
    return 'CERT-' + base32(heroi, 30) + '-' + corpo.slice(0, 4) + '-' + corpo.slice(4, 8) + '-' + corpo.slice(8);
  }
  // O codigo de Heroi que o Cogno entrega e um BRASAO- do tipo decisao (2), sem disciplina, com o valor reservado
  // 16383, sem dado pessoal: so o codigo de heroi do campo email prova de quem e. Mesmo contrato do trabalho.py
  // (_BRASAO), lido aqui no navegador.
  const MSG_CORTADO = 'O código está incompleto ou tem um caractere trocado. Copie de novo do chat do Cogno, inteiro, e cole aqui.';
  const BRASAO_CAMPOS = [['versao', 4], ['email', 30], ['disciplina', 20], ['nivel', 2], ['tipo', 2], ['valor', 14], ['numero', 24], ['frase', 16]];
  const ehCodigoHeroi = (v) => v && v.tipo === TIPO_DECISAO && v.valor === VALOR_HEROI && v.disciplina === 0;
  const TIPO_DECISAO = 2, VALOR_HEROI = (1 << 14) - 1;   // o código de Herói é um BRASAO- tipo decisao, sem disciplina, valor 16383
  /** O inverso do base32: le um numero (BigInt) de um texto na base 32 de Crockford, conferindo a sobra. */
  function deBase32(texto, bits) {
    const sobra = (5 - (bits % 5)) % 5;
    if (texto.length !== (bits + sobra) / 5) throw new Error('tamanho');
    let valor = 0n;
    for (const ch of texto) { const i = BASE32.indexOf(ch); if (i < 0) throw new Error('char'); valor = valor * 32n + BigInt(i); }
    if (valor & ((1n << BigInt(sobra)) - 1n)) throw new Error('sobra');
    return valor >> BigInt(sobra);
  }
  /** Le um BRASAO- colado: confere o CRC e a versao e devolve os campos, ou { erro } com a mensagem para o aluno. */
  function lerBrasao(texto) {
    const bruto = String(texto || '');
    const achou = bruto.toUpperCase().indexOf('BRASAO');
    if (achou < 0) return { erro: 'Isso não parece um código de Herói: ele começa com BRASAO-. Copie de novo do Cogno.' };
    const bits = BRASAO_CAMPOS.reduce((s, c) => s + c[1], 0);
    const tam = Math.floor((bits + 16 + 4) / 5);
    let corpo = bruto.slice(achou + 6).split('«')[0].replace(/[\s\-_.]/g, '').toUpperCase();
    corpo = (corpo.match(/[0-9A-Z]*/) || [''])[0].slice(0, tam).replace(/O/g, '0').replace(/I/g, '1').replace(/L/g, '1');
    let total;
    try { total = deBase32(corpo, bits + 16); } catch { return { erro: MSG_CORTADO }; }
    const n = total >> 16n, crc = Number(total & 0xFFFFn);
    const bytes = [66, 82, 65, 83, 65, 79];   // 'BRASAO'
    for (let i = Math.ceil(bits / 8) - 1; i >= 0; i--) bytes.push(Number((n >> BigInt(8 * i)) & 255n));
    if ((crc32(bytes) & 0xFFFF) !== crc) return { erro: MSG_CORTADO };
    let resto = BigInt(bits);
    const v = {};
    for (const c of BRASAO_CAMPOS) { resto -= BigInt(c[1]); v[c[0]] = Number((n >> resto) & ((1n << BigInt(c[1])) - 1n)); }
    if (v.versao !== 1) return { erro: 'Este código é de uma versão mais nova do app. Atualize a Jornada e cole de novo.' };
    return v;
  }
  const hojeLocal = () => { const d = new Date(); return [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, '0')).join('-'); };
  /** As mesmas regras e mensagens do cadastrar() do trabalho.py, mais a faixa de idade. */
  function validarAlunoSite(nome, email, faixa) {
    nome = String(nome || '').split(/\s+/).filter(Boolean).join(' ');
    email = normalizarEmail(email);
    if ([...nome].length < 3) return { campo: 'nome', erro: 'Escreva o seu nome completo, como está na faculdade.' };
    if ([...nome].length > 80) return { campo: 'nome', erro: 'O nome pode ter até 80 letras.' };
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || [...email].length > 120) return { campo: 'email', erro: 'Este e-mail não parece completo. Exemplo: ana.souza@email.com' };
    if (!(faixa >= 1 && faixa < FAIXAS_IDADE.length)) return { campo: 'faixa', erro: 'Escolha a sua faixa de idade.' };
    return { nome, email, faixa };
  }
  const alunoSite = () => {
    const a = memoria.ler(ALUNO_SITE, null);
    return a && [a.nome, a.heroi, a.dia, a.cert].every((x) => typeof x === 'string') ? a : null;
  };

  /** O link da faixa do site: Entrar na Liga, ou o certificado de quem ja fez o cadastro. */
  function pintarFaixaSite() {
    const al = alunoSite();
    const a = document.querySelector('.site-entrar');
    if (a) a.textContent = al ? 'Meu certificado ▶' : 'Entrar na Liga ▶';
    const grupo = document.querySelector('.site-faixa a.whatsapp');
    if (grupo) grupo.hidden = !!al && al.faixa === 1;   // ate 12 anos: sem o grupo do WhatsApp, nem na faixa
  }

  /** Entrar na Liga: na Jornada instalada, a apresentacao com o cadastro; no site, a tela do certificado de aluno. */
  function entrarNaLiga(depois) {
    if (SITE) location.hash = '#/entrar';
    else apresentacao(depois);
  }

  // ------------------------------------------------------ A Galeria dos Heróis
  // A corrente começa no Guardião Supremo e desce padrinho a padrinho. Os Guardiões fundadores da lenda
  // ficam nesta lista, no app; os demais Heróis vêm do herois.json (gerado pelo Cogno), cada um com a sua
  // página (fork). O dono troca aqui o que quiser: título (da lista fechada dos certificados), brasão,
  // frase (até 80), papel na lenda e estado (ativo, desaparecido, memoria).
  const HEROI = window.JORNADA_HEROI || null;          // o fork de um Herói: a sua identidade
  const HEROIS_URL = window.JORNADA_HEROIS_URL || (SITE && SITE.herois) || (HEROI && HEROI.herois) || (SITE_JORNADA + 'herois.json');
  const FUNDADORES = [
    { slug: 'sudoers', nome: 'Sudoers', classe: 'O Guardião da Integridade', titulo: 'Guardião Supremo',
      brasao: { emblema: 3, cor: 0 }, estado: 'ativo', origem: true,
      frase: 'Protege o acesso privilegiado e mantém o equilíbrio dos dados.',
      papel: 'Fundador da Liga. Protege o acesso privilegiado e mantém o equilíbrio entre os dados.' },
    { slug: 'capitao-manza', nome: 'Capitão Manza', classe: 'O Mestre da Governança', titulo: 'Guardião Sênior',
      brasao: { emblema: 5, cor: 1 }, estado: 'ativo',
      frase: 'Prevê o bug antes de ele acontecer e já cria a contramedida.',
      papel: 'Prevê bugs antes que aconteçam e cria contramedidas.' },
    { slug: 'a-fera', nome: 'A Fera', classe: 'A força bruta da Engenharia', titulo: 'Guardião Sênior',
      brasao: { emblema: 4, cor: 5 }, estado: 'desaparecido',
      frase: 'Enfrenta os invasores de frente e rastreia ameaças em tempo real.',
      papel: 'Enfrenta os invasores de frente e rastreia ameaças em tempo real.' },
    { slug: 'thalyra', nome: 'Thalyra', classe: 'A Guardiã da Memória', titulo: 'Guardião Sênior',
      brasao: { emblema: 7, cor: 3 }, estado: 'ativo',
      frase: 'Com Sudoers, recuperou o primeiro fragmento do Pergaminho.',
      papel: 'Ao lado de Sudoers, recuperou o primeiro fragmento do Pergaminho.' },
    { slug: 'aelthar', nome: 'Aelthar', classe: 'O Estrategista da Lógica', titulo: '',
      brasao: { emblema: 6, cor: 2 }, estado: 'memoria',
      frase: 'A primeira perda da Guerra dos Dados.',
      papel: 'A primeira perda da Guerra dos Dados.' },
  ];
  const fundadorPorSlug = (slug) => FUNDADORES.find((x) => x.slug === slug);

  /** O dono do fork: o <usuario> de <usuario>.github.io, sem diferenciar maiúsculas. */
  function donoDoFork() {
    return String(window.JORNADA_HEROI_DONO || (location.hostname.match(/^([^.]+)\.github\.io$/i) || [])[1] || '').toLowerCase();
  }

  let _herois;
  /** Lê o herois.json (o registro público que o Cogno mantém) uma vez. Devolve a lista, ou null se falhar. */
  async function lerHerois() {
    if (_herois !== undefined) return _herois;
    try {
      const r = await fetch(HEROIS_URL, { cache: 'no-store' });
      if (r.status === 404) { _herois = []; return _herois; }   // ainda não publicado: só os fundadores, sem erro
      if (!r.ok) throw new Error('resposta ' + r.status);
      const j = await r.json();
      _herois = Array.isArray(j && j.herois) ? j.herois : [];
    } catch { _herois = null; }
    return _herois;
  }

  /** A linhagem de um Herói do herois.json: a corrente de padrinhos até Sudoers (o mais antigo primeiro). */
  function linhagemDe(x, lista) {
    const porCodigo = new Map(lista.filter((y) => y.codigo).map((y) => [y.codigo, y]));
    const nomes = [];
    let atual = x, voltas = 0;
    while (atual && voltas++ < 50) {
      nomes.unshift(atual.nome);
      if (!atual.padrinho) break;
      atual = porCodigo.get(atual.padrinho);
    }
    if (nomes[0] !== 'Sudoers') nomes.unshift('Sudoers');
    return nomes;
  }

  const ROTULO_ESTADO = { aposentado: 'Aposentado', desaparecido: 'Desaparecido · paradeiro desconhecido', memoria: 'Em memória' };
  const classeBrasaoEstado = (estado) => (estado === 'desaparecido' ? ' silhueta' : estado === 'memoria' ? ' memoria' : '');

  /** A faixa de identidade do Herói: brasão, título, nome, frase e a linhagem com Sudoers no topo.
   *  No fork (opts.validar), confere o selo no herois.json: validado se o código está lá E o github do
   *  registro é o dono do fork; senão, declarado. Os fundadores não têm selo. */
  /** O estado de um fork pelo registro do Cogno (herois.json): 'validado' (Herói com o github do dono),
   *  'aluno'/'aluno-sem' (afilhado, com ou sem padrinho) ou 'nao' (fora do registro ou github diferente). */
  function estadoDoFork(reg, dono) {
    if (!reg) return 'nao';
    // todo estado exige que o github do registro seja o dono do fork; sem isso, não reconhecida
    if (!(reg.github && dono && String(reg.github).toLowerCase() === dono)) return 'nao';
    if (reg.status === 'heroi') return 'validado';
    if (reg.status === 'aluno') return reg.padrinho ? 'aluno' : 'aluno-sem';
    return 'nao';
  }

  // O estado do próprio fork (HEROI), conferido uma vez com o herois.json; os textos da página (faixa, abertura e
  // carteira) e o banner se ajustam a ele. 'validado' diz «Herói» e mostra título; os de aluno dizem «aluno da Liga»
  // e mostram o título só se o registro trouxer; 'nao' mostra só o nome.
  let _estadoFork;
  function estadoFork() {
    if (_estadoFork) return _estadoFork;
    _estadoFork = (async () => {
      if (!HEROI || !HEROI.codigo) return { chave: HEROI ? 'nao' : null, reg: null };
      const lista = await lerHerois();
      if (!Array.isArray(lista)) return { chave: 'conferindo', reg: null };
      const reg = lista.find((x) => x.codigo === HEROI.codigo);
      return { chave: estadoDoFork(reg, donoDoFork()), reg };
    })();
    return _estadoFork;
  }
  function comEstadoFork(fn) { if (HEROI) estadoFork().then(fn).catch(() => { /* fica no texto inicial */ }); }
  /** Os pedaços de texto da página do fork, pelo estado: o qualificador da faixa, o «nível máximo» e o título. */
  function textosFork(e) {
    if (e.chave === 'validado') return { qual: 'um Herói da Liga Sudoers', nivelMax: true, titulo: (e.reg && e.reg.titulo) || '' };
    if (e.chave === 'aluno' || e.chave === 'aluno-sem') return { qual: 'um aluno da Liga Sudoers', nivelMax: false, titulo: (e.reg && e.reg.titulo) || '' };
    return { qual: '', nivelMax: false, titulo: '' };
  }

  function bannerHeroi(d, opts) {
    opts = opts || {};
    const estado = opts.estado || 'ativo';
    const rotulo = opts.origem ? 'Herói de origem' : ROTULO_ESTADO[estado] || null;
    const validar = opts.validar && estado === 'ativo';
    // No fork, o herois.json decide um de quatro estados; até ele carregar, fica "Conferindo…".
    const selo = validar ? h('span', { class: 'heroi-estado conferindo' }, 'Conferindo com a Liga…') : null;
    // Só o Cogno sobe o título e reconhece a página: no fork o título e a linhagem só aparecem quando a Liga valida.
    const tituloEl = validar ? h('small', { style: 'display:none' }, '') : (d.titulo ? h('small', null, d.titulo) : null);
    const linhagemEl = h('p', { class: 'heroi-linhagem' },
      opts.origem ? 'Sudoers · Herói de origem' : validar ? '' : ('Sudoers (Herói de origem) › ' + d.nome));
    if (validar) linhagemEl.hidden = true;
    // Nos estados de aluno e de Herói, a linha do padrinho mostra o nome de herói dele e o título dele.
    const padrinhoEl = h('p', { class: 'heroi-padrinho', hidden: true }, '');
    const faixa = h('div', { class: 'heroi-faixa estado-' + estado + (opts.origem ? ' origem' : '') },
      h('div', { class: 'heroi-faixa-id' },
        h('span', { class: 'heroi-faixa-brasao' + classeBrasaoEstado(estado) }, brasao({ nome: d.nome, brasao: d.brasao, codigo: d.codigo }, estado === 'memoria' ? 0 : 3, 60)),
        h('div', { class: 'cresce' },
          tituloEl,
          h('b', null, d.nome),
          rotulo ? h('span', { class: 'heroi-estado-rotulo' }, rotulo) : null,
          d.frase ? h('p', { class: 'heroi-frase' }, '«' + d.frase + '»') : null)),
      linhagemEl,
      padrinhoEl,
      selo || '');
    // O selo só existe no Herói: a linha aparece apenas quando a Liga valida; nos estados de aluno e na página não reconhecida, não.
    const seloEl = (validar && d.selo) ? h('p', { class: 'heroi-selo', hidden: true }, ['Selo ', h('code', null, d.selo)]) : null;
    if (seloEl) faixa.append(seloEl);
    if (validar && !d.codigo && selo) { selo.textContent = 'Página não reconhecida pela Liga'; selo.className = 'heroi-estado nao-reconhecida'; }
    if (validar && d.codigo) {
      const dono = donoDoFork();
      lerHerois().then((lista) => {
        if (!faixa.isConnected || !selo) return;
        if (lista === null) { selo.textContent = 'Não foi possível conferir com a Liga agora.'; return; }
        if (!Array.isArray(lista)) return;
        const reg = lista.find((x) => x.codigo === d.codigo);
        const st = estadoDoFork(reg, dono);
        const mostraPadrinho = () => {
          const pad = reg.padrinho && lista.find((x) => x.codigo === reg.padrinho);
          if (!pad) { padrinhoEl.hidden = true; return null; }
          padrinhoEl.textContent = 'Padrinho: ' + pad.nome + (pad.titulo ? ' · ' + pad.titulo : '');
          padrinhoEl.hidden = false;
          return pad;
        };
        if (st === 'validado') {
          selo.textContent = '✓ Herói validado pelo Cogno';
          selo.className = 'heroi-estado validado';
          if (seloEl) seloEl.hidden = false;
          const t = reg.titulo || '';
          tituloEl.textContent = t; tituloEl.style.display = t ? '' : 'none';
          linhagemEl.textContent = linhagemDe(reg, lista).join(' › '); linhagemEl.hidden = false;
          mostraPadrinho();
        } else if (st === 'aluno') {
          const pad = mostraPadrinho();
          selo.textContent = 'Aluno da Liga · afilhado de ' + ((pad && pad.nome) || reg.padrinho);
          selo.className = 'heroi-estado aluno';
          linhagemEl.textContent = linhagemDe(reg, lista).join(' › '); linhagemEl.hidden = false;
        } else if (st === 'aluno-sem') {
          selo.textContent = 'Aluno da Liga · sem padrinho';
          selo.className = 'heroi-estado aluno';
        } else {
          selo.textContent = 'Página não reconhecida pela Liga';
          selo.className = 'heroi-estado nao-reconhecida';
        }
      });
    }
    return faixa;
  }

  /** No lugar do progresso de aluno, a página de um fundador mostra a classe e o papel dele na lenda. */
  function painelPapelHeroi(f) {
    return h('section', { class: 'heroi-papel' },
      h('h2', { class: 'liga-h2' }, 'O papel na lenda'),
      h('p', { class: 'heroi-papel-classe' }, f.classe),
      h('p', null, f.papel),
      h('a', { class: 'botao-2', href: '#/herois', style: 'text-decoration:none' }, '◀ A Galeria dos Heróis'));
  }

  function renderFundadorPagina(f) {
    document.title = f.nome + ' · Herói da Liga Sudoers';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'),
      h('a', { href: '#/herois' }, 'A Galeria dos Heróis'), h('span', { class: 'sep' }, '/'), h('span', null, f.nome));
    E.doc = null;
    if (!SITE) renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('img', { class: 'liga-logo', src: SITE ? 'logo.jpg' : '/logo.jpg', alt: 'Sudoers AI', width: '72', height: '72' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · um Guardião'),
      h('h1', null, f.nome));
    const raiz = h('div', { class: 'trabalho galeria heroi-pagina estado-' + f.estado },
      topo, bannerHeroi(f, { estado: f.estado, origem: f.origem }), painelPapelHeroi(f), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  function cartaoFundador(f) {
    const link = f.origem ? '#/' : f.estado === 'memoria' ? null : '#/herois/' + f.slug;
    const rotulo = f.origem ? 'Herói de origem' : ROTULO_ESTADO[f.estado] || null;
    const corpo = [
      h('span', { class: 'heroi-card-brasao' + classeBrasaoEstado(f.estado) }, brasao({ nome: f.nome, brasao: f.brasao, codigo: f.codigo }, f.estado === 'memoria' ? 0 : 3, 46)),
      h('div', { class: 'cresce' },
        h('small', null, f.classe),
        h('b', null, f.nome),
        rotulo ? h('span', { class: 'heroi-estado-rotulo' }, rotulo) : null,
        h('p', null, f.papel),
        link ? h('span', { class: 'botao-2' }, f.origem ? 'A página inicial ▶' : 'A página dele ▶') : null),
    ];
    return h('li', { class: 'heroi-card estado-' + f.estado + (f.origem ? ' origem' : '') },
      link ? h('a', { class: 'heroi-card-link', href: link }, ...corpo) : h('div', { class: 'heroi-card-link' }, ...corpo));
  }

    function cartaoHeroi(x, lista) {
    // registro reduzido de quem saiu ({codigo, nome, status, estado}): mostra o estado como os fundadores;
    // "memoria" não leva a nenhuma página. Sem a chave "estado", o cartão fica como sempre.
    const rotulo = ROTULO_ESTADO[x.estado] || null;
    const link = x.estado === 'memoria' ? null : (x.github ? 'https://' + encodeURIComponent(x.github) + '.github.io/' : null);
    return h('li', { class: 'heroi-card heroi-liga' + (x.estado ? ' estado-' + x.estado : '') },
      h('div', { class: 'heroi-card-link' },
        h('span', { class: 'heroi-card-brasao' + classeBrasaoEstado(x.estado) }, brasao({ nome: x.nome, brasao: x.brasao, codigo: x.codigo }, x.estado === 'memoria' ? 0 : 3, 46)),
        h('div', { class: 'cresce' },
          x.titulo ? h('small', null, x.titulo) : null,   // nunca o status interno cru: o estado vai no rótulo amigável abaixo
          h('b', null, x.nome),
          rotulo ? h('span', { class: 'heroi-estado-rotulo' }, rotulo) : h('p', { class: 'heroi-linhagem' }, linhagemDe(x, lista).join(' › ')),
          link ? h('a', { class: 'botao-2', href: link, target: '_blank', rel: 'noopener noreferrer', style: 'text-decoration:none' }, 'A página dele ▶') : null)));
  }

  /** A Galeria dos Heróis: os fundadores da lenda (fixos) e, do herois.json, os Heróis da Liga com a sua
   *  linhagem e o link para a página de cada um. Sem o herois.json, mostra só os fundadores. */
  function renderHerois(rota) {
    const f = rota && rota.slug && fundadorPorSlug(rota.slug);
    if (rota && rota.slug) { if (f) renderFundadorPagina(f); else location.hash = '#/herois'; return; }
    document.title = 'A Galeria dos Heróis · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'A Galeria dos Heróis'));
    E.doc = null;
    if (!SITE) renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('img', { class: 'liga-logo', src: SITE ? 'logo.jpg' : '/logo.jpg', alt: 'Sudoers AI', width: '72', height: '72' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · os Guardiões'),
      h('h1', null, 'A Galeria dos Heróis'),
      h('p', { class: 'abre' }, 'Tudo começa no Guardião Supremo. Cada novo Herói vem de um padrinho e carrega a corrente que o liga à origem.'));
    const liga = h('ul', { class: 'galeria-herois' }, h('li', { class: 'galeria-carregando' }, 'Carregando os Heróis…'));
    const raiz = h('div', { class: 'trabalho galeria' }, topo,
      h('section', { class: 'galeria-origem' }, h('h2', { class: 'liga-h2' }, 'Os Guardiões fundadores da lenda'),
        h('ul', { class: 'galeria-fundadores' }, ...FUNDADORES.map(cartaoFundador))),
      h('section', { class: 'galeria-liga' }, h('h2', { class: 'liga-h2' }, 'Os Heróis da Liga'), liga),
      criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
    lerHerois().then((lista) => {
      if (!liga.isConnected) return;
      if (lista === null) liga.replaceChildren(h('li', { class: 'galeria-vazio' }, 'Não foi possível carregar os Heróis agora. Veja os fundadores acima e tente de novo mais tarde.'));
      else {
        // só os Heróis ('heroi') e os registros reduzidos de quem saiu ('saiu' com um estado conhecido): um
        // 'candidato' ou qualquer outro status não entra, mesmo que o registro traga a chave "estado".
        const herois = lista.filter((x) => x.status === 'heroi' || (x.status === 'saiu' && ROTULO_ESTADO[x.estado]));
        if (!herois.length) liga.replaceChildren(h('li', { class: 'galeria-vazio' }, 'Ainda não há outros Heróis cadastrados. O próximo pode ser você.'));
        else liga.replaceChildren(...herois.map((x) => cartaoHeroi(x, lista)));
      }
    });
  }

  function renderEntrar() {
    document.title = 'Entre na Liga Sudoers · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'Entrar na Liga'));
    E.doc = null;
    const al = alunoSite();
    const topo = h('div', { class: 'heroi liga-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('img', { class: 'liga-logo', src: 'logo.jpg', alt: 'Sudoers AI', width: '72', height: '72' }),
      h('h1', null, 'Entre na Liga Sudoers'),
      al ? null : h('p', { class: 'abre' }, 'Faça o seu cadastro e receba o seu certificado de aluno. Depois, cole a mensagem do seu certificado, inteira, no grupo da Liga ou no privado do Cogno, o Oráculo da Liga. O código de abertura (começa com OS-) chega no seu privado. Se o Cogno responder no grupo com um link, toque nele e envie a mensagem pronta.' + CONVITE_ENTRADA));
    const raiz = h('div', { class: 'trabalho entrar' }, topo, al ? certificadoAlunoSite(al) : formEntrar(),
      h('p', { class: 'entrar-heroi-link' }, 'Já virou Herói da Liga? ', h('a', { href: '#/heroi' }, 'Pegue o seu Certificado de Herói')), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
    const primeiro = raiz.querySelector('input');
    if (primeiro) primeiro.focus();
  }

  function formEntrar() {
    const campo = (rotulo, entrada, ...extra) => {
      const erro = h('p', { class: 'campo-erro', hidden: true });
      return { el: h('label', { class: 'campo' }, h('span', null, rotulo), entrada, ...extra, erro), entrada, erro };
    };
    const nome = campo('Seu nome completo', h('input', { id: 'j-site-nome', name: 'nome', autocomplete: 'name', maxlength: '80' }));
    const email = campo('Seu e-mail', h('input', { id: 'j-site-email', name: 'email', type: 'email', autocomplete: 'email', maxlength: '120' }),
      h('small', { class: 'campo-nota' }, 'Use o mesmo e-mail quando instalar a Jornada: o seu código de herói sai dele. O e-mail fica só neste navegador; nada é enviado.'));
    const faixa = campo('Sua faixa de idade', h('select', { id: 'j-site-faixa', name: 'faixa' },
      h('option', { value: '' }, 'Escolha'), FAIXAS_IDADE.map((f, i) => (i ? h('option', { value: String(i) }, f) : null))));
    const padrinho = campo('Código do seu padrinho (opcional)', h('input', { id: 'j-site-padrinho', name: 'padrinho', autocomplete: 'off', maxlength: '20', placeholder: 'AFIL-XXXX-XXXX' }),
      h('small', { class: 'campo-nota' }, 'Os grupos de curso são só por indicação. O seu padrinho escreve «código de padrinho» no privado do Cogno e recebe um código só para você. Vale uma vez.'));
    const github = campo('Seu usuário do GitHub (opcional)', h('input', { id: 'j-site-github', name: 'github', autocomplete: 'off', maxlength: '39', placeholder: 'fulano' }),
      h('small', { class: 'campo-nota' }, 'Quando você tiver a sua página de Herói (um fork), ela fica em usuario.github.io.'));
    const campos = { nome, email, faixa, padrinho, github };
    const botao = h('button', { class: 'botao', type: 'submit' }, 'Gerar meu certificado');
    const enviar = async (ev) => {
      ev.preventDefault();
      for (const c of Object.values(campos)) { c.el.classList.remove('ruim'); c.erro.hidden = true; }
      let v = validarAlunoSite(nome.entrada.value, email.entrada.value, Number(faixa.entrada.value));
      const pad = normalizarPadrinho(padrinho.entrada.value);
      const gh = github.entrada.value.trim().replace(/^@+/, '');
      if (!v.erro && pad === null) v = { campo: 'padrinho', erro: /^\s*LIGA/i.test(padrinho.entrada.value)
        ? 'O código do padrinho começa com AFIL-. Peça ao seu padrinho: ele escreve «código de padrinho» no privado do Cogno.'
        : 'O código do padrinho tem este formato: AFIL-7K2M-9QXA. Confira com o seu padrinho.' };
      if (!v.erro && gh && !GITHUB_RE.test(gh)) v = { campo: 'github', erro: 'Escreva só o seu usuário do GitHub, sem @ nem endereço. Exemplo: fulano.' };
      if (v.erro) {
        const c = campos[v.campo];
        c.el.classList.add('ruim');
        c.erro.textContent = v.erro;
        c.erro.hidden = false;
        c.entrada.focus();
        return;
      }
      botao.disabled = true;
      try {
        const dia = hojeLocal();
        const heroi = 'LIGA-' + base32(await codigoEmail(v.email), 30);
        const cert = await tokenAluno(v.email, 0, v.faixa, dia);
        memoria.gravar(ALUNO_SITE, { nome: v.nome, faixa: v.faixa, dia, heroi, cert, padrinho: pad, github: gh });   // o e-mail nao fica guardado
      } catch {
        botao.disabled = false;
        recado('Este navegador não conseguiu gerar o certificado. Abra o site num navegador atualizado.', true);
        return;
      }
      pintarFaixaSite();
      renderEntrar();
    };
    return h('form', { class: 'entrar-form', novalidate: true, onsubmit: enviar }, nome.el, email.el, faixa.el, padrinho.el, github.el, h('div', { class: 'acoes' }, botao));
  }

  function certificadoAlunoSite(al) {
    const crianca = al.faixa === 1;   // ate 12 anos: o WhatsApp pede 13 ou mais
    // O site ainda não lê subida de título: mostra o único que o app conhece hoje (Recruta) e deixa o lugar
    // pronto, no mesmo lugar em que o Certificado de Herói mostra o dele. O Cogno proporá o formato da subida.
    const tituloAluno = 'Recruta';
    // o texto que o aluno cola para o Cogno termina com as linhas do padrinho e, so quando informado, do GitHub
    const linhasMsg = ['Sou ' + al.nome + ' e entrei na Liga Sudoers como Recruta. Meu certificado de aluno: ' + al.cert,
      'Padrinho: ' + (al.padrinho || 'nenhum')];
    if (al.github) linhasMsg.push('GitHub: ' + al.github);
    const mensagem = linhasMsg.join('\n');
    const refazer = () => {
      try { localStorage.removeItem('jornada.' + ALUNO_SITE); } catch { /* modo privado */ }
      pintarFaixaSite();
      renderEntrar();
    };
    return h('div', { class: 'entrar-certificado' },
      h('div', { class: 'cert aluno' }, h('div', { class: 'cert-folha' },
        h('small', { class: 'cert-rotulo' }, 'Certificado de aluno'),
        h('b', { class: 'cert-titulo' }, al.nome),
        h('span', { class: 'cert-meta' }, tituloAluno + ' da Liga Sudoers'),
        h('span', { class: 'cert-quem' }, 'Código de herói ', h('b', null, al.heroi)),
        h('span', { class: 'cert-meta' }, 'desde ' + dataCompleta(al.dia)),
        h('code', { class: 'cert-token' }, al.cert))),
      crianca ? null : h('ol', { class: 'lista-passos entrar-passos' },
        h('li', null, 'Copie a mensagem.'),
        h('li', null, 'Entre no grupo da Liga no WhatsApp.'),
        h('li', null, 'Cole a mensagem no grupo (ou no privado do Oráculo).'),
        h('li', null, COMO_CHEGA + CONVITE_ENTRADA),
        h('li', null, 'Instale a Jornada e faça o cadastro com o mesmo e-mail: é lá que você cola o código de abertura.')),
      AFIL_RE.test(al.padrinho || '') ? null : h('p', { class: 'entrar-aviso' }, 'Os grupos de curso são só por indicação. O seu padrinho escreve «código de padrinho» no privado do Cogno e recebe um código só para você. Vale uma vez.'),
      h('p', { class: 'entrar-mensagem' }, mensagem),
      h('div', { class: 'acoes' },
        h('button', { class: 'botao', type: 'button', onclick: () => copiarParaColar(mensagem, 'Mensagem copiada.') }, 'Copiar mensagem'),
        crianca ? null : linkWhatsapp('botao-2 whatsapp', '💬 Entrar no grupo da Liga')),
      crianca ? h('p', { class: 'entrar-kids' }, 'O grupo da Liga é no WhatsApp, que pede 13 anos ou mais. O canal kids da Liga vem aí. Até lá, guarde o seu certificado e mostre a um responsável.') : null,
      h('button', { class: 'link-discreto', type: 'button', onclick: refazer }, 'Refazer o cadastro'));
  }

  // ------------------------------------------------------ Certificado de Herói no site
  // Quem virou Herói (o padrinho confirmou no Cogno) recebe do Cogno um código de Herói: um BRASAO- do tipo decisão (2), valor 16383.
  // O site lê o código, confere o CRC e que o código de herói dentro dele é o mesmo do cadastro guardado neste
  // navegador, e então mostra o Certificado de Herói, para baixar como imagem. Nada é enviado; o e-mail, quando
  // pedido, fica só neste navegador.
  const HEROI_SITE = 'heroi_site';   // localStorage: jornada.heroi_site
  const heroiSite = () => {
    const a = memoria.ler(HEROI_SITE, null);
    return a && [a.nome, a.heroi, a.dia, a.codigo].every((x) => typeof x === 'string') ? a : null;
  };

  function formHeroi() {
    const al = alunoSite();
    const campo = (rotulo, entrada, ...extra) => {
      const erro = h('p', { class: 'campo-erro', hidden: true });
      return { el: h('label', { class: 'campo' }, h('span', null, rotulo), entrada, ...extra, erro), entrada, erro };
    };
    const codigo = campo('Seu código de Herói (o BRASAO- do Cogno)', h('textarea', { id: 'j-heroi-codigo', class: 'campo-brasao', rows: '2', placeholder: 'BRASAO-…' }));
    const email = al ? null : campo('Seu e-mail', h('input', { id: 'j-heroi-email', type: 'email', autocomplete: 'email', maxlength: '120' }),
      h('small', { class: 'campo-nota' }, 'O mesmo e-mail do seu cadastro na Liga: é dele que vem o seu código de herói. Fica só neste navegador; nada é enviado.'));
    const campos = email ? { codigo, email } : { codigo };
    const botao = h('button', { class: 'botao', type: 'submit' }, 'Gerar meu Certificado de Herói');
    const falhar = (c, msg) => { c.el.classList.add('ruim'); c.erro.textContent = msg; c.erro.hidden = false; c.entrada.focus(); };
    const enviar = async (ev) => {
      ev.preventDefault();
      for (const c of Object.values(campos)) { c.el.classList.remove('ruim'); c.erro.hidden = true; }
      const info = lerBrasao(codigo.entrada.value);
      if (info.erro) return falhar(codigo, info.erro);
      if (!ehCodigoHeroi(info)) return falhar(codigo, 'Este código não é um código de Herói. O código de Herói é o que o Cogno mandou no seu privado quando você virou Herói (começa com BRASAO-).');
      let esperado;
      if (al) { esperado = al.heroi; } else {
        const e = normalizarEmail(email.entrada.value);
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e) || [...e].length > 120) return falhar(email, 'Este e-mail não parece completo. Exemplo: ana.souza@email.com');
        try { esperado = 'LIGA-' + base32(await codigoEmail(e), 30); } catch { return falhar(codigo, 'Este navegador não conseguiu conferir o código.'); }
      }
      const heroi = 'LIGA-' + base32(info.email, 30);
      if (heroi !== esperado) return falhar(codigo, 'Este código de Herói é de outro código de herói, não o do seu cadastro. Confira o e-mail do cadastro e use o código que o Cogno mandou no seu privado.');
      botao.disabled = true;
      const lista = await lerHerois();
      const reg = Array.isArray(lista) ? lista.find((x) => x.codigo === heroi) : null;
      // o AFIL- do cadastro e um codigo de uso unico, nao diz quem e o padrinho: sem o registro, o certificado nao fala dele
      const doCadastro = (al && al.padrinho) || '';
      const padrinho = (reg && reg.padrinho) || (PADRINHO_RE.test(doCadastro) ? doCadastro : '');
      const semNome = !padrinho && !!doCadastro;
      const padNome = padrinho ? (((Array.isArray(lista) && lista.find((x) => x.codigo === padrinho)) || {}).nome || padrinho) : '';
      const limpo = (codigo.entrada.value.match(/BRASAO-[0-9A-Za-z]+/i) || [''])[0].toUpperCase();
      memoria.gravar(HEROI_SITE, { nome: (reg && reg.nome) || (al && al.nome) || heroi, titulo: (reg && reg.titulo) || '', padrinho, padNome, semNome, heroi, dia: hojeLocal(), codigo: limpo });
      renderCertificadoHeroi();
    };
    return h('form', { class: 'entrar-form', novalidate: true, onsubmit: enviar }, codigo.el, email ? email.el : null, h('div', { class: 'acoes' }, botao));
  }

  async function imagemCertificadoHeroi(hc) {
    const W_ = 1400, H_ = 990;
    const cv = h('canvas', { width: W_, height: H_ });
    const g = cv.getContext('2d');
    const mono = 'ui-monospace, "DejaVu Sans Mono", monospace', sans = 'system-ui, "DejaVu Sans", sans-serif';
    const fundo = g.createRadialGradient(W_ / 2, 300, 0, W_ / 2, 300, 1000);
    fundo.addColorStop(0, '#0d3320'); fundo.addColorStop(0.6, '#04100a'); fundo.addColorStop(1, '#020A05');
    g.fillStyle = fundo; g.fillRect(0, 0, W_, H_);
    const simbolos = 'ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉ01234567890$_<>{}=+*';
    g.font = '18px ' + mono;
    for (let x = 14, i = 0; x < W_; x += 30, i++) {
      const n = 4 + (i * 7) % 9;
      for (let k = 0, y = ((i * 89) % 520) - 60; k < n; k++, y += 24) {
        g.fillStyle = 'rgba(61, 255, 143, ' + (0.02 + 0.06 * k / n).toFixed(3) + ')';
        g.fillText(simbolos[(i * 5 + k * 3) % simbolos.length], x, y);
      }
    }
    g.strokeStyle = '#2a6e48'; g.lineWidth = 3; g.strokeRect(24, 24, W_ - 48, H_ - 48);
    g.strokeStyle = '#3DFF8F'; g.lineWidth = 1.5; g.strokeRect(40, 40, W_ - 80, H_ - 80);
    g.lineWidth = 5;
    for (const [x, y, dx, dy] of [[40, 40, 1, 1], [W_ - 40, 40, -1, 1], [40, H_ - 40, 1, -1], [W_ - 40, H_ - 40, -1, -1]]) {
      g.beginPath(); g.moveTo(x, y + dy * 60); g.lineTo(x, y); g.lineTo(x + dx * 60, y); g.stroke();
    }
    g.textAlign = 'center';
    g.fillStyle = '#3DFF8F'; g.font = '22px ' + mono; g.fillText('L I G A   S U D O E R S', W_ / 2, 112);
    g.save(); g.shadowColor = 'rgba(61, 255, 143, .8)'; g.shadowBlur = 24;
    g.fillStyle = '#E8FFF0'; g.font = 'bold 58px ' + mono; g.fillText('CERTIFICADO DE HERÓI', W_ / 2, 190);
    g.restore();
    g.fillStyle = '#9cc7ad'; g.font = '26px ' + sans; g.fillText('A Liga Sudoers reconhece', W_ / 2, 262);
    g.fillStyle = '#E8FFF0'; g.font = 'bold 56px ' + sans; g.fillText(linhasQueCabem(g, hc.nome, W_ - 240, 1)[0], W_ / 2, 334);
    g.fillStyle = '#3DFF8F'; g.font = '26px ' + mono; g.fillText('Herói da Liga Sudoers · ' + hc.heroi, W_ / 2, 380);
    g.fillStyle = '#9cc7ad'; g.font = '26px ' + sans; g.fillText('com o título de', W_ / 2, 442);
    g.save(); g.fillStyle = '#FFD166'; g.font = 'bold 54px ' + mono; g.shadowColor = 'rgba(255, 209, 102, .7)'; g.shadowBlur = 22;
    const titulo = linhasQueCabem(g, (hc.titulo || 'Herói da Liga').toUpperCase(), W_ - 260, 2);
    titulo.forEach((l, i) => g.fillText(l, W_ / 2, 506 + i * 54));
    g.restore();
    const y = 506 + titulo.length * 54 + 4;
    g.fillStyle = '#c8e6d4'; g.font = '24px ' + sans;
    g.fillText(hc.padrinho ? ('Apadrinhado por ' + (hc.padNome || hc.padrinho) + '.') : 'Herói da Liga Sudoers.', W_ / 2, y);
    g.fillText('Reconhecido em ' + dataCompleta(hc.dia) + '.', W_ / 2, y + 36);
    g.strokeStyle = '#2a6e48'; g.lineWidth = 2; g.fillStyle = 'rgba(61, 255, 143, .06)';
    g.fillRect(410, 786, 580, 112); g.strokeRect(410, 786, 580, 112);
    g.fillStyle = '#78AA8C'; g.font = '18px ' + mono; g.fillText('CÓDIGO DE HERÓI (BRASAO-)', W_ / 2, 818);
    g.fillStyle = '#E8FFF0'; g.font = 'bold 23px ' + mono; g.fillText(hc.codigo, W_ / 2, 862);
    g.fillStyle = '#78AA8C'; g.font = '17px ' + sans; g.fillText('Código de Herói emitido pelo Cogno, o Oráculo da Liga.', W_ / 2, 888);
    return cv;
  }

  async function baixarCertificadoHeroi(hc) {
    const cv = await imagemCertificadoHeroi(hc);
    const a = h('a', { href: cv.toDataURL('image/png'), download: 'certificado-heroi.png' });
    document.body.append(a); a.click(); a.remove();
  }

  function certificadoHeroiSite(hc) {
    const refazer = () => {
      try { localStorage.removeItem('jornada.' + HEROI_SITE); } catch { /* modo privado */ }
      renderCertificadoHeroi();
    };
    return h('div', { class: 'entrar-certificado' },
      h('div', { class: 'cert heroi' }, h('div', { class: 'cert-folha' },
        h('small', { class: 'cert-rotulo' }, 'Certificado de Herói'),
        h('b', { class: 'cert-titulo' }, hc.nome),
        h('span', { class: 'cert-meta' }, hc.titulo ? hc.titulo + ' · Herói da Liga Sudoers' : 'Herói da Liga Sudoers'),
        h('span', { class: 'cert-quem' }, 'Código de herói ', h('b', null, hc.heroi)),
        hc.semNome ? null : h('span', { class: 'cert-meta' }, hc.padrinho ? 'Apadrinhado por ' + (hc.padNome || hc.padrinho) : 'Sem padrinho'),
        h('span', { class: 'cert-meta' }, 'Herói desde ' + dataCompleta(hc.dia)),
        h('code', { class: 'cert-token' }, hc.codigo))),
      h('div', { class: 'acoes' },
        h('button', { class: 'botao', type: 'button', onclick: () => baixarCertificadoHeroi(hc).catch(() => recado('Este navegador não gerou a imagem. Tente num navegador atualizado.', true)) }, 'Baixar como imagem'),
        h('a', { class: 'botao-2', href: '#/herois', style: 'text-decoration:none' }, 'A Galeria dos Heróis')),
      h('button', { class: 'link-discreto', type: 'button', onclick: refazer }, 'Refazer'));
  }

  function renderCertificadoHeroi() {
    document.title = 'Certificado de Herói · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'Certificado de Herói'));
    E.doc = null;
    const hc = heroiSite();
    const topo = h('div', { class: 'heroi liga-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('img', { class: 'liga-logo', src: 'logo.jpg', alt: 'Sudoers AI', width: '72', height: '72' }),
      h('h1', null, 'Certificado de Herói'),
      hc ? null : h('p', { class: 'abre' }, 'Para virar Herói da Liga você precisa já ter o título 1 ou mais, como Aspirante (de Iniciante em diante), e ter a aprovação do seu padrinho: o Cogno confirma, libera os grupos de curso e responde com o seu código de Herói (começa com BRASAO-). Cole o código aqui para gerar o seu Certificado de Herói.'));
    const raiz = h('div', { class: 'trabalho entrar' }, topo, hc ? certificadoHeroiSite(hc) : formHeroi(), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
    const primeiro = raiz.querySelector('textarea, input');
    if (primeiro) primeiro.focus();
  }

  // ------------------------------------------------------------ navegacao
  async function recarregarInicio() {
    try { E.inicio = await api('GET', 'inicio'); } catch { return; }
    for (const r of T.mapa.values()) pintarAba(r);
    const rota = lerRota();
    if (rota.tela === 'inicio') renderInicio();
    else if (rota.tela === 'trabalho') renderTrabalho(rota);
    else if (rota.tela === 'disciplina' && !E.doc) navegar();     // estava na tela "instalar esta disciplina"
    carregarResumo();   // o curso recém-instalado entra no caminho da tela inicial sem recarregar a página
  }

  // ------------------------------------------------------ cronologia da jornada
  // A linha do tempo da Jornada, no app e no site. Os marcos ficam nesta lista, do mais antigo ao mais
  // recente: para acrescentar um novo, basta uma linha. video: id do YouTube (botao Assistir); github:
  // repositorio em sudoers-ai (botao Ver no GitHub). A foto do comeco abre a pagina, sem ano.
  const FOTO_CRONOLOGIA = 'O começo de tudo. Um menino, um computador e a curiosidade de saber como ele funciona.';
  // A linha do tempo da Jornada, no app e no site, contada como uma jornada do herói: cinco capitulos, do mundo
  // comum ao retorno com o elixir. Cada capitulo tem a sua lista de itens; cada item traz uma lista de links
  // [rotulo, endereco], lado a lado: o endereco pode ser externo (abre noutra aba) ou interno (comeca com #).
  // O capitulo com foto: true mostra a foto do comeco logo apos o seu cabecalho.
  const vid = (id) => 'https://www.youtube.com/watch?v=' + id;
  const CRONOLOGIA = [
    { capitulo: 'Capítulo 1', titulo: 'O mundo comum', periodo: 'anos 90 a 2010', foto: true, itens: [
      { data: '2010', titulo: 'O primeiro artigo', frase: 'O primeiro artigo sobre PostgreSQL sai na revista SQL Magazine, edição 66: técnicas de tuning para melhorar o desempenho do banco.', links: [['Ler o artigo', 'https://drive.google.com/file/d/0B8mb7AhIjT51YW1GMU91THZpb3c/preview']] },
    ] },
    { capitulo: 'Capítulo 2', titulo: 'O chamado', periodo: '2013 a 2015', itens: [
      { data: '2013–2015', titulo: 'A conversa vira aula', frase: 'Começa a conversa sobre dados em público. Em 2014, o primeiro vídeo, sobre replicação no PostgreSQL; em 2015, a palestra no FISL16.', links: [['O primeiro vídeo', vid('Vf8Lak0nZKo')], ['O FISL16', vid('-7AozbMamqI&t=2635s')]] },
      { data: '2015', titulo: 'Nasce a Sudoers', frase: 'Consultoria, mentoria e treinamentos em dados, com um jeito próprio de ensinar: a prática primeiro.', links: [['Assistir', vid('sTVH6keqFyQ')]] },
    ] },
    { capitulo: 'Capítulo 3', titulo: 'As provações', periodo: '2016 a 2025', itens: [
      { data: '2016–2018', titulo: 'Dados de verdade, em muitos setores', frase: 'Governo e universidade, com PostgreSQL e PostGIS para uma cidade que começava a usar dados geográficos; depois alimentação, tecnologia, transporte por aplicativo e mídia.' },
      { data: '2021', titulo: 'O livro', frase: 'Sai Data Processing and Modeling with Hadoop, em inglês, que entra na lista dos melhores livros de Hadoop da BookAuthority.' },
      { data: '2021–2025', titulo: 'Agronegócio e finanças', frase: 'Uma base de dados confiável para a automação agrícola com IA. Depois, quatro anos no setor financeiro: engenheiro de dados, finalista do Prêmio Brasil Referência em Dados em 2023 e, por fim, 22 modelos de crédito migrados e implantados no Databricks.', links: [['O prêmio', vid('0_pCw54WT90&t=335s')], ['Os modelos de crédito', vid('RlaFzdT26eE')]] },
    ] },
    { capitulo: 'Capítulo 4', titulo: 'O caminho de volta', periodo: '2019 a 2025', itens: [
      { data: 'Set 2019', titulo: 'Nasce o Talk Sudoers', frase: 'O primeiro vídeo do canal: "O dia a dia do engenheiro de dados".', links: [['Assistir', vid('_gsOhpSoBwQ')]] },
      { data: '2020', titulo: 'O ano das aulas', frase: 'O primeiro curso, Montando seu Data Lake, e depois SQL Básico, PostgreSQL Administração e Backup: mais de 60 aulas gratuitas. Em novembro começa a série Jornada Engenheiro de Dados.', links: [['O primeiro curso', vid('sk0euF0_c3E')], ['A Jornada', vid('AXk_OtuqO8E')]] },
      { data: '2022', titulo: 'A Jornada ganha nome', frase: 'Cursos completos de Data Lake e de Replicação no PostgreSQL, e o lançamento da Jornada Engenheiro de Dados.', links: [['O lançamento', vid('K60J-nMP028')]] },
      { data: '2024–2025', titulo: 'Do MLOps ao Mapa', frase: 'MLflow e Databricks no canal, as trilhas de Linux e Python, o Mapa da Engenharia de Dados e A Guerra dos Dados, a busca pelo novo Mestre dos Dados.', links: [['O Mapa', vid('5kRAXMmogT4')], ['A Guerra dos Dados', vid('jGAaCVwtJ60')]] },
    ] },
    { capitulo: 'Capítulo 5', titulo: 'O retorno com o elixir', periodo: '2026', itens: [
      { data: 'Abr–Out 2026', titulo: 'Um repositório por disciplina', frase: 'Do liga_sudoers ao jornada_dados, e depois NoSQL, SQL, Modelagem, Database Engineer e System Design: cada disciplina roda na sua máquina, 100% em Docker.', links: [['Ver no GitHub', 'https://github.com/sudoers-ai']] },
      { data: 'Jun–Dez 2026', titulo: 'Mais de 200 aulas novas', frase: 'Do transacional ao big data, Ciência de Dados e Machine Learning, DBRE com PostgreSQL e NoSQL na Prática.', links: [['Do transacional ao big data', vid('ynrL9EMXX5A')], ['Ciência de Dados', vid('OXYIyYiO1Dw')], ['DBRE', vid('oD7z6PWY4Hg')], ['NoSQL', vid('t1CZ05n-Zn0')]] },
      { data: 'Jul 2026', titulo: 'A saga', frase: 'O Despertar do Bit e A História do Bit chegam ao YouTube: a história dos dados, da tábua de argila aos agentes.', links: [['Assistir', vid('VRCMEM_8PVQ')]] },
      { data: 'Dez 2026', titulo: 'A Jornada ganha casa', frase: 'O app da Jornada, o repositório de MLOps, o site e a sala do Oráculo e, em 17/12, a entrada na Liga pelo site, com o certificado de aluno.', links: [['Ver no GitHub', 'https://github.com/sudoers-ai/jornada_app'], ['Entrar na Liga', SITE ? '#/entrar' : SITE_JORNADA + '#/entrar']] },
    ] },
  ];
  const CRONOLOGIA_ITENS = CRONOLOGIA.reduce((n, c) => n + c.itens.length, 0);

  /** O cartão do capítulo 6 (no topo da Cronologia, o prólogo, e no Mapa): apagado, em tom de bloqueio e sem clique para quem não tem permissão
   *  (é sempre assim com o interruptor desligado); para o Mestre dos Dados, com o capítulo ligado, vira o link da página. */
  function cartaoCapitulo5(titulo, rotulo, classe) {
    const liberado = !!(E.inicio && E.inicio.linhagem && E.inicio.linhagem.liberada);
    const corpo = [
      rotulo ? h('small', { class: 'c5-rotulo' }, rotulo) : null,
      h('b', { class: 'c5-titulo' }, h('span', { class: 'c5-icone', 'aria-hidden': 'true' }, liberado ? CAP5.iconeLiberado : CAP5.icone), ' ',
        h('span', { class: 'c5-texto', 'data-texto': titulo }, titulo)),
      h('code', { class: 'c5-saida' }, liberado ? CAP5.liberado : CAP5.negado()),
    ];
    const cls = 'c5-cartao ' + classe + (liberado ? ' liberado' : ' bloqueado');
    return liberado ? h('a', { class: cls, href: CAP5.rota }, corpo)
      : h('div', { class: cls, role: 'note', 'aria-disabled': 'true' }, corpo);
  }

  /** A página do capítulo 6: as 5 Eras da Linhagem, lidas do servidor (linhagem.json) só quando a pessoa pode abrir. */
  async function renderCapitulo5() {
    if (!(E.inicio && E.inicio.linhagem && E.inicio.linhagem.liberada)) { location.hash = '#/'; return; }
    let dados;
    try { dados = await api('GET', 'linhagem'); } catch { location.hash = '#/'; return; }
    if (E.rota.tela !== 'capitulo6') return;
    document.title = CAP5.titulo + ' · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, CAP5.titulo));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi crono-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · ' + CAP5.capitulo),
      h('h1', null, CAP5.titulo),
      h('p', { class: 'crono-sub' }, CAP5.linhagem));
    const selos = dados.selos || {};
    const item = (it) => h('li', { class: 'crono-marco linhagem-item ' + (it.tipo === 'historia' ? 'historia' : 'lenda') },
      h('span', { class: 'linhagem-selo' }, (selos[it.tipo === 'historia' ? 'historia' : 'lenda']) || ''),
      h('div', { class: 'crono-corpo' }, it.titulo ? h('b', { class: 'crono-titulo' }, it.titulo) : null, h('p', null, it.texto || '')));
    const era = (e, i) => [
      i === (dados.eras || []).length - 1 && dados.continua
        ? h('li', { class: 'linhagem-continua' }, h('a', { href: '#/cronologia' }, dados.continua)) : null,
      h('li', { class: 'crono-capitulo linhagem-era' }, h('h2', { class: 'crono-cap-titulo' }, e.titulo),
        e.texto ? h('p', { class: 'linhagem-texto' }, e.texto) : null),
      (e.itens || []).map(item)];
    const raiz = h('div', { class: 'trabalho cronologia linhagem', dataset: { eras: String((dados.eras || []).length) } },
      topo, h('ol', { class: 'crono-marcos' }, (dados.eras || []).map(era)), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  /** A pagina Cronologia: a jornada do herói em cinco capitulos (a foto do comeco entra no primeiro), numa so linha do tempo, e o fecho do Cogno como mentor. */
  function renderCronologia() {
    document.title = 'A Cronologia da Jornada · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'A Cronologia da Jornada'));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi crono-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · a linha do tempo'),
      h('h1', null, 'A Cronologia da Jornada'),
      h('p', { class: 'crono-sub' }, 'Uma jornada do herói: do mundo comum ao retorno com o elixir.'));
    const foto = h('figure', { class: 'crono-foto' },
      h('img', { src: 'img/comeco.jpg', alt: FOTO_CRONOLOGIA, width: '900', height: '842' }),
      h('figcaption', null, h('span', { class: 'crono-foto-data' }, 'Anos 90'), FOTO_CRONOLOGIA));
    const umLink = ([rotulo, href]) => href.startsWith('#')
      ? h('a', { class: 'crono-link', href }, rotulo)
      : fora(href, rotulo);
    const item = (it) => h('li', { class: 'crono-marco' },
      h('span', { class: 'crono-data' }, it.data),
      h('div', { class: 'crono-corpo' },
        h('b', { class: 'crono-titulo' }, it.titulo),
        h('p', null, it.frase),
        it.links && it.links.length ? h('div', { class: 'crono-links' }, it.links.map(umLink)) : null));
    const capitulo = (c, i) => h('li', { class: 'crono-capitulo' },
      h('span', { class: 'crono-cap-rotulo' }, 'CAPÍTULO ' + (i + 1)),
      h('h2', { class: 'crono-cap-titulo' }, c.titulo),
      h('span', { class: 'crono-cap-periodo' }, c.periodo));
    const marcos = h('ol', { class: 'crono-marcos' },
      CRONOLOGIA.map((c, i) => [capitulo(c, i), c.foto ? h('li', { class: 'crono-foto-li' }, foto) : null, c.itens.map(item)]));
    const fecho = h('section', { class: 'crono-fecho' },
      h('span', { class: 'crono-data' }, 'AGORA · O MENTOR DO PRÓXIMO HERÓI'),
      h('h2', { class: 'crono-fecho-titulo' }, 'O Cogno, o Oráculo da Liga'),
      h('p', null, 'Toda jornada do herói tem um mentor. Tudo o que veio antes cabe num guia: uma inteligência artificial feita pela Sudoers em 2026, que atende no grupo da Liga, confere cada passo da sua jornada e, no fim, reconhece o novo Mestre dos Dados. A próxima etapa é sua.'),
      h('a', { class: 'botao', href: '#/liga/oraculo', style: 'text-decoration:none' }, 'Conhecer o Oráculo ▶'));
    const raiz = h('div', { class: 'trabalho cronologia', dataset: { marcos: String(CRONOLOGIA_ITENS), capitulos: String(CRONOLOGIA.length) } }, topo, cartaoCapitulo5(CAP5.linhagem, null, 'c5-linhagem'), marcos, fecho, criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  // ------------------------------------------------------ mapa da jornada
  // O Mapa da Jornada: a mesma jornada do herói da Cronologia, mas aplicada aos cursos. Cada capítulo reúne os
  // cursos de um módulo (1 = O chamado; 2 e 3 = As provações; 4 = O caminho de volta; o projeto final = O retorno
  // com o elixir). Os textos de vitrine vêm do campo "jornada" de cada disciplina no catalogo.json; capítulo sem
  // curso pronto mostra uma linha discreta. Nada de nome técnico aqui, só o nome oficial em letra menor.
  // Os cartões "em breve" do Mapa: as disciplinas da Fase 3 ainda sem repositório, lidas de
  // jornada/web/mapa_em_breve.json — um arquivo à parte, nunca o catalogo.json (de que o Cogno
  // depende). Cada cartão traz só o nome de jornada, a frase do obstáculo e o nome oficial (letra
  // menor), com o selo "em breve" e sem link. O campo "modulo" segue a mesma convenção dos capítulos
  // (5 = projeto final). Carregado uma vez; se o id entrar no catálogo, o cartão "em breve" some.
  let _emBreveJornada = null;
  // mapa_em_breve.json tem a vitrine (nome de jornada, obstáculo) dos cursos "em breve", à parte do catalogo.json;
  // carregamos uma vez e juntamos ao item "em breve" pelo id, para o Mapa e a página do obstáculo mostrarem o mesmo
  // que os cursos do catálogo. Sem o arquivo, os cartões em breve ficam só com o que veio do catálogo.
  async function carregarEmBreveJornada() {
    if (_emBreveJornada) return _emBreveJornada;
    _emBreveJornada = {};
    try {
      const resp = await fetch(new URL(versao('mapa_em_breve.json'), location.href));
      if (!resp.ok) return _emBreveJornada;
      const dados = await resp.json();
      for (const c of (dados && dados.cartoes) || []) {
        if (!c || !c.id) continue;
        const j = {};
        for (const k of ['nome', 'obstaculo', 'promessa', 'aprende', 'problemas']) if (c[k]) j[k] = c[k];
        _emBreveJornada[c.id] = j;
        MAPA_BREVE[c.id] = c;   // a vitrine dos cursos em breve usa as etapas daqui para o teto de tokens
      }
    } catch (e) { /* sem o arquivo, segue só com o catálogo */ }
    return _emBreveJornada;
  }
  /** Um item "em breve" (de E.inicio.em_breve) com a vitrine do mapa_em_breve.json juntada pelo id. */
  function itemEmBreve(e) {
    const j = _emBreveJornada && _emBreveJornada[e.id];
    return Object.assign({ emBreve: true }, e, j ? { jornada: j } : {});
  }

  const FRASE_ORDEM = 'Na Liga, os cursos abrem um por vez, nesta ordem: Primeiros Passos, SQL do zero, Python do zero e Linux do zero. O certificado de conclusão de um abre o próximo. Os outros cursos ainda não abrem nesta fase.';

  // Os capítulos do Mapa (a jornada do herói). O conteúdo é a mesma trilha da visão por perfis, só agrupada
  // por capítulo: o índice 0 (que a tela mostra como Capítulo 1) são os gratuitos (a trilha Fundamentos); de 1 a 4 (telas 2 a 5), os cursos pelo módulo do programa.
  const MAPA_CAPITULOS = [
    { titulo: 'O mundo comum', descricao: 'Os cursos gratuitos, por onde todo mundo começa — antes do chamado.', gratuito: true },
    { titulo: 'O chamado', descricao: 'Módulo 1: os primeiros passos de cada carreira, do dado ao primeiro resultado.', modulos: [1] },
    { titulo: 'As provações', descricao: 'Módulo 2: processar, escalar e tirar valor dos dados.', modulos: [2] },
    { titulo: 'O caminho de volta', descricao: 'Módulo 3: tempo real, integração, confiabilidade e IA em produção.', modulos: [3] },
    { titulo: 'O retorno com o elixir', descricao: 'Módulo 4: IA aplicada, o storytelling e os projetos finais.', modulos: [4] },
  ];

  /** Os capítulos do Mapa como grupos {t, itens} para o painelGrupos: os mesmos cursos da trilha, agrupados
   *  por capítulo. O capítulo 0 segue a ordem da trilha Fundamentos; os demais, a ordem do programa (DE, DS). */
  function mapaCapitulos() {
    const todas = E.inicio.disciplinas || [];
    const breves = (E.inicio.em_breve || []).map(itemEmBreve);
    const achar = (id) => todas.find((d) => d.id === id) || breves.find((e) => e.id === id);
    const fund = (E.inicio.trilhas || []).find((t) => t.id === 'fundamentos');
    const ordem = (x) => { const m = (x.sigla || '').match(/^(D[ES])\s*(\d+)/); return m ? (m[1] === 'DE' ? 0 : 1) * 1000 + Number(m[2]) : 9999; };
    const porModulo = (mods) => [...todas.filter((d) => d.modulo && mods.includes(d.modulo)),
      ...breves.filter((e) => e.modulo && mods.includes(e.modulo))].sort((a, b) => ordem(a) - ordem(b));
    return MAPA_CAPITULOS.map((c, i) => ({
      t: { id: 'cap' + i, cap: i, titulo: c.titulo, descricao: c.descricao },
      itens: c.gratuito ? (fund ? fund.disciplinas.map(achar).filter(Boolean) : []) : porModulo(c.modulos),
    }));
  }

  /** Acha um curso do Mapa pelo id, no ar ou em breve (para a página do obstáculo). */
  function acharCurso(id) {
    return (E.inicio.disciplinas || []).find((d) => d.id === id)
      || (E.inicio.em_breve || []).map(itemEmBreve).find((e) => e.id === id)
      || null;
  }

  /** A página #/mapa: o Mapa inteiro, com todos os capítulos abertos (os links dos READMEs levam aqui). */
  function renderMapa(rota) {
    if (rota.curso) { renderMapaCurso(acharCurso(rota.curso)); return; }
    document.title = 'O Mapa da Jornada · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'O Mapa da Jornada'));
    E.doc = null;
    renderComandos(null);
    const capitulos = mapaCapitulos();
    const noAr = capitulos.reduce((s, c) => s + c.itens.filter((d) => !d.emBreve).length, 0);
    const breve = capitulos.reduce((s, c) => s + c.itens.filter((d) => d.emBreve).length, 0);
    const topo = h('div', { class: 'heroi liga-heroi crono-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · a jornada de obstáculos'),
      h('h1', null, 'O Mapa da Jornada'),
      h('p', { class: 'crono-sub' }, 'Cada curso é um obstáculo a vencer, do mundo comum ao retorno com o elixir.'),
      h('p', { class: 'mapa-ordem' }, FRASE_ORDEM),
      h('p', { class: 'mapa-como' }, h('a', { href: '#/como' }, 'Como a Jornada funciona ▶')));
    const raiz = h('div', { class: 'trabalho cronologia mapa', dataset: { cursos: String(noAr), breve: String(breve) } },
      topo, painelGrupos(capitulos, { mapa: true }), criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  /** Um obstáculo aberto: o que o aluno aprende, os problemas que resolve e o botão para o passo a passo (técnico). */
  function renderMapaCurso(d) {
    if (!d) { location.hash = '#/mapa'; return; }
    const j = d.jornada || null;
    const titulo = (j && j.nome) || d.titulo;
    document.title = titulo + ' · O Mapa da Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'),
      h('a', { href: '#/mapa' }, 'O Mapa da Jornada'), h('span', { class: 'sep' }, '/'), h('span', null, titulo));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi crono-heroi mapa-curso-topo' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'Um obstáculo da jornada'),
      h('h1', null, titulo),
      h('p', { class: 'crono-sub' }, (j && j.obstaculo) || d.resumo),
      h('span', { class: 'mapa-cartao-oficial' }, d.titulo));
    const lista = (titulo, itens, cls) => h('section', { class: 'mapa-lista ' + cls },
      h('h2', null, titulo),
      h('ul', null, itens.map((t) => h('li', null, t))));
    // os problemas vem agrupados por nivel (os 9 chamados do curso), em linguagem de negocio
    const NIVEIS_PROB = [['Júnior', 'junior'], ['Pleno', 'pleno'], ['Sênior', 'senior']];
    const pr = (j && j.problemas) || {};
    const temProblemas = NIVEIS_PROB.some(([, k]) => (pr[k] || []).length);
    const temAprende = !!(j && Array.isArray(j.aprende) && j.aprende.length);
    const problemas = () => h('section', { class: 'mapa-lista mapa-problemas' },
      h('h2', null, 'Os problemas que você resolve'),
      NIVEIS_PROB.map(([rot, k]) => (pr[k] || []).length ? h('div', { class: 'mapa-nivel' },
        h('h3', null, rot),
        h('ul', null, pr[k].map((t) => h('li', null, t)))) : null));
    // a chamada do topo é o MESMO cartão da trilha (perfis): instalar, abrir, o passo a passo e o estado
    const chamada = h('div', { class: 'mapa-curso-chamada' }, d.emBreve ? cartaoEmBreve(d, { semVitrine: true }) : cartao(d, { semVitrine: true }));
    // a vitrine do obstaculo: a caixa de tokens, a trilha e os chamados por nivel, ja abertos (as mesmas pecas do Meu trabalho)
    const vitrine = h('div', { class: 'mapa-vitrine' });
    montarVitrineObstaculo(d, vitrine);
    const corpo = h('div', { class: 'mapa-curso-corpo' },
      j && j.promessa ? h('p', { class: 'mapa-promessa' }, j.promessa) : null,
      chamada,
      temAprende ? lista('O que você aprende', j.aprende, 'mapa-aprende') : null,
      h('h2', { class: 'mapa-vitrine-titulo' }, 'Os problemas que você resolve'),
      vitrine,
      d.emBreve ? null : h('a', { class: 'botao-2 mapa-botao', href: '#/d/' + encodeURIComponent(d.id), style: 'text-decoration:none' }, 'Ver o passo a passo ▶'));
    const raiz = h('div', { class: 'trabalho cronologia mapa mapa-curso' }, topo, corpo, criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
  }

  // ------------------------------------------------------ como a jornada funciona
  // A página "Como a Jornada funciona" monta a partir de jornada/web/como_funciona.md, o mesmo arquivo que o site
  // publica na raiz para o Cogno ler. Leitor mínimo de Markdown (## ### títulos, parágrafos, listas com "- " e
  // **negrito**), construído em nós do DOM, sem biblioteca nova e sem innerHTML. Sem nada técnico, sem segredo.
  function mdParaNos(texto) {
    const linhas = String(texto).replace(/\r\n/g, '\n').split('\n');
    const inline = (s) => s.split(/\*\*/).map((t, k) => (k % 2 ? h('strong', null, t) : t));
    const nos = [];
    let i = 0;
    while (i < linhas.length) {
      const l = linhas[i];
      if (!l.trim()) { i++; continue; }
      if (l.startsWith('### ')) { nos.push(h('h3', null, ...inline(l.slice(4)))); i++; continue; }
      if (l.startsWith('## ')) { nos.push(h('h2', null, ...inline(l.slice(3)))); i++; continue; }
      if (l.startsWith('# ')) { nos.push(h('h1', null, ...inline(l.slice(2)))); i++; continue; }
      if (l.startsWith('- ')) {
        const itens = [];
        while (i < linhas.length && linhas[i].startsWith('- ')) { itens.push(h('li', null, ...inline(linhas[i].slice(2)))); i++; }
        nos.push(h('ul', null, itens));
        continue;
      }
      if (l.startsWith('|')) {
        const tab = [];
        while (i < linhas.length && linhas[i].startsWith('|')) { tab.push(linhas[i]); i++; }
        const cels = (linha) => linha.replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
        const sep = (linha) => /-/.test(linha) && /^[\s:|-]+$/.test(linha.replace(/^\||\|$/g, ''));
        const corpo = tab.filter((x) => !sep(x));
        if (corpo.length) {
          const [cab, ...resto] = corpo;
          nos.push(h('table', { class: 'md-tabela' },
            h('thead', null, h('tr', null, cels(cab).map((c) => h('th', null, ...inline(c))))),
            h('tbody', null, resto.map((r) => h('tr', null, cels(r).map((c) => h('td', null, ...inline(c))))))));
        }
        continue;
      }
      const buf = [l];
      i++;
      while (i < linhas.length && linhas[i].trim() && !/^(#{1,3} |- )/.test(linhas[i])) { buf.push(linhas[i]); i++; }
      nos.push(h('p', null, ...inline(buf.join(' '))));
    }
    return nos;
  }

  /** A página "Como a Jornada funciona": lê o Markdown publicado e o mostra no visual da Cronologia. */
  function renderComo() {
    document.title = 'Como a Jornada funciona · Jornada';
    $('j-lateral').hidden = true;
    $('j-migalhas').replaceChildren(h('span', { class: 'sep' }, '/'), h('span', null, 'Como a Jornada funciona'));
    E.doc = null;
    renderComandos(null);
    const topo = h('div', { class: 'heroi liga-heroi crono-heroi' }, h('canvas', { class: 'chuva', 'aria-hidden': 'true' }),
      h('p', { class: 'sobre' }, 'A Liga Sudoers · o guia'),
      h('h1', null, 'Como a Jornada funciona'),
      h('p', { class: 'crono-sub' }, 'Como o seu esforço vira título, tokens e insígnias.'));
    const corpo = h('div', { class: 'como-corpo' }, h('p', { class: 'como-carregando' }, 'Carregando…'));
    const raiz = h('div', { class: 'trabalho cronologia mapa como-pagina' }, topo, corpo, criador());
    $('j-principal').replaceChildren(raiz);
    $('j-principal').scrollTop = 0;
    chuva(topo.querySelector('canvas'));
    fetch(new URL(versao('como_funciona.md'), location.href)).then((resp) => (resp.ok ? resp.text() : Promise.reject(resp.status)))
      .then((t) => {
        const nos = mdParaNos(t);
        if (nos[0] && nos[0].tagName === 'H1') nos.shift();
        corpo.replaceChildren(...nos);
      })
      .catch(() => corpo.replaceChildren(h('p', null, 'Não consegui carregar o guia agora. Recarregue a página para tentar de novo.')));
  }

  function navegar() {
    if (!E.inicio) return;
    const antes = E.rota;
    E.rota = lerRota();
    // entrar numa disciplina pela tela inicial: a chuva de codigo cobre a tela, e a disciplina aparece por baixo
    const d = antes && antes.tela === 'inicio' && (E.rota.tela === 'disciplina' || E.rota.tela === 'trabalho') && disciplina(E.rota.id);
    if (d && d.instalada && entrarNaMatrix(d.titulo, desenharRota)) return;
    desenharRota();
  }

  /** Desenha a tela da rota atual. */
  function desenharRota() {
    if (E.rota.tela === 'inicio') renderInicio();
    else if (E.rota.tela === 'trabalho') renderTrabalho(E.rota);
    else if (E.rota.tela === 'moedas') renderMoedas();
    else if (E.rota.tela === 'evoluir') renderEvoluir();
    else if (E.rota.tela === 'liga') renderLiga();
    else if (E.rota.tela === 'entrar') renderEntrar();
    else if (E.rota.tela === 'heroi') renderCertificadoHeroi();
    else if (E.rota.tela === 'cronologia') renderCronologia();
    else if (E.rota.tela === 'capitulo6') renderCapitulo5();
    else if (E.rota.tela === 'mapa') renderMapa(E.rota);
    else if (E.rota.tela === 'como') renderComo();
    else if (E.rota.tela === 'herois') renderHerois(E.rota);
    else renderDisciplina(E.rota);
    atualizarBancada();
  }

  function aoClicarNoConteudo(ev) {
    const botao = ev.target.closest('button[data-acao]');
    if (botao) {
      // o prompt do spark-sql aparece no texto para o aluno saber onde esta, mas nao faz parte do comando
      const codigo = botao.closest('.bloco').querySelector('pre').textContent.replace(/\n+$/, '')
        .replace(/^[ \t]*spark-sql(?: \([\w.]+\))?>[ \t]?/gm, '');
      if (botao.dataset.acao === 'copiar') {
        copiarTexto(codigo).then((ok) => {
          if (!ok) { copiarNaMao(codigo); return; }
          botao.textContent = 'copiado';
          setTimeout(() => { botao.textContent = 'copiar'; }, 1400);
        });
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
    if (SITE) {
      // a faixa do site: o que e esta pagina e o caminho para fazer de verdade
      document.body.classList.add('site');
      // no fork, o qualificador («um Herói…» ou «um aluno…») vem do estado conferido no herois.json; começa vazio
      const faixaQual = HEROI ? h('span', { class: 'faixa-qualificador' }, '') : null;
      if (HEROI) comEstadoFork((e) => { const q = textosFork(e).qual; faixaQual.textContent = q ? ', ' + q : ''; });
      document.querySelector('.topo').after(h('div', { class: 'site-faixa', role: 'note' },
        h('span', null, '👁️ ', h('b', null, 'Site da Jornada.'), HEROI
          ? [' Você está vendo a Jornada de ' + HEROI.nome, faixaQual, '. Aqui nada roda.']
          : ' Você está vendo a Jornada de um Mestre dos Dados, com tudo concluído. Aqui nada roda.'),
        h('a', { class: 'site-entrar', href: '#/entrar' }),
        h('a', { href: rotaEtapa1() }, 'Instale a Jornada na sua máquina ▶'),
        linkWhatsapp('whatsapp', '💬 Entre no grupo da Liga no WhatsApp')));
      pintarFaixaSite();
    }
    $('j-principal').addEventListener('click', aoClicarNoConteudo);
    $('j-lateral').addEventListener('click', aoClicarNoConteudo);
    $('j-alternar-bancada').addEventListener('click', () => {
      E.bancada = $('j-bancada').hidden;
      memoria.gravar('bancada', E.bancada);
      atualizarBancada();
    });
    $('j-novo-terminal').addEventListener('click', () => {
      // na leitura e no Meu trabalho de uma disciplina, o terminal abre na pasta dela
      const d = (E.rota.tela === 'disciplina' || E.rota.tela === 'trabalho') && E.rota.id && disciplina(E.rota.id);
      abrirSessao({ tipo: 'shell', disciplina: d && d.instalada ? d.id : null }).catch((e) => recado(e.message, true));
    });
    const medida = new ResizeObserver(ajustarTerminal);
    medida.observe($('j-telas'));
    medida.observe($('j-telas-saida'));
    window.addEventListener('hashchange', navegar);
    ligarDivisor();
    try {
      E.inicio = await api('GET', 'inicio');
      } catch (e) {
      $('j-principal').replaceChildren(h('div', { class: 'inicio' }, h('p', { class: 'vazio' }, e.message)));
      return;
    }
    await carregarEmBreveJornada();
    navegar();
    ligarEventos();
    ligarNoAr();
    if (!SITE) carregarAmbiente(false);
    if (ehAluno()) carregarResumo();
    carregarMissoes();
    $('j-tutorial').addEventListener('click', tutorial);
    // Voltar: a pilha das telas desta visita; sem tela anterior, volta para o inicio
    const pilha = [location.hash || '#/'];
    let voltando = false;
    const naHome = () => ['', '#', '#/'].includes(location.hash);
    const mostrarVoltar = () => { $('j-voltar').hidden = naHome(); };
    window.addEventListener('hashchange', () => {
      if (!voltando) pilha.push(location.hash || '#/');
      voltando = false;
      mostrarVoltar();
    });
    $('j-voltar').addEventListener('click', () => {
      pilha.pop();
      let antes = pilha[pilha.length - 1] || '#/';
      if (antes === (location.hash || '#/')) antes = '#/';
      if (!pilha.length) pilha.push(antes);
      voltando = true;
      location.hash = antes;
    });
    mostrarVoltar();
    if (!SITE && !memoria.ler('tutorial', 0) && !$('j-dialogo').open) tutorial();
    setInterval(atualizarRelogios, 1000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden && E.rota.tela === 'trabalho') renderTrabalho(E.rota); });
  }

  iniciar();
})();
