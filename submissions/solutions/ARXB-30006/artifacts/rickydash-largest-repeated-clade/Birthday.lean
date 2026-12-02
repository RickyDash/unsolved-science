import Std

namespace RepeatedClade

def squareSum : List Rat → Rat
  | [] => 0
  | p :: ps => p*p + squareSum ps

def cubeSum : List Rat → Rat
  | [] => 0
  | p :: ps => p*p*p + cubeSum ps

def largest : List Rat → Rat
  | [] => 0
  | p :: ps => if p ≤ largest ps then largest ps else p

private theorem rat_square (p : Rat) : 0 ≤ p*p := by
  by_cases h : 0 ≤ p
  · exact Rat.mul_nonneg h h
  · have hn : 0 ≤ -p := by grind
    have hh := Rat.mul_nonneg hn hn
    grind

private theorem square_nonnegative (ps : List Rat) : 0 ≤ squareSum ps := by
  induction ps with
  | nil => decide
  | cons p ps ih =>
    have hp := rat_square p
    simp only [squareSum]
    grind

private theorem largest_bounds (ps : List Rat) :
    0 ≤ largest ps ∧ (∀ p ∈ ps, p ≤ largest ps) ∧ largest ps * largest ps ≤ squareSum ps := by
  induction ps with
  | nil => simp [largest, squareSum]
  | cons p ps ih =>
    obtain ⟨hn, hmem, hs⟩ := ih
    have hp := rat_square p
    have hsum := square_nonnegative ps
    simp only [largest, squareSum, List.mem_cons]
    split <;> grind

private theorem cube_bounds (ps : List Rat) (m : Rat)
    (hp : ∀ p ∈ ps, 0 ≤ p) (hm : ∀ p ∈ ps, p ≤ m) :
    0 ≤ cubeSum ps ∧ cubeSum ps ≤ m * squareSum ps := by
  induction ps with
  | nil => simp [cubeSum, squareSum, Rat.mul_zero]
  | cons p ps ih =>
    have h₁ := hp p (by simp)
    have h₂ := hm p (by simp)
    obtain ⟨hn, hb⟩ := ih (fun x hx => hp x (by simp [hx])) (fun x hx => hm x (by simp [hx]))
    have hsq : 0 ≤ p*p := Rat.mul_nonneg h₁ h₁
    have hcu := Rat.mul_nonneg hsq h₁
    have hcap := Rat.mul_le_mul_of_nonneg_left h₂ hsq
    simp only [cubeSum, squareSum]
    grind

/-- For arbitrary finite nonnegative weights, the triple-collision moment
squared is at most the cube of the pair-collision moment. -/
theorem triple_collision_bound (ps : List Rat) (hp : ∀ p ∈ ps, 0 ≤ p) :
    cubeSum ps * cubeSum ps ≤ squareSum ps * squareSum ps * squareSum ps := by
  obtain ⟨hn, hm, hs⟩ := largest_bounds ps
  obtain ⟨hc, hcap⟩ := cube_bounds ps (largest ps) hp hm
  have hq := square_nonnegative ps
  have hprod := Rat.mul_nonneg hn hq
  have h₁ := Rat.mul_le_mul_of_nonneg_left hcap hc
  have h₂ := Rat.mul_le_mul_of_nonneg_right hcap hprod
  have h₃ := Rat.mul_le_mul_of_nonneg_right hs (Rat.mul_nonneg hq hq)
  grind

/-- Sum of floor(10^6/i) through n. Division rounds down in Nat. -/
def harmonicGrid : Nat → Nat
  | 0 => 0
  | n+1 => harmonicGrid n + 1000000/(n+1)

/-- Exact, outward-rounded finite inputs for the maximal-atom exponential gap. -/
theorem harmonic_grid_certificate :
    1000000 ≤ harmonicGrid 1 ∧ 1833000 ≤ harmonicGrid 3 ∧
    2592000 ≤ harmonicGrid 7 ∧ 3318000 ≤ harmonicGrid 15 ∧
    4027000 ≤ harmonicGrid 31 ∧ 4728000 ≤ harmonicGrid 63 ∧
    5425000 ≤ harmonicGrid 127 := by decide

/-- After taking a 64th power, the product test is entirely integral. -/
theorem strict_atom_product :
    (1000:Nat)^127 * 100^64 <
    1000^64 * 1833^32 * 2592^16 * 3318^8 * 4027^4 * 4728^2 * 5425 * 43^64 := by decide

end RepeatedClade
