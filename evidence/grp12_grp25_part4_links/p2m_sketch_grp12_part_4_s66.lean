import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25626
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25627
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25628
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25629
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25630
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25631
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25632
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25633
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25634
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25635
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25636
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25637
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25638
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25639
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25640
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25641
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25642
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25643
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25644
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25645
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25646
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25647
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25648
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25649
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25650

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53472500 <= b) (hhi : b < 53473000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53472520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25626 b hb (by omega) hk0
  by_cases hk1 : b < 53472540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25627 b hb (by omega) hk1
  by_cases hk2 : b < 53472560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25628 b hb (by omega) hk2
  by_cases hk3 : b < 53472580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25629 b hb (by omega) hk3
  by_cases hk4 : b < 53472600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25630 b hb (by omega) hk4
  by_cases hk5 : b < 53472620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25631 b hb (by omega) hk5
  by_cases hk6 : b < 53472640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25632 b hb (by omega) hk6
  by_cases hk7 : b < 53472660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25633 b hb (by omega) hk7
  by_cases hk8 : b < 53472680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25634 b hb (by omega) hk8
  by_cases hk9 : b < 53472700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25635 b hb (by omega) hk9
  by_cases hk10 : b < 53472720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25636 b hb (by omega) hk10
  by_cases hk11 : b < 53472740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25637 b hb (by omega) hk11
  by_cases hk12 : b < 53472760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25638 b hb (by omega) hk12
  by_cases hk13 : b < 53472780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25639 b hb (by omega) hk13
  by_cases hk14 : b < 53472800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25640 b hb (by omega) hk14
  by_cases hk15 : b < 53472820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25641 b hb (by omega) hk15
  by_cases hk16 : b < 53472840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25642 b hb (by omega) hk16
  by_cases hk17 : b < 53472860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25643 b hb (by omega) hk17
  by_cases hk18 : b < 53472880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25644 b hb (by omega) hk18
  by_cases hk19 : b < 53472900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25645 b hb (by omega) hk19
  by_cases hk20 : b < 53472920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25646 b hb (by omega) hk20
  by_cases hk21 : b < 53472940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25647 b hb (by omega) hk21
  by_cases hk22 : b < 53472960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25648 b hb (by omega) hk22
  by_cases hk23 : b < 53472980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25649 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25650 b hb (by omega) (by omega)
