// Copy this file to pit_config.h in the same folder and fill it in.
// pit_config.h is gitignored: Wi-Fi passwords never go in the repository (AGENTS.md).

// Leave HUB_HOST as "" for TEST mode (run / stop from the Serial Monitor).
// Set it to the hub laptop's address (the hub prints it at start) (for example "192.168.x.x") for HUB mode.
#define PIT_KEY "" // shared random hex string, at least 32 characters
#define HUB_HOST       ""
#define HUB_PORT       5001

// The hotspot that the hub laptop and this NodeMCU both join (HUB mode only - ignored in TEST mode).
#define WIFI_SSID      "your-hotspot-name"
#define WIFI_PASSWORD  "your-hotspot-password"

// 1 = relay switches on when IN is pulled LOW (most 5 V relay modules).
// 0 = relay switches on when IN is HIGH.
#define RELAY_ACTIVE_LOW  1

// Safety timers
#define NODE_WATCHDOG_MS  3000   // HUB mode: no good answer from the hub this long -> pump off
#define TEST_RUN_MAX_S    60     // TEST mode: a run stops by itself after this many seconds
