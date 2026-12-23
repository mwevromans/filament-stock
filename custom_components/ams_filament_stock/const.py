"""Constants for Filament stock."""

DOMAIN = "ams_filament_stock"
CONF_NOTIFY = "notify"
CONF_NOTIFY_ENABLED = "notify_enabled"
CONF_WRITE_OFF_G = "write_off_g"
DEFAULT_WRITE_OFF_G = 10
EVENT_UNEXPECTED = "ams_filament_stock_unexpected"
SYNC_SECONDS = 60
URL_BASE = "/ams_filament_stock"
CARD = "ams-filament-stock-card.js"
# Print costs (opt-in)
CONF_COSTS_ENABLED = "costs_enabled"
CONF_DEFAULT_PRICE = "default_price"
CONF_POWER_PRICE = "power_price"
CONF_POWER_PRICE_ENTITY = "power_price_entity"
DEFAULT_PRICE = 25.0
DEFAULT_POWER_PRICE = 0.30
EVENT_PRINT_FINISHED = "ams_filament_stock_print_finished"
# Refills and empty spools (opt-in)
CONF_REFILLS_ENABLED = "refills_enabled"
CONF_TRACK_EMPTY = "track_empty_spools"
CONF_REFILL_FIRST = "refill_first"
CONF_UNKNOWN_IS_REFILL = "unknown_is_refill"
