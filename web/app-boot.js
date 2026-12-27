/* ParcelWay web app, last part: the router for the gate and the three faces. */
(function () {
  'use strict';
  function foot(mount) {
    var f = document.createElement('footer');
    f.className = 'appfoot no-print';
    var a = document.createElement('a');
    a.href = '#/gate';
    a.className = 'fbrand';
    a.textContent = 'ParcelWay';
    f.appendChild(a);
    [['#/help', 'Help'], ['#/terms', 'Terms'], ['#/privacy', 'Privacy'], ['#/contact', 'Contact']].forEach(function (p) {
      var item = document.createElement('span');
      item.className = 'fitem';
      var sep = document.createElement('span');
      sep.className = 'fsep';
      sep.textContent = '\u00B7';
      item.appendChild(sep);
      var l = document.createElement('a');
      l.href = p[0];
      l.textContent = p[1];
      item.appendChild(l);
      f.appendChild(item);
    });
    var yr = document.createElement('span');
    yr.className = 'fitem';
    var sep2 = document.createElement('span');
    sep2.className = 'fsep';
    sep2.textContent = '\u00B7';
    yr.appendChild(sep2);
    yr.appendChild(document.createTextNode(String(new Date().getFullYear())));
    f.appendChild(yr);
    mount.appendChild(f);
    if (window.MutationObserver) {
      new MutationObserver(function () {
        if (f.parentNode === mount && mount.lastChild !== f) mount.appendChild(f);
      }).observe(mount, {childList: true});
    }
  }

  var PW = window.PW, shellMode = '', timer = 0;
  PW.foot = foot;
  function root() { return document.getElementById('root'); }
  function parts() { return (location.hash || '').replace(/^#\/?/, '').split('/'); }
  var DOCS = {help: 1, terms: 1, privacy: 1, contact: 1};
  function route() {
    var p = parts(), r = root();
    clearInterval(timer);
    if (DOCS[p[0]] && PW.doc) { shellMode = ''; PW.doc(r, p[0]); return; }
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
      K.$$('.brand, .brandrow, .obar b, .appfoot a.fbrand').forEach(function (el) {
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
