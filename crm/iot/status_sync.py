"""Read-only status sync: copies the local hub's dashboard to the CRM.

Every 10 s it sends the latest dashboard copy (D-85, PUT /edge/dashboard, latest
only, never stored as history); every 30 s it queues a hub.status event as before.
Started at logon by code/hub/autostart.ps1. It never opens serial ports and refuses
to run when live SMS is enabled. Run from crm/iot.
"""

import time

from hub_agent import dashboard
from hub_agent.agent import Agent
from hub_agent.config import AgentConfig
from hub_agent.step1_adapter import fetch_hub_state

DASHBOARD_EVERY_S = 10
STATUS_EVERY_S = 30


def main() -> None:
    cfg = AgentConfig.load(environ={})
    assert not cfg.sms_live and cfg.hub_url == "http://127.0.0.1:5000"
    agent = Agent(cfg)
    next_status = 0.0
    while True:
        try:
            state = fetch_hub_state(cfg.hub_url)
            if state and state.get("practice") is False:
                try:
                    agent.client.put_dashboard(dashboard.fetch_snapshot(cfg.hub_url, state))
                except Exception as err:  # an older CRM without the route still gets hub.status
                    print("dashboard", type(err).__name__, flush=True)
                if time.monotonic() >= next_status:
                    state["components"] = [
                        {k: c.get(k) for k in ("name", "status", "detail", "at")}
                        for c in state["components"]
                    ]
                    agent.report_status(state)
                    print(agent.push(), flush=True)
                    next_status = time.monotonic() + STATUS_EVERY_S
        except Exception as err:  # keep running across hub restarts and network drops
            print(type(err).__name__, flush=True)
        time.sleep(DASHBOARD_EVERY_S)


if __name__ == "__main__":
    main()
