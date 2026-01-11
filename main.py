"""
Courier Loading
Φοιτητής: Άγγελος Ψυράκης - 2123253
"""
import random
import sys

# ================= CONFIG =================
RANDOM_SEED = 42

PARTICLES = 50
ITERATIONS = 220

W_INERTIA = 0.72
C1 = 1.40
C2 = 1.40

P_OVERWEIGHT = 15000
P_NOT_PACKABLE = 60000
P_IMPOSSIBLE_DIM = 120000
# ==========================================


# ================= INPUT ==================
def read_int(prompt, min_val=None):
    while True:
        try:
            x = int(input(prompt))
            if min_val is not None and x < min_val:
                print(f"  -> must be >= {min_val}")
                continue
            return x
        except ValueError:
            print("  -> enter an integer")


def read_float(prompt, min_val=None):
    while True:
        try:
            x = float(input(prompt))
            if min_val is not None and x < min_val:
                print(f"  -> must be >= {min_val}")
                continue
            return x
        except ValueError:
            print("  -> enter a number")


def collect_input():
    print("\n=== PACKAGES ===")
    n = read_int("Number of packages n: ", min_val=0)
    packages = []

    for i in range(1, n + 1):
        print(f"\nPackage #{i}")
        l = read_float("  length(m): ", min_val=0.0)
        w = read_float("  width(m): ", min_val=0.0)
        kg = read_float("  weight(kg): ", min_val=0.0)
        v = read_float("  value(€): ", min_val=0.0)
        packages.append({"id": i, "l": l, "w": w, "kg": kg, "v": v})

    print("\n=== TRUCKS ===")
    m = read_int("Number of trucks m: ", min_val=0)
    trucks = []

    for j in range(1, m + 1):
        print(f"\nTruck #{j}")
        tl = read_float("  cabin length(m): ", min_val=0.0)
        tw = read_float("  cabin width(m): ", min_val=0.0)
        max_weight = read_float("  max weight(kg): ", min_val=0.0)
        trucks.append({"id": j, "tl": tl, "tw": tw, "max_weight": max_weight})

    return packages, trucks
# ==========================================


# ================= 2D PACKING =================
def can_fit_dim(pkg, truck):
    return (
        (pkg["l"] <= truck["tl"] and pkg["w"] <= truck["tw"]) or
        (pkg["w"] <= truck["tl"] and pkg["l"] <= truck["tw"])
    )


def shelf_pack(packages, truck):
    if not packages:
        return True, []

    pkgs = sorted(
        packages,
        key=lambda p: (max(p["l"], p["w"]), p["l"] * p["w"]),
        reverse=True
    )

    tl = truck["tl"]
    tw = truck["tw"]

    x = 0.0
    y = 0.0
    shelf_height = 0.0
    placements = []

    for p in pkgs:
        candidates = [(p["l"], p["w"], False)]
        if p["l"] != p["w"]:
            candidates.append((p["w"], p["l"], True))

        best = None

        for (pl, pw, rot) in candidates:
            if pl > tl or pw > tw:
                continue

            if x + pl <= tl and y + max(shelf_height, pw) <= tw:
                score = (0, tl - (x + pl), max(shelf_height, pw))
                if best is None or score < best[0]:
                    best = (score, "current", pl, pw, rot)

            if y + shelf_height + pw <= tw and pl <= tl:
                score = (1, tl - pl, pw)
                if best is None or score < best[0]:
                    best = (score, "new", pl, pw, rot)

        if best is None:
            return False, []

        where, pl, pw, rot = best[1:]

        if where == "new":
            y += shelf_height
            x = 0.0
            shelf_height = 0.0

        placements.append({
            "id": p["id"],
            "x": x,
            "y": y,
            "l": pl,
            "w": pw,
            "rotated": rot
        })

        x += pl
        shelf_height = max(shelf_height, pw)

        if y + shelf_height > tw:
            return False, []

    return True, placements
# ===============================================


# ================= PSO HELPERS ==================
def decode_assignment(position, m):
    assignment = []
    for i in range(len(position)):
        x = position[i]
        if x < 0.0:
            x = 0.0
        if x > float(m):
            x = float(m)
        assignment.append(int(round(x)))
    return assignment


def build_by_truck(assignment, packages, trucks):
    by_truck = {}
    for t in trucks:
        by_truck[t["id"]] = []

    for i in range(len(packages)):
        a = assignment[i]
        if a != 0:
            by_truck[a].append(packages[i])

    return by_truck


def value_density(pkg):
    if pkg["kg"] == 0:
        return pkg["v"]
    else:
        return pkg["v"] / pkg["kg"]


def repair_overweight(assignment, packages, trucks):
    by_truck = build_by_truck(assignment, packages, trucks)
    truck_map = {t["id"]: t for t in trucks}

    new_assignment = assignment[:]

    for tid in by_truck:
        truck = truck_map[tid]
        pkgs = by_truck[tid]
        total_weight = sum(p["kg"] for p in pkgs)

        if total_weight <= truck["max_weight"]:
            continue

        pkgs_sorted = sorted(pkgs, key=value_density)

        for pkg in pkgs_sorted:
            if total_weight <= truck["max_weight"]:
                break
            idx = pkg["id"] - 1
            if new_assignment[idx] == tid:
                new_assignment[idx] = 0
                total_weight -= pkg["kg"]

    return new_assignment
