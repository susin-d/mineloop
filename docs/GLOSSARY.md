# MineLoop — Glossary

[← Handoff](HANDOFF.md)

| Term | Meaning |
| :--- | :--- |
| **M-sand** | Manufactured sand: crushed rock made into sand-sized particles, used instead of river sand. |
| **P-sand** | Plastering sand: finer manufactured sand used for plaster. |
| **VSI** | Vertical shaft impactor, the crusher type used to shape M-sand. |
| **Washing plant** | Equipment that washes M-sand to remove the finest particles. The wash water carries those fines away as slurry. |
| **Settling pit** | Pond where wash slurry settles. The settled fines form the sludge MineLoop treats. |
| **Sludge** | Wet mixture of very fine mineral particles and water from the settling pit. |
| **Flocculant / PAM** | Polyacrylamide polymer that makes fine particles clump into flocs so water drains out faster. |
| **Jar test** | Small beaker test to find the flocculant dose that works best for a given sludge. |
| **Geotextile bag** | Woven fabric bag that holds solids while letting water drain through. |
| **Filtrate** | Water that has drained out of the bag. |
| **Cake** | Dewatered solids left in the bag, firm enough to mix and press. |
| **Turbidity** | Cloudiness of water, measured by how particles scatter or block light. |
| **NTU** | Nephelometric Turbidity Unit, the standard turbidity unit. |
| **Grade A / B / C** | Water grades. A: clean enough for plant washing. B: dust suppression and block curing. C: sent back for re-filtration. |
| **Fail-safe** | Default safe state on any fault: route water to Grade C, stop the feed pump, wait for operator reset. |
| **Load cell** | Sensor that measures weight. |
| **HX711** | Amplifier board that reads load cells for a microcontroller. |
| **Flowless water accounting** | Working out water volume per grade from the bag's weight loss instead of a flow meter. |
| **Hub / node** | The hub (a program on the bench laptop, [D-53](DECISIONS.md)) coordinates; nodes (microcontroller boards) read sensors and drive actuators at each station. |
| **Watchdog** | Timer that makes a node go safe if it stops hearing from the hub. |
| **E-stop** | Emergency-stop switch that cuts pump power directly. |
| **OPC** | Ordinary Portland Cement. |
| **Fly ash** | Fine ash from coal power stations, used as a binder ingredient. |
| **GGBS** | Ground granulated blast-furnace slag, a steel-industry by-product used as a binder ingredient. |
| **Geopolymer** | Cement-free binder formed by activating fly ash and/or GGBS with an alkaline solution. |
| **Alkaline activator** | Solution (typically sodium hydroxide with sodium silicate) that starts the geopolymer reaction. |
| **Release Gate** | CRM rule that only lots with a recorded strength pass can be dispatched. |
| **QR Block Passport** | Public read-only page, reached by scanning a block's QR code, showing its origin and test results. |
| **Lot code** | Unique ID for a production lot, printed on the passport. |
| **PRF-XXX** | Proof ID for a piece of evidence registered in `research/`. |
| **IS 2185-1 / IS 15658** | Indian Standards for concrete masonry blocks and precast concrete paving blocks. |
