import Std

/- Finite harmonic-descent cost identity over exact rational numbers.
   State n in this file corresponds to a clade with n+1 leaves. -/
namespace HarmonicDescent

def sumBefore : Nat → (Nat → Rat) → Rat
  | 0, _ => 0
  | n + 1, f => sumBefore n f + f n

private theorem sum_congr {n : Nat} {f g : Nat → Rat}
    (h : ∀ i, i < n → f i = g i) : sumBefore n f = sumBefore n g := by
  induction n with
  | zero => rfl
  | succ n ih =>
    have h₀ := ih (fun i hi => h i (by omega))
    simp only [sumBefore, h₀, h n (by omega)]

private theorem sum_add (n : Nat) (f g : Nat → Rat) :
    sumBefore n (fun i => f i + g i) = sumBefore n f + sumBefore n g := by
  induction n with
  | zero => simp only [sumBefore, Rat.zero_add]
  | succ n ih => simp only [sumBefore, ih]; grind

private theorem sum_scale (n : Nat) (x : Rat) (f : Nat → Rat) :
    sumBefore n (fun i => x * f i) = x * sumBefore n f := by
  induction n with
  | zero => simp [sumBefore]
  | succ n ih => simp only [sumBefore, ih]; grind

private theorem sum_ones (n : Nat) : sumBefore n (fun _ => 1) = (n : Rat) := by
  induction n with
  | zero => rfl
  | succ n ih => simp only [sumBefore, ih]; grind

def reciprocal (n i : Nat) : Rat := ((n : Rat) - (i : Rat))⁻¹

def harmonic (n : Nat) : Rat := sumBefore n (reciprocal n)

private theorem reciprocal_pos {n i : Nat} (hi : i < n) : 0 < reciprocal n i := by
  apply Rat.inv_pos.mpr
  have h : (i : Rat) < (n : Rat) := Rat.natCast_lt_natCast.mpr hi
  grind

private theorem sum_nonneg {f : Nat → Rat} {n : Nat}
    (h : ∀ i, i < n → 0 ≤ f i) : 0 ≤ sumBefore n f := by
  induction n with
  | zero => simp [sumBefore]
  | succ n ih =>
    have h₀ := ih (fun i hi => h i (by omega))
    have h₁ := h n (by omega)
    simp only [sumBefore]
    grind

theorem harmonic_pos (n : Nat) : 0 < harmonic (n+1) := by
  have h₀ : 0 ≤ sumBefore n (reciprocal (n+1)) :=
    sum_nonneg (fun i hi => Rat.le_of_lt (reciprocal_pos (by omega)))
  have h₁ : 0 < reciprocal (n+1) n := reciprocal_pos (by omega)
  unfold harmonic
  simp only [sumBefore]
  grind

/-- The size potential satisfies the first-step equation before division by H_n. -/
theorem size_potential (n : Nat) :
    (n : Rat) * harmonic n =
      (n : Rat) + sumBefore n (fun i => (i : Rat) * reciprocal n i) := by
  unfold harmonic
  rw [← sum_scale]
  have heq : sumBefore n (fun i => (n : Rat) * reciprocal n i) =
      sumBefore n (fun i => 1 + (i : Rat) * reciprocal n i) := by
    apply sum_congr
    intro i hi
    have h : (i : Rat) < (n : Rat) := Rat.natCast_lt_natCast.mpr hi
    have nz : (n : Rat) - (i : Rat) ≠ 0 := by grind
    have cancel := Rat.mul_inv_cancel ((n : Rat) - (i : Rat)) nz
    unfold reciprocal
    grind
  rw [heq, sum_add, sum_ones]

/-- Every solution of the exact expected-reward recurrence has cost n at state n.
    The reward is n/H_n and the probability of a jump to i is 1/((n-i)H_n). -/
