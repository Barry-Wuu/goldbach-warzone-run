import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25726
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25727
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25728
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25729
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25730
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25731
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25732
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25733
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25734
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25735
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25736
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25737
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25738
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25739
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25740
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25741
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25742
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25743
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25744
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25745
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25746
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25747
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25748
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25749
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25750

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53474500 <= b) (hhi : b < 53475000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53474520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25726 b hb (by omega) hk0
  by_cases hk1 : b < 53474540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25727 b hb (by omega) hk1
  by_cases hk2 : b < 53474560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25728 b hb (by omega) hk2
  by_cases hk3 : b < 53474580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25729 b hb (by omega) hk3
  by_cases hk4 : b < 53474600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25730 b hb (by omega) hk4
  by_cases hk5 : b < 53474620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25731 b hb (by omega) hk5
  by_cases hk6 : b < 53474640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25732 b hb (by omega) hk6
  by_cases hk7 : b < 53474660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25733 b hb (by omega) hk7
  by_cases hk8 : b < 53474680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25734 b hb (by omega) hk8
  by_cases hk9 : b < 53474700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25735 b hb (by omega) hk9
  by_cases hk10 : b < 53474720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25736 b hb (by omega) hk10
  by_cases hk11 : b < 53474740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25737 b hb (by omega) hk11
  by_cases hk12 : b < 53474760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25738 b hb (by omega) hk12
  by_cases hk13 : b < 53474780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25739 b hb (by omega) hk13
  by_cases hk14 : b < 53474800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25740 b hb (by omega) hk14
  by_cases hk15 : b < 53474820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25741 b hb (by omega) hk15
  by_cases hk16 : b < 53474840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25742 b hb (by omega) hk16
  by_cases hk17 : b < 53474860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25743 b hb (by omega) hk17
  by_cases hk18 : b < 53474880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25744 b hb (by omega) hk18
  by_cases hk19 : b < 53474900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25745 b hb (by omega) hk19
  by_cases hk20 : b < 53474920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25746 b hb (by omega) hk20
  by_cases hk21 : b < 53474940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25747 b hb (by omega) hk21
  by_cases hk22 : b < 53474960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25748 b hb (by omega) hk22
  by_cases hk23 : b < 53474980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25749 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp12_k25750 b hb (by omega) (by omega)
