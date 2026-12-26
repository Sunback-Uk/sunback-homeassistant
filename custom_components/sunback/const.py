"""SunBack for Home Assistant: fixed settings (23-Dec-2026)."""

DOMAIN = "sunback"
NAME = "SunBack"
VERSION = "0.1.5"  # as manifest.json; also makes browsers fetch the icons again after an update

# SunBack's own icons and the SunBack Live card (frontend/), served by Home Assistant and loaded with its pages, so
# members add nothing by hand
STATIC_URL = "/sunback_static"
FRONTEND_FILES = ("sunback-icons.js", "sunback-live-card.js")

# SunBack's ha function. The publishable key is public by design (it's in SunBack's web app, web/config.js) and
# only lets requests reach the function; the member's own SunBack key (x-sunback-key) is what's checked.
API_URL = "https://oyudflpizwtasvhaimgf.supabase.co/functions/v1/ha"
PUBLISHABLE_KEY = "sb_publishable_zrnzBMuSB65RTdHUgor3LA_SRsbXCxB"

CONF_KEY = "key"
KEY_PREFIX = "sbha_"
KEY_LENGTH = 48

# SunBack allows one call a minute per key; a little over, so Home Assistant is never refused
POLL_SECONDS = 65

# Quick actions from Home Assistant (off until SunBack opens Control to members)
CONTROL_KINDS = ("charge", "use", "pause", "put_back", "end")
CONTROL_DURATIONS = ("hour", "slot", "keep")  # quick actions, as control/index.ts DURATIONS
