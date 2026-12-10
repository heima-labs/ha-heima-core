# Heima V3 beta — privacy note

## Where your data stays

Heima runs inside your Home Assistant. It stores its configuration and the house history (sensor
readings it uses, decisions, commands and their outcomes) in one local database file,
`heima_v3.sqlite3`, in the Home Assistant configuration folder. Heima keeps history for a bounded
time and deletes older records automatically.

Heima makes no network connections of its own. It sends nothing to Heima Labs or to any other
service.

## Notifications

Heima sends notifications through the Home Assistant notify services that you choose, for example
the mobile app. Those services deliver the message the way they always do. For the mobile app,
that is the Apple or Google push service.

## Diagnostics file

The diagnostics file leaves your home only if you attach it to an issue. Before it is written,
Heima replaces person names, Home Assistant user ids, notification targets (phone numbers, email
addresses, notify targets), coordinates and every secret with pseudonyms. A pseudonym is stable
within one file, so the same value always maps to the same token. The file contains:

- the Heima version and your Home Assistant version;
- your Heima configuration (rooms, devices, automations), with the replacements above;
- Heima's health and internal state;
- the decisions, commands, holds and errors of the chosen window (24 hours or 7 days).

It does not contain raw sensor history.

## Issues are public

The beta repository is public. Anything you write in an issue, and any file you attach, is visible
to everyone. Read the diagnostics file before you attach it if you want to check it.

## Removing Heima

Remove the integration in Home Assistant, then delete `heima_v3.sqlite3` from the configuration
folder to delete the history.
