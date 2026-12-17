# Fleet record system, S1 S2 S3

class Vehicle:
    """S1: per-vehicle state. Every attribute here belongs to the instance."""

    def __init__(self, max_speed, mileage, features=None):
        self.max_speed = max_speed
        self.mileage = mileage
        self.service_log = []
        self.features = [] if features is None else list(features)

    def log_service(self, note):
        self.service_log.append(note)

    def add_feature(self, feature):
        self.features.append(feature)

    def describe(self):
        return f"max_speed={self.max_speed}, mileage={self.mileage}"


class Bus(Vehicle):
    """S2: extends Vehicle rather than replacing it."""

    def __init__(self, mileage, features=None):
        super().__init__(100, mileage, features)

    def describe(self):
        return f"Bus: {super().describe()}"


def fleet_report(fleet):
    """S3: one pass, accumulating the total and tracking the fastest together."""
    if len(fleet) == 0:
        return {"average_mileage": 0, "fastest_speed": None}
    total = 0
    fastest = fleet[0]
    for v in fleet:
        total += v.mileage
        if v.max_speed > fastest.max_speed:
            fastest = v
    return {"average_mileage": total / len(fleet),
            "fastest_speed": fastest.max_speed}


# ---------------------------------------------------------------- tests
fails = 0


def check(name, got, exp):
    global fails
    if got == exp:
        print(f"PASS {name}: expected {exp} got {exp}")
    else:
        fails += 1
        print(f"FAIL {name}: expected {exp} got {got}")


car = Vehicle(240, 18)
print("Vehicle max_speed:", car.max_speed)
print("Vehicle mileage  :", car.mileage)
print()

check("C1 single vehicle log", len(Vehicle(240, 18).service_log), 0)

a = Vehicle(240, 18)
b = Vehicle(180, 25)
a.log_service("oil change")
check("C2 log stays on its own vehicle", (len(a.service_log), len(b.service_log)), (1, 0))

c = Vehicle(240, 18)
d = Vehicle(180, 25)
c.add_feature("sunroof")
check("C3 features stay on their own vehicle", (c.features, d.features), (["sunroof"], []))

check("C4 attributes differ per instance",
      (a.max_speed, b.max_speed, a.mileage, b.mileage), (240, 180, 18, 25))

check("R1 two vehicles",
      fleet_report([Vehicle(240, 18), Vehicle(180, 25)]),
      {"average_mileage": 21.5, "fastest_speed": 240})

check("R2 three vehicles",
      fleet_report([Vehicle(240, 18), Vehicle(180, 25), Vehicle(200, 30)]),
      {"average_mileage": 24.333333333333332, "fastest_speed": 240})

check("R3 empty fleet", fleet_report([]),
      {"average_mileage": 0, "fastest_speed": None})

check("R4 single vehicle fleet", fleet_report([Vehicle(150, 12)]),
      {"average_mileage": 12.0, "fastest_speed": 150})

bus1 = Bus(30)
bus2 = Bus(45)
bus1.log_service("brake check")
bus1.add_feature("wheelchair ramp")
check("B1 bus inherits its own log and features",
      (len(bus1.service_log), len(bus2.service_log), bus1.features, bus2.features),
      (1, 0, ["wheelchair ramp"], []))

check("B2 bus describe", bus1.describe(), "Bus: max_speed=100, mileage=30")

check("B3 bus in a mixed fleet",
      fleet_report([Bus(30), Vehicle(240, 18)]),
      {"average_mileage": 24.0, "fastest_speed": 240})

print()
print("failed cases:", fails)