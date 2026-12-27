"""Plan whole-switch migrations. All scores are integers to break ties reliably."""
from random import Random

from pydantic import BaseModel, ConfigDict, Field, model_validator

CONTROLLERS = ("C1", "C2", "C3", "C4")


class Switch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    id: int = Field(ge=1, le=48)
    controller: int = Field(ge=1, le=4)
    packet_in: int = Field(ge=0, le=100_000)
    flows: int = Field(ge=0, le=1_000_000)

    @property
    def load(self) -> int:
        return 7 * self.packet_in + 3 * self.flows


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    switches: list[Switch] = Field(min_length=48, max_length=48)
    budget: int = Field(default=12, ge=0, le=48)

    @model_validator(mode="after")
    def unique_ids(self):
        if len({s.id for s in self.switches}) != 48:
            raise ValueError("Each switch ID must occur once")
        return self


def sample(seed: int, hot: int = 1) -> Snapshot:
    rng = Random(seed)
    switches = []
    for i in range(48):
        owner = i // 12 + 1
        factor = 4 if owner == hot else 1
        switches.append(Switch(id=i + 1, controller=owner,
                               packet_in=factor * rng.randint(40, 140),
                               flows=factor * rng.randint(60, 200)))
    return Snapshot(switches=switches)


def totals(switches: list[Switch]) -> list[int]:
    loads = [0] * 4
    for switch in switches:
        loads[switch.controller - 1] += switch.load
    return loads


def plan(snapshot: Snapshot) -> dict:
    switches = sorted(snapshot.switches, key=lambda s: s.id)
    before = totals(switches)
    loads = before.copy()
    moves = []
    moved = set()
    for _ in range(snapshot.budget):
        target = loads.index(min(loads))
        best_gain = 0
        choice = None
        for switch in switches:
            if switch.id in moved:
                continue
            source = switch.controller - 1
            weight = switch.load
            # Decrease in the sum of squared loads. The total stays constant.
            gain = 2 * weight * (loads[source] - loads[target] - weight)
            if gain > best_gain:
                best_gain, choice = gain, switch
        if choice is None:
            break

        source = choice.controller - 1
        loads[source] -= choice.load
        loads[target] += choice.load
        moved.add(choice.id)
        moves.append({"id": choice.id, "from": source + 1, "to": target + 1,
                      "load": choice.load})
        switches[choice.id - 1] = choice.model_copy(update={"controller": target + 1})

    return {"before": before, "after": loads, "moves": moves,
            "switches": [s.model_dump() for s in switches]}
