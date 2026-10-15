import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validateProjects, SHAPES } from '../exhibit/content.js';

const ok = () => ({
  projects: [{
    id: 'kaira', shape: 'kaira', name: 'KAIRA',
    tagline: 'A tagline', accent: '#4da6ff',
    body: ['para one'], tech: ['Python'], team: ['Someone'], images: [],
  }],
});

test('accepts a well-formed project', () => {
  const out = validateProjects(ok());
  assert.equal(out.length, 1);
  assert.equal(out[0].id, 'kaira');
});

test('throws naming the missing field and project id', () => {
  const bad = ok();
  delete bad.projects[0].tagline;
  assert.throws(() => validateProjects(bad), /kaira.*tagline/s);
});

test('throws on unknown shape id', () => {
  const bad = ok();
  bad.projects[0].shape = 'spaceship';
  assert.throws(() => validateProjects(bad), /spaceship/);
});

test('throws on malformed accent colour', () => {
  const bad = ok();
  bad.projects[0].accent = 'blue';
  assert.throws(() => validateProjects(bad), /accent/);
});

test('throws when body is a string instead of an array', () => {
  const bad = ok();
  bad.projects[0].body = 'just one paragraph';
  assert.throws(() => validateProjects(bad), /body/);
});

test('throws on empty project list', () => {
  assert.throws(() => validateProjects({ projects: [] }), /empty/i);
});

test('shipped projects.json is valid and covers all four shapes', () => {
  const data = JSON.parse(readFileSync('exhibit/projects.json', 'utf8'));
  const out = validateProjects(data);
  assert.equal(out.length, 4);
  assert.deepEqual([...new Set(out.map(p => p.shape))].sort(), [...SHAPES].sort());
});
