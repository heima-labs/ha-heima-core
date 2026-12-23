import {spawnSync} from 'node:child_process';
import {mkdirSync, writeFileSync} from 'node:fs';
import {join, resolve} from 'node:path';
import {test, expect} from '@playwright/test';
import en from '../locales/en.json' with {type: 'json'};

const results = resolve('test-results');
const label = key => en[key];
const entryLightGoal = en['goal_preset.routine.actuation_bundle.room_entry_light'];
const button = (page, key) => page.getByRole('button', {name: label(key), exact: true});
async function select(page, field, option) {
  await page.getByLabel(label(field)).click();
  await page.getByRole('menuitem', {name: option, exact: true}).click();
}
let context;
let page;
let consoleErrors = [];
let logLines = [];

function heimaErrors() {
  const result = spawnSync('docker', ['logs', process.env.HEIMA_E2E_CONTAINER],
    {encoding: 'utf8'});
  if (result.status !== 0) throw new Error(result.stderr || result.stdout);
  const lines = `${result.stdout}\n${result.stderr}`.split('\n');
  const fresh = lines.slice(logLines.length);
  logLines = lines;
  return fresh.filter(line => /ERROR.*custom_components\.heima|custom_components\.heima.*ERROR/.test(line));
}

async function guard(page) {
  const errors = heimaErrors();
  const messages = Object.entries(en).filter(([key]) => key.startsWith('staging_error.') &&
    !key.includes('range_bounds')).map(([, value]) => value.split('{')[0]);
  const staging = [];
  for (const message of messages) {
    const matches = page.getByText(message, {exact: false});
    for (const match of await matches.all()) if (await match.isVisible()) staging.push(await match.textContent());
  }
  expect(consoleErrors, 'browser console errors').toEqual([]);
  expect(errors, 'Heima ERROR log lines').toEqual([]);
  expect(staging, 'visible staging errors').toEqual([]);
}

