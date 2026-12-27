/* ParcelWay web app, last part: the router for the gate and the three faces. */
(function () {
  'use strict';
  function foot(mount) {
    var f = document.createElement('footer');
    f.className = 'appfoot no-print';
    var a = document.createElement('a');
    a.href = '/';
    a.textContent = 'ParcelWay';
    f.appendChild(a);
    f.appendChild(document.createTextNode(' \u00B7 ' + new Date().getFullYear()));
    mount.appendChild(f);
    if (window.MutationObserver) {
      new MutationObserver(function () {
        if (f.parentNode === mount && mount.lastChild !== f) mount.appendChild(f);
      }).observe(mount, {childList: true});
    }
  }

  PW.foot = foot;
  var PW = window.PW, shellMode = '', timer = 0;
  function root() { return document.getElementById('root'); }
  function parts() { return (location.hash || '').replace(/^#\/?/, '').split('/'); }
  function route() {
    var p = parts(), r = root();
    clearInterval(timer);
    if (p[0] === 'gate' || (!p[0] && !localStorage.getItem('pw_mode')) || !PW.user()) { shellMode = ''; PW.gate(r); return; }
    if (!p[0]) { location.hash = '#/' + (PW.HOME[localStorage.getItem('pw_mode')] || 'c/home'); return; }
    var mode = p[0] === 'h' ? 'h' : p[0] === 'd' ? 'd' : 'c';
    if (shellMode !== mode) { shellMode = mode; PW.shell(r, mode); }
    var mount = document.getElementById('content');
    if (!mount) return;
    K.clear(mount); mount.classList.remove('enter'); void mount.offsetWidth; mount.classList.add('enter');
    var table = PW[mode.toUpperCase()], dflt = {c: 'home', h: 'dashboard', d: 'route'}[mode], name = p[1] || dflt;
    var fn = table[name] || table[dflt];
    if (p[2] && PW.sub && PW.sub[mode + '/' + name]) fn = PW.sub[mode + '/' + name];
    PW.lookups().then(function () { try { fn(mount); } catch (e) { K.fail(e); } foot(mount); if (window.I18N) I18N.apply(); }).catch(K.fail);
    var cur = table[name] ? name : dflt;
    PW.mark(cur);
    window.scrollTo(0, 0);
    if (window.I18N) I18N.apply();
  }
  window.addEventListener('hashchange', function () { route(); brand(); });
  K.refresh = route;
  /* The shell shows the company's own name, from its settings, not a literal in the markup. */
  var brandName = null;
  function brand() {
    function paint(name) {
      K.$$('.brand, .brandrow, .obar b, .appfoot a').forEach(function (el) {
        var n = el.lastChild;
        if (n && n.nodeType === 3) n.nodeValue = ' ' + name;
      });
    }
    if (brandName) { paint(brandName); return; }
    PW.lookups().then(function (l) {
      var name = l && l.settings && l.settings.company;
      if (!name) return;
      brandName = name;
      paint(brandName);
    }).catch(function () {});
  }
  function start() { route(); brand(); if (window.I18N) I18N.apply(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
