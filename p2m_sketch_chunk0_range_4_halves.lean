import Definitions.Def_GoldbachSieve
import Mathlib.Algebra.Ring.Parity
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_lower_half
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_upper_half

/-! Stitching of the block range 30000000-39999999 node onto the two halves of block range 0.

The two half nodes ..._chunk_0_lower_half (0 <= b < 25000000) and
..._chunk_0_upper_half (25000000 <= b < 50000000) partition chunk 0; a case split on
b < 25000000 selects the half that contains the block index, and that half supplies the
prime p <= 5569 and the sieve survivor q for every even n of the block. -/

theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 30000000 <= b) (hhi : b < 40000000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  intro n hn
  by_cases h1 : b < 25000000
  · exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_lower_half
      b hb (by omega) h1 n hn
  · exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_upper_half
      b hb (by omega) (Nat.le_of_not_gt h1) (by omega) n hn
