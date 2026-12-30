/* Minimal renderer for these mock-ups: {{holes}}, <sc-if>, <sc-for>, onClick, onScroll, ref and setState. An element with a ref is kept between paints. */
(function () {
  const names = window.BLOBS || {};
  const read = (scope, path) => path.trim().split('.').reduce((o, k) => (o == null ? o : o[k]), scope);
  const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
  const fix = (v) => (typeof v === 'string' ? v.replace(/\/_blob\/(\w+)/g, (m, id) => names[id] || m) : v);
  const kept = new Map(), refs = [];
  function draw(node, scope, out) {
    if (node.nodeType === 3) { out.append(node.nodeValue.replace(HOLE, (_, p) => read(scope, p) ?? '')); return; }
    if (node.nodeType !== 1) return;
    const tag = node.localName, whole = (a) => read(scope, node.getAttribute(a).replace(HOLE, '$1'));
    if (tag === 'sc-if') { if (whole('value')) node.childNodes.forEach((c) => draw(c, scope, out)); return; }
    if (tag === 'sc-for') { (whole('list') || []).forEach((it, i) => { const s = { ...scope, [node.getAttribute('as')]: it, $index: i }; node.childNodes.forEach((c) => draw(c, s, out)); }); return; }
    const key = node.getAttribute('ref'), el = (key && kept.get(key)) || document.createElementNS(node.namespaceURI, tag);
    for (const { name, value } of node.attributes) {
      if (name === 'onclick' || name === 'onscroll') el.addEventListener(name.slice(2), whole(name));
      else if (name === 'ref') { if (!kept.has(key)) { kept.set(key, el); refs.push(() => whole('ref')(el)); } }
      else el.setAttribute(name, fix(value.replace(HOLE, (_, p) => read(scope, p) ?? '')));
    }
    node.childNodes.forEach((c) => draw(c, scope, el)); out.append(el);
  }
  window.DCLogic = class { constructor() { this.props = {}; } setState(o) { Object.assign(this.state, o); this.paint(); } };
  window.mount = function (Component, start) {
    const src = document.querySelector('template').content, host = document.getElementById('app'), c = new Component();
    Object.assign(c.state, start); let last = c.state.screen;
    c.paint = () => { const f = document.createDocumentFragment(), old = [...host.querySelectorAll('.no')].map((n) => n.scrollTop), same = last === c.state.screen; src.childNodes.forEach((n) => draw(n, c.renderVals(), f)); host.replaceChildren(f); if (same) host.querySelectorAll('.no').forEach((n, i) => { n.scrollTop = old[i] || 0; }); last = c.state.screen; refs.splice(0).forEach((f) => f()); if (c.up) c.componentDidUpdate?.(); else { c.up = true; c.componentDidMount?.(); } };
    c.paint();
  };
})();
