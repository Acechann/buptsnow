export function router(view, routes) {
  let destroy;
  let active;
  function show() {
    const requested = location.hash.slice(1) || '/home';
    const route = Object.prototype.hasOwnProperty.call(routes, requested) ? requested : '/home';
    if (route === active) return;
    destroy?.();
    active = route;
    view.className = route === '/home' ? 'home-view' : '';
    view.replaceChildren();
    document.querySelectorAll('[data-nav]').forEach(link => {
      if (link.dataset.nav === route) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
    destroy = routes[route](view);
    window.scrollTo(0, 0);
    const title = [...view.querySelectorAll('h1')].find(heading => !heading.closest('[hidden]'));
    if (title && location.hash) {
      title.tabIndex = -1;
      title.focus({ preventScroll: true });
    }
  }
  window.addEventListener('hashchange', show);
  show();
}

export function go(route) {
  location.hash = route;
}

