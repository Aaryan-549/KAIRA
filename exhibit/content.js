export const SHAPES = ['kaira', 'bikelock', 'trading', 'cage'];

const STRING_FIELDS = ['id', 'shape', 'name', 'tagline', 'accent'];
const ARRAY_FIELDS = ['body', 'tech', 'team', 'images'];

export function validateProjects(data) {
  if (!data || !Array.isArray(data.projects)) {
    throw new Error('projects.json: expected a top-level "projects" array');
  }
  if (data.projects.length === 0) {
    throw new Error('projects.json: "projects" is empty — nothing to display');
  }

  data.projects.forEach((p, i) => {
    const who = p && p.id ? `project "${p.id}"` : `project at index ${i}`;

    for (const f of STRING_FIELDS) {
      if (typeof p?.[f] !== 'string' || p[f].trim() === '') {
        throw new Error(`projects.json: ${who} is missing required text field "${f}"`);
      }
    }
    for (const f of ARRAY_FIELDS) {
      if (!Array.isArray(p[f])) {
        throw new Error(`projects.json: ${who} field "${f}" must be an array`);
      }
    }
    if (!SHAPES.includes(p.shape)) {
      throw new Error(
        `projects.json: ${who} has unknown shape "${p.shape}" — expected one of ${SHAPES.join(', ')}`
      );
    }
    if (!/^#[0-9a-fA-F]{6}$/.test(p.accent)) {
      throw new Error(`projects.json: ${who} field "accent" must be a #rrggbb hex colour, got "${p.accent}"`);
    }
    if (p.body.length === 0) {
      throw new Error(`projects.json: ${who} field "body" has no paragraphs`);
    }
  });

  const ids = data.projects.map(p => p.id);
  const dupe = ids.find((id, i) => ids.indexOf(id) !== i);
  if (dupe) throw new Error(`projects.json: duplicate project id "${dupe}"`);

  return data.projects;
}
