/* FLIXORA — navigation à la télécommande (télé LG webOS, Android TV…) : flèches, OK, Retour, touches lecture */
(function(){
  var ua = navigator.userAgent || '';
  var tv = /[?&]tv=1\b/.test(location.search) || /Web0S|webOS|NetCast|SmartTV|SMART-TV|Tizen|AFT|Android TV|BRAVIA|HbbTV/i.test(ua);
  try { if (tv) localStorage.flxTv = '1'; else tv = localStorage.flxTv === '1' && /Linux/.test(ua) && !/Mobile|Android/.test(ua); } catch(e) {}
  if (!tv) return;
  window.FLX_TV = true;
  var R = document.documentElement; R.classList.add('tv');
  var st = document.createElement('style');
  st.textContent = 'html.tv *:focus{outline:4px solid #fff!important;outline-offset:3px;border-radius:10px;box-shadow:0 0 0 7px #0009,0 0 30px #fff6!important}' +
    'html.tv .tile:focus,html.tv .s-rk:focus,html.tv .nw-c:focus{transform:scale(1.08);z-index:6;transition:transform .15s}' +
    'html.tv{cursor:none}html.tv ::-webkit-scrollbar{display:none}';
  (document.head || R).appendChild(st);
  var SEL = 'button,a[href],input,select,textarea,[onclick],[tabindex]:not([tabindex="-1"])';
  var OVER = '#sheet>.sheet,.mm-menu.on,#dgate,.confirm,#mailBox,#wpP.on';
  function vis(e){
    var r = e.getBoundingClientRect(); if (r.width < 4 || r.height < 4) return false;
    if (r.bottom < -2000 || r.top > innerHeight + 4000) return false;
    var s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0';
  }
  function scope(){ var o = [].filter.call(document.querySelectorAll(OVER), vis); return o.length ? o[o.length - 1] : document; }
  function cands(){
    return [].filter.call(scope().querySelectorAll(SEL), function(e){
      return !e.disabled && vis(e) && !(e.parentElement && e.parentElement.closest('[onclick]') && e.matches('[onclick] img,[onclick] span'));
    });
  }
  function cur(){ var a = document.activeElement; return a && a !== document.body && a !== R && document.contains(a) && vis(a) ? a : null; }
  function focus(e){
    if (!e) return;
    if (!/^(BUTTON|A|INPUT|SELECT|TEXTAREA)$/.test(e.tagName) && !e.hasAttribute('tabindex')) e.setAttribute('tabindex', '0');
    try { e.focus({preventScroll: true}); } catch(x) { e.focus(); }
    try { e.scrollIntoView({block: 'nearest', inline: 'nearest', behavior: 'smooth'}); } catch(x) { e.scrollIntoView(false); }
    if (e.getBoundingClientRect().top < 90) window.scrollBy({top: e.getBoundingClientRect().top - 140, behavior: 'smooth'});
  }
  function move(dir){
    var c = cur(), list = cands(), sc = scope();
    if (!list.length) return false;
    if (!c || (sc !== document && !sc.contains(c))) { focus(list[0]); return true; }
    var r = c.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2, best = null, bs = 1e12;
    list.forEach(function(e){
      if (e === c || c.contains(e) || e.contains(c)) return;
      var q = e.getBoundingClientRect(), x = q.left + q.width / 2, y = q.top + q.height / 2, main, side;
      if (dir === 'L') { if (q.right > r.left + 4) return; main = cx - x; side = Math.abs(y - cy); }
      else if (dir === 'R') { if (q.left < r.right - 4) return; main = x - cx; side = Math.abs(y - cy); }
      else if (dir === 'U') { if (q.bottom > r.top + 4) return; main = cy - y; side = Math.abs(x - cx); }
      else { if (q.top < r.bottom - 4) return; main = y - cy; side = Math.abs(x - cx); }
      var s = main + side * (dir === 'L' || dir === 'R' ? 4 : 1.2);
      if (s < bs) { bs = s; best = e; }
    });
    if (best) { focus(best); return true; }
    return false;
  }
  function key(name){ document.dispatchEvent(new KeyboardEvent('keydown', {key: name, bubbles: true})); }
  function playerOpen(){ return window.WebPlayer && WebPlayer.isOpen && WebPlayer.isOpen(); }
  document.addEventListener('keydown', function(e){
    if (!e.isTrusted) return;
    var k = e.keyCode, dir = {37: 'L', 38: 'U', 39: 'R', 40: 'D'}[k];
    var c = cur(), typing = c && /^(INPUT|TEXTAREA)$/.test(c.tagName);
    var back = k === 461 || k === 10009 || (k === 8 && !typing) || k === 27;
    if (playerOpen() && !document.querySelector('#wpP.on')) {
      // dans le lecteur : OK = pause/lecture, gauche/droite = reculer/avancer, Retour = quitter
      if (k === 13 || k === 415 || k === 19 || k === 179) { e.preventDefault(); e.stopImmediatePropagation(); key(' '); return; }
      if (k === 412) { e.preventDefault(); key('ArrowLeft'); return; }
      if (k === 417) { e.preventDefault(); key('ArrowRight'); return; }
      if (back || k === 413) { e.preventDefault(); e.stopImmediatePropagation(); key('Escape'); return; }
      if (k === 38 || k === 40) {             // haut/bas : faire apparaître les boutons du lecteur et les parcourir
        e.preventDefault(); e.stopImmediatePropagation();
        var wp = document.getElementById('wp'); if (wp) wp.dispatchEvent(new MouseEvent('mousemove', {bubbles: true}));
        var bs = [].filter.call((wp || document).querySelectorAll('button'), vis);
        if (bs.length) { var i = bs.indexOf(cur()); focus(bs[(i < 0 ? 0 : i + (k === 40 ? 1 : -1) + bs.length) % bs.length]); }
        return;
      }
      if (k === 13 || !dir) return;
      return;                                 // gauche/droite : laissés au lecteur
    }
    if (back) {
      if (typing && k === 8) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var top = scope();
      if (top !== document && (top.classList.contains('confirm') || top.id === 'mailBox')) {
        var cl = top.querySelector('.btn.grey,[onclick*="remove()"]');
        if (cl) { cl.click(); return; }
        top.remove(); return;
      }
      if (typeof window.goBack === 'function') { var y = scrollY; window.goBack(); setTimeout(function(){ if (!cur()) move('D'); }, 150); return; }
      if (window.mailHide && document.getElementById('mf') && !document.getElementById('mf').classList.contains('hide')) { mailHide(); return; }
      try { webOS.platformBack(); } catch(x) { history.back(); }
      return;
    }
    if (dir) {
      if (typing && (dir === 'L' || dir === 'R')) return;
      e.preventDefault();
      move(dir);
      return;
    }
    if (k === 13 && c && !/^(INPUT|TEXTAREA|SELECT)$/.test(c.tagName)) { e.preventDefault(); c.click(); }
  }, true);
  // toujours un élément choisi à l'écran
  var lastMain = null, lastSig = null;
  setInterval(function(){
    if (playerOpen()) return;
    var c = cur(), sc = scope();
    if (sc === document && c) { lastMain = c; lastSig = c.getAttribute('onclick'); }
    if (!c || (sc !== document && !sc.contains(c))) {
      if (sc === document && lastMain && document.contains(lastMain) && vis(lastMain)) { focus(lastMain); return; }
      if (sc === document && lastSig) {                       // la page a été redessinée : on retrouve la même affiche
        var same = [].filter.call(document.querySelectorAll('[onclick]'), function(e){ return e.getAttribute('onclick') === lastSig && vis(e); })[0];
        if (same) { focus(same); return; }
      }
      var pref = sc.querySelector('.btn.white,.d-btns button,.nw-btn.wh,#mEmail,input');
      var l = cands(); focus(pref && vis(pref) ? pref : l[0]);
    }
  }, 300);
})();
