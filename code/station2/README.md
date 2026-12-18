# Uno — Station 2 grading outlet

[← Code](../README.md) · [Bench wiring](../BENCH-WIRING.md) · [Hub](../hub/README.md)

Arduino Uno sketches for the Station 2 outlet servo. Upload **one** of them.

| Sketch | Use | Serial |
| --- | --- | --- |
| [`uno_grader`](uno_grader/uno_grader.ino) | **Normal use with the hub.** Takes `A`/`B`/`C` and heartbeat `H`; goes to C at power-up and after 5 s without the hub. | 9600 baud. Sends `READY`, `LINK <seq> <jar>`, `OUTLET <jar>` (repeated every second while the link is down), `FAULT LINK_LOST`. |
| [`uno_outlet_pump`](uno_outlet_pump/uno_outlet_pump.ino) | Standalone bench test of the outlet servo (D9) and filtrate pump relay (D7), **no hub**: it has no heartbeat watchdog. `a`/`b`/`c` move and pump for 4 s, `on` pumps at the current jar (5 min limit), `off` stops the pump, `stop` also returns to outlet C. | 9600 baud, *Newline* line ending. |
| [`uno_ntu_serial`](uno_ntu_serial/uno_ntu_serial.ino) | Manual grading from the Arduino IDE Serial Monitor, no hub. Copy `grade_limits.example.h` to `grade_limits.h` (gitignored). | 9600 baud, *Newline* line ending. |
| [`uno_ir_grader`](uno_ir_grader/uno_ir_grader.ino) | Demo grader with HW-201 IR sensors on D2/D3 ([D-39](../../docs/DECISIONS.md)). | 9600 baud. |
| [`turbidity_test`](turbidity_test/turbidity_test.ino) | Prints the analog turbidity sensor on A0 once a second. | 9600 baud. |

Servo signal on D9, servo power from a separate 5 V supply with grounds joined. The hub recognises a genuine Uno by its USB ID and listens at 9600 baud.

Compile check from the repository root, or use the hub's **Firmware** page:

```sh
arduino-cli compile --fqbn arduino:avr:uno code/station2/uno_grader
```
