import Mathlib
import Definitions.Def_GoldbachSieve
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28090
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28091
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28092
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28093
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28094
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28095
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28096
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28097
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28098
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28099
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28100
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28101
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28102
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28103
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28104
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28105
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28106
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28107
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28108
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28109
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28110
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28111
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28112
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28113
import Theorems.Thm_Richstein2001_segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28114

set_option maxRecDepth 200000
theorem solution (b : Nat) (hb : b < 400000001)
    (hlo : 53991500 <= b) (hhi : b < 53992000) :
    forall (n : Nat), Membership.mem ((Finset.Icc (max 4 (b * 1000000))
      (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1))).filter (fun n => Even n)) n ->
      exists (p : Nat), Membership.mem ((Finset.Icc 2 5569).filter Nat.Prime) p /\
        exists (q : Nat), Membership.mem (GoldbachSieve.survivors (b * 1000000 - 5569)
          (min (4 * 10 ^ 14) ((b + 1) * 1000000 - 1)) 20000000) q /\
          n = p + q := by
  by_cases hk0 : b < 53991520
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28090 b hb (by omega) hk0
  by_cases hk1 : b < 53991540
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28091 b hb (by omega) hk1
  by_cases hk2 : b < 53991560
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28092 b hb (by omega) hk2
  by_cases hk3 : b < 53991580
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28093 b hb (by omega) hk3
  by_cases hk4 : b < 53991600
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28094 b hb (by omega) hk4
  by_cases hk5 : b < 53991620
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28095 b hb (by omega) hk5
  by_cases hk6 : b < 53991640
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28096 b hb (by omega) hk6
  by_cases hk7 : b < 53991660
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28097 b hb (by omega) hk7
  by_cases hk8 : b < 53991680
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28098 b hb (by omega) hk8
  by_cases hk9 : b < 53991700
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28099 b hb (by omega) hk9
  by_cases hk10 : b < 53991720
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28100 b hb (by omega) hk10
  by_cases hk11 : b < 53991740
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28101 b hb (by omega) hk11
  by_cases hk12 : b < 53991760
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28102 b hb (by omega) hk12
  by_cases hk13 : b < 53991780
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28103 b hb (by omega) hk13
  by_cases hk14 : b < 53991800
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28104 b hb (by omega) hk14
  by_cases hk15 : b < 53991820
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28105 b hb (by omega) hk15
  by_cases hk16 : b < 53991840
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28106 b hb (by omega) hk16
  by_cases hk17 : b < 53991860
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28107 b hb (by omega) hk17
  by_cases hk18 : b < 53991880
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28108 b hb (by omega) hk18
  by_cases hk19 : b < 53991900
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28109 b hb (by omega) hk19
  by_cases hk20 : b < 53991920
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28110 b hb (by omega) hk20
  by_cases hk21 : b < 53991940
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28111 b hb (by omega) hk21
  by_cases hk22 : b < 53991960
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28112 b hb (by omega) hk22
  by_cases hk23 : b < 53991980
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28113 b hb (by omega) hk23
  exact Richstein2001.segmented_sieve_block_witnesses_chunk_1_range_1_part_4_grp25_k28114 b hb (by omega) (by omega)
