from __future__ import annotations

import math
import random
import itertools
from typing import List, Tuple, Dict

try:
    import tkinter as tk
except ImportError:
    # Lets Location/DistanceMatrix/RoutePlanner be imported and unit-tested
    # on a Python without Tkinter installed; only building the GUI itself
    # (UltimateDeliveryApp) requires it.
    tk = None

# Coordinate range used when randomly placing customer locations on the map.
MIN_COORD = 10
MAX_COORD = 50

# Default main window dimensions.
WINDOW_WIDTH = 850
WINDOW_HEIGHT = 650

# CORE LOGIC (OOP Data Structures & Algorithms)


class Location:
    """Represents a delivery address with 2D coordinates."""
    def __init__(self, loc_id: str, name: str, x: float, y: float) -> None:
        self.loc_id = loc_id
        self.name = name
        self.x = x
        self.y = y

    def distance_to(self, other: 'Location') -> float:
        """Returns the straight-line (Euclidean) distance to another location."""
        return math.hypot(self.x - other.x, self.y - other.y)


class DistanceMatrix:
    """Dictionary-based lookup for pairwise distances."""
    def __init__(self) -> None:
        self.locations: Dict[str, Location] = {}
        self.matrix: Dict[str, Dict[str, float]] = {}

    def add_location(self, loc: Location) -> None:
        """Registers a location and gives it an empty row in the matrix."""
        self.locations[loc.loc_id] = loc
        self.matrix[loc.loc_id] = {}

    def add_edge(self, id1: str, id2: str) -> None:
        """Computes and stores the symmetric distance between two locations."""
        dist = self.locations[id1].distance_to(self.locations[id2])
        self.matrix[id1][id2] = dist
        self.matrix[id2][id1] = dist

    def get_distance(self, u: str, v: str) -> float:
        """Returns the stored distance between two locations, or infinity if unknown."""
        if u == v:
            return 0.0
        return self.matrix.get(u, {}).get(v, float('inf'))


class RoutePlanner:
    """Executes Nearest Neighbour, 2-Opt, and Brute Force TSP algorithms."""
    def __init__(self, dist_matrix: DistanceMatrix) -> None:
        self.dist_matrix = dist_matrix

    def calculate_total_distance(self, route: List[str]) -> float:
        """Sums the pairwise distances along a route, visited in order."""
        total = 0.0
        for i in range(len(route) - 1):
            total += self.dist_matrix.get_distance(route[i], route[i + 1])
        return total

    def nearest_neighbour(self, start_id: str) -> Tuple[List[str], float]:
        """O(n^2) Greedy Approach"""
        all_nodes = set(self.dist_matrix.locations.keys())
        route = [start_id]
        current = start_id
        unvisited = all_nodes - {start_id}

        while unvisited:
            nearest = None
            min_dist = float('inf')
            # Iterate in sorted (not raw set) order so that a tie between
            # two equally-near candidates is always broken the same way,
            # instead of depending on Python's randomized string hashing.
            for candidate in sorted(unvisited):
                dist = self.dist_matrix.get_distance(current, candidate)
                if dist < min_dist:
                    min_dist = dist
                    nearest = candidate

            if nearest is None:
                raise ValueError(
                    f"No reachable location from '{current}'; remaining unvisited "
                    f"nodes {sorted(unvisited)} are all at infinite distance."
                )

            route.append(nearest)
            unvisited.remove(nearest)
            current = nearest

        route.append(start_id)
        return route, self.calculate_total_distance(route)

    def optimize_2opt(self, route: List[str]) -> Tuple[List[str], float]:
        """2-Opt Local Search Refinement

        Reversing the segment route[i:k+1] only replaces the two edges at
        its boundaries (route[i-1]->route[i] and route[k]->route[k+1]) with
        route[i-1]->route[k] and route[i]->route[k+1]; every edge strictly
        inside the segment is walked in the opposite direction but is
        unchanged in length, since distances are symmetric. So the effect
        of a candidate swap on the total distance can be scored from just
        those four edges instead of rebuilding the route and summing every
        leg again, which turns each swap check from O(n) into O(1) and the
        full sweep from O(n^3) into O(n^2).
        """
        best_route = route[:]
        best_distance = self.calculate_total_distance(best_route)
        improved = True

        while improved:
            improved = False
            for i in range(1, len(best_route) - 2):
                for k in range(i + 1, len(best_route) - 1):
                    removed = (
                        self.dist_matrix.get_distance(best_route[i - 1], best_route[i])
                        + self.dist_matrix.get_distance(best_route[k], best_route[k + 1])
                    )
                    added = (
                        self.dist_matrix.get_distance(best_route[i - 1], best_route[k])
                        + self.dist_matrix.get_distance(best_route[i], best_route[k + 1])
                    )
                    delta = added - removed

                    if delta < 0:
                        best_route = best_route[:i] + best_route[i:k + 1][::-1] + best_route[k + 1:]
                        best_distance += delta
                        improved = True

        return best_route, best_distance

    def brute_force(self, start_id: str) -> Tuple[List[str], float]:
        """Exact Permutation Search O(n!)"""
        other_nodes = [loc for loc in self.dist_matrix.locations.keys() if loc != start_id]
        best_route = []
        min_distance = float('inf')

        for perm in itertools.permutations(other_nodes):
            current_tour = [start_id] + list(perm) + [start_id]
            tour_dist = self.calculate_total_distance(current_tour)

            if tour_dist < min_distance:
                min_distance = tour_dist
                best_route = current_tour

        return best_route, min_distance


