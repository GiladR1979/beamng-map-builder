function renderDrive(view) {
  const id = '__MODULE__';
  let panel = document.getElementById(id);
  if (!view) {
    if (panel) panel.remove();
    return;
  }
  if (!document.body || !window.beamng) return;
  if (!panel) {
    panel = document.createElement('section');
    panel.id = id;
    panel.style.cssText = 'position:fixed;top:8%;left:50%;transform:translateX(-50%);' +
      'z-index:9800;max-width:88vw;background:#10222af2;color:#fcfffb;font:18px sans-serif;' +
      'box-shadow:0 8px 32px #0006;border-top:4px solid #93edcb;border-radius:8px;padding:18px 25px';
    document.body.appendChild(panel);
    for (const tag of ['strong', 'div', 'nav']) panel.appendChild(document.createElement(tag));
    panel.children[0].style.cssText = 'font-size:24px;letter-spacing:1px';
    panel.children[1].style.marginTop = '6px';
  }
  panel.children[0].textContent = view.title;
  panel.children[1].textContent = view.line;
  panel.style.pointerEvents = view.menu ? 'auto' : 'none';
  const actions = panel.children[2];
  if (!view.menu) {
    actions.replaceChildren();
  } else if (!actions.childElementCount) {
    for (const [text, action, color] of [['Start drive', 'start', '#93edcb'], ['Free roam', 'roam', '#e4edf3']]) {
      const button = document.createElement('button');
      button.textContent = text;
      button.style.cssText = 'font:bold 17px sans-serif;margin:16px 10px 0 0;padding:10px 18px;' +
        'border:0;border-radius:5px;cursor:pointer;color:#10222a;background:' + color;
      button.onclick = () => window.beamng.sendEngineLua('__MODULE__.' + action + '()');
      actions.appendChild(button);
    }
  }
}
