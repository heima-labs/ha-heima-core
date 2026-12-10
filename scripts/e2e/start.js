import {spawnSync} from 'node:child_process';
import {cpSync, mkdtempSync, mkdirSync, rmSync, writeFileSync} from 'node:fs';
import {createServer} from 'node:net';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {chromium, request} from '@playwright/test';

const image = 'ghcr.io/home-assistant/home-assistant:2026.12.1';
const root = resolve(import.meta.dirname, '../..');
const results = join(root, 'test-results');

function docker(...args) {
  const result = spawnSync('docker', args, {encoding: 'utf8'});
  if (result.status !== 0) throw new Error(`docker ${args[0]}: ${result.stderr || result.stdout}`);
  return `${result.stdout}\n${result.stderr}`.trim();
}

async function freePort() {
  const server = createServer();
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function json(response) {
  if (!response.ok()) throw new Error(`${response.url()}: ${response.status()} ${await response.text()}`);
  return response.json();
}

async function setupApi(base, password) {
  const api = await request.newContext({baseURL: base});
  const clientId = `${base}/`;
  try {
    for (let attempt = 0; attempt < 120; attempt++) {
      try { if ((await api.get('/api/onboarding')).ok()) break; }
      catch { /* HA is still starting. */ }
      if (attempt === 119) throw new Error('HA onboarding did not become ready');
      await new Promise(resolve => setTimeout(resolve, 1000));
    }
    const user = await json(await api.post('/api/onboarding/users', {data: {
      client_id: clientId, name: 'Admin', username: 'admin', password, language: 'en',
    }}));
    const token = await json(await api.post('/auth/token', {form: {
      grant_type: 'authorization_code', code: user.auth_code, client_id: clientId,
    }}));
    const headers = {Authorization: `Bearer ${token.access_token}`};
    for (const [step, data] of [
      ['core_config', {}], ['analytics', {}],
      ['integration', {client_id: clientId, redirect_uri: clientId}],
    ]) await json(await api.post(`/api/onboarding/${step}`, {data, headers}));
    const flow = await json(await api.post('/api/config/config_entries/flow', {
      data: {handler: 'heima'}, headers,
    }));
    const entry = await json(await api.post(`/api/config/config_entries/flow/${flow.flow_id}`, {
      data: {}, headers,
    }));
    if (entry.type !== 'create_entry') throw new Error(`Heima entry: ${JSON.stringify(entry)}`);
    for (let attempt = 0; attempt < 120; attempt++) {
      try {
        const config = await json(await api.get('/api/config', {headers}));
        if (config.state === 'RUNNING') break;
      } catch { /* HA is still starting. */ }
      if (attempt === 119) throw new Error('HA did not reach RUNNING state');
      await new Promise(resolve => setTimeout(resolve, 1000));
    }

    const browser = await chromium.launch();
    try {
      const page = await browser.newPage();
      // A static file keeps the HA origin without the frontend's auth redirect.
      await page.goto(`${base}/manifest.json`);
      await page.evaluate(async accessToken => {
        const ws = new WebSocket(`${location.origin.replace(/^http/, 'ws')}/api/websocket`);
        const queue = [];
        ws.onmessage = event => queue.push(JSON.parse(event.data));
        const next = async () => {
          for (let i = 0; i < 300; i++) {
            if (queue.length) return queue.shift();
            await new Promise(resolve => setTimeout(resolve, 100));
          }
          throw new Error('HA registry websocket timed out');
        };
        await next();
        ws.send(JSON.stringify({type: 'auth', access_token: accessToken}));
        const auth = await next();
        if (auth.type !== 'auth_ok') throw new Error(JSON.stringify(auth));
        let id = 0;
        const call = async command => {
          ws.send(JSON.stringify({...command, id: ++id}));
          const reply = await next();
          if (!reply.success) throw new Error(JSON.stringify(reply));
          return reply.result;
        };
        let entities;
        for (let attempt = 0; attempt < 30; attempt++) {
          entities = await call({type: 'config/entity_registry/list'});
          if (['light.kitchen_lights', 'binary_sensor.movement_backyard'].every(entityId =>
            entities.some(item => item.entity_id === entityId && item.device_id))) break;
          await new Promise(resolve => setTimeout(resolve, 1000));
        }
        for (const entityId of ['light.kitchen_lights', 'binary_sensor.movement_backyard']) {
          const entity = entities.find(item => item.entity_id === entityId);
          if (!entity?.device_id) throw new Error(`Missing demo device for ${entityId}`);
          await call({type: 'config/device_registry/update', device_id: entity.device_id,
            area_id: 'kitchen'});
        }
        ws.close();
      }, token.access_token);
    } finally { await browser.close(); }
  } finally { await api.dispose(); }
}

export default async function start() {
  mkdirSync(results, {recursive: true});
  const config = mkdtempSync(join(tmpdir(), 'heima-e2e-'));
  const name = `heima-e2e-${process.pid}`;
  let running = false;
  try {
    cpSync(join(root, 'custom_components/heima'), join(config, 'custom_components/heima'),
      {recursive: true});
    writeFileSync(join(config, 'configuration.yaml'), `default_config:\ndemo:\nlogger:\n  logs:\n    custom_components.heima: info\ncommand_line:\n  - notify:\n      name: e2e_sink\n      command: "true"\n`);
    const port = await freePort();
    const base = `http://127.0.0.1:${port}`;
    const password = `e2e-${process.pid}-admin`;
    docker('run', '--rm', '-d', '--name', name, '-p', `127.0.0.1:${port}:8123`,
      '-v', `${config}:/config`, image);
    running = true;
    await setupApi(base, password);
    process.env.HEIMA_E2E_URL = base;
    process.env.HEIMA_E2E_PASSWORD = password;
    process.env.HEIMA_E2E_CONTAINER = name;
    return () => {
      if (running) docker('stop', name);
      rmSync(config, {recursive: true, force: true});
    };
  } catch (error) {
    if (running) {
      writeFileSync(join(results, 'ha.log'), docker('logs', name));
      docker('stop', name);
    }
    rmSync(config, {recursive: true, force: true});
    throw error;
  }
}
