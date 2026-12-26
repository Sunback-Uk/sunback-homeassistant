# SunBack for Home Assistant

See your [SunBack](https://sunback.co.uk) figures in Home Assistant: live power (solar, each string, battery, grid, house), battery temperature, saved
today, this month's saving, saved to date, payback, what's left to pay back, and History's daily and monthly totals
(also in Home Assistant's statistics, for graphs). Needs SunBack Pro with your inverter connected.

## Set up
1. In HACS, open **⋮ › Custom repositories**, add `https://github.com/Sunback-Uk/sunback-homeassistant` as an **Integration**, then download
   **SunBack** and restart Home Assistant.
2. In SunBack, open **Settings › Home Assistant** and tap **Make a key**. Copy it (it's shown once).
3. In Home Assistant, **Settings › Devices & services › Add integration › SunBack**, and paste the key.

Home Assistant asks SunBack about once a minute and gets SunBack's own latest reading. SunBack only asks your
inverter's cloud for the parts that are due (power every 3 minutes in daylight and every 10 at night;
today's totals every 30 minutes; GivEnergy every 30 minutes), and nothing while the SunBack app is open, so Home
Assistant never uses up your Sunsynk, Fox ESS or GivEnergy allowance. If you revoke the key or make a new one,
Home Assistant asks you for the new one.

## SunBack Live card
SunBack's Live picture (solar, battery, grid and home, with the moving arrows) comes with the integration: there's
nothing to download or add as a resource. Edit a dashboard, tap **Add card** and choose **SunBack Live**, or in YAML:

```yaml
type: custom:sunback-live-card
```

It draws from the SunBack sensors Home Assistant already has, so it never asks SunBack for anything extra. With more
than one SunBack account, it shows the first one; add `entry_id:` with another account's config entry ID to show
that one.

## Icons
The sensors use SunBack's own icons, the same drawings as the app: the sun (the moon when there's no solar), battery
(a bolt while charging, a pause sign while still), grid, home and payback. They're also there for your own cards as
`sunback:solar`, `sunback:night`, `sunback:flow`, `sunback:battery`, `sunback:grid`, `sunback:home`, `sunback:charge`,
`sunback:battery-use`, `sunback:pause`, `sunback:payback`, `sunback:history` and `sunback:control`. You can still
pick a different icon for any sensor in Home Assistant. After updating, refresh your browser once to see them.

## Octopus extra slots

On Intelligent Octopus Go with Octopus connected in SunBack, an **Octopus extra slot** sensor shows the next slot
Octopus has planned outside your usual 23:30-05:30, such as "Today 14:00-15:30", "Now until 15:30" or "None planned".
Its attributes: `starts_at`, `ends_at`, `active` (true during the slot), `slots` (every planned period) and
`checked_at` (when SunBack last checked with Octopus: every 15 minutes from 05:30 to 23:30).

An extra slot isn't always billed at your cheap rate: Octopus's bill says whether it was. For an alert on screen:

```yaml
automation:
  - alias: Octopus extra slot planned
    trigger:
      - platform: state
        entity_id: sensor.sunback_octopus_extra_slot
    condition: "{{ trigger.to_state.attributes.starts_at not in (none, trigger.from_state.attributes.starts_at) }}"
    action:
      - action: persistent_notification.create
        data:
          title: Octopus extra slot
          message: "Octopus has planned {{ states('sensor.sunback_octopus_extra_slot') }}, outside your usual hours. It isn't always billed at your cheap rate: your bill confirms it."
```

## Control
The `sunback.control` service (charge, use, pause, put back) only works once SunBack opens Control to members. It
goes through SunBack's Control, with the same terms, checks and log as the app.

- **How long:** `hour`, `slot` (to the end of this time slot) or `keep` (until you put it back).
- **How it went:** each change shows a notification: done (with when SunBack puts your settings back), sent but not
  yet shown by the inverter, or why SunBack didn't make it. SunBack takes one call a minute, so a change made just
  after a reading waits up to a minute before it's sent.
- **What's running:** a Control sensor on the SunBack device, such as "Paused until 02:09" or "Nothing running". It
  appears once Control is open to you. Its `slot_start` and `slot_end` attributes give the inverter's time slot
  running now (UK time, such as "12:00" and "16:00"); `slot` changes end at `slot_end`. They come from the settings
  SunBack read at your last change, so they're empty until your first change, and if you change your slot times in
  Sunsynk's app they catch up at your next change from SunBack. Its `schedule` attribute lists every time slot as
  SunBack's Schedule view shows it (`start`, `end`, `mode`, `label` such as "Charge from grid", `pct` and `detail`
  such as "to 100%"), from the same settings; `schedule_at` says when they were read.
- **In a script:** the service returns SunBack's answer, for example:

```yaml
- action: sunback.control
  data:
    kind: pause
    duration: hour
  response_variable: sunback
- if: "{{ sunback.result != 'confirmed' }}"
  then:
    - action: notify.mobile_app_my_phone
      data:
        message: "The pause hasn't shown on the inverter yet"
```