# ===============================================


# ================= FITNESS ==================
def evaluate(assignment, packages, trucks):
    assignment = repair_overweight(assignment, packages, trucks)
    by_truck = build_by_truck(assignment, packages, trucks)
    truck_map = {t["id"]: t for t in trucks}

    total_value = 0.0
    penalty = 0.0

    for i in range(len(packages)):
        a = assignment[i]
        if a == 0:
            continue
        if not can_fit_dim(packages[i], truck_map[a]):
            penalty += P_IMPOSSIBLE_DIM

    for t in trucks:
        tid = t["id"]
        pkgs = by_truck[tid]

        if not pkgs:
            continue

        wsum = sum(p["kg"] for p in pkgs)
        if wsum > t["max_weight"]:
            penalty += P_OVERWEIGHT * (wsum - t["max_weight"])

        ok, _ = shelf_pack(pkgs, t)
        if not ok:
            penalty += P_NOT_PACKABLE

        total_value += sum(p["v"] for p in pkgs)

    return total_value - penalty, assignment, by_truck
# ============================================


# ================= PSO ==================
def pso(packages, trucks):
    random.seed(RANDOM_SEED)

    n = len(packages)
    m = len(trucks)

    gbest_fit = float("-inf")
    gbest_pos = None
    gbest_assignment = None
    gbest_by_truck = None

    swarm_pos = []
    swarm_vel = []
    pbest_pos = []
    pbest_fit = []

    for k in range(PARTICLES):
        pos = [random.uniform(0, m) for i in range(n)]
        vel = [random.uniform(-1, 1) for i in range(n)]

        ass = decode_assignment(pos, m)
        fit, fixed_ass, by_truck = evaluate(ass, packages, trucks)

        swarm_pos.append(pos)
        swarm_vel.append(vel)
        pbest_pos.append(pos[:])
        pbest_fit.append(fit)

        if fit > gbest_fit:
            gbest_fit = fit
            gbest_pos = pos[:]
            gbest_assignment = fixed_ass
            gbest_by_truck = by_truck

    for it in range(1, ITERATIONS + 1):
        for k in range(PARTICLES):
            for i in range(n):
                r1 = random.random()
                r2 = random.random()

                swarm_vel[k][i] = (
                    W_INERTIA * swarm_vel[k][i]
                    + C1 * r1 * (pbest_pos[k][i] - swarm_pos[k][i])
                    + C2 * r2 * (gbest_pos[i] - swarm_pos[k][i])
                )

                swarm_pos[k][i] += swarm_vel[k][i]

                if swarm_pos[k][i] < 0.0:
                    swarm_pos[k][i] = 0.0
                    swarm_vel[k][i] *= -0.5
                elif swarm_pos[k][i] > float(m):
                    swarm_pos[k][i] = float(m)
                    swarm_vel[k][i] *= -0.5

            ass = decode_assignment(swarm_pos[k], m)
            fit, fixed_ass, by_truck = evaluate(ass, packages, trucks)

            if fit > pbest_fit[k]:
                pbest_fit[k] = fit
                pbest_pos[k] = swarm_pos[k][:]

            if fit > gbest_fit:
                gbest_fit = fit
                gbest_pos = swarm_pos[k][:]
                gbest_assignment = fixed_ass
                gbest_by_truck = by_truck

    return gbest_assignment, gbest_fit, gbest_by_truck
# ========================================


# ================= OUTPUT =================
def print_solution(packages, trucks, assignment, best_fit, by_truck):
    shipped = []
    unshipped = []

    for i in range(len(packages)):
        if assignment[i] == 0:
            unshipped.append(packages[i])
        else:
            shipped.append((packages[i], assignment[i]))

    total_value = sum(p["v"] for (p, a) in shipped)
    total_weight = sum(p["kg"] for (p, a) in shipped)

    print("\n================= BEST SOLUTION =================")
    print(f"Fitness (value - penalties): {best_fit:.2f}")
    print(f"Shipped packages: {len(shipped)}/{len(packages)}")
    print(f"Total shipped value (€): {total_value:.2f}")
    print(f"Total shipped weight: {total_weight:.2f}")
    print("=================================================\n")

    for t in trucks:
        tid = t["id"]
        pkgs = by_truck.get(tid, [])
        wsum = sum(p["kg"] for p in pkgs)
        vsum = sum(p["v"] for p in pkgs)

        print(f"Truck {tid}: {len(pkgs)} packages | weight {wsum:.2f}/{t['max_weight']} | value €{vsum:.2f}")
        print("  packages:", [p["id"] for p in pkgs] if pkgs else "-")

    if unshipped:
        print("\nUnshipped packages:")
        for p in unshipped:
            print(f"  p{p['id']}: {p['l']}x{p['w']} kg={p['kg']} €={p['v']}")
    else:
        print("\nAll packages shipped.")
# ========================================


def main():
    print("Courier Loading – Swarm Intelligence (PSO)")
    packages, trucks = collect_input()

    if not packages or not trucks:
        print("Nothing to load.")
        return

    assignment, best_fit, by_truck = pso(packages, trucks)
    print_solution(packages, trucks, assignment, best_fit, by_truck)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrupted.")
        sys.exit(0)
