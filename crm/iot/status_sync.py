"""Read-only status sync: copies the local hub's /state to the CRM every 30 s.

Started at logon by code/hub/autostart.ps1. It never opens serial ports and refuses
to run when live SMS is enabled. Run from crm/iot.
"""

import time

from hub_agent.agent import Agent
from hub_agent.config import AgentConfig
from hub_agent.step1_adapter import fetch_hub_state


def main() -> None:
    cfg = AgentConfig.load(environ={})
    assert not cfg.sms_live and cfg.hub_url == "http://127.0.0.1:5000"
    agent = Agent(cfg)
    while True:
        try:
            state = fetch_hub_state(cfg.hub_url)
            if state and state.get("practice") is False:
                state["components"] = [
                    {k: c.get(k) for k in ("name", "status", "detail", "at")}
                    for c in state["components"]
                ]
                agent.report_status(state)
                print(agent.push(), flush=True)
        except Exception as err:  # keep running across hub restarts and network drops
            print(type(err).__name__, flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
