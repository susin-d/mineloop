"""MineLoop hub agent: the site hub's link to the CRM (D-26, D-27, D-36, D-37).

Runs on the Raspberry Pi next to the hub program. Standard library only, except
pyserial when live SMS is switched on. It never commands a pump or an outlet.
"""

__version__ = "1.0.0"
