# ha-firenet

Controls a RIKA pellet stove from Home Assistant through RIKA's Firenet cloud.

## Language

**Switched on**:
The stove has been told to heat, from its panel, the Firenet app or Home Assistant. Being switched on says nothing about whether there is a fire right now.
_Avoid_: Running, active

**Stove state**:
The phase the stove reports it is in (standby, ignition, running, burn-off, clean, …), named as RIKA's own web page names it. While a frost-protection run is under way, RIKA's page shows "frost protection" in its place, but the stove state underneath carries on.
_Avoid_: Status (that's the whole reading), mode

**Burning**:
The stove has a fire it is feeding: from ignition through running, including a clean, baking and split-log operation. Burn-off and big clean are not burning: the stove is letting the fire go out.
_Avoid_: Heating, on

**Frost protection**:
A setting that lets the stove light itself when the room gets too cold, even when it is not switched on. Frost protection being enabled is different from a frost-protection run being under way.
