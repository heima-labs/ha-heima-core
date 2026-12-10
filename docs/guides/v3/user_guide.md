# Heima V3 beta — user guide

This guide is for testers of the closed beta (`3.0.0b1`). It covers installation, the first setup,
and how to report a problem.

## What the beta does

- Learns which rooms you have from Home Assistant areas and floors and suggests them.
- Tells whether each room, and the house, is occupied, from the sensors you assign to the room.
- Switches lights from automations you configure for a room. A light can depend on darkness and
  on a delay after you leave the room.
- Notices when you operate a light by hand and does not fight you.
- Asks the household for consent before an automation starts to control devices.
- Sends a health notification to the administrators' phones when Heima has a problem.

The beta does not learn routines from your habits yet. That comes in a later build.

## Before you start

- Home Assistant with the Home Assistant mobile app on your phone, so that a `notify.mobile_app_…`
  service exists.
- Rooms set up as areas in Home Assistant, ideally with floors. Heima reads them to make
  suggestions.
- HACS installed.

## Install

1. In HACS, open the menu, choose **Custom repositories**, and add
   `https://github.com/heima-labs/ha-heima-core` as an **Integration**.
2. Open the repository in HACS, enable **Show beta versions**, and download `3.0.0b1`.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**, search for **Heima**, and add it.
   Heima allows one entry per Home Assistant instance.
5. Open **Heima** in the Home Assistant sidebar. Only Home Assistant administrators can change the
   configuration.

## First setup

The panel opens with **Start setup**. Setup runs in steps. Each step works the same way:

1. Accept suggestions or add items with the forms.
2. Choose **Preview** to see what will change.
3. Choose **Apply changes**. Nothing is saved before you apply.

Steps you already applied stay applied. If you leave and come back, setup continues from where it
stopped.

### Rooms

Heima suggests one room for each Home Assistant area, with the floor when the area has one.
Accept the rooms you want. Mark outdoor areas (garden, terrace) as exterior. Heima suggests a zone
for each floor with at least two indoor rooms.

### Goals

For each room, choose what Heima should do there, for example switch the light when someone enters
and it is dark. Heima then shows only the devices that this goal needs, as suggestions. Accept
them, complete the automation form, then preview and apply.

If a room shows no goal, Heima has no light or other device for it yet. Assign a light to the
room's area in Home Assistant, or add it in **Devices**.

You can skip this step and add goals later from **Automations**.

### Other devices

All other device suggestions are grouped by room and closed. Open a group only if you want to add
something. **Dismiss all** hides a group's suggestions.

### People and notifications

In **People**, link each Home Assistant person who lives in the house. In **Notifications**, add a
recipient for each administrator: choose the person and their `notify.mobile_app_…` service.

## Consent

A new automation starts in **Trial**: Heima only sends a notification and does not control any
device. To let it act, the household gives consent in **To do**. You can revoke consent at any
time.

## Health

The panel shows a health chip: **Healthy**, **Limited** or **Problem**. On **Problem**,
administrators also get a notification. **System** shows the details.

## Report a problem

1. In Heima, open **System**, choose the diagnostics window (24 hours or 7 days), and choose
   **Download**.
2. Open an issue at `https://github.com/heima-labs/ha-heima-core/issues` with the **Beta feedback**
   form and attach the file.

The diagnostics file replaces names, user ids, notification targets and coordinates with stable
pseudonyms. Read the [privacy note](privacy.md) for what it contains.

## Updates

New beta builds arrive through HACS. An update keeps your configuration and history. After an
update the panel may ask you to reload the page.

## Known limits of this beta

- No learned routines yet.
- No house map yet.
- Occupancy needs at least one presence or motion sensor per room.
- Consent is given in the panel only, not from the phone notification.
- Notifications go to administrators only.