test.describe('clean HA panel', () => {
  test.beforeAll(async ({browser}) => {
    context = await browser.newContext({acceptDownloads: true});
    await context.tracing.start({screenshots: true, snapshots: true});
    page = await context.newPage();
    page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()); });
    page.on('pageerror', error => consoleErrors.push(error.message));
    await page.goto(`${process.env.HEIMA_E2E_URL}/heima`);
    await page.getByRole('textbox', {name: /username/i}).fill('admin');
    await page.getByRole('textbox', {name: /password/i}).or(page.locator('input[type=password]')).first().fill(process.env.HEIMA_E2E_PASSWORD);
    await page.getByRole('button', {name: /log in/i}).click();
    await expect(page.getByRole('heading', {name: label('panel_title')})).toBeVisible();
    heimaErrors();
  });

  test.afterEach(async ({}, testInfo) => {
    let failure;
    try { await guard(page); } catch (error) { failure = error; }
    finally {
      if (testInfo.status !== 'passed' || failure) {
        mkdirSync(results, {recursive: true});
        await page.screenshot({path: join(results, `${testInfo.title.match(/^E\d/)?.[0] || 'panel'}.png`), fullPage: true});
        const logs = spawnSync('docker', ['logs', process.env.HEIMA_E2E_CONTAINER],
          {encoding: 'utf8'});
        writeFileSync(join(results, 'ha.log'), `${logs.stdout}\n${logs.stderr}`);
        await context.tracing.stop({path: join(results, `${testInfo.title.match(/^E\d/)?.[0] || 'panel'}.zip`)});
        await context.tracing.start({screenshots: true, snapshots: true});
      }
      consoleErrors = [];
    }
    if (failure) throw failure;
  });

  test.afterAll(async () => {
    await context.tracing.stop();
    await context.close();
  });

  test('E1 edits the Kitchen Room derived from its HA area', async () => {
    await page.getByRole('tab', {name: label('house')}).click();
    await page.getByRole('button', {name: 'Kitchen', exact: true}).click();
    await button(page, 'edit_object_button').click();
    await button(page, 'advanced').click();
    await page.getByLabel(label('field.floor')).fill('0');
    await select(page, 'field.enclosure', label('choice.enclosure.interior'));
    await button(page, 'stage_replace').click();
    await page.getByRole('button', {name: label('review_changes').replace('{count}', '1')}).click();
    await expect(page.getByText(label('no_errors'))).toBeVisible();
    await button(page, 'apply_changes').click();
    // A replace keeps the object page open; return to the House list.
    await page.getByRole('button', {name: label('house'), exact: true}).click();
    await expect(page.getByRole('button', {name: 'Kitchen', exact: true})).toBeVisible();
  });

  test('E2 creates the Kitchen light goal through one preview and apply', async () => {
    await page.getByRole('tab', {name: label('people')}).click();
    await page.getByRole('button', {
      name: label('add_object').replace('{kind}', label('kind.person')),
    }).click();
    const person = page.getByRole('button', {name: new RegExp(`^${label('field.ha_person_id')}`)});
    await person.click();
    await page.getByRole('option', {name: 'Admin'}).click();
    await button(page, 'advanced').click();
    await expect(page.getByLabel(label('field.ha_user_id'))).not.toHaveValue('');
    await select(page, 'field.household_role', label('choice.household_role.resident'));
    await button(page, 'stage_add').click();
    await page.getByRole('tab', {name: label('automations')}).click();
    await button(page, 'new_goal').click();
    await expect(page.getByRole('button', {name: label('goal_step_goal')})).toBeVisible();
    await page.getByRole('button', {name: 'Kitchen', exact: true}).click();
    await page.getByRole('button', {
      name: new RegExp(entryLightGoal),
    }).click();
    const needs = page.locator('section.goal-steps');
    await expect(needs).toBeVisible();
    await needs.getByText(/light\.kitchen_lights|Kitchen Lights/i).locator('..')
      .getByRole('button', {name: label('accept_suggestion')}).click();
    await expect(page.getByRole('group', {name: label('field.hold_duration')})
      .getByRole('spinbutton', {name: label('field.seconds')})).toHaveValue('1800');
    for (const checkbox of await page.getByRole('checkbox', {
      name: new RegExp(label('confirm_decision').split('{')[0]),
    }).all()) {
      if (!(await checkbox.isChecked())) await checkbox.check({force: true}); // ha-checkbox hides its input under an icon
    }
    await button(page, 'add_to_consumer').click();

    await needs.getByRole('checkbox', {
      name: /binary_sensor\.movement_backyard|Movement Backyard/i,
    }).check({force: true}); // ha-checkbox hides its input under an icon
    await needs.getByRole('button', {
      name: new RegExp(`^${label('goal_use_this_sensor').split('{')[0]}`),
    }).click();
    await expect(page.getByRole('button', {name: new RegExp(`^${label('field.physical_evidence_admission')}.*${
      label('choice.physical_evidence_admission.immediate')}`)})).toBeVisible();
    for (const checkbox of await page.getByRole('checkbox', {
      name: new RegExp(label('confirm_decision').split('{')[0]),
    }).all()) {
      if (!(await checkbox.isChecked())) await checkbox.check({force: true}); // ha-checkbox hides its input under an icon
    }
    await button(page, 'add_to_consumer').click();
    await page.getByRole('button', {name: label('goal_step_conditions')}).click();
    await expect(page.getByText(label('goal_conditions_intro'))).toBeVisible();
    const ambientDark = page.locator('section.goal-conditions .condition')
      .filter({hasText: label('choice.capability.ambient_dark')}).getByRole('checkbox');
    await expect(ambientDark).toBeChecked();
    await ambientDark.uncheck({force: true}); // ha-checkbox hides its input under an icon
    await button(page, 'goal_step_next').click();
    await expect(page.getByRole('heading', {name:
      `${entryLightGoal} · Kitchen`})).toBeVisible();
    await button(page, 'advanced').click();
    await expect(page.getByLabel(label('field.guard_profile_id'))).toHaveValue('kitchen_guards');
    await page.getByLabel(label('field.reaction_id')).fill('kitchen_light_on');
    await page.getByLabel(label('field.display_name')).fill('Kitchen light on');
    await button(page, 'stage_add').click();
    await expect(page.getByRole('heading', {name: label('changes')})).toBeVisible();
    await expect(page.getByText(label('no_errors'))).toBeVisible();
    await button(page, 'apply_changes').click();
    await expect(page.getByText(label('mode.notification_only'), {exact: true})).toBeVisible();
    await page.getByRole('tab', {name: label('people')}).click();
    const authority = page.getByRole('heading', {name: label('consent_authority')}).locator('..');
    await authority.getByRole('checkbox').check({force: true}); // ha-checkbox hides its input under an icon
    await button(page, 'stage_authority').click();
    await page.getByRole('dialog', {name: label('confirm_action')})
      .getByRole('button', {name: label('confirm_action')}).click();
    await page.getByRole('tab', {name: label('automations')}).click();
    await button(page, 'promote').click();
    await page.getByRole('dialog', {name: label('confirm_action')})
      .getByRole('button', {name: label('confirm_action')}).click();
    await page.getByRole('tab', {name: label('todo')}).click();
    await expect(page.getByRole('button', {name: label('grant_consent')})).toBeVisible();
  });

  test('E3 untouched Administrator has no type error', async () => {
    await page.getByRole('tab', {name: label('notifications')}).click();
    await page.getByRole('button', {
      name: label('add_object').replace('{kind}', label('kind.recipient')),
    }).click();
    await expect(page.getByText(label('staging_error.invalid_type'))).not.toBeVisible();
  });

  test('E3 adds a recipient with a listed person and notify service', async () => {
    await page.getByRole('tab', {name: label('notifications')}).click();
    await page.getByRole('button', {name: label('add_object').replace('{kind}', label('kind.recipient'))}).click();
    await select(page, 'field.administrator', label('yes'));
    await page.getByLabel(label('field.recipient_id')).fill('e2e_resident');
    await button(page, 'advanced').click();
    const person = page.getByRole('button', {name: new RegExp(`^${label('field.ha_person_id')}`)});
    await person.click();
    await expect(page.getByRole('option', {name: 'Admin'})).toBeVisible();
    await page.getByRole('option', {name: 'Admin'}).click();
    const endpoints = page.getByRole('group', {name: label('field.endpoints')});
    await endpoints.getByRole('button', {name: label('add_item')}).click();
    await select(page, 'field.service', 'notify.e2e_sink');
    await select(page, 'field.supports_actions', label('no'));
    await button(page, 'stage_add').click();
    await page.getByRole('button', {name: label('review_changes').replace('{count}', '1')}).click();
    await expect(page.getByText(label('no_errors'))).toBeVisible();
    await button(page, 'apply_changes').click();
    await expect(page.getByRole('button', {name: 'e2e_resident'})).toBeVisible();
  });

  test('E4 downloads 24 h diagnostics without section errors', async () => {
    await page.getByRole('tab', {name: label('system')}).click();
    await select(page, 'diagnostics_window', label('diagnostics_24h'));
    const downloadPromise = page.waitForEvent('download');
    await button(page, 'diagnostics_download').click();
    const download = await downloadPromise;
    const stream = await download.createReadStream();
    const chunks = [];
    for await (const chunk of stream) chunks.push(chunk);
    const diagnostics = JSON.parse(Buffer.concat(chunks).toString('utf8'));
    expect(download.suggestedFilename()).toMatch(/\.json$/);
    expect(Object.values(diagnostics).filter(value => value && typeof value === 'object' &&
      'section_error' in value)).toEqual([]);
  });

  test('E5 renders Health and links an active degradation from its banner', async () => {
    await page.getByRole('tab', {name: label('system')}).click();
    await button(page, 'system_health').click();
    await expect(page.getByRole('heading', {name: label('system_health')})).toBeVisible();
    await expect(page.getByText(new RegExp(`${label('health_chip_ok')}|${label('health_chip_degraded')}|${label('health_chip_error')}`)).first()).toBeVisible();
    const banner = page.getByRole('status').filter({has: page.getByRole('link', {name: label('system_health')})});
    if (await banner.isVisible()) {
      const codeSentences = Object.entries(en).filter(([key]) => key.startsWith('degradation.'));
      const visibleCodes = await Promise.all(codeSentences.map(([, sentence]) =>
        banner.getByText(sentence).isVisible()));
      expect(visibleCodes.some(Boolean)).toBeTruthy();
      await banner.getByRole('link', {name: label('system_health')}).click();
      await expect(page.getByRole('heading', {name: label('system_health')})).toBeVisible();
    }
  });
});
