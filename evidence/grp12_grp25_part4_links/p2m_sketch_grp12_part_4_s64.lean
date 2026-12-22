import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25576
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25577
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25578
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25579
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25580
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25581
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25582
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25583
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25584
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25585
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25586
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25587
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25588
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25589
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25590
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25591
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25592
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25593
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25594
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25595
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25596
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25597
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25598
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25599
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25600

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53471500 <= b) (hhi : b < 53472000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53471520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25576 b hb (by omega) hk0
  by_cases hk1 : b < 53471540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25577 b hb (by omega) hk1
  by_cases hk2 : b < 53471560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25578 b hb (by omega) hk2
  by_cases hk3 : b < 53471580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25579 b hb (by omega) hk3
  by_cases hk4 : b < 53471600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25580 b hb (by omega) hk4
  by_cases hk5 : b < 53471620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25581 b hb (by omega) hk5
  by_cases hk6 : b < 53471640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25582 b hb (by omega) hk6
  by_cases hk7 : b < 53471660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25583 b hb (by omega) hk7
  by_cases hk8 : b < 53471680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25584 b hb (by omega) hk8
  by_cases hk9 : b < 53471700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25585 b hb (by omega) hk9
  by_cases hk10 : b < 53471720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25586 b hb (by omega) hk10
  by_cases hk11 : b < 53471740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25587 b hb (by omega) hk11
  by_cases hk12 : b < 53471760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25588 b hb (by omega) hk12
  by_cases hk13 : b < 53471780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25589 b hb (by omega) hk13
  by_cases hk14 : b < 53471800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25590 b hb (by omega) hk14
  by_cases hk15 : b < 53471820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25591 b hb (by omega) hk15
  by_cases hk16 : b < 53471840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25592 b hb (by omega) hk16
  by_cases hk17 : b < 53471860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25593 b hb (by omega) hk17
  by_cases hk18 : b < 53471880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25594 b hb (by omega) hk18
  by_cases hk19 : b < 53471900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25595 b hb (by omega) hk19
  by_cases hk20 : b < 53471920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25596 b hb (by omega) hk20
  by_cases hk21 : b < 53471940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25597 b hb (by omega) hk21
  by_cases hk22 : b < 53471960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25598 b hb (by omega) hk22
  by_cases hk23 : b < 53471980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25599 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25600 b hb (by omega) (by omega)