# =====================================================================
# GUI APPLICATION
# =====================================================================

class UltimateDeliveryApp:
    """Tkinter front-end that drives RoutePlanner and displays its results."""
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("502IT Problem 1: Delivery Route Optimizer")
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.configure(bg="#f4f6f7")

        self.dist_matrix = DistanceMatrix()
        self.planner = RoutePlanner(self.dist_matrix)
        self.current_route = []

        # Track distances for bottom-right comparison box
        self.results = {
            "Nearest Neighbour": None,
            "2-Opt Refined": None,
            "Brute Force": None
        }

        self.setup_ui()
        self.generate_locations()

    def setup_ui(self) -> None:
        """Builds the left control/matrix panel and the right results panel."""
        # -------------------------------------------------------------
        # LEFT PANEL
        # -------------------------------------------------------------
        left_panel = tk.Frame(self.root, width=270, bg="#2c3e50", padx=10, pady=10)
        left_panel.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(left_panel, text="Route Planner", font=("Arial", 14, "bold"), fg="white", bg="#2c3e50").pack(pady=(0, 10))
        
        # The setup button stays where it is
        tk.Button(left_panel, text=" Set D, A, B, C Nodes", command=self.generate_locations, width=24, bg="#f9fafc", fg="#2c3e50").pack(pady=4)
        tk.Button(left_panel, text=" Run Nearest Neighbour", command=self.run_nn, width=24, bg="#ff000d", fg="#03050a").pack(pady=(30, 4))
        tk.Button(left_panel, text=" Apply 2-Opt Refinement", command=self.run_2opt, width=24, bg="#00e5ff", fg="#03050a").pack(pady=4)
        tk.Button(left_panel, text=" Run Brute Force (Exact)", command=self.run_brute_force, width=24, bg="#39e622", fg="#03050a").pack(pady=4)

        # BOTTOM-LEFT BOX: GRAPH DISTANCES MATRIX (D, A, B, C)
        self.matrix_frame = tk.LabelFrame(left_panel, text=" Graph Distances (D, A, B, C) ", font=("Arial", 9, "bold"), fg="#f1c40f", bg="#34495e", padx=8, pady=8)
        self.matrix_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=10)

        self.lbl_d_a = tk.Label(self.matrix_frame, text="Depot -> A: --", font=("Arial", 9), fg="white", bg="#34495e", anchor="w")
        self.lbl_d_a.pack(fill=tk.X)

        self.lbl_d_b = tk.Label(self.matrix_frame, text="Depot -> B: --", font=("Arial", 9), fg="white", bg="#34495e", anchor="w")
        self.lbl_d_b.pack(fill=tk.X)

        self.lbl_d_c = tk.Label(self.matrix_frame, text="Depot -> C: --", font=("Arial", 9), fg="white", bg="#34495e", anchor="w")
        self.lbl_d_c.pack(fill=tk.X)

        self.lbl_a_b = tk.Label(self.matrix_frame, text="A -> B: --", font=("Arial", 9), fg="#ecf0f1", bg="#34495e", anchor="w")
        self.lbl_a_b.pack(fill=tk.X, pady=(3, 0))

        self.lbl_b_c = tk.Label(self.matrix_frame, text="B -> C: --", font=("Arial", 9), fg="#ecf0f1", bg="#34495e", anchor="w")
        self.lbl_b_c.pack(fill=tk.X)

        self.lbl_a_c = tk.Label(self.matrix_frame, text="A -> C: --", font=("Arial", 9), fg="#ecf0f1", bg="#34495e", anchor="w")
        self.lbl_a_c.pack(fill=tk.X)

        self.lbl_d_d = tk.Label(self.matrix_frame, text="Depot -> Depot: 0.00 km", font=("Arial", 9, "bold"), fg="#f1c40f", bg="#34495e", anchor="w")
        self.lbl_d_d.pack(fill=tk.X, pady=(4, 0))

        # -------------------------------------------------------------
        # RIGHT PANEL (Split into Top Logs & Bottom-Right Comparison)
        # -------------------------------------------------------------
        right_panel = tk.Frame(self.root, bg="#f4f6f7", padx=15, pady=15)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        tk.Label(right_panel, text="Calculated Route Results", font=("Arial", 12, "bold"), bg="#f4f6f7", fg="#2c3e50").pack(anchor="w")

        # Upper Text Box for Route Logs
        self.txt_output = tk.Text(right_panel, font=("Consolas", 10), bg="white", relief=tk.SOLID, bd=1, height=18)
        self.txt_output.pack(fill=tk.BOTH, expand=True, pady=(5, 10))

        # NEW BOTTOM-RIGHT BOX: BEST ALGORITHM COMPARISON DIALOGUE
        self.best_frame = tk.LabelFrame(right_panel, text=" Algorithm Comparison & Best Route ", font=("Arial", 10, "bold"), fg="#2c3e50", bg="#e8f8f5", padx=10, pady=10, relief=tk.GROOVE)
        self.best_frame.pack(side=tk.BOTTOM, fill=tk.X)

        self.lbl_res_nn = tk.Label(self.best_frame, text="Nearest Neighbour : Not Calculated", font=("Arial", 9), bg="#e8f8f5", anchor="w")
        self.lbl_res_nn.pack(fill=tk.X)

        self.lbl_res_2opt = tk.Label(self.best_frame, text="2-Opt Refinement   : Not Calculated", font=("Arial", 9), bg="#e8f8f5", anchor="w")
        self.lbl_res_2opt.pack(fill=tk.X)

        self.lbl_res_bf = tk.Label(self.best_frame, text="Brute Force (Exact): Not Calculated", font=("Arial", 9), bg="#e8f8f5", anchor="w")
        self.lbl_res_bf.pack(fill=tk.X)

        self.lbl_best_winner = tk.Label(self.best_frame, text="★ BEST ALGORITHM: Run algorithms to compare", font=("Arial", 10, "bold"), fg="#27ae60", bg="#e8f8f5", anchor="w")
        self.lbl_best_winner.pack(fill=tk.X, pady=(6, 0))

    def generate_locations(self) -> None:
        """Generates nodes for Depot (D), Customer A, Customer B, and Customer C."""
        self.dist_matrix = DistanceMatrix()
        self.planner = RoutePlanner(self.dist_matrix)
        self.current_route = []

        # Reset Results Tracker
        self.results = {"Nearest Neighbour": None, "2-Opt Refined": None, "Brute Force": None}

        self.dist_matrix.add_location(Location("D", "Depot", 0, 0))
        self.dist_matrix.add_location(Location(
            "A", "Customer A", random.randint(MIN_COORD, MAX_COORD), random.randint(MIN_COORD, MAX_COORD)
        ))
        self.dist_matrix.add_location(Location(
            "B", "Customer B", random.randint(MIN_COORD, MAX_COORD), random.randint(MIN_COORD, MAX_COORD)
        ))
        self.dist_matrix.add_location(Location(
            "C", "Customer C", random.randint(MIN_COORD, MAX_COORD), random.randint(MIN_COORD, MAX_COORD)
        ))

        ids = list(self.dist_matrix.locations.keys())
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                self.dist_matrix.add_edge(ids[i], ids[j])

        # Distances
        d_a = self.dist_matrix.get_distance("D", "A")
        d_b = self.dist_matrix.get_distance("D", "B")
        d_c = self.dist_matrix.get_distance("D", "C")
        a_b = self.dist_matrix.get_distance("A", "B")
        b_c = self.dist_matrix.get_distance("B", "C")
        a_c = self.dist_matrix.get_distance("A", "C")
        d_d = self.dist_matrix.get_distance("D", "D")

        # Update Bottom-Left Matrix Box
        self.lbl_d_a.config(text=f"Depot -> A: {d_a:.2f} km")
        self.lbl_d_b.config(text=f"Depot -> B: {d_b:.2f} km")
        self.lbl_d_c.config(text=f"Depot -> C: {d_c:.2f} km")
        self.lbl_a_b.config(text=f"A -> B:     {a_b:.2f} km")
        self.lbl_b_c.config(text=f"B -> C:     {b_c:.2f} km")
        self.lbl_a_c.config(text=f"A -> C:     {a_c:.2f} km")
        self.lbl_d_d.config(text=f"Depot -> Depot: {d_d:.2f} km")

        # Reset Bottom-Right Box UI
        self.lbl_res_nn.config(text="Nearest Neighbour : Not Calculated")
        self.lbl_res_2opt.config(text="2-Opt Refinement   : Not Calculated")
        self.lbl_res_bf.config(text="Brute Force (Exact): Not Calculated")
        self.lbl_best_winner.config(text="★ BEST ALGORITHM: Run algorithms to compare", fg="#7f8c8d")

        self.txt_output.delete("1.0", tk.END)
        self.txt_output.insert(tk.END, "Nodes Loaded: Depot (D), Customer A, Customer B, Customer C.\n\n")
        # Display the generated coordinates
        self.txt_output.insert(tk.END, "Run algorithms to see the live comparison in the bottom-right dialogue box.")

    def update_best_dialogue(self) -> None:
        """Updates the bottom-right dialogue box with calculated distances and determines the best algorithm."""
        nn_d = self.results["Nearest Neighbour"]
        opt_d = self.results["2-Opt Refined"]
        bf_d = self.results["Brute Force"]

        # "is not None" rather than truthiness: a calculated distance of
        # exactly 0.0 is a real result, not a missing one, and would
        # otherwise render as "Not Calculated" like the unset sentinel does.
        self.lbl_res_nn.config(text=f"Nearest Neighbour : {nn_d:.2f} km" if nn_d is not None else "Nearest Neighbour : Not Calculated")
        self.lbl_res_2opt.config(text=f"2-Opt Refinement   : {opt_d:.2f} km" if opt_d is not None else "2-Opt Refinement   : Not Calculated")
        self.lbl_res_bf.config(text=f"Brute Force (Exact): {bf_d:.2f} km" if bf_d is not None else "Brute Force (Exact): Not Calculated")

        # Find the algorithm with the minimum distance
        valid_results = {k: v for k, v in self.results.items() if v is not None}
        if valid_results:
            best_alg = min(valid_results, key=valid_results.get)
            best_val = valid_results[best_alg]
            self.lbl_best_winner.config(text=f"★ BEST ALGORITHM: {best_alg} ({best_val:.2f} km)", fg="#27ae60")

    def run_nn(self) -> None:
        """Runs Nearest Neighbour."""
        self.current_route, nn_dist = self.planner.nearest_neighbour("D")
        self.results["Nearest Neighbour"] = nn_dist
        self.update_best_dialogue()

        self.txt_output.delete("1.0", tk.END)
        self.txt_output.insert(tk.END, "=== 1. NEAREST NEIGHBOUR ROUTE ===\n\n")
        self.txt_output.insert(tk.END, " -> ".join(self.current_route) + "\n\n")
        self.txt_output.insert(tk.END, f"Total Calculated Distance: {nn_dist:.2f} km\n")

    def run_2opt(self) -> None:
        """Runs 2-Opt."""
        if not self.current_route:
            self.txt_output.insert(tk.END, "\n[Error] Please run Nearest Neighbour first!")
            return

        opt_route, opt_dist = self.planner.optimize_2opt(self.current_route)
        self.results["2-Opt Refined"] = opt_dist
        self.update_best_dialogue()

        self.txt_output.delete("1.0", tk.END)
        self.txt_output.insert(tk.END, "=== 2. 2-OPT REFINED ROUTE ===\n\n")
        self.txt_output.insert(tk.END, " -> ".join(opt_route) + "\n\n")
        self.txt_output.insert(tk.END, f"Optimized Distance: {opt_dist:.2f} km\n")

    def run_brute_force(self) -> None:
        """Runs Brute Force."""
        bf_route, bf_dist = self.planner.brute_force("D")
        self.results["Brute Force"] = bf_dist
        self.update_best_dialogue()

        self.txt_output.delete("1.0", tk.END)
        self.txt_output.insert(tk.END, "=== 3. BRUTE FORCE EXACT OPTIMAL ROUTE ===\n\n")
        self.txt_output.insert(tk.END, " -> ".join(bf_route) + "\n\n")
        self.txt_output.insert(tk.END, f"Absolute Minimum Distance: {bf_dist:.2f} km\n")


def main() -> None:
    """Launch the Delivery Route Optimizer GUI.

    Exits with a clear message if Tkinter isn't installed, rather than
    letting tk.Tk() fail with an unrelated AttributeError on None.
    """
    if tk is None:
        raise SystemExit(
            "Tkinter is required to run the GUI but is not installed.\n"
            "On Debian/Ubuntu: sudo apt install python3-tk"
        )
    root = tk.Tk()
    app = UltimateDeliveryApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()