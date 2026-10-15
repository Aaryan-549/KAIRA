import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createIdleTimer } from '../exhibit/interaction.js';
import { renderDetail } from '../exhibit/detail.js';

const project = {
  id: 'kaira', shape: 'kaira', name: 'KAIRA',
  tagline: 'A tagline here', accent: '#4da6ff',
  body: ['First paragraph.', 'Second paragraph.'],
  tech: ['Python', 'ROS'], team: ['Alex', 'Sam'],
  images: ['images/kaira-1.jpg'],
};

test('renderDetail includes name, tagline and every paragraph', () => {
  const html = renderDetail(project);
  assert.match(html, /KAIRA/);
  assert.match(html, /A tagline here/);
  assert.match(html, /First paragraph\./);
  assert.match(html, /Second paragraph\./);
});

test('renderDetail lists every tech and team entry', () => {
  const html = renderDetail(project);
  for (const t of [...project.tech, ...project.team]) {
    assert.ok(html.includes(t), `missing "${t}"`);
  }
});

test('renderDetail escapes HTML so content cannot break the page', () => {
  const html = renderDetail({ ...project, name: '<img src=x onerror=alert(1)>' });
  assert.ok(!html.includes('<img src=x'), 'raw HTML was injected unescaped');
  assert.match(html, /&lt;img/);
});

test('renderDetail emits an onerror handler so broken images hide themselves', () => {
  assert.match(renderDetail(project), /onerror/);
});

test('renderDetail omits the images section entirely when there are none', () => {
  const html = renderDetail({ ...project, images: [] });
  assert.ok(!html.includes('<img'), 'rendered an img tag with no images');
});

test('idle timer fires after the timeout', async () => {
  let fired = 0;
  const timer = createIdleTimer(30, () => { fired++; });
  await new Promise(r => setTimeout(r, 70));
  assert.equal(fired, 1);
  timer.stop();
});

test('poke() postpones the idle callback', async () => {
  let fired = 0;
  const timer = createIdleTimer(60, () => { fired++; });
  await new Promise(r => setTimeout(r, 40));
  timer.poke();
  await new Promise(r => setTimeout(r, 40));
  assert.equal(fired, 0, 'fired despite being poked before the timeout');
  await new Promise(r => setTimeout(r, 40));
  assert.equal(fired, 1);
  timer.stop();
});

test('stop() prevents the callback entirely', async () => {
  let fired = 0;
  const timer = createIdleTimer(30, () => { fired++; });
  timer.stop();
  await new Promise(r => setTimeout(r, 70));
  assert.equal(fired, 0);
});