theorem accumulated_decrement (A : Nat → Rat) (base : A 0 = 0)
    (step : ∀ n, 0 < n → A n * harmonic n =
      (n : Rat) + sumBefore n (fun i => A i * reciprocal n i)) :
    ∀ n, A n = (n : Rat) := by
  intro n
  induction n using Nat.strongRecOn with
  | ind n ih =>
    cases n with
    | zero => exact base
    | succ k =>
      have repl : sumBefore (k+1) (fun i => A i * reciprocal (k+1) i) =
          sumBefore (k+1) (fun i => (i : Rat) * reciprocal (k+1) i) := by
        apply sum_congr
        intro i hi
        rw [ih i hi]
      have heq := step (k+1) (by omega)
      rw [repl, ← size_potential] at heq
      have hp := harmonic_pos k
      grind

/-- A constant c in the fixed-state surrogate yields the distinct value c*n
    in every positive state whenever c differs from one. -/
theorem surrogate_gap (n : Nat) (hn : 0 < n) (c : Rat) (hc : c ≠ 1) :
    (n : Rat) ≠ c * (n : Rat) := by
  have h : (0 : Rat) < (n : Rat) := Rat.natCast_lt_natCast.mpr hn
  have nz : (n : Rat) ≠ 0 := Rat.ne_of_gt h
  intro eq
  have eq' := congrArg (fun x : Rat => x / (n : Rat)) eq
  change (n : Rat) / (n : Rat) = c * (n : Rat) / (n : Rat) at eq'
  rw [Rat.mul_div_cancel nz, Rat.div_def, Rat.mul_inv_cancel _ nz] at eq'
  exact hc eq'.symm

/-- The occupation factor omits the published constant, which is supplied separately. -/
def occupationFactor (n : Nat) : Rat := harmonic n / (n : Rat)

def decrementReward (n : Nat) : Rat := (n : Rat) / harmonic n

/-- The zero index is the absorbing state and contributes nothing. Every
    positive index contributes exactly the same constant to the surrogate. -/
theorem fixed_state_surrogate (n : Nat) (c : Rat) :
    sumBefore n (fun i => c * occupationFactor (i+1) * decrementReward (i+1)) =
      c * (n : Rat) := by
  have term (i : Nat) :
      c * occupationFactor (i+1) * decrementReward (i+1) = c := by
    have hn : ((i+1 : Nat) : Rat) ≠ 0 := by
      have hp : (0 : Rat) < ((i+1 : Nat) : Rat) :=
        Rat.natCast_lt_natCast.mpr (Nat.zero_lt_succ i)
      exact Rat.ne_of_gt hp
    have hh := Rat.ne_of_gt (harmonic_pos i)
    have hn' := Rat.mul_inv_cancel _ hn
    have hh' := Rat.mul_inv_cancel _ hh
    simp only [occupationFactor, decrementReward, Rat.div_def]
    grind
  calc
    _ = sumBefore n (fun _ => c) := sum_congr (fun i _ => term i)
    _ = c * (n : Rat) := by
      rw [← sum_ones n, ← sum_scale]
      simp

/-- The finite true reward divided by the fixed-state surrogate is the reciprocal
    of its normalization constant at every positive starting state. -/
theorem fixed_state_ratio (A : Nat → Rat) (base : A 0 = 0)
    (step : ∀ n, 0 < n → A n * harmonic n =
      (n : Rat) + sumBefore n (fun i => A i * reciprocal n i))
    (n : Nat) (hn : 0 < n) (c : Rat) (hc : c ≠ 0) :
    A n / sumBefore n (fun i => c * occupationFactor (i+1) * decrementReward (i+1)) =
      c⁻¹ := by
  rw [accumulated_decrement A base step, fixed_state_surrogate]
  have h : (0 : Rat) < (n : Rat) := Rat.natCast_lt_natCast.mpr hn
  have nz := Rat.ne_of_gt h
  have prod : c * (n : Rat) ≠ 0 := by grind
  have cancel := Rat.mul_inv_cancel _ prod
  have cancelC := Rat.mul_inv_cancel _ hc
  simp only [Rat.div_def]
  grind

end HarmonicDescent
