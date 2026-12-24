# SunBack for Home Assistant

See your [SunBack](https://sunback.co.uk) figures in Home Assistant: live power (solar, each string, battery, grid, house), battery temperature, saved
today, this month's saving, saved to date, payback, what's left to pay back, and History's daily and monthly totals
(also in Home Assistant's statistics, for graphs). Needs SunBack Pro with your inverter connected.

## Set up
1. In HACS, add this repository as a custom repository (Integration), then install **SunBack** and restart.
2. In SunBack, open **Settings › Home Assistant** and tap **Make a key**. Copy it (it's shown once).
3. In Home Assistant, **Settings › Devices & services › Add integration › SunBack**, and paste the key.

Home Assistant asks SunBack about once a minute and gets SunBack's own latest reading. SunBack only asks your
inverter's cloud for the parts that are due (power every 3 minutes in daylight and every 10 at night;
today's totals every 30 minutes; GivEnergy every 30 minutes), and nothing while the SunBack app is open, so Home
Assistant never uses up your Sunsynk, Fox ESS or GivEnergy allowance. If you revoke the key or make a new one,
Home Assistant asks you for the new one.

## Control
The `sunback.control` service (charge, use, pause, put back) only works once SunBack opens Control to members. It
goes through SunBack's Control, with the same terms, checks and log as the app.

## Tests
    pip install -r requirements_test.txt
    python -m pytest -q
`tests/fixtures/state.json` is made from SunBack's own server code (`deno run --allow-read --allow-write
homeassistant/tests/make_fixture.ts` in SunBack's repository).
