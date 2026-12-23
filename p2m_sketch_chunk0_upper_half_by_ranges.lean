import Definitions.Def_GoldbachSieve
import Mathlib.Algebra.Ring.Parity
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_range_3
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_range_4
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_range_5

/-! Reduction of the upper half of block range 0 (blocks 25000000 <= b < 50000000) to
the block-range nodes of chunk 0 that cover it: the block index is dispatched to the range
node that contains it, namely range_3 for b < 30000000, range_4 for b < 40000000 and
range_5 for b < 50000000; the chosen range node then supplies the prime p <= 5569 and the
sieve survivor q for every even n of the block. -/

theorem solution (b : Nat)
    (hb : b < 400000001) (hlo : LE.le 0 b)
    (hloRange : LE.le 25000000 b) (hhi : b < 50000000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      Exists (fun (p : Nat) => And (Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p)
        (Exists (fun (q : Nat) => And (Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q)
          (n = p + q)))) := by
  intro n hn
  by_cases h1 : b < 30000000
  · exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_range_3
      b hb (by omega) h1 n hn
  · by_cases h2 : b < 40000000
    · exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_range_4
        b hb (by omega) h2 n hn
    · exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_range_5
        b hb (by omega) (by omega) n hn
