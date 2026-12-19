"""Pure fixed-step mechanical plant. No IOC, clock, network or UI operations."""
from dataclasses import dataclass
import math
from .dynamics import advance, drive_effort
from .state import initial_state
from .transmission import play, engagement
from .sensor import Sensor, encode


@dataclass(frozen=True)
class Snapshot:
    step_index: int
    drive_position: float
    drive_velocity: float
    load_position: float
    encoder: int
    effort: float
    saturated: bool
    engagement: str


class LimitEvent(ValueError):
    def __init__(self, reason, accepted, candidate):
        super().__init__(reason)
        self.accepted = accepted
        self.candidate = candidate


class Model:
    def __init__(self, config, axis_id):
        self.axis = config.axes[axis_id]
        self.dt = config.clock["step_s"]
        self.state = initial_state(config, axis_id)
        self.sensor = Sensor(config.seed, axis_id)
        self.fault = None

    def step(self, command, external_effort, dt, *, enabled=True, quick_stop=False):
        if self.fault:
            raise RuntimeError("model faulted; create fresh state explicitly")
        if dt != self.dt or not all(type(x) in (float,int) and math.isfinite(x)
                                    for x in (command, external_effort, dt)):
            raise ValueError("expected finite inputs and configured fixed step")
        a, s = self.axis, self.state
        m, f = a["mechanics"], a["mechanics"]["friction"]
        effort, saturated = drive_effort(a["drive"], s.drive_position,
                                         s.drive_velocity, command, enabled,
                                         quick_stop, a["stop"]["quick_stop_effort"])
        # Quick-stop braking must not propel through zero. Treat brake as
        # additional static/Coulomb friction, not a persistent signed force.
        brake = abs(effort) if quick_stop else 0.
        u = external_effort + (0. if quick_stop else effort)
        flex = m.get("flexible")
        coupling = 0.
        if flex:
            coupling = (flex["stiffness"]*(s.drive_position-s.load_position)
                        + flex["damping"]*(s.drive_velocity-s.load_velocity))
        q, v = advance(s.drive_position, s.drive_velocity, u-coupling,
                       m["equivalent_inertia"], f["viscous"],
                       f["coulomb_effort"]+brake, f["static_effort"]+brake, dt)
        lv = 0.
        if flex:
            # Equal/opposite coupling force, with semi-implicit position updates.
            lv = s.load_velocity + dt*coupling/flex["load_inertia"]
            load = s.load_position + dt*lv
            # Symplectic position update for the motor as well.
            q = s.drive_position + dt*v
        else:
            load = play(q, s.load_position, m["backlash_width"])
        b = a["bounds"]
        candidate = (q, v, load)
        reason = None
        if not all(map(math.isfinite, (*candidate, lv))):
            reason = "nonfinite state"
        elif not all(b["position_min"] <= x <= b["position_max"] for x in (q, load)):
            reason = "travel bound"
        elif max(abs(v), abs(lv)) > b["velocity_abs"]:
            reason = "velocity bound"
        elif max(abs(v-s.drive_velocity), abs(lv-s.load_velocity))/dt > b["acceleration_abs"]:
            reason = "step-average acceleration bound"
        if reason:
            self.fault = LimitEvent(reason, (s.drive_position, s.drive_velocity,
                                             s.load_position), candidate)
            raise self.fault
        step = s.step_index+1
        e = a["encoder"]
        pos = load if e["location"] == "load" else q
        # Motor-side counts are explicitly referred to output units.
        raw = encode(pos, e, self.sensor.sample(e["noise"], step))
        result = Snapshot(step, q, v, load, raw, effort, saturated,
                          "flexible" if flex else engagement(q, load, m["backlash_width"]))
        s.drive_position, s.drive_velocity, s.load_position = candidate
        s.load_velocity = lv
        s.step_index = step
        return result
