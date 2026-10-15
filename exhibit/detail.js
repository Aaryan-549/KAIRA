const esc = (s) => String(s)
  .replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;')
  .replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;');

export function renderDetail(project) {
  const paras = project.body.map(p => `<p>${esc(p)}</p>`).join('');
  const tech = project.tech.map(t => `<li>${esc(t)}</li>`).join('');
  const team = project.team.map(t => `<li>${esc(t)}</li>`).join('');

  // Durability: a missing image hides itself rather than showing a broken icon.
  const imgs = project.images
    .map(src => `<img src="${esc(src)}" alt="" onerror="this.style.display='none'">`)
    .join('');

  return [
    `<h1>${esc(project.name)}</h1>`,
    `<div class="tagline">${esc(project.tagline)}</div>`,
    paras,
    tech ? `<h2>Built with</h2><ul>${tech}</ul>` : '',
    team ? `<h2>Team</h2><ul>${team}</ul>` : '',
    imgs,
  ].join('');
}

export function mountDetail(project, containerEl) {
  containerEl.innerHTML = renderDetail(project);
  containerEl.scrollTop = 0;
}
