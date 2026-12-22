import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0526
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20526
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20527
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20528
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20529
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20530
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20531
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20532
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20533
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20534
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20535
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20536
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20537
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20538
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20539
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20540
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20541
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20542
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20543
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20544
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20545
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20546
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20547
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20548
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20549

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 54970500 <= b) (hhi : b < 54971000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 54970520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k0526 b hb (by omega) hk0
  by_cases hk1 : b < 54970540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20526 b hb (by omega) hk1
  by_cases hk2 : b < 54970560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20527 b hb (by omega) hk2
  by_cases hk3 : b < 54970580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20528 b hb (by omega) hk3
  by_cases hk4 : b < 54970600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20529 b hb (by omega) hk4
  by_cases hk5 : b < 54970620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20530 b hb (by omega) hk5
  by_cases hk6 : b < 54970640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20531 b hb (by omega) hk6
  by_cases hk7 : b < 54970660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20532 b hb (by omega) hk7
  by_cases hk8 : b < 54970680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20533 b hb (by omega) hk8
  by_cases hk9 : b < 54970700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20534 b hb (by omega) hk9
  by_cases hk10 : b < 54970720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20535 b hb (by omega) hk10
  by_cases hk11 : b < 54970740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20536 b hb (by omega) hk11
  by_cases hk12 : b < 54970760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20537 b hb (by omega) hk12
  by_cases hk13 : b < 54970780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20538 b hb (by omega) hk13
  by_cases hk14 : b < 54970800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20539 b hb (by omega) hk14
  by_cases hk15 : b < 54970820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20540 b hb (by omega) hk15
  by_cases hk16 : b < 54970840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20541 b hb (by omega) hk16
  by_cases hk17 : b < 54970860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20542 b hb (by omega) hk17
  by_cases hk18 : b < 54970880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20543 b hb (by omega) hk18
  by_cases hk19 : b < 54970900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20544 b hb (by omega) hk19
  by_cases hk20 : b < 54970920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20545 b hb (by omega) hk20
  by_cases hk21 : b < 54970940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20546 b hb (by omega) hk21
  by_cases hk22 : b < 54970960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20547 b hb (by omega) hk22
  by_cases hk23 : b < 54970980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20548 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_5_grp25_k20549 b hb (by omega) (by omega)
