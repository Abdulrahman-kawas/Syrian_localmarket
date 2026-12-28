/* Minimal renderer for these mock-ups: {{holes}}, <sc-if>, <sc-for>, onClick and setState. */
(function () {
  const names = window.BLOBS || {};
  const read = (scope, path) => path.trim().split('.').reduce((o, k) => (o == null ? o : o[k]), scope);
  const HOLE = /\{\{\s*([^}]+?)\s*\}\}/g;
  const fix = (v) => (typeof v === 'string' ? v.replace(/\/_blob\/(\w+)/g, (m, id) => names[id] || m) : v);
  function draw(node, scope, out) {
    if (node.nodeType === 3) { out.append(node.nodeValue.replace(HOLE, (_, p) => read(scope, p) ?? '')); return; }
    if (node.nodeType !== 1) return;
    const tag = node.localName, whole = (a) => read(scope, node.getAttribute(a).replace(HOLE, '$1'));
    if (tag === 'sc-if') { if (whole('value')) node.childNodes.forEach((c) => draw(c, scope, out)); return; }
    if (tag === 'sc-for') { (whole('list') || []).forEach((it, i) => { const s = { ...scope, [node.getAttribute('as')]: it, $index: i }; node.childNodes.forEach((c) => draw(c, s, out)); }); return; }
    const el = document.createElementNS(node.namespaceURI, tag);
    for (const { name, value } of node.attributes) {
      if (name === 'onclick') el.addEventListener('click', whole(name));
      else el.setAttribute(name, fix(value.replace(HOLE, (_, p) => read(scope, p) ?? '')));
    }
    node.childNodes.forEach((c) => draw(c, scope, el)); out.append(el);
  }
  window.DCLogic = class { constructor() { this.props = {}; } setState(o) { Object.assign(this.state, o); this.paint(); } };
  window.mount = function (Component, start) {
    const src = document.querySelector('template').content, host = document.getElementById('app'), c = new Component();
    Object.assign(c.state, start); let last = c.state.screen;
    c.paint = () => { const f = document.createDocumentFragment(), old = [...host.querySelectorAll('.no')].map((n) => n.scrollTop), same = last === c.state.screen; src.childNodes.forEach((n) => draw(n, c.renderVals(), f)); host.replaceChildren(f); if (same) host.querySelectorAll('.no').forEach((n, i) => { n.scrollTop = old[i] || 0; }); last = c.state.screen; };
    c.paint();
  };
})();
