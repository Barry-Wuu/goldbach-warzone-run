import Definitions.Def_GoldbachSieve
import Mathlib.Algebra.Ring.Parity
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_lower_half
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_0_upper_half

/-! Stitching of `Richstein2001.segmented_sieve_block_witnesses_chunk_0_range_1`
(block range 0-9999999) onto the two halves of block range 0.

The target fixes the block index to `b < 10000000`.  The lower half node
`..._chunk_0_lower_half` states the same claim over the strictly larger range
`0 <= b < 25000000`, so its witness applies verbatim: `b < 10000000` implies
`b < 25000000` and the lower half hands over the prime `p <= 5569` and the sieve
survivor `q` for every even `n` of the block.  The upper half node
`..._chunk_0_upper_half` (blocks `25000000 <= b < 50000000`) is the sibling half of
chunk 0 and is imported as well, so that this range node sits directly on top of the two
halves of block range 0 in the decomposition tree. -/

theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 0 <= b) (hhi : b < 10000000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  intro n hn
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_0_lower_half b hb hlo (by omega) n hn
